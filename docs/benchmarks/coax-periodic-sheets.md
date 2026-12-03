# Periodic conducting sheets and PMC ends

This experiment addresses [the coaxial resonator loss report](https://github.com/ismailakdag/fairbeam-releases/issues/1).
It applies to a separately built Windows x64 CPU library. No Fairbeam download
enables the experiment. The earlier [seam patch](https://github.com/ismailakdag/fairbeam/pull/77)
and the [chapter 6 scope](pozar-chapter-06.md) remain reproducible.

## Two boundary errors

In a closed cylinder the two ends of the angular grid represent the same
physical surface. Treating that seam as a sheet edge added loss that depended
on angular resolution. The combined patch wraps the preceding angular neighbor
and uses the physical primitive at the duplicate and ghost planes.

A second error affected resonance. At native revision
[`12cd91de2`](https://github.com/thliebig/openEMS/blob/12cd91de21548987b835ce21f10fd8421d74da78/FDTD/operator.cpp#L1058-L1062),
magnetic boundaries are set before the sheet extension runs. When the sheet
changes electric capacitance and conductance, the shared coefficient routine
also recomputes magnetic coefficients. At the upper PMC plane this can reopen
an azimuthal current at the inner wall. The patch preserves both magnetic
coefficients during each eligible electric update.

The opt-in is restricted to the original ordinary cylindrical operator with
a closed angular grid. The C++ harness checks neighbor indexing, synthetic
sheet gaps, option gating and magnetic coefficient preservation. It cannot
establish accuracy for partial sheets, open wedges or multigrid.

## Measurement

The half-wave coax has 1 and 4 mm radii, air filling, opaque PEC backing and
ideal PMC ends. A symmetric 35 µm sheet uses one quarter of the specified
bulk conductivity of 58 MS/m. This surrogate excludes end-cap, fringe,
radiation and external coupling losses. The reference is 5 GHz and unloaded
Q = 2373.309112. All cases use one CPU thread and the original exact stopping
policy. The [fixture](../../python/tests/coax_resonator_fixture.py) retains
the full set of limits for the target, mesh, probes, windows and controls.

At 12 radial and four angular cells the released runtime gave Q = 1894.9711.
With just the seam change, Q reached 2366.9184. Both diagnostic runs hit the
300 ns cap. The first full seam-only run at eight radial cells reached the
−80 dB stop but failed the frequency limit of 0.20% at 4.988134519 GHz
(−0.2373%). That study stopped and remains unqualified.

With the combined change disabled, both retained probe traces and their time
axis matched the released runtime bit for bit in the capped 12-cell pilot.
With the change enabled, the pilot gave 4.999372769 GHz and Q = 2368.3113.
The cap prevents qualification of any pilot.

The subsequent five-case study on candidate002 passed all the original
limits. Each run reached the exact −80 dB stop with a 0.38 ps time step
before the 1,600 ns cap. The two independent controls vary the angular
resolution or the number of PEC backing cells at the middle radial mesh.

| Radial cells | Angular cells | Backing cells | Native cells | Steps | Frequency (GHz) | Q |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 4 | 2 | 6,396 | 2,583,351 | 4.999193655 | 2361.785439 |
| 12 | 4 | 2 | 12,444 | 2,430,869 | 4.999372769 | 2368.311254 |
| 16 | 4 | 2 | 20,412 | 2,327,143 | 4.999435130 | 2371.548208 |
| 12 | 8 | 2 | 20,740 | 2,709,065 | 4.999372769 | 2368.311254 |
| 12 | 4 | 3 | 13,908 | 2,430,869 | 4.999372769 | 2368.311254 |

The finest mesh errors were 0.01130% in frequency and 0.07420% in Q.
Successive changes were 0.00358% and 0.00125% of the reference frequency,
and 0.27631% and 0.13668% of the preceding Q. Angular doubling changed
the fitted Q by less than 3 × 10⁻¹³ relative. No 16-angular-cell run,
GPU, PTFE loss, bulk conductor or default-runtime qualification follows.

The original measurements used the fixture from `bc57a2d` with a local
native version and loaded-module check. The new study driver below has
additional record checks. The retained five-case manifest covers 78 files
and has SHA-256
`e5861fb206fd424a5f4c7e3d0c06dd3770166e4978c66c7b3d9a0a74e47d5849`.
The candidate002 DLL has SHA-256
`d70836fac2bcd49000655d70f83d035b05f5fe204cde6b3a286e2f7740912272`.
Raw records are outside Git.

A separate build with the public recipe below matched all 534 original
source files. Its DLL had a different SHA-256,
`39c05198a9c48c2f7c6fc5ec294a5a15376e1cca2b6e0a9f87acf7ee314daa11`.
Its 300 ns pilot at 12 radial and four angular cells reproduced the time
axis and both 13,381-sample probe traces bit for bit. The driver correctly
marked the capped result unqualified. The five-case measurement belongs
only to the original candidate002 binary.

## Rebuild in an isolated directory

Use an x64 MSVC developer prompt, Git, CMake, Ninja and Python 3.13. The
recorded compiler was 14.42.34433 with SDK 10.0.26100.0. Provide a native
openEMS Git clone containing the pinned commit and the rc3 tag. Prepare
the dependencies in the [vcpkg manifest](../../scripts/native-cpu/vcpkg.json)
under the `x64-windows-cpu-study` triplet, including the
[VTK overlay](../../scripts/native-cpu/prepare-vtk-overlay.ps1).
Download both ZIP files from the
[Windows CPU pack](https://github.com/ismailakdag/fairbeam-releases/releases/tag/openems-windows-x64-0.37.0rc3-g12cd91de2-ncpu1-tdio1-r1).

From the Fairbeam source directory, set the variables below to absolute
paths. Use an existing parent and a new output directory outside both
checkouts and outside any installed runtime.

```powershell
python scripts/native-cpu/tests/check-closed-alpha-sheets.py --source $native --compiler cl
python scripts/native-cpu/build-closed-alpha-windows.py --native $native --pack $binaryZip --source-pack $sourceZip --installed $vcpkgInstalled --toolchain $vcpkgToolchain --out $build
```

The builder checks both archive hashes, patches a fresh Git checkout,
copies the seven CPU and three HDF5 source files byte for byte from the
released source ZIP, and compiles only the solver library. It changes
`openEMS.dll` in the new local copy. It never installs this copy.
The builder moves the base pack marker out of the runtime directory to
`original-pack.json`. This prevents activation of released-runtime defaults.
The new `experiment.json` records the replacement DLL and compiler settings.

## Repeat the checks

Use a separate PowerShell session with the matching rc3 Python bindings and
Fairbeam dependencies. Set `$build` to the build folder and `$study` to a
fresh absolute output path. Set `$rate` to a conservative measured rate in
millions of cell updates per second. Preflight forecasts must fit the
original 30-minute limit per worker. Keep other solvers idle.

```powershell
$env:OPENEMS_INSTALL_PATH = Join-Path $build openEMS
$env:CSXCAD_INSTALL_PATH = $env:OPENEMS_INSTALL_PATH
$env:Path = "$env:OPENEMS_INSTALL_PATH;$env:Path"
$env:OPENEMS_EXPERIMENTAL_CPU_PHASE_DISPATCH = "phase-lists"
$env:OPENEMS_EXPERIMENTAL_CPU_UPML_CURSOR = "cursor"
$env:OPENEMS_EXPERIMENTAL_CPU_UPML_ROWS = "rows"
$env:OPENEMS_EXPERIMENTAL_HDF5_TD_BATCH = "1"
$env:OPENEMS_EXPERIMENTAL_CLOSED_ALPHA_SHEETS = "periodic"
$sha = (Get-Content (Join-Path $build experiment.json) -Raw | ConvertFrom-Json).dll
Set-Location python
python -m tests.test_coax_resonator --preflight --cases air_copper --windows-seam $sha --rate-mcps $rate --out "${study}-forecast"
```

When the forecast fits, run the five cases serially and inspect the final
`qualified` field. Keep the same settings for any later analysis.

```powershell
python -m tests.test_coax_resonator --fdtd --cases air_copper --windows-seam $sha --rate-mcps $rate --out $study
python -m tests.test_coax_resonator --analyse --cases air_copper --windows-seam $sha --out $study
```

A local SHA-256 identifies the DLL loaded for that study. It cannot prove
the DLL's source ancestry. The option `--windows-seam candidate002` selects
only the original binary identified in the measurement record. The default fixture keeps its
original runtime checks. New records cannot be mixed with the historical
measurements or with records from a different build.
