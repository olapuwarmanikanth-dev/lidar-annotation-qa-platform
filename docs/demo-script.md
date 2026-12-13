# Five-minute demo script

Start the stack (`docker compose up --build`, or the local-dev steps in the README) and sign in as `admin@demo.local`. The seed has already imported `synthetic-urban-001` (39 frames, 473 boxes) and run QA with rule set v1.

| # | Do | Point out |
|---|---|---|
| 1 | **Dashboard** | 17 findings (6 errors, 11 warnings) across 13 rules, findings by class and rule, and the trend by run. The pass-rate note says it is a review aid, not an industry metric. |
| 2 | **Datasets → Import** `sample_data/synthetic-urban-001.csv` | The import summary shows frames, objects, tracks, classes, a synthetic flag and rejected rows with reasons. Re-importing creates a new immutable version; nothing is overwritten. |
| 3 | **Run QA** on the new version | Same data and same rule-set version give the same 17 findings: the engine is deterministic. |
| 4 | **Findings**: filter by severity `error` | Filters live in the URL. The CSV and JSON exports use the same filters and carry the rule-set and engine versions. |
| 5 | Open a **QA-012** (box overlap) finding → **open in 3D** | The viewer jumps to frame 5 and highlights `car-03-ghost`, a duplicate box placed over `car-03`. Try layer and class toggles, the top/front/side views and frame stepping. |
| 6 | Back in Findings, open **QA-009** (position jump) | The finding is marked heuristic: a review warning, not ground truth. Click Mark in review, then Mark accepted, and add a comment. The history shows who changed what. |
| 7 | Open **QA-002** → **Get AI suggestion** | Mock provider (no key). It suggests `accepted` with a rationale citing `height=0` and an evidence ref. The status is still `new` until you click **Accept suggestion**, which applies `new → in_review → accepted` through the state machine. |
| 8 | On any `new` finding, try **Mark waived** with no reason | Rejected: waiving requires a reason. |
| 9 | **Rule sets** → edit a threshold | Saving creates version 2. Old runs still point at version 1. |
| 10 | **Audit log** | Every import, QA run, review, AI suggestion, decision and export is logged. There is no delete route. |
| 11 | Sign in as `viewer@demo.local` | Read-only: no review, import or AI actions. |

## Where the 17 findings come from

`sample_data/injected-defects.json` has 13 entries: 12 injected defects, one for each rule except QA-007, plus the skipped frame 25, which QA-007 reports. Four entries appear twice in the findings: the ghost box exists in frames 5 and 6, and the yaw flip, size spike and position jump are each reported when they start and when they end. That gives 13 + 4 = 17 findings. `backend/tests/test_qa_rules.py` asserts the exact list, which also shows there are no false positives on the clean objects.
