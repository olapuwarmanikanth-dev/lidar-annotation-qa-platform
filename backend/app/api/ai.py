"""Optional AI triage endpoints (REQ-036). Suggestions are stored, never auto-applied."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.ai import triage
from app.ai.providers import Provider, ProviderError, get_provider
from app.api.deps import CurrentUser, DbSession, require_roles
from app.api.schemas import AiDecisionIn, AiStatusOut, AiSuggestionOut
from app.core.config import get_settings
from app.core.ratelimit import rate_limit
from app.db.models import AiSuggestion, QaFinding, User
from app.services import review

router = APIRouter(prefix="/api/v1", tags=["ai"])
Reviewer = Annotated[User, Depends(require_roles("admin", "reviewer"))]


def ai_provider() -> Provider | None:
    try:
        return get_provider(get_settings())
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


AiProvider = Annotated[Provider | None, Depends(ai_provider)]


@router.get("/ai/status", response_model=AiStatusOut)
def ai_status(_: CurrentUser) -> AiStatusOut:
    s = get_settings()
    if s.ai_provider == "off":
        return AiStatusOut(enabled=False, provider="off", model=None)
    model = s.anthropic_model if s.ai_provider == "anthropic" else "mock-heuristic-1"
    return AiStatusOut(enabled=True, provider=s.ai_provider, model=model)


@router.get("/findings/{finding_id}/ai-suggestions", response_model=list[AiSuggestionOut])
def list_suggestions(finding_id: int, db: DbSession, _: CurrentUser) -> list[AiSuggestion]:
    if db.get(QaFinding, finding_id) is None:
        raise HTTPException(status_code=404, detail="Finding not found")
    q = select(AiSuggestion).where(AiSuggestion.finding_id == finding_id)
    return list(db.scalars(q.order_by(AiSuggestion.id.desc())))


@router.post(
    "/findings/{finding_id}/ai-suggestion",
    response_model=AiSuggestionOut,
    status_code=201,
    dependencies=[Depends(rate_limit("ai_suggestion", 10))],
)
def create_suggestion(
    finding_id: int, db: DbSession, user: Reviewer, provider: AiProvider
) -> AiSuggestion:
    if provider is None:
        raise HTTPException(status_code=503, detail="AI assist is turned off (AI_PROVIDER=off)")
    finding = db.get(QaFinding, finding_id)
    if finding is None:
        raise HTTPException(status_code=404, detail="Finding not found")
    try:
        return triage.create_suggestion(db, provider, finding, user)
    except ProviderError as exc:
        db.rollback()
        raise HTTPException(status_code=502, detail=str(exc)) from None


@router.post("/ai-suggestions/{suggestion_id}/decision", response_model=AiSuggestionOut)
def decide(suggestion_id: int, body: AiDecisionIn, db: DbSession, user: Reviewer) -> AiSuggestion:
    s = db.get(AiSuggestion, suggestion_id)
    if s is None:
        raise HTTPException(status_code=404, detail="Suggestion not found")
    try:
        return triage.decide(db, s, body.accept, user)
    except (triage.AlreadyDecided, review.InvalidTransition) as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from None
