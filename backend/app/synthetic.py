"""Deterministic synthetic LiDAR annotation scene generator.

All output is SYNTHETIC. It is not derived from any real sensor, vehicle, employer or client data.
The scene contains clean tracks plus deliberately injected defects, one or more per QA rule,
so the QA engine can be demonstrated and tested reproducibly. Same seed gives byte-identical output.
"""

from __future__ import annotations

import csv
import io
import json
import math
import random
from dataclasses import dataclass, field
from typing import Any

SCHEMA_VERSION = "1.0"
GENERATOR_VERSION = "1.0.0"
BASE_TS_US = 1_765_584_000_000_000  # fixed epoch so output is stable
FRAME_DT_US = 100_000  # 10 Hz
NUM_FRAMES = 40
SKIPPED_FRAME = 25  # QA-007 injected gap

CSV_COLUMNS = [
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
    "confidence",
    "attr_occlusion",
    "attr_is_moving",
]


@dataclass
class InjectedDefect:
    rule_id: str
    frame_index: int
    object_id: str
    description: str


@dataclass
class Scene:
    frames: list[dict[str, Any]] = field(default_factory=list)
    defects: list[InjectedDefect] = field(default_factory=list)


def _obj(
    object_id: str,
    track_id: str | None,
    class_name: str,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    yaw: float,
    occlusion: str = "none",
    is_moving: bool | None = None,
) -> dict[str, Any]:
    attributes: dict[str, Any] = {"occlusion": occlusion}
    if is_moving is not None:
        attributes["is_moving"] = is_moving
    return {
        "object_id": object_id,
        "track_id": track_id,
        "class_name": class_name,
        "center": [round(v, 3) for v in center],
        "size": [round(v, 3) for v in size],
        "yaw": round(yaw, 4),
        "confidence": None,
        "attributes": attributes,
    }


