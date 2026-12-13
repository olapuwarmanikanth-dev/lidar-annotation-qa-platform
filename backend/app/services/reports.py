"""CSV / JSON exports with provenance (REQ-025).

CSV cells are protected against spreadsheet formula injection.
"""

from __future__ import annotations

import csv
import io
import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Dataset, DatasetVersion, QaFinding, QaRuleSet, QaRun
from app.services import findings_query
from app.services.imports import NotFound

FIELDS = [
    "id",
    "rule_id",
    "severity",
    "status",
    "frame_index",
    "object_key",
    "track_key",
    "class_name",
    "measured_value",
    "threshold",
    "explanation",
    "suggested_action",
    "is_heuristic",
    "is_false_positive",
    "assignee_id",
    "waive_reason",
]
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value: Any) -> Any:
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def build_report(
    db: Session, run_id: int, filters: findings_query.FindingFilters
) -> tuple[dict[str, Any], list[QaFinding]]:
    run = db.get(QaRun, run_id)
    if run is None:
        raise NotFound("QA run not found")
    version = db.get(DatasetVersion, run.dataset_version_id)
    rule_set = db.get(QaRuleSet, run.rule_set_id)
    assert version is not None and rule_set is not None
    dataset = db.get(Dataset, version.dataset_id)
    assert dataset is not None
    scoped = findings_query.FindingFilters(**{**filters.__dict__, "run_id": run_id})
    findings = list(db.scalars(findings_query.apply(scoped)))
    meta = {
        "run_id": run.id,
        "dataset": dataset.name,
        "dataset_is_synthetic": dataset.is_synthetic,
        "dataset_version_id": version.id,
        "dataset_version_no": version.version_no,
        "source_sha256": version.source_sha256,
        "rule_set": rule_set.name,
        "rule_set_version": rule_set.version_no,
        "engine_version": run.engine_version,
        "filters": scoped.as_dict(),
        "generated_at": datetime.now(UTC).isoformat(),
        "finding_count": len(findings),
    }
    return meta, findings


def to_json(meta: dict[str, Any], findings: list[QaFinding]) -> str:
    return json.dumps(
        {"report": meta, "findings": [{k: getattr(f, k) for k in FIELDS} for f in findings]},
        indent=2,
        default=str,
    )


def to_csv(meta: dict[str, Any], findings: list[QaFinding]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    for key in (
        "run_id",
        "dataset",
        "dataset_version_no",
        "rule_set",
        "rule_set_version",
        "engine_version",
        "generated_at",
        "finding_count",
    ):
        w.writerow([f"# {key}", safe_cell(str(meta[key]))])
    w.writerow(["# filters", safe_cell(json.dumps(meta["filters"]))])
    w.writerow(FIELDS)
    for f in findings:
        w.writerow([safe_cell(getattr(f, k)) for k in FIELDS])
    return buf.getvalue()
