"""Create AI suggestions and apply them only on an explicit reviewer decision."""

from __future__ import annotations

import logging
import time

from sqlalchemy.orm import Session

from app.ai import context
from app.ai.providers import Provider, ProviderError
from app.db.models import AiSuggestion, QaFinding, User
from app.services import audit, review

logger = logging.getLogger("app.ai")


class AlreadyDecided(ValueError):
    pass


def create_suggestion(
    db: Session, provider: Provider, finding: QaFinding, actor: User
) -> AiSuggestion:
    ctx = context.build(db, finding)
    started = time.perf_counter()
    try:
        result = provider.suggest(ctx)
    finally:
        latency_ms = int((time.perf_counter() - started) * 1000)
    payload = result.payload
    outside = [r for r in payload.evidence_refs if r not in ctx.allowed_refs]
    # Prompt content is never logged; provider, model, latency and token counts are.
    log = {
        "finding_id": finding.id,
        "provider": result.provider,
        "model": result.model,
        "latency_ms": latency_ms,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
    }
    if outside:
        logger.warning("ai suggestion rejected: evidence outside context", extra={"ai": log})
        raise ProviderError("The suggestion cited evidence that is not in the finding's context")
    logger.info("ai suggestion created", extra={"ai": log})

    s = AiSuggestion(
        finding_id=finding.id,
        provider=result.provider,
        model=result.model[:64],
        suggested_status=payload.suggested_status,
        likely_false_positive=payload.likely_false_positive,
        confidence=payload.confidence,
        rationale=payload.rationale,
        evidence_refs=payload.evidence_refs,
        latency_ms=latency_ms,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
    )
    db.add(s)
    db.flush()
    audit.record(
        db,
        actor.id,
        "ai.suggestion_created",
        "qa_finding",
        finding.id,
        {
            "suggestion_id": s.id,
            "provider": s.provider,
            "model": s.model,
            "suggested_status": s.suggested_status,
        },
    )
    db.commit()
    return s


def _path(current: str, target: str) -> list[str]:
    """Shortest legal route through the review state machine (at most two steps)."""
    if current == target:
        return []
    if target in review.TRANSITIONS.get(current, set()):
        return [target]
    if (
        "in_review" in review.TRANSITIONS.get(current, set())
        and target in review.TRANSITIONS["in_review"]
    ):
        return ["in_review", target]
    raise review.InvalidTransition(
        f"cannot apply '{target}' to a finding that is '{current}'; decide it manually"
    )


def decide(db: Session, suggestion: AiSuggestion, accept: bool, actor: User) -> AiSuggestion:
    if suggestion.decision != "pending":
        raise AlreadyDecided(f"suggestion already {suggestion.decision}")
    finding = db.get(QaFinding, suggestion.finding_id)
    assert finding is not None
    applied: list[str] = []
    if accept:
        steps = _path(finding.status, suggestion.suggested_status)  # validate before writing
        reason = f"AI suggestion #{suggestion.id} accepted by reviewer"
        for step in steps:
            review.change_status(db, finding, step, actor, reason)  # audited + committed
            applied.append(step)
    suggestion.decision = "accepted" if accept else "dismissed"
    suggestion.decided_by = actor.id
    audit.record(
        db,
        actor.id,
        "ai.suggestion_decided",
        "qa_finding",
        finding.id,
        {"suggestion_id": suggestion.id, "decision": suggestion.decision, "applied": applied},
    )
    db.commit()
    return suggestion
