"""Finding review state machine (REQ-022, REQ-023)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.db.models import Comment, QaFinding, Review, User
from app.services import audit

TRANSITIONS: dict[str, set[str]] = {
    "new": {"in_review", "waived"},
    "in_review": {"accepted", "rejected", "waived"},
    "accepted": {"fixed"},
    "rejected": {"in_review"},
    "fixed": set(),
    "waived": set(),
}


class InvalidTransition(ValueError):
    pass


class ReasonRequired(ValueError):
    pass


def change_status(
    db: Session, finding: QaFinding, to_status: str, actor: User, reason: str | None
) -> QaFinding:
    reason = (reason or "").strip() or None
    if to_status not in TRANSITIONS.get(finding.status, set()):
        raise InvalidTransition(f"cannot move from '{finding.status}' to '{to_status}'")
    if to_status == "waived" and not reason:
        raise ReasonRequired("waiving a finding requires a reason")
    from_status = finding.status
    finding.status = to_status
    finding.updated_at = datetime.now(UTC)
    if to_status == "waived":
        finding.waive_reason = reason
    if to_status == "rejected":
        finding.is_false_positive = True
    db.add(
        Review(
            finding_id=finding.id,
            from_status=from_status,
            to_status=to_status,
            reason=reason,
            actor_id=actor.id,
        )
    )
    audit.record(
        db,
        actor.id,
        "finding.status_changed",
        "qa_finding",
        finding.id,
        {"from": from_status, "to": to_status, "reason": reason},
    )
    db.commit()
    return finding


def update_fields(
    db: Session,
    finding: QaFinding,
    actor: User,
    assignee_id: int | None,
    is_false_positive: bool | None,
    clear_assignee: bool = False,
) -> QaFinding:
    changes: dict[str, object] = {}
    if clear_assignee or assignee_id is not None:
        finding.assignee_id = None if clear_assignee else assignee_id
        changes["assignee_id"] = finding.assignee_id
    if is_false_positive is not None:
        finding.is_false_positive = is_false_positive
        changes["is_false_positive"] = is_false_positive
    finding.updated_at = datetime.now(UTC)
    audit.record(db, actor.id, "finding.updated", "qa_finding", finding.id, changes)
    db.commit()
    return finding


def add_comment(db: Session, finding: QaFinding, author: User, body: str) -> Comment:
    c = Comment(finding_id=finding.id, author_id=author.id, body=body)
    db.add(c)
    audit.record(db, author.id, "finding.commented", "qa_finding", finding.id, {})
    db.commit()
    return c
