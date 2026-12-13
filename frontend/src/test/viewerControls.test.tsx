import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { Annotation, Finding } from "../api/types";
import { LayerToggles, Legend, ObjectPanel, ViewButtons } from "../viewer/ViewerControls";

const obj: Annotation = {
  object_id: "car-01",
  track_id: "trk-1",
  class_name: "car",
  center: [1, 2, 3],
  size: [4.5, 1.9, 1.6],
  yaw: 0.1,
  confidence: null,
  attributes: { occlusion: "none", is_moving: true },
};

describe("viewer controls", () => {
  it("toggles layers", async () => {
    const onChange = vi.fn();
    const layers = { points: true, boxes: true, labels: true, axes: false, grid: true };
    render(<LayerToggles layers={layers} onChange={onChange} />);
    await userEvent.setup().click(screen.getByLabelText("labels"));
    expect(onChange).toHaveBeenCalledWith({ ...layers, labels: false });
  });

  it("legend lists classes with counts and toggles visibility", async () => {
    const onToggle = vi.fn();
    render(<Legend classes={{ car: 3, pedestrian: 1 }} hidden={new Set(["pedestrian"])} onToggle={onToggle} />);
    expect(screen.getByLabelText(/car/)).toBeChecked();
    expect(screen.getByLabelText(/pedestrian/)).not.toBeChecked();
    await userEvent.setup().click(screen.getByLabelText(/car/));
    expect(onToggle).toHaveBeenCalledWith("car");
  });

  it("view buttons emit presets", async () => {
    const onView = vi.fn();
    render(<ViewButtons onView={onView} />);
    const user = userEvent.setup();
    for (const [name, v] of [["Top", "top"], ["Front", "front"], ["Side", "side"], ["Reset", "orbit"]]) {
      await user.click(screen.getByRole("button", { name }));
      expect(onView).toHaveBeenLastCalledWith(v);
    }
  });

  it("object panel shows metadata and related findings", () => {
    const f = { id: 1, object_key: "car-01", rule_id: "QA-012", severity: "warning", measured_value: "BEV IoU 0.79" } as Finding;
    render(<ObjectPanel obj={obj} findings={[f]} />);
    expect(screen.getByText("trk-1")).toBeInTheDocument();
    expect(screen.getByText("4.50 × 1.90 × 1.60")).toBeInTheDocument();
    expect(screen.getByText("not supplied")).toBeInTheDocument();
    expect(screen.getByText("QA-012")).toBeInTheDocument();
  });

  it("object panel empty state", () => {
    render(<ObjectPanel obj={null} findings={[]} />);
    expect(screen.getByText("Click a box to inspect it.")).toBeInTheDocument();
  });
});
