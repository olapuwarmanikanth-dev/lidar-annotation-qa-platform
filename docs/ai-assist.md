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

## Providers

- `mock`: deterministic rules such as "position jump coincides with a frame gap → likely false positive". Used in tests and the public demo.
- `anthropic`: optional. Reads `ANTHROPIC_API_KEY` from the environment only.

No accuracy claim is made for the AI suggestions. Any evaluation will be published with its fixture set.
