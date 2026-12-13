"""Dashboard aggregates and the audit log (REQ-024, REQ-034)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, PageParams, require_roles
from app.api.schemas import AuditEventOut, PageOut
from app.db.models import AuditEvent, DatasetVersion, QaFinding, QaRun, User

router = APIRouter(prefix="/api/v1", tags=["dashboard"])


@router.get("/dashboard")
def dashboard(db: DbSession, _: CurrentUser, run_id: int | None = None) -> dict[str, Any]:
    latest = (
        db.get(QaRun, run_id)
        if run_id is not None
        else db.scalar(select(QaRun).order_by(QaRun.id.desc()).limit(1))
    )
    out: dict[str, Any] = {
        "total_objects": db.scalar(select(func.coalesce(func.sum(DatasetVersion.object_count), 0))),
        "dataset_versions": db.scalar(select(func.count()).select_from(DatasetVersion)),
        "qa_runs": db.scalar(select(func.count()).select_from(QaRun)),
        "run": None,
    }
    if latest is None:
        return out

    def grouped(col: Any) -> dict[str, int]:
        rows = db.execute(
            select(col, func.count())
            .where(QaFinding.qa_run_id == latest.id)
            .group_by(col)
            .order_by(col)
        ).all()
        return {str(k): int(v) for k, v in rows}

    workload = db.execute(
        select(User.email, func.count())
        .join(QaFinding, QaFinding.assignee_id == User.id)
        .where(QaFinding.status.in_(("new", "in_review", "accepted")))
        .group_by(User.email)
        .order_by(User.email)
    ).all()
    trend = db.execute(
        select(QaRun.id, QaRun.dataset_version_id, QaRun.counts, QaRun.started_at)
        .order_by(QaRun.id.desc())
        .limit(20)
    ).all()
    out["run"] = {
        "id": latest.id,
        "dataset_version_id": latest.dataset_version_id,
        "counts": latest.counts,
        "by_severity": grouped(QaFinding.severity),
        "by_rule": grouped(QaFinding.rule_id),
        "by_class": grouped(QaFinding.class_name),
        "by_status": grouped(QaFinding.status),
        "heuristic_note": "Frame pass rate = share of frames with no findings under this rule set. "
        "It is a review aid, not an industry accuracy metric.",
    }
    out["reviewer_workload"] = {email: int(n) for email, n in workload}
    out["trend"] = [
        {
            "run_id": r.id,
            "dataset_version_id": r.dataset_version_id,
            "total": (r.counts or {}).get("total", 0),
            "frame_pass_rate": (r.counts or {}).get("frame_pass_rate"),
            "started_at": r.started_at,
        }
        for r in reversed(trend)
    ]
    return out


@router.get("/audit-events", response_model=PageOut[AuditEventOut])
def audit_events(
    db: DbSession,
    _: Annotated[User, Depends(require_roles("admin"))],
    page: PageParams,
    entity_type: str | None = None,
    action: str | None = None,
) -> dict[str, object]:
    q = select(AuditEvent)
    if entity_type:
        q = q.where(AuditEvent.entity_type == entity_type)
    if action:
        q = q.where(AuditEvent.action == action)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(q.order_by(AuditEvent.id.desc()).offset(page.offset).limit(page.page_size))
    return {"items": list(items), "total": total, "page": page.page, "page_size": page.page_size}
