---
name: em-verification
description: Verifies a paper reproduction by comparing the paper's reported values, the analytic estimate and the Fairbeam/openEMS simulation side by side, computing deviation metrics (resonance shift, S11 depth, −10 dB bandwidth, impedance, gain, efficiency), grading them against acceptance criteria and tracing deviations with an openEMS-specific root-cause checklist. Use after a Fairbeam run of a paper's design, or when simulation and paper disagree. Triggers: "does the simulation match the paper", "compare with the paper", "verify the results", "why is the resonance shifted", "deviation analysis"; Turkish: "simülasyon makaleyle uyuşuyor mu", "makaleyle karşılaştır", "sonuçları doğrula", "rezonans neden kaymış", "sapma analizi".
---

Adapted from cst-paper-sim-skills by Neil2DP (MIT); see agent-skills/NOTICE.md.

# Reproduction verification

## Goal

Answer the core question of a reproduction: **can the paper's results be reproduced in Fairbeam,
and where they differ, why?**

```
paper value     ─┐
analytic value  ─┼─→ aligned metrics ─→ deviation table ─→ grades ─→ root causes ─→ verdict
Fairbeam value  ─┘
```

## Inputs

- `model_spec.yaml` (benchmarks, with simulated/measured and source figure) from `paper-parser`.
- `theory_results.json` from the analytic step.
- Fairbeam results: `get_results` with `include_curves: true` for each relevant run (final run,
  coarse run, mesh-density runs, sweeps). Read `run.converged`, `final_energy_db` and
  `hit_timestep_limit` first: a run that did not decay is not evidence.

## 1. Align the metrics

Bring the three sources to the same definitions before comparing:

| Metric | Fairbeam source (`get_results`) | Watch for |
|--------|---------------------------------|-----------|
| Resonance | `ports[].f_min_s11_ghz`, or a band's `f_center_ghz` (best match) | The paper may mean the band center, the S11 minimum or a reactance zero |
| S11 minimum | `ports[].min_s11_db`, band `s11_min_db` | Very sensitive; depends on end criterion and mesh |
| −10 dB band | `matched_bands[]` edges, `fractional_bw` | `touches_band_edge`: the band continues past the simulated range, its width is a lower bound |
| Input impedance | `zin_at_min_ohm`, curves `zin_re_ohm` / `zin_im_ohm` | Reference plane: lumped port vs the paper's connector |
| Directivity, gain, realized gain, efficiency | `far_field[]` at the design's far-field frequencies | Paper "gain" may be realized gain or directivity; gain = efficiency × Dmax, realized gain also includes mismatch |
| Pattern shape, beamwidth, side lobes | Not in the MCP summary | Read from the app's Pattern tab (cut analyzer: HPBW, SLL, F/B) and compare with the paper's figure |

For curves, read the paper's figure directly and compare shapes: number of resonances, relative
depths, band edges. A digitized paper curve can be written as CSV (`Frequency (GHz),|S11| (dB)`)
for the user to drop on a result in the app and overlay with **Compare**.

## 2. Compute deviations

- Frequencies (resonance, band edges): relative shift `(f_sim − f_ref) / f_ref × 100 %`, with sign.
- Bandwidth: relative difference of the −10 dB width, and the overlap of the two bands.
- dB quantities (S11 depth, gain, Dmax, side lobes): **absolute difference in dB**. A percentage of
  a dB value is meaningless.
- Efficiency: absolute difference in percentage points.
- Impedance: compare R and X separately at the same frequency, in ohms.

