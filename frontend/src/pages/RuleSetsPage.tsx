import { useState } from "react";
import { request } from "../api/client";
import type { RuleSet, Severity } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Empty, ErrorState, Loading, Notice } from "../components/States";
import { useAsync } from "../hooks/useAsync";

const RULE_NAMES: Record<string, string> = {
  "QA-001": "Class taxonomy",
  "QA-002": "Box dimensions",
  "QA-003": "Coordinate range",
  "QA-004": "Duplicate object ID",
  "QA-005": "Missing track ID",
  "QA-006": "Track class consistency",
  "QA-007": "Frame sequence",
  "QA-008": "Abrupt size change",
  "QA-009": "Abrupt position jump",
  "QA-010": "Abrupt yaw change",
  "QA-011": "Boundary drift",
  "QA-012": "Box overlap",
  "QA-013": "Required attributes",
};

type Draft = Record<string, { enabled: boolean; severity: Severity; params: string }>;

function toDraft(rs: RuleSet): Draft {
  return Object.fromEntries(
    rs.rules.map((r) => [r.rule_id, { enabled: r.enabled, severity: r.severity, params: JSON.stringify(r.params) }]),
  );
}

export function RuleSetsPage() {
  const { can } = useAuth();
  const sets = useAsync(() => request<RuleSet[]>("/api/v1/rule-sets"), []);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (sets.loading) return <Loading />;
  if (sets.error) return <ErrorState message={sets.error} onRetry={sets.reload} />;
  if (!sets.data || sets.data.length === 0) return <Empty title="No rule sets" />;
  const current = sets.data.find((s) => s.id === selectedId) ?? sets.data[sets.data.length - 1];
  const editing = draft !== null;

  async function save() {
    if (!draft) return;
    const rules: Record<string, unknown> = {};
    for (const [id, r] of Object.entries(draft)) {
      try {
        const params = JSON.parse(r.params || "{}");
        if (typeof params !== "object" || params === null || Array.isArray(params)) throw new Error();
        rules[id] = { enabled: r.enabled, severity: r.severity, params };
      } catch {
        setError(`${id}: parameters must be a JSON object.`);
        return;
      }
    }
    setBusy(true);
    setError(null);
    try {
      const created = await request<RuleSet>("/api/v1/rule-sets", {
        method: "POST",
        body: JSON.stringify({ name: current.name, config: current.config, rules }),
      });
      setSaved(`Saved as ${created.name} v${created.version_no}. Earlier versions are unchanged.`);
      setDraft(null);
      setSelectedId(created.id);
      sets.reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <h1>Rule sets</h1>
      <p className="muted">
        Rule sets are versioned: saving changes creates a new version, so every past QA run stays reproducible.
        Heuristic rules (QA-008…QA-012) raise review warnings, not confirmed errors.
      </p>
      {saved && <Notice kind="success">{saved}</Notice>}
      <div className="row-between">
        <label className="inline">
          Version{" "}
          <select
            value={current.id}
            disabled={editing}
            onChange={(e) => {
              setSelectedId(Number(e.target.value));
              setSaved(null);
            }}
          >
            {sets.data.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} v{s.version_no}
              </option>
            ))}
          </select>
        </label>
        {can("admin") && (
          <div className="actions">
            {editing ? (
              <>
                <button type="button" className="btn btn-primary" disabled={busy} onClick={save}>
                  {busy ? "Saving…" : "Save as new version"}
                </button>
                <button type="button" className="btn" onClick={() => setDraft(null)}>
                  Cancel
                </button>
              </>
            ) : (
              <button type="button" className="btn" onClick={() => setDraft(toDraft(current))}>
                Edit (creates new version)
              </button>
            )}
          </div>
        )}
      </div>
      {error && (
        <div className="field-error" role="alert">
          {error}
        </div>
      )}
      <div className="table-wrap card">
        <table className="table">
          <thead>
            <tr>
              <th scope="col">Rule</th>
              <th scope="col">Name</th>
              <th scope="col">Enabled</th>
              <th scope="col">Severity</th>
              <th scope="col">Parameters</th>
            </tr>
          </thead>
          <tbody>
            {current.rules.map((r) => {
              const d = draft?.[r.rule_id];
              return (
                <tr key={r.rule_id}>
                  <td>{r.rule_id}</td>
                  <td>{RULE_NAMES[r.rule_id] ?? ""}</td>
                  <td>
                    {d ? (
                      <input
                        type="checkbox"
                        aria-label={`${r.rule_id} enabled`}
                        checked={d.enabled}
                        onChange={(e) => setDraft({ ...draft!, [r.rule_id]: { ...d, enabled: e.target.checked } })}
                      />
                    ) : r.enabled ? (
                      "yes"
                    ) : (
                      "no"
                    )}
                  </td>
                  <td>
                    {d ? (
                      <select
                        aria-label={`${r.rule_id} severity`}
                        value={d.severity}
                        onChange={(e) =>
                          setDraft({ ...draft!, [r.rule_id]: { ...d, severity: e.target.value as Severity } })
                        }
                      >
                        {["info", "warning", "error", "critical"].map((s) => (
                          <option key={s}>{s}</option>
                        ))}
                      </select>
                    ) : (
                      r.severity
                    )}
                  </td>
                  <td>
                    {d ? (
                      <input
                        className="mono"
                        aria-label={`${r.rule_id} parameters`}
                        value={d.params}
                        onChange={(e) => setDraft({ ...draft!, [r.rule_id]: { ...d, params: e.target.value } })}
                      />
                    ) : (
                      <code className="small">{JSON.stringify(r.params)}</code>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
