"""Per-rule tests: valid, invalid, edge and threshold-boundary cases (REQ-037)."""

import math

import pytest
from qa_helpers import frame, obj, ruleset, synthetic_frames

from app.qa.engine import ENGINE_VERSION, UnknownRuleError, run
from app.qa.geometry import bev_iou, wrap_angle
from app.qa.types import RuleSetSpec, RuleSpec


def ids(findings):  # type: ignore[no-untyped-def]
    return [(f.rule_id, f.frame_index, f.object_key) for f in findings]


# QA-001 ---------------------------------------------------------------------------------------
def test_qa001_flags_unknown_class_only() -> None:
    fs = run([frame(0, obj("a", class_name="car"), obj("b", class_name="ufo"))], ruleset("QA-001"))
    assert ids(fs) == [("QA-001", 0, "b")]


# QA-002 ---------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("dims", "flagged"),
    [
        ((4.5, 1.9, 1.6), False),
        ((0.0, 1.9, 1.6), True),
        ((4.5, -1.0, 1.6), True),
        ((25.0, 1.9, 1.6), False),
        ((25.001, 1.9, 1.6), True),
        ((1e-6, 1e-6, 1e-6), False),
    ],
)
def test_qa002_dimension_bounds(dims: tuple[float, float, float], flagged: bool) -> None:
    o = obj(length=dims[0], width=dims[1], height=dims[2])
    assert bool(run([frame(0, o)], ruleset("QA-002"))) is flagged


# QA-003 ---------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("center", "flagged"),
    [
        ((150.0, 0.0, 0.0), False),
        ((150.01, 0.0, 0.0), True),
        ((0.0, -150.01, 0.0), True),
        ((0.0, 0.0, -5.0), False),
        ((0.0, 0.0, -5.01), True),
        ((0.0, 0.0, 10.01), True),
    ],
)
def test_qa003_range_boundaries(center: tuple[float, float, float], flagged: bool) -> None:
    o = obj(cx=center[0], cy=center[1], cz=center[2])
    assert bool(run([frame(0, o)], ruleset("QA-003"))) is flagged


def test_qa003_threshold_is_configurable() -> None:
    o = obj(cx=60.0)
    assert run([frame(0, o)], ruleset("QA-003", xy_range_m=50.0))
    assert not run([frame(0, o)], ruleset("QA-003"))


# QA-004 ---------------------------------------------------------------------------------------
def test_qa004_duplicate_id_in_same_frame_only() -> None:
    frames = [frame(0, obj("a"), obj("a", cx=30.0)), frame(1, obj("a"))]
    fs = run(frames, ruleset("QA-004"))
    assert ids(fs) == [("QA-004", 0, "a")]
    assert fs[0].measured_value == "2 occurrences"


# QA-005 ---------------------------------------------------------------------------------------
def test_qa005_dynamic_needs_track_static_does_not() -> None:
    frames = [
        frame(0, obj("car", track_id=None), obj("cone", track_id=None, class_name="traffic_cone"))
    ]
    assert ids(run(frames, ruleset("QA-005"))) == [("QA-005", 0, "car")]


# QA-006 ---------------------------------------------------------------------------------------
def test_qa006_minority_class_frame_is_flagged() -> None:
    frames = [
        frame(i, obj("p", class_name="cyclist" if i == 2 else "pedestrian")) for i in range(5)
    ]
    fs = run(frames, ruleset("QA-006"))
    assert ids(fs) == [("QA-006", 2, "p")]
    assert "pedestrian" in fs[0].threshold


def test_qa006_consistent_track_is_clean() -> None:
    assert not run([frame(i, obj()) for i in range(3)], ruleset("QA-006"))


# QA-007 ---------------------------------------------------------------------------------------
def test_qa007_gap_and_non_increasing_timestamp() -> None:
    frames = [frame(0), frame(1), frame(3), frame(4, ts=200_000)]
    fs = run(frames, ruleset("QA-007"))
    assert [(f.frame_index, f.measured_value.split()[0]) for f in fs] == [
        (3, "index"),
        (4, "timestamp"),
    ]


