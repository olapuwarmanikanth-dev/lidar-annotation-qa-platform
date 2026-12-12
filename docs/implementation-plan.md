# Implementation Plan and Acceptance Criteria

| Phase | Scope | Acceptance (verified by running) |
|---|---|---|
| 2 | Scaffold: backend package, config, Alembic migration 0001, /health and /ready, seed, synthetic generator, .env.example, .gitignore | `alembic upgrade head` works on a fresh database; `/ready` returns 200; the generator gives byte-identical output for a fixed seed |
| 3 | Importers, 13 QA rules, engine, services (import, QA run, review, reports, audit), auth and RBAC, all API routes | pytest green: rule boundary tests, importer tests, API permission, transition and pagination tests, determinism test |
| 4 | Frontend: login, dashboard, datasets/import, 3D viewer, findings review, rule sets, audit, SOP; loading, empty and error states; mobile layout | `npm run build`, lint and vitest pass |
| 5 | Optional AI triage (mock provider by default, Anthropic adapter), suggestion card with Accept/Dismiss; rule-set editing UI; export filters match the UI | AI tests pass with no API key; a suggestion never changes status without Accept; export filter test passes |
| 6 | Rate limits, security headers, structured logs, upload hardening | Security tests pass |
| 7 | GitHub Actions: ruff, mypy, pytest against a Postgres service, frontend lint/test/build, Docker build, gitleaks; Dockerfile and compose | CI green on GitHub |
| 8 | README, screenshots via Playwright, demo script, case study, final audit against this matrix | Clean-clone run following the README |

## Assumptions

1. No real sensor point clouds. The viewer draws a deterministic synthetic point cloud around each box plus a ground plane, and is labelled as a lightweight viewer.
2. Imports are synchronous with caps of 20 MB, 2,000 frames and 200,000 objects. The background queue is on the roadmap.
3. Demo users are created by the seed script with passwords taken from env vars. The README tells you to change them.
4. Live deployment target: Render (API + static site) + Neon (Postgres), free tiers, signed in with GitHub. Set up in Phase 7. The public demo runs AI in `mock` mode, so no paid key is exposed.
