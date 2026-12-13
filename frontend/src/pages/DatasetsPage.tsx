import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { request } from "../api/client";
import type { Dataset, ImportRun, Page, Project, QaRun, RuleSet } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Empty, ErrorState, Loading, Notice, SyntheticBadge } from "../components/States";
import { useAsync } from "../hooks/useAsync";

export function DatasetsPage() {
  const { can } = useAuth();
  const navigate = useNavigate();
  const datasets = useAsync(() => request<Page<Dataset>>("/api/v1/datasets?page_size=200"), []);
  const projects = useAsync(() => request<Page<Project>>("/api/v1/projects?page_size=200"), []);
  const ruleSets = useAsync(() => request<RuleSet[]>("/api/v1/rule-sets"), []);
  const [lastImport, setLastImport] = useState<ImportRun | null>(null);
  const [runError, setRunError] = useState<string | null>(null);
  const [runningFor, setRunningFor] = useState<number | null>(null);
  const [ruleSetId, setRuleSetId] = useState<number | "">("");

  const latestRuleSet = ruleSets.data?.[ruleSets.data.length - 1];
  const selectedRuleSet = ruleSetId || latestRuleSet?.id;

  async function runQa(versionId: number) {
    if (!selectedRuleSet) return;
    setRunningFor(versionId);
    setRunError(null);
    try {
      const run = await request<QaRun>("/api/v1/qa-runs", {
        method: "POST",
        body: JSON.stringify({ dataset_version_id: versionId, rule_set_id: selectedRuleSet }),
      });
      navigate(`/findings?run_id=${run.id}`);
    } catch (e) {
      setRunError(e instanceof Error ? e.message : String(e));
    } finally {
      setRunningFor(null);
    }
  }

  return (
    <div className="page">
      <h1>Datasets</h1>
      {can("admin", "annotator") && projects.data && (
        <ImportForm
          projects={projects.data.items}
          onDone={(run) => {
            setLastImport(run);
            datasets.reload();
          }}
        />
      )}
      {lastImport && <ImportSummaryCard run={lastImport} />}

      <section className="card">
        <div className="row-between">
          <h2>All datasets</h2>
          {ruleSets.data && ruleSets.data.length > 0 && can("admin", "annotator", "reviewer") && (
            <label className="inline">
              Rule set for QA{" "}
              <select
                value={selectedRuleSet ?? ""}
                onChange={(e) => setRuleSetId(Number(e.target.value))}
              >
                {ruleSets.data.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name} v{r.version_no}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
        {runError && <ErrorState message={runError} />}
        {datasets.loading ? (
          <Loading />
        ) : datasets.error ? (
          <ErrorState message={datasets.error} onRetry={datasets.reload} />
        ) : !datasets.data || datasets.data.items.length === 0 ? (
          <Empty title="No datasets yet">Import a JSON or CSV file using the form above.</Empty>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Latest version</th>
                  <th scope="col">Frames</th>
                  <th scope="col">Objects</th>
                  <th scope="col">Source SHA-256</th>
                  <th scope="col">Actions</th>
                </tr>
              </thead>
              <tbody>
                {datasets.data.items.map((d) => {
                  const v = d.latest_version;
                  return (
                    <tr key={d.id}>
                      <td>
                        {d.name} {d.is_synthetic && <SyntheticBadge />}
                      </td>
                      <td>{v ? `v${v.version_no} (${v.source_format})` : "—"}</td>
                      <td>{v?.frame_count ?? "—"}</td>
                      <td>{v?.object_count ?? "—"}</td>
                      <td>
                        <code title={v?.source_sha256}>{v?.source_sha256.slice(0, 12) ?? "—"}</code>
                      </td>
                      <td className="actions">
                        {v && <Link to={`/viewer?version=${v.id}`}>View 3D</Link>}
                        {v && can("admin", "annotator", "reviewer") && (
                          <button
                            type="button"
                            className="btn"
                            disabled={runningFor !== null}
                            onClick={() => runQa(v.id)}
                          >
                            {runningFor === v.id ? "Running QA…" : "Run QA"}
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

function ImportForm({ projects, onDone }: { projects: Project[]; onDone: (run: ImportRun) => void }) {
  const [projectId, setProjectId] = useState<number | "">(projects[0]?.id ?? "");
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!projectId || !name.trim() || !file) {
      setError("Choose a project, a dataset name and a .json or .csv file.");
      return;
    }
    if (!/\.(json|csv)$/i.test(file.name)) {
      setError("Only .json and .csv files are supported.");
      return;
    }
    const body = new FormData();
    body.set("project_id", String(projectId));
    body.set("dataset_name", name.trim());
    body.set("file", file);
    setBusy(true);
    setError(null);
    try {
      onDone(await request<ImportRun>("/api/v1/datasets/import", { method: "POST", body }));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card form-grid" onSubmit={submit} noValidate>
      <h2>Import annotations</h2>
      <p className="muted small">
        Accepted formats are documented in <code>docs/annotation-schema.md</code>. Max 20 MB. A sample file is
        in <code>sample_data/</code>.
      </p>
      <label htmlFor="imp-project">Project</label>
      <select id="imp-project" value={projectId} onChange={(e) => setProjectId(Number(e.target.value))}>
        {projects.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name}
          </option>
        ))}
      </select>
      <label htmlFor="imp-name">Dataset name</label>
      <input id="imp-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={120} />
      <label htmlFor="imp-file">File (.json or .csv)</label>
      <input
        id="imp-file"
        type="file"
        accept=".json,.csv"
        onChange={(e) => setFile(e.target.files?.[0] ?? null)}
      />
      {error && (
        <div className="field-error" role="alert">
          {error}
        </div>
      )}
      <button type="submit" className="btn btn-primary" disabled={busy}>
        {busy ? "Importing…" : "Import"}
      </button>
    </form>
  );
}

export function ImportSummaryCard({ run }: { run: ImportRun }) {
  const s = run.summary;
  if (run.status === "failed") {
    return (
      <Notice kind="warn">
        <strong>Import failed.</strong> {s.error}
      </Notice>
    );
  }
  return (
    <section className="card" aria-live="polite">
      <Notice kind="success">
        Import succeeded — dataset version v{s.dataset_version_no}.
      </Notice>
      <dl className="kv">
        <dt>Frames</dt>
        <dd>{s.frames}</dd>
        <dt>Accepted objects</dt>
        <dd>{s.accepted_objects}</dd>
        <dt>Rejected records</dt>
        <dd>{s.rejected_records}</dd>
        <dt>Warnings</dt>
        <dd>{s.warnings?.length ? s.warnings.join("; ") : "none"}</dd>
        <dt>Classes</dt>
        <dd>
          {Object.entries(s.classes ?? {})
            .map(([k, v]) => `${k}: ${v}`)
            .join(", ")}
        </dd>
      </dl>
      {s.rejections && s.rejections.length > 0 && (
        <details>
          <summary>Rejection reasons ({s.rejected_records})</summary>
          <ul className="small">
            {s.rejections.map((r, i) => (
              <li key={i}>
                frame {String(r.frame_index)} / {r.object_id ?? "—"}: {r.reason}
              </li>
            ))}
          </ul>
          {s.rejections_truncated && <p className="muted small">List truncated to the first 200.</p>}
        </details>
      )}
    </section>
  );
}
