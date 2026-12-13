"""Parse and structurally validate JSON/CSV annotation files into normalized frames.

Structural problems reject the record (with a reason in the summary). Semantic problems such as
unknown classes, duplicate IDs or zero sizes are kept for the QA engine to report.
See docs/annotation-schema.md.
"""

from __future__ import annotations

import csv
import io
import json
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.qa.types import Frame, Obj

IMPORTER_VERSION = "1.0.0"
MAX_REJECTIONS_LISTED = 200
SUPPORTED_SCHEMA_VERSIONS = {"1.0"}


class ImportFailed(ValueError):
    """The whole file is unusable (bad structure, wrong units, limits exceeded)."""


class _ObjIn(BaseModel):
    object_id: str = Field(min_length=1, max_length=64)
    track_id: str | None = Field(default=None, max_length=64)
    class_name: str = Field(min_length=1, max_length=64)
    center: tuple[float, float, float]
    size: tuple[float, float, float]
    yaw: float
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    attributes: dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)

    @field_validator("track_id", mode="before")
    @classmethod
    def _empty_track_is_none(cls, v: object) -> object:
        return None if v == "" else v

    @field_validator("object_id", "class_name", mode="before")
    @classmethod
    def _strip(cls, v: object) -> object:
        return v.strip() if isinstance(v, str) else v


@dataclass
class ImportResult:
    frames: list[Frame]
    summary: dict[str, Any]


@dataclass
class _Acc:
    frames: dict[int, tuple[int, list[Obj]]] = field(default_factory=dict)
    rejected: list[dict[str, Any]] = field(default_factory=list)
    rejected_count: int = 0
    warnings: list[str] = field(default_factory=list)

    def reject(self, frame_index: Any, object_id: Any, reason: str) -> None:
        self.rejected_count += 1
        if len(self.rejected) < MAX_REJECTIONS_LISTED:
            self.rejected.append(
                {"frame_index": frame_index, "object_id": object_id, "reason": reason}
            )

    def add_frame(self, frame_index: Any, timestamp_us: Any) -> bool:
        if isinstance(frame_index, bool) or not isinstance(frame_index, int) or frame_index < 0:
            self.reject(frame_index, None, "frame_index must be a non-negative integer")
            return False
        if isinstance(timestamp_us, bool) or not isinstance(timestamp_us, int) or timestamp_us < 0:
            self.reject(frame_index, None, "timestamp_us must be a non-negative integer")
            return False
        if frame_index in self.frames:
            if self.frames[frame_index][0] != timestamp_us:
                self.reject(frame_index, None, "duplicate frame_index with a different timestamp")
                return False
            self.warnings.append(f"frame {frame_index} listed twice; objects merged")
            return True
        self.frames[frame_index] = (timestamp_us, [])
        return True

    def add_object(self, frame_index: int, raw: Any) -> None:
        oid = raw.get("object_id") if isinstance(raw, dict) else None
        try:
            o = _ObjIn.model_validate(raw)
        except ValidationError as exc:
            err = exc.errors()[0]
            loc = ".".join(str(p) for p in err["loc"]) or "object"
            self.reject(frame_index, oid, f"{loc}: {err['msg']}")
            return
        self.frames[frame_index][1].append(
            Obj(
                object_id=o.object_id,
                track_id=o.track_id,
                class_name=o.class_name,
                cx=o.center[0],
                cy=o.center[1],
                cz=o.center[2],
                length=o.size[0],
                width=o.size[1],
                height=o.size[2],
                yaw=o.yaw,
                confidence=o.confidence,
                attributes=o.attributes,
            )
        )


def _finish(acc: _Acc, fmt: str, max_frames: int, max_objects: int) -> ImportResult:
    frames = [
        Frame(frame_index=i, timestamp_us=ts, objects=tuple(objs))
        for i, (ts, objs) in sorted(acc.frames.items())
    ]
    n_objects = sum(len(f.objects) for f in frames)
    if len(frames) > max_frames:
        raise ImportFailed(f"too many frames: {len(frames)} > {max_frames}")
    if n_objects > max_objects:
        raise ImportFailed(f"too many objects: {n_objects} > {max_objects}")
    if not frames:
        raise ImportFailed("no valid frames found")
    classes = Counter(o.class_name for f in frames for o in f.objects)
    summary = {
        "importer_version": IMPORTER_VERSION,
        "format": fmt,
        "frames": len(frames),
        "objects": n_objects,
        "accepted_objects": n_objects,
        "rejected_records": acc.rejected_count,
        "classes": dict(sorted(classes.items())),
        "warnings": acc.warnings,
        "rejections": acc.rejected,
        "rejections_truncated": acc.rejected_count > len(acc.rejected),
    }
    return ImportResult(frames=frames, summary=summary)


