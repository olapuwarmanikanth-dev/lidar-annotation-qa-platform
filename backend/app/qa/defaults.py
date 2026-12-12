"""Default rule set v1. Mirrors docs/qa-rule-catalogue.md and docs/annotation-schema.md."""

from typing import Any

TAXONOMY = [
    "car",
    "truck",
    "bus",
    "pedestrian",
    "cyclist",
    "motorcyclist",
    "traffic_sign",
    "traffic_light",
    "traffic_cone",
    "barrier",
]
DYNAMIC_CLASSES = ["car", "truck", "bus", "pedestrian", "cyclist", "motorcyclist"]

RULE_SET_CONFIG: dict[str, Any] = {
    "taxonomy": TAXONOMY,
    "dynamic_classes": DYNAMIC_CLASSES,
    "required_attributes": {
        "*": {"occlusion": ["none", "partial", "heavy"]},
        **{c: {"is_moving": "bool"} for c in DYNAMIC_CLASSES},
    },
}

# rule_id -> (severity, params)
DEFAULT_RULES: dict[str, tuple[str, dict[str, Any]]] = {
    "QA-001": ("error", {}),
    "QA-002": ("error", {"max_dimension_m": 25.0}),
    "QA-003": ("error", {"xy_range_m": 150.0, "z_min_m": -5.0, "z_max_m": 10.0}),
    "QA-004": ("error", {}),
    "QA-005": ("error", {}),
    "QA-006": ("error", {}),
    "QA-007": ("warning", {"max_index_gap": 1}),
    "QA-008": ("warning", {"max_relative_change": 0.20}),
    "QA-009": (
        "warning",
        {
            "max_speed_mps": {
                "car": 60.0,
                "truck": 45.0,
                "bus": 40.0,
                "motorcyclist": 60.0,
                "cyclist": 20.0,
                "pedestrian": 5.0,
                "default": 60.0,
            }
        },
    ),
    "QA-010": ("warning", {"max_yaw_change_rad": 0.5}),
    "QA-011": ("warning", {"window_frames": 5, "min_net_relative_change": 0.15}),
    "QA-012": ("warning", {"max_bev_iou": 0.30, "exclude_class_pairs": []}),
    "QA-013": ("warning", {}),
}
