"""QA run orchestration and rule-set versioning."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from app.db.models import (
    Annotation,
    DatasetVersion,
    QaFinding,
    QaRule,
    QaRuleSet,
    QaRun,
    Track,
    User,
)
from app.db.models import Frame as FrameRow
from app.qa import engine
from app.qa.rules import RULES
from app.qa.types import Frame, Obj, RuleSetSpec, RuleSpec
from app.services import audit
from app.services.imports import NotFound


def load_frames(db: Session, dataset_version_id: int) -> list[Frame]:
    rows = db.execute(
        select(FrameRow.frame_index, FrameRow.timestamp_us, Annotation, Track.track_key)
        .join(Annotation, Annotation.frame_id == FrameRow.id, isouter=True)
        .join(Track, Track.id == Annotation.track_id, isouter=True)
        .where(FrameRow.dataset_version_id == dataset_version_id)
        .order_by(FrameRow.frame_index, Annotation.id)
    ).all()
    frames: dict[int, tuple[int, list[Obj]]] = {}
    for idx, ts, a, track_key in rows:
        objs = frames.setdefault(idx, (ts, []))[1]
        if a is not None:
            objs.append(
                Obj(
                    object_id=a.object_key,
                    track_id=track_key,
                    class_name=a.class_name,
                    cx=a.cx,
                    cy=a.cy,
                    cz=a.cz,
                    length=a.length,
                    width=a.width,
                    height=a.height,
                    yaw=a.yaw,
                    confidence=a.confidence,
                    attributes=dict(a.attributes or {}),
                )
            )
    return [Frame(i, ts, tuple(objs)) for i, (ts, objs) in sorted(frames.items())]


def ruleset_spec(rule_set: QaRuleSet) -> RuleSetSpec:
    return RuleSetSpec(
        config=dict(rule_set.config),
        rules={r.rule_id: RuleSpec(r.enabled, r.severity, dict(r.params)) for r in rule_set.rules},
    )


def execute(db: Session, user: User, dataset_version_id: int, rule_set_id: int) -> QaRun:
    version = db.get(DatasetVersion, dataset_version_id)
    rule_set = db.get(QaRuleSet, rule_set_id)
    if version is None or rule_set is None:
        raise NotFound("dataset version or rule set not found")

    run = QaRun(
        dataset_version_id=version.id,
        rule_set_id=rule_set.id,
        engine_version=engine.ENGINE_VERSION,
        status="running",
        started_by=user.id,
    )
    db.add(run)
    db.flush()

    findings = engine.run(load_frames(db, version.id), ruleset_spec(rule_set))
    if findings:
        db.execute(
            insert(QaFinding),
            [
                {
                    "qa_run_id": run.id,
                    "rule_id": f.rule_id,
                    "severity": f.severity,
                    "frame_index": f.frame_index,
                    "object_key": f.object_key,
                    "track_key": f.track_key,
                    "class_name": f.class_name,
                    "measured_value": f.measured_value[:255],
                    "threshold": f.threshold[:255],
                    "explanation": f.explanation,
                    "suggested_action": f.suggested_action,
                    "is_heuristic": f.is_heuristic,
                    "status": "new",
                }
                for f in findings
            ],
        )
    frames_with_findings = {f.frame_index for f in findings if f.frame_index is not None}
    run.counts = {
        "total": len(findings),
        "by_severity": dict(sorted(Counter(f.severity for f in findings).items())),
        "by_rule": dict(sorted(Counter(f.rule_id for f in findings).items())),
        "frames": version.frame_count,
        "frames_with_findings": len(frames_with_findings),
        "frame_pass_rate": round(1 - len(frames_with_findings) / max(version.frame_count, 1), 4),
    }
    run.status = "succeeded"
    run.finished_at = datetime.now(UTC)
    audit.record(
        db,
        user.id,
        "qa_run.completed",
        "qa_run",
        run.id,
        {
            "dataset_version_id": version.id,
            "rule_set_id": rule_set.id,
            "rule_set_version": rule_set.version_no,
            "findings": len(findings),
        },
    )
    db.commit()
    return run


class InvalidRuleSet(ValueError):
    pass


def create_rule_set_version(
    db: Session, user: User, name: str, config: dict[str, Any], rules: dict[str, dict[str, Any]]
) -> QaRuleSet:
    """Rule sets are immutable; every edit creates name@version_no+1 (REQ-020)."""
    unknown = set(rules) - set(RULES)
    if unknown:
        raise InvalidRuleSet(f"unknown rule ids: {sorted(unknown)}")
    next_no = (
        db.scalar(select(func.max(QaRuleSet.version_no)).where(QaRuleSet.name == name)) or 0
    ) + 1
    rs = QaRuleSet(name=name, version_no=next_no, config=config, created_by=user.id)
    db.add(rs)
    db.flush()
    for rule_id, spec in sorted(rules.items()):
        db.add(
            QaRule(
                rule_set_id=rs.id,
                rule_id=rule_id,
                enabled=bool(spec.get("enabled", True)),
                severity=spec["severity"],
                params=spec.get("params", {}),
            )
        )
    audit.record(
        db, user.id, "rule_set.created", "qa_rule_set", rs.id, {"name": name, "version_no": next_no}
    )
    db.commit()
    db.refresh(rs)
    return rs
