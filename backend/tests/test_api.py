"""API integration tests against PostgreSQL (REQ-003, 006, 007, 019-025, 029, 031-034, 039, 040)."""

from __future__ import annotations

import csv
import io
import json
import time
from pathlib import Path

import jwt
import pytest
from api_fixtures import SAMPLE_JSON, Api

from app.core.config import get_settings
from app.services.reports import safe_cell


# Auth -----------------------------------------------------------------------------------------
def test_login_and_me(api: Api) -> None:
    r = api.client.get("/api/v1/auth/me", headers=api.h("reviewer"))
    assert r.status_code == 200
    assert r.json()["role"] == "reviewer"


def test_bad_credentials_and_unknown_user_same_response(api: Api) -> None:
    a = api.client.post(
        "/api/v1/auth/login", json={"email": "admin@demo.local", "password": "nope"}
    )
    b = api.client.post(
        "/api/v1/auth/login", json={"email": "ghost@demo.local", "password": "nope"}
    )
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_login_rate_limited(api: Api) -> None:
    codes = [
        api.client.post(
            "/api/v1/auth/login", json={"email": "admin@demo.local", "password": "x"}
        ).status_code
        for _ in range(6)
    ]
    assert codes[:5] == [401] * 5 and codes[5] == 429


@pytest.mark.parametrize("header", [None, "Bearer garbage", "Basic abc"])
def test_missing_or_invalid_token(api: Api, header: str | None) -> None:
    headers = {"Authorization": header} if header else {}
    assert api.client.get("/api/v1/datasets", headers=headers).status_code == 401


def test_expired_and_forged_tokens_rejected(api: Api) -> None:
    secret = get_settings().jwt_secret.get_secret_value()
    expired = jwt.encode({"sub": "1", "exp": int(time.time()) - 10}, secret, algorithm="HS256")
    forged = jwt.encode(
        {"sub": "1", "exp": int(time.time()) + 600},
        "wrong-secret-of-adequate-length-0123456789",
        algorithm="HS256",
    )
    for tok in (expired, forged):
        r = api.client.get("/api/v1/datasets", headers={"Authorization": f"Bearer {tok}"})
        assert r.status_code == 401


# Permissions ----------------------------------------------------------------------------------
def test_viewer_cannot_import_or_review(api: Api) -> None:
    assert api.import_sample(role="viewer").status_code == 403
    run = api.run_qa()
    fid = api.client.get(
        "/api/v1/findings", headers=api.h("viewer"), params={"run_id": run["id"]}
    ).json()["items"][0]["id"]
    r = api.client.patch(
        f"/api/v1/findings/{fid}/status", headers=api.h("viewer"), json={"to_status": "in_review"}
    )
    assert r.status_code == 403


def test_annotator_can_import_but_not_review(api: Api) -> None:
    assert api.import_sample(role="annotator").status_code == 201
    run = api.run_qa()
    fid = api.client.get(
        "/api/v1/findings", headers=api.h("annotator"), params={"run_id": run["id"]}
    ).json()["items"][0]["id"]
    r = api.client.patch(
        f"/api/v1/findings/{fid}/status",
        headers=api.h("annotator"),
        json={"to_status": "in_review"},
    )
    assert r.status_code == 403


@pytest.mark.parametrize("role", ["reviewer", "annotator", "viewer"])
def test_only_admin_sees_audit_and_creates_projects(api: Api, role: str) -> None:
    assert api.client.get("/api/v1/audit-events", headers=api.h(role)).status_code == 403
    r = api.client.post("/api/v1/projects", headers=api.h(role), json={"name": "x"})
    assert r.status_code == 403


# Import ---------------------------------------------------------------------------------------
def test_import_json_summary(api: Api) -> None:
    r = api.import_sample()
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "succeeded"
    s = body["summary"]
    assert s["frames"] == 39 and s["rejected_records"] == 0 and s["source_sha256"]
    assert "car" in s["classes"]
    ds = api.client.get("/api/v1/datasets", headers=api.h("viewer")).json()["items"][0]
    assert ds["is_synthetic"] is True
    assert ds["latest_version"]["importer_version"] == "1.0.0"


def test_import_csv(api: Api) -> None:
    r = api.import_sample(fmt="csv")
    assert r.status_code == 201 and r.json()["summary"]["frames"] == 39


