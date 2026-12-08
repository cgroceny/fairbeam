import { createSignal } from "solid-js";
import type { Primitive } from "../types";
import type { DesignTransform } from "./types";
import type { TransformTarget } from "./transformModel";

export const [transformRequest, setTransformRequest] = createSignal<{
  type: DesignTransform["type"]; target: TransformTarget;
} | null>(null);

/** Dialog-only geometry: never feeds the draft or the server preview queue. */
export const [previewGeometry, setPreviewGeometry] = createSignal<Primitive[]>([]);

export function openTransform(type: DesignTransform["type"], target: TransformTarget) {
  setTransformRequest({ type, target: { ...target } });
}

/** World-space operation reference; drawing guides never enter saved RF geometry. */
export const [transformGuide, setTransformGuide] = createSignal<{kind:"axis"|"plane"; axis:number; point:[number,number,number]} | null>(null);

export const [transformSourceGeometry, setTransformSourceGeometry] = createSignal<Primitive[]>([]);

type Triple = [number, number, number];
export type HandleUpdate = { mode: "translate" | "scale"; value: Triple } | { mode: "rotate"; axis: "x" | "y" | "z"; degrees: number };
export interface TransformHandles {
  mode: "translate" | "rotate" | "scale";
  position: Triple;
  /** The viewport retains this callback throughout a drag to preserve its starting values. */
  update: (update: HandleUpdate) => void;
}
export const [transformHandles, setTransformHandles] = createSignal<TransformHandles | null>(null);
