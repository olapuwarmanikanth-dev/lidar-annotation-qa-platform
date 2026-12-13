from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, PageParams, require_roles
from app.api.schemas import (
    CommentIn,
    CommentOut,
    FindingDetailOut,
    FindingOut,
    FindingPatchIn,
    FindingStatus,
    PageOut,
    QaRunIn,
    QaRunOut,
    ReviewOut,
    RuleSetIn,
    RuleSetOut,
    Severity,
    StatusIn,
)
from app.core.ratelimit import rate_limit
from app.db.models import Comment, QaFinding, QaRuleSet, QaRun, Review, User
from app.services import audit, findings_query, qa_runs, reports, review
from app.services.imports import NotFound

router = APIRouter(prefix="/api/v1", tags=["qa"])


# Rule sets -----------------------------------------------------------------------------------
@router.get("/rule-sets", response_model=list[RuleSetOut])
def list_rule_sets(db: DbSession, _: CurrentUser) -> list[QaRuleSet]:
    return list(db.scalars(select(QaRuleSet).order_by(QaRuleSet.name, QaRuleSet.version_no)))


@router.post("/rule-sets", response_model=RuleSetOut, status_code=201)
def create_rule_set(
    body: RuleSetIn, db: DbSession, user: Annotated[User, Depends(require_roles("admin"))]
) -> QaRuleSet:
    try:
        return qa_runs.create_rule_set_version(
            db, user, body.name, body.config, {k: v.model_dump() for k, v in body.rules.items()}
        )
    except qa_runs.InvalidRuleSet as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


# QA runs -------------------------------------------------------------------------------------
@router.post(
    "/qa-runs",
    response_model=QaRunOut,
    status_code=201,
    dependencies=[Depends(rate_limit("qa_run", 10))],
)
def create_qa_run(
    body: QaRunIn,
    db: DbSession,
    user: Annotated[User, Depends(require_roles("admin", "reviewer", "annotator"))],
) -> QaRun:
    try:
        return qa_runs.execute(db, user, body.dataset_version_id, body.rule_set_id)
    except NotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None


@router.get("/qa-runs", response_model=PageOut[QaRunOut])
def list_qa_runs(
    db: DbSession, _: CurrentUser, page: PageParams, dataset_version_id: int | None = None
) -> dict[str, object]:
    q = select(QaRun)
    if dataset_version_id is not None:
        q = q.where(QaRun.dataset_version_id == dataset_version_id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(q.order_by(QaRun.id.desc()).offset(page.offset).limit(page.page_size))
    return {"items": list(items), "total": total, "page": page.page, "page_size": page.page_size}


@router.get("/qa-runs/{run_id}", response_model=QaRunOut)
def get_qa_run(run_id: int, db: DbSession, _: CurrentUser) -> QaRun:
    run = db.get(QaRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="QA run not found")
    return run


# Findings ------------------------------------------------------------------------------------
def finding_filters(
    run_id: int | None = None,
    severity: Severity | None = None,
    rule_id: Annotated[str | None, Query(max_length=16)] = None,
    class_name: Annotated[str | None, Query(max_length=64)] = None,
    status: FindingStatus | None = None,
    frame_index: int | None = None,
    assignee_id: int | None = None,
) -> findings_query.FindingFilters:
    return findings_query.FindingFilters(
        run_id, severity, rule_id, class_name, status, frame_index, assignee_id
    )


Filters = Annotated[findings_query.FindingFilters, Depends(finding_filters)]


@router.get("/findings", response_model=PageOut[FindingOut])
def list_findings(
    db: DbSession, _: CurrentUser, page: PageParams, filters: Filters
) -> dict[str, object]:
    q = findings_query.apply(filters)
    total = db.scalar(select(func.count()).select_from(q.order_by(None).subquery())) or 0
    items = db.scalars(q.offset(page.offset).limit(page.page_size))
    return {"items": list(items), "total": total, "page": page.page, "page_size": page.page_size}


def _finding(db: DbSession, finding_id: int) -> QaFinding:
    f = db.get(QaFinding, finding_id)
    if f is None:
        raise HTTPException(status_code=404, detail="Finding not found")
    return f


@router.get("/findings/{finding_id}", response_model=FindingDetailOut)
def get_finding(finding_id: int, db: DbSession, _: CurrentUser) -> FindingDetailOut:
    f = _finding(db, finding_id)
    reviews = db.scalars(select(Review).where(Review.finding_id == f.id).order_by(Review.id))
    comments = db.scalars(select(Comment).where(Comment.finding_id == f.id).order_by(Comment.id))
    return FindingDetailOut(
        **FindingOut.model_validate(f).model_dump(),
        reviews=[ReviewOut.model_validate(r) for r in reviews],
        comments=[CommentOut.model_validate(c) for c in comments],
    )


Reviewer = Annotated[User, Depends(require_roles("admin", "reviewer"))]


@router.patch("/findings/{finding_id}/status", response_model=FindingOut)
def change_status(finding_id: int, body: StatusIn, db: DbSession, user: Reviewer) -> QaFinding:
    try:
        return review.change_status(db, _finding(db, finding_id), body.to_status, user, body.reason)
    except review.InvalidTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except review.ReasonRequired as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.patch("/findings/{finding_id}", response_model=FindingOut)
def patch_finding(
    finding_id: int, body: FindingPatchIn, db: DbSession, user: Reviewer
) -> QaFinding:
    if body.assignee_id is not None and db.get(User, body.assignee_id) is None:
        raise HTTPException(status_code=422, detail="Assignee does not exist")
    return review.update_fields(
        db,
        _finding(db, finding_id),
        user,
        body.assignee_id,
        body.is_false_positive,
        body.clear_assignee,
    )


@router.post("/findings/{finding_id}/comments", response_model=CommentOut, status_code=201)
def add_comment(
    finding_id: int,
    body: CommentIn,
    db: DbSession,
    user: Annotated[User, Depends(require_roles("admin", "reviewer", "annotator"))],
) -> Comment:
    return review.add_comment(db, _finding(db, finding_id), user, body.body)


# Reports -------------------------------------------------------------------------------------
@router.get("/reports/{run_id}")
def export_report(
    run_id: int,
    db: DbSession,
    user: CurrentUser,
    filters: Filters,
    format: Annotated[str, Query(pattern="^(csv|json)$")] = "json",  # noqa: A002
) -> Response:
    try:
        meta, findings = reports.build_report(db, run_id, filters)
    except NotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
    audit.record(
        db,
        user.id,
        "report.exported",
        "qa_run",
        run_id,
        {"format": format, "filters": meta["filters"], "rows": len(findings)},
    )
    db.commit()
    if format == "csv":
        return Response(
            reports.to_csv(meta, findings),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="qa-run-{run_id}.csv"'},
        )
    return Response(
        reports.to_json(meta, findings),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="qa-run-{run_id}.json"'},
    )
