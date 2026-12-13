"""Shared finding filters so the list API and exports use identical logic (REQ-025)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Select, select

from app.db.models import QaFinding


@dataclass(frozen=True)
class FindingFilters:
    run_id: int | None = None
    severity: str | None = None
    rule_id: str | None = None
    class_name: str | None = None
    status: str | None = None
    frame_index: int | None = None
    assignee_id: int | None = None

    def as_dict(self) -> dict[str, object]:
        return {k: v for k, v in self.__dict__.items() if v is not None}


def apply(filters: FindingFilters) -> Select[QaFinding]:
    q = select(QaFinding)
    for col, val in (
        (QaFinding.qa_run_id, filters.run_id),
        (QaFinding.severity, filters.severity),
        (QaFinding.rule_id, filters.rule_id),
        (QaFinding.class_name, filters.class_name),
        (QaFinding.status, filters.status),
        (QaFinding.frame_index, filters.frame_index),
        (QaFinding.assignee_id, filters.assignee_id),
    ):
        if val is not None:
            q = q.where(col == val)
    return q.order_by(
        QaFinding.frame_index.nulls_first(), QaFinding.object_key, QaFinding.rule_id, QaFinding.id
    )
