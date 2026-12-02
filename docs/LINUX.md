# Fairbeam on Linux

The desktop preview targets **Ubuntu 24.04 LTS x86_64**. It runs openEMS on the CPU
and defaults to guest mode. No account or system Python is required. You can also build
from source and use the viewer in a local browser.

## Try the Linux preview

Check the [0.9.1-preview.1 prerelease](https://github.com/ismailakdag/fairbeam-releases/releases/tag/v0.9.1-preview.1)
for the AppImage, detached signature and checksums. **Source downloads** include
[Fairbeam at v0.9.1-preview.1](https://github.com/ismailakdag/fairbeam/tree/v0.9.1-preview.1)
and the [Linux dependency sources and build instructions](https://github.com/ismailakdag/fairbeam-releases/releases/download/v0.9.1-preview.1/fairbeam-linux-x86_64-sources-1.tar).
The source archive is optional for running the app.

Download the AppImage and `SHA256SUMS.txt` into a writable folder. Compare the output
of `sha256sum fairbeam_0.9.1-preview.1_linux-x64.AppImage` with the matching entry.
If it matches, run these commands in that folder as your regular user.

```bash
chmod +x fairbeam_0.9.1-preview.1_linux-x64.AppImage
./fairbeam_0.9.1-preview.1_linux-x64.AppImage
```

If FUSE cannot mount the AppImage, run it from a temporary extracted copy.

```bash
./fairbeam_0.9.1-preview.1_linux-x64.AppImage --appimage-extract-and-run
```

Keep an internet connection during first-run setup. Fairbeam downloads a managed runtime,
checks the pinned files and starts a local server. Continue as a guest. Use a copy of your
project when testing. This Linux-only preview leaves Latest, Windows and macOS unchanged.
Download preview builds manually. There is no automatic update guarantee.

## Native desktop readiness

Preview publication requires a signed AppImage, verified embedded resources and matching
sources, first-run installation from the public runtime pin, a CPU smoke test and a graphical
startup check of the packaged GTK/WebKit app in Ubuntu WSL under Xvfb. Xvfb provides a
virtual display. Native desktop dialogs, accessibility and a signed upgrade on a real Ubuntu
desktop need separate checks. See [issue #8](https://github.com/ismailakdag/fairbeam-releases/issues/8)
for delivery evidence and the [release procedure](RELEASES.md#linux-appimage-publication)
for the unchanged stable requirements.

The source workflow was tested on Debian 13 x86_64. An experimental Tauri `.deb` passed
Ubuntu CI package checks on October 11, 2026. On December 2, a managed runtime, coarse CPU
run and debug AppImage were tested in Ubuntu 24.04.5 WSL. Details and limits appear below.
The optional accounts build stores Linux sign-in state in memory ([ACCOUNTS.md](ACCOUNTS.md)).

Use **Ubuntu 24.04 LTS x86_64** as the first qualification target, not a claim of support for every
Linux distribution. Ubuntu lists standard
support through 2029 ([release cycle](https://ubuntu.com/about/release-cycle)). Tauri's current
Linux build prerequisites include WebKitGTK 4.1 and system development libraries
([Tauri prerequisites](https://v2.tauri.app/start/prerequisites/)); openEMS has a separate native
dependency set ([openEMS requirements](https://docs.openems.de/en/latest/install/requirements.html)).
The historical desktop CI job did not install or verify the openEMS runtime. The new native pack
records a highest required GLIBC symbol version of 2.38; this describes the pack, not the complete
AppImage or compatibility with every distribution using that glibc. If targeting systems older than 24.04,
build it on the oldest claimed baseline: Tauri warns that newer build hosts can raise the glibc
minimum ([AppImage guidance](https://v2.tauri.app/distribute/appimage/)).

Linux resource detection already accounts for process affinity and visible cgroup v1/v2 limits.
Usable CPUs are capped by the tighter of the affinity count and the visible CPU quota, rounded up
to at least one worker. Physical-core detection counts only allowed CPUs when affinity is available.
Available memory is the lower of host `MemAvailable` and visible cgroup hard-RAM headroom; swap
and reclaimable cache are not added to that headroom. The solver's default mesh cap is 40 million
cells; its approximate 90-byte-per-cell memory preflight warns above 60% and refuses above 90%
of the resulting available-memory estimate. The app observes affinity without changing it.

These behaviors are implemented in [resources.py](../python/fairbeam/resources.py) and
[linux_resources.py](../python/fairbeam/linux_resources.py), with mocked affinity, topology and
cgroup filesystem coverage in [test_linux_resources.py](../python/tests/test_linux_resources.py)
and [test_resources.py](../python/tests/test_resources.py). They are not evidence of a real
resource-limited container run. Limits above a delegated mount are invisible; unreadable or malformed
controls remain unknown rather than being invented. Missing cgroup data falls back to the known
host/affinity values, so resource protections cannot guarantee safety under hidden restrictions.

Stable Linux qualification requires all of the following.

1. Review the native pack's dependencies, license texts and corresponding sources; publish the
   reviewed bytes without changing Latest, then verify the download against the pin.
2. Build the signed AppImage from a clean source tag on `main`, using its own dependency install.
   Inventory the exact native desktop libraries it bundles, retain their license notices and
   corresponding sources, and review coverage before publishing. The solver pack's inventory
   does not cover the AppImage's GTK/WebKit/GStreamer dependencies. The release flow is in
   [RELEASES.md](RELEASES.md#linux-appimage-publication).
3. On a real Ubuntu desktop, verify a fresh install and runtime download, viewer startup, native
   file dialogs, a coarse CPU dipole run, cancel/quit process cleanup, and a signed update while
   confirming that the user's workspace survives. Keep the smoke run in a fresh temporary folder,
   use `--engine cpu --threads 1` or `2`, and leave the default mesh guard enabled. Also check
   repair and an app-only runtime refresh; neither may alter the user's project files.
4. Add other distribution/version checks only after the first target passes. AppImage and a
   glibc symbol floor do not prove compatibility with Mint, CachyOS, SuSE or every WSL image.

The managed Linux path is CPU-only. This pack uses unmodified openEMS `12cd91de2`; it does not
enable the native CPU patches shipped in the Windows/Mac packs or introduce Linux GPU support.

## Managed runtime pack

The app parses bundled `runtime/pins.json` in Rust and passes validated Linux uv URL, SHA-256,
uv version and Python version to `runtime/setup-runtime-linux.sh`. Stage 1 downloads verified
uv, installs managed CPython and creates the runtime venv. It needs standard Linux shell tools,
including `curl`, `tar` and `sha256sum`, but no host Python, jq, plutil, compiler or `sudo`.
Windows and macOS retain their own bootstrap scripts and pins.

Stage 2 verifies the native archive hash and `linux-x86_64` identity, installs hash-locked Python
dependencies and the three packaged wheels, then copies the bundled Fairbeam Python package.
The two binding wheels use one `fairbeam_openems_libs` wheel with relative ELF library paths.
Managed Linux children clear inherited `LD_LIBRARY_PATH`/`LD_PRELOAD`; verification checks the
loaded CSXCAD/openEMS paths, including app-only refreshes. Bootstrap refuses a linked runtime
root or managed directory, while allowing a linked ancestor above the root.

### Building the native pack

Build on the declared Ubuntu baseline with the native development packages listed below,
`patchelf`, `binutils`, `dpkg-query`, and a CPython 3.13 build environment. This is a maintainer
build, separate from what the installed app does. Start with new source/prefix directories;
retain compiler, distribution, dependency versions and source archives with the receipt.

```bash
build_root="$HOME/fairbeam-linux-pack-build"
project="$build_root/src/openEMS-Project"
prefix="$build_root/prefix"
mkdir -p "$build_root/src" "$prefix"
git clone --no-checkout https://github.com/thliebig/openEMS-Project.git "$project"
git -C "$project" checkout --detach 9f5cdd4d71cae312633ab0b2c1db64867f8c782b
git -C "$project" submodule update --init --checkout fparser CSXCAD openEMS
git -C "$project/openEMS" fetch origin 12cd91de21548987b835ce21f10fd8421d74da78
git -C "$project/openEMS" checkout --detach 12cd91de21548987b835ce21f10fd8421d74da78
test "$(git -C "$project/CSXCAD" rev-parse HEAD)" = bd2c133392d93251b640da1f8e2367163f00b7f5
test "$(git -C "$project/fparser" rev-parse HEAD)" = 4b9c845b449b520c4b8c5f23c74cd04820084f81
for component in fparser CSXCAD openEMS; do
  cmake -S "$project/$component" -B "$build_root/build-$component" \
    -DCMAKE_BUILD_TYPE=Release "-DCMAKE_INSTALL_PREFIX=$prefix" \
    "-DCMAKE_PREFIX_PATH=$prefix" "-DFPARSER_ROOT_DIR=$prefix" "-DCSXCAD_ROOT_DIR=$prefix" \
    "-DCMAKE_INSTALL_RPATH=$prefix/lib;$prefix/lib64"
  cmake --build "$build_root/build-$component" --parallel 2
  cmake --install "$build_root/build-$component"
done
python3.13 -m venv "$prefix/venv"
"$prefix/venv/bin/python" -m pip install setuptools==84.2.1 wheel==0.48.0 \
  setuptools-scm==10.3.4 cython==3.3.2 numpy==2.5.5 h5py==3.16.0 matplotlib==3.11.2
export CSXCAD_INSTALL_PATH="$prefix" OPENEMS_INSTALL_PATH="$prefix"
export LD_LIBRARY_PATH="$prefix/lib:$prefix/lib64"
"$prefix/venv/bin/python" -m pip install --no-build-isolation --no-deps "$project/CSXCAD/python"
CSXCAD_PYSRC_PATH='git+https://github.com/thliebig/CSXCAD.git@bd2c133392d93251b640da1f8e2367163f00b7f5#subdirectory=python' \
  "$prefix/venv/bin/python" -m pip install --no-build-isolation --no-deps "$project/openEMS/python"
"$prefix/venv/bin/python" -m pip freeze > "$build_root/build-python.txt"
```

Prepare `sources.json` using the schema in the header of
[`build-openems-linux-pack.py`](../scripts/build-openems-linux-pack.py): entries for openEMS,
CSXCAD and fparser require the exact revisions above, HTTPS source links, license identifiers,
actual license-file paths and library globs. Set `packages` to `openEMS` and `CSXCAD` for their
respective entries. Declare `libcgal-dev` as embedded in `libCSXCAD.so*`, and `libboost1.83-dev`
as embedded in `libCSXCAD.so*` and `libopenEMS.so*`. The builder resolves other Debian library
owners and reads their installed source-package/version and copyright records; missing
attribution stops packaging.

```bash
python3 scripts/build-openems-linux-pack.py --prefix "$prefix" --venv "$prefix/venv" \
  --source-manifest "$build_root/sources.json" --out "$build_root/pack"
(cd "$build_root/pack" && sha256sum -c ./*.sha256)
```

The builder compiles nothing. It collects non-glibc dependencies into the shared wheel,
rewrites their paths with `$ORIGIN`, and records wheel/library hashes, source/license records,
build distribution and required GLIBC symbols in the pack. It refuses to overwrite an existing
archive/receipt; use a new output directory for another candidate. These are native
`cp313-cp313-linux_x86_64` wheels, not a manylinux certification. System-package and toolchain
versions remain part of the build inputs; these steps do not promise byte-identical archives.

### Historical prototype managed-runtime check

The first December 2 local check used the development checkout based on Fairbeam
`1073309dc653c842166a4e41a4157af3d9cd6a5b` plus these uncommitted Linux changes; it was not a
tagged app build. Receipts and logs are retained under
`E:/Fairbeam/previews/linux-desktop-20261202` on the Windows test machine.

| Evidence | Recorded result |
| --- | --- |
| Host | Isolated Ubuntu 24.04.5 x86_64 WSL; official image SHA-256 verified before import |
| Native sources | openEMS `12cd91de21548987b835ce21f10fd8421d74da78`, CSXCAD `bd2c133392d93251b640da1f8e2367163f00b7f5`, fparser `4b9c845b449b520c4b8c5f23c74cd04820084f81`; no native CPU patches |
| Pack | `openems-linux-x86_64-0.37.0rc3.post1.dev11-g12cd91de2.tar.gz`; 33,331,508 bytes; SHA-256 `4e4d88b951648f67300f7e7be79e1191947a113ea3bb44e489da5bc19de49cd9` |
| Contents | Three cp313 wheels, 87 shared libraries; highest recorded required GLIBC symbol version 2.38 |
| Fresh runtime | Empty path containing spaces; managed CPython 3.13.15 and Fairbeam 0.9.0; stage 1/2 and isolated imports exited 0 |
| Loaded libraries | CSXCAD/openEMS and the listed dependencies loaded from the fresh venv's `fairbeam_openems_libs`, without native-prefix environment variables |

The first packaging attempt stopped on Ubuntu's `Apache-2` common-license alias; it produced
no successful pack receipt. After recognizing that alias, the next packaging invocation passed.
`pack-after-alias-receipt.json` and `fresh-runtime-receipt.json` record those successful stages.
The native archive was supplied through `--openems-archive`; this did not test its then-unpublished
GitHub URL. No AppImage installation, native GUI, signed update or numerical solver result is
claimed by this import/pack check.

Before publication, the packaged Ubuntu dependencies were updated: the initial WSL
image retained superseded Kerberos/SASL packages. Repacking produced a distinct archive,
33,332,199 bytes, SHA-256
`1d9437f1666f9049878286c00286b9ac3b308acbc27e3067f714e7d80890f9e5`, now named by the
Linux pin. The openEMS/CSXCAD wheels are byte-identical; the native-library wheel changed.
The earlier fresh-runtime result belongs to the original archive above. Exact corresponding
sources were retained for all 42 Ubuntu source packages and the three native Git revisions; a
separate review rehashed 140 retained files and checked 91 archive references against their
`.dsc` hashes. This source review covers the solver pack, not AppImage desktop dependencies.

### Updated runtime and local AppImage evidence

The subsequent runtime check used source `05e544c2e0ec2d17afaed6777de7ae1501b45e5d` and the
updated `1d9437f1…90f9e5` archive above. Only the staged native-pack URL changed to an owned
loopback HTTP endpoint; pinned hashes stayed unchanged. The pack URL was unpublished on December 2.

| Check | Recorded result |
| --- | --- |
| Fresh HTTP installation | 8.537 s; one complete native-archive GET; archive hash matched the pin |
| Source-isolated imports | 100 native file hashes matched; 87 libraries loaded from the managed runtime; 92 installed application files matched the staged source |
| App-only refresh | 0.289 s; no additional archive GET; native hashes unchanged, stale application file removed and workspace sentinel preserved |
| Coarse CPU smoke | Two threads; 100,842 solver cells; 7,200 timesteps; 13.61 s solver time, 16.225 s wall time; `converged=true`, final energy bound at or below −30 dB |
| Historical full Python suite | At `05e544c2`: 3,191 tests, one failure and one error. The Hallen rank defect and host-dependent Debian usrmerge mock were subsequently fixed. |
| Focused follow-up | At `c300ac0ca25186dc048a99525a70b3563527eede`: 19 analytic tests and 18 pack-builder tests passed on each of Windows and Linux. |
| Final full Python suites | At `c300ac0`: 3,193 tests, OK on both systems; Windows 27 skips / 332.386 s, Linux 65 skips / 209.462 s. |
| Final Windows browser suite | At `c300ac0`: 366 steps, zero failures, 762 s; two explicit solver skips, no logged scenario retry. No additional visual sampling or native GUI claim. |
| Local debug AppImage | Built from `c300ac0ca25186dc048a99525a70b3563527eede` in 70.208 s; updater artifacts disabled; no signing or publication |
| AppImage resource inspection | Actual extracted SquashFS: all 280 resources matched, zero mismatches, including HF examples, `analytic.py` and the Linux installer |

The coarse run is a runtime smoke check, not numerical validation. The debug AppImage build
does not establish release signing, installed native GUI behavior or updates. Receipts include
`updated-runtime-cohort-receipt.json`, `linux-smoke-receipt.json`, `linux-tests-receipt.json`,
`focused-windows-receipt.json` and `appimage-debug-build-receipt.json` in the evidence directory above.

The AppImage contains GTK, WebKit and GStreamer desktop libraries. Of 165 regular ELF files,
163 matched 110 Debian packages; the other two are Fairbeam and `AppRun.wrapped`. Of those
110 packages, 83 lack an exact package/version entry in the managed solver pack inventory.
Inspection of 41 typelibs and 37 schema files added 18 packages, bringing the expanded manifest
to 128 identified packages. An evidence-only snapshot retains 101 distinct license text files;
the debug artifact predates their integration. A follow-up retained all 88 exact Debian source versions,
verified 201 archive references and independently rehashed 289 source files. Three superseded
versions came from official Launchpad records; independent GPG verification is not claimed.
The AppRun, generated GTK hook and outer runtime source identities were also established from
primary assets and build logs. Those logs identify six static runtime dependencies, including
mimalloc, which is missing from the upstream aggregate notice. The December 3 manifest incorporates
updated elfutils, GStreamer and systemd packages. The separate Linux notice contains
237 distinct texts covering 128 Ubuntu packages and nine helper components. For every build,
`scripts/check-linux-appimage.py` compares the extracted desktop payload, symlink targets,
outer runtime and embedded resources with the reviewed manifest and checkout. It allows
Fairbeam's executable to change on rebuild and masks the 16-byte runtime digest slot.
This check does not establish binary reproducibility.

## Experimental desktop package build

`src-tauri/tauri.linux.conf.json` replaces the macOS bundle targets with a Debian package on Linux.
It keeps the existing application ID, version and resources, and disables updater artifact creation.
This remains an unsigned developer package, not the AppImage updater route. The historical
package below used an **external openEMS Python environment**. Current builds inherit the new
Linux managed-runtime resources. The historical package did not test that installation path.
Use `tauri.linux.release.conf.json` for the separate AppImage path; do not combine this experimental
Debian configuration with `tauri.release.conf.json`.

On Ubuntu 24.04 x86_64, install Rust and the [Tauri Linux prerequisites](https://v2.tauri.app/start/prerequisites/)
(including WebKitGTK 4.1, GTK 3, OpenSSL, libxdo, Ayatana AppIndicator and librsvg development
packages), plus `pkg-config` and `patchelf`. Then, from this checkout:

```bash
npm ci
npm run check:linux-desktop
npm run check:licenses
npm run desktop:build:linux -- -- --locked
# Inspect the developer package; this does not install it.
dpkg-deb --info src-tauri/target/release/bundle/deb/*.deb
```

The build command invokes the normal frontend build and writes the `.deb` under
`src-tauri/target/release/bundle/deb/`. The `check:linux-desktop` command only checks configuration
contracts; it does not compile Rust, launch the shell or validate the package.

The manually triggered **Linux desktop build (experimental)** workflow in
`.github/workflows/linux-desktop.yml` uses Ubuntu 24.04, builds with the Cargo lockfile, inspects
package metadata and the extracted executable/desktop entry, and retains a seven-day Actions
artifact. It has read-only repository permissions, no push/PR trigger, no release upload and no
signing keys. It does not install openEMS, run simulations or exercise a graphical session.
An Actions build pass is therefore only packaging evidence, not desktop support qualification.

### Recorded package build

[Actions run 38099239648](https://github.com/ismailakdag/fairbeam/actions/runs/38099239648)
completed successfully on October 11, 2026. The downloaded `.deb` was hashed separately from the
Actions artifact ZIP.

| Evidence | Result |
| --- | --- |
| Source / runner | `bedfffc0b68adc46fda4a0bcdced60cc77202d83` / Ubuntu 24.04, amd64 |
| Package | `Fairbeam_0.7.2_amd64.deb`, 12,377,632 bytes |
| Package SHA-256 | `3BFAFC45C4EB433EF21B7DA4FABBCB5F864978B12B0C28A354051F94214B3C6D` |
| Build / notices | Locked Cargo release build, Debian bundling and license gate passed |
| Extracted package | `dpkg-deb` architecture `amd64`; executable `usr/bin/fairbeam`; one desktop entry with `Exec=fairbeam` |
| Linux Rust test | One reveal-path test passed: only an existing file's parent is passed as one literal argument; no file manager was launched |

The `0.7.2` filename is package metadata, not a new release of the `v0.7.2` tag: this source commit
is newer than that tag. The artifact is retained for seven days for developer inspection, not an
official download or updater target. This run did not install the package, launch its GUI, install
a managed solver runtime or perform a native EM simulation. The Debian source/runtime evidence
later in this document is a separate historical test.

For manual desktop verification, first prepare the CPU environment with the source installer
below. The shell can discover `~/opt/openEMS/venv/bin/python`; for a custom prefix, select its
Python in the setup screen. `FAIRBEAM_PYTHON` selects the browser launcher runtime, not the desktop shell. Use a disposable workspace and verify startup, file dialogs,
cancel/quit cleanup and resource discovery before trying a coarse solver run. Keep the existing
browser workflow as the tested source route until those checks have been completed.


The workflow also requires `scripts/check-linux-package-install.py` to pass in a disposable
`ubuntu:24.04` amd64 Docker container. It installs the local `.deb` with its declared dependencies,
checks unresolved shared libraries **before** adding diagnostic tools, validates ELF/desktop/icon
metadata and bundled resources, then purges the package and verifies an owned workspace sentinel.
The log records the source commit, package SHA-256/size and container image identity; it is kept
for seven days. The wrapper never runs `apt` on the host and cleans up only its own container.
Use this only with a trusted, locally built package: package installation runs its maintainer
scripts inside the container. A pass does not verify GUI startup, a real user's workspace,
openEMS, managed runtime installation or updates. Adding this gate is not itself a passing
installation result; retain a successful workflow run as evidence before claiming that result.

The desktop Rust notices include the Linux x64 dependency graph; the workflow checks them before
upload. This Debian package depends on distribution-managed GTK/WebKit libraries; the historical
external solver environment is user-managed. The separate AppImage bundles native desktop
libraries and requires its own exact notices/source inventory before publication. “Show in
folder” opens the containing directory with `xdg-open` (the Debian package depends on
`xdg-utils`); it does not select the file. Verify this on the target graphical desktop as part of
manual testing. Source/path tests do not establish file-manager integration.

## Requirements

The remaining sections describe the separate source/browser workflow. Its compiler and Python
requirements do not apply to the managed first-run installer described above.

- Linux with a C/C++ compiler and development libraries (Debian 13 x86_64 was tested)
- Python 3.10+ with development headers and `venv`; Python 3.12.14 was tested
- Node.js 22.12.0+ and npm for the viewer and repository checks; Node 24.19.0/npm 11.9.0 were tested
- Git, CMake, make, network access to the official GitHub sources and Python/npm registries
- A modern browser with WebGL for the viewer

On Debian/Ubuntu, review and run these system-package commands yourself:

```bash
sudo apt-get update
sudo apt-get install build-essential git cmake pkg-config python3-dev python3-venv \
  libhdf5-dev libtinyxml-dev libboost-all-dev libcgal-dev libvtk9-dev
```

The installer never invokes `sudo`, `apt`, or an upstream system-package installer. VTK's
package can bring additional dependencies; Qt/AppCSXCAD is not built by this setup. Other
Linux distributions need equivalent development packages; consult the
[upstream requirements](https://docs.openems.de/en/latest/install/requirements.html).

## Install and launch

From the repository root:

```bash
# Native CPU libraries and Python bindings, then this checkout's fairbeam package
scripts/install-openems-linux.sh

# Built viewer
npm ci
npm run build

# Viewer and Python API together; opens the local browser on an available port
scripts/run-linux.sh
```

The launcher uses the existing `fairbeam app` command, binds to `127.0.0.1`, and keeps the server
in the foreground. Stop it with Ctrl+C. Run `npm run build` again after frontend edits. Python
is installed editable from this checkout, so Python edits do not require a reinstall.

For a headless machine or a fixed port:

```bash
scripts/run-linux.sh --no-browser --port 5320
# Open http://127.0.0.1:5320 on the same machine
scripts/run-linux.sh --help
```

All arguments are forwarded to `fairbeam app`, including `--models`, `--projects`, `--jobs`,
`--sim-root`, and `--ui`. The default model/project directories are in this checkout; raw solver
output and job history use its `.sim` directory. See [RUN-SERVER.md](RUN-SERVER.md) for details.
The server runs your Python models with your account's permissions; it is not a Python sandbox.

### Custom paths and an existing installation

```bash
PREFIX="$HOME/opt/fairbeam Linux" SRC="$HOME/opt/openems Linux sources" JOBS=2 \
  scripts/install-openems-linux.sh
PREFIX="$HOME/opt/fairbeam Linux" scripts/run-linux.sh

# Or select an existing interpreter with working openEMS, CSXCAD and fairbeam imports
PREFIX="/path/to/openEMS" FAIRBEAM_PYTHON="/path/to/venv/bin/python" \
  scripts/run-linux.sh --no-browser
```

Installer settings:

- `PREFIX`: native libraries and `venv/`; default `~/opt/openEMS`
- `SRC`: cached upstream checkout and build directories; default `~/opt/openems-src-linux`
- `PYTHON`: interpreter used when creating a new venv; default `python3`
- `JOBS`: native compile parallelism; default 2, or use 1 for a low-memory machine
- `CC`/`CXX`: compilers; default `gcc`/`g++`

An existing importable `PREFIX/venv` is reused without rebuilding or upgrading openEMS/CSXCAD.
A normal installer run still installs Fairbeam from the current checkout. An invalid existing
venv is rejected before native files are written. If the venv is valid but the native bindings
cannot import, the installer rebuilds the native components and may replace their installed
files; choose a new `PREFIX` and `SRC` to preserve an older installation.

A source checkout at a different upstream revision, one with tracked changes, or a CMake cache
for another install prefix is left alone and rejected; choose another `SRC`. Reusing build
caches across prefixes can retain the older library paths. For a clean rebuild, choose both
a new `PREFIX` and a new `SRC`.

The installer builds fparser, CSXCAD and openEMS individually, then their Python bindings. New
builds use the pinned upstream revisions below; Python dependencies come from the configured pip
registry and are not locked. Both scripts add `PREFIX/lib` and `PREFIX/lib64` to
`LD_LIBRARY_PATH`, preserving any existing value. When running the Python CLI directly with a
custom native prefix, use the same library path if imports cannot locate the shared libraries.

## Minimal verification

The first check is read-only and does not download, install, simulate or launch a server:

```bash
scripts/install-openems-linux.sh --check

# Set PREFIX here if the installation is not in the default directory
export PREFIX="${PREFIX:-$HOME/opt/openEMS}"
export LD_LIBRARY_PATH="$PREFIX/lib:$PREFIX/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
# The suite expects the default mesh limit, not a user-provided override
env -u FAIRBEAM_MAX_CELLS "$PREFIX/venv/bin/python" -m unittest discover -s python/tests -q

# One small CPU simulation; writes only into a fresh temporary folder
smoke_dir="$(mktemp -d)"
"$PREFIX/venv/bin/python" -m fairbeam run python/models/dipole.py \
  --set mesh_div=10 --points 101 --end-db=-30 --threads 2 --engine cpu \
  --name linux-smoke --out "$smoke_dir/projects" --sim-root "$smoke_dir/sim"
printf 'Smoke results: %s\n' "$smoke_dir"
```

Run simulations one at a time. This deliberately coarse dipole is a runtime smoke test, not a
mesh-converged accuracy benchmark. Repository frontend checks are described in
[FROM-SOURCE.md](FROM-SOURCE.md#tests).

## Tested configuration and limits

Tested on September 30, 2026 using Fairbeam source commit
`d3de9af23b6d8c31295387b346e395d46707d6e6` and the following official upstream sources:

| Component | Tested revision/version |
| --- | --- |
| Linux | Debian GNU/Linux 13 (trixie), x86_64 |
| Python | 3.12.14 |
| Compiler / CMake | GCC/G++ 14.2.0 / CMake 3.31.6 |
| openEMS-Project | `9f5cdd4d71cae312633ab0b2c1db64867f8c782b` |
| openEMS | `5b1ecb1244e6bd192d83efdf2bc84e5f83c96047` (`v0.37.0-rc3-16-g5b1ecb1`) |
| CSXCAD | `bd2c133392d93251b640da1f8e2367163f00b7f5` (`v0.7.0-rc3-1-gbd2c133`) |
| fparser | `4b9c845b449b520c4b8c5f23c74cd04820084f81` |
| Native dependencies | Boost 1.83, HDF5 1.14.5, VTK 9.3.0, TinyXML 2.6.2, CGAL 6.0.1 |
| Python dependencies | NumPy 2.5.3, h5py 3.16.0, Cython 3.3.0, setuptools 84.0.0 |
| Frontend tools | Node 24.19.0, npm 11.9.0 |

The test did not use system packages: the Debian development/runtime packages were extracted into
a local directory, with their paths supplied through `CMAKE_PREFIX_PATH`, a test-only
`CMAKE_TOOLCHAIN_FILE`, compiler flags and `LD_LIBRARY_PATH`.
The final installer completed an end-to-end build in initially empty source and runtime
directories, both containing spaces, in 177.4 seconds. This included cloning the pinned
upstream sources, compiling all three native libraries and both Python bindings, creating a
venv, installing Fairbeam and checking imports. The ordinary apt-installed dependency layout
on another host has not been tested separately.

The installer's reuse path also passed, including bootstrapping missing `pip` with venv-local
`ensurepip`. Five regression tests verify read-only checks and rejection of invalid venvs or
build caches for another prefix before native files are written. Launcher path/argument
handling, including a relative venv interpreter, passed. The launcher served the built viewer
and answered local health/API checks, then stopped cleanly.

The 100,842-cell CPU dipole smoke run converged after 7,200 timesteps with two threads. It took
13.8 seconds wall time and about 101 MiB peak process RSS, with S11 about −37.6 dB at 2.4 GHz,
maximum directivity 2.19 dBi and radiation efficiency 98.17%. These figures describe that run,
not a performance guarantee.

The final freshly installed runtime repeated the same smoke in 14.9 seconds, converged at
7,200 timesteps, and matched the original S11/impedance arrays within relative tolerance
`1e-8` and absolute tolerance `1e-10`. Its launcher also passed health, UI-file and result-bundle
HTTP checks and shut down cleanly.

`npm run build` (including TypeScript checking), `npm run check:designer`, and
`npm run check:exports` passed. The build reported an oversized main-chunk warning and
mixed static/dynamic import warnings.

Direct imports and geometry export also passed. A full Python suite run with the default mesh
limit completed 799 tests in 146.3 seconds: 778 passed, 20 skipped and one failed. The analytic
dipole `DipoleTest.test_moment_method_reference` predicts a resonance near 2.53 GHz, outside the
expected 2.42–2.47 GHz interval; its MoM matrix is numerically rank-deficient (99 of 100 at
2.44 GHz). This was unresolved at that historical revision. The later Hallen parity correction
and its final Windows/Linux suites are recorded above; they do not retroactively change this run.

The manual browser fixture and `npm run check:scenarios -- --skip-run` could not start a browser in
this configuration, so no app browser assertions, graphical interaction or WebGL rendering pass is
claimed. Native Tauri packaging was not tested in that September 30 source run; the later Ubuntu
CI packaging evidence above is separate. GPU acceleration, installed desktop behavior, other Linux
distributions/architectures and official Linux delivery were outside that test.
