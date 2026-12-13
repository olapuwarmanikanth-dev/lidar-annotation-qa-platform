# Data Model

Geometry follows the convention in [annotation-schema.md](annotation-schema.md): metres, radians, a right-handed ego frame with z up. All timestamps are UTC.

```mermaid
erDiagram
  users }o--|| roles : has
  projects ||--o{ datasets : contains
  datasets ||--o{ dataset_versions : versions
  dataset_versions ||--o{ import_runs : "produced by"
  dataset_versions ||--o{ frames : has
  dataset_versions ||--o{ tracks : has
  frames ||--o{ annotations : has
  tracks ||--o{ annotations : groups
  qa_rule_sets ||--o{ qa_rules : defines
  qa_runs }o--|| dataset_versions : checks
  qa_runs }o--|| qa_rule_sets : uses
  qa_runs ||--o{ qa_findings : yields
  qa_findings ||--o{ reviews : "status history"
  qa_findings ||--o{ comments : has
  qa_findings ||--o{ ai_suggestions : "optional AI triage"
  users ||--o{ audit_events : performs
```

## Tables (key columns)

| Table | Key columns | Notes |
|---|---|---|
| roles | id, name (admin, annotator, reviewer, viewer) | seeded |
| users | id, email (unique), password_hash, role_id, is_active, created_at | argon2 hash |
| projects | id, name (unique), description, created_by, created_at | |
| datasets | id, project_id, name, is_synthetic, created_at | unique (project_id, name) |
| dataset_versions | id, dataset_id, version_no, source_filename, source_sha256, source_format, importer_version, stored_path (internal only), created_at | unique (dataset_id, version_no); immutable |
| import_runs | id, dataset_version_id (nullable on total failure), status, summary JSONB, started_by, started_at, finished_at | summary schema varies by format, so JSONB is justified |
| frames | id, dataset_version_id, frame_index, timestamp_us | unique (dataset_version_id, frame_index) |
| tracks | id, dataset_version_id, track_key | unique (dataset_version_id, track_key) |
| annotations | id, frame_id, track_id (nullable), object_key, class_name, cx, cy, cz, length, width, height, yaw, confidence, attributes JSONB | indexes: frame_id, track_id, class_name. Duplicates are allowed here so QA can flag them |
| qa_rule_sets | id, name, version_no, config JSONB (taxonomy, required attrs, ranges), is_active, created_by, created_at | immutable once used by a run; editing creates a new version |
| qa_rules | id, rule_set_id, rule_id (e.g. QA-009), enabled, severity, params JSONB | unique (rule_set_id, rule_id) |
| qa_runs | id, dataset_version_id, rule_set_id, engine_version, status, counts JSONB, started_by, started_at, finished_at | |
| qa_findings | id, qa_run_id, rule_id, severity, frame_index, object_key, track_key, measured_value, threshold, explanation, suggested_action, is_heuristic, status, assignee_id, is_false_positive, waive_reason, updated_at | indexes: (qa_run_id, status), (qa_run_id, severity), rule_id |
| reviews | id, finding_id, from_status, to_status, reason, actor_id, created_at | append-only |
| comments | id, finding_id, author_id, body, created_at | |
| ai_suggestions | id, finding_id, provider, model, suggested_status, likely_false_positive, confidence, rationale, evidence_refs JSONB, latency_ms, input_tokens, output_tokens, decision (pending/accepted/dismissed), decided_by, created_at | output JSONB is schema-validated |
| audit_events | id, actor_id, action, entity_type, entity_id, details JSONB, created_at | append-only; index (entity_type, entity_id) |

## Reproducibility

A finding traces back as `qa_run → (dataset_version.source_sha256, importer_version) + (rule_set.version_no) + engine_version`. Re-running the same triple gives identical findings (REQ-040).

## Reset

`python -m app.cli reset-db --yes` (run from `backend/`) drops and recreates the schema through Alembic, then seeds roles, demo users and the synthetic dataset.
