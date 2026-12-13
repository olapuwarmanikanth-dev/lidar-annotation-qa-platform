# Case study: an auditable QA workflow for 3D LiDAR annotations

## The problem

Teams that label 3D bounding boxes for perception models (cars, pedestrians, cones, and so on) need a second line of defence before labels reach training. Typical defects are cheap to state and tedious to find by hand:

- a box with zero height
- an object far outside sensor range
- the same ID used twice in a frame
- a pedestrian track that turns into a cyclist for one frame
- a box that "teleports" 9 m in 0.1 s
- a heading flipped by 180°
- a duplicate box drawn over another one

Finding these is half the job. The other half is a review trail that answers "who decided this was a false positive, and why?"

This project builds that tool end to end, on synthetic data only.

## Approach

**1. Make QA deterministic first.** The engine is a set of pure functions, one per rule, over normalised frames. It does no I/O and has no hidden state. Each QA run records which rule-set version and engine version it used. Findings are sorted by (frame, object, rule), so the same input always produces byte-identical output. Because of this, the rules are easy to unit-test at their thresholds: there are boundary tests for all 13.

**2. Say which checks are facts and which are judgement calls.** Eight rules are facts: taxonomy, dimensions, range, duplicate IDs, missing track IDs, class consistency, frame sequence and required attributes. Five are heuristics: size change, speed jump, yaw flip, drift and BEV overlap. Heuristic findings carry a "review warning — not ground truth" label in the API and the UI, together with the rule's known false-positive patterns (frame drops, occlusion recovery, symmetric objects).

**3. Prove the rules on a scene with known answers.** A seeded generator builds a 39-frame urban scene and injects one defect per rule, writing a manifest of exactly what it injected. The test suite asserts that the engine finds those 17 findings and nothing else. That is a precise check against the scene's own answer key, not a claim about real-world accuracy.

**4. Treat review history as evidence.** Finding status follows an explicit state machine. Waiving needs a reason, and rejecting marks the finding as a false positive. Every transition writes an append-only review row and an audit event. There are no update or delete routes for history, and a test checks the API surface for that.

**5. Add AI only where a human stays in charge.** The optional triage assistant sees a bounded JSON context: the finding and the object's ±2 frames. It has no tools and must return a strict schema whose evidence references exist in that context. It can only suggest. Applying a suggestion is a reviewer's click, and it goes through the same audited state machine. The default provider is a deterministic mock, so the demo and CI need no key. Imported text is treated as untrusted data; a prompt-injection fixture in the tests covers this.

## Decisions and trade-offs

| Decision | Why | Cost |
|---|---|---|
| Synchronous import with caps (20 MB, 2,000 frames, 200,000 objects) | No Redis or worker for v1; simple failure semantics | Large datasets need a queue (not implemented) |
| Content-addressed, write-once uploads and immutable dataset versions | Re-imports can never rewrite history; findings stay traceable to exact inputs | More storage |
| Versioned rule sets (an edit creates a new version) | Old QA runs stay reproducible | Admins see many versions over time |
| JWT bearer in sessionStorage, 30-minute expiry, strict CSP | Simple for an SPA and no CSRF surface | XSS would expose the token, hence the CSP and short expiry |
| Lightweight viewer with generated context points | Runs anywhere with no point-cloud pipeline | Not a substitute for real sensor review; labelled as such |
| In-memory rate limiter | Zero infrastructure | Single instance only |

## Verification

| Check | Result |
|---|---|
| Backend tests (rules, importers, API permissions and transitions, AI, security, migrations) | 153 passing, mypy strict, ruff |
| Frontend tests | 21 vitest tests |
| End-to-end | 5 Playwright tests against the real API and Postgres, desktop and mobile. They also generate the README screenshots |
| CI | Defined for all of the above, plus a Docker compose smoke test and a gitleaks secret scan |

The full requirement-to-test mapping is in [requirements-traceability.md](requirements-traceability.md). Items not done are marked `BLOCKED` or `NOT IMPLEMENTED` rather than hidden.

## What I would do next

- A background import queue and streaming parsing for large datasets.
- Real point-cloud rendering (binary PCD/LAS tiles, level of detail) in the viewer.
- Inter-annotator agreement metrics and reviewer calibration sets.
- A measured evaluation of AI triage on a published, labelled fixture set before making any accuracy claim.
- A shared rate limiter (Redis) and refresh tokens for multi-instance deployments.
