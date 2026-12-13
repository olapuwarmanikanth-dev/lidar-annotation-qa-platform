# Requirements Traceability Matrix — Project 1

Source: Portfolio Master Blueprint, Project 1 and the common standards. Status values: `TODO`, `PARTIAL`, `DONE`, `BLOCKED`, `NOT IMPLEMENTED`.
Paths: `be/` = `backend/app/`, `fe/` = `frontend/src/`, `t/` = `backend/tests/`.

## A. Dataset and import

| ID | Requirement | Implementation | API / UI | DB | Test | Docs | Status |
|---|---|---|---|---|---|---|---|
| REQ-001 | Documented JSON and CSV formats plus a normalized schema | be/importers/parse.py | POST /datasets/import | — | t/test_importers.py | annotation-schema.md | DONE (Phase 3, tested) |
| REQ-002 | Public-format adapters only after their schemas are verified | — (roadmap) | — | — | — | case-study.md (What I would do next) | NOT IMPLEMENTED (by design in v1) |
| REQ-003 | Upload limits on size and type | be/api/datasets.py, be/core/config.py | Import page error state | — | t/test_api.py::limits | security.md | DONE (415/413/422 tested) |
| REQ-004 | Validate schema, required fields, units, frame IDs, class names, timestamps and duplicate IDs | be/importers/parse.py (structural); QA rules (semantic) | Import summary | import_runs.summary | t/test_importers.py | annotation-schema.md | DONE (Phase 3, tested) |
| REQ-005 | Synthetic scenes covering car, pedestrian, cyclist, sign and lane objects, clearly labelled | be/synthetic.py, be/cli.py (generate) | Banner on dataset | datasets.is_synthetic | t/test_synthetic.py | README | DONE (Phase 2: app/synthetic.py, 7 tests; byte-identical per seed) |
| REQ-006 | Import summary: accepted, rejected, warnings, frames, objects, classes, reasons | be/importers/parse.py | Import result panel | import_runs.summary (JSONB) | t/test_importers.py | api.md | DONE (Phase 3, tested) |
| REQ-007 | Original upload immutable; normalized output stored separately; import version and checksum recorded | be/services/storage.py | — | dataset_versions.source_sha256, importer_version | t/test_api.py (re-import creates a new version; path traversal) | data-model.md | DONE (Phase 3, tested) |

## B. 3D viewer

| ID | Requirement | Implementation | API / UI | DB | Test | Docs | Status |
|---|---|---|---|---|---|---|---|
| REQ-008 | Render the scene (synthetic points plus boxes) with orbit, pan, zoom, reset and top/front/side views | fe/viewer/SceneViewer.tsx, ViewerControls.tsx (ViewButtons) | Viewer page | — | fe/test/scene.test.ts, e2e/demo.spec.ts | screenshots 04, 06 | DONE |
| REQ-009 | Boxes show class, object ID, confidence, frame and track | fe/viewer/SceneViewer.tsx (labels), ObjectPanel | Viewer | — | e2e viewer test | screenshot 06 | DONE |
| REQ-010 | Toggles for points, boxes, labels, axes, grid and per-class visibility; legend and colour map | fe/viewer/ViewerControls.tsx (LayerToggles, Legend) | Viewer | — | fe/test/viewerControls.test.tsx | — | DONE |
| REQ-011 | Selecting an object shows its metadata in a side panel | fe/viewer/ViewerControls.tsx (ObjectPanel) | Viewer | — | fe/test/viewerControls.test.tsx, e2e | screenshot 06 | DONE |
| REQ-012 | Lightweight viewer is clearly labelled and its limits documented | Viewer banner ("points are generated…") | Viewer | — | e2e asserts banner text | README Limitations (Phase 8) | DONE (viewer banner; README Limitations) |

## C. QA rule engine