def test_qa007_gap_threshold_configurable() -> None:
    assert not run([frame(0), frame(2)], ruleset("QA-007", max_index_gap=2))


# QA-008 ---------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("new_width", "flagged"),
    [(2.0, False), (2.4, False), (2.41, True), (1.59, True)],  # 2.4 = exactly +20% (boundary)
)
def test_qa008_relative_size_change(new_width: float, flagged: bool) -> None:
    frames = [frame(0, obj(width=2.0)), frame(1, obj(width=new_width))]
    assert bool(run(frames, ruleset("QA-008"))) is flagged


def test_qa008_just_above_threshold() -> None:
    frames = [frame(0, obj(width=2.0)), frame(1, obj(width=2.41))]
    assert run(frames, ruleset("QA-008"))[0].is_heuristic is True


# QA-009 ---------------------------------------------------------------------------------------
def test_qa009_speed_limit_per_class() -> None:
    car = [frame(0, obj(cx=0.0)), frame(1, obj(cx=5.9))]  # 59 m/s, under 60
    assert not run(car, ruleset("QA-009"))
    ped = [
        frame(0, obj(class_name="pedestrian", cx=0.0)),
        frame(1, obj(class_name="pedestrian", cx=0.6)),
    ]
    fs = run(ped, ruleset("QA-009"))  # 6 m/s > 5
    assert ids(fs) == [("QA-009", 1, "o1")]


def test_qa009_uses_timestamps_across_gaps() -> None:
    frames = [frame(0, obj(cx=0.0)), frame(5, obj(cx=10.0))]  # 10 m in 0.5 s = 20 m/s
    assert not run(frames, ruleset("QA-009"))


def test_qa009_skips_non_increasing_time() -> None:
    frames = [frame(0, obj(cx=0.0)), frame(1, obj(cx=50.0), ts=0)]
    assert not run(frames, ruleset("QA-009"))


# QA-010 ---------------------------------------------------------------------------------------
def test_qa010_wraps_angles() -> None:
    frames = [frame(0, obj(yaw=math.pi - 0.1)), frame(1, obj(yaw=-math.pi + 0.1))]  # Δ = 0.2
    assert not run(frames, ruleset("QA-010"))
    flipped = [frame(0, obj(yaw=0.0)), frame(1, obj(yaw=math.pi))]
    assert ids(run(flipped, ruleset("QA-010"))) == [("QA-010", 1, "o1")]


def test_wrap_angle_range() -> None:
    for a in (-10.0, -math.pi, 0.0, math.pi, 3 * math.pi, 7.5):
        w = wrap_angle(a)
        assert -math.pi < w <= math.pi + 1e-12


# QA-011 ---------------------------------------------------------------------------------------
def test_qa011_monotonic_drift_flagged_once() -> None:
    frames = [frame(i, obj(length=4.0 * 1.04**i)) for i in range(8)]  # 7 steps, +31%
    fs = run(frames, ruleset("QA-011"))
    assert ids(fs) == [("QA-011", 7, "o1")]


def test_qa011_short_run_not_flagged() -> None:
    frames = [frame(i, obj(length=4.0 * 1.05 ** min(i, 4))) for i in range(8)]  # only 4 steps
    assert not run(frames, ruleset("QA-011"))


def test_qa011_oscillation_not_flagged() -> None:
    frames = [frame(i, obj(length=4.0 + (0.3 if i % 2 else 0.0))) for i in range(10)]
    assert not run(frames, ruleset("QA-011"))


# QA-012 ---------------------------------------------------------------------------------------
def test_qa012_overlap_and_exclusions() -> None:
    a, b = obj("a", track_id="ta"), obj("b", track_id="tb", cx=10.3)
    assert ids(run([frame(0, a, b)], ruleset("QA-012"))) == [("QA-012", 0, "b")]
    excl = ruleset("QA-012", exclude_class_pairs=[["car", "car"]])
    assert not run([frame(0, a, b)], excl)


def test_qa012_separate_boxes_clean() -> None:
    a, b = obj("a"), obj("b", cx=20.0)
    assert not run([frame(0, a, b)], ruleset("QA-012"))


