"""Build the compact, structured context a provider sees for one finding.

Everything taken from an imported file (object keys, track keys, class names, attribute
values) is untrusted data. It is copied into JSON fields, truncated, and never formatted
into instructions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.rule_notes import RULE_NOTES
from app.db.models import Annotation, Frame, QaFinding, QaRun, Track

WINDOW = 2  # frames on each side of the flagged frame
MAX_STR = 120
MAX_ATTRS = 20


@dataclass(frozen=True)
class TriageContext:
    data: dict[str, Any]
    allowed_refs: frozenset[str]


def _s(value: object) -> str:
    return str(value)[:MAX_STR]


def _attrs(raw: dict[str, Any] | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in list((raw or {}).items())[:MAX_ATTRS]:
        if isinstance(v, bool | int | float) or v is None:
            out[_s(k)] = v
        else:
            out[_s(k)] = _s(v)
    return out


def object_ref(frame_index: int, object_key: str) -> str:
    return f"frame:{frame_index}/object:{_s(object_key)}"


def build(db: Session, finding: QaFinding) -> TriageContext:
    run = db.get(QaRun, finding.qa_run_id)
    assert run is not None
    version_id = run.dataset_version_id
    name, fp_note = RULE_NOTES.get(finding.rule_id, (finding.rule_id, "None known."))

    refs: set[str] = set()
    frames_out: list[dict[str, Any]] = []
    present: list[int] = []

    if finding.frame_index is not None:
        lo, hi = finding.frame_index - WINDOW, finding.frame_index + WINDOW
        frames = list(
            db.scalars(
                select(Frame)
                .where(
                    Frame.dataset_version_id == version_id,
                    Frame.frame_index.between(lo, hi),
                )
                .order_by(Frame.frame_index)
            )
        )
        present = [f.frame_index for f in frames]
        track_id = None
        if finding.track_key:
            track_id = db.scalar(
                select(Track.id).where(
                    Track.dataset_version_id == version_id,
                    Track.track_key == finding.track_key,
                )
            )
        for fr in frames:
            q = select(Annotation).where(Annotation.frame_id == fr.id)
            if track_id is not None:
                q = q.where(Annotation.track_id == track_id)
            elif finding.object_key is not None:
                q = q.where(Annotation.object_key == finding.object_key)
            else:
                q = q.where(Annotation.id.is_(None))  # frame-level finding: no objects
            objs = []
            for a in db.scalars(q.order_by(Annotation.object_key)):
                ref = object_ref(fr.frame_index, a.object_key)
                refs.add(ref)
                objs.append(
                    {
                        "ref": ref,
                        "object_key": _s(a.object_key),
                        "class_name": _s(a.class_name),
                        "center_m": [round(a.cx, 3), round(a.cy, 3), round(a.cz, 3)],
                        "size_lwh_m": [round(a.length, 3), round(a.width, 3), round(a.height, 3)],
                        "yaw_rad": round(a.yaw, 4),
                        "confidence": a.confidence,
                        "attributes": _attrs(a.attributes),
                    }
                )
            refs.add(f"frame:{fr.frame_index}")
            frames_out.append(
                {"frame_index": fr.frame_index, "timestamp_us": fr.timestamp_us, "objects": objs}
            )

    data: dict[str, Any] = {
        "finding": {
            "rule_id": finding.rule_id,
            "rule_name": name,
            "severity": finding.severity,
            "is_heuristic": finding.is_heuristic,
            "frame_index": finding.frame_index,
            "object_key": _s(finding.object_key) if finding.object_key else None,
            "track_key": _s(finding.track_key) if finding.track_key else None,
            "class_name": _s(finding.class_name) if finding.class_name else None,
            "measured_value": finding.measured_value,
            "threshold": finding.threshold,
            "explanation": finding.explanation,
        },
        "known_false_positive_patterns": fp_note,
        "frame_indices_in_window": present,
        "frames": frames_out,
    }
    return TriageContext(data=data, allowed_refs=frozenset(refs))