| ID | Requirement | Implementation | API / UI | DB | Test | Docs | Status |
|---|---|---|---|---|---|---|---|
| REQ-013 | Invalid class, malformed or non-positive dimensions, non-finite values, out-of-range coordinates | be/qa/rules.py (QA-001..003); non-finite rejected at import (be/importers/parse.py) | Findings | qa_findings | t/test_qa_rules.py | qa-rule-catalogue.md | DONE (Phase 3, tested) |
| REQ-014 | Duplicate object ID in a frame, missing track ID, inconsistent class within a track, broken frame sequence | be/qa/rules.py (QA-004..007) | Findings | — | t/qa/ | catalogue | DONE (Phase 3, tested) |
| REQ-015 | Abrupt size, position and yaw change between consecutive frames (configurable) | be/qa/rules.py (QA-008..010) | Findings | qa_rules.params | t/test_qa_rules.py | catalogue | DONE (Phase 3, tested) |
| REQ-016 | Boundary-drift heuristic, labelled as a review warning | be/qa/rules.py (QA-011) | Findings show "heuristic" tag | — | t/qa/ | catalogue | DONE (Phase 3, tested) |
| REQ-017 | Overlap and suspicious-duplicate boxes, with thresholds and exclusions | be/qa/rules.py QA-012 + be/qa/geometry.py (BEV IoU) | Findings | params.exclude_class_pairs | t/qa/ | catalogue | DONE (Phase 3, tested) |
| REQ-018 | Frame consistency, required attributes, allowed taxonomy, SOP rule set | be/qa/rules.py QA-013, be/qa/defaults.py | Findings | qa_rule_sets.config | t/qa/ | annotation-schema.md | DONE (Phase 3, tested) |
| REQ-019 | Each finding carries severity, rule ID, object/frame reference, measured value, threshold, explanation and suggested action | be/qa/types.py Finding | Findings table and detail | qa_findings columns | t/test_qa_rules.py | api.md | DONE (Phase 3, tested) |
| REQ-020 | Rule enable/disable, thresholds, severity levels, rule versioning | be/services/qa_runs.py | Rule settings page (admin) | qa_rule_sets (immutable versions), qa_rules | t/test_api.py | catalogue | DONE (API + tests; admin UI fe/pages/RuleSetsPage.tsx — edit creates a new version) |

## D. Workflow and reporting

| ID | Requirement | Implementation | API / UI | DB | Test | Docs | Status |
|---|---|---|---|---|---|---|---|
| REQ-021 | Entities: projects, datasets, import runs, frames, objects, QA runs, findings, reviews | be/db/models.py | — | all tables | t/test_migrations_and_seed.py | data-model.md | DONE (Phase 3, tested) |
| REQ-022 | Statuses New, In Review, Accepted, Rejected, Fixed, Waived; record who changed status and when | be/services/review.py (state machine) | Finding detail | reviews, audit_events | t/test_api.py (status workflow, waive, reject/reopen) | api.md | DONE (Phase 3, tested) |
| REQ-023 | Comment, assign owner, mark false positive, waive with mandatory reason, export | be/api/qa.py, be/services/review.py | Finding detail | comments, qa_findings.assignee_id, is_false_positive | t/test_api.py | api.md | DONE (Phase 3, tested) |
| REQ-024 | Dashboard: total objects, errors by severity, rule and class, frame pass rate, trend by import, reviewer workload | be/api/admin.py, fe/pages/DashboardPage.tsx | Dashboard page | aggregate queries | t/test_api.py, fe pages test, e2e | screenshot 01 | DONE |
| REQ-025 | CSV and JSON export with run ID, dataset version, rule-set version and timestamp; respects displayed filters | be/services/reports.py | GET /reports/{run_id}, Export button | — | t/test_api.py (reports match filters and include versions; formula injection) | api.md | DONE (Phase 3, tested) |
| REQ-026 | Sample SOP checklist and calibration review page; the heuristic score is not called an industry metric | fe/pages/SopPage.tsx | SOP page | — | manual | SOP page text | DONE |

## Data, API and security

