"""Import orchestration: store original, parse, persist a new immutable dataset version."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from app.core.config import Settings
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
from app.importers.parse import IMPORTER_VERSION, ImportFailed, ImportResult, parse_csv, parse_json
from app.services import audit
from app.services.storage import detect_format, store_original


class NotFound(LookupError):
    pass


def import_file(
    db: Session,
    settings: Settings,
    user: User,
    project_id: int,
    dataset_name: str,
    filename: str,
    data: bytes,
    is_synthetic: bool = False,
) -> ImportRun:
    project = db.get(Project, project_id)
    if project is None:
        raise NotFound("project not found")
    fmt = detect_format(filename)

    dataset = db.scalar(
        select(Dataset).where(Dataset.project_id == project_id, Dataset.name == dataset_name)
    )
    if dataset is None:
        dataset = Dataset(project_id=project_id, name=dataset_name, is_synthetic=is_synthetic)
        db.add(dataset)
        db.flush()

    run = ImportRun(dataset_id=dataset.id, status="running", started_by=user.id, summary={})
    db.add(run)
    db.flush()

    sha, path = store_original(settings.uploads_dir, data, fmt)
    try:
        parser = parse_json if fmt == "json" else parse_csv
        result = parser(data, settings.max_frames_per_import, settings.max_objects_per_import)
    except ImportFailed as exc:
        run.status = "failed"
        run.summary = {
            "importer_version": IMPORTER_VERSION,
            "format": fmt,
            "error": str(exc),
            "source_sha256": sha,
        }
        run.finished_at = datetime.now(UTC)
        audit.record(db, user.id, "import.failed", "import_run", run.id, {"error": str(exc)})
        db.commit()
        return run

    if result.summary.get("synthetic_flag"):
        dataset.is_synthetic = True
    version = _persist_version(db, dataset, filename, fmt, sha, str(path), result)
    run.dataset_version_id = version.id
    run.status = "succeeded"
    run.summary = {**result.summary, "source_sha256": sha, "dataset_version_no": version.version_no}
    run.finished_at = datetime.now(UTC)
    audit.record(
        db,
        user.id,
        "import.succeeded",
        "dataset_version",
        version.id,
        {"dataset_id": dataset.id, "sha256": sha, "objects": result.summary["objects"]},
    )
    db.commit()
    return run


def _persist_version(
    db: Session,
    dataset: Dataset,
    filename: str,
    fmt: str,
    sha: str,
    path: str,
    result: ImportResult,
) -> DatasetVersion:
    next_no = (
        db.scalar(
            select(func.max(DatasetVersion.version_no)).where(
                DatasetVersion.dataset_id == dataset.id
            )
        )
        or 0
    ) + 1
    version = DatasetVersion(
        dataset_id=dataset.id,
        version_no=next_no,
        source_filename=filename[:255],
        source_sha256=sha,
        source_format=fmt,
        importer_version=IMPORTER_VERSION,
        stored_path=path,
        frame_count=result.summary["frames"],
        object_count=result.summary["objects"],
    )
    db.add(version)
    db.flush()

    track_keys = sorted({o.track_id for f in result.frames for o in f.objects if o.track_id})
    track_ids: dict[str, int] = {}
    for key in track_keys:
        t = Track(dataset_version_id=version.id, track_key=key)
        db.add(t)
        db.flush()
        track_ids[key] = t.id

    for fr in result.frames:
        frame = Frame(
            dataset_version_id=version.id, frame_index=fr.frame_index, timestamp_us=fr.timestamp_us
        )
        db.add(frame)
        db.flush()
        rows = [
            {
                "frame_id": frame.id,
                "track_id": track_ids.get(o.track_id) if o.track_id else None,
                "object_key": o.object_id,
                "class_name": o.class_name,
                "cx": o.cx,
                "cy": o.cy,
                "cz": o.cz,
                "length": o.length,
                "width": o.width,
                "height": o.height,
                "yaw": o.yaw,
                "confidence": o.confidence,
                "attributes": o.attributes,
            }
            for o in fr.objects
        ]
        if rows:
            db.execute(insert(Annotation), rows)
    return version
