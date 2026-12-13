# AI Triage Assist (optional)

AI triage is an optional helper for reviewers. Rule-based QA stays the baseline: every finding comes from a deterministic rule, and the AI never creates, deletes or changes findings by itself.

## What it does

For one finding, a reviewer can click **Get AI suggestion**. The assistant receives a compact, structured context:

- the rule definition, measured value and threshold
- the object's annotation in the flagged frame and its ±2 neighbouring frames in the same track
- the rule's known-false-positive notes

It returns strict JSON validated against a Pydantic schema:

```json
{
  "suggested_status": "accepted | rejected | in_review",
  "likely_false_positive": true,
  "confidence": "low | medium | high",
  "rationale": "short explanation that cites the measured values",
  "evidence_refs": ["frame:12/object:obj-0003"]
}
```

## Safety model

| Control | How |
|---|---|
| Optional | Off unless `AI_PROVIDER` is set. The default is `mock`, a deterministic local heuristic, so the demo and CI need no API key |
| Reviewer confirms | The suggestion is stored in `ai_suggestions`. The finding status changes only if a reviewer clicks Accept, which goes through the normal review state machine and audit log |
| Explainable | The rationale must cite values present in the context. `evidence_refs` that point outside the context are rejected |
| Prompt injection | Annotation attributes and names are untrusted data. They are passed as JSON fields, never as instructions. The model has no tools and no write access |
| Bounded cost | One call per click, rate-limited, max tokens capped, provider and model logged with latency and token counts. Prompt content is not logged |
| Labelled | The UI shows "AI suggestion — verify before accepting" along with the provider and model |

## Applying a suggestion

Accepting goes through the same review state machine as a manual change, with the reason `AI suggestion #<id> accepted by reviewer`. If the suggested status is two steps away (for example `new → accepted`), it is applied as two audited transitions via `in_review`. If no legal path exists (for example the finding is already `fixed`), the API returns 409 and the reviewer decides manually. Dismissing records the decision and changes nothing else. A suggestion can be decided once.

## Providers

- `mock` (default): deterministic heuristics that read only numeric and structural fields, never free text:
  - a temporal rule (QA-008..011) next to a missing frame → `rejected`, likely false positive
  - a yaw change of about π → heading flip: `accepted` for vehicles, `rejected` for symmetric classes (cones, barriers)
  - a deterministic rule (not heuristic) → `accepted`, high confidence
  - otherwise → `in_review`, low confidence
- `anthropic` (optional, `pip install .[ai]`): one Messages API call through the official `anthropic` Python SDK.
  - Model from `ANTHROPIC_MODEL` (default `claude-opus-5-5`), `max_tokens` capped by `ANTHROPIC_MAX_TOKENS` (default 4096), effort `low`.
  - Structured output (`output_config.format` with a JSON Schema). The reply is still validated against the Pydantic model, and extra keys are rejected.
  - Server-side refusal fallback is enabled (`fallbacks: "default"`).
  - A refusal, a truncated reply, a schema mismatch, or an HTTP or network error becomes a 502 with a safe message. Nothing is stored.
  - Credentials come from `ANTHROPIC_API_KEY`, or from the SDK's own environment resolution. The key is never logged or returned.

## Endpoints

| Method | Path | Who |
|---|---|---|
| GET | /api/v1/ai/status | any signed-in user |
| GET | /api/v1/findings/{id}/ai-suggestions | any signed-in user |
| POST | /api/v1/findings/{id}/ai-suggestion | reviewer, admin; 10/min |
| POST | /api/v1/ai-suggestions/{id}/decision | reviewer, admin; `{accept: bool}` |

## Tests

`backend/tests/test_ai.py`:

- The mock provider and the API: no status change without Accept; the two-step apply is audited; a second decision returns 409; viewers and annotators get 403; `off` returns 503; the 11th request in a minute returns 429.
- Evidence outside the context is rejected.
- Prompt-injection fixture: attribute text is truncated, kept as data, ignored by the mock, and never placed in the system prompt.
- The Anthropic adapter runs through the real SDK with a mocked HTTP transport. The tests check the request shape (beta header, `output_config`, no tools) and the failure modes (refusal, `max_tokens`, bad JSON, extra keys, 429, 401, 500).

The UI test is `frontend/src/test/aiCard.test.tsx`; the E2E test is in `e2e/demo.spec.ts` (screenshot 08). No live model call is made in CI.

No accuracy claim is made for the AI suggestions. Any evaluation will be published with its fixture set.
