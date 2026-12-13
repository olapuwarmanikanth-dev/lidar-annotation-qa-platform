"""Helpers for building engine inputs in tests."""

from __future__ import annotations

from typing import Any

from app import synthetic
from app.importers.parse import parse_json
from app.qa.defaults import DEFAULT_RULES, RULE_SET_CONFIG
from app.qa.types import Frame, Obj, RuleSetSpec, RuleSpec


def obj(
    object_id: str = "o1", track_id: str | None = "t1", class_name: str = "car", **kw: Any
) -> Obj:
    base: dict[str, Any] = dict(
        cx=10.0,
        cy=0.0,
        cz=0.8,
        length=4.5,
        width=1.9,
        height=1.6,
        yaw=0.0,
        attributes={"occlusion": "none", "is_moving": True},
    )
    base.update(kw)
    return Obj(object_id=object_id, track_id=track_id, class_name=class_name, **base)


def frame(i: int, *objects: Obj, ts: int | None = None) -> Frame:
    return Frame(frame_index=i, timestamp_us=ts if ts is not None else i * 100_000, objects=objects)


def ruleset(only: str | None = None, **param_overrides: Any) -> RuleSetSpec:
    rules = {}
    for rid, (sev, params) in DEFAULT_RULES.items():
        p = dict(params)
        if rid == only:
            p.update(param_overrides)
        rules[rid] = RuleSpec(enabled=only is None or rid == only, severity=sev, params=p)
    return RuleSetSpec(config=RULE_SET_CONFIG, rules=rules)


def synthetic_frames(seed: int = 42) -> list[Frame]:
    data = synthetic.scene_to_json(synthetic.generate_scene(seed)).encode()
    return parse_json(data, max_frames=2000, max_objects=200_000).frames