def generate_scene(seed: int = 42) -> Scene:
    rng = random.Random(seed)  # noqa: S311 - not used for security
    scene = Scene()

    def jitter(scale: float = 0.02) -> float:
        return rng.uniform(-scale, scale)

    frame_indices = [i for i in range(NUM_FRAMES) if i != SKIPPED_FRAME]
    scene.defects.append(InjectedDefect("QA-007", SKIPPED_FRAME + 1, "-", "frame 25 missing"))

    for i in frame_indices:
        t = i * 0.1
        objs: list[dict[str, Any]] = []

        # car-01: moving along +x at 10 m/s
        car1_x = 5.0 + 10.0 * t + (8.0 if i == 30 else 0.0)  # QA-009 position jump at f30
        car1_track: str | None = None if i == 27 else "trk-car-01"  # QA-005 missing track
        objs.append(
            _obj(
                "car-01",
                car1_track,
                "car",
                (car1_x + jitter(), -3.0 + jitter(), 0.85),
                (4.5, 1.9, 1.6),
                0.0 + jitter(0.005),
                is_moving=True,
            )
        )

        # car-02: oncoming, yaw flip at f12 (QA-010)
        yaw2 = math.pi if i != 12 else 0.0
        objs.append(
            _obj(
                "car-02",
                "trk-car-02",
                "car",
                (60.0 - 8.0 * t + jitter(), 3.5 + jitter(), 0.8),
                (4.3, 1.8, 1.5),
                yaw2,
                is_moving=True,
            )
        )

        # car-03: parked; ghost duplicate box at f5-f6 (QA-012 overlap)
        objs.append(
            _obj(
                "car-03",
                "trk-car-03",
                "car",
                (20.0, -6.5, 0.8),
                (4.4, 1.8, 1.5),
                0.02,
                occlusion="partial",
                is_moving=False,
            )
        )
        if i in (5, 6):
            objs.append(
                _obj(
                    "car-03-ghost",
                    "trk-ghost-01",
                    "car",
                    (20.3, -6.4, 0.8),
                    (4.4, 1.8, 1.5),
                    0.02,
                    is_moving=False,
                )
            )

        # truck-01: abrupt width change at f18 (QA-008)
        width = 3.4 if i == 18 else 2.5
        objs.append(
            _obj(
                "truck-01",
                "trk-truck-01",
                "truck",
                (30.0 + 6.0 * t, 7.0 + jitter(), 1.6),
                (9.0, width, 3.2),
                0.0,
                is_moving=True,
            )
        )

        # ped-01: class flip at f20 (QA-006), missing is_moving at f8 (QA-013)
        ped_class = "cyclist" if i == 20 else "pedestrian"
        objs.append(
            _obj(
                "ped-01",
                "trk-ped-01",
                ped_class,
                (15.0 + jitter(), 6.0 - 1.4 * t, 0.9),
                (0.6, 0.6, 1.75),
                -math.pi / 2,
                is_moving=None if i == 8 else True,
            )
        )

        # cyc-01: gradual length drift f15-f21 (+5%/frame, QA-011; below QA-008 threshold)
        drift_steps = min(max(i - 14, 0), 7)
        cyc_len = 1.8 * (1.05**drift_steps)
        objs.append(
            _obj(
                "cyc-01",
                "trk-cyc-01",
                "cyclist",
                (-10.0 + 5.0 * t, -1.5 + jitter(), 0.9),
                (cyc_len, 0.7, 1.7),
                0.0,
                is_moving=True,
            )
        )

        # static lane-related and traffic objects (no track id needed for static classes)
        objs.append(_obj("sign-01", None, "traffic_sign", (35.0, -8.0, 2.5), (0.1, 0.8, 0.8), 0.0))
        objs.append(
            _obj("light-01", None, "traffic_light", (50.0, 10.5, 4.5), (0.4, 0.4, 1.0), 0.0)
        )
        cone2_height = 0.0 if i == 9 else 0.7  # QA-002 zero height at f9
        for k, cx in enumerate((24.0, 26.0, 28.0), start=1):
            h = cone2_height if k == 2 else 0.7
            objs.append(
                _obj(f"cone-0{k}", None, "traffic_cone", (cx, -4.8, 0.35), (0.4, 0.4, h), 0.0)
            )
        objs.append(_obj("barrier-01", None, "barrier", (40.0, -5.2, 0.5), (6.0, 0.5, 1.0), 0.0))

        if i == 22:  # QA-004 duplicate object id within a frame
            objs.append(
                _obj("cone-02", None, "traffic_cone", (26.5, -4.8, 0.35), (0.4, 0.4, 0.7), 0.0)
            )
        if i == 3:  # QA-001 class not in taxonomy
            objs.append(
                _obj(
                    "unk-01",
                    "trk-unk-01",
                    "vehicle_unknown",
                    (45.0, 1.0, 0.8),
                    (4.0, 1.8, 1.5),
                    0.0,
                    is_moving=False,
                )
            )
        if i == 14:  # QA-003 out of range
            objs.append(
                _obj("far-01", None, "traffic_sign", (180.0, 2.0, 2.5), (0.1, 0.8, 0.8), 0.0)
            )

        scene.frames.append(
            {"frame_index": i, "timestamp_us": BASE_TS_US + i * FRAME_DT_US, "objects": objs}
        )

    scene.defects += [
        InjectedDefect("QA-001", 3, "unk-01", "class 'vehicle_unknown' not in taxonomy"),
        InjectedDefect("QA-002", 9, "cone-02", "height 0"),
        InjectedDefect("QA-003", 14, "far-01", "cx = 180 m beyond 150 m range"),
        InjectedDefect("QA-004", 22, "cone-02", "object_id appears twice in frame"),
        InjectedDefect("QA-005", 27, "car-01", "dynamic object without track_id"),
        InjectedDefect("QA-006", 20, "ped-01", "track trk-ped-01 labelled cyclist once"),
        InjectedDefect("QA-008", 18, "truck-01", "width 2.5 -> 3.4 m (+36%)"),
        InjectedDefect("QA-009", 30, "car-01", "8 m jump in one frame"),
        InjectedDefect("QA-010", 12, "car-02", "yaw flips by pi"),
        InjectedDefect("QA-011", 21, "cyc-01", "length grows 5%/frame f15-f21"),
        InjectedDefect("QA-012", 5, "car-03-ghost", "ghost box overlapping car-03 (f5-f6)"),
        InjectedDefect("QA-013", 8, "ped-01", "missing required attribute is_moving"),
    ]
    scene.defects.sort(key=lambda d: (d.rule_id, d.frame_index))
    return scene


def scene_to_json(scene: Scene, dataset_name: str = "synthetic-urban-001") -> str:
    doc = {
        "schema_version": SCHEMA_VERSION,
        "dataset_name": dataset_name,
        "coordinate_units": "m",
        "synthetic": True,
        "generator_version": GENERATOR_VERSION,
        "frames": scene.frames,
    }
    return json.dumps(doc, indent=2) + "\n"


def scene_to_csv(scene: Scene) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for frame in scene.frames:
        for o in frame["objects"]:
            attrs = o["attributes"]
            writer.writerow(
                [
                    frame["frame_index"],
                    frame["timestamp_us"],
                    o["object_id"],
                    o["track_id"] or "",
                    o["class_name"],
                    *o["center"],
                    *o["size"],
                    o["yaw"],
                    "" if o["confidence"] is None else o["confidence"],
                    attrs.get("occlusion", ""),
                    "" if "is_moving" not in attrs else str(attrs["is_moving"]).lower(),
                ]
            )
    return buf.getvalue()


def defects_manifest(scene: Scene) -> str:
    return json.dumps([d.__dict__ for d in scene.defects], indent=2) + "\n"
