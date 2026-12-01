import assert from 'node:assert/strict';
import { TRANSMISSION_LINE_KINDS, analyzeTransmissionLine, synthesizeTransmissionLine, transmissionLineDefaults } from '../src/lib/transmissionLine.ts';

// No solver, network, native library or browser is invoked by these arithmetic/model-contract checks.
const ETA0 = 376.730313668;
const C = 299.792458;
let checks = 0;
const close = (actual, expected, relative = 2e-10) => {
  checks++;
  assert.ok(Math.abs(actual - expected) <= relative * Math.max(1, Math.abs(expected)), `${actual} != ${expected}`);
};
const analyze = input => {
  const r = analyzeTransmissionLine(input);
  assert.equal(r.ok, true, JSON.stringify(r)); checks++;
  return r;
};
const refuse = (input, error) => {
  assert.deepEqual(analyzeTransmissionLine(input), { ok: false, error }); checks++;
};

// Independent quadrature of Legendre's defining integral; product uses AGM, not this algorithm.
function integralK(k) {
  const n = 32768;
  const dx = Math.PI / (2 * n);
  let sum = 1 + 1 / Math.sqrt(1 - k * k);
  for (let j = 1; j < n; j++) {
    const s = Math.sin(j * dx);
    sum += (j % 2 === 0 ? 2 : 4) / Math.sqrt(1 - k * k * s * s);
  }
  return sum * dx / 3;
}
const integralRatio = k => integralK(k) / integralK(Math.sqrt(1 - k * k));

// Exact symmetry identity: K(1/sqrt(2)) / K(1/sqrt(2)) = 1.
const strip = { ...transmissionLineDefaults('stripline'), epsilonR: 4, heightMm: 1,
  widthMm: 2 / Math.PI * Math.atanh(1 / Math.sqrt(2)), frequencyGHz: .1, lengthMm: C / (.1 * 2) / 4 };
const ss = analyze(strip);
close(ss.impedanceOhm, ETA0 / 8);
close(ss.effectivePermittivity, 4);
close(ss.phaseDeg, 90);
close(ss.delayPs, 2500);
const airCpw = { ...transmissionLineDefaults('cpw'), epsilonR: 1, widthMm: 1,
  gapMm: (Math.sqrt(2) - 1) / 2, heightMm: 2, frequencyGHz: .1 };
close(analyze(airCpw).impedanceOhm, ETA0 / 4);
close(analyze(airCpw).effectivePermittivity, 1);

// Cohn stripline formula against independent integral quadrature, including nonunit dielectric.
for (const u of [.1, .25, .5, 1, 2]) {
  const input = { ...strip, epsilonR: 3.66, widthMm: u, lengthMm: 10 };
  const x = Math.PI * u / 2;
  const expected = ETA0 / (4 * Math.sqrt(input.epsilonR)) * integralK(1 / Math.cosh(x)) / integralK(Math.tanh(x));
  close(analyze(input).impedanceOhm, expected, 2e-8);
}

// Finite-substrate CPW and conductor-backed CPW, independent K integral evaluation.
for (const kind of ['cpw', 'grounded_cpw']) for (const [w, g, h, er] of [[1, .2, 1.6, 4.3], [.4, .3, 1, 10], [2, .5, 2, 2.2]]) {
  const input = { kind, widthMm: w, gapMm: g, heightMm: h, epsilonR: er, frequencyGHz: .1, lengthMm: 25 };
  const k = w / (w + 2 * g), x = Math.PI * w / (4 * h), y = Math.PI * (w + 2 * g) / (4 * h);
  const r = integralRatio(k);
  const rSub = integralRatio(kind === 'cpw' ? Math.sinh(x) / Math.sinh(y) : Math.tanh(x) / Math.tanh(y));
  const ee = 1 + (er - 1) * (kind === 'cpw' ? rSub / (2 * r) : rSub / (r + rSub));
  const expected = kind === 'cpw' ? ETA0 / (4 * Math.sqrt(ee) * r) : ETA0 / (2 * Math.sqrt(ee) * (r + rSub));
  const actual = analyze(input);
  close(actual.impedanceOhm, expected, 1e-8);
  close(actual.effectivePermittivity, ee, 1e-8);
}

