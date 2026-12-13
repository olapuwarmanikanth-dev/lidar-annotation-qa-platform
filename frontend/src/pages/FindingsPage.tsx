import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { download, qs, request } from "../api/client";
import type { Finding, FindingDetail, FindingStatus, Page, QaRun, User } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { AiSuggestionCard } from "../components/AiSuggestionCard";
import { Empty, ErrorState, Loading, SeverityBadge, StatusBadge } from "../components/States";
import { useAsync } from "../hooks/useAsync";

const NEXT: Record<FindingStatus, FindingStatus[]> = {
  new: ["in_review", "waived"],
  in_review: ["accepted", "rejected", "waived"],
  accepted: ["fixed"],
  rejected: ["in_review"],
  fixed: [],
  waived: [],
};
const FILTER_KEYS = ["severity", "status", "rule_id", "class_name", "frame_index"] as const;
const PAGE_SIZE = 25;

export function FindingsPage() {
  const [params, setParams] = useSearchParams();
  const runs = useAsync(() => request<Page<QaRun>>("/api/v1/qa-runs?page_size=50"), []);
  const runId = params.get("run_id") ?? (runs.data?.items[0] ? String(runs.data.items[0].id) : null);
  const page = Number(params.get("page") ?? "1");
  const filters = Object.fromEntries(FILTER_KEYS.map((k) => [k, params.get(k)]));
  const filterKey = JSON.stringify(filters);
  const [selected, setSelected] = useState<number | null>(null);

  const list = useAsync(
    () =>
      runId
        ? request<Page<Finding>>(`/api/v1/findings${qs({ run_id: runId, page, page_size: PAGE_SIZE, ...filters })}`)
        : Promise.resolve(null),
    [runId, page, filterKey],
  );

  function setParam(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    if (runId && !next.get("run_id")) next.set("run_id", runId);
    setParams(next);
  }

  if (runs.loading) return <Loading />;
  if (runs.error) return <ErrorState message={runs.error} onRetry={runs.reload} />;
  if (!runId) {
    return (
      <div className="page">
        <h1>Findings</h1>
        <Empty title="No QA runs yet">
          Run QA from the <Link to="/datasets">Datasets</Link> page.
        </Empty>
      </div>
    );
  }
  const total = list.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const exportQuery = qs({ ...filters });

  return (
    <div className="page">
      <div className="row-between">
        <h1>Findings</h1>
        <div className="actions">
          <button
            type="button"
            className="btn"
            onClick={() => download(`/api/v1/reports/${runId}${exportQuery}${exportQuery ? "&" : "?"}format=csv`, `qa-run-${runId}.csv`)}
          >
            Export CSV
          </button>
          <button
            type="button"
            className="btn"
            onClick={() => download(`/api/v1/reports/${runId}${exportQuery}${exportQuery ? "&" : "?"}format=json`, `qa-run-${runId}.json`)}
          >
            Export JSON
          </button>
        </div>
      </div>
      <p className="muted small">Exports use the same filters as the table below.</p>

      <form className="filters" aria-label="Filter findings" onSubmit={(e) => e.preventDefault()}>
        <label>
          QA run
          <select value={runId} onChange={(e) => setParam("run_id", e.target.value)}>
            {runs.data?.items.map((r) => (
              <option key={r.id} value={r.id}>
                #{r.id} · version {r.dataset_version_id} · {r.counts.total ?? 0} findings
              </option>
            ))}
          </select>
        </label>
        <label>
          Severity
          <select value={filters.severity ?? ""} onChange={(e) => setParam("severity", e.target.value)}>
            <option value="">All</option>
            {["critical", "error", "warning", "info"].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <label>
          Status
          <select value={filters.status ?? ""} onChange={(e) => setParam("status", e.target.value)}>
            <option value="">All</option>
            {Object.keys(NEXT).map((s) => (
              <option key={s} value={s}>
                {s.replace("_", " ")}
              </option>
            ))}
          </select>
        </label>
        <label>
          Rule
          <input
            placeholder="QA-009"
            defaultValue={filters.rule_id ?? ""}
            onBlur={(e) => setParam("rule_id", e.target.value.trim().toUpperCase())}
          />
        </label>
        <label>
          Class
          <input
            placeholder="car"
            defaultValue={filters.class_name ?? ""}
            onBlur={(e) => setParam("class_name", e.target.value.trim())}
          />
        </label>
      </form>

      <div className="split">
        <section className="card">
          {list.loading ? (
            <Loading />
          ) : list.error ? (
            <ErrorState message={list.error} onRetry={list.reload} />
          ) : !list.data || list.data.items.length === 0 ? (
            <Empty title="No findings match these filters" />
          ) : (
            <>
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">Rule</th>
                      <th scope="col">Severity</th>
                      <th scope="col">Frame</th>
                      <th scope="col">Object</th>
                      <th scope="col">Measured</th>
                      <th scope="col">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {list.data.items.map((f) => (
                      <tr
                        key={f.id}
                        className={selected === f.id ? "selected" : undefined}
                        onClick={() => setSelected(f.id)}
                      >
                        <td>
                          <button type="button" className="link" onClick={() => setSelected(f.id)}>
                            {f.rule_id}
                          </button>
                          {f.is_heuristic && <span className="badge badge-heuristic">heuristic</span>}
                        </td>
                        <td>
                          <SeverityBadge severity={f.severity} />
                        </td>
                        <td>{f.frame_index ?? "—"}</td>
                        <td>{f.object_key ?? "—"}</td>
                        <td className="small">{f.measured_value}</td>
                        <td>
                          <StatusBadge status={f.status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <nav className="pager" aria-label="Pagination">
                <button type="button" className="btn" disabled={page <= 1} onClick={() => setParam("page", String(page - 1))}>
                  Previous
                </button>
                <span>
                  Page {page} of {pages} · {total} findings
                </span>
                <button
                  type="button"
                  className="btn"
                  disabled={page >= pages}
                  onClick={() => setParam("page", String(page + 1))}
                >
                  Next
                </button>
              </nav>
            </>
          )}
        </section>
        <aside className="card detail" aria-label="Finding detail">
          {selected ? (
            <FindingPanel key={selected} id={selected} onChanged={list.reload} />
          ) : (
            <p className="muted">Select a finding to review it.</p>
          )}
        </aside>
      </div>
    </div>
  );
}

export function FindingPanel({ id, onChanged }: { id: number; onChanged: () => void }) {
  const { can } = useAuth();
  const detail = useAsync(() => request<FindingDetail>(`/api/v1/findings/${id}`), [id]);
  const users = useAsync(() => request<User[]>("/api/v1/auth/users"), []);
  const [reason, setReason] = useState("");
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function act(fn: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
      detail.reload();
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  if (detail.loading && !detail.data) return <Loading />;
  if (detail.error) return <ErrorState message={detail.error} onRetry={detail.reload} />;
  const f = detail.data;
  if (!f) return null;
  const reviewer = can("admin", "reviewer");
  const userName = (uid: number | null) => users.data?.find((u) => u.id === uid)?.email ?? (uid ? `#${uid}` : "—");

  function transition(to: FindingStatus) {
    if (to === "waived" && !reason.trim()) {
      setError("Waiving requires a reason.");
      return;
    }
    void act(() =>
      request(`/api/v1/findings/${f!.id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ to_status: to, reason: reason.trim() || null }),
      }),
    );
  }

  function submitComment(e: FormEvent) {
    e.preventDefault();
    if (!comment.trim()) return;
    void act(async () => {
      await request(`/api/v1/findings/${f!.id}/comments`, { method: "POST", body: JSON.stringify({ body: comment.trim() }) });
      setComment("");
    });
  }

  return (
    <div>
      <h2>
        {f.rule_id} <SeverityBadge severity={f.severity} /> <StatusBadge status={f.status} />
      </h2>
      {f.is_heuristic && (
        <p className="notice notice-warn small">Heuristic review warning — not ground truth. Confirm against the data.</p>
      )}
      <p>{f.explanation}</p>
      <dl className="kv">
        <dt>Frame</dt>
        <dd>
          {f.frame_index ?? "—"}{" "}
          {f.frame_index !== null && (
            <Link to={`/viewer?run=${f.qa_run_id}&frame=${f.frame_index}&object=${f.object_key ?? ""}`}>open in 3D</Link>
          )}
        </dd>
        <dt>Object / track</dt>
        <dd>
          {f.object_key ?? "—"} / {f.track_key ?? "—"} ({f.class_name ?? "—"})
        </dd>
        <dt>Measured</dt>
        <dd>{f.measured_value}</dd>
        <dt>Threshold</dt>
        <dd>{f.threshold}</dd>
        <dt>Suggested action</dt>
        <dd>{f.suggested_action}</dd>
        <dt>Assignee</dt>
        <dd>{userName(f.assignee_id)}</dd>
        <dt>False positive</dt>
        <dd>{f.is_false_positive ? "yes" : "no"}</dd>
        {f.waive_reason && (
          <>
            <dt>Waive reason</dt>
            <dd>{f.waive_reason}</dd>
          </>
        )}
      </dl>

      {error && (
        <div className="field-error" role="alert">
          {error}
        </div>
      )}

      <AiSuggestionCard
        findingId={f.id}
        canAct={reviewer}
        onApplied={() => {
          detail.reload();
          onChanged();
        }}
      />

      {reviewer && NEXT[f.status].length > 0 && (
        <div className="review-actions">
          <label htmlFor="reason">Reason (required to waive)</label>
          <textarea id="reason" rows={2} value={reason} onChange={(e) => setReason(e.target.value)} />
          <div className="actions">
            {NEXT[f.status].map((s) => (
              <button key={s} type="button" className="btn" disabled={busy} onClick={() => transition(s)}>
                {s === "rejected" ? "Reject (false positive)" : `Mark ${s.replace("_", " ")}`}
              </button>
            ))}
          </div>
        </div>
      )}
      {reviewer && users.data && (
        <label className="inline">
          Assign to{" "}
          <select
            value={f.assignee_id ?? ""}
            disabled={busy}
            onChange={(e) =>
              void act(() =>
                request(`/api/v1/findings/${f.id}`, {
                  method: "PATCH",
                  body: JSON.stringify(
                    e.target.value ? { assignee_id: Number(e.target.value) } : { clear_assignee: true },
                  ),
                }),
              )
            }
          >
            <option value="">Unassigned</option>
            {users.data.map((u) => (
              <option key={u.id} value={u.id}>
                {u.email}
              </option>
            ))}
          </select>
        </label>
      )}

      <h3>History</h3>
      {f.reviews.length === 0 ? (
        <p className="muted small">No status changes yet.</p>
      ) : (
        <ol className="small">
          {f.reviews.map((r) => (
            <li key={r.id}>
              {r.from_status} → {r.to_status} by {userName(r.actor_id)} · {new Date(r.created_at).toLocaleString()}
              {r.reason && <> — “{r.reason}”</>}
            </li>
          ))}
        </ol>
      )}

      <h3>Comments</h3>
      {f.comments.length === 0 && <p className="muted small">No comments.</p>}
      <ul className="small">
        {f.comments.map((c) => (
          <li key={c.id}>
            <strong>{userName(c.author_id)}</strong>: {c.body}
          </li>
        ))}
      </ul>
      {can("admin", "reviewer", "annotator") && (
        <form onSubmit={submitComment} className="comment-form">
          <label htmlFor="comment">Add comment</label>
          <textarea id="comment" rows={2} value={comment} onChange={(e) => setComment(e.target.value)} maxLength={5000} />
          <button type="submit" className="btn" disabled={busy || !comment.trim()}>
            Comment
          </button>
        </form>
      )}
    </div>
  );
}
