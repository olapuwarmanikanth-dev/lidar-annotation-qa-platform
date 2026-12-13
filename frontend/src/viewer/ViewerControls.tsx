import type { Annotation, Finding } from "../api/types";
import type { Layers } from "./SceneViewer";
import { classColor, type ViewPreset } from "./scene";

export function LayerToggles({ layers, onChange }: { layers: Layers; onChange: (l: Layers) => void }) {
  return (
    <fieldset className="toggles">
      <legend>Layers</legend>
      {(Object.keys(layers) as (keyof Layers)[]).map((k) => (
        <label key={k} className="inline">
          <input type="checkbox" checked={layers[k]} onChange={(e) => onChange({ ...layers, [k]: e.target.checked })} />
          {k}
        </label>
      ))}
    </fieldset>
  );
}

export function ViewButtons({ onView }: { onView: (v: ViewPreset) => void }) {
  return (
    <div className="actions" role="group" aria-label="Camera views">
      <button type="button" className="btn" onClick={() => onView("orbit")}>
        Reset
      </button>
      <button type="button" className="btn" onClick={() => onView("top")}>
        Top
      </button>
      <button type="button" className="btn" onClick={() => onView("front")}>
        Front
      </button>
      <button type="button" className="btn" onClick={() => onView("side")}>
        Side
      </button>
    </div>
  );
}

export function Legend({
  classes,
  hidden,
  onToggle,
}: {
  classes: Record<string, number>;
  hidden: Set<string>;
  onToggle: (cls: string) => void;
}) {
  const names = Object.keys(classes).sort();
  return (
    <fieldset className="legend">
      <legend>Classes (click to show/hide)</legend>
      {names.length === 0 && <span className="muted small">No objects in this frame</span>}
      {names.map((c) => (
        <label key={c} className="legend-item">
          <input type="checkbox" checked={!hidden.has(c)} onChange={() => onToggle(c)} />
          <span className="swatch" style={{ background: classColor(c) }} aria-hidden="true" />
          {c} <span className="muted">({classes[c]})</span>
        </label>
      ))}
      <span className="legend-item">
        <span className="swatch" style={{ background: "#ff1744" }} aria-hidden="true" /> has QA finding
      </span>
    </fieldset>
  );
}

export function ObjectPanel({ obj, findings }: { obj: Annotation | null; findings: Finding[] }) {
  if (!obj) return <p className="muted">Click a box to inspect it.</p>;
  const related = findings.filter((f) => f.object_key === obj.object_id);
  return (
    <div>
      <h3>{obj.object_id}</h3>
      <dl className="kv">
        <dt>Class</dt>
        <dd>{obj.class_name}</dd>
        <dt>Track</dt>
        <dd>{obj.track_id ?? "—"}</dd>
        <dt>Centre (m)</dt>
        <dd>{obj.center.map((v) => v.toFixed(2)).join(", ")}</dd>
        <dt>Size L×W×H (m)</dt>
        <dd>{obj.size.map((v) => v.toFixed(2)).join(" × ")}</dd>
        <dt>Yaw (rad)</dt>
        <dd>{obj.yaw.toFixed(3)}</dd>
        <dt>Confidence</dt>
        <dd>{obj.confidence ?? "not supplied"}</dd>
        {Object.entries(obj.attributes).map(([k, v]) => (
          <div key={k} className="kv-row">
            <dt>{k}</dt>
            <dd>{String(v)}</dd>
          </div>
        ))}
      </dl>
      <h4>QA findings on this object</h4>
      {related.length === 0 ? (
        <p className="muted small">None in this frame.</p>
      ) : (
        <ul className="small">
          {related.map((f) => (
            <li key={f.id}>
              <strong>{f.rule_id}</strong> ({f.severity}): {f.measured_value}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
