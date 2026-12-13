import { useState } from "react";
import { qs, request } from "../api/client";
import type { AuditEvent, Page } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Empty, ErrorState, Loading } from "../components/States";
import { useAsync } from "../hooks/useAsync";

const PAGE_SIZE = 50;

export function AuditPage() {
  const { can } = useAuth();
  const [page, setPage] = useState(1);
  const [action, setAction] = useState("");
  const events = useAsync(
    () =>
      can("admin")
        ? request<Page<AuditEvent>>(`/api/v1/audit-events${qs({ page, page_size: PAGE_SIZE, action })}`)
        : Promise.resolve(null),
    [page, action],
  );
  if (!can("admin")) return <ErrorState message="The audit log is available to admins only." />;
  const pages = Math.max(1, Math.ceil((events.data?.total ?? 0) / PAGE_SIZE));
  return (
    <div className="page">
      <h1>Audit log</h1>
      <p className="muted">Append-only record of imports, QA runs, rule changes, review decisions, exports and sign-ins.</p>
      <label className="inline">
        Action{" "}
        <select
          value={action}
          onChange={(e) => {
            setAction(e.target.value);
            setPage(1);
          }}
        >
          <option value="">All</option>
          {[
            "auth.login",
            "auth.login_failed",
            "import.succeeded",
            "import.failed",
            "qa_run.completed",
            "rule_set.created",
            "finding.status_changed",
            "finding.updated",
            "finding.commented",
            "report.exported",
            "ai.suggestion_created",
            "ai.suggestion_decided",
          ].map((a) => (
            <option key={a}>{a}</option>
          ))}
        </select>
      </label>
      <section className="card">
        {events.loading ? (
          <Loading />
        ) : events.error ? (
          <ErrorState message={events.error} onRetry={events.reload} />
        ) : !events.data || events.data.items.length === 0 ? (
          <Empty title="No events" />
        ) : (
          <div className="table-wrap">
            <table className="table compact">
              <thead>
                <tr>
                  <th scope="col">When (local time)</th>
                  <th scope="col">Actor</th>
                  <th scope="col">Action</th>
                  <th scope="col">Entity</th>
                  <th scope="col">Details</th>
                </tr>
              </thead>
              <tbody>
                {events.data.items.map((e) => (
                  <tr key={e.id}>
                    <td>{new Date(e.created_at).toLocaleString()}</td>
                    <td>{e.actor_id ?? "—"}</td>
                    <td>{e.action}</td>
                    <td>
                      {e.entity_type} #{e.entity_id}
                    </td>
                    <td>
                      <code className="small">{JSON.stringify(e.details)}</code>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <nav className="pager" aria-label="Pagination">
          <button type="button" className="btn" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </button>
          <span>
            Page {page} of {pages}
          </span>
          <button type="button" className="btn" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Next
          </button>
        </nav>
      </section>
    </div>
  );
}
