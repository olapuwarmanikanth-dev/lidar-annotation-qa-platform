import { useState } from "react";

const CHECKLIST: { section: string; items: string[] }[] = [
  {
    section: "Before labelling a sequence",
    items: [
      "Confirm the coordinate convention: x forward, y left, z up, metres, yaw in radians.",
      "Confirm the class taxonomy version used by the active rule set.",
      "Check the frame sequence for gaps and note intentional sub-sampling.",
    ],
  },
  {
    section: "Per object",
    items: [
      "Box tightly encloses all object points; centre is the geometric centre, not the bottom face.",
      "Heading points in the direction of travel (or the object front for static objects).",
      "Dynamic objects (vehicles, pedestrians, cyclists) carry a track ID that is stable across frames.",
      "Required attributes are filled: occlusion for all objects, is_moving for dynamic classes.",
      "No ghost or duplicate boxes on the same object.",
    ],
  },
  {
    section: "Across frames",
    items: [
      "Box size stays consistent for rigid objects unless visibility changes.",
      "Track class does not flip between frames without a documented reason.",
      "Position changes are physically plausible for the class.",
    ],
  },
];

const CALIBRATION = [
  { id: "C1", prompt: "A parked car's width changes from 1.9 m to 2.4 m for one frame (+26%).", expected: "QA-008 warning. Likely a re-fit error: restore the consistent width." },
  { id: "C2", prompt: "A cyclist's box length grows ~5% per frame for 7 frames.", expected: "QA-011 drift warning. Compare with the points; the boundary may be creeping." },
  { id: "C3", prompt: "A pedestrian track is labelled 'cyclist' in one frame.", expected: "QA-006 error. Fix the label unless the person really mounted a bicycle." },
  { id: "C4", prompt: "Two car boxes overlap with bird's-eye IoU 0.79.", expected: "QA-012 warning. Almost always a duplicate/ghost box: delete one." },
];

export function SopPage() {
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [revealed, setRevealed] = useState(false);
  return (
    <div className="page">
      <h1>SOP checklist & calibration</h1>
      <p className="muted">
        A sample standard operating procedure for 3D box annotation, mapped to the QA rules. It is an example
        for this demo, not an industry standard.
      </p>
      <div className="grid-2">
        {CHECKLIST.map((s) => (
          <section className="card" key={s.section}>
            <h2>{s.section}</h2>
            <ul className="checklist">
              {s.items.map((i) => (
                <li key={i}>
                  <label className="inline">
                    <input type="checkbox" /> {i}
                  </label>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
      <section className="card">
        <h2>Calibration review</h2>
        <p className="muted small">
          Reviewers answer independently, then compare with the reference to align on how findings are triaged.
          Answers stay in this browser tab only.
        </p>
        <ol>
          {CALIBRATION.map((c) => (
            <li key={c.id} className="calib">
              <p>{c.prompt}</p>
              <label htmlFor={`cal-${c.id}`} className="small">
                Your triage
              </label>
              <textarea
                id={`cal-${c.id}`}
                rows={2}
                value={answers[c.id] ?? ""}
                onChange={(e) => setAnswers({ ...answers, [c.id]: e.target.value })}
              />
              {revealed && <p className="notice notice-info small">Reference: {c.expected}</p>}
            </li>
          ))}
        </ol>
        <button type="button" className="btn" onClick={() => setRevealed((r) => !r)}>
          {revealed ? "Hide reference answers" : "Show reference answers"}
        </button>
      </section>
    </div>
  );
}