| ID | Requirement | Implementation | API / UI | DB | Test | Docs | Status |
|---|---|---|---|---|---|---|---|
| REQ-027 | Tables listed in the blueprint | be/db/models.py plus Alembic | — | migration 0001 | t/test_migrations_and_seed.py | data-model.md | DONE (Phase 2: migration 0001, 17 tables; upgrade/downgrade tested) |
| REQ-028 | Documented coordinate convention; JSONB only where justified; indexes on project, dataset, frame, class and track | models | — | indexes | migration test | data-model.md | DONE (convention in annotation-schema.md; JSONB only for attributes, summaries, rule params and counts; indexes in migration 0001 back the findings filters) |
| REQ-029 | Endpoints listed in the blueprint plus /health, /ready and OpenAPI | be/api/* | /docs | — | t/test_api_*.py | api.md | DONE (Phase 3, tested) |
| REQ-030 | Optional background queue for large imports | — | — | — | — | case-study.md (What I would do next) | NOT IMPLEMENTED (v1 is synchronous with a size cap) |
| REQ-031 | Auth plus RBAC: admin, annotator, reviewer, viewer | be/core/security.py, be/api/deps.py | Login page | users, roles | t/test_api.py (tokens, per-role permissions) | security.md | DONE (Phase 3, tested) |
| REQ-032 | Reject path traversal, oversize, unsupported formats and unsafe deserialization | be/services/storage.py (content-addressed names), json.loads only | — | — | t/test_api.py, t/test_importers.py, t/test_security.py | security.md | DONE (Phase 3; Phase 6 adds binary-upload rejection; tests in test_api.py, test_security.py) |
| REQ-033 | Never expose file paths or secrets; files kept outside the web root | storage under `DATA_DIR` | — | — | API response test | security.md | DONE (Phase 3; Phase 6 leak test for hashes, paths, secrets; generic 500) |
| REQ-034 | Audit imports, rule changes, reviews and exports; rate-limit login and expensive operations | be/services/audit.py, be/core/ratelimit.py | Audit log page | audit_events | t/test_api.py (audit trail, login rate limit), t/test_ai.py (AI rate limit) | security.md | DONE (audit on import/QA/review/export/login; login 5/min, import & QA 10/min; tested) |
| REQ-035 | Synthetic or public data only | generator | — | — | secret/data scan in CI | README | DONE (seeded generator only; data policy in README and security.md; gitleaks in CI for secrets) |
| REQ-036 | AI suggestions optional, explainable and reviewer-confirmed; rule-based QA stays the baseline | be/ai/{schema,context,providers,triage}.py, be/api/ai.py, fe/components/AiSuggestionCard.tsx | /ai/status, /findings/{id}/ai-suggestion(s), /ai-suggestions/{id}/decision; "AI suggestion" card with Accept / Dismiss | ai_suggestions | t/test_ai.py (23: mock, schema, evidence check, prompt-injection fixture, no auto status change, RBAC, rate limit, Anthropic adapter via mocked transport), fe aiCard.test.tsx (4), e2e AI test | ai-assist.md, screenshot 08 | DONE (no live model call verified — needs a user key) |

## Testing and delivery

| ID | Requirement | Implementation | Status |
|---|---|---|---|
| REQ-037 | Unit tests per rule: valid, invalid, edge and threshold-boundary cases | t/qa/ | DONE (Phase 3, tested) |
| REQ-038 | Importer tests: malformed input, missing fields, units, duplicates, large-file limit | t/test_importers.py | DONE (Phase 3, tested) |
| REQ-039 | API tests: permissions, pagination, validation, transitions, audit | t/test_api_*.py | DONE (Phase 3, tested) |
| REQ-040 | Deterministic test: same dataset and same rule-set version give the same findings | t/test_qa_rules.py + t/test_api.py | DONE (Phase 3, tested) |
| REQ-041 | Frontend tests: filters, review, error states, responsive layout | frontend vitest (17 tests: filters, review, import errors, viewer controls) + Playwright desktop/mobile | DONE |
| REQ-042 | CI runs lint, type checks, unit tests and integration tests against a temporary Postgres | .github/workflows/ci.yml | PARTIAL (.github/workflows/ci.yml written: ruff, mypy, pytest + Postgres service, oxlint/tsc/vitest/build, Playwright E2E, Docker compose smoke test, gitleaks; green run pending first push) |
| REQ-043 | Dockerfile and compose, migrations, seed data, reset process | backend/Dockerfile, frontend/Dockerfile, compose.yaml, backend/docker-entrypoint.sh, app/cli.py (seed, reset-db) | PARTIAL (backend/frontend Dockerfiles, compose.yaml, entrypoint migrate + idempotent seed written; no local Docker, so the build is verified only by the CI docker job after push) |
| REQ-049 | MIT LICENSE file | LICENSE | DONE |
| REQ-044 | README, architecture, ERD, API docs, rule catalogue, case study, limitations | docs/ | DONE (README, architecture, data model/ERD, API, rule catalogue, case study, demo script, deployment, security) |
| REQ-045 | Screenshots or demo of import → view → QA → review → report | docs/screenshots 01–07, generated by frontend/e2e/demo.spec.ts | DONE |
| REQ-046 | Live deployment, linked only after it is verified | Render (API + static frontend) + Neon (Postgres), free tiers; render.yaml | BLOCKED (render.yaml + docs/deployment.md ready; needs the owner's Render and Neon accounts) |
| REQ-047 | Accessible UI states: loading, empty, success, validation error, server error, mobile | fe/components/States.tsx (Loading/Empty/ErrorState), validation errors on import, mobile menu (e2e @mobile) | DONE |
| REQ-048 | Structured logs, pagination, health and readiness | be/core/logging.py | DONE (JSON logs + request id, pagination ≤200, /health, /ready; tested; Phase 6 log-format and no-token-in-logs test) |
