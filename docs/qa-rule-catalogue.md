# QA Rule Catalogue (rule set v1)

These are review aids, not ground truth. Thresholds are defaults and can be changed per rule-set version. Rules marked **heuristic** produce *review warnings*: they show something worth checking, not a confirmed error. No score in this tool is an industry-standard accuracy metric.

| Rule | Name | Checks | Default threshold | Severity | Heuristic | Known false positives |
|---|---|---|---|---|---|---|
| QA-001 | Class taxonomy | `class_name` ∉ rule-set taxonomy | — | error | no | New classes not yet added to the taxonomy |
| QA-002 | Box dimensions | any of length, width, height ≤ 0, or above the max size | max 25 m | error | no | Very long articulated trucks |
| QA-003 | Coordinate range | \|cx\|, \|cy\| > range, or cz outside [z_min, z_max] | xy 150 m, z [-5, 10] | error | no | Long-range sensors |
| QA-004 | Duplicate object ID | same `object_id` twice in one frame | — | error | no | — |
| QA-005 | Missing track ID | dynamic class without `track_id` | dynamic classes | error | no | Static objects (excluded by default) |
| QA-006 | Track class consistency | one track has more than one class | — | error | no | Intentional reclassification (e.g. cyclist dismounts → pedestrian) |
| QA-007 | Frame sequence | gap in `frame_index`, or non-increasing timestamps | gap > 1 | warning | no | Intentionally sub-sampled datasets |
| QA-008 | Abrupt size change | relative change of any dimension between consecutive frames of a track | > 20 % | warning | yes | Occlusion recovery |
| QA-009 | Abrupt position jump | centre displacement / Δt above the class speed limit | car 60 m/s, ped 5 m/s, … | warning | yes | Frame drops |
| QA-010 | Abrupt yaw change | \|Δyaw\| (wrapped) between consecutive frames | > 0.5 rad | warning | yes | Sharp turns at low frame rate; heading flips of symmetric objects |
| QA-011 | Boundary drift | one dimension grows or shrinks monotonically over N frames, with net change above the threshold | N = 5, net > 15 % | warning | yes | Objects actually approaching or partly occluded |
| QA-012 | Box overlap | BEV IoU between two boxes in a frame | > 0.3; excluded pairs e.g. (cyclist, bicycle-like) | warning | yes | Rider and vehicle pairs; tight parking |
| QA-013 | Required attributes | an attribute required by the SOP is missing or invalid | per annotation-schema.md | warning | no | — |

That is 13 rules. The blueprint target is 8–12; QA-013 is included because it maps directly to the SOP requirement (REQ-018).

## Finding fields

Each finding carries `rule_id`, `severity`, `frame_index`, `object_key`/`track_key`, `measured_value`, `threshold`, `explanation`, `suggested_action` and `is_heuristic`.

Worked examples with numbers will be added in Phase 3 from the actual test fixtures.
