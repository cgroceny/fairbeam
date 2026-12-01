/** Straight uniform transmission-line estimates. Models and scope: docs/TRANSMISSION-LINES.md. */
export const TRANSMISSION_LINE_KINDS = ["microstrip", "stripline", "cpw", "grounded_cpw", "slotline"] as const;
export type TransmissionLineKind = typeof TRANSMISSION_LINE_KINDS[number];
export type TransmissionLineError =
  | "kind" | "epsilonR" | "heightMm" | "widthMm" | "gapMm" | "frequencyGHz" | "lengthMm"
  | "geometryRange" | "quasiStaticRange" | "slotlineMaterialRange" | "slotlineWidthRange"
  | "slotlineFrequencyRange" | "targetImpedanceOhm" | "targetPhaseDeg" | "unreachableImpedance"
  | "ambiguousImpedance" | "numericalRange";
export type TransmissionLineModel = "hammerstad-jensen" | "centered-stripline" | "finite-substrate-cpw" | "conductor-backed-cpw" | "garg-gupta-slotline";
export type TransmissionLineAssumption = "zeroThicknessPec" | "losslessNonmagnetic" | "uniformLine" | "quasiStatic" | "dispersiveSlotline" | "phaseDelay";
export type TransmissionLineInput = {
  kind: TransmissionLineKind;
  epsilonR: number;
  /** Full plane separation for centered stripline; substrate height otherwise. */
  heightMm: number;
  /** Slot width for slotline; conductor width otherwise. */
  widthMm: number;
  /** Each symmetric CPW gap; ignored and normalized to zero for other kinds. */
  gapMm: number;
  frequencyGHz: number;
  lengthMm: number;
};
export type TransmissionLineSynthesisInput = Omit<TransmissionLineInput, "widthMm" | "lengthMm"> & {
  widthMm?: number;
  lengthMm?: number;
  targetImpedanceOhm: number;
  targetPhaseDeg: number;
};
export type TransmissionLineSuccess = {
  ok: true;
  input: TransmissionLineInput;
  impedanceOhm: number;
  effectivePermittivity: number;
  wavelengthMm: number;
  phaseDeg: number;
  /** Phase delay, not group delay (particularly important for dispersive slotline). */
  delayPs: number;
  model: TransmissionLineModel;
  assumptions: TransmissionLineAssumption[];
};
export type TransmissionLineResult = TransmissionLineSuccess | { ok: false; error: TransmissionLineError };

const C_MM_GHZ = 299.792458;
const ETA0 = 376.730313668;
const failure = (error: TransmissionLineError): TransmissionLineResult => ({ ok: false, error });
const coplanar = (kind: TransmissionLineKind) => kind === "cpw" || kind === "grounded_cpw";
const positive = (x: number) => Number.isFinite(x) && x > 0;
// Products/divisions used to reach a declared endpoint can differ by a few ULPs.
// This only absorbs arithmetic round-off; it does not extend the model domain.
const above = (x: number, bound: number) => x - bound > 8 * Number.EPSILON * Math.max(Math.abs(x), Math.abs(bound));
const below = (x: number, bound: number) => above(bound, x);

export function transmissionLineDefaults(kind: TransmissionLineKind = "microstrip"): TransmissionLineInput {
  return {
    kind, epsilonR: kind === "slotline" ? 10 : 4.3, heightMm: 1.6,
    widthMm: kind === "slotline" ? 0.16 : kind === "stripline" ? 0.8 : kind === "microstrip" ? 3 : 1,
    gapMm: coplanar(kind) ? 0.2 : 0, frequencyGHz: kind === "slotline" ? 3 : 1, lengthMm: 25,
  };
}

