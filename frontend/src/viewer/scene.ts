/** Pure helpers for the viewer: colours and deterministic synthetic point generation. */
import type { Annotation } from "../api/types";

export const CLASS_COLORS: Record<string, string> = {
  car: "#4e79a7",
  truck: "#f28e2b",
  bus: "#edc948",
  pedestrian: "#e15759",
  cyclist: "#76b7b2",
  motorcyclist: "#59a14f",
  traffic_sign: "#b07aa1",
  traffic_light: "#ff9da7",
  traffic_cone: "#ff7f0e",
  barrier: "#9c755f",
};
export const UNKNOWN_COLOR = "#9aa0a6";

export function classColor(name: string): string {
  return CLASS_COLORS[name] ?? UNKNOWN_COLOR;
}

/** Mulberry32: tiny seeded PRNG so the same frame always renders the same points. */
export function prng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function hash(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

/**
 * Synthetic "point cloud": points sampled on the visible surfaces of each box plus a sparse ground
 * plane. This is an illustration for the lightweight viewer, NOT real sensor data.
 * Returns a flat Float32Array [x,y,z, x,y,z, ...] in the sensor frame (z up).
 */
export function syntheticPoints(objects: Annotation[], frameIndex: number, groundPoints = 3000): Float32Array {
  const out: number[] = [];
  const g = prng(frameIndex + 1);
  for (let i = 0; i < groundPoints; i++) {
    const r = 5 + g() * 70;
    const th = g() * Math.PI * 2;
    out.push(r * Math.cos(th), r * Math.sin(th), (g() - 0.5) * 0.05);
  }
  for (const o of objects) {
    const [l, w, h] = o.size;
    if (!(l > 0 && w > 0 && h > 0)) continue;
    const rnd = prng(hash(`${frameIndex}:${o.object_id}`));
    const n = Math.min(400, Math.max(30, Math.round(l * w * h * 25)));
    const c = Math.cos(o.yaw);
    const s = Math.sin(o.yaw);
    for (let i = 0; i < n; i++) {
      // pick a face (+/-x, +/-y, +z) and sample on it
      const face = Math.floor(rnd() * 5);
      let x = (rnd() - 0.5) * l;
      let y = (rnd() - 0.5) * w;
      let z = (rnd() - 0.5) * h;
      if (face === 0) x = l / 2;
      else if (face === 1) x = -l / 2;
      else if (face === 2) y = w / 2;
      else if (face === 3) y = -w / 2;
      else z = h / 2;
      out.push(o.center[0] + x * c - y * s, o.center[1] + x * s + y * c, o.center[2] + z);
    }
  }
  return new Float32Array(out);
}

export type ViewPreset = "orbit" | "top" | "front" | "side";

/** Camera positions in the sensor frame (z up). */
export function presetCameraPosition(view: ViewPreset, target: [number, number, number]): [number, number, number] {
  const [x, y, z] = target;
  switch (view) {
    case "top":
      return [x, y + 0.01, z + 80];
    case "front":
      return [x - 60, y, z + 4];
    case "side":
      return [x, y - 60, z + 4];
    default:
      return [x - 35, y - 35, z + 30];
  }
}