// Independent Schneider microstrip approximation (Qucs 11.3/11.14) as a loose cross-model control.
// Agreement between approximations is not manufactured-PCB or full-wave accuracy qualification.
for (const er of [1, 2.2, 4.3, 10]) for (const u of [.1, .5, 1, 2, 5]) {
  const i = { ...transmissionLineDefaults('microstrip'), epsilonR: er, widthMm: u, heightMm: 1, frequencyGHz: .01 };
  const ee = (er + 1) / 2 + (er - 1) / (2 * Math.sqrt(1 + 10 / u));
  const z = ETA0 / Math.sqrt(ee) * (u <= 1
    ? Math.log(8 / u + .25 * u) / (2 * Math.PI)
    : 1 / (u + 2.42 - .44 / u + (1 - 1 / u) ** 6));
  close(analyze(i).impedanceOhm, z, .025);
}

// Hand-evaluated Garg/Gupta primary-paper equations at er=10 and h/lambda0=.02.
// Their base-ten log(er)=1 makes the coefficients independently inspectable; two fit branches.
const slot = { ...transmissionLineDefaults('slotline'), heightMm: 1, frequencyGHz: C * .02, widthMm: .1, lengthMm: 10 };
const narrow = analyze(slot);
close(narrow.impedanceOhm, 57.0180171);
close(narrow.wavelengthMm / (C / slot.frequencyGHz), .495 - .076 * Math.log10(2));
const wide = analyze({ ...slot, widthMm: 1 });
close(wide.impedanceOhm, 112.388966);
close(wide.wavelengthMm / (C / slot.frequencyGHz), .593 - .183 * Math.log10(2));
assert.notEqual(narrow.impedanceOhm, analyze({ ...slot, frequencyGHz: C * .03 }).impedanceOhm); checks++;

// Analysis/synthesis agreement and geometry/frequency scaling for every admitted model.
for (const kind of TRANSMISSION_LINE_KINDS) {
  const i = transmissionLineDefaults(kind);
  const original = analyze(i);
  const solved = synthesizeTransmissionLine({ ...i, widthMm: NaN, lengthMm: NaN,
    targetImpedanceOhm: original.impedanceOhm, targetPhaseDeg: original.phaseDeg });
  assert.equal(solved.ok, true, `${kind}: ${JSON.stringify(solved)}`); checks++;
  close(solved.input.widthMm, i.widthMm, 1e-8);
  close(solved.input.lengthMm, i.lengthMm, 1e-8);
  const scaled = analyze({ ...i, heightMm: i.heightMm * 2, widthMm: i.widthMm * 2,
    gapMm: i.gapMm * 2, lengthMm: i.lengthMm * 2, frequencyGHz: i.frequencyGHz / 2 });
  close(scaled.impedanceOhm, original.impedanceOhm);
  close(scaled.effectivePermittivity, original.effectivePermittivity);
  close(scaled.phaseDeg, original.phaseDeg);
  close(scaled.delayPs, original.delayPs * 2);
  const quarter = synthesizeTransmissionLine({ ...i, targetImpedanceOhm: original.impedanceOhm, targetPhaseDeg: 90 });
  assert.equal(quarter.ok, true); checks++;
  close(quarter.phaseDeg, 90);
  close(quarter.input.lengthMm, quarter.wavelengthMm / 4);
  for (const bad of [0, -1, NaN, Infinity, '1']) {
    refuse({ ...i, heightMm: bad }, 'heightMm');
    refuse({ ...i, widthMm: bad }, 'widthMm');
    refuse({ ...i, lengthMm: bad }, 'lengthMm');
    refuse({ ...i, frequencyGHz: bad }, 'frequencyGHz');
    refuse({ ...i, epsilonR: bad }, 'epsilonR');
  }
  assert.equal(synthesizeTransmissionLine({ ...i, targetImpedanceOhm: 1e5, targetPhaseDeg: 90 }).ok, false); checks++;
}
const standard = transmissionLineDefaults();
refuse({ ...standard, kind: 'coax' }, 'kind');
refuse({ ...standard, widthMm: standard.heightMm * .001 }, 'geometryRange');
refuse({ ...standard, widthMm: standard.heightMm * 11 }, 'geometryRange');
refuse({ ...standard, frequencyGHz: 100 }, 'quasiStaticRange');
refuse({ ...transmissionLineDefaults('cpw'), gapMm: 0 }, 'gapMm');
refuse({ ...transmissionLineDefaults('cpw'), gapMm: .001 }, 'geometryRange');
refuse({ ...slot, epsilonR: 4.3 }, 'slotlineMaterialRange');
refuse({ ...slot, widthMm: .019 }, 'slotlineWidthRange');
refuse({ ...slot, widthMm: 1.01 }, 'slotlineWidthRange');
refuse({ ...slot, frequencyGHz: C * .009 }, 'slotlineFrequencyRange');
refuse({ ...slot, frequencyGHz: C * .051 }, 'slotlineFrequencyRange');
assert.deepEqual(synthesizeTransmissionLine({ ...standard, targetImpedanceOhm: 0, targetPhaseDeg: 90 }), { ok: false, error: 'targetImpedanceOhm' }); checks++;
assert.deepEqual(synthesizeTransmissionLine({ ...standard, targetImpedanceOhm: 50, targetPhaseDeg: 0 }), { ok: false, error: 'targetPhaseDeg' }); checks++;
assert.deepEqual(synthesizeTransmissionLine({ ...slot, targetImpedanceOhm: 67, targetPhaseDeg: 90 }), { ok: false, error: 'unreachableImpedance' }); checks++;

