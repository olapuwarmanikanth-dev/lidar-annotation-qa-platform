import json
import math

from app import synthetic

RULES = {f"QA-{n:03d}" for n in range(1, 14)}


def test_same_seed_is_byte_identical() -> None:
    a = synthetic.scene_to_json(synthetic.generate_scene(42))
    b = synthetic.scene_to_json(synthetic.generate_scene(42))
    assert a == b
    assert synthetic.scene_to_csv(synthetic.generate_scene(42)) == synthetic.scene_to_csv(
        synthetic.generate_scene(42)
    )


def test_different_seed_changes_jitter_only() -> None:
    a = synthetic.generate_scene(1)
    b = synthetic.generate_scene(2)
    assert len(a.frames) == len(b.frames)
    assert synthetic.scene_to_json(a) != synthetic.scene_to_json(b)


def test_output_is_labelled_synthetic_and_follows_schema() -> None:
    doc = json.loads(synthetic.scene_to_json(synthetic.generate_scene()))
    assert doc["synthetic"] is True
    assert doc["schema_version"] == "1.0"
    assert doc["coordinate_units"] == "m"
    for frame in doc["frames"]:
        assert isinstance(frame["frame_index"], int)
        for obj in frame["objects"]:
            assert len(obj["center"]) == 3 and len(obj["size"]) == 3
            assert all(math.isfinite(v) for v in [*obj["center"], *obj["size"], obj["yaw"]])
            assert "occlusion" in obj["attributes"]


def test_covers_required_object_types() -> None:
    classes = {o["class_name"] for f in synthetic.generate_scene().frames for o in f["objects"]}
    assert {"car", "pedestrian", "cyclist", "traffic_sign", "barrier", "traffic_cone"} <= classes


def test_every_rule_has_an_injected_defect() -> None:
    assert {d.rule_id for d in synthetic.generate_scene().defects} == RULES


def test_frame_gap_is_present() -> None:
    indices = [f["frame_index"] for f in synthetic.generate_scene().frames]
    assert synthetic.SKIPPED_FRAME not in indices
    assert len(indices) == synthetic.NUM_FRAMES - 1


def test_csv_has_one_row_per_object() -> None:
    scene = synthetic.generate_scene()
    rows = synthetic.scene_to_csv(scene).strip().split("\n")
    assert rows[0].split(",") == synthetic.CSV_COLUMNS
    assert len(rows) - 1 == sum(len(f["objects"]) for f in scene.frames)
