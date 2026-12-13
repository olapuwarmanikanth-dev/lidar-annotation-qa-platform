import { Link } from "react-router-dom";
import { request } from "../api/client";
import type { Dashboard } from "../api/types";
import { BarList } from "../components/BarList";
import { Empty, ErrorState, Loading } from "../components/States";
import { useAsync } from "../hooks/useAsync";

const SEVERITY_COLORS: Record<string, string> = {
  critical: "var(--sev-critical)",
  error: "var(--sev-error)",
  warning: "var(--sev-warning)",
  info: "var(--sev-info)",
};

export function DashboardPage() {
  const { data, error, loading, reload } = useAsync(() => request<Dashboard>("/api/v1/dashboard"), []);
  if (loading) return <Loading />;
  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return null;
  const run = data.run;
  const passRate = run?.counts.frame_pass_rate;

  return (
    <div className="page">
      <h1>Dashboard</h1>
      <div className="stats">
        <Stat label="Annotated objects" value={data.total_objects} />
        <Stat label="Dataset versions" value={data.dataset_versions} />
        <Stat label="QA runs" value={data.qa_runs} />
        <Stat label="Findings (latest run)" value={run?.counts.total ?? "—"} />
        <Stat
          label="Frames with no findings"
          value={passRate === undefined ? "—" : `${(passRate * 100).toFixed(1)}%`}
          hint={
            run ? `${(run.counts.frames ?? 0) - (run.counts.frames_with_findings ?? 0)} of ${run.counts.frames} frames` : undefined
          }
        />
      </div>

      {!run ? (
        <Empty title="No QA runs yet">
          Import a dataset on the <Link to="/datasets">Datasets</Link> page, then run QA.
        </Empty>
      ) : (
        <>
          <p className="muted small">
            Latest run #{run.id} on dataset version {run.dataset_version_id}. {run.heuristic_note}{" "}
            <Link to={`/findings?run_id=${run.id}`}>Review findings →</Link>
          </p>
          <div className="grid-2">
            <BarList title="Findings by severity" data={run.by_severity} colorFor={(k) => SEVERITY_COLORS[k]} />
            <BarList title="Findings by status" data={run.by_status} />
            <BarList title="Findings by rule" data={run.by_rule} />
            <BarList title="Findings by class" data={run.by_class} />
            <BarList title="Open findings per assignee" data={data.reviewer_workload ?? {}} />
            <section className="card">
              <h3>Trend by QA run</h3>
              {data.trend && data.trend.length > 0 ? (
                <table className="table compact">
                  <thead>
                    <tr>
                      <th scope="col">Run</th>
                      <th scope="col">Dataset version</th>
                      <th scope="col">Findings</th>
                      <th scope="col">Frames clean</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.trend.map((t) => (
                      <tr key={t.run_id}>
                        <td>#{t.run_id}</td>
                        <td>{t.dataset_version_id}</td>
                        <td>{t.total}</td>
                        <td>{t.frame_pass_rate === null ? "—" : `${(t.frame_pass_rate * 100).toFixed(1)}%`}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="muted">No runs</p>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}

function Stat({ label, value, hint }: { label: string; value: number | string; hint?: string }) {
  return (
    <div className="card stat">
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
      {hint && <div className="muted small">{hint}</div>}
    </div>
  );
}
