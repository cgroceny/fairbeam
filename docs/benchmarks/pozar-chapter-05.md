# Chapter 5: qualified transmission-line comparison scopes

This record identifies examples by number and page and reports our own models, equations and measured results. No textbook text, figures, tables, solution steps or PDF excerpts are included. The ideal TEM acquisitions used Fairbeam 0.7.2 and bundled openEMS 0.37.0rc3 on Windows on October 8, 2026 (UTC). The planar line used the managed CUDA runtime described below. The compact and loaded matching fixtures added on December 18, 2026 used Fairbeam-managed openEMS v0.37.0-beta1+gpu on Windows. Source snapshots, frozen native inputs and raw records remain outside Git.

Acceptance requires the declared independent target, both consecutive mesh-change limits, an independent boundary control, complete excitation and a confirmed native energy stop before the timestep limit. Uniform-line controls, reciprocity, power balance and independent probe contours must also pass. Tapers additionally require two successive profile refinements. These are sampled numerical-agreement scopes, not proof of asymptotic error order, arbitrary geometry, PCB performance or complete textbook designs.

## Accepted scopes

| Example / page | Our physical model and qualified quantity | Final result | Reproduction source |
|---|---|---|---|
| 5.1 / 231 | Compact ideal series-C L match, with one Yee edge per element, PEC return and PML exterior; 400–600 MHz complex input Z, reflection and accepted/load power | At 500 MHz, 100.073281 + j0.026701 Ω. Fine n3 maximum Z error 0.113858%, S11 error 0.000589145. Both mesh pairs, equal-clock enclosure and half-size control pass | [PR #475](https://github.com/ismailakdag/fairbeam/pull/475) |
| 5.2 / 235 | Straight 50 Ω microstrip calibration from the shunt-stub fixture | At 2 GHz, 50.078542 − j0.018191 Ω. Max complex Z error 0.436299% over 1–3 GHz | [PR #61](https://github.com/ismailakdag/fairbeam/pull/61) and [planar replay](#planar-microstrip-line-calibration) |
| 5.2 / 235 | Loaded shorted microstrip tee at the fixed 2 GHz design frequency, with 50 Ω reference and an ideal external series RC | Nominal n10 50.797695 + j0.038555 Ω, worst return loss 41.720665 dB. Expanded n10 50.788582 + j0.024266 Ω. Both point mesh pairs and equal-clock enclosure pass | [PR #477](https://github.com/ismailakdag/fairbeam/pull/477) |
| 5.3 / 238 | Air PEC/PMC TEM series open stub, ideal PMC open end, 50 Ω reference; two-port S and input Z with an explicitly ideal external 100 Ω / 6.366197724 nH termination | At 2 GHz, 50.514608+0.496278j Ω vs 50 Ω; max full-band complex Z error 3.192119% | [PR #62](https://github.com/ismailakdag/fairbeam/pull/62) |
| 5.5 / 249 | Air PEC/PMC TEM quarter-wave transformer, 50 Ω to 10 Ω, 3 GHz center; S, terminated Z and SWR≤1.5 bandwidth | At 3 GHz, 49.997618-0.412254j Ω vs 50 Ω; fractional bandwidth 29.223007% | [PR #64](https://github.com/ismailakdag/fairbeam/pull/64) |
| 5.6 / 255 | N=1–5 binomial profiles, 100 Ω to 50 Ω, 10 GHz center; fixed-width positive-scalar-dielectric PEC/PMC TEM realization, exact piecewise-line reference | All five orders meet target, mesh and boundary gates; N3 fractional bandwidth 69.807010% | [PR #65](https://github.com/ismailakdag/fairbeam/pull/65) |
| 5.7 / 259 | N=1–4 Chebyshev profiles, 50 Ω to 100 Ω, 10 GHz center, nominal Γm=0.05; same ideal scalar TEM realization | Numerical agreement passes for all four orders; N3 outer fractional bandwidth 100.037420%; strict Γ≤0.05 compliance is excluded | [PR #67](https://github.com/ismailakdag/fairbeam/pull/67) |
| 5.8 / 265 | Exponential, triangular and Klopfenstein 100 Ω to 50 Ω transitions in normalized travel time; own τ=0.1 ns and scalar TEM geometry | All three profiles meet exact-slice and continuous-line targets, two mesh pairs, two profile pairs and independent boundary gates; strict Klopfenstein Γ≤0.02 is excluded | [PR #68](https://github.com/ismailakdag/fairbeam/pull/68) |

Series-stub dimensions are h=0.2 mm, W=1.506921254 mm, feed length 69.457897938 mm and open-stub length 15.344677580 mm. Its sampled band is 1–3 GHz (101 points). The physical fixture does not contain a packaged R/L component. Limits are complex S/Γ error 0.03, relative complex Z error 5%, successive S/Γ mesh changes 0.01 and boundary changes 0.005. Measured S changes are 0.002049702 and 0.000726517; boundary change is 0.000210307. Both through and stub controls pass. Sixteen source-complete -90 dB columns used n=4/6/8 and a separate n6 enclosure.

The quarter-wave transformer uses fixed W=3.767303135 mm and plate heights 0.5/0.223606798/0.1 mm to set its three impedances. Physical height-step fringing remains. Both uniform controls and the transformer pass the frozen gates over 1.5–4.5 GHz. Its successive complex S changes are 0.002314179 and 0.001660887, and boundary change is 0.000185562. Twenty-four columns completed their source and -90 dB stops. The exact-line SWR≤1.5 bandwidth is 29.315922%; finite-grid measurements remain distinct.

## Planar microstrip line calibration

Example 5.2 supplies a separate uniform-line control. Our strip is 0.478999440 mm
wide over a 0.5 mm substrate with relative permittivity 9.9. We compare the
de-embedded input impedance to 50 Ω and S11 to zero at 101 points from 1 to 3 GHz.
Two independent voltage and current contours calibrate the propagation constant
and line impedance before moving the measurements to the common reference plane.
The quasi-TEM propagation target is β = 2πf√εeff/c using the fixture's independent
closed-form effective permittivity. The fine mesh gives a maximum β error of
0.272215% and a maximum calibrated characteristic impedance error of 0.304762%.

| Enclosure and mesh | Native cells | Time step / fs | Steps at natural −90 dB stop | Max Z target error / % | Max complex S11 target error |
|---|---:|---:|---:|---:|---:|
| Nominal n4 | 189,865 | 86.254849218 | 241,776 | 1.085505 | 0.005452125 |
| Nominal n6 | 378,812 | 60.679341528 | 350,746 | 0.448524 | 0.002242200 |
| Nominal n8 | 580,041 | 43.127424609 | 483,552 | 0.436299 | 0.002178774 |
| Nominal n6, matched smaller step | 378,812 | 57.503235557 | 370,116 | 0.458151 | 0.002290167 |
| Expanded n6 | 639,027 | 57.503235557 | 385,020 | 0.433533 | 0.002170181 |

| Independent comparison | Max relative complex ΔZ / % | Max complex ΔS11 |
|---|---:|---:|
| n4 → n6 | 0.952844 | 0.004784920 |
| n6 → n8 | 0.233871 | 0.001167610 |
| Nominal n6, native → smaller time step | 0.040852 | 0.000203897 |
| Nominal → expanded n6, equal time step | 0.437800 | 0.002192111 |

The target limits are 3% for relative complex Z and 0.02 for complex S11. The two
mesh pairs use 1% and 0.01, respectively. The time step and boundary pairs use
0.5% and 0.005. All five acquisitions completed the source and the managed
openEMS 0.37.0rc3 CUDA energy stop before their timestep cap, using four host
threads. The expanded enclosure changes the automatic time step. The matched
nominal repeat changes only the time step and isolates the boundary effect.

To reproduce from the linked fixture revision (ccd1749e), configure the
[managed Windows CUDA environment](../GPU.md#windows-with-an-nvidia-gpu-cuda).
Save the following as a Python script outside the checkout, set
`PYTHONPATH` to the checkout's `python/` directory, and run it with the
Fairbeam Python environment and a fresh output directory argument. Run when
the native solver slot is free. The console identifies the CUDA backend.
The output directory contains the native statistics and raw probes.

```powershell
$env:PYTHONPATH = (Resolve-Path python).Path
& C:/opt/openEMS-gpu/venv/Scripts/python.exe C:/Temp/replay_planar_line.py C:/Temp/pozar-c5-planar
```

```python
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np

from tests import shunt_stub_fixture as f
from tests.test_shunt_stub import calibration, measurement

root = Path(sys.argv[1]).resolve()
root.mkdir(parents=True, exist_ok=False)
native_run, fixture_build = f.Simulation.run, f.build
rows = {}
for name, n, expanded in [
    ("n4", 4, False), ("n6", 6, False), ("n8", 8, False),
    ("expanded", 6, True), ("matched", 6, False),
]:
    def run_cuda(sim, *args, **kwargs):
        return native_run(sim, *args, **dict(kwargs, engine="gpu", dump_statistics=True))

    def build(*args, **kwargs):
        sim, port = fixture_build(*args, **kwargs)
        if name == "matched":
            sim.fdtd.SetTimeStep(rows["expanded"][2])
        return sim, port

    out = root / name
    with patch.object(f, "BASE_STEPS", 278246), patch.object(f, "build", build), \
            patch.object(f.Simulation, "run", run_cuda):
        report = f.acquire(out, n, "uniform", expanded)
    run = report["run"]
    stats = np.loadtxt(out / "raw/openEMS_stats.txt", comments="%")
    stop = run.get("final_energy_db", run.get("final_energy_bound_db"))
    assert run["engine"] == "gpu" and run["threads"] == 4
    assert run["converged"] and not run["hit_timestep_limit"] and stop <= f.END_DB
    assert run["excitation_timesteps"] < stats[2] < report["max_steps"]
    with np.load(out / "data.npz", allow_pickle=False) as data:
        np.testing.assert_array_equal(data["f"], f.FREQUENCIES)
        gamma, zc, cal = calibration(data, n)
        z, s11, target = measurement(data, n, "uniform", gamma, zc)
    limits = dict(f.LIMITS, z_plane_spread_rel=f.LIMITS["calibration_spread_rel"])
    assert all(value <= limits[key] for key, value in (cal | target).items())
    rows[name] = z, s11, stats[1]
    print(name, stats[:3], z[len(z) // 2], target)

assert rows["matched"][2] == rows["expanded"][2]
for a, b, limit in [
    ("n4", "n6", "mesh"), ("n6", "n8", "mesh"),
    ("n6", "matched", "boundary"), ("matched", "expanded", "boundary"),
]:
    dz = np.max(abs(rows[b][0] - rows[a][0])) / f.Z0
    ds = np.max(abs(rows[b][1] - rows[a][1]))
    assert dz <= f.LIMITS[f"z_{limit}_rel"] and ds <= f.LIMITS[f"gamma_{limit}_abs"]
    print(a, b, dz, ds)
```

## Compact impedance matching and the design-frequency shorted tee

The compact fixture for 5.1 uses the existing circuit reference with one Yee edge for
each ideal element. Three surrounding-field resolutions retain the same 0.04 mm
element length. The n1/n2/n3 PML cases, expanded n3 enclosure and 0.02 mm half-size
control all reach the native −90 dB energy stop after complete excitation. The
five maximum complex input Z errors are 0.110923%, 0.113552%, 0.113858%, 0.113739%
and 0.055465%. The n3, expanded n3 and half-size maximum complex S11 errors are
0.000589145, 0.000588532 and 0.000285634.

| 5.1 independent comparison | Max relative complex ΔZ / % | Max complex ΔS11 |
| --- | ---: | ---: |
| n1 → n2 | 0.028530 | 0.000141092 |
| n2 → n3 | 0.010689 | 0.000052868 |
| n3 → expanded n3, equal 22.512884 fs step | 0.000493 | 0.000002439 |
| n1 → half-size n1 | 0.055745 | 0.000288409 |

The target, both mesh, equal-clock boundary, half-size and power criteria pass.
The linked [single-edge fixture](https://github.com/ismailakdag/fairbeam/pull/475)
records the intermittent fused CUDA update observed in two exact-input half-size
attempts and the numerically identical successful replay with
\`OPENEMS_CUDA_FUSED_STEP=0\`. The runtime observation is tracked in
[issue #476](https://github.com/ismailakdag/fairbeam/issues/476).

For the independently specified 2 GHz matching point in 5.2, the through and
shorted-tee geometries use the same transverse strip-edge rule and independent
two-port excitation columns. The load is the fixture's ideal external series RC.
All 16 nominal n6/n8/n10 and expanded n10 field columns complete the sources
and natural −90 dB stops.

| 5.2 mesh and enclosure | Max point relative complex Z error / % | Worst point return loss / dB |
| --- | ---: | ---: |
| Nominal n6 | 1.728344 | 41.342679 |
| Nominal n8 | 1.717958 | 41.393331 |
| Nominal n10 | 1.654113 | 41.720665 |
| Expanded n10 | 1.640776 | 41.790482 |

| Independent 2 GHz comparison | Max relative complex ΔZ / % | Max complex ΔS11 |
| --- | ---: | ---: |
| n6 → n8 | 0.259090 | 0.001273612 |
| n8 → n10 | 0.210611 | 0.001036259 |
| Nominal → expanded n10, equal 45.355910 fs step | 0.037820 | 0.000186069 |

These point checks use the declared 3%/0.02 target, 1%/0.01 mesh and 0.5%/0.005
enclosure limits. The full-band calibration and measurement quality checks pass.
The 2 GHz loaded matching scope meets its criteria. The adjacent
1–3 GHz broadband target retains its separate failed status below.
See the [two-port shunt-tee fixture](https://github.com/ismailakdag/fairbeam/pull/477).

## Multisection lines: exact spectra and design limits

Our multisection fixtures use fixed H=0.75 mm, W=2.825477351 mm and positive scalar epsilon_r=(100/Z)² to set each impedance. Each quarter-wave section has its own declared physical length. Binomial results use N=1–5; Chebyshev results use N=1–4. Both cover f/f0=1/3..5/3, with analytic band edges and ripple extrema included explicitly. Each order has its own uniform endpoint controls and both independent excitation columns at n=8/12/16 plus an expanded n12 enclosure. Respectively 120 and 96 native columns completed their sources and exact -90 dB stops.

| Design | Measured fractional bandwidth / % | Fine max complex S error | Fine max relative complex Z error / % | Sampled Chebyshev peak and strict Γ≤0.05 status |
|---|---:|---:|---:|---|
| Binomial N1 | 18.090550 | 0.000070141 | 0.004519 | — |
| Binomial N2 | 49.119549 | 0.000108084 | 0.005050 | — |
| Binomial N3 | 69.807010 | 0.000173881 | 0.006729 | — |
| Binomial N4 | 84.083344 | 0.000226661 | 0.007221 | — |
| Binomial N5 | 94.585045 | 0.000279004 | 0.008114 | — |
| Chebyshev N1 | 18.089913 | 0.000070141 | 0.006828 | 0.050001492; strict flag False |
| Chebyshev N2 | 66.382524 | 0.000105468 | 0.005734 | 0.050003966; strict flag False |
| Chebyshev N3 | 100.037420 | 0.000169073 | 0.005438 | 0.050003439; strict flag False |
| Chebyshev N4 | 121.400210 | 0.000230338 | 0.005241 | 0.050018971; strict flag False |

The reference is the exact cascade of the declared lines, independently checked with the network API; approximate small-reflection synthesis is recorded separately. For N3 binomial, exact and approximate bandwidths are 69.808882% and 70.295359%; for N3 Chebyshev, 100.037948% and 100.606025%. Matching exact-line spectra does not certify the strict ripple specification. All four fine Chebyshev strict-limit flags are false, including the small measured overshoots shown above. Outer Chebyshev band edges do not certify its entire interior passband.

## Tapers: spatial mesh and profile slicing are separate

Our profile coordinate u is normalized travel time, not physical distance. A midpoint impedance Zi is represented by a scalar dielectric slice of length c·τ·Zi/(100·M), so each slice has delay τ/M. The plate geometry is H=0.75 mm, W=2.825477351 mm. Electrical length θ=2πfτ spans 0.5..4π on 412 declared frequencies. This mapping is explicit and is not a constant-dielectric PCB realization.

Exact cascades are compared with an independently integrated continuous nonuniform line and with small-reflection approximations. RK4 step doubling from 2048 to 4096 changes complex S by less than 1.4e-10; a closed exponential-line solution and independent nodal network calculations check the references. For Klopfenstein, Γ0=ln(1/2)/2 and A=acosh(abs(Γ0)/0.02)=3.544676496; the 98.019867331 Ω and 51.010067001 Ω endpoint steps are retained. No length, impedance or frequency is fitted to the measured output.

| Profile | Fine max S error vs physical slices | Fine max S error vs continuous line | Fine max Z error vs continuous line / % | Sampled peak for θ≥A |
|---|---:|---:|---:|---:|
| Exponential | 0.000301456 | 0.000316275 | 0.016115 | 0.075039638 |
| Triangular | 0.000354159 | 0.000374657 | 0.005883 | 0.108400711 |
| Klopfenstein | 0.000351164 | 0.000366104 | 0.013063 | 0.021722829 |

| Profile | ΔS n8→n12 | ΔS n12→n16 | Boundary ΔS | Profile ΔS 64→128 | Profile ΔS 128→256 |
|---|---:|---:|---:|---:|---:|
| Exponential | 0.000507041 | 0.000240789 | 0.000020499 | 0.000221801 | 0.000137173 |
| Triangular | 0.000388431 | 0.000255632 | 0.000025250 | 0.000111622 | 0.000101946 |
| Klopfenstein | 0.000487994 | 0.000187615 | 0.000022202 | 0.000121340 | 0.000123489 |

All spatial-mesh controls use 128 slices; separate profile controls use n12 at 64/128/256 slices. Uniform 100 Ω and 50 Ω lines calibrate each combination independently. Frozen continuous-line S/Γ/Z error limits are 0.002/0.001/0.005, successive spatial-mesh limits 0.003/0.002/0.005, boundary limits 0.001/0.001/0.002, and successive profile limits 0.001/0.0005/0.002. Relative Z uses max(abs(reference Z),100 Ω). All 108 columns completed their sources and exact -110 dB stops before the fixed 4 ns cap, serially on one thread. Each owned worker has a suspend-inclusive 1800 s deadline.

The continuous Klopfenstein line already peaks at about 0.021726667 for θ≥A, above the small-reflection design target of 0.02. Its measured strict sampled-limit flag is false. That model/approximation difference is excluded from validation; numerical agreement with the exact declared line is the accepted scope.

Earlier cohorts are retained separately. A 32-slice exponential profile missed the continuous-line target. Tightening energy alone did not fix a low-frequency calibration spread. The final fixture extracts modal gamma from the transfer eigenvalue ratio while retaining raw determinant/symmetry acceptance gates; the synthetic excessive-gain control still fails. All 108 intermediate/final native inputs and 37 overlapping raw V/I spectra are bit-identical, isolating that analysis correction. Old records are not relabeled.

## Excluded applications and deferred refinements

- The original distributed-element match in 5.1 (p. 231) remains outside qualification. Replaying the finite-source series-C controls at the measured clocks gives a peak complex Z error of 0.502232% at n3. Successive changes are 0.058793% and 0.016199%. The equal-clock n2 PML clearance changes Z by 0.000203%. The n3 run reaches its 77.033 ns cap at −76.24 dB, above the −90 dB stop. The n2 source-shape control also reaches the cap. A separate fixed-18 fs expanded PEC control reaches its cap at −88.79 dB. The compact single-edge PML scope above has its own geometry and native clocks. See [PR #60](https://github.com/ismailakdag/fairbeam/pull/60) and [PR #475](https://github.com/ismailakdag/fairbeam/pull/475).
- The full 1–3 GHz loaded shunt-stub match in 5.2 (p. 235) remains outside qualification. Narrowing the n4 load contact reduces the earlier peak complex input impedance error from 22.2967% to 12.2154%. In a separate matched-grid n4 cohort with natural −90 dB stops, extending the shorted branch by 0.239500 mm reduces the isolated branch admittance error from 3.267059 to 1.961175 mS, with loaded Z errors of 12.2194% and 12.4194%. The later calibrated legacy n4 two-port gives 18.363339% maximum complex Z error. Matching transverse strip-edge rules reduces this to 3.902544%. Nominal n6/n8/n10 mesh differences (0.295975%, 0.361360%) and the equal-clock expanded n10 comparison (0.211376%) pass. Nominal and expanded n10 broadband target errors of 3.105620% and 3.110264% still exceed 3%. The extracted local series-equivalent reactance is about −j0.38 Ω at 2 GHz on both fine enclosures, consistent with the finite tee relative to the ideal point-shunt model. The fixed design-frequency scope is recorded separately above. See [PR #61](https://github.com/ismailakdag/fairbeam/pull/61) and [PR #477](https://github.com/ismailakdag/fairbeam/pull/477).
- The double-stub match in 5.4 (p. 243) remains outside qualification. Extending the original open ends by half a strip width reduced the peak complex S error from 0.913043 to 0.137941 in the first paired n4 control. Eigenvalue-ratio calibration subsequently reduced the through spread from 0.005363 to 0.000007837 on the same spectra. Separately excited local tee networks, cascaded with the measured inverse through, reproduce the full network within 0.009118200 while the original full network differs from the fixed ideal reference by 0.137557641. At a quarter-size cross section, corrected-tip n4/n6 target errors are 0.061085310 and 0.061252183. Their S mesh change is 0.001382220, with all four n6 sources reaching the 60 ns cap. A separately measured edge-only n4 realization yields complex S/Γ target errors 0.020154659/0.031471645, relative complex Z error 4.447980%, and 2 GHz Zin 47.852064 + j0.484475 Ω. All four edge-only n4 sources reach −90 dB naturally. One fixed-exterior n6 through source uses 2,383,281 native cells and a 40.121525 fs step, reaching the 60 ns cap at −88.33 dB in both CUDA stepping modes. All 47,068 stored rows from the 28 probes and the corresponding Fourier spectra are identical between the two controls. A separate 60.182288 fs clock on the same eight-cell-PML geometry reaches the 60 ns cap at −88.70 dB. Subdividing the same physical 24 mm absorber into sixteen 1.5 mm cells on five open faces gives a natural −90 dB stop with the identical interior and clock. All four n6 edge-only sources then stop naturally between 31.704390 and 37.131268 ns on the 3,323,385-cell grid. The complete n6 device gives complex S/Γ target errors 0.020021309/0.030611786, relative complex Z error 4.319180%, and 2 GHz Zin 47.902738 + j0.426554 Ω. The original PML_8 n4 to PML_16 n6 S/Γ differences are 0.001411372/0.000987618, including the absorber discretization change. With the same sixteen-cell absorber, the double-stub maximum complex S/Γ mesh differences are 0.001399828/0.000985651 (n4 to n6) and 0.001042656/0.001073267 (n6 to n8). The independent equal-clock expanded n6 enclosure gives 0.000317185/0.000220806. Both mesh comparisons and the enclosure comparison meet their numerical limits. The n8 device has complex S/Γ target errors of 0.019518556/0.030476017, relative complex Z error of 4.321732%, and 2 GHz Zin of 47.910045 + j0.469830 Ω. All four n8 sources reach the 60 ns cap at −87.04, −87.14, −87.87, and −87.51 dB on the 4,200,378-cell grid with a 45.136716 fs step. Twelve of sixteen sources stop naturally. Both qualification flags remain false because the n8 native energy criterion is unmet. See [PR #63](https://github.com/ismailakdag/fairbeam/pull/63), [PR #450](https://github.com/ismailakdag/fairbeam/pull/450) and [PR #478](https://github.com/ismailakdag/fairbeam/pull/478).
- 5.7 and 5.8: strict design-ripple compliance, practical launches, PCB geometry, conductor/dielectric loss and arbitrary Designer measurements are outside the accepted scopes.

## Reproduction and provenance

Check out each linked fixture PR until it is merged; these independent documentation changes do not depend on its code being present on main. Use a Fairbeam Python environment with bundled native bindings, and a fresh output directory outside Git. From python/, the matching study/analysis pairs are:

```powershell
python -m tests.test_series_stub --study --out C:/Temp/pozar-c5/series
python -m tests.test_series_stub --compare --out C:/Temp/pozar-c5/series
python -m tests.test_quarterwave --study --out C:/Temp/pozar-c5/quarterwave
python -m tests.test_quarterwave --compare --out C:/Temp/pozar-c5/quarterwave
python -m tests.test_binomial --study --out C:/Temp/pozar-c5/binomial
python -m tests.test_binomial --compare --out C:/Temp/pozar-c5/binomial
python -m tests.test_chebyshev --study --out C:/Temp/pozar-c5/chebyshev
python -m tests.test_chebyshev --compare --out C:/Temp/pozar-c5/chebyshev
python -m tests.test_taper --study --out C:/Temp/pozar-c5/taper
python -m tests.test_taper --compare --out C:/Temp/pozar-c5/taper
```

The compact 5.1 and loaded-tee 5.2 native commands, including the actual CUDA update settings and scope gates, are in [PR #475](https://github.com/ismailakdag/fairbeam/pull/475) and [PR #477](https://github.com/ismailakdag/fairbeam/pull/477). The separate finite-tee and edge-reference research fixture is in [PR #478](https://github.com/ismailakdag/fairbeam/pull/478).

Use --preflight before acquisition and the linked PR's pure unittest command. Ordinary discovery does not start native acquisition in these added modules. Default studies require the full declared families; --coarse-only produces partial data that cannot qualify convergence. Readers reject missing inputs, stale source identities, incomplete sources, unconfirmed energy stops, over-budget records and failed numerical gates. Original source snapshots, inputs, actual engine/version/thread/grid/step records and raw spectra are retained privately. No gallery model, generated bundle or book file changes.
