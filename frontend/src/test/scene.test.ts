import { describe, expect, it } from "vitest";
import type { Annotation } from "../api/types";
import { classColor, presetCameraPosition, prng, syntheticPoints, UNKNOWN_COLOR } from "../viewer/scene";

const car: Annotation = {
  object_id: "car-01",
  track_id: "t1",
  class_name: "car",
  center: [10, 2, 0.8],
  size: [4, 2, 1.6],
  yaw: 0.5,
  confidence: null,
  attributes: {},
};

describe("viewer scene helpers", () => {
  it("maps known classes to colours and unknown ones to grey", () => {
    expect(classColor("car")).not.toBe(UNKNOWN_COLOR);
    expect(classColor("vehicle_unknown")).toBe(UNKNOWN_COLOR);
  });

  it("prng is deterministic per seed", () => {
    const a = prng(7);
    const b = prng(7);
    const c = prng(8);
    const sa = [a(), a(), a()];
    expect([b(), b(), b()]).toEqual(sa);
    expect(c()).not.toBe(sa[0]);
    for (const v of sa) expect(v >= 0 && v < 1).toBe(true);
  });

  it("generates identical points for the same frame and puts object points on the box", () => {
    const p1 = syntheticPoints([car], 3, 0);
    const p2 = syntheticPoints([car], 3, 0);
    expect(Array.from(p1)).toEqual(Array.from(p2));
    expect(p1.length % 3).toBe(0);
    const c = Math.cos(-car.yaw);
    const s = Math.sin(-car.yaw);
    for (let i = 0; i < p1.length; i += 3) {
      const dx = p1[i] - car.center[0];
      const dy = p1[i + 1] - car.center[1];
      const lx = dx * c - dy * s; // back into the box frame
      const ly = dx * s + dy * c;
      expect(Math.abs(lx)).toBeLessThanOrEqual(car.size[0] / 2 + 1e-4);
      expect(Math.abs(ly)).toBeLessThanOrEqual(car.size[1] / 2 + 1e-4);
      expect(Math.abs(p1[i + 2] - car.center[2])).toBeLessThanOrEqual(car.size[2] / 2 + 1e-4);
    }
  });

  it("skips degenerate boxes instead of producing NaN points", () => {
    const flat = { ...car, size: [4, 2, 0] as [number, number, number] };
    const pts = syntheticPoints([flat], 0, 10);
    expect(pts.length).toBe(30);
    expect(Array.from(pts).every(Number.isFinite)).toBe(true);
  });

  it("top view looks down from above, front/side from the axes", () => {
    expect(presetCameraPosition("top", [0, 0, 0])[2]).toBeGreaterThan(50);
    expect(presetCameraPosition("front", [0, 0, 0])[0]).toBeLessThan(0);
    expect(presetCameraPosition("side", [0, 0, 0])[1]).toBeLessThan(0);
  });
});
