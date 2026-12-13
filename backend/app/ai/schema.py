"""Strict output contract for AI triage suggestions."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SuggestedStatus = Literal["accepted", "rejected", "in_review"]
Confidence = Literal["low", "medium", "high"]

MAX_RATIONALE_CHARS = 800
MAX_EVIDENCE_REFS = 10


class SuggestionPayload(BaseModel):
    """What a provider must return. Anything else is rejected, never repaired."""

    model_config = ConfigDict(extra="forbid")

    suggested_status: SuggestedStatus
    likely_false_positive: bool
    confidence: Confidence
    rationale: str = Field(min_length=1, max_length=MAX_RATIONALE_CHARS)
    evidence_refs: list[str] = Field(default_factory=list, max_length=MAX_EVIDENCE_REFS)


# JSON Schema sent to the model as a structured-output format. Kept to the subset that
# structured outputs accept (enums, required, additionalProperties: false); length limits
# are enforced afterwards by SuggestionPayload.
OUTPUT_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "suggested_status": {"type": "string", "enum": ["accepted", "rejected", "in_review"]},
        "likely_false_positive": {"type": "boolean"},
        "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
        "rationale": {"type": "string"},
        "evidence_refs": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "suggested_status",
        "likely_false_positive",
        "confidence",
        "rationale",
        "evidence_refs",
    ],
    "additionalProperties": False,
}