Compare simulation with simulation first (the paper's simulated curve), then with measurement.
A paper's measured values include the connector, fabrication tolerances and the test fixture.

## 3. Grade

Default acceptance bands; the engineer may set others for the paper at hand:

| Metric | Green (reproduced) | Yellow (investigate) | Red (does not match) |
|--------|--------------------|----------------------|----------------------|
| Resonance shift | ≤ 1 % | 1–3 % | > 3 % |
| −10 dB bandwidth | ≤ 10 % relative | 10–25 % | > 25 %, or no matched band |
| S11 depth | both ≤ −15 dB, or within 3 dB | within 3–8 dB | > 8 dB, or matched in one and not the other |
| Gain / Dmax | ≤ 0.5 dB | 0.5–1.5 dB | > 1.5 dB |
| Efficiency | ≤ 5 points | 5–15 points | > 15 points |
| Pattern | same main-lobe direction and shape | beamwidth or SLL differs noticeably | different lobe structure |

Depth below about −20 dB is a matching detail and moves with the mesh, the end criterion and tiny
dimension changes. Do not let a −35 vs −25 dB difference decide a reproduction.

## 4. Trace yellow and red metrics

Work through `references/openems-root-cause-checklist.md`, in its order. Short form:

1. **Run end**: did the energy decay to the end criterion, or did the run hit the timestep limit?
2. **Geometry**: `render_design` again against the paper's figures; dimensions in the right units.
3. **Materials**: εr (design vs process value), tan δ **and** `tan_d_freq`.
4. **Mesh resolution**: mesh convergence (app dialog or `fairbeam converge`).
5. **Boundary distance**: `mesh.pad`, MUR vs PML_8.
6. **Port model vs the paper's feed**: lumped port vs SMA/coax probe, gap length, reference plane.
7. **Conductors**: PEC vs lossy, thickness, sheets.
8. **Finite ground and substrate** vs infinite in the paper.
9. **The paper**: missing dimensions, figure-scaled values, simulated vs measured, the other
   solver's defaults.
10. **Formulas**: the `paper-formula-falsify` audit.

Change one thing at a time, rerun coarse (`end_criteria_db: -40`) and record what moved. Use
`parameter_sweep` over an uncertain dimension (figure-scaled values first) when the cause is a
dimension. Estimate the sweep's total time with `estimate_run` and tell the user before starting.

## 5. Common symptoms

| Symptom | Likely causes | Check |
|---------|---------------|-------|
| Resonance shifted, shape right | εr (design vs process), substrate thickness, mesh too coarse for the gap or slot, finite vs infinite ground | Material values, mesh convergence, a sweep of εr ±3 % |
| Resonance shifted on a wire antenna | Wire radius, feed gap length, thin-wire vs solid model | Wire radius in the design, gap in the render |
| S11 shallower or deeper | End criterion too loose, port model, feed position | Rerun at −60 dB, compare probe position, port gap |
| Band wider than the paper | Loss too high (tan δ frequency), lower Q from a coarse mesh | `tan_d_freq`, mesh convergence |
| Band narrower | Loss missing (PEC instead of copper, lossless substrate) | Materials |
| Gain lower | Conductor or dielectric loss, mismatch (realized gain), tan δ frequency | `rad_efficiency`, realized vs gain |
| Gain higher | Infinite vs finite ground, paper reports realized gain at mismatch, PEC boundary | Boundaries, gain type |
| Extra or missing resonance | Geometry error, feed on the wrong side, missing stub or slot | Render vs figure |
| Ripple on S11 | Boundary too close, end criterion not reached, waveguide port without PML behind it | `pad`, run end, boundaries |

## 6. Verdict and outputs

Write two files in the paper's working folder:
- `verification_report.json`: per metric the paper, analytic and Fairbeam values, the deviation,
  the grade, the result bundle name and the run's end state.
- `verification_report.md`: the table, the verdict per metric (reproduced / deviates with likely
  cause / doubtful in the paper), the checks that back the numbers (mesh convergence, boundary
  distance, end criterion) and what remains unverified.

Example table:

| Metric | Paper | Analytic | Fairbeam | Deviation | Grade |
|--------|-------|----------|----------|-----------|-------|
| Resonance | 2.45 GHz (sim.) | 2.48 GHz | 2.43 GHz | −0.8 % | green |
| S11 min | −28 dB | — | −22.5 dB | 5.5 dB | yellow |
| −10 dB band | 2.38–2.53 GHz | — | 2.37–2.50 GHz | −13 % width | yellow |
| Gain | 6.8 dBi (meas.) | — | 6.4 dBi | −0.4 dB | green |

Always state that the Fairbeam values are openEMS simulations, not measurements, and give the
end criterion and mesh density they come from. The engineer decides whether a deviation is
acceptable; the skill supplies the evidence.
