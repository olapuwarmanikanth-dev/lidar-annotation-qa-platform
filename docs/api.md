# API Contract (v1)

Base path is `/api/v1`. Auth is `Authorization: Bearer <jwt>`. Errors use `{"detail": "...", "code": "..."}`. Lists take `?page=1&page_size=50`, with a maximum of 200, and return `{items, total, page, page_size}`. Interactive docs are at `/docs` (OpenAPI).

| Method | Path | Roles | Purpose |
|---|---|---|---|
| GET | /health | public | Liveness |
| GET | /ready | public | Database reachable |
| POST | /api/v1/auth/login | public, rate-limited | Returns an access token |
| GET | /api/v1/auth/me | any | Current user and role |
| POST | /api/v1/projects | admin | Create a project |
| GET | /api/v1/projects | any | List projects |
| POST | /api/v1/datasets/import | admin, annotator | multipart: project_id, dataset_name, file (.json/.csv, ≤ 20 MB) → import run and summary |
| GET | /api/v1/datasets | any | List datasets with their latest version |
| GET | /api/v1/datasets/{id}/summary | any | Frames, objects, classes, versions, last import summary |
| GET | /api/v1/dataset-versions/{id}/frames/{frame_index} | any | Annotations for the viewer |
| GET / POST | /api/v1/rule-sets | GET any, POST admin | List rule sets, or create a new version |
| POST | /api/v1/qa-runs | admin, reviewer, annotator; rate-limited | {dataset_version_id, rule_set_id} → run |
| GET | /api/v1/qa-runs/{id} | any | Status, counts, versions |
| GET | /api/v1/findings | any | Filters: run_id, severity, rule_id, class_name, status, frame_index, assignee_id; paginated |
| PATCH | /api/v1/findings/{id}/status | reviewer, admin | {to_status, reason?}; waiving needs a reason |
| PATCH | /api/v1/findings/{id} | reviewer, admin | {assignee_id?, is_false_positive?} |
| POST | /api/v1/findings/{id}/comments | reviewer, admin, annotator | Add a comment |
| GET | /api/v1/ai/status | any | Whether AI assist is on, plus provider and model |
| GET | /api/v1/findings/{id}/ai-suggestions | any | Stored suggestions, newest first |
| POST | /api/v1/findings/{id}/ai-suggestion | reviewer, admin; rate-limited | Optional AI triage suggestion (stored, never applied automatically) |
| POST | /api/v1/ai-suggestions/{id}/decision | reviewer, admin | {accept: bool}; accepting applies the status through the state machine |
| GET | /api/v1/reports/{run_id}?format=csv\|json&<same filters> | any | Export with run_id, dataset version, rule-set version and generated_at |
| GET | /api/v1/dashboard | any | Aggregates for the dashboard |
| GET | /api/v1/audit-events | admin | Paginated audit log |

## Finding status machine

```
New → In Review → Accepted → Fixed
            ↘ Rejected      (false positive; Rejected can go back to In Review)
New / In Review → Waived    (reason required)
```

Any other transition returns `409` with code `invalid_transition`.