def parse_json(data: bytes, max_frames: int, max_objects: int) -> ImportResult:
    try:
        doc = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ImportFailed(f"invalid JSON: {exc}") from None
    if not isinstance(doc, dict):
        raise ImportFailed("top-level JSON must be an object")
    if doc.get("schema_version") not in SUPPORTED_SCHEMA_VERSIONS:
        raise ImportFailed(f"unsupported schema_version: {doc.get('schema_version')!r}")
    if doc.get("coordinate_units") != "m":
        raise ImportFailed("coordinate_units must be 'm'")
    raw_frames = doc.get("frames")
    if not isinstance(raw_frames, list):
        raise ImportFailed("'frames' must be a list")
    if len(raw_frames) > max_frames:
        raise ImportFailed(f"too many frames: {len(raw_frames)} > {max_frames}")

    acc = _Acc()
    for rf in raw_frames:
        if not isinstance(rf, dict):
            acc.reject(None, None, "frame must be an object")
            continue
        idx = rf.get("frame_index")
        if not acc.add_frame(idx, rf.get("timestamp_us")):
            continue
        assert isinstance(idx, int)  # guaranteed by add_frame
        objects = rf.get("objects", [])
        if not isinstance(objects, list):
            acc.reject(idx, None, "'objects' must be a list")
            continue
        for raw in objects:
            acc.add_object(idx, raw)
    result = _finish(acc, "json", max_frames, max_objects)
    result.summary["synthetic_flag"] = bool(doc.get("synthetic", False))
    return result


CSV_REQUIRED = [
    "frame_index",
    "timestamp_us",
    "object_id",
    "track_id",
    "class_name",
    "cx",
    "cy",
    "cz",
    "length",
    "width",
    "height",
    "yaw",
]


def _csv_attr(value: str) -> Any:
    low = value.strip().lower()
    if low in ("true", "false"):
        return low == "true"
    return value.strip()


def parse_csv(data: bytes, max_frames: int, max_objects: int) -> ImportResult:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportFailed(f"CSV must be UTF-8: {exc}") from None
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in CSV_REQUIRED if c not in (reader.fieldnames or [])]
    if missing:
        raise ImportFailed(f"CSV missing required columns: {missing}")

    acc = _Acc()
    for line_no, row in enumerate(reader, start=2):
        if line_no - 1 > max_objects:
            raise ImportFailed(f"too many rows: > {max_objects}")
        try:
            idx = int(row["frame_index"])
            ts = int(row["timestamp_us"])
        except (TypeError, ValueError):
            acc.reject(
                row.get("frame_index"),
                row.get("object_id"),
                f"line {line_no}: frame_index/timestamp_us must be integers",
            )
            continue
        is_new_frame = idx not in acc.frames or acc.frames[idx][0] != ts
        if is_new_frame and not acc.add_frame(idx, ts):
            continue
        try:
            raw = {
                "object_id": row["object_id"],
                "track_id": row["track_id"] or None,
                "class_name": row["class_name"],
                "center": [float(row["cx"]), float(row["cy"]), float(row["cz"])],
                "size": [float(row["length"]), float(row["width"]), float(row["height"])],
                "yaw": float(row["yaw"]),
                "confidence": float(row["confidence"]) if row.get("confidence") else None,
                "attributes": {
                    k[5:]: _csv_attr(v)
                    for k, v in row.items()
                    if k and k.startswith("attr_") and v not in (None, "")
                },
            }
        except (TypeError, ValueError):
            acc.reject(idx, row.get("object_id"), f"line {line_no}: numeric field is not a number")
            continue
        acc.add_object(idx, raw)
    # merging warnings are expected for CSV (one row per object); drop them
    acc.warnings = [w for w in acc.warnings if "objects merged" not in w]
    return _finish(acc, "csv", max_frames, max_objects)
