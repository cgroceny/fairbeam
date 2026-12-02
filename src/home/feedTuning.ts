import { antennaDimensions, type CalculatorInput, type AntennaKind } from './antennaDimensions.ts';
import { synthesizeMatches, matchComponents, matchedImpedance, reflection, type MatchNetwork, type Impedance } from '../lib/matching.ts';

export const canTrim = (kind: AntennaKind) =>
  kind === 'dipole' || kind === 'ocf' || kind === 'monopole' || kind === 'quad';

/** First-order length correction for the same mode of the current geometry. */
export function trimEstimate(input: CalculatorInput, observedGHz: number) {
  if (!canTrim(input.kind) || !antennaDimensions(input).ok
    || !Number.isFinite(observedGHz) || observedGHz < 1e-6 || observedGHz > 1000) return null;
  const shortening = input.shortening * (observedGHz / input.frequencyGHz);
  const result = antennaDimensions({ ...input, shortening });
  return result.ok ? { shortening, lengthMm: result.dimensions.lengthMm } : null;
}

const rounded = (v: number, digits: number) => Number(v.toPrecision(digits));

// The two algebraic Ls coincide for single-element loads. Remove cancellation
// noise relative to the scale of the cancelled terms, then check the circuit.
function normalize(n: MatchNetwork, load: Impedance, reference: number): MatchNetwork {
  if (n.topology === 'quarter-wave') return n;
  const eps = 32 * Number.EPSILON;
  const norm2 = load.re ** 2 + load.im ** 2;
  const loadB = -load.im / norm2;
  // Use the exact roots where a square root of nearly equal terms would
  // amplify roundoff. The nontrivial branch conjugates Z (or Y) first.
  if (load.re === reference) {
    if (n.topology === 'series-input' && Math.sign(n.x) === Math.sign(load.im))
      return { ...n, x: load.im, b: -2 * loadB };
    return { ...n, x: -load.im, b: 0 };
  }
  if (Math.abs(load.re * reference - norm2) <= eps * norm2) {
    if (n.topology === 'shunt-input' && Math.sign(n.b) === Math.sign(loadB))
      return { ...n, x: -2 * load.im, b: loadB };
    return { ...n, x: 0, b: -loadB };
  }
  if (Math.abs(n.b) <= eps * Math.abs(loadB)) return { ...n, x: -load.im, b: 0 };
  if (Math.abs(n.x) <= eps * Math.abs(load.im)) return { ...n, x: 0, b: -loadB };
  return n;
}

/** Rebuild the actual displayed circuit. Increase precision only if necessary,
 * and omit ill-conditioned options whose rounded values still fail to match. */
function displayMatch(n: MatchNetwork, load: Impedance, reference: number, quarterMm: number) {
  const omega = 2 * Math.PI * n.f0;
  for (const digits of [7, 10, 12]) {
    const network = { ...n, x: 0, b: 0 };
    const parts = matchComponents(n).map(p => {
      const scale = p.kind === 'L' ? 1e9 : 1e12;
      const display = rounded(p.value * scale, digits);
      const wv = omega * (display / scale);
      if (p.location === 'series') network.x = p.kind === 'L' ? wv : -1 / wv;
      else network.b = p.kind === 'C' ? wv : -1 / wv;
      return { location: p.location, kind: p.kind, display };
    });
    if (parts.some(p => !Number.isFinite(p.display) || p.display <= 0)) return null;

    let lineMm = null, f = n.f0;
    if (n.topology === 'quarter-wave') {
      lineMm = rounded(quarterMm, Math.max(digits, 10));
      network.lineZ = rounded(n.lineZ!, digits);
      if (!(lineMm > 0)) return null;
      // At the target frequency, electrical length scales with physical length.
      f *= lineMm / quarterMm;
    } else if (!parts.length) return null;
    const z = matchedImpedance(network, load, f), gamma = z && reflection(z, reference);
    if (gamma && Math.hypot(gamma.re, gamma.im) <= 1e-6) {
      const label = parts.length === 1 ? parts[0].location : network.topology;
      return { label, parts, lineMm, lineZ: network.lineZ };
    }
  }
  return null;
}

/** Ideal networks for an independently supplied impedance at the antenna feed. */
export function feedMatch(fGHz: number, re: number, im: number, reference: number, velocity: number) {
  if (![fGHz,re,im,reference,velocity].every(Number.isFinite)
    || fGHz < 1e-6 || fGHz > 1000 || re < 0.001 || re > 1e6 || Math.abs(im) > 1e6
    || reference < 0.001 || reference > 1e6 || velocity <= 0 || velocity > 1) return null;
  const load = { re, im };
  // Rationalize (1 + |gamma|) / (1 - |gamma|) to avoid cancellation at large VSWR.
  const sum = Math.hypot(re + reference, im) + Math.hypot(re - reference, im);
  const vswr = sum * sum / (4 * re * reference);
  const direct = re === reference && im === 0;
  const networks: NonNullable<ReturnType<typeof displayMatch>>[] = [];
  let omitted = false;
  if (!direct) for (const n of synthesizeMatches(load, reference, fGHz * 1e9)) {
    const option = displayMatch(normalize(n, load, reference), load, reference, 299.792458 / fGHz * velocity / 4);
    if (!option) omitted = true;
    else if (!networks.some(p => JSON.stringify(p) === JSON.stringify(option))) networks.push(option);
  }
  return { vswr, direct, networks, omitted };
}