def test_reimport_creates_new_immutable_version(api: Api, tmp_path: Path) -> None:
    a, b = api.import_sample().json(), api.import_sample().json()
    assert a["dataset_version_id"] != b["dataset_version_id"]
    assert b["summary"]["dataset_version_no"] == 2
    stored = list((tmp_path / "uploads").iterdir())
    assert len(stored) == 1 and stored[0].name == f"{a['summary']['source_sha256']}.json"


def test_unsupported_and_empty_files(api: Api) -> None:
    assert api.import_sample(filename="evil.exe", data=b"x").status_code == 415
    assert api.import_sample(filename="noext", data=b"x").status_code == 415
    assert api.import_sample(data=b"").status_code == 422


def test_oversize_upload_rejected(api: Api) -> None:
    settings = get_settings()
    old = settings.max_upload_mb
    settings.max_upload_mb = 1
    try:
        assert api.import_sample(data=b" " * (1024 * 1024 + 1)).status_code == 413
    finally:
        settings.max_upload_mb = old


def test_path_traversal_filename_is_not_used_as_path(api: Api, tmp_path: Path) -> None:
    r = api.import_sample(filename="../../../outside.json")
    assert r.status_code == 201
    assert not (tmp_path.parent / "outside.json").exists()
    assert [p.parent for p in (tmp_path / "uploads").iterdir()] == [tmp_path / "uploads"]
    assert "uploads" not in r.text and str(tmp_path) not in r.text  # no internal paths leaked


def test_malformed_file_recorded_as_failed_import(api: Api) -> None:
    r = api.import_sample(data=b"{not json")
    assert r.status_code == 201
    assert r.json()["status"] == "failed" and "invalid JSON" in r.json()["summary"]["error"]
    events = api.client.get(
        "/api/v1/audit-events", headers=api.h("admin"), params={"action": "import.failed"}
    ).json()
    assert events["total"] == 1


def test_import_into_missing_project(api: Api) -> None:
    api.ids["project"] = 9999
    assert api.import_sample().status_code == 404


def test_frame_endpoint(api: Api) -> None:
    vid = api.import_sample().json()["dataset_version_id"]
    r = api.client.get(f"/api/v1/dataset-versions/{vid}/frames/5", headers=api.h("viewer"))
    assert r.status_code == 200
    body = r.json()
    assert 25 not in body["frame_indices"] and len(body["frame_indices"]) == 39
    assert "car-03-ghost" in {o["object_id"] for o in body["objects"]}
    assert (
        api.client.get(
            f"/api/v1/dataset-versions/{vid}/frames/25", headers=api.h("viewer")
        ).status_code
        == 404
    )


def test_frame_indices(api: Api) -> None:
    vid = api.import_sample().json()["dataset_version_id"]
    r = api.client.get(f"/api/v1/dataset-versions/{vid}/frame-indices", headers=api.h("viewer"))
    assert r.status_code == 200
    assert r.json()[:3] == [0, 1, 2] and 25 not in r.json() and len(r.json()) == 39
    missing = api.client.get("/api/v1/dataset-versions/999/frame-indices", headers=api.h("viewer"))
    assert missing.status_code == 404


def test_dataset_summary(api: Api) -> None:
    api.import_sample()
    ds_id = api.client.get("/api/v1/datasets", headers=api.h("viewer")).json()["items"][0]["id"]
    s = api.client.get(f"/api/v1/datasets/{ds_id}/summary", headers=api.h("viewer")).json()
    assert s["classes"]["traffic_cone"] > 0 and s["last_import"]["status"] == "succeeded"


# QA runs and findings -------------------------------------------------------------------------
def test_qa_run_counts_and_determinism(api: Api) -> None:
    r1 = api.run_qa()
    r2 = api.run_qa()
    assert r1["counts"]["total"] == r2["counts"]["total"] == 17
    assert r1["counts"]["frames_with_findings"] == 17  # each finding is on a distinct frame

    def keys(run_id: int) -> list[tuple[str, int, str]]:
        items = api.client.get(
            "/api/v1/findings", headers=api.h("viewer"), params={"run_id": run_id, "page_size": 200}
        ).json()["items"]
        return [(f["rule_id"], f["frame_index"], f["object_key"]) for f in items]

    assert keys(r1["id"]) == keys(r2["id"])


