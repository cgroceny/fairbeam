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
