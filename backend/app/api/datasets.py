from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession, PageParams, require_roles
from app.api.schemas import (
    AnnotationOut,
    DatasetOut,
    DatasetSummaryOut,
    DatasetVersionOut,
    FrameOut,
    ImportRunOut,
    PageOut,
    ProjectIn,
    ProjectOut,
)
from app.core.config import get_settings
from app.core.ratelimit import rate_limit
from app.db.models import (
    Annotation,
    Dataset,
    DatasetVersion,
    Frame,
    ImportRun,
    Project,
    Track,
    User,
)
from app.services import audit, imports
from app.services.storage import UnsupportedFile, detect_format

router = APIRouter(prefix="/api/v1", tags=["datasets"])
_CHUNK = 1024 * 1024


@router.post("/projects", response_model=ProjectOut, status_code=201)
def create_project(
    body: ProjectIn, db: DbSession, user: Annotated[User, Depends(require_roles("admin"))]
) -> Project:
    project = Project(name=body.name.strip(), description=body.description, created_by=user.id)
    db.add(project)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Project name already exists") from None
    audit.record(db, user.id, "project.created", "project", project.id, {"name": project.name})
    db.commit()
    return project


@router.get("/projects", response_model=PageOut[ProjectOut])
def list_projects(db: DbSession, _: CurrentUser, page: PageParams) -> dict[str, object]:
    total = db.scalar(select(func.count()).select_from(Project)) or 0
    items = db.scalars(
        select(Project).order_by(Project.id).offset(page.offset).limit(page.page_size)
    )
    return {"items": list(items), "total": total, "page": page.page, "page_size": page.page_size}


async def _read_limited(upload: UploadFile, max_bytes: int) -> bytes:
    chunks, size = [], 0
    while chunk := await upload.read(_CHUNK):
        size += len(chunk)
        if size > max_bytes:
            raise HTTPException(
                status_code=413, detail=f"File exceeds {max_bytes // _CHUNK} MB limit"
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post(
    "/datasets/import",
    response_model=ImportRunOut,
    status_code=201,
    dependencies=[Depends(rate_limit("import", 10))],
)
async def import_dataset(
    db: DbSession,
    user: Annotated[User, Depends(require_roles("admin", "annotator"))],
    project_id: Annotated[int, Form()],
    dataset_name: Annotated[str, Form(min_length=1, max_length=120)],
    file: Annotated[UploadFile, File()],
) -> ImportRun:
    settings = get_settings()
    filename = (file.filename or "").strip()
    try:
        detect_format(filename)
    except UnsupportedFile as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from None
    data = await _read_limited(file, settings.max_upload_mb * _CHUNK)
    if not data:
        raise HTTPException(status_code=422, detail="File is empty")
    if b"\x00" in data[:_CHUNK]:
        # NUL bytes never occur in UTF-8 JSON/CSV text; reject binaries before storing them.
        raise HTTPException(status_code=415, detail="File looks binary; expected UTF-8 JSON or CSV")
    try:
        return imports.import_file(
            db, settings, user, project_id, dataset_name.strip(), filename, data
        )
    except imports.NotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None


def _dataset_out(db: DbSession, ds: Dataset) -> DatasetOut:
    out = DatasetOut.model_validate(ds)
    latest = db.scalar(
        select(DatasetVersion)
        .where(DatasetVersion.dataset_id == ds.id)
        .order_by(DatasetVersion.version_no.desc())
        .limit(1)
    )
    out.latest_version = DatasetVersionOut.model_validate(latest) if latest else None
    return out


@router.get("/datasets", response_model=PageOut[DatasetOut])
def list_datasets(
    db: DbSession, _: CurrentUser, page: PageParams, project_id: int | None = None
) -> dict[str, object]:
    q = select(Dataset)
    if project_id is not None:
        q = q.where(Dataset.project_id == project_id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(Dataset.id).offset(page.offset).limit(page.page_size))
    return {
        "items": [_dataset_out(db, d) for d in rows],
        "total": total,
        "page": page.page,
        "page_size": page.page_size,
    }


@router.get("/datasets/{dataset_id}/summary", response_model=DatasetSummaryOut)
def dataset_summary(dataset_id: int, db: DbSession, _: CurrentUser) -> DatasetSummaryOut:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    versions = list(
        db.scalars(
            select(DatasetVersion)
            .where(DatasetVersion.dataset_id == ds.id)
            .order_by(DatasetVersion.version_no)
        )
    )
    classes: dict[str, int] = {}
    if versions:
        rows = db.execute(
            select(Annotation.class_name, func.count())
            .join(Frame, Frame.id == Annotation.frame_id)
            .where(Frame.dataset_version_id == versions[-1].id)
            .group_by(Annotation.class_name)
            .order_by(Annotation.class_name)
        ).all()
        classes = {name: count for name, count in rows}
    last = db.scalar(
        select(ImportRun)
        .where(ImportRun.dataset_id == ds.id)
        .order_by(ImportRun.id.desc())
        .limit(1)
    )
    return DatasetSummaryOut(
        dataset=_dataset_out(db, ds),
        versions=[DatasetVersionOut.model_validate(v) for v in versions],
        classes=classes,
        last_import=ImportRunOut.model_validate(last) if last else None,
    )


@router.get("/import-runs/{run_id}", response_model=ImportRunOut)
def get_import_run(run_id: int, db: DbSession, _: CurrentUser) -> ImportRun:
    run = db.get(ImportRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Import run not found")
    return run


@router.get("/dataset-versions/{version_id}/frame-indices", response_model=list[int])
def get_frame_indices(version_id: int, db: DbSession, _: CurrentUser) -> list[int]:
    if db.get(DatasetVersion, version_id) is None:
        raise HTTPException(status_code=404, detail="Dataset version not found")
    return list(
        db.scalars(
            select(Frame.frame_index)
            .where(Frame.dataset_version_id == version_id)
            .order_by(Frame.frame_index)
        )
    )


@router.get("/dataset-versions/{version_id}/frames/{frame_index}", response_model=FrameOut)
def get_frame(version_id: int, frame_index: int, db: DbSession, _: CurrentUser) -> FrameOut:
    if db.get(DatasetVersion, version_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dataset version not found"
        )
    indices = list(
        db.scalars(
            select(Frame.frame_index)
            .where(Frame.dataset_version_id == version_id)
            .order_by(Frame.frame_index)
        )
    )
    frame = db.scalar(
        select(Frame).where(
            Frame.dataset_version_id == version_id, Frame.frame_index == frame_index
        )
    )
    if frame is None:
        raise HTTPException(status_code=404, detail="Frame not found")
    rows = db.execute(
        select(Annotation, Track.track_key)
        .join(Track, Track.id == Annotation.track_id, isouter=True)
        .where(Annotation.frame_id == frame.id)
        .order_by(Annotation.id)
    ).all()
    objects = [
        AnnotationOut(
            object_id=a.object_key,
            track_id=tk,
            class_name=a.class_name,
            center=(a.cx, a.cy, a.cz),
            size=(a.length, a.width, a.height),
            yaw=a.yaw,
            confidence=a.confidence,
            attributes=a.attributes or {},
        )
        for a, tk in rows
    ]
    return FrameOut(
        dataset_version_id=version_id,
        frame_index=frame.frame_index,
        timestamp_us=frame.timestamp_us,
        frame_indices=indices,
        objects=objects,
    )
