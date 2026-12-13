"""Security hardening checks (Phase 6): headers, error hygiene, CORS, leaks, uploads, config."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.logging import JsonFormatter
from app.main import app
from tests.api_fixtures import Api

STRONG = "x" * 40


def test_security_headers_on_api_responses() -> None:
    r = TestClient(app).get("/api/v1/auth/me")
    assert r.status_code == 401
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Referrer-Policy"] == "no-referrer"
    assert "default-src 'none'" in r.headers["Content-Security-Policy"]
    assert len(r.headers["X-Request-ID"]) == 12
    # Swagger UI needs scripts, so its own pages are exempt from the API's strict CSP.
    assert "Content-Security-Policy" not in TestClient(app).get("/docs").headers


def test_unhandled_error_is_generic_and_traceable() -> None:
    def boom() -> None:
        raise RuntimeError("db at /srv/secret/path failed with password=hunter2")

    app.add_api_route("/__boom", boom)
    try:
        r = TestClient(app, raise_server_exceptions=False).get("/__boom")
    finally:
        app.router.routes[:] = [
            rt for rt in app.router.routes if getattr(rt, "path", None) != "/__boom"
        ]
    assert r.status_code == 500
    assert r.json() == {"detail": "Internal server error", "request_id": r.headers["X-Request-ID"]}
    assert "secret" not in r.text and "hunter2" not in r.text


@pytest.mark.parametrize(
    ("origin", "allowed"), [("http://localhost:5173", True), ("https://evil.example", False)]
)
def test_cors_allows_only_configured_origins(origin: str, allowed: bool) -> None:
    r = TestClient(app).options(
        "/api/v1/auth/login",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )
    assert (r.headers.get("access-control-allow-origin") == origin) is allowed


def test_no_hashes_paths_or_secrets_in_responses(api: Api, tmp_path: Path) -> None:
    imp = api.import_sample()
    assert imp.status_code == 201
    h = api.h("admin")
    bodies = [
        api.client.get(url, headers=h).text
        for url in (
            "/api/v1/auth/me",
            "/api/v1/auth/users",
            f"/api/v1/datasets?project_id={api.ids['project']}",
            f"/api/v1/import-runs/{imp.json()['id']}",
            "/api/v1/audit-events?page_size=200",
        )
    ]
    blob = "\n".join(bodies)
    for needle in ("$argon2", "password_hash", "stored_path", str(tmp_path), "uploads"):
        assert needle not in blob, needle
    assert get_settings().jwt_secret.get_secret_value() not in blob


def test_binary_upload_rejected_before_storage(api: Api) -> None:
    r = api.import_sample(data=b"PK\x03\x04\x00\x00binary", filename="evil.json")
    assert r.status_code == 415 and "binary" in r.json()["detail"]
    uploads = get_settings().uploads_dir
    assert not uploads.exists() or not any(uploads.iterdir())


def test_review_history_and_audit_are_append_only() -> None:
    paths: dict[str, dict[str, object]] = app.openapi()["paths"]
    methods = {(m.upper(), p) for p, ops in paths.items() for m in ops}
    assert len(methods) > 20  # sanity: the whole API is listed
    assert not {m for m, _ in methods} & {"DELETE", "PUT"}
    assert {p for m, p in methods if m == "PATCH"} == {
        "/api/v1/findings/{finding_id}",
        "/api/v1/findings/{finding_id}/status",
    }


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({}, "JWT_SECRET"),
        ({"jwt_secret": "short-secret"}, "JWT_SECRET"),
        ({"jwt_secret": STRONG, "cors_origins": ["*"]}, "CORS_ORIGINS"),
    ],
)
def test_production_refuses_weak_settings(overrides: dict[str, object], message: str) -> None:
    kwargs: dict[str, object] = {"jwt_secret": "change-me-in-env", **overrides}
    with pytest.raises(ValidationError, match=message):
        Settings(app_env="production", _env_file=None, **kwargs)  # type: ignore[arg-type]


def test_production_accepts_strong_settings() -> None:
    s = Settings(app_env="production", _env_file=None, jwt_secret=STRONG)  # type: ignore[arg-type]
    assert s.app_env == "production"


def test_request_logs_are_json_and_never_contain_tokens(
    api: Api, caplog: pytest.LogCaptureFixture
) -> None:
    token = api.token("reviewer")
    with caplog.at_level(logging.INFO, logger="app"):
        api.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    records = [r for r in caplog.records if r.name == "app" and r.getMessage() == "request"]
    assert records
    line = json.loads(JsonFormatter().format(records[-1]))
    assert line["path"] == "/api/v1/auth/me" and line["status"] == 200 and line["request_id"]
    assert token not in caplog.text and "Authorization" not in caplog.text


@pytest.mark.parametrize(
    "url",
    [
        "postgres://u:p@ep-x.neon.tech/db?sslmode=require",
        "postgresql://u:p@ep-x.neon.tech/db?sslmode=require",
        "postgresql+psycopg://u:p@ep-x.neon.tech/db?sslmode=require",
    ],
)
def test_hosted_database_urls_use_psycopg3(url: str) -> None:
    s = Settings(database_url=url, _env_file=None)  # type: ignore[call-arg]
    assert s.database_url == "postgresql+psycopg://u:p@ep-x.neon.tech/db?sslmode=require"
