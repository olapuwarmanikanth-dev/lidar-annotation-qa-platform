"""Plain data types used by the QA engine. No database or I/O dependencies."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Obj:
    object_id: str
    track_id: str | None
    class_name: str
    cx: float
    cy: float
    cz: float
    length: float
    width: float
    height: float
    yaw: float
    confidence: float | None = None
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Frame:
    frame_index: int
    timestamp_us: int
    objects: tuple[Obj, ...]


@dataclass(frozen=True)
class RuleSpec:
    enabled: bool
    severity: str
    params: dict[str, Any]


@dataclass(frozen=True)
class RuleSetSpec:
    config: dict[str, Any]
    rules: dict[str, RuleSpec]


@dataclass(frozen=True)
class Finding:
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

    def sort_key(self) -> tuple[int, str, str, str]:
        return (
            -1 if self.frame_index is None else self.frame_index,
            self.object_key or "",
            self.rule_id,
            self.measured_value,
        )