def test_findings_pagination_and_filters(api: Api) -> None:
    run = api.run_qa()
    p1 = api.client.get(
        "/api/v1/findings", headers=api.h("viewer"), params={"run_id": run["id"], "page_size": 5}
    ).json()
    p4 = api.client.get(
        "/api/v1/findings",
        headers=api.h("viewer"),
        params={"run_id": run["id"], "page_size": 5, "page": 4},
    ).json()
    assert p1["total"] == 17 and len(p1["items"]) == 5 and len(p4["items"]) == 2
    errors = api.client.get(
        "/api/v1/findings",
        headers=api.h("viewer"),
        params={"run_id": run["id"], "severity": "error"},
    ).json()
    assert errors["total"] == 6 and {f["severity"] for f in errors["items"]} == {"error"}
    assert (
        api.client.get(
            "/api/v1/findings", headers=api.h("viewer"), params={"page_size": 500}
        ).status_code
        == 422
    )
    assert (
        api.client.get(
            "/api/v1/findings", headers=api.h("viewer"), params={"severity": "bogus"}
        ).status_code
        == 422
    )


def _first_finding(api: Api) -> int:
    run = api.run_qa()
    fid: int = api.client.get(
        "/api/v1/findings", headers=api.h("reviewer"), params={"run_id": run["id"]}
    ).json()["items"][0]["id"]
    return fid


def test_status_workflow_and_history(api: Api) -> None:
    fid = _first_finding(api)
    url = f"/api/v1/findings/{fid}/status"
    h = api.h("reviewer")
    assert api.client.patch(url, headers=h, json={"to_status": "accepted"}).status_code == 409
    for s in ("in_review", "accepted", "fixed"):
        r = api.client.patch(url, headers=h, json={"to_status": s})
        assert r.status_code == 200 and r.json()["status"] == s
    assert api.client.patch(url, headers=h, json={"to_status": "in_review"}).status_code == 409
    detail = api.client.get(f"/api/v1/findings/{fid}", headers=h).json()
    assert [(x["from_status"], x["to_status"]) for x in detail["reviews"]] == [
        ("new", "in_review"),
        ("in_review", "accepted"),
        ("accepted", "fixed"),
    ]
    events = api.client.get(
        "/api/v1/audit-events", headers=api.h("admin"), params={"action": "finding.status_changed"}
    ).json()
    assert events["total"] == 3


def test_waive_requires_reason(api: Api) -> None:
    fid = _first_finding(api)
    url = f"/api/v1/findings/{fid}/status"
    h = api.h("reviewer")
    assert api.client.patch(url, headers=h, json={"to_status": "waived"}).status_code == 422
    assert (
        api.client.patch(url, headers=h, json={"to_status": "waived", "reason": "  "}).status_code
        == 422
    )
    r = api.client.patch(
        url, headers=h, json={"to_status": "waived", "reason": "known sensor artefact"}
    )
    assert r.status_code == 200 and r.json()["waive_reason"] == "known sensor artefact"


def test_reject_marks_false_positive_and_can_reopen(api: Api) -> None:
    fid = _first_finding(api)
    url = f"/api/v1/findings/{fid}/status"
    h = api.h("reviewer")
    api.client.patch(url, headers=h, json={"to_status": "in_review"})
    r = api.client.patch(url, headers=h, json={"to_status": "rejected", "reason": "not an error"})
    assert r.json()["is_false_positive"] is True
    assert api.client.patch(url, headers=h, json={"to_status": "in_review"}).status_code == 200


def test_assign_and_comment(api: Api) -> None:
    fid = _first_finding(api)
    h = api.h("reviewer")
    users = {u["email"]: u["id"] for u in api.client.get("/api/v1/auth/users", headers=h).json()}
    r = api.client.patch(
        f"/api/v1/findings/{fid}", headers=h, json={"assignee_id": users["annotator@demo.local"]}
    )
    assert r.json()["assignee_id"] == users["annotator@demo.local"]
    assert (
        api.client.patch(
            f"/api/v1/findings/{fid}", headers=h, json={"assignee_id": 9999}
        ).status_code
        == 422
    )
    c = api.client.post(
        f"/api/v1/findings/{fid}/comments",
        headers=api.h("annotator"),
        json={"body": "Fixed in re-annotation batch 3."},
    )
    assert c.status_code == 201
    assert (
        api.client.post(
            f"/api/v1/findings/{fid}/comments", headers=api.h("viewer"), json={"body": "hi"}
        ).status_code
        == 403
    )
    dash = api.client.get("/api/v1/dashboard", headers=api.h("viewer")).json()
    assert dash["reviewer_workload"] == {"annotator@demo.local": 1}