function baseError(i: Omit<TransmissionLineInput, "widthMm" | "lengthMm">): TransmissionLineError | null {
  if (!TRANSMISSION_LINE_KINDS.includes(i.kind)) return "kind";
  if (!Number.isFinite(i.epsilonR) || i.epsilonR < 1 || i.epsilonR > 128) return "epsilonR";
  if (!positive(i.heightMm) || i.heightMm > 1e9) return "heightMm";
  if (!positive(i.frequencyGHz) || i.frequencyGHz > 1e6) return "frequencyGHz";
  if (coplanar(i.kind) && (!positive(i.gapMm) || i.gapMm > 1e9)) return "gapMm";
  if (i.kind === "slotline") {
    if (i.epsilonR < 9.7 || i.epsilonR > 20) return "slotlineMaterialRange";
    const normalizedHeight = i.heightMm * i.frequencyGHz / C_MM_GHZ;
    // Conservative subrange of Garg/Gupta's published surface-wave-cutoff limit.
    if (below(normalizedHeight, 0.01) || above(normalizedHeight, 0.05)) return "slotlineFrequencyRange";
  } else if (coplanar(i.kind) && (below(i.gapMm / i.heightMm, 0.01) || above(i.gapMm / i.heightMm, 10))) {
    return "geometryRange";
  }
  return null;
}

/** AGM implementation uses both elliptic moduli explicitly, avoiding 1-k^2 cancellation. */
function agm(a: number, b: number): number {
  if (!(a > 0 && b > 0)) return NaN;
  for (let j = 0; j < 40; j++) {
    const nextA = (a + b) / 2;
    const nextB = Math.sqrt(a * b);
    if (Math.abs(nextA - nextB) <= 4 * Number.EPSILON * nextA) return nextA;
    a = nextA; b = nextB;
  }
  return NaN;
}

function ellipticRatio(k: number): number {
  if (!(k > 0 && k < 1)) return NaN;
  return agm(1, k) / agm(1, Math.sqrt((1 - k) * (1 + k)));
}

function lineParameters(i: TransmissionLineInput): { impedanceOhm: number; effectivePermittivity: number; model: TransmissionLineModel } {
  const u = i.widthMm / i.heightMm;
  const er = i.epsilonR;
  if (i.kind === "microstrip") {
    // Hammerstad/Jensen zero-thickness equations; Qucs technical manual 11.4-11.6, 11.15-11.18.
    const a = 1 + Math.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) / 49
      + Math.log1p((u / 18.1) ** 3) / 18.7;
    const b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053;
    const effectivePermittivity = (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b);
    const f = 6 + (2 * Math.PI - 6) * Math.exp(-((30.666 / u) ** 0.7528));
    const impedanceOhm = ETA0 / (2 * Math.PI * Math.sqrt(effectivePermittivity))
      * Math.log(f / u + Math.sqrt(1 + (2 / u) ** 2));
    return { impedanceOhm, effectivePermittivity, model: "hammerstad-jensen" };
  }
  if (i.kind === "stripline") {
    // Centered, zero-thickness strip between planes separated by full heightMm.
    const x = Math.PI * u / 2;
    const ratio = agm(1, 1 / Math.cosh(x)) / agm(1, Math.tanh(x));
    return { impedanceOhm: ETA0 / (4 * Math.sqrt(er)) * ratio, effectivePermittivity: er, model: "centered-stripline" };
  }
  if (coplanar(i.kind)) {
    const k = i.widthMm / (i.widthMm + 2 * i.gapMm);
    const q1 = ellipticRatio(k);
    const x = Math.PI * i.widthMm / (4 * i.heightMm);
    const y = Math.PI * (i.widthMm + 2 * i.gapMm) / (4 * i.heightMm);
    if (i.kind === "cpw") {
      const q2 = ellipticRatio(Math.sinh(x) / Math.sinh(y));
      const effectivePermittivity = 1 + (er - 1) * q2 / (2 * q1);
      return { impedanceOhm: ETA0 / (4 * Math.sqrt(effectivePermittivity) * q1), effectivePermittivity, model: "finite-substrate-cpw" };
    }
    const q3 = ellipticRatio(Math.tanh(x) / Math.tanh(y));
    const effectivePermittivity = 1 + (er - 1) * q3 / (q1 + q3);
    return { impedanceOhm: ETA0 / (2 * Math.sqrt(effectivePermittivity) * (q1 + q3)), effectivePermittivity, model: "conductor-backed-cpw" };
  }
  // Garg & Gupta (1976), equations 2-5. ALL logarithms in this fit are base ten.
  // Width branches are kept separate during synthesis: the empirical fit is not continuous at u=0.2.
  const e = Math.log10(er);
  const r = 100 * i.heightMm * i.frequencyGHz / C_MM_GHZ;
  let wavelengthRatio: number;
  let impedanceOhm: number;
  if (u <= 0.2) {
    wavelengthRatio = 0.923 - 0.448 * e + 0.2 * u - (0.29 * u + 0.047) * Math.log10(r);
    impedanceOhm = 72.62 - 35.19 * e + 50 * (u - 0.02) * (u - 0.1) / u
      + Math.log10(100 * u) * (44.28 - 19.58 * e)
      - (0.32 * e - 0.11 + u * (1.07 * e + 1.44)) * (11.4 - 6.07 * e - r) ** 2;
  } else {
    wavelengthRatio = 0.987 - 0.483 * e + u * (0.111 - 0.0022 * er)
      - (0.121 + 0.094 * u - 0.0032 * er) * Math.log10(r);
    impedanceOhm = 113.19 - 53.55 * e + 1.25 * u * (114.59 - 51.88 * e)
      + 20 * (u - 0.2) * (1 - u)
      - (0.15 + 0.23 * e + u * (-0.79 + 2.07 * e))
      * (10.25 - 5 * e + u * (2.1 - 1.42 * e) - r) ** 2;
  }
  return { impedanceOhm, effectivePermittivity: 1 / wavelengthRatio ** 2, model: "garg-gupta-slotline" };
}

