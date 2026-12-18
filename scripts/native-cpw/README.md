# Paired CPW feed for the Windows CUDA runtime

The patch pairs twelve transverse electric edges and magnetic faces at each selected plane of a finite-thickness coplanar waveguide (CPW) feed. Reciprocal scale factors preserve the local electric-magnetic metric product. The aperture mode and the port admittance must use the same metrics. The exterior port and its absorber use that mode to inject and measure fields. The response is read at a declared reference plane.

This runtime uses the GPU source at `08e15ff532a7f4cfd1d4e7164ec262f5187bf30e`, the `v0.37.0-beta1+gpu` tag in the [openEMS GPU fork](https://github.com/SeanMollet/openEMS). The patch contains the exterior port, finite-thickness copper, time-domain recording and electric-magnetic operator changes used in the same build. The `source.json` recipe records the base files and the exact patched bytes, including newline conventions. Fairbeam's runtime selector can reject stock binaries when a paired feed is requested.

## Apply and verify the source

From the Fairbeam checkout, point the script at a dedicated, clean clone of the GPU fork. Select the exact base commit before applying the patch. Python 3.13 and Git are sufficient for this step.

```powershell
git clone https://github.com/SeanMollet/openEMS.git openems-cpw-source
git -C openems-cpw-source checkout --detach 08e15ff532a7f4cfd1d4e7164ec262f5187bf30e
python scripts/native-cpw/apply.py --source openems-cpw-source --check
python scripts/native-cpw/apply.py --source openems-cpw-source
python scripts/native-cpw/apply.py --source openems-cpw-source --verify
```

The check prepares the patch in a temporary directory. An applied checkout remains at the base commit, with changes to the files listed in the recipe. Verification checks all 43 hashes, along with the base commit and changed paths. Save the verification output with the build record.

## Optional slotted conductors

For a U-slot microstrip patch or another finite-thickness conductor with an enclosed
orthogonal slot, start with a separate clean checkout at the same commit. Select
`--orthogonal-holes` for all three steps. The installer checks the paired CPW source
in temporary storage first, then applies a second patch to that exact source. It
verifies all 44 files before writing to the checkout. An existing paired CPW
checkout can remain in service with its original build.

```powershell
python scripts/native-cpw/apply.py --source $slotSource --orthogonal-holes --check
python scripts/native-cpw/apply.py --source $slotSource --orthogonal-holes
python scripts/native-cpw/apply.py --source $slotSource --orthogonal-holes --verify
```

Run `python scripts/native-cpw/tests/check_patch_layers.py --source $slotSource`
to exercise both recipes in disposable local clones with LF and CRLF checkouts.
The check also tests rejection of modified files and mismatched patch selections.

The volume operator sweeps the material between all boundary rings to integrate
the caps, uses outward normals on the bottom and top, and reverses the normals
at the walls of each hole. The mixed trace and line fractions include interior
rings. Components with holes require finite, axis-aligned edges on all rings.
Components without holes retain their original triangulation.

Use the same build instructions below with `$cpwSource = $slotSource`, a new
work directory and `--orthogonal-holes` on the final verification. To test the
geometry independently, compile the harness from a Visual Studio developer shell
with the headers from the patched source and the Boost dependency prefix.

```powershell
cl.exe /nologo /std:c++17 /EHsc /MD /bigobj "/I$slotSource/FDTD/extensions" `
  "/I$cpwDependencies/include" scripts/native-cpw/tests/orthogonal_holes_harness.cpp `
  "/Fo$cpwWork/orthogonal-holes.obj" "/Fe$cpwWork/orthogonal-holes.exe"
if ($LASTEXITCODE) { throw 'Geometry harness compilation failed' }
& "$cpwWork/orthogonal-holes.exe"
if ($LASTEXITCODE) { throw 'Geometry harness failed' }
```

The harness checks analytical areas, first moments, cuts across a U-slot,
disconnected copper, wall orientation, multiple holes, rejection of a slanted
hole and unchanged triangulation of a solid triangle. These are geometry checks.
The paired CPW port below is specific to coplanar launches.

## Build an isolated prefix

Use an x64 Visual Studio 2022 developer shell with Ninja, CMake and a suitable CUDA toolkit. The reference build used MSVC 14.44 and CUDA 12.8.93 for architecture 120. Match the CUDA architecture to the device for a new build. The [GPU fork build recipe](https://github.com/SeanMollet/openEMS/blob/08e15ff532a7f4cfd1d4e7164ec262f5187bf30e/.github/workflows/packages.yml) documents the compiler, wheels and dependencies. Prepare the following inputs.

- A dependency prefix with Boost, TinyXML, HDF5, VTK and CGAL. The baseline vcpkg commit was `37bb045f3c7a747d3e5d1c13b6fe6a0aec4b5d00`. The adjacent Fairbeam native CPU study contains its [dependency manifest](../native-cpu/vcpkg.json) and [triplet](../native-cpu/triplets/x64-windows-cpu-study.cmake).
- An MSVC prefix with the CSXCAD and fparser headers, import libraries and DLLs. The build used CSXCAD `dcdb62bcfd1111ee3594ba22d06089b41b380990` and fparser `4b9c845b449b520c4b8c5f23c74cd04820084f81`.
- The CUDA toolkit directory and an isolated work directory for the build and installed library.

Set `$cpwSource`, `$cpwWork`, `$cpwDependencies`, `$cpwCsxCad`, `$cpwCuda` and `$cpwArchitecture` to the corresponding paths and target architecture. Configure against the two dependency prefixes.

```powershell
$cpwBuild = Join-Path $cpwWork 'build'
$cpwStage = Join-Path $cpwWork 'runtime'
$cpwFlags = '/MD /O2 /Ob2 /DNDEBUG /fp:precise'
cmake -S $cpwSource -B $cpwBuild -G Ninja -DCMAKE_BUILD_TYPE=Release `
  "-DCMAKE_INSTALL_PREFIX=$cpwStage" "-DCMAKE_PREFIX_PATH=$cpwDependencies;$cpwCsxCad" `
  -DENABLE_CUDA=ON "-DCMAKE_CUDA_COMPILER=$cpwCuda/bin/nvcc.exe" `
  "-DCMAKE_CUDA_ARCHITECTURES=$cpwArchitecture" -DCMAKE_CUDA_RUNTIME_LIBRARY=Static `
  -DENABLE_FLUSH_TO_ZERO=ON "-DCMAKE_C_FLAGS_RELEASE=$cpwFlags" "-DCMAKE_CXX_FLAGS_RELEASE=$cpwFlags" `
  "-DCSXCAD_ROOT_DIR=$cpwCsxCad" "-DFPARSER_ROOT_DIR=$cpwCsxCad" `
  "-DTinyXML_ROOT_DIR=$cpwDependencies" "-DHDF5_ROOT=$cpwDependencies" -DHDF5_USE_STATIC_LIBRARIES=ON `
  "-DBoost_DIR=$cpwDependencies/share/boost" "-DVTK_DIR=$cpwDependencies/share/vtk" `
  "-DCGAL_DIR=$cpwDependencies/share/cgal" -DBoost_USE_STATIC_LIBS=OFF
cmake --build $cpwBuild --parallel 2
cmake --install $cpwBuild
python scripts/native-cpw/apply.py --source $cpwSource --verify
Get-FileHash (Join-Path $cpwStage 'bin/openEMS.dll')
```

Copy the runtime DLLs from the dependency and CSXCAD prefixes into the staged `bin` directory, verifying duplicate filenames by hash. Point `OPENEMS_INSTALL_PATH` and `CSXCAD_INSTALL_PATH` at the stage before importing the compatible openEMS and CSXCAD Python wheels. Build flags, dependency versions, source verification and staged library hashes belong in the simulation provenance. Toolchain and dependency differences can change the DLL hash.

Paired-feed setup needs an exterior aperture mode, a matching local admittance, the reciprocal electric and magnetic plans, and a stable time step for the resulting operator. Source verification establishes the code used for a numerical comparison. Geometry-specific mesh and time convergence still need separate checks.

## Run a prepared port from Python

Use a Fairbeam `Simulation` with the final mesh, finite-thickness CPW and the
lower launch boundary set to the integer `-1`. For a +y launch the list is
`["PML_12", "PML_12", -1, "PML_12", "PML_12", "PML_12"]`.
Supply the real aperture profile
(`axis,direction,i,j,k,u,h,y`), the electric and magnetic metric plans, and an NPZ
bank containing `frequency_hz`, `u`, `h`, `power_current_ohm` and
`entry_direction`/`entry_i`/`entry_j`/`entry_k`. Supply up to 401
strictly increasing frequencies. The modes must come from the
same discretized cross-section, with reciprocal corner metrics and the solver's
transverse field orientation. The input coordinates are grid indices.

```python
result = sim.run_paired_cpw(
    "output/example-cpw",
    axis="y",
    profile="input/profile.csv",
    electric_plan="input/electric-corner.txt",
    magnetic_plan="input/magnetic-corner.txt",
    mode_bank="input/modes.npz",
    timestep_s=timestep_s,
    steps=steps,
    native_sha256=native_library_sha256,
    reference_ohm=50.0,
)
```

The digest identifies the loaded `openEMS.dll` from the isolated prefix. The
native solver checks the operator during setup and runs to the declared
step count. Use `setup_only=True` to check a proposed mesh and clock before a
long run. Build a fresh `Simulation` and use a separate output directory for
each call. The method writes complex
`s11.csv`, solver logs and `paired-cpw.json` with input and library digests.
Call it once per mesh and geometry. Projects built with the standard planar-port
API still use that API's port model. This paired CPW path requires a prepared
single port and does not enable far-field monitors.

## Screened U-slot microstrip patch

Use the separate `--orthogonal-holes` build for the microstrip port. The feed
starts at the lower y face. Specify the actual launch planes for this geometry.
All dimensions below are in millimeters. This synthetic example builds a mesh
without running the solver.

```python
from fairbeam.usmp import USMP, build_usmp, run_usmp

geometry = USMP(
    board=(-32., 32., -35., 35.), patch=(-14., 14., -10., 12.),
    strip_width=3.4, inset_gap=.8, inset_end=-3.,
    bar=(-.5, .5), arm=(3.8, 4.8, 10.),
    height=1.524, copper=.035, aperture=(7.052, 6.893),
    launch_y=(-35., -34.87, -34.74),
)
sim = build_usmp(geometry, level=1, f_min=1.8e9, f_max=6.2e9, laminate=3.55)
print(sim.mesh_report["usmp"])
```

On this example the first automatic pass places the arm tip and the far patch
edge in cells of width 0.6000, 0.4000 and 0.2667 mm at levels 0 through 2.
The second pass limits those cells to 0.2424, 0.1818 and 0.1212 mm. The limit
is the narrowest opening divided by 1.1 times the requested cell count (3, 4
or 6). The mesher keeps the aperture planes, grades the free space between
the cuts and checks both partially filled cells of each opening. The synthetic
fixture in `python/tests/test_usmp_mesh.py` exercises all three levels.
These checks concern geometry. Assess time and spatial convergence on the
complex result for each design.

For a field solution, supply a dispersive laminate model accepted by
`Simulation.dispersive` and prepare an independent mode bank for each grid.
The NPZ layout and profile columns are the same as above. Include the free
transverse entries in native order and exclude the tangential rows fixed by
the metal. The real drive must match the real part of one frequency slice of
the bank. The orthogonal microstrip launch uses no CPW corner plans.

```python
def solve(geometry, laminate_model, output, profile, modes, dll_sha256, dt, steps, setup):
    sim = build_usmp(geometry, level=1, f_min=1.8e9, f_max=6.2e9,
                     laminate=laminate_model)
    return run_usmp(sim, output, profile=profile, mode_bank=modes,
                    native_sha256=dll_sha256, timestep_s=dt, steps=steps,
                    reference_ohm=50., setup_only=setup)
```

Call with `setup=True` first to check the operator, clock and aperture.
Use a fresh output directory for the field call with the same inputs.
An optional tuple of up to four increasing interior timestep indices in
`prefixes` requests extra port spectra. The final complex result is stored
in `s11.csv` with a `usmp.json` receipt. The standard planar mesher and
normal desktop simulation path remain unchanged.
