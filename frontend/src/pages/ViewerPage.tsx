import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { qs, request } from "../api/client";
import type { Dataset, Finding, FrameData, Page, QaRun } from "../api/types";
import { Empty, ErrorState, Loading, Notice } from "../components/States";
import { useAsync } from "../hooks/useAsync";
import SceneViewer, { type Layers } from "../viewer/SceneViewer";
import { LayerToggles, Legend, ObjectPanel, ViewButtons } from "../viewer/ViewerControls";
import type { ViewPreset } from "../viewer/scene";

interface Target {
  versionId: number;
  runId: number | null;
}

async function resolveTarget(versionParam: string | null, runParam: string | null): Promise<Target | null> {
  if (runParam) {
    const run = await request<QaRun>(`/api/v1/qa-runs/${runParam}`);
    return { versionId: run.dataset_version_id, runId: run.id };
  }
  let versionId = versionParam ? Number(versionParam) : null;
  if (!versionId) {
    const ds = await request<Page<Dataset>>("/api/v1/datasets?page_size=200");
    const latest = [...ds.items].reverse().find((d) => d.latest_version);
    versionId = latest?.latest_version?.id ?? null;
  }
  if (!versionId) return null;
  const runs = await request<Page<QaRun>>(`/api/v1/qa-runs${qs({ dataset_version_id: versionId, page_size: 1 })}`);
  return { versionId, runId: runs.items[0]?.id ?? null };
}

export default function ViewerPage() {
  const [params, setParams] = useSearchParams();
  const target = useAsync(() => resolveTarget(params.get("version"), params.get("run")), [params.get("version"), params.get("run")]);
  const [frameIndex, setFrameIndex] = useState<number | null>(params.get("frame") ? Number(params.get("frame")) : null);
  const [selected, setSelected] = useState<string | null>(params.get("object") || null);
  const [layers, setLayers] = useState<Layers>({ points: true, boxes: true, labels: true, axes: true, grid: true });
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const [view, setView] = useState<ViewPreset>("orbit");
  const [viewNonce, setViewNonce] = useState(0);

  const versionId = target.data?.versionId ?? null;
  const runId = target.data?.runId ?? null;
  const frame = useAsync(async () => {
    if (versionId === null) return null;
    let idx = frameIndex;
    if (idx === null) {
      const all = await request<number[]>(`/api/v1/dataset-versions/${versionId}/frame-indices`);
      if (all.length === 0) return null;
      idx = all[0];
    }
    return request<FrameData>(`/api/v1/dataset-versions/${versionId}/frames/${idx}`);
  }, [versionId, frameIndex]);
  const currentFrame = frame.data?.frame_index ?? frameIndex ?? 0;
  const findings = useAsync(
    () =>
      runId === null
        ? Promise.resolve<Page<Finding> | null>(null)
        : request<Page<Finding>>(`/api/v1/findings${qs({ run_id: runId, frame_index: currentFrame, page_size: 200 })}`),
    [runId, currentFrame],
  );

  const objects = useMemo(() => frame.data?.objects ?? [], [frame.data]);
  const classes = useMemo(() => {
    const c: Record<string, number> = {};
    for (const o of objects) c[o.class_name] = (c[o.class_name] ?? 0) + 1;
    return c;
  }, [objects]);
  const flagged = useMemo(() => new Set((findings.data?.items ?? []).map((f) => f.object_key ?? "")), [findings.data]);
  const indices = frame.data?.frame_indices ?? [];
  const pos = indices.indexOf(currentFrame);

  function goTo(idx: number) {
    setFrameIndex(idx);
    setSelected(null);
    const next = new URLSearchParams(params);
    next.set("frame", String(idx));
    next.delete("object");
    setParams(next, { replace: true });
  }

  if (target.loading) return <Loading />;
  if (target.error) return <ErrorState message={target.error} onRetry={target.reload} />;
  if (!target.data) {
    return (
      <div className="page">
        <h1>3D Viewer</h1>
        <Empty title="Nothing to show yet">
          Import a dataset on the <Link to="/datasets">Datasets</Link> page.
        </Empty>
      </div>
    );
  }

  return (
    <div className="page">
      <h1>3D Viewer</h1>
      <Notice>
        Lightweight viewer: boxes are the imported annotations; the grey points are <strong>generated</strong> on
        box surfaces for context and are not real LiDAR returns. Tested with a few hundred boxes per frame.
      </Notice>
      <div className="viewer-toolbar">
        <div className="actions" role="group" aria-label="Frame navigation">
          <button type="button" className="btn" disabled={pos <= 0} onClick={() => goTo(indices[pos - 1])}>
            ◀ Prev
          </button>
          <label className="inline">
            Frame
            <input
              type="range"
              min={0}
              max={Math.max(indices.length - 1, 0)}
              value={Math.max(pos, 0)}
              onChange={(e) => goTo(indices[Number(e.target.value)])}
              aria-valuetext={`frame ${currentFrame}`}
            />
            <strong>{currentFrame}</strong>
          </label>
          <button
            type="button"
            className="btn"
            disabled={pos < 0 || pos >= indices.length - 1}
            onClick={() => goTo(indices[pos + 1])}
          >
            Next ▶
          </button>
        </div>
        <ViewButtons
          onView={(v) => {
            setView(v);
            setViewNonce((n) => n + 1);
          }}
        />
      </div>
      <div className="viewer-layout">
        <div className="viewer-canvas">
          {frame.loading && !frame.data ? (
            <Loading label="Loading frame…" />
          ) : frame.error ? (
            <ErrorState message={frame.error} onRetry={frame.reload} />
          ) : (
            <SceneViewer
              objects={objects}
              frameIndex={currentFrame}
              layers={layers}
              hiddenClasses={hidden}
              flagged={flagged}
              selected={selected}
              onSelect={setSelected}
              view={view}
              viewNonce={viewNonce}
            />
          )}
        </div>
        <aside className="card viewer-side">
          <LayerToggles layers={layers} onChange={setLayers} />
          <Legend
            classes={classes}
            hidden={hidden}
            onToggle={(c) =>
              setHidden((h) => {
                const n = new Set(h);
                if (n.has(c)) n.delete(c);
                else n.add(c);
                return n;
              })
            }
          />
          <ObjectPanel obj={objects.find((o) => o.object_id === selected) ?? null} findings={findings.data?.items ?? []} />
          {runId && (
            <p className="small">
              Findings from QA run #{runId}. <Link to={`/findings?run_id=${runId}&frame_index=${currentFrame}`}>Review this frame →</Link>
            </p>
          )}
        </aside>
      </div>
    </div>
  );
}
