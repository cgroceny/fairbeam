import { antennaDimensions, type CalculatorInput, type AntennaKind } from './antennaDimensions.ts';
import { synthesizeMatches, matchComponents } from '../lib/matching.ts';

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
  const networks = direct ? [] : synthesizeMatches(load, reference, fGHz * 1e9)
    .map(network => ({ network, parts: matchComponents(network),
      lineMm: network.lineZ ? 299.792458 / fGHz * velocity / 4 : null }))
    .filter(n => (n.lineMm === null || n.lineMm > 0)
      && n.parts.every(p => p.value > 0 && Number.isFinite(p.value * 1e12)));
  return { vswr, direct, networks };
}
