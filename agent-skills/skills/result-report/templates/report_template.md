# <Task name>: simulation results

> **Date:** YYYY-MM-DD | **Tool:** Fairbeam <version>, openEMS FDTD (<cpu/gpu>)
> **Scope:** <N results: designs, sweep axes, mesh densities>
> **Data:** result bundles `<result names>` (from `get_results` / `list_results`); metrics extracted by
> `scripts/analyze_s11.py`, figures by `scripts/plot_report.py` and `scripts/paper_compare.py`
> (kept in `<figs folder>` so they can be regenerated).
> **Sources:** <identify solver results and imported curves, giving their origin when known>.
> Cite the paper's text, table or figure for each reference and flag digitized curves.

---

## At a glance

| Item | Content |
| --- | --- |
| What was done | <one sentence: designs simulated, sweeps, convergence> |
| How far it got | <done / partial / not done, quantified: resonance within x %, band y of z> |
| Next steps | <1-3 concrete actions> |
| Where things are | `<workspace path>`: designs `<ids>`, results `<bundle files>`, figures `<folder>` |

**Status per result:** `converged` (energy reached the end criterion), `hit-timestep-limit`
(diagnostic only, not used for ranking), `not-run`, `mesh-converged at N cells/λ` or
`mesh convergence not checked`.

**One-line conclusion:** <the single most important finding>

---

## 1. Overview

| Task | Paper target | Best simulated | Gap | Status |
| --- | --- | --- | --- | --- |
| <task> | <resonance / -10 dB band> | <result: values> | <what is missing> | <status labels> |

## 2. Simulation vs paper

Figure 1: <what it shows; which paper figure; measured or simulated in the paper>

![Figure 1: simulated S11 against the paper](<figs>/paper_compare.png)

| Quantity | Paper | Fairbeam | Deviation | Verdict |
| --- | --- | --- | --- | --- |
| Resonance | <f> GHz | <f'> GHz | <±x.x %> | match / close / gap |
| -10 dB band | <a-b GHz (x %)> | <a'-b' GHz (y %)> | — | |
| Min S11 | <dB> | <dB> | — | |
| Zin at resonance | <if given> | <R + jX Ω> | — | |
| Dmax / gain / efficiency | <paper> | <dBi, %> | — | |

Verdict scale for frequencies: < 1 % match, 1-10 % close, > 10 % gap (structural difference).
S11 depth is sensitive to mesh, feed and end criterion; do not judge a model by depth alone.

**Setup differences** (from the fairbeam-modeling-guide translation table):

| Aspect | Paper (CST/HFSS/measurement) | Fairbeam |
| --- | --- | --- |
| Solver | <e.g. CST time domain> | openEMS FDTD |
| Port | <waveguide port on microstrip> | <lumped port at strip end, 50 Ω> |
| Boundaries | <open add space> | <PML_8, λ/4 at f_min padding> |
| Mesh | <LPW> | <cells/λ, local regions> |
| Materials | <εr, tan δ @ f> | <εr, tan δ @ f0, metal PEC or σ> |
| Omitted details | <connector, finite ground, ...> | |

**Reading:** <which agreements support which modeling choices; ranked suspects for the gaps>

## 3. Fields and currents (if monitors were set)

Figure 2: surface current at <f0> GHz: <where the current concentrates, what that shows>

![Figure 2: surface current](<figs>/current_f0.png)

Figure 3: |E| on the plane <z = h + 1 mm> at <f0> GHz: <mode, hot spots>

![Figure 3: field plane](<figs>/field_plane_f0.png)

If no field monitors were set, say so and why (for example: kept the runs short). Do not skip the
section silently.

## 4. Detailed results

### 4.1 Best result: <name>

![Figure 4: best result](<figs>/s11_overlay.png)

<2-4 lines: numbers and the key comparison>

### 4.2 Sweep / variants

![Figure 5: grouped comparison](<figs>/s11_panorama.png)

| Result | Parameters | Min S11 (dB @ GHz) | -10 dB band (GHz) | FBW | Zin at min (Ω) | Dmax (dBi) | Converged |
| --- | --- | --- | --- | --- | --- | --- | --- |
| <name> | <k=v> | | | | | | |

### 4.3 Mesh convergence

![Figure 6: trend against density](<figs>/trend.png)

| cells/λ | Resonance (GHz) | Change | Min S11 (dB) | Dmax (dBi) | Cells | Solver time |
| --- | --- | --- | --- | --- | --- | --- |

Verdict: <converged at N cells/λ (resonance < 0.5 %, S11 < 1 dB, Dmax < 0.2 dB) / not converged:
which quantity still moves>

### 4.4 Conclusions

1. <physical conclusion with its evidence>

### 4.5 Remaining gap to the paper

<what is not reached, ranked causes, next candidate changes>

## 5. Run log

| Time | Event |
| --- | --- |
| HH:MM | <design created / run queued / finished / cancelled> |

Problems: <runs that hit the timestep limit, check warnings left in place, anything restarted>

## 6. Files

| File | Content |
| --- | --- |
| `<figs>/` | figures and `metrics.json` / `metrics.csv` |
| `<results>/<name>.json` | Fairbeam result bundles |
| `<results>/<name>.s1p` | Touchstone exports (`export_touchstone`) |
| `<paper>/*.csv` | digitized paper curves (source figure, digitizing method) |
