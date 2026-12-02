import { antennaDimensions, type AntennaKind, type CalculatorInput } from './antennaDimensions.ts';
import type { NecWire, NecTransferInput } from '../runner/api';

const wireNames: Partial<Record<AntennaKind, string>> = {
  dipole: 'Dipole', ocf: 'Off-center-fed dipole', folded_dipole: 'Folded dipole',
  ground_plane: 'Vertical with four radials', quad: 'Square loop', yagi: 'Three-element Yagi-Uda',
};

export const supportsWire = (kind: AntennaKind) => Object.hasOwn(wireNames, kind);

/** Separate round wires with a segment source. The transfer API checks physical
 * limits, connectivity and serialization before accepting any generated model. */
export function antennaWire(input: CalculatorInput, radius: number, segments: number,
  reference: number, sweep: boolean): NecTransferInput | null {
  const result = antennaDimensions(input);
  if (!result.ok || !supportsWire(input.kind) || !Number.isInteger(segments)
    || segments < 3 || segments > 399 || segments % 2 !== 1
    || ![radius, reference].every(n => Number.isFinite(n) && n > 0)) return null;
  const d = result.dimensions;
  const frequency_ghz = sweep
    ? Array.from({length: 21}, (_, i) => input.frequencyGHz * ((90 + i) / 100))
    : [input.frequencyGHz];
  if (input.kind === 'dipole') return { dipole: { length_mm: d.lengthMm, radius_mm: radius,
    segments, frequency_ghz, reference_ohm: reference } };

  const wires: NecWire[] = [];
  let segmentLength = 0;
  function wire(start: number[], end: number[]) {
    const length = Math.hypot(...end.map((v,i) => v - start[i]));
    if (!wires.length) segmentLength = length / segments;
    wires.push({tag: wires.length + 1, start_mm: start, end_mm: end, radius_mm: radius,
      segments: Math.max(1, Math.round(length / segmentLength))});
  }
  const vertical = (x: number, length: number) => wire([x,0,-length/2], [x,0,length/2]);
  switch (input.kind) {
    case 'ocf':
      // The segment center stays at the one-third point even as segmentation changes.
      vertical(0, 2*d.shortArmMm!);
      wire([0,0,d.shortArmMm!], [0,0,d.longArmMm!]);
      break;
    case 'quad':
    case 'folded_dipole': {
      const x = (d.sideMm ?? d.spacingMm!) / 2, z = (d.sideMm ?? d.lengthMm) / 2;
      const corners = [[-x,0,-z],[-x,0,z],[x,0,z],[x,0,-z]];
      corners.forEach((corner,i) => wire(corner, corners[(i+1)%4]));
      break;
    }
    case 'ground_plane':
      wire([0,0,0], [0,0,d.lengthMm]);
      for (const sign of [-1,1]) {
        wire([0,0,0], [sign*d.radialMm!,0,0]);
        wire([0,0,0], [0,sign*d.radialMm!,0]);
      }
      break;
    case 'yagi':
      vertical(0, d.lengthMm);
      vertical(-d.reflectorSpacingMm!, d.reflectorMm!);
      vertical(d.directorSpacingMm!, d.directorMm!);
      break;
  }
  return { pattern: false, model: { schema: 'fairbeam.nec/1', name: wireNames[input.kind]!,
    frequency_ghz, reference_ohm: reference, wires,
    feed: { tag: 1, segment: input.kind === 'ground_plane' ? 1 : (segments+1)/2 } } };
}
