"""QA rules QA-001..QA-013. See docs/qa-rule-catalogue.md.

Each rule is a pure function: (frames, ruleset config, params, severity) -> findings.
Heuristic rules produce review warnings, not ground truth.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from typing import Any

from app.qa.geometry import bev_iou, wrap_angle
from app.qa.types import Finding, Frame, Obj

RuleFn = Callable[[list[Frame], dict[str, Any], dict[str, Any], str], list[Finding]]
EPS = 1e-9


def _f(
    rule_id: str,
    severity: str,
    frame: int | None,
    obj: Obj | None,
    measured: str,
    threshold: str,
    explanation: str,
    action: str,
    heuristic: bool = False,
    track: str | None = None,
) -> Finding:
    return Finding(
        rule_id=rule_id,
        severity=severity,
        frame_index=frame,
        object_key=obj.object_id if obj else None,
        track_key=track if track is not None else (obj.track_id if obj else None),
        class_name=obj.class_name if obj else None,
        measured_value=measured,
        threshold=threshold,
        explanation=explanation,
        suggested_action=action,
        is_heuristic=heuristic,
    )


def _objects(frames: list[Frame]) -> Iterator[tuple[Frame, Obj]]:
    for fr in frames:
        for o in fr.objects:
            yield fr, o


def _tracks(frames: list[Frame]) -> dict[str, list[tuple[Frame, Obj]]]:
    """Track key -> observations in frame order (one per frame; duplicates keep the first)."""
    tracks: dict[str, list[tuple[Frame, Obj]]] = defaultdict(list)
    for fr in sorted(frames, key=lambda f: f.frame_index):
        seen: set[str] = set()
        for o in fr.objects:
            if o.track_id and o.track_id not in seen:
                seen.add(o.track_id)
                tracks[o.track_id].append((fr, o))
    return dict(sorted(tracks.items()))


def _pairs(obs: list[tuple[Frame, Obj]]) -> Iterator[tuple[Frame, Obj, Frame, Obj]]:
    for (fa, a), (fb, b) in zip(obs, obs[1:], strict=False):
        yield fa, a, fb, b


# --- QA-001 ---------------------------------------------------------------------------------
def class_taxonomy(
    frames: list[Frame], cfg: dict[str, Any], _: dict[str, Any], sev: str
) -> list[Finding]:
    allowed = set(cfg.get("taxonomy", []))
    return [
        _f(
            "QA-001",
            sev,
            fr.frame_index,
            o,
            o.class_name,
            "one of rule-set taxonomy",
            f"Class '{o.class_name}' is not in the allowed taxonomy.",
            "Relabel with an allowed class, or add the class to a new rule-set version.",
        )
        for fr, o in _objects(frames)
        if o.class_name not in allowed
    ]


# --- QA-002 ---------------------------------------------------------------------------------
def box_dimensions(
    frames: list[Frame], _: dict[str, Any], p: dict[str, Any], sev: str
) -> list[Finding]:
    max_dim = float(p.get("max_dimension_m", 25.0))
    out = []
    for fr, o in _objects(frames):
        dims = {"length": o.length, "width": o.width, "height": o.height}
        bad = {k: v for k, v in dims.items() if v <= 0 or v > max_dim}
        if bad:
            measured = ", ".join(f"{k}={v:g}" for k, v in bad.items())
            out.append(
                _f(
                    "QA-002",
                    sev,
                    fr.frame_index,
                    o,
                    measured,
                    f"0 < dimension <= {max_dim:g} m",
                    "Box has a non-positive or implausibly large dimension.",
                    "Re-fit the box to the object's extent.",
                )
            )
    return out


# --- QA-003 ---------------------------------------------------------------------------------
def coordinate_range(
    frames: list[Frame], _: dict[str, Any], p: dict[str, Any], sev: str
) -> list[Finding]:
    r = float(p.get("xy_range_m", 150.0))
    zmin, zmax = float(p.get("z_min_m", -5.0)), float(p.get("z_max_m", 10.0))
    out = []
    for fr, o in _objects(frames):
        if abs(o.cx) > r or abs(o.cy) > r or not zmin <= o.cz <= zmax:
            out.append(
                _f(
                    "QA-003",
                    sev,
                    fr.frame_index,
                    o,
                    f"center=({o.cx:g}, {o.cy:g}, {o.cz:g})",
                    f"|x|,|y| <= {r:g} m; {zmin:g} <= z <= {zmax:g} m",
                    "Box centre is outside the expected sensor range.",
                    "Check for a coordinate/unit error or a misplaced box.",
                )
            )
    return out


# --- QA-004 ---------------------------------------------------------------------------------
def duplicate_object_id(
    frames: list[Frame], _: dict[str, Any], __: dict[str, Any], sev: str
) -> list[Finding]:
    out = []
    for fr in frames:
        counts = Counter(o.object_id for o in fr.objects)
        firsts = {o.object_id: o for o in reversed(fr.objects)}
        for oid, n in sorted(counts.items()):
            if n > 1:
                out.append(
                    _f(
                        "QA-004",
                        sev,
                        fr.frame_index,
                        firsts[oid],
                        f"{n} occurrences",
                        "1 per frame",
                        f"Object ID '{oid}' appears {n} times in this frame.",
                        "Remove the duplicate box or assign a unique ID.",
                    )
                )
    return out


# --- QA-005 ---------------------------------------------------------------------------------
def missing_track_id(
    frames: list[Frame], cfg: dict[str, Any], _: dict[str, Any], sev: str
) -> list[Finding]:
    dynamic = set(cfg.get("dynamic_classes", []))
    return [
        _f(
            "QA-005",
            sev,
            fr.frame_index,
            o,
            "track_id missing",
            "required for dynamic classes",
            f"Dynamic object of class '{o.class_name}' has no track ID.",
            "Link the box to its track.",
        )
        for fr, o in _objects(frames)
        if o.class_name in dynamic and not o.track_id
    ]


# --- QA-006 ---------------------------------------------------------------------------------
def track_class_consistency(
    frames: list[Frame], _: dict[str, Any], __: dict[str, Any], sev: str
) -> list[Finding]:
    out = []
    for key, obs in _tracks(frames).items():
        counts = Counter(o.class_name for _, o in obs)
        if len(counts) < 2:
            continue
        majority = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        for fr, o in obs:
            if o.class_name != majority:
                out.append(
                    _f(
                        "QA-006",
                        sev,
                        fr.frame_index,
                        o,
                        o.class_name,
                        f"track majority class '{majority}'",
                        f"Track '{key}' is labelled '{majority}' in most frames but "
                        f"'{o.class_name}' here.",
                        "Confirm the class; fix the label or split the track.",
                        track=key,
                    )
                )
    return out


# --- QA-007 ---------------------------------------------------------------------------------
def frame_sequence(
    frames: list[Frame], _: dict[str, Any], p: dict[str, Any], sev: str
) -> list[Finding]:
    max_gap = int(p.get("max_index_gap", 1))
    ordered = sorted(frames, key=lambda f: f.frame_index)
    out = []
    for a, b in zip(ordered, ordered[1:], strict=False):
        gap = b.frame_index - a.frame_index
        if gap > max_gap:
            out.append(
                _f(
                    "QA-007",
                    sev,
                    b.frame_index,
                    None,
                    f"index gap {gap}",
                    f"<= {max_gap}",
                    f"Frames {a.frame_index + 1}..{b.frame_index - 1} are missing.",
                    "Confirm whether frames were dropped or intentionally sub-sampled.",
                )
            )
        if b.timestamp_us <= a.timestamp_us:
            out.append(
                _f(
                    "QA-007",
                    sev,
                    b.frame_index,
                    None,
                    f"timestamp {b.timestamp_us}",
                    f"> {a.timestamp_us}",
                    "Timestamps are not strictly increasing.",
                    "Fix frame timestamps.",
                )
            )
    return out


# --- QA-008 ---------------------------------------------------------------------------------
def abrupt_size_change(
    frames: list[Frame], _: dict[str, Any], p: dict[str, Any], sev: str
) -> list[Finding]:
    thr = float(p.get("max_relative_change", 0.2))
    out = []
    for key, obs in _tracks(frames).items():
        for fa, a, fb, b in _pairs(obs):
            changes = {
                d: abs(getattr(b, d) - getattr(a, d)) / max(abs(getattr(a, d)), EPS)
                for d in ("length", "width", "height")
            }
            dim, rel = max(changes.items(), key=lambda kv: kv[1])
            if rel > thr:
                out.append(
                    _f(
                        "QA-008",
                        sev,
                        fb.frame_index,
                        b,
                        f"{dim} {getattr(a, dim):g}->{getattr(b, dim):g} m ({rel:.0%})",
                        f"<= {thr:.0%} per frame",
                        f"Box {dim} changed by {rel:.0%} since frame {fa.frame_index}.",
                        "Check whether the box was re-fitted inconsistently.",
                        heuristic=True,
                        track=key,
                    )
                )
    return out


# --- QA-009 ---------------------------------------------------------------------------------
def abrupt_position_jump(
    frames: list[Frame], _: dict[str, Any], p: dict[str, Any], sev: str
) -> list[Finding]:
    limits: dict[str, float] = p.get("max_speed_mps", {})
    default = float(limits.get("default", 60.0))
    out = []
    for key, obs in _tracks(frames).items():
        for fa, a, fb, b in _pairs(obs):
            dt = (fb.timestamp_us - fa.timestamp_us) / 1e6
            if dt <= 0:
                continue  # QA-007 reports timestamp problems
            speed = math.dist((a.cx, a.cy, a.cz), (b.cx, b.cy, b.cz)) / dt
            limit = float(limits.get(b.class_name, default))
            if speed > limit:
                out.append(
                    _f(
                        "QA-009",
                        sev,
                        fb.frame_index,
                        b,
                        f"{speed:.1f} m/s",
                        f"<= {limit:g} m/s for {b.class_name}",
                        f"Centre moved {speed * dt:.2f} m in {dt:.2f} s since frame "
                        f"{fa.frame_index}, implying {speed:.1f} m/s.",
                        "Check for a misplaced box or a wrong track association.",
                        heuristic=True,
                        track=key,
                    )
                )
    return out


# --- QA-010 ---------------------------------------------------------------------------------
def abrupt_yaw_change(
    frames: list[Frame], _: dict[str, Any], p: dict[str, Any], sev: str
) -> list[Finding]:
    thr = float(p.get("max_yaw_change_rad", 0.5))
    out = []
    for key, obs in _tracks(frames).items():
        for fa, a, fb, b in _pairs(obs):
            d = abs(wrap_angle(b.yaw - a.yaw))
            if d > thr:
                out.append(
                    _f(
                        "QA-010",
                        sev,
                        fb.frame_index,
                        b,
                        f"{d:.3f} rad",
                        f"<= {thr:g} rad",
                        f"Heading changed by {d:.2f} rad since frame {fa.frame_index}.",
                        "Check for a flipped heading (often ~pi) on the box.",
                        heuristic=True,
                        track=key,
                    )
                )
    return out


# --- QA-011 ---------------------------------------------------------------------------------
def boundary_drift(
    frames: list[Frame], _: dict[str, Any], p: dict[str, Any], sev: str
) -> list[Finding]:
    window = int(p.get("window_frames", 5))
    thr = float(p.get("min_net_relative_change", 0.15))
    min_step = float(p.get("min_step_relative", 0.005))
    out = []
    for key, obs in _tracks(frames).items():
        for dim in ("length", "width", "height"):
            vals = [getattr(o, dim) for _, o in obs]
            run_start, direction = 0, 0
            for i in range(1, len(vals) + 1):
                step = 0
                if i < len(vals):
                    rel = (vals[i] - vals[i - 1]) / max(abs(vals[i - 1]), EPS)
                    step = 1 if rel > min_step else -1 if rel < -min_step else 0
                if i < len(vals) and step != 0 and step == direction:
                    continue
                # run [run_start, i-1] ended
                steps = (i - 1) - run_start
                if direction != 0 and steps >= window:
                    v0, v1 = vals[run_start], vals[i - 1]
                    net = abs(v1 - v0) / max(abs(v0), EPS)
                    if net > thr:
                        fr_end, o_end = obs[i - 1]
                        out.append(
                            _f(
                                "QA-011",
                                sev,
                                fr_end.frame_index,
                                o_end,
                                f"{dim} {v0:g}->{v1:g} m ({net:.0%}) over {steps} frames",
                                f"net > {thr:.0%} over >= {window} monotonic frames",
                                f"Box {dim} drifted steadily from frame "
                                f"{obs[run_start][0].frame_index} to {fr_end.frame_index}. "
                                "Review warning, not ground truth.",
                                "Compare against the points: is the box boundary creeping?",
                                heuristic=True,
                                track=key,
                            )
                        )
                run_start, direction = i - 1, step
    return out


# --- QA-012 ---------------------------------------------------------------------------------
def box_overlap(
    frames: list[Frame], _: dict[str, Any], p: dict[str, Any], sev: str
) -> list[Finding]:
    thr = float(p.get("max_bev_iou", 0.3))
    excluded = {frozenset(pair) for pair in p.get("exclude_class_pairs", [])}
    out = []
    for fr in frames:
        objs = fr.objects
        for i in range(len(objs)):
            for j in range(i + 1, len(objs)):
                a, b = objs[i], objs[j]
                if a.object_id == b.object_id:
                    continue  # QA-004 covers duplicate IDs
                if frozenset((a.class_name, b.class_name)) in excluded:
                    continue
                iou = bev_iou(
                    (a.cx, a.cy, a.length, a.width, a.yaw), (b.cx, b.cy, b.length, b.width, b.yaw)
                )
                if iou > thr:
                    first, second = sorted((a, b), key=lambda o: o.object_id)
                    out.append(
                        _f(
                            "QA-012",
                            sev,
                            fr.frame_index,
                            second,
                            f"BEV IoU {iou:.2f}",
                            f"<= {thr:g}",
                            f"Box overlaps '{first.object_id}' (bird's-eye IoU {iou:.2f}).",
                            "Check for a duplicate/ghost box or merge error.",
                            heuristic=True,
                        )
                    )
    return out


# --- QA-013 ---------------------------------------------------------------------------------
def required_attributes(
    frames: list[Frame], cfg: dict[str, Any], _: dict[str, Any], sev: str
) -> list[Finding]:
    req: dict[str, dict[str, Any]] = cfg.get("required_attributes", {})
    out = []
    for fr, o in _objects(frames):
        rules = {**req.get("*", {}), **req.get(o.class_name, {})}
        for attr, spec in sorted(rules.items()):
            if attr not in o.attributes:
                problem = "missing"
            elif (
                spec == "bool"
                and not isinstance(o.attributes[attr], bool)
                or isinstance(spec, list)
                and o.attributes[attr] not in spec
            ):
                problem = f"invalid value {o.attributes[attr]!r}"
            else:
                continue
            expected = "boolean" if spec == "bool" else f"one of {spec}"
            out.append(
                _f(
                    "QA-013",
                    sev,
                    fr.frame_index,
                    o,
                    f"{attr}: {problem}",
                    expected,
                    f"Required attribute '{attr}' is {problem}.",
                    "Fill in the attribute per the SOP.",
                )
            )
    return out


RULES: dict[str, RuleFn] = {
    "QA-001": class_taxonomy,
    "QA-002": box_dimensions,
    "QA-003": coordinate_range,
    "QA-004": duplicate_object_id,
    "QA-005": missing_track_id,
    "QA-006": track_class_consistency,
    "QA-007": frame_sequence,
    "QA-008": abrupt_size_change,
    "QA-009": abrupt_position_jump,
    "QA-010": abrupt_yaw_change,
    "QA-011": boundary_drift,
    "QA-012": box_overlap,
    "QA-013": required_attributes,
}