# Reports --------------------------------------------------------------------------------------
def test_reports_match_filters_and_include_versions(api: Api) -> None:
    run = api.run_qa()
    params = {"severity": "warning"}
    listed = api.client.get(
        "/api/v1/findings",
        headers=api.h("viewer"),
        params={**params, "run_id": run["id"], "page_size": 200},
    ).json()
    j = api.client.get(
        f"/api/v1/reports/{run['id']}", headers=api.h("viewer"), params={**params, "format": "json"}
    ).json()
    assert j["report"]["rule_set_version"] == 1 and j["report"]["dataset_version_no"] == 1
    assert j["report"]["filters"] == {"run_id": run["id"], "severity": "warning"}
    assert [f["id"] for f in j["findings"]] == [f["id"] for f in listed["items"]]
    c = api.client.get(
        f"/api/v1/reports/{run['id']}", headers=api.h("viewer"), params={**params, "format": "csv"}
    )
    assert c.headers["content-type"].startswith("text/csv")
    rows = [r for r in csv.reader(io.StringIO(c.text)) if r and not r[0].startswith("#")]
    assert len(rows) - 1 == listed["total"]
    assert api.client.get("/api/v1/reports/999", headers=api.h("viewer")).status_code == 404


def test_csv_formula_injection_neutralised() -> None:
    assert safe_cell('=HYPERLINK("x")') == '\'=HYPERLINK("x")'
    assert safe_cell("+1") == "'+1" and safe_cell("@x") == "'@x"
    assert safe_cell("car") == "car" and safe_cell(5) == 5


# Rule sets ------------------------------------------------------------------------------------
def test_rule_set_versioning(api: Api) -> None:
    current = api.client.get("/api/v1/rule-sets", headers=api.h("admin")).json()[0]
    rules = {
        r["rule_id"]: {"enabled": r["enabled"], "severity": r["severity"], "params": r["params"]}
        for r in current["rules"]
    }
    rules["QA-012"]["enabled"] = False
    body = {"name": "default", "config": current["config"], "rules": rules}
    r = api.client.post("/api/v1/rule-sets", headers=api.h("admin"), json=body)
    assert r.status_code == 201 and r.json()["version_no"] == 2
    assert (
        api.client.post("/api/v1/rule-sets", headers=api.h("reviewer"), json=body).status_code
        == 403
    )
    bad = {**body, "rules": {"QA-999": {"severity": "error"}}}
    assert api.client.post("/api/v1/rule-sets", headers=api.h("admin"), json=bad).status_code == 422
    # v1 unchanged and v2 really disables QA-012
    imp = api.import_sample().json()
    run = api.client.post(
        "/api/v1/qa-runs",
        headers=api.h("admin"),
        json={"dataset_version_id": imp["dataset_version_id"], "rule_set_id": r.json()["id"]},
    ).json()
    assert "QA-012" not in run["counts"]["by_rule"] and run["counts"]["total"] == 15


# Ops ------------------------------------------------------------------------------------------
def test_dashboard_and_security_headers(api: Api) -> None:
    api.run_qa()
    r = api.client.get("/api/v1/dashboard", headers=api.h("viewer"))
    d = r.json()
    assert d["run"]["by_rule"]["QA-009"] == 2 and d["total_objects"] > 0
    assert "not an industry accuracy metric" in d["run"]["heuristic_note"]
    assert r.headers["X-Content-Type-Options"] == "nosniff" and "X-Request-ID" in r.headers


def test_audit_trail_covers_key_actions(api: Api) -> None:
    run = api.run_qa()
    api.client.get(f"/api/v1/reports/{run['id']}", headers=api.h("viewer"))
    actions = {
        e["action"]
        for e in api.client.get(
            "/api/v1/audit-events", headers=api.h("admin"), params={"page_size": 200}
        ).json()["items"]
    }
    assert {"auth.login", "import.succeeded", "qa_run.completed", "report.exported"} <= actions


def test_no_internal_paths_in_any_dataset_response(api: Api) -> None:
    api.import_sample()
    text = json.dumps(api.client.get("/api/v1/datasets", headers=api.h("viewer")).json())
    assert "stored_path" not in text and "uploads" not in text
    assert SAMPLE_JSON  # fixture sanity
