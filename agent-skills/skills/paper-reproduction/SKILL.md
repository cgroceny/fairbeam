---
name: paper-reproduction
description: End-to-end reproduction of an antenna or RF paper in Fairbeam (openEMS FDTD) through the Fairbeam MCP server. Takes a paper from parameter extraction to a formula pre-check, an analytic estimate, a parameterized Fairbeam design, a geometry check against the paper's figures, a coarse then a final simulation, a paper vs analytic vs simulation comparison, deviation tracing and optimization. Use when the user wants to reproduce, rebuild or verify a published antenna design. Triggers: "reproduce this paper", "rebuild the antenna from this paper", "verify the paper's results in Fairbeam", "simulate the design in this paper"; Turkish: "bu makaleyi yeniden üret", "makaledeki anteni Fairbeam'de kur", "makalenin sonuçlarını doğrula", "bu makaleyi simüle et".
---

Adapted from cst-paper-sim-skills by Neil2DP (MIT); see agent-skills/NOTICE.md.

# Paper reproduction in Fairbeam

## Goal

Given an antenna or RF paper, rebuild its core design in Fairbeam, simulate it with openEMS and
answer one question: can the paper's results be reproduced, and if not, why not? This skill is the
orchestrator. It calls the other skills for the individual phases.

## Pipeline

```
paper (PDF, page images)
  │
  ├─ Phase 1    paper-parser            → model_spec.yaml, paper_notes.md
  ├─ Phase 1.5  paper-formula-falsify   → formula_audit_report.md   (load-bearing formulas only)
  ├─ Phase 2    analytic estimate       → theory_results.json
  ├─ Phase 3    Fairbeam design via MCP → design id, render PNGs matched to the paper's figures
  ├─ Phase 4    estimate, coarse run, final run → result bundles
  ├─ Phase 5    em-verification         → verification_report.md / .json
  ├─ Phase 6    result-report           → report with tables and figures
  ├─ Phase 7    deviation tracing       → fixes, reruns
  └─ Phase 8    optimization            → parameter_sweep (engineer decides goals)
```

Keep the working files (spec, notes, reports, figures) in one folder per paper that the user
agrees on, for example `reproductions/<first-author>-<year>/`. Designs and results live in the
Fairbeam workspace and are reached through the MCP tools.

## Phase 0: check the tools

Call `status`: Fairbeam version, which run server is in use (the open app or one started by the
MCP server), CPU, and the run queue. If another run is queued or running, tell the user and wait;
do not stack runs.

## Phase 1: read the paper

Run the `paper-parser` skill. Read the text, tables and figures directly (Claude reads images and
PDF pages natively; ask the user for page images if the PDF is a scan or the figures are too small).
The output is `model_spec.yaml` (geometry, materials with εr and tan δ at a frequency, feed and
ports, boundaries, band, mesh hints, benchmarks, implicit assumptions, figure-derived values with
their source figure) and `paper_notes.md`. Report the completeness grade (green/yellow/red) before
going on; on red, stop and discuss with the user.

## Phase 1.5: formula pre-check

Before any formula from the paper feeds the analytic estimate or the design, run the
`paper-formula-falsify` skill on the two to four load-bearing formulas recorded in the spec.

| Grade | Meaning | Action |
|-------|---------|--------|
| CRITICAL | Blocks reproduction | Stop. Correct the formula, write the corrected form into `model_spec.yaml`, then continue |
| MAJOR | Mathematically wrong | Flag it, use the corrected form in Phase 2, add "formula suspect" to Phase 7 |
| MINOR | Missing validity limits | Record and continue |
| CLEARED | No problem found | Continue |

Ten minutes of formula checking is cheaper than an hour of simulation built on a typo.

## Phase 2: analytic estimate

Before simulating, estimate where the design should work, so the first run's band and the first
result can be sanity-checked:

- Classical families (dipole, folded dipole, off-center-fed dipole, square loop, quarter-wave
  monopole, ground-plane, 3-element Yagi, rectangular patch): use the closed forms in
  `docs/ANTENNA-CALCULATOR.md` (the app's **Antenna starting dimensions** tool on the Start screen
  uses the same ones; it is not an MCP tool). The patch uses the TM10 transmission-line model.
- Design expressions can compute values in place: `wavelength(f0)`, `microstrip_width(z0, eps_r, h)`
  and `patch_inset(r_target, L, W, f_ghz)` are available in parameter expressions, besides sqrt,
  sin, cos, min, max and the constants pi and c0.
- Other structures: cavity model, transmission-line model, array factor or the paper's own design
  equations (corrected in Phase 1.5).

Write `theory_results.json`: expected resonance(s), approximate input impedance, expected
pattern direction and the formula used for each value, with its validity range.

## Phase 3: build the design

Follow `fairbeam-modeling-guide` for modeling detail and the mapping section of `paper-parser`.

1. Start close to the paper: `list_designs` for a similar example, or `create_design` with a
   starter template (`patch`, `inset-patch`, `microstrip`, `dipole`, `monopole`, `sleeve-dipole`,
   `open-waveguide`, `empty`), with `from_design` to copy an example, or with a full
   `fairbeam.design/1` JSON written from the spec. `design_format_guide` gives the format.
2. Every dimension in the paper becomes a named parameter (mm, GHz); derived values are
   expressions. This keeps the design sweepable later.
