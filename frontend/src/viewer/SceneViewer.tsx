import { Html, OrbitControls } from "@react-three/drei";
import { Canvas, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import type { Annotation } from "../api/types";
import { classColor, presetCameraPosition, syntheticPoints, type ViewPreset } from "./scene";

export interface Layers {
  points: boolean;
  boxes: boolean;
  labels: boolean;
  axes: boolean;
  grid: boolean;
}

interface Props {
  objects: Annotation[];
  frameIndex: number;
  layers: Layers;
  hiddenClasses: Set<string>;
  flagged: Set<string>;
  selected: string | null;
  onSelect: (objectId: string | null) => void;
  view: ViewPreset;
  viewNonce: number;
}

function CameraRig({ view, nonce, controls }: { view: ViewPreset; nonce: number; controls: React.RefObject<OrbitControlsImpl | null> }) {
  const { camera } = useThree();
  useEffect(() => {
    const target: [number, number, number] = [20, 0, 0];
    camera.up.set(0, 0, 1);
    camera.position.set(...presetCameraPosition(view, target));
    camera.lookAt(...target);
    if (controls.current) {
      controls.current.target.set(...target);
      controls.current.update();
    }
  }, [view, nonce, camera, controls]);
  return null;
}

function PointCloud({ objects, frameIndex }: { objects: Annotation[]; frameIndex: number }) {
  const geom = useMemo(() => {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(syntheticPoints(objects, frameIndex), 3));
    return g;
  }, [objects, frameIndex]);
  useEffect(() => () => geom.dispose(), [geom]);
  return (
    <points geometry={geom}>
      <pointsMaterial size={0.08} color="#cfd8dc" sizeAttenuation />
    </points>
  );
}

function Box({ o, flagged, selected, showLabel, onSelect, labelLayer }: {
  o: Annotation;
  flagged: boolean;
  selected: boolean;
  showLabel: boolean;
  onSelect: (id: string) => void; labelLayer: React.RefObject<HTMLElement> }) {
  const [l, w, h] = o.size.map((v) => Math.max(v, 0.02));
  const color = selected ? "#ffffff" : flagged ? "#ff1744" : classColor(o.class_name);
  const edges = useMemo(() => new THREE.EdgesGeometry(new THREE.BoxGeometry(l, w, h)), [l, w, h]);
  useEffect(() => () => edges.dispose(), [edges]);
  return (
    <group position={o.center} rotation={[0, 0, o.yaw]}>
      <mesh
        onClick={(e) => {
          e.stopPropagation();
          onSelect(o.object_id);
        }}
      >
        <boxGeometry args={[l, w, h]} />
        <meshBasicMaterial color={color} transparent opacity={selected ? 0.35 : 0.15} depthWrite={false} />
      </mesh>
      <lineSegments geometry={edges}>
        <lineBasicMaterial color={color} />
      </lineSegments>
      {/* heading marker */}
      <mesh position={[l / 2, 0, 0]}>
        <sphereGeometry args={[0.12, 8, 8]} />
        <meshBasicMaterial color={color} />
      </mesh>
      {showLabel && (
        <Html portal={labelLayer} position={[0, 0, h / 2 + 0.4]} center className="box-label" zIndexRange={[10, 0]}>
          {o.class_name} · {o.object_id}
          {flagged ? " ⚠" : ""}
        </Html>
      )}
    </group>
  );
}

export default function SceneViewer(p: Props) {
  const controls = useRef<OrbitControlsImpl | null>(null);
  // drei <Html> labels go into this layer, which we own. By default drei appends them to the
  // canvas' event container and removes them on unmount, which can race with React removing that
  // container ("removeChild: the node to be removed is not a child") when leaving the viewer.
  const labelLayer = useRef<HTMLDivElement>(null!);
  const visible = p.objects.filter((o) => !p.hiddenClasses.has(o.class_name));
  return (
    <div className="scene-wrap">
      <Canvas
      className="scene-canvas"
      camera={{ fov: 50, near: 0.1, far: 2000, up: [0, 0, 1] }}
      onPointerMissed={() => p.onSelect(null)}
      aria-label="3D annotation scene"
    >
      <color attach="background" args={["#11161c"]} />
      <CameraRig view={p.view} nonce={p.viewNonce} controls={controls} />
      <OrbitControls ref={controls} makeDefault enableDamping />
      {p.layers.grid && <gridHelper args={[160, 32, "#37474f", "#263238"]} rotation={[Math.PI / 2, 0, 0]} />}
      {p.layers.axes && <axesHelper args={[5]} />}
      {p.layers.points && <PointCloud objects={visible} frameIndex={p.frameIndex} />}
      {p.layers.boxes &&
        visible.map((o, i) => (
          <Box
            key={`${o.object_id}-${i}`}
            o={o}
            flagged={p.flagged.has(o.object_id)}
            selected={p.selected === o.object_id}
            showLabel={p.layers.labels}
            onSelect={p.onSelect}
            labelLayer={labelLayer}
          />
        ))}
      </Canvas>
      <div ref={labelLayer} className="scene-labels" />
    </div>
  );
}
