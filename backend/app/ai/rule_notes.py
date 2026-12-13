"""Rule names and known false-positive notes. Mirrors docs/qa-rule-catalogue.md."""

RULE_NOTES: dict[str, tuple[str, str]] = {
    "QA-001": ("Class taxonomy", "New classes not yet added to the taxonomy."),
    "QA-002": ("Box dimensions", "Very long articulated trucks."),
    "QA-003": ("Coordinate range", "Long-range sensors."),
    "QA-004": ("Duplicate object ID", "None known."),
    "QA-005": ("Missing track ID", "Static objects (excluded by default)."),
    "QA-006": (
        "Track class consistency",
        "Intentional reclassification (e.g. cyclist dismounts and becomes a pedestrian).",
    ),
    "QA-007": ("Frame sequence", "Intentionally sub-sampled datasets."),
    "QA-008": ("Abrupt size change", "Occlusion recovery."),
    "QA-009": ("Abrupt position jump", "Frame drops make a normal motion look like a jump."),
    "QA-010": (
        "Abrupt yaw change",
        "Sharp turns at low frame rate; heading flips of symmetric objects.",
    ),
    "QA-011": ("Boundary drift", "Objects actually approaching, or becoming partly occluded."),
    "QA-012": ("Box overlap", "Rider and vehicle pairs; tight parking."),
    "QA-013": ("Required attributes", "None known."),
}