// The published slotline fit can overlap across its empirical branch boundary.
// Refuse an ambiguous target rather than silently choosing a different physical slot width.
assert.deepEqual(synthesizeTransmissionLine({ ...slot, epsilonR: 20, targetImpedanceOhm: 53.2, targetPhaseDeg: 90 }), { ok: false, error: 'ambiguousImpedance' }); checks++;
for (const kind of TRANSMISSION_LINE_KINDS) for (const ratio of (kind === 'slotline' ? [.02, .05, .15, .4, .8, 1] : [.02, .1, .5, 1, 2])) {
  const i = { ...transmissionLineDefaults(kind), heightMm: 1, widthMm: ratio, gapMm: .1,
    frequencyGHz: kind === 'slotline' ? C * .02 : .01 };
  const before = analyze(i);
  const r = synthesizeTransmissionLine({ ...i, targetImpedanceOhm: before.impedanceOhm, targetPhaseDeg: 270 });
  assert.equal(r.ok, true, `${kind}/${ratio}: ${JSON.stringify(r)}`); checks++;
  close(r.input.widthMm, ratio, 1e-8);
  close(r.phaseDeg, 270);
}

// A non-CPW gap is explicitly normalized, not mistaken for a physical conductor clearance.
close(analyze({ ...standard, gapMm: NaN }).input.gapMm, 0);

// Exact model endpoints must survive floating-point conversions during synthesis.
// Regression: a valid h=.1 mm, er=4.3 geometry was refused after reversing lambda/20.
for (const kind of ['microstrip', 'stripline', 'cpw', 'grounded_cpw']) {
  for (const h of [.1, .3, 1, 1.6]) for (const er of [1, 2.2, 4.3, 20, 128]) for (const u of [.01, 1, 10]) for (const g of (kind.includes('cpw') ? [.01, .1, 1, 10] : [0])) {
    const gapMm = h * g;
    const widthMm = h * u;
    const frequencyGHz = C / (20 * Math.sqrt(er) * Math.max(h, widthMm + 2 * gapMm));
    const i = { kind, epsilonR: er, heightMm: h, widthMm, gapMm, frequencyGHz, lengthMm: 1 };
    const before = analyze(i);
    const solved = synthesizeTransmissionLine({ ...i, targetImpedanceOhm: before.impedanceOhm, targetPhaseDeg: 90 });
    assert.equal(solved.ok, true, `endpoint ${JSON.stringify(i)}: ${JSON.stringify(solved)}`); checks++;
    close(solved.input.widthMm, widthMm, 1e-8);
    refuse({ ...i, frequencyGHz: frequencyGHz * (1 + 1e-9) }, 'quasiStaticRange');
  }
}
console.log(`Transmission-line checks passed: ${checks}; five model kinds, independent elliptic quadrature and analytical controls; no EM solver run.`);
