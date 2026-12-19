from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")
FindingStatus = Literal["new", "in_review", "accepted", "rejected", "fixed", "waived"]
Severity = Literal["info", "warning", "error", "critical"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PageOut(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - token type label, not a secret
    expires_in: int


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    is_guest: bool = False


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)


class ProjectOut(ORM):
    id: int
    name: str
    description: str
    created_at: datetime


class DatasetVersionOut(ORM):
    id: int
    version_no: int
    source_filename: str
    source_sha256: str
    source_format: str
    importer_version: str
    frame_count: int
    object_count: int
    created_at: datetime


class DatasetOut(ORM):
    id: int
    project_id: int
    name: str
    is_synthetic: bool
    created_at: datetime
    latest_version: DatasetVersionOut | None = None


class ImportRunOut(ORM):
    id: int
    dataset_id: int
    dataset_version_id: int | None
    status: str
    summary: dict[str, Any]
    started_at: datetime
    finished_at: datetime | None


class DatasetSummaryOut(BaseModel):
    dataset: DatasetOut
    versions: list[DatasetVersionOut]
    classes: dict[str, int]
    last_import: ImportRunOut | None


class AnnotationOut(BaseModel):
    object_id: str
    track_id: str | None
    class_name: str
    center: tuple[float, float, float]
    size: tuple[float, float, float]
    yaw: float
    confidence: float | None
    attributes: dict[str, Any]


class FrameOut(BaseModel):
    dataset_version_id: int
    frame_index: int
    timestamp_us: int
    frame_indices: list[int]
    objects: list[AnnotationOut]


class RuleOut(ORM):
    rule_id: str
    enabled: bool
    severity: str
    params: dict[str, Any]


class RuleSetOut(ORM):
    id: int
    name: str
    version_no: int
    config: dict[str, Any]
    is_active: bool
    created_at: datetime
    rules: list[RuleOut]


class RuleIn(BaseModel):
    enabled: bool = True
    severity: Severity
    params: dict[str, Any] = Field(default_factory=dict)


class RuleSetIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    config: dict[str, Any]
    rules: dict[str, RuleIn]


class QaRunIn(BaseModel):
    dataset_version_id: int
    rule_set_id: int


class QaRunOut(ORM):
    id: int
    dataset_version_id: int
    rule_set_id: int
    engine_version: str
    status: str
    counts: dict[str, Any]
    started_at: datetime
    finished_at: datetime | None


class FindingOut(ORM):
    id: int
    qa_run_id: int
    rule_id: str
    severity: str
    frame_index: int | None
    object_key: str | None
    track_key: str | None
    class_name: str | None
    measured_value: str
    threshold: str
    explanation: str
    suggested_action: str
    is_heuristic: bool
    status: str
    assignee_id: int | None
    is_false_positive: bool
    waive_reason: str | None
    updated_at: datetime


class StatusIn(BaseModel):
    to_status: FindingStatus
    reason: str | None = Field(default=None, max_length=2000)


class FindingPatchIn(BaseModel):
    assignee_id: int | None = None
    clear_assignee: bool = False
    is_false_positive: bool | None = None


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class CommentOut(ORM):
    id: int
    finding_id: int
    author_id: int
    body: str
    created_at: datetime


class ReviewOut(ORM):
    id: int
    from_status: str
    to_status: str
    reason: str | None
    actor_id: int
    created_at: datetime


class FindingDetailOut(FindingOut):
    reviews: list[ReviewOut]
    comments: list[CommentOut]


class AuditEventOut(ORM):
    id: int
    actor_id: int | None
    action: str
    entity_type: str
    entity_id: str
    details: dict[str, Any]
    created_at: datetime


class AiStatusOut(BaseModel):
    enabled: bool
    provider: str
    model: str | None


class AiSuggestionOut(ORM):
    id: int
    finding_id: int
    provider: str
    model: str
    suggested_status: Literal["accepted", "rejected", "in_review"]
    likely_false_positive: bool
    confidence: Literal["low", "medium", "high"]
    rationale: str
    evidence_refs: list[str]
    latency_ms: int
    input_tokens: int | None
    output_tokens: int | None
    decision: Literal["pending", "accepted", "dismissed"]
    decided_by: int | None
    created_at: datetime


class AiDecisionIn(BaseModel):
    accept: bool
