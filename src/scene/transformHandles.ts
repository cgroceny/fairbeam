import { createEffect, createMemo, onCleanup, untrack } from "solid-js";
import { MathUtils, Object3D, Vector3, type Camera, type Scene } from "three";
import { TransformControls } from "three/addons/controls/TransformControls.js";
import { transformHandles, type TransformHandles } from "../designer/transforms";

/** Only the draggable handle owns its pointer. Empty canvas keeps its normal orbit and selection. */
export function attachTransformHandles(host: HTMLElement, canvas: HTMLCanvasElement, scene: Scene, camera: () => Camera, requestRender: () => void) {
  const active = createMemo(() => transformHandles() !== null);
  createEffect(() => {
    if (!active()) return;
    // Feed normalized pointer coordinates ourselves; OrbitControls and the pick tools share this canvas.
    const controls = new TransformControls(untrack(camera));
    createEffect(() => { controls.camera = camera(); requestRender(); });
    const marker = new Object3D();
    const helper = controls.getHelper();
    helper.name = "transform-handles";
    controls.showXYZE = controls.showE = false; // The design stores one world axis per rotation.
    controls.size = 0.85;
    scene.add(marker, helper);
    controls.attach(marker);
    controls.addEventListener("change", requestRender);
    let gesture: { id: number; start: TransformHandles; position: Vector3 } | null = null;
    const sync = (state: TransformHandles | null) => {
      if (!state || gesture) return;
      controls.setMode(state.mode);
      controls.showXY = controls.showXZ = controls.showYZ = state.mode !== "scale";
      marker.position.set(...state.position);
      marker.scale.set(1, 1, 1);
      marker.quaternion.identity();
      marker.updateMatrixWorld();
      requestRender();
    };
    createEffect(() => sync(transformHandles()));
    controls.addEventListener("objectChange", () => {
      if (!gesture) return;
      const { start, position } = gesture;
      if (start.mode === "translate") {
        start.update({ mode: "translate", value: marker.position.clone().sub(position).toArray() });
      } else if (start.mode === "scale") {
        if (marker.scale.toArray().every(Number.isFinite)) start.update({ mode: "scale", value: marker.scale.toArray() });
      } else {
        const axis = controls.axis?.toLowerCase();
        if (axis === "x" || axis === "y" || axis === "z") {
          const degrees = MathUtils.radToDeg(2 * Math.atan2(marker.quaternion[axis], marker.quaternion.w));
          start.update({ mode: "rotate", axis, degrees });
        }
      }
    });
    const pointer = (e: PointerEvent) => {
      const r = canvas.getBoundingClientRect();
      // Three's public pointer methods only read normalized x/y and button.
      return { x: 2 * (e.clientX - r.left) / r.width - 1, y: 1 - 2 * (e.clientY - r.top) / r.height, button: e.button } as PointerEvent;
    };
    const down = (e: PointerEvent) => {
      const start = transformHandles();
      if (!start || gesture || e.target !== canvas || e.button !== 0 || !e.isPrimary || e.altKey || e.ctrlKey || e.metaKey) return;
      const p = pointer(e);
      helper.updateMatrixWorld(true);
      controls.pointerHover(p);
      if (!controls.axis) return;
      gesture = { id: e.pointerId, start, position: marker.position.clone() };
      controls.pointerDown(p);
      canvas.setPointerCapture(e.pointerId);
      e.preventDefault();
      e.stopImmediatePropagation();
    };
    const move = (e: PointerEvent) => {
      if (gesture?.id === e.pointerId) {
        controls.pointerMove(pointer(e));
        e.stopImmediatePropagation();
      } else if (!gesture && e.target === canvas && !e.buttons) {
        controls.pointerHover(pointer(e));
      }
    };
    const end = (e: PointerEvent) => {
      if (gesture?.id !== e.pointerId) return;
      controls.pointerUp(null);
      gesture = null;
      if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
      sync(untrack(transformHandles));
      e.stopImmediatePropagation();
    };
    host.addEventListener("pointerdown", down, true);
    host.addEventListener("pointermove", move, true);
    host.addEventListener("pointerup", end, true);
    host.addEventListener("pointercancel", end, true);
    host.addEventListener("lostpointercapture", end, true);
    onCleanup(() => {
      host.removeEventListener("pointerdown", down, true);
      host.removeEventListener("pointermove", move, true);
      host.removeEventListener("pointerup", end, true);
      host.removeEventListener("pointercancel", end, true);
      host.removeEventListener("lostpointercapture", end, true);
      if (gesture && canvas.hasPointerCapture(gesture.id)) canvas.releasePointerCapture(gesture.id);
      controls.removeEventListener("change", requestRender);
      controls.detach();
      scene.remove(marker, helper);
      helper.dispose(); // No DOM connection was created by the controls.
      requestRender();
    });
  });
}
