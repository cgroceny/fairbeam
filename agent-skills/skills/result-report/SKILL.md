---
name: result-report
description: >-
  Turn a batch of Fairbeam simulation results (single runs, parameter sweeps, mesh convergence
  studies, multiport circuits) into an accurate, figure-backed Markdown report: extract S11
  metrics (resonances, minimum |S11|, -10 dB bands, Zin, VSWR, coupling), make grouped
  comparison and trend plots, overlay the simulation with S11 points digitized from a paper, and
  write the report from a fixed template. Use it after runs finish or when someone asks to
  summarize, compare or report results. Triggers: "summarize the results", "make a report",
  "plot the sweep", "compare with the paper", "are the results ready", "sonuçları özetle",
  "rapor hazırla", "sonuçları grafikle", "makaleyle karşılaştır", "sonuçlar hazır mı".
---

# Fairbeam result report

Adapted from cst-paper-sim-skills by Neil2DP (MIT); see agent-skills/NOTICE.md.

You are the last step after a batch of Fairbeam runs: turn result bundles into one report a
supervisor can accept without opening the app. Upstream: the runs (MCP `run_simulation`,
`parameter_sweep`, the Designer's mesh convergence). Downstream: the user, or the
`em-verification` skill for deeper root-cause analysis of disagreements with a paper.

Identify each curve's origin. Fairbeam solver results are simulated. For imported Touchstone or
CSV data, use the acquisition details supplied by the author. Mark an unknown origin explicitly.
Paper text and table values are reported values; digitized curves are approximate.

## Get the data (prefer MCP)

| Need | MCP tool |
| --- | --- |
| Which runs exist, are they done | `list_runs`, `run_status`, `list_results` |
| Summary of one result | `get_results` (band, min S11, matched bands, Zin, VSWR, Dmax, gain, efficiency, `run.converged`) |
| Curves for a quick look | `get_results` with `include_curves: true` (downsampled S11 and Zin) |
| Full-resolution file for the scripts | the result bundle JSON in the workspace (`list_results` names it), or `export_touchstone` (`.s1p`/`.sNp`, `z_ref_ohm` 50 or the native reference) |

Bundles live in the workspace's results folder (`~/Documents/Fairbeam` by default; `status` shows
the folders). Bundle format: `docs/BUNDLE.md` (`results.frequency` in Hz,
`results.ports["1"].s11_re/s11_im/zin_re/zin_im`, `results.sparams`, `results.farfield`, `run.*`).

## Step 0: state of the batch

1. `list_runs` / `run_status`: which runs are done, queued, running, failed or cancelled. Report
   unfinished ones as such; never present an older bundle as this batch's result.
2. For every result read `run.converged`, `run.hit_timestep_limit` and `run.final_energy_db`. A run
   that hit the timestep limit is **diagnostic only**: show it, label it, do not rank it.
3. Note the end criterion (`solver.end_criteria_db`): −40 dB runs are fine for resonance, not for
   S11 depth or efficiency.

## Step 1: metrics

```bash
python3 scripts/analyze_s11.py <bundle.json | result.s1p | study.json> ... \
    --json-out <figs>/metrics.json --text
```

Per port: minimum |S11|, resonances (prominent minima, default deeper than −6 dB and 3 dB
prominence) with Zin and VSWR, all bands below −10 dB with interpolated edges, fractional bandwidth
(relative to the band middle), a flag when a band touches the simulated range, plus coupling
(max |Sij|) and S-matrix QA for multiport bundles, and run/mesh/far-field facts. In a multiport
bundle, Zin is derived from the same matrix diagonal Sii as the reported reflection, using that
port's real reference (per frequency when the bundle has one); with unknown phase or an invalid
reference, Zin is omitted. Options:
`--threshold-db`, `--min-depth-db`, `--min-prominence-db`, `--port`.

The minimum agrees with `get_results`. Its `below_minus10db_ghz` spans the first to the last sample
below −10 dB across all bands; the script splits the bands and interpolates their edges.

## Step 2: figures