3. Edit with `get_design` → change → `update_design` with `base_hash`, or `set_parameters` for
   value changes only. Never overwrite edits the user made in the app.
4. `check_design`. Fix every error; read the warnings (thin metal, tan δ frequency outside the
   band, slow ring-down, port overlap) and either fix them or record why they are acceptable.
5. `render_design` and compare the PNG with the paper's structure and dimension figures, side by
   side in your own reading. Check: outline and proportions, layer order and thicknesses, slot and
   stub positions, feed location and port (red, P1) position and direction, ground and substrate
   size, symmetry. Use `show_mesh: true` when a gap, slot or feed is small, to see whether the mesh
   resolves it. Fix the geometry and render again until it matches. List any remaining difference
   in `paper_notes.md`. Do not run before the geometry matches.

## Phase 4: estimate, then a coarse run, then the final run

1. `estimate_run`: cells, smallest cell, timestep, expected timesteps and solver time (a range),
   memory against free memory. Tell the user the expected time. If it is more than about ten
   minutes, or memory is tight, ask before running and propose a coarser first look.
2. Coarse first look: `run_simulation` with `end_criteria_db: -40` (resonance and Dmax are
   already settled at −40 dB; S11 depth and efficiency are not) and, if needed, fewer `points` or a
   lower mesh density in the design (`mesh.overrides.cells_per_wavelength`). Check that the
   resonance lies in the band and near the Phase 2 estimate. If it is far off, return to Phase 3
   rather than refining the run.
3. Final run: default or −50 to −60 dB end criterion and the design's mesh. Use `wait` with a
   realistic `timeout_s`; on timeout, follow with `run_status`. The run keeps going.
4. `get_results` with `include_curves: true`. Look at `run.converged`, `final_energy_db` and
   `hit_timestep_limit` before using any number.

## Phase 5: three-way comparison

Run the `em-verification` skill: paper value vs analytic value vs Fairbeam/openEMS value for
resonance, S11 depth, −10 dB band, input impedance, gain, directivity and efficiency. It grades the
deviations and holds the openEMS-specific root-cause checklist.

Paper curves: read the paper's S11 figure directly and compare shape (number of resonances, depth,
band edges). For an overlay in the app, write the digitized curve as a CSV with a header such as
`Frequency (GHz),|S11| (dB)`; the user can drop it on a result in the app and open **Compare**.
Say that a digitized curve is only as accurate as the figure.

## Phase 6: report

Run the `result-report` skill for the tables and figures. `export_touchstone` writes the
S-parameters for other tools.

## Phase 7: deviation tracing

When a key metric is outside the acceptance band, follow the em-verification checklist in this
order: geometry against the paper (render again), materials (εr, tan δ and its frequency), run end
(energy decay, timestep limit), mesh convergence, boundary distance, port model vs the paper's
feed, conductor model, finite ground and substrate, the paper itself (missing dimensions,
simulated vs measured values), and the formula audit (run Phase 1.5 now if it was skipped). Change
one thing at a time and rerun coarse first.

## Phase 8: optimization

Only after the reproduction is accepted or the deviation is explained.

- `parameter_sweep` runs one simulation per value of one or two parameters (cartesian). Estimate
  the total first: number of runs × single-run time from `estimate_run`. Tell the user and keep
  sweeps small (3 to 7 values per axis) with a quick end criterion.
- Compare sweep runs with `get_results`; present the trend, not only the best point.
- The app has an **Optimizer** (docs/OPTIMIZE.md) for goal-driven searches. It is not an MCP tool;
  propose goals and ranges and let the engineer start it in the app.

## Fairbeam cautions

- Simulations run on the user's own machine, one at a time. Never queue several runs to save
  time, never start a run the user has not been told the duration of, and cancel only runs you
  started (`cancel_run`).
- Coarse first: −40 dB end criterion and the automatic mesh for the first look; refine only what
  the comparison needs.
- Results are openEMS simulations, not measurements. Say so whenever you report a number, and
  say whether the paper's number is simulated or measured.
- A converged run is not a converged mesh. Before calling a reproduction successful, the engineer
  should run a mesh convergence study (app: Simulation › Mesh › Mesh convergence…, or
  `fairbeam converge <design>.design.json` in a terminal).
- Units are mm and GHz everywhere (7.1 MHz is 0.0071).

## Final reproduction report

State clearly: which results were reproduced, which deviate (by how much, and the most likely
cause), which paper values are doubtful, what the render-vs-figure comparison found, and which
checks (mesh convergence, boundary distance, end criterion) back the numbers.

## Who does what

| The agent does | The engineer decides |
|----------------|----------------------|
| Extracts every parameter, reads the paper's figures | Whether the parameters are physically plausible |
| Flags missing data and proposes assumptions | Which assumption to adopt |
| Writes the analytic estimate | Which model is appropriate |
| Builds and checks the parameterized design, renders it against the figures | Whether the geometry is the paper's antenna |
| Estimates run time, runs coarse then final simulations | Whether a long run or a sweep is worth the machine time |
| Compares paper, theory and simulation, grades the deviations | Whether a deviation is acceptable |
| Proposes root causes and fixes | The final physical judgment |
| Reads curve shapes from figures | Precise digitization when it matters |
| Proposes sweep ranges and optimizer goals | Goals, constraints, and starting the optimizer |
