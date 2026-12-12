# Tangential electric Lorentz interface check

[Issue #380](https://github.com/ismailakdag/fairbeam/issues/380) concerns
the polarization strength at an electric edge shared by a Lorentz material
and air. The stock midpoint choice assigns the material's plasma frequency
to the entire averaged instantaneous capacitance. This can include the air
in the oscillator strength. Moving a midpoint into air can also remove
the oscillator despite nonzero dielectric area in the stencil.

## Scope

This independent, opt-in CPU experiment uses the electric material samples
and area weights of the Cartesian instantaneous capacitance. For each existing
dispersion order it uses

```text
mass     = sum(area_i * epsilon_inf_i)
strength = EC_C * sum(area_i * epsilon_inf_i * omega_p_i^2) / mass
L = 1 / strength
R = L / tau
C = 1 / (omega_0^2 * L)
```

The last two expressions apply to positive relaxation time and resonance
frequency. The zero cases follow the native convention. The implementation
checks the averaged mass against the actual edge capacitance and keeps the
stock arithmetic for uniform plasma frequency. Active contributions at one
order must share a pole and relaxation time. The experiment refuses conflicting
denominators, native Debye, cylindrical grids, an active midpoint pole without
any active samples for that order, invalid coefficients and inconsistent
mass. An unresolved thin layer can still be missed if a different active
material occupies the sampled locations. A lumped element can change
the edge mass and trigger that refusal. Neither the magnetic assembly nor the
time loop changes. The flag is read when building the dispersive extension.

## Reproduce in a separate native checkout

Use pristine [openEMS 12cd91de](https://github.com/thliebig/openEMS/tree/12cd91de21548987b835ce21f10fd8421d74da78)
and a private build directory. The two patches are ordered. The first is
the proposed calculation. The second only prints the two selected edges
before and after storage in native float arrays. Neither patch is applied
by the application build or runtime installer.

From the Fairbeam checkout, with `$native` pointing at that clean source tree:

```powershell
git -C $native rev-parse HEAD
git -C $native status --porcelain
git -C $native apply --check "$PWD/scripts/native-cpu/openems-lorentz-quadrature.patch"
git -C $native apply "$PWD/scripts/native-cpu/openems-lorentz-quadrature.patch"
git -C $native apply --check "$PWD/scripts/native-cpu/openems-lorentz-observer.patch"
git -C $native apply "$PWD/scripts/native-cpu/openems-lorentz-observer.patch"
git -C $native diff --check
```

Stop on a failed check or unexpected revision. Build the standalone CLI from
that checkout with the normal native CPU dependencies including CSXCAD.
Use a private install prefix and keep the matching DLLs beside the executable.
The Windows check used MSVC 14.42, Release, precise floating point and CSXCAD
0.7.0rc3. Keep Fairbeam's normal Python environment for writing the XML.
From `python/`, supply the private executable and a new output directory:

```powershell
python -m tests.lorentz_interface_fixture --exe $privateExe --out $newDirectory
```

The driver runs serially with one CPU thread, `--no-simulation` and a 20 s
deadline per setup. It sets `FAIRBEAM_EXPERIMENTAL_ADE_QUADRATURE` to 0 or 1
only in the child environment. This revision returns 1 for preprocessing,
so the reader also requires the setup footer, both edge records, the correct
averaging mode and the stored coefficients. The refusal cases require exit 2
and a specific diagnostic. Output includes the XML, native logs and a JSON
report with hashes. No propagation or GPU run is requested.

## Windows measurements

The synthetic model is a 10 mm PEC cube. A slab through z = 5 mm has
instantaneous relative permittivity 3.5, plasma frequency 2 GHz, resonance
10 GHz and relaxation time 50 ps. Vacuum fills the rest. The time step is
100 fs. The x and y cell widths and the lower adjacent z width are 1 mm.
The soft x excitation in air is required by the parser and never advanced.
The reader observes x edges at (3,4,3) and (3,4,5), reconstructs the series
branch from the stored updates and compares its continuous response with
parallel polarization at 401 frequencies from 2 to 6 GHz. It checks positive
loss and the predeclared relative tolerance of 0.0001.

| Upper z width | Dielectric fraction | Stock relative loss error | Candidate relative loss error |
| --- | --- | --- | --- |
| 1 mm | 0.50 | 0.285718 | 0.000002625 |
| 1.5 mm | 0.40 | 0.428575 | 0.000002547 |
| 3 mm | 0.25 | 0.857148 | 0.000002638 |

Both quarter-cell and central-cell sampling gave these values. All six
homogeneous observations were unchanged. The largest relative complex
capacitance error at the six interfaces was 6.23e-8 or less. The paired
controls also require refusal of a different pole, different relaxation
time and native Debye at both sampling settings.

This is a local constitutive measurement. It does not establish time-domain
stability, mesh convergence, accuracy at normal or curved interfaces, antenna
performance, conductor reopening, GPU parity or a correction in any distributed
runtime. The issue author's separate prototype was unavailable for comparison.