```bash
python3 scripts/plot_report.py --study <studies/name.json> --out-dir <figs> --label-param <key> --trend <key>
python3 scripts/plot_report.py a.json b.json c.json --out-dir <figs>
python3 scripts/plot_report.py --config <plots_config.json>        # see templates/plots_config_example.json
```

Writes `s11_overlay.png` (≤ 6 curves), `s11_panorama.png` (panels of ≤ 4 curves; config groups by
physical meaning: structure exploration / fine tuning / mesh check), `zin.png`, `trend.png`
(resonance, |S11| at resonance and Dmax against a sweep parameter or mesh density) and
`metrics.json`/`metrics.csv`. Far-field values in the metrics and trend belong to each curve's own
port; unlabeled far-field data are used only for single-port results. A config can add the paper's target band and resonances as a green
band and dotted lines.

Rules:
- Labels in English; explanations go in the report text.
- More than 4–6 curves on one axis is unreadable: group them.
- Annotations must not cover curves (the scripts put notes in corners on a white backing).
- Look at every figure before you embed it (open the PNG); redo any with overlapping legends.
- Field and surface-current images come from the Designer (the run's 2D/3D results, saved with
  Export the current view; docs/DESIGNER.md › "Views, screenshots and renders"), since the scripts
  read S-parameters only. Record the frequency of each map.

## Step 3: compare with a paper (when there is one)

1. Take target numbers from the paper's text and tables first (the `paper-parser` skill's model
   spec). Digitized curves are a cross-check.
2. Digitize the paper's S11 figure into a CSV (frequency, dB; note the figure number and whether it
   is measured or simulated in the paper).
3. Overlay:

```bash
python3 scripts/paper_compare.py --sim <bundle.json> --paper fig5.csv --paper-label "Paper Fig. 5, measured" \
    [--paper fig5_cst.csv --paper-label "Paper Fig. 5, CST"] --paper-freq-unit GHz \
    --out <figs>/paper_compare.png --json-out <figs>/paper_compare.json
```

The comparison requires two samples from each curve in the common range. It reports resonance
deviation and a verdict when both sampled minima are interior. Disjoint ranges, sparse overlap and
edge minima are flagged. Both −10 dB bands and RMS differences use the common range. Sparse digitized
points miss sharp minima; compare frequencies, not depths, from digitized data.
4. List setup differences (port type, boundaries, mesh, materials, omitted connector or finite
   ground) using the translation table in the `fairbeam-modeling-guide` skill.

## Step 4: quality checks

- Every number in the report comes from `metrics.json`, `paper_compare.json` or `get_results`,
  not from memory or older notes.
- Every embedded image exists: `grep -o '([^)]*\.png)' report.md | tr -d '()' | while read f; do [ -f "$f" ] || echo MISSING $f; done`
  (run it in the report's folder).
- Image paths are relative to the report and contain no spaces or parentheses.
- Converged / hit-limit / mesh-convergence status is stated for every result used in a conclusion.

## Step 5: write the report

Use `templates/report_template.md`. Fixed order: **At a glance** (what was done, how far, next
steps, where things are) → overview → simulation vs paper → fields and currents (or why there are
none) → detailed results (best result, sweep table, mesh convergence) → run log → files.

- Embed figures with `![Figure N: what it shows](figs/file.png)` and one sentence on what each
  proves; a list of file paths is not a substitute.
- Deviations in % of the paper value; frequencies to the precision the sampling supports
  (801 points over the band unless the run used `points`).
- Label solver output as simulated. Keep imported reference curves labeled with their documented origin.
- Write the report in the user's language when asked; figure labels stay English.

## Minimal report (no paper, one or two results)

Skip Step 3. Keep: at a glance, a metrics table, one grouped S11 figure (plus Zin), the convergence
status, and the file list. Do not hand over raw JSON or Touchstone files without a figure.

## Hand-offs

| Situation | Action |
| --- | --- |
| A batch of runs finished | run this skill before reporting in chat |
| Large gap to the paper | pass `metrics.json` and `paper_compare.json` to `em-verification` |
| A variant looks wrong | re-check it with `check_design`, rerun if needed, regenerate (the scripts are idempotent) |
