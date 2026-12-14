# Chapter 7: qualified coupled-stripline comparison scopes

This record identifies examples by number and page and reports our own parameters, equations and measured results. It contains no textbook text, figures, tables, solution steps or PDF excerpts. The qualified acquisitions used Fairbeam with bundled openEMS 0.37.0rc3 on Windows. The follow-up measurements identified as CUDA used Fairbeam's optional openEMS v0.37.0-beta1+gpu runtime. Acquisitions ran serially with four host threads. Raw records and immutable input manifests remain outside Git.

Only the two thin-PEC stripline measurements for Example 7.7, p. 355, are qualified here. They cover lossless complex S and relative phase, and constant-electric-conductivity complex S, relative phase and attenuation. Qualification requires agreement at the sampled frequencies with the frozen targets, both prescribed mesh changes and all independent controls. It does not establish an asymptotic convergence order or cover finite copper, a frequency-independent wideband loss tangent, fabricated launches, infinite directivity or arbitrary Designer measurements. The branch-line measurements for Example 7.5 remain diagnostic.

## Own geometry and references

Our centered, homogeneous coupled stripline uses epsilon_r=2.2, full ground separation b=3.2 mm, f0=3 GHz, real 50-ohm power-wave references and 201 frequencies from 1 to 5 GHz. Coupling c=0.1 sets Ze=Z0*sqrt((1+c)/(1-c)) and Zo=Z0*sqrt((1-c)/(1+c)). Our thin-strip conformal model gives width 2.593827725 mm and gap 0.980788279 mm. Length is c0/(4*f0*sqrt(epsilon_r))=16.843336163 mm. The four physical ports are left-A, right-A, right-B and left-B; the intended coupled port for input 1 is port 4.

The lossless reference connects the independent even/odd line networks. For the positive-loss scope, requested electric conductivity is kappa=0.018358725924885 S/m (nominal tan(delta)=0.05 at 3 GHz); native serialization is 0.01835873 S/m. The independent reference uses epsilon_complex=epsilon_r-j*kappa/(omega*epsilon_0), gamma=j*(omega/c0)*sqrt(epsilon_complex), and complex modal impedances scaled by sqrt(epsilon_r/epsilon_complex). Reflection and isolation are not forced to zero. This material has tan(delta)=0.15/0.05/0.03 at 1/3/5 GHz, rather than a frequency-flat loss tangent.

Four separately excited field columns form B*A^-1. Chosen internal reference planes at x=+/-L/2 delimit the length-L uniform section; the same strips continue beyond these planes to the sources at +/-L and PML boundaries at +/-2L. These are electrical section boundaries, not fabricated transitions. Three voltage planes and two closed current contours provide independent recurrence/contour checks. The current-staggering correction comes from the measured end-to-end uniform transfer, not from an inserted analytical propagation constant or an S-parameter fit. No determinant normalization or clipping of measured attenuation is applied.

## Sampled targets and mesh changes

The primary caps are 9 ns / -100 dB, with an independent 13.5 ns / -110 dB time control. Spatial cases share their prospective clock; the time-step control reduces its CFL factor from 0.5 to 0.35. Every accepted source completes its excitation and native energy stop before the cap.

| Material / mesh | Max complex S target error | Max relative output-phase target error (degrees) | Max attenuation target error |
|---|---:|---:|---:|
| Lossless / 6 | 0.003640036 | 0.008974347 | outside this scope |
| Lossless / 8 | 0.002278240 | 0.007900650 | outside this scope |
| Lossless / 10 | 0.001332921 | 0.008442042 | outside this scope |
| Constant kappa / 6 | 0.003506710 | 0.010916421 | 0.0483223% |
| Constant kappa / 8 | 0.002196972 | 0.010339800 | 0.0677532% |
| Constant kappa / 10 | 0.001283649 | 0.006026595 | 0.0857774% |

Attenuation target errors are small but nonmonotonic. The limits establish sampled agreement and successive changes, not monotonic error reduction or an inferred discretization order.

| Material / transition | Max complex S change | Max relative-phase change (degrees) | Max attenuation change |
|---|---:|---:|---:|
| Lossless / 6 to 8 | 0.001362120 | 0.001226626 | outside this scope |
| Lossless / 8 to 10 | 0.000945337 | 0.001015460 | outside this scope |
| Constant kappa / 6 to 8 | 0.001310792 | 0.005574674 | 0.0611978% |
| Constant kappa / 8 to 10 | 0.000914094 | 0.007996442 | 0.0602736% |

Frozen limits are 0.005 / 0.5 degrees for S/phase target error, 0.0025 / 0.2 degrees for each mesh change, and 0.001 / 0.1 degrees for each independent control. Positive-loss attenuation target / mesh / control limits are 1% / 0.5% / 0.2%. Both material scopes pass all these limits and their contour, recurrence, transfer, reciprocity, incident-rank and power checks.