export function analyzeTransmissionLine(input: TransmissionLineInput): TransmissionLineResult {
  const error = baseError(input);
  if (error) return failure(error);
  if (!positive(input.widthMm) || input.widthMm > 1e9) return failure("widthMm");
  if (!positive(input.lengthMm) || input.lengthMm > 1e9) return failure("lengthMm");
  const i = { ...input, gapMm: coplanar(input.kind) ? input.gapMm : 0 };
  const u = i.widthMm / i.heightMm;
  if (i.kind === "slotline") {
    if (below(u, 0.02) || above(u, 1)) return failure("slotlineWidthRange");
  } else {
    if (below(u, 0.01) || above(u, 10)) return failure("geometryRange");
    const transverse = Math.max(i.heightMm, i.widthMm + 2 * i.gapMm);
    // Application guard, not a claimed accuracy theorem or a solver-mode cutoff calculation.
    if (above(transverse * Math.sqrt(i.epsilonR) * i.frequencyGHz / C_MM_GHZ, 0.05)) return failure("quasiStaticRange");
  }
  const p = lineParameters(i);
  const wavelengthMm = C_MM_GHZ / (i.frequencyGHz * Math.sqrt(p.effectivePermittivity));
  const phaseDeg = 360 * i.lengthMm / wavelengthMm;
  const delayPs = i.lengthMm * Math.sqrt(p.effectivePermittivity) / C_MM_GHZ * 1000;
  if (![p.impedanceOhm, p.effectivePermittivity, wavelengthMm, phaseDeg, delayPs].every(positive)
      || p.effectivePermittivity < 1 || p.effectivePermittivity > i.epsilonR * (1 + 1e-12)) return failure("numericalRange");
  return { ok: true, input: i, ...p, wavelengthMm, phaseDeg, delayPs,
    assumptions: ["zeroThicknessPec", "losslessNonmagnetic", "uniformLine", i.kind === "slotline" ? "dispersiveSlotline" : "quasiStatic", "phaseDelay"] };
}

