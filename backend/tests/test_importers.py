"""Importer tests (REQ-001, REQ-004, REQ-006, REQ-038)."""

import json

import pytest

from app import synthetic
from app.importers.parse import ImportFailed, parse_csv, parse_json

LIMITS = {"max_frames": 2000, "max_objects": 200_000}


def doc(frames: list[dict]) -> bytes:  # type: ignore[type-arg]
    return json.dumps({"schema_version": "1.0", "coordinate_units": "m", "frames": frames}).encode()


def good_obj(**kw: object) -> dict:  # type: ignore[type-arg]
    o = {
        "object_id": "a",
        "track_id": "t",
        "class_name": "car",
        "center": [1, 2, 0.5],
        "size": [4, 2, 1.5],
        "yaw": 0.1,
        "attributes": {"occlusion": "none"},
    }
    o.update(kw)
    return o


def test_synthetic_json_and_csv_import_identically() -> None:
    scene = synthetic.generate_scene()
    j = parse_json(synthetic.scene_to_json(scene).encode(), **LIMITS)
    c = parse_csv(synthetic.scene_to_csv(scene).encode(), **LIMITS)
    assert j.frames == c.frames
    assert j.summary["frames"] == 39
    assert j.summary["rejected_records"] == 0
    assert j.summary["synthetic_flag"] is True
    assert "vehicle_unknown" in j.summary["classes"]  # semantic issues are kept for QA


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        ({"center": [1, 2]}, "center"),
        ({"size": [4, "x", 1]}, "size"),
        ({"object_id": ""}, "object_id"),
        ({"yaw": None}, "yaw"),
        ({"confidence": 1.5}, "confidence"),
    ],
)
def test_bad_object_is_rejected_with_reason(bad: dict, reason: str) -> None:  # type: ignore[type-arg]
    r = parse_json(
        doc([{"frame_index": 0, "timestamp_us": 0, "objects": [good_obj(), good_obj(**bad)]}]),
        **LIMITS,
    )
    assert r.summary["accepted_objects"] == 1
    assert r.summary["rejected_records"] == 1
    assert reason in r.summary["rejections"][0]["reason"]


@pytest.mark.parametrize(
    ("fragment", "field"),
    [
        (b'"center":[NaN,0,0],"size":[1,1,1],"yaw":0', "center"),
        (b'"center":[0,0,0],"size":[1,Infinity,1],"yaw":0', "size"),
        (b'"center":[0,0,0],"size":[1,1,1],"yaw":-Infinity', "yaw"),
    ],
)
def test_non_finite_values_rejected(fragment: bytes, field: str) -> None:
    raw = (
        b'{"schema_version":"1.0","coordinate_units":"m","frames":[{"frame_index":0,'
        b'"timestamp_us":0,"objects":[{"object_id":"a","class_name":"car",' + fragment + b"}]}]}"
    )
    r = parse_json(raw, **LIMITS)
    assert r.summary["accepted_objects"] == 0
    assert r.summary["rejected_records"] == 1
    assert field in r.summary["rejections"][0]["reason"]


@pytest.mark.parametrize(
    ("payload", "match"),
    [
        (b"not json", "invalid JSON"),
        (b"[]", "must be an object"),
        (
            json.dumps({"schema_version": "9", "coordinate_units": "m", "frames": []}).encode(),
            "schema_version",
        ),
        (
            json.dumps({"schema_version": "1.0", "coordinate_units": "ft", "frames": []}).encode(),
            "units",
        ),
        (
            json.dumps({"schema_version": "1.0", "coordinate_units": "m", "frames": {}}).encode(),
            "list",
        ),
        (doc([]), "no valid frames"),
    ],
)
def test_whole_file_failures(payload: bytes, match: str) -> None:
    with pytest.raises(ImportFailed, match=match):
        parse_json(payload, **LIMITS)


def test_frame_level_validation() -> None:
    r = parse_json(
        doc(
            [
                {"frame_index": 0, "timestamp_us": 0, "objects": [good_obj()]},
                {"frame_index": -1, "timestamp_us": 5, "objects": []},
                {"frame_index": 0, "timestamp_us": 999, "objects": []},  # conflicting duplicate
                {"frame_index": 1, "timestamp_us": "x", "objects": []},
                {"frame_index": 2, "timestamp_us": 200, "objects": [good_obj(object_id="b")]},
                {
                    "frame_index": 2,
                    "timestamp_us": 200,
                    "objects": [good_obj(object_id="c")],
                },  # merged
            ]
        ),
        **LIMITS,
    )
    assert [f.frame_index for f in r.frames] == [0, 2]
    assert [o.object_id for o in r.frames[1].objects] == ["b", "c"]
    reasons = " ".join(x["reason"] for x in r.summary["rejections"])
    assert (
        "non-negative" in reasons and "different timestamp" in reasons and "timestamp_us" in reasons
    )
    assert any("merged" in w for w in r.summary["warnings"])


def test_duplicate_object_ids_are_kept_for_qa() -> None:
    r = parse_json(
        doc([{"frame_index": 0, "timestamp_us": 0, "objects": [good_obj(), good_obj()]}]), **LIMITS
    )
    assert len(r.frames[0].objects) == 2


def test_frame_and_object_limits() -> None:
    frames = [{"frame_index": i, "timestamp_us": i, "objects": [good_obj()]} for i in range(5)]
    with pytest.raises(ImportFailed, match="too many frames"):
        parse_json(doc(frames), max_frames=4, max_objects=100)
    with pytest.raises(ImportFailed, match="too many objects"):
        parse_json(doc(frames), max_frames=10, max_objects=4)


def test_csv_missing_columns_and_bad_rows() -> None:
    with pytest.raises(ImportFailed, match="missing required columns"):
        parse_csv(b"frame_index,object_id\n0,a\n", **LIMITS)
    header = ",".join(synthetic.CSV_COLUMNS)
    rows = [
        "0,0,a,t,car,1,2,0.5,4,2,1.5,0,,none,true",
        "0,0,b,t2,car,x,2,0.5,4,2,1.5,0,,none,true",  # bad number
        "zz,0,c,t3,car,1,2,0.5,4,2,1.5,0,,none,true",  # bad frame index
        "0,0,d,,cone,1,2,0.5,nan,2,1.5,0,,none,",  # NaN size
    ]
    r = parse_csv(("\n".join([header, *rows]) + "\n").encode(), **LIMITS)
    assert [o.object_id for o in r.frames[0].objects] == ["a"]
    assert r.summary["rejected_records"] == 3
    assert r.frames[0].objects[0].attributes == {"occlusion": "none", "is_moving": True}


def test_csv_rejects_non_utf8() -> None:
    with pytest.raises(ImportFailed, match="UTF-8"):
        parse_csv(b"\xff\xfe\x00bad", **LIMITS)


def test_rejection_list_is_capped() -> None:
    objs = [good_obj(object_id="") for _ in range(250)] + [good_obj()]
    r = parse_json(doc([{"frame_index": 0, "timestamp_us": 0, "objects": objs}]), **LIMITS)
    assert r.summary["rejected_records"] == 250
    assert len(r.summary["rejections"]) == 200
    assert r.summary["rejections_truncated"] is True
