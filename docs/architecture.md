# Architecture

## Overview

```mermaid
flowchart LR
  U[Browser<br/>React + TS + react-three-fiber] -->|JSON over HTTPS, Bearer JWT| API[FastAPI app]
  API --> SVC[Services<br/>import · QA · review · reports · audit]
  SVC --> QA[QA engine<br/>pure functions, versioned rule set]
  SVC --> DB[(PostgreSQL 16)]
  SVC -.optional.-> AI[AI triage adapter<br/>mock | anthropic]
  SVC --> FS[(DATA_DIR<br/>immutable uploads,<br/>content-addressed)]
```

It is a single deployable backend plus a static frontend, with no microservices. The QA engine is a pure-Python package with no database access: it takes normalized frames and a rule-set config and returns findings. That makes it deterministic and easy to unit-test.

## Components

| Component | Responsibility |
|---|---|
| `backend/app/api` | HTTP routers, request/response schemas, pagination, auth dependencies |
| `backend/app/importers` | Parse JSON/CSV, structural validation, build the import summary |
| `backend/app/qa` | Rule implementations, rule registry, engine runner. No I/O |
| `backend/app/services` | Orchestration: storage, import runs, QA runs, review state machine, reports, audit |
| `backend/app/ai` | Optional provider-agnostic AI triage: mock and Anthropic providers, strict output schema. Suggestions only |
| `backend/app/db` | SQLAlchemy 2.0 models, session, Alembic migrations |
| `backend/app/core` | Config (pydantic-settings), security (JWT, password hashing), rate limiting, logging |
| `frontend/src` | Pages: Login, Dashboard, Datasets, Import, Viewer, Findings, Rule sets, Audit, SOP |
| `scripts/` | Synthetic data generator, seed, reset, demo runner |

## Key flows

**Import:** upload → size/type check → SHA-256 → store original as `DATA_DIR/uploads/<sha256>.<ext>` (never overwritten) → parse and validate → write `dataset_version` with frames, tracks and annotations in one transaction → `import_run` summary → audit event.

**QA run:** choose a dataset version and a rule-set version → load normalized frames → `engine.run(frames, ruleset)` → findings are sorted deterministically by (frame, object, rule) → bulk insert → audit event.

**Review:** a finding status change is checked against the state machine → `reviews` row (who, from → to, reason) → audit event.

## Technology choices

| Choice | Why |
|---|---|
| FastAPI + Pydantic v2 | Typed validation and automatic OpenAPI docs |
| SQLAlchemy 2 + Alembic | Explicit migrations, works with Postgres in CI |
| PostgreSQL 16 | JSONB for import summaries and rule params; solid indexing |
| react-three-fiber + drei | Declarative Three.js with ready-made orbit controls; runs without a GPU server |
| JWT bearer (short-lived) | Simple for an SPA. No cookies means no CSRF surface. Trade-off: the token sits in memory/sessionStorage and XSS could expose it, so it is mitigated with CSP and short expiry |
| Synchronous import with a size cap | Avoids Redis/Celery for v1; the queue is on the roadmap |

## Folder structure

```
backend/
  app/{api,core,db,importers,qa,services}/
  alembic/
  tests/{qa/, fixtures/}
  pyproject.toml
frontend/
  src/{pages,components,viewer,api}/
scripts/  generate_synthetic.py  seed_demo_data.py  reset_db.py
docs/
.github/workflows/ci.yml
Dockerfile  compose.yaml  .env.example  README.md  LICENSE (MIT)
```

## Runtime targets

Python 3.12, Node 24 LTS, PostgreSQL 16.