export function synthesizeTransmissionLine(input: TransmissionLineSynthesisInput): TransmissionLineResult {
  const error = baseError(input);
  if (error) return failure(error);
  if (!positive(input.targetImpedanceOhm) || input.targetImpedanceOhm > 1e6) return failure("targetImpedanceOhm");
  if (!positive(input.targetPhaseDeg) || input.targetPhaseDeg > 36000) return failure("targetPhaseDeg");
  const gap = coplanar(input.kind) ? input.gapMm : 0;
  const maxCrossSection = C_MM_GHZ / (20 * Math.sqrt(input.epsilonR) * input.frequencyGHz);
  if (input.kind !== "slotline" && above(input.heightMm, maxCrossSection)) return failure("quasiStaticRange");
  const lower = input.heightMm * (input.kind === "slotline" ? 0.02 : 0.01);
  // Subtracting two much wider CPW gaps can lose precision in a very narrow strip.
  // A four-ULP outward rounding stays inside analysis's eight-ULP admission rule.
  const upper = input.kind === "slotline" ? input.heightMm : Math.min(input.heightMm * 10, maxCrossSection * (1 + 4 * Number.EPSILON) - 2 * gap);
  if (below(upper, lower)) return failure("quasiStaticRange");
  const trial = (widthMm: number) => analyzeTransmissionLine({ ...input, widthMm, lengthMm: 1, gapMm: gap });
  // Separate empirical branches prevent a fake root spanning the slotline fit's small discontinuity.
  const split = input.heightMm * 0.2;
  const ranges: [number, number][] = input.kind === "slotline"
    ? [[lower, split], [split * (1 + 8 * Number.EPSILON), upper]] : [[lower, upper]];
  const roots: number[] = [];
  for (const [start, end] of ranges) {
    if (start > end) continue;
    // Sampling also detects nonmonotone empirical branches; never silently choose one of several roots.
    const samples = 96;
    let a = start;
    let ra = trial(a);
    for (let s = 1; s <= samples; s++) {
      const b = s === samples ? end : start * (end / start) ** (s / samples);
      const rb = trial(b);
      if (ra.ok && rb.ok) {
        const fa = ra.impedanceOhm - input.targetImpedanceOhm;
        const fb = rb.impedanceOhm - input.targetImpedanceOhm;
        if (Math.abs(fa) <= 1e-10) roots.push(a);
        if (fa * fb < 0 || Math.abs(fb) <= 1e-10) {
          let lo = a, hi = b, flo = fa;
          for (let step = 0; step < 80; step++) {
            const mid = (lo + hi) / 2;
            const rm = trial(mid);
            if (!rm.ok) return failure("numericalRange");
            const fm = rm.impedanceOhm - input.targetImpedanceOhm;
            if (Math.abs(fm) <= 1e-11 || mid === lo || mid === hi) { lo = hi = mid; break; }
            if (flo * fm <= 0) hi = mid;
            else { lo = mid; flo = fm; }
          }
          roots.push((lo + hi) / 2);
        }
      }
      a = b; ra = rb;
    }
  }
  const unique = roots.filter((w, n) => roots.findIndex(v => Math.abs(v - w) <= 1e-8 * Math.max(input.heightMm, w)) === n);
  if (unique.length === 0) return failure("unreachableImpedance");
  if (unique.length !== 1) return failure("ambiguousImpedance");
  const solved = trial(unique[0]);
  if (!solved.ok) return solved;
  const lengthMm = input.targetPhaseDeg / 360 * solved.wavelengthMm;
  const result = analyzeTransmissionLine({ ...solved.input, lengthMm });
  if (result.ok && Math.abs(result.impedanceOhm - input.targetImpedanceOhm) > 1e-7) return failure("numericalRange");
  return result;
}
