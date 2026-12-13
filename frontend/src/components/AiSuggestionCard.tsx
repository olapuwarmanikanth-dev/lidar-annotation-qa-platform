import { useState } from "react";
import { request } from "../api/client";
import type { AiStatus, AiSuggestion } from "../api/types";
import { useAsync } from "../hooks/useAsync";
import { StatusBadge } from "./States";

/** Optional AI triage. A suggestion changes nothing until a reviewer clicks Accept. */
export function AiSuggestionCard({
  findingId,
  canAct,
  onApplied,
}: {
  findingId: number;
  canAct: boolean;
  onApplied: () => void;
}) {
  const status = useAsync(() => request<AiStatus>("/api/v1/ai/status"), []);
  const list = useAsync(() => request<AiSuggestion[]>(`/api/v1/findings/${findingId}/ai-suggestions`), [findingId]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!status.data?.enabled) return null;
  const latest = list.data?.[0];

  async function run(fn: () => Promise<unknown>, applied = false) {
    setBusy(true);
    setError(null);
    try {
      await fn();
      list.reload();
      if (applied) onApplied();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  const ask = () => run(() => request(`/api/v1/findings/${findingId}/ai-suggestion`, { method: "POST" }));
  const decide = (accept: boolean) =>
    run(
      () =>
        request(`/api/v1/ai-suggestions/${latest!.id}/decision`, {
          method: "POST",
          body: JSON.stringify({ accept }),
        }),
      accept,
    );

  return (
    <section className="ai-card" aria-label="AI suggestion">
      <h3>
        AI suggestion <span className="badge badge-heuristic">verify before accepting</span>
      </h3>
      {latest ? (
        <>
          <p className="small muted">
            {latest.provider} · {latest.model} · {latest.latency_ms} ms
            {latest.input_tokens !== null && ` · ${latest.input_tokens} in / ${latest.output_tokens} out tokens`}
          </p>
          <p>
            Suggests <StatusBadge status={latest.suggested_status} /> · confidence <strong>{latest.confidence}</strong>
            {latest.likely_false_positive && <> · likely false positive</>}
          </p>
          <p>{latest.rationale}</p>
          {latest.evidence_refs.length > 0 && (
            <p className="small">
              Evidence:{" "}
              {latest.evidence_refs.map((r) => (
                <code key={r} className="ref">
                  {r}
                </code>
              ))}
            </p>
          )}
          {latest.decision === "pending" ? (
            canAct && (
              <div className="actions">
                <button type="button" className="btn btn-primary" disabled={busy} onClick={() => void decide(true)}>
                  Accept suggestion
                </button>
                <button type="button" className="btn" disabled={busy} onClick={() => void decide(false)}>
                  Dismiss
                </button>
              </div>
            )
          ) : (
            <p className="small muted">Reviewer decision: {latest.decision}</p>
          )}
        </>
      ) : (
        <p className="small muted">No suggestion yet. Rule-based findings stay the source of truth.</p>
      )}
      {error && (
        <div className="field-error" role="alert">
          {error}
        </div>
      )}
      {canAct && (!latest || latest.decision !== "pending") && (
        <button type="button" className="btn" disabled={busy} onClick={() => void ask()}>
          {busy ? "Asking…" : latest ? "Ask again" : "Get AI suggestion"}
        </button>
      )}
    </section>
  );
}