def test_bev_iou_known_values() -> None:
    box = (0.0, 0.0, 2.0, 2.0, 0.0)
    assert bev_iou(box, box) == pytest.approx(1.0)
    assert bev_iou(box, (1.0, 0.0, 2.0, 2.0, 0.0)) == pytest.approx(2 / 6)
    assert bev_iou(box, (5.0, 0.0, 2.0, 2.0, 0.0)) == 0.0
    # 45° rotated square of same size: intersection is a regular octagon
    assert bev_iou(box, (0.0, 0.0, 2.0, 2.0, math.pi / 4)) == pytest.approx(
        (8 * (math.sqrt(2) - 1)) / (8 - 8 * (math.sqrt(2) - 1)), rel=1e-6
    )


# QA-013 ---------------------------------------------------------------------------------------
def test_qa013_missing_and_invalid_attributes() -> None:
    frames = [
        frame(
            0,
            obj("ok"),
            obj("miss", attributes={"occlusion": "none"}),
            obj("bad", attributes={"occlusion": "total", "is_moving": "yes"}),
            obj("cone", track_id=None, class_name="traffic_cone", attributes={"occlusion": "none"}),
        )
    ]
    fs = run(frames, ruleset("QA-013"))
    assert sorted((f.object_key, f.measured_value.split(":")[0]) for f in fs) == [
        ("bad", "is_moving"),
        ("bad", "occlusion"),
        ("miss", "is_moving"),
    ]


# Engine ---------------------------------------------------------------------------------------
def test_disabled_rule_produces_nothing() -> None:
    rs = ruleset()
    rules = {
        k: RuleSpec(enabled=False, severity=v.severity, params=v.params)
        for k, v in rs.rules.items()
    }
    assert not run(synthetic_frames(), RuleSetSpec(config=rs.config, rules=rules))


def test_unknown_rule_rejected() -> None:
    rs = RuleSetSpec(config={}, rules={"QA-999": RuleSpec(True, "error", {})})
    with pytest.raises(UnknownRuleError):
        run([], rs)


def test_severity_comes_from_rule_set() -> None:
    rs = ruleset("QA-001")
    rs.rules["QA-001"] = RuleSpec(True, "critical", {})
    assert run([frame(0, obj(class_name="ufo"))], rs)[0].severity == "critical"


def test_every_finding_has_required_fields() -> None:  # REQ-019
    for f in run(synthetic_frames(), ruleset()):
        assert f.rule_id and f.severity and f.measured_value and f.threshold
        assert f.explanation and f.suggested_action
        assert f.frame_index is not None


EXPECTED_SYNTHETIC = [
    ("QA-001", 3, "unk-01"),
    ("QA-012", 5, "car-03-ghost"),
    ("QA-012", 6, "car-03-ghost"),
    ("QA-013", 8, "ped-01"),
    ("QA-002", 9, "cone-02"),
    ("QA-010", 12, "car-02"),
    ("QA-010", 13, "car-02"),
    ("QA-003", 14, "far-01"),
    ("QA-008", 18, "truck-01"),
    ("QA-008", 19, "truck-01"),
    ("QA-006", 20, "ped-01"),
    ("QA-011", 21, "cyc-01"),
    ("QA-004", 22, "cone-02"),
    ("QA-007", 26, None),
    ("QA-005", 27, "car-01"),
    ("QA-009", 30, "car-01"),
    ("QA-009", 31, "car-01"),
]


def test_synthetic_scene_finds_exactly_the_injected_defects() -> None:
    """12 injected defects; 4 of them (ghost f5-6, yaw flip, size spike, jump) are seen on the
    way in and out, so 17 findings. No findings on clean objects."""
    assert ids(run(synthetic_frames(), ruleset())) == EXPECTED_SYNTHETIC


def test_determinism_same_input_same_findings() -> None:  # REQ-040
    a = run(synthetic_frames(), ruleset())
    b = run(list(reversed(synthetic_frames())), ruleset())
    assert a == b
    assert ENGINE_VERSION == "1.0.0"
