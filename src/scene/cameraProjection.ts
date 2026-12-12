import { MathUtils, OrthographicCamera, type PerspectiveCamera } from "three";

export type ViewportCamera = PerspectiveCamera | OrthographicCamera;

/** Match apparent size in the target plane when switching projection. */
export function viewportHeight(camera: ViewportCamera, distance: number): number {
  if (camera instanceof OrthographicCamera) return (camera.top - camera.bottom) / camera.zoom;
  return 2 * distance * Math.tan(MathUtils.degToRad(camera.getEffectiveFOV() / 2));
}

/** Resizing preserves the vertical span and square pixels. Set a new height on Fit or restore. */
export function sizeOrthographic(camera: OrthographicCamera, aspect: number, height = viewportHeight(camera, 0)) {
  camera.top = height * camera.zoom / 2;
  camera.bottom = -camera.top;
  camera.right = camera.top * aspect;
  camera.left = -camera.right;
  camera.updateProjectionMatrix();
}