## Independent controls

| Control at mesh 6 | Lossless S / phase change (degrees) | Constant-kappa S / phase change (degrees) | Constant-kappa attenuation change |
|---|---:|---:|---:|
| Outer boundary | 0.000003157 / 0.001492003 | 0.000004785 / 0.001680509 | 0.00923381% |
| Sidewall | 0.000001873 / 0.001314819 | 0.000002172 / 0.002637581 | 0.00345539% |
| Source guard | 0.000029917 / 0.020262436 | 0.000025706 / 0.014635931 | 0.0512012% |
| Time / energy | 0.000009561 / 0.005639918 | 0.000005593 / 0.001099287 | 0.0204767% |
| Time step | 0.000005158 / 0.000711323 | 0.000016184 / 0.005385115 | 0.0517544% |

At 3 GHz the fine lossless input-1 column magnitudes are 0.001332921 / 0.995043805 / 0.000135542 / 0.099471578, with 89.998727-degree relative output phase. The positive-loss column magnitudes are 0.023819997 / 0.957213581 / 0.002287704 / 0.095790139. Its measured modal/direction attenuation values span 2.329418842 to 2.329778618 Np/m, against 2.330752610 Np/m analytically.

## Reproduction and provenance

[PR #153](https://github.com/ismailakdag/fairbeam/pull/153) contains the two opt-in test modules, complete reproduction commands, runtime identities, own geometry/results plots and failed earlier acquisition scopes. Lossless fields were acquired on source `4ec3a7e8f5ad5c7bcc15cb7fba40b15150a667a5`; positive-loss fields on `c3991636f59479a34ed40dcaae33df4b063e99f0`. The current header-only follow-up `934b2365587edb8f91cf0e4938d7dfd5090ba25b` does not relabel those fields as new acquisitions. Each scope contains 32 complete native sources; independent audits replay all raw spectra and frozen input hashes without modifying reports or matrices.

This documentation record references those public source snapshots; it does not require the fixture to be merged into `main`. To reproduce from a separate checkout, fetch the contributor's branch and select its pinned header-only source. Use the openEMS-enabled Python environment documented in the PR. Fresh acquisitions record their own actual source identities; they are not the historical fields listed above.

```powershell
# From a Fairbeam Git checkout; choose an unused worktree directory.
git fetch https://github.com/cgroceny/fairbeam.git cem/300-coupled-stripline-fixture
git worktree add --detach C:/study/coupled-reference 934b2365587edb8f91cf0e4938d7dfd5090ba25b
cd C:/study/coupled-reference/python
python -m unittest tests.test_coupled_stripline_fixture -q
python -m tests.test_coupled_stripline_fixture --preflight --out C:/study/coupled-plan-fresh
python -m tests.test_coupled_stripline_fixture --preflight --loss-tangent 0.05 --out C:/study/coupled-kappa-plan-fresh
```

Use the full acquisition commands and fresh directories in PR #153 for both material cases. Run sources serially, preserve rejected records, and remeasure prospective throughput before admitting a case over the local wall-time budget. A successful command is not itself numerical qualification. The local full Python suite retains eight existing Windows symlink-privilege errors; PR CI passes. These checks are distinct from the numerical gates above.

## Example 7.5 — branch-line hybrid diagnostics

The corner-estimated board met the sampled magnitude and relative-phase limits on three grids. Example 7.5, p. 346, remains unqualified. The ordinary time control missed its energy threshold, and the matched-line feed comparison exceeded both limits. The [contributor's Windows CUDA report](https://github.com/ismailakdag/fairbeam/pull/462) describes a replay of 36 retained source records for ten S matrices. The raw records are outside Git.

Our PEC microstrip board has relative permittivity 3.38, substrate height 0.813 mm, 10 mm feeds and external 50-ohm port references. The reference is an ideal four-port network with quarter-wave 50-ohm and 35.355-ohm arms at 2.4 GHz. The comparison uses 201 frequencies from 1.2 to 3.6 GHz, the magnitudes of all S entries, and the relative output phase `arg(S21 × conj(S31))` for input 1. A circuit made from separately measured corners and lines set the horizontal and vertical lengths to 18.955846 and 21.241177 mm before the four-port board was run. [Arm estimate and source settings](https://github.com/ismailakdag/fairbeam/pull/455)

| Mesh | Cells, time step (ps) | Nominal magnitude / phase error (degrees) | Corner-estimated magnitude / phase error (degrees) |
|---|---:|---:|---:|
| n4 | 513,475, 0.316374 | 0.143409 / 25.760610 | 0.030847 / 4.766190 |
| n6 | 893,103, 0.242287 | 0.144032 / 25.846800 | 0.029537 / 4.873646 |
| n8 | 1,310,031, 0.152522 | 0.144083 / 25.862499 | 0.028295 / 4.879493 |

The contributor reports that all twelve sources on the corner-estimated board reached −80 dB before the 24 ns cap. The target limits are 0.05 in magnitude and 5 degrees in relative phase. The cells and time steps shown apply to that board. Its n4 step is smaller than the nominal board's 0.355036 ps step. Both designs share the same step at n6 and again at n8.

| Comparison on the corner-estimated board | Max complex S change | Max relative-phase change (degrees) |
|---|---:|---:|
| n4 to n6 | 0.00424150 | 0.429878 |
| n6 to n8 | 0.00203149 | 0.169089 |
| n6 outer boundary, 12 to 20 mm nominal padding | 0.00008646 | 0.008429 |
| n6 time step, 0.242287 to 0.173062 ps | 0.00001221 | 0.001867 |
| n6 delayed pair at −90 dB vs. ordinary baseline (24 ns cap) | 0.00000682 | 0.000967 |
| n6 matched-line shift, 5 mm extension at 0.173062 ps | 0.03704012 | 1.289133 |
| n6 relative two-line shift, same extension and step | 0.00219933 | 0.149937 |

The mesh limits are 0.005 in complex S and 0.5 degrees in relative phase. The control limits are 0.003 and 0.2 degrees. The last three rows are separate diagnostics.

**Time and source.** The [two source variants](https://github.com/ismailakdag/fairbeam/pull/460) shared a 32 ns cap and a −90 dB target. Their actual durations differed. All four ordinary sources ran for 132,075 updates (32.000013 ns) and stopped between −83.87 and −77.49 dB. Two derivative-Gaussian pulses 426 steps apart suppressed the late 4.8443 GHz component. All four delayed-pair runs reached −90 dB after 113,454 updates (27.488393 ns). The delayed source's incident-wave floor was 0.04243 against a minimum of 0.02. Comparing the two variants at their respective stops gives 0.00000487 in complex S and 0.000830 degrees in relative phase. This comparison changes both the waveform and the duration. The [fixture checks in PR #461](https://github.com/ismailakdag/fairbeam/pull/461) did not repeat the CUDA acquisitions.

**Feed extension.** The [feed comparison](https://github.com/ismailakdag/fairbeam/pull/457) uses two independently measured 20 and 30 mm lines and the 10 and 15 mm feeds, all at 0.173062 ps. The relative two-line shift retains the launches and tests only the added 5 mm. Absolute junction phase requires a separate launch measurement.

The [pinned study](https://github.com/ismailakdag/fairbeam/blob/f8bc875d368fe881d62e4f6aaad3494d57aead6a/python/tests/branchline_fixture.py#L476-L539) requires the ordinary time control and a matched-line feed shift at the primary step (0.242287 ps at n6). It explicitly rejects a delayed pair in place of an ordinary source. The reduced-step feed comparisons leave the primary-step check open. The tables alone cannot establish that every source passed the [native header and stopping checks](https://github.com/ismailakdag/fairbeam/blob/f8bc875d368fe881d62e4f6aaad3494d57aead6a/python/tests/branchline_fixture.py#L329-L342) or that all three grids met the reciprocity and maximum singular power limits.

### Check the branch-line plan and replay existing matrices

From the `python/` directory of [`f8bc875d`](https://github.com/ismailakdag/fairbeam/tree/f8bc875d368fe881d62e4f6aaad3494d57aead6a) with the bundled Windows runtime, this command writes the delayed-pair input and forecast without propagating fields.

```powershell
$plan = Join-Path $env:TEMP ("branchline-plan-" + [guid]::NewGuid())
python -m tests.test_branchline_fixture --preflight --mesh 6 --arm-design corner-estimate --late-notch --end-db -90 --cap-ns 32 --rate-mcps 65 --out $plan
```

The expected plan has 893,103 cells, a 0.242287 ps step and a 132,075-step ceiling. At the illustrative 65 million cells per second, the 35.12-minute forecast per source exceeds the [serial launcher's 30-minute limit](https://github.com/ismailakdag/fairbeam/blob/f8bc875d368fe881d62e4f6aaad3494d57aead6a/python/tests/test_branchline_fixture.py#L59-L129).

For an offline comparison, use an existing archive with one `matrix.npz` per directory named below. The plan alone contains no matrices. Verify the board, source, time step, line lengths and port order against the acquisition records before comparing. Save this as `branchline_replay.py` outside the checkout, put the pinned `python/` directory first on `PYTHONPATH`, and run `python branchline_replay.py C:/study/branchline` with your archive path. This reads the saved S matrices only. It cannot verify the underlying traces or certify the study.

```python
import sys
from pathlib import Path

import numpy as np
from tests import branchline_fixture as f

root = Path(sys.argv[1])

def load(name, ports=4):
    with np.load(root / name / "matrix.npz", allow_pickle=False) as data:
        np.testing.assert_array_equal(data["frequency_hz"], f.FREQUENCIES)
        s = data["s"]
    if s.shape != (len(f.FREQUENCIES), ports, ports) or not np.isfinite(s).all():
        raise ValueError(f"Invalid S matrix for {name}")
    return s

def difference(a, b):
    return np.max(abs(a - b)), np.max(abs(f.phase_delta(a, b)))

grids = [load(name) for name in ("n4", "n6", "n8")]
small_step = load("small-step")
ordinary, delayed = load("ordinary-time"), load("delayed-time")
extended = load("extended-feed")
short, long = load("line-20.0", 2), load("line-30.0", 2)

reference = f.reference()
for grid in grids:
    print("Target", np.max(abs(abs(grid) - abs(reference))),
          np.max(abs(f.phase_delta(grid, reference))))
for a, b in zip(grids, grids[1:]):
    print("Mesh", difference(a, b))
print("Boundary", difference(load("wide"), grids[1]))
print("Step", difference(small_step, grids[1]))
print("Source variants at their respective stops", difference(delayed, ordinary))
print("Delayed pair vs. baseline", difference(delayed, grids[1]))

eps_eff = f.analytic.microstrip_eps_eff(f.ER, f.H, f.geometry()["w50_mm"])
beta = 2 * np.pi * f.FREQUENCIES / f.C0 * np.sqrt(eps_eff)
cal = f.network.two_line_calibration(
    f.FREQUENCIES, short, long, short_length_m=0.020, long_length_m=0.030, beta_hint=beta,
)
matched = f.network.shift_reference_planes(extended, cal["gamma_per_m"], 0.005)
print("Matched feed", difference(matched, small_step))
shifted = f.network.shift_reference_planes_from_lines(
    extended, short, long, length_difference_m=0.010, beta_hint=beta,
    distances_m=0.005, line_ports=(1, 2, 2, 1),
)
print("Relative feed", difference(shifted, small_step))
```

## Excluded applications

Examples 7.1 and 7.6 are calculation-only for this study. Wilkinson ([7.2, PR #89](https://github.com/ismailakdag/fairbeam/pull/89)), one-/multi-aperture guide couplers ([7.3, PR #91](https://github.com/ismailakdag/fairbeam/pull/91) and [7.4, PR #133](https://github.com/ismailakdag/fairbeam/pull/133)), both branch-line boards ([7.5, nominal](https://github.com/ismailakdag/fairbeam/pull/151) and [corner-estimated](https://github.com/ismailakdag/fairbeam/pull/455)), multi-section coupled stripline ([7.8, PR #154](https://github.com/ismailakdag/fairbeam/pull/154)) and ring hybrid ([7.9, PR #155](https://github.com/ismailakdag/fairbeam/pull/155)) are excluded from the accepted scopes until their own target, mesh, native stopping and independent controls pass. Their fixture PRs retain failures, pending controls and deferred refinements.

For the Wilkinson divider, the fixed n6 model was run with eight external cells at each face and PML_8, preserving its inner mesh, source, 0.339860298 ps time step and 40 ns cap. The MUR-to-PML change was 0.010078 in complex S against a 0.003 control limit. Both the original and half-width 100 Ω resistor contacts reached the time cap. The maximum magnitude error was 0.170474 and 0.167404, respectively, against the frozen 0.05 target. The 20 ns replay of the PML records differs from the full record by 3.66e-7 in complex S.

In the original n6 layout, the wider output pad covers the entire return strip. A separate model sets the arm offset to 10.7405 mm, leaving 1.59 mm between the horizontal strip edge and the pad while preserving the prescribed 56.857166 mm arm path. With the same time step and 40 ns cap, the maximum magnitude error is 0.225523. These controls retain the original geometry's failed boundary and amplitude checks. The separated arm also leaves the target and convergence open. [Wilkinson fixture](https://github.com/ismailakdag/fairbeam/pull/89)

For the single-aperture guide coupler, all four sources reached the −80 dB device energy threshold on each of three grids for the fixed geometry. The n64, n96 and n128 meshes had 1,507,155, 5,071,839 and 11,230,095 cells, respectively. The maximum complex S changes were 0.007403 and 0.005930 against a 0.005 mesh limit. At n128 the maximum coupling and isolation magnitude errors were 0.013970 and 0.028164 against 0.010 and 0.005. The same-grid n48 CPU and CUDA capture agreed on all eight probe traces and both source arrays at stored precision. The Fairbeam uniform-TE10 probe reference reduced the archived n32 near/far change from 0.073836 to 0.000195. The fine-grid changes after this correction were 0.006456 and 0.005729, both above the 0.005 limit. A separate same-grid diagnostic halved the radius, from 4.147 to 2.074 mm. After rescaling by the leading cubic radius dependence, the coupling and isolation differences fell to 0.009504 and 0.014334. The isolation still exceeds its limit in this diagnostic. [Single-aperture fixture](https://github.com/ismailakdag/fairbeam/pull/91)

**Single-aperture passivity limit.** Consider the ideal symmetric PEC fixture from Example 7.3, p. 336, with one propagating TE10 mode per guide. In the transparent parity the tangential electric field vanishes on the shared wall, so its reflection is zero and its through coefficient `t_even` has unit magnitude. With power-normalized waves the other parity has `|r_odd| = 2 |S31|`. Its through coefficient obeys `|t_odd|² ≤ 1 − |r_odd|²` by passivity. Since `S41 = (t_even − t_odd) / 2`, the reverse triangle inequality gives the following bound.

```text
|S41| >= (1 - sqrt(1 - 4*|S31|**2)) / 2
```

At 9 GHz the fixture's leading-order reference gives `|S31| = 0.1` and `|S41| = 0`. The frozen tolerances require `|S31| ≥ 0.09` and `|S41| ≤ 0.005`. The smallest allowed coupling already gives an isolation magnitude floor of 0.008166695. The incompatibility occurs at 28 of the 201 sampled frequencies (8.80 to 9.34 GHz). It follows from the ideal parity assumptions and the fixed targets.

The archived n128 comparison reports 0.0920170 in coupling and 0.0161311 in isolation at 9 GHz. Using its measured parity blocks, including the finite even-parity reflection and cross-parity mixing, gives a 0.0077830 isolation floor for that acquisition. These values document the discrepancy. Example 7.3 stays outside the qualified scopes.

```powershell
# From python/ with the repository test environment configured.
python -c "import numpy as np; from tests import bethe_coupler_fixture as f; c,i=f.reference(); floor=(1-np.sqrt(1-4*np.maximum(0,abs(c)-f.LIMITS['coupled_target_abs'])**2))/2; bad=f.FREQUENCIES[floor>abs(i)+f.LIMITS['isolated_target_abs']]; print(floor[f.FREQUENCIES==f.F0].item(),len(bad),bad[0]/1e9,bad[-1]/1e9)"
```

For the four-aperture guide coupler, the same n48 geometry was acquired with Gaussian bandwidths of 2.0 GHz and 1.65 GHz. The four-column complex S difference was 0.000244. Both runs had about 25.65 dB minimum directivity in the predeclared analytical window. The unchanged n64 geometry had a maximum coupling error of 0.070443 and isolation error of 0.017748. The n48-to-n64 change was 0.019685 in complex S and 0.003761 for the complex isolation in that window, compared with 0.005 and 0.0001 limits. The four n128 sources all reached −80 dB after 126,399 updates with 11,230,095 cells and a 0.171852 ps time step. The n96-to-n128 changes were 0.004841 in complex S and 0.002287 in complex isolation in the analytical window. Applying the existing uniform-TE10 probe reference gives 0.002462 and 0.001955, respectively. At n128 the original maximum coupling and isolation errors were 0.061695 and 0.015717 against 0.010 and 0.005. The minimum directivity was 26.056 dB against the 39.5 dB lower bound. The earlier complex-S transition, the isolation change and the reference targets remain open. A same-grid n64 control retained one of the original two distinct apertures at a time. Two source directions per aperture reached −80 dB. The assembled cross-guide sum differed from the full four-aperture matrix by 0.025595 in complex S. In the sum the maximum isolation error fell from 0.017748 to 0.007796 and the maximum coupling error rose from 0.070443 to 0.075575. This measures the effect of combining finite apertures and leaves both reference limits open. [Four-aperture fixture](https://github.com/ismailakdag/fairbeam/pull/133)

For the nominal quarter-wave branch-line board, n6 and n8 each reached the −80 dB device energy threshold for all four excitations. Their grids contain 867,027 and 1,277,883 cells, and the time steps are 0.242287 ps and 0.152522 ps. The n5-to-n6 and n6-to-n8 complex S changes are 0.002576 and 0.002211. The respective relative-phase changes are 0.165310 and 0.195361 degrees. Both transitions pass the 0.005 and 0.5-degree limits. The n8 magnitude and relative-phase target errors are 0.144083 and 25.862499 degrees against 0.05 and 5 degrees. At n4 the same physical CPU and CUDA inputs give identical stored samples on all eight port traces.

At 2.4 GHz separately measured straight 50-ohm and 35.355-ohm arms give impedances of 49.9264 + j0.1164 ohms and 35.4504 + j0.1160 ohms, respectively. The eight-node network with measured arm propagation and four finite feed lines places the joint reflection/isolation minimum at 2.364 GHz. The n4 field model places it at 2.544 GHz. The independent straight-line data leave the measured shift and target error unexplained.

A separate n4 run measured three ports of one corner, preserving the nearby geometry and the original grid. Three excitations reached −80 dB. Connecting four measured corners with the independently measured lines moves the minimum to 2.532 GHz and reduces the magnitude difference from the full n4 model to 0.016910–0.026250 across two V/I planes and two current contours. The corresponding difference with ideal corner connections is 0.153423. The plane change is about 0.00917 in complex S against 0.003, and the apparent corner power reaches 1.0223 against 1.01. These controls identify a substantial junction contribution and leave the diagnostic and original target open. [Branch-line fixture](https://github.com/ismailakdag/fairbeam/pull/151)

In an independent circuit replay, the joint minimum at 2.532 GHz suggests multiplying both between-corner lengths by 2.532/2.4. Keeping the measured corner S matrices and line impedances fixed, that change moves the horizontal and vertical lengths from 18.7341 and 19.1106 mm to 19.7645 and 20.1617 mm. Across the four plane and contour combinations, the maximum magnitude error drops from 0.135068 to 0.049819, while the maximum relative phase error drops from 24.227 to 13.233 degrees against the 5-degree limit. This is a prediction for a varied board using the measured component model. The varied board has no field acquisition.

The 7.7 symmetry diagnostic retains the full vertical cross section and halves the transverse region on y=0. With a PEC at the electric mesh plane, the odd mode differs from the full n6 record by 0.00001035 in complex S and 0.002169% in modal impedance. The first even-mode model placed the two edge grid lines at y=0 and +0.127139 mm, producing differences of 0.009784 and 0.996178%. In the centered control, the first two lines sit at −0.127139 and +0.127139 mm, so the staggered PMC samples y=0. The complex S and impedance differences drop to 0.00009787 and 0.011270%. All six sources reached −100 dB. The single-grid comparison passes its predeclared reduction limits of 0.001 and 0.2%. [openEMS boundary placement](https://wiki.openems.de/index.php/FDTD_Boundary_Conditions.html)

Finite copper for 7.7 remains outside the qualified scopes. An early 1.102185 fs plan exceeded the native 0.733529 fs stability bound before propagation. A 1,479,345-cell volume pilot used 0.573136 fs and recorded 261,718 updates in 85.557 seconds. Its 0.15 ns window measures throughput and precedes the 1.242 ns source completion time.

The first odd-mode finite-volume source on that grid was interrupted at the last logged 9,639,799 updates, corresponding to 5.525 ns of the 9 ns plan. The last native energy sample is −63.00 dB against −100 dB. In the retained 12 voltage and eight current traces, extending the replay from 4.5 to 5.5 ns changes the respective spectra by 1.73e-5 and 1.76e-5 relative to their group peaks. The three remaining sources, full modal transfer, and energy stopping check remain open.

A single-source diagnostic reflects the measured column across the axial symmetry plane. Two real thin-line sources give voltage and current reflection discrepancies of 4.43e-7 and 3.39e-7. The finite-volume input preserves the reflected measurement coordinates. The two reconstructed odd-mode attenuation estimates at 3 GHz are 0.084259 and 0.082488 Np/m against 0.069957 Np/m from incremental inductance. Extending the replay from 4.5 to 5.5 ns changes the attenuation by as much as 0.003944 Np/m across the band. The comparison records the sampled loss discrepancy for this one source and one grid. [Wheeler incremental-inductance reference](https://doi.org/10.1109/JRPROC.1942.232015)

For the three-section stripline, all four sources on n8 and n10 reached −100 dB. The n6-to-n8 and n8-to-n10 changes in complex S were 0.005094 and 0.003111 against 0.0025. At n10 the complex S and relative-phase target errors were 0.123747 and 0.624597 degrees against 0.005 and 0.5 degrees. The four n6 sources in the 15 ns control reached −110 dB. That control changed complex S by 0.00001367 and relative phase by 0.007145 degrees against 0.001 and 0.1 degrees. At the shared n6 clock all 40 CPU and CUDA field probes agreed at stored precision. The allocated source arrays differed only where CPU samples were zero and CUDA samples were below the float32 normal range.

A separate n6 model extends the outer cross section through the two internal joins on the same mesh, clock and probes. The measured source reached −100 dB. A prior four-source symmetry test supplies the reconstruction. At 3 GHz the even and odd modal through phase errors change from −3.463 and −5.168 degrees to −0.01213 and −0.01218 degrees. The maximum complex error in the modal basis drops from 0.148180 to 0.002095. The result isolates a join contribution at n6. The original three-section geometry retains its target and mesh failures. [Three-section stripline fixture](https://github.com/ismailakdag/fairbeam/pull/154)

The ring hybrid's n6 four-source cohort reaches −100 dB. At 3 GHz its output magnitudes for input 1 are 0.707096 and 0.707074 and the magnitude of the relative phase is 179.998 degrees. Across the band the complex S and relative-phase target errors are 0.102543 and 3.759227 degrees. The n4-to-n6 complex S change is 0.026616 against 0.0025. The maximum magnitude-only target difference at n6 is 0.025536, above the 0.005 complex S target limit by itself. A fixed-clock n4 CPU and CUDA capture agrees at stored precision on every field probe.

The n4 reduced-step and enlarged-boundary controls each reach −100 dB. Their complex S changes are 0.00002672 and 0.00002943, and their relative-phase changes are 0.003433 and 0.002549 degrees. Doubling the azimuth grid changes S by 0.023472 and relative phase by 0.310397 degrees. Its four sources reach the 9 ns cap between −83.80 and −79.12 dB. The 18 ns control changes S by 0.00007484 and relative phase by 0.012721 degrees. Its four sources reach the cap between −103.96 and −103.39 dB against the requested −110 dB. The S/phase control limits are 0.001 and 0.1 degrees.

For the first n8 source, the 0.0147565 ps and 0.0103296 ps clocks reach the same 9 ns cap at 609,901 and 871,287 updates. Native energy drops to −75.65 and −77.48 dB before rising to −24.16 and −27.68 dB in the last emitted samples. The respective late-window peak-normalized terminal RMS values are at most 6.81e-5 and 3.47e-5 for voltage, and 4.57e-5 and 3.26e-5 for current. Truncating both records at 5.75 ns changes either voltage spectrum by at most 1.07e-4 and either current spectrum by at most 8.82e-5 of its largest amplitude. At 3 GHz the reduced clock scales both raw spectra by 1.41996 with a common 0.00238-degree phase shift. Removing the fitted common scalar at each frequency leaves cross-clock residuals of 4.56e-6 for voltage and 1.68e-6 for current. The original owned readout stops after the field cap and retains all raw records. The reduced-clock readout closes normally. The fine ring energy and full-matrix checks remain open.

Two 49,815-cell isolated straight radial feed sectors reach −100 dB from the inward and outward source locations. Across two current contours and two plane pairs, their 3 GHz phase constant differs from the homogeneous TEM reference by 3.370%–6.653%. The sector has radial PML, azimuthal PMC, vertical PEC and the original n4 step. This is a separate feed diagnostic from the four-column ring result. [Ring hybrid fixture](https://github.com/ismailakdag/fairbeam/pull/155)

At a common 0.020132063 ps step, successive bisections of the interior azimuthal intervals change the isolated feed from 49,815 to 90,405 and 171,585 cells. The two intervals at each end of the azimuthal grid, the radial and vertical lines, the conductor, and the probe geometry are preserved. All six sources reach −100 dB. The finest inward source takes 226,279 steps and the other five sources take 154,532 steps. Across the three grids the 3 GHz phase-constant differences are 3.370%–6.653%, 1.817%–2.015%, and 1.036%–1.139%. The final refinement changes the result by up to 0.979 percentage point at the same contour and plane pair. At the nearest voltage plane the normalized departure from the uniform TEM recurrence falls from 0.001108 to 0.000449 and then 0.000147. This is a feed measurement. The full ring has separate target, mesh, and stopping results.

## Fine-grid reproduction

Run the test modules from the `python/` directory of the fixture source, using the [Fairbeam CUDA environment](../GPU.md#windows-with-an-nvidia-gpu-cuda) for the CUDA rows. The original fixture PRs supply the CPU plans, test commands and independent controls.

| Follow-up | Fixture source | Changed acquisition setting |
|---|---|---|
| 7.3 | [Single-aperture fixture source](https://github.com/ismailakdag/fairbeam/pull/91) | Admit n64, n96 and n128 at the same source, planes and 60 ns cap. The separate radius control uses 2.074 mm at n128. |
| 7.4 | [Four-aperture fixture source](https://github.com/ismailakdag/fairbeam/tree/e00e5b3604c9438fa8dadb192224037e930bd802) | Admit n64, n96 and n128 at 1.65 GHz Gaussian bandwidth. The separate n48 bandwidth control uses 2.0 GHz. |
| 7.5 | [Branch-line fixture source](https://github.com/ismailakdag/fairbeam/tree/015154e88bde5f59b74a785997021a49b750c617) | Run the planned n6 and n8 hybrid inputs at 24 ns and CFL factor 0.7. |
| 7.7 | [Coupled-stripline fixture source](https://github.com/ismailakdag/fairbeam/tree/934b2365587edb8f91cf0e4938d7dfd5090ba25b) | Fold the n6 transverse grid at y=0. For the even mode use the same first positive grid line and its mirror as the two edge lines. |
| 7.8 | [Three-section fixture source](https://github.com/ismailakdag/fairbeam/tree/903a489022b20fd63195d7bdcde8135ae9e81735) | Use the planned n8 and n10 meshes. For the n6 time control keep its clock and set the cap to 15 ns with a −110 dB stop. |
| 7.9 | [Ring fixture source](https://github.com/ismailakdag/fairbeam/tree/f0016d68311c7e435d20fc09eff8cf9d10e3e0fe) | Use the original n6 and n8 cylindrical inputs with a 9 ns cap. The n4 controls keep the declared separate boundary, angle, time and clock settings. Repeat the first n8 source at CFL factors 0.50 and 0.35. |

To repeat one fine four-aperture matrix, save the following as `four_aperture_n128.py` outside the checkout. Put the pinned fixture's `python/` directory first on `PYTHONPATH`. The program saves each native port waveform and writes the lowest directivity over the fixture's predeclared window.

```python
from pathlib import Path
from unittest.mock import patch

import numpy as np
from tests import multihole_coupler_fixture as fixture

root = Path('C:/study/four-aperture-n128')
root.mkdir(parents=True, exist_ok=False)
voltage, current = [], []
with patch.object(fixture, 'MESHES', fixture.MESHES + (128,)):
    for active_port in range(1, 5):
        sim, _ = fixture.build(128, active_port)
        bandwidth = 1.65e9
        sim.fdtd.SetGaussExcite(fixture.F0, bandwidth)
        sim.excitation = dict(type="gaussian", f0=fixture.F0, fc=bandwidth,
                              f_min=fixture.F0 - bandwidth, f_max=fixture.F0 + bandwidth,
                              dc_free=False)
        raw = root / f'port{active_port}'
        sim.run(str(raw), engine='gpu', threads=4, echo=True, dump_statistics=True)
        for measurement in sim._port_objs:
            measurement.CalcPort(str(raw), fixture.FREQUENCIES)
        voltage.append([measurement.uf_tot for measurement in sim._port_objs])
        current.append([measurement.if_tot for measurement in sim._port_objs])

s, wave_quality = fixture.waves_to_s(np.asarray(voltage), np.asarray(current))
c, i = fixture.reference()
directivity, _ = fixture.directivity(s[:, 3, 0], s[:, 2, 0])
print(wave_quality)
print('Coupling error', np.max(abs(abs(s[:, 3, 0]) - abs(c))))
print('Isolation error', np.max(abs(abs(s[:, 2, 0]) - abs(i))))
print('Minimum window directivity', np.min(directivity[fixture.directivity_window()]))
np.savez_compressed(root / 'matrix.npz', frequency_hz=fixture.FREQUENCIES, s=s)
```

The source and native energy receipts remain distinct from the numerical comparison. Check each port's stored timestep and native stop before replaying its mesh transition. The comparison computes diagnostic errors against the existing fixture thresholds.

To repeat the paired n8 ring source on the same CUDA environment, run the following from the pinned ring fixture's `python/` directory. Use `C:/study/ring-n8-pair` as a fresh output directory. Both controls use the fixture's native conductor and stability limits.

```python
from pathlib import Path

from tests import ring_hybrid_fixture as fixture

root = Path('C:/study/ring-n8-pair')
root.mkdir(parents=True, exist_ok=False)
for control in ('ordinary', 'dt'):
    case = root / control
    case.mkdir()
    sim, model = fixture.build(8, 1, control=control)
    sim.fdtd.Write2XML(str(case / 'input.xml'))
    operator, _ = fixture.build(8, 1, control=control)
    operator.fdtd.SetTimeStep(0.)
    operator.fdtd.Write2XML(str(case / 'operator-input.xml'))
    setup = operator.run(str(case / 'operator'), threads=4, exact=False, setup_only=True)
    assert setup['grid'] == model['reported_grid_lines']
    assert setup['energy_trace'] == [] and 'timesteps' not in setup
    assert fixture.conductor_usage(operator) == [True] * 5
    assert 0 < model['declared_dt_s'] <= fixture.NATIVE_STEP_RATIO_MAX * setup['timestep_s']
    sim.run(str(case / 'raw'), engine='gpu', threads=4, echo=True, dump_statistics=True)
    print(control, model['declared_dt_s'], sim.run_stats)
```
