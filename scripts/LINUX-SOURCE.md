# Linux third-party source and rebuild instructions

`fairbeam-linux-x86_64-sources-1.tar` covers the Ubuntu 24.04 x86-64 solver pack
identified by `pack_sha256` in [the manifest](linux-source-inputs.json) and the
listed native AppImage dependencies. Obtain Fairbeam itself and its installer,
lockfiles and desktop build configuration from the source revision accompanying
the binary. Use the notices in that release and the license files in the
individual source trees. The Fairbeam LICENSE applies to Fairbeam code.

## Verify and unpack

Run this from the matching Fairbeam checkout with Python 3.11 or newer.

```sh
python3 scripts/linux-corresponding-source.py --verify fairbeam-linux-x86_64-sources-1.tar
tar xf fairbeam-linux-x86_64-sources-1.tar
cd fairbeam-linux-sources
```

Verification compares the file list, tar headers, sizes, SHA-256 values and
Ubuntu source descriptors against the checkout without extracting anything.
It prints the archive SHA-256. Compare that with the release checksum.
It does not authenticate upstream signatures. Use a separate work directory
for each build and review third-party build scripts before running them.

## Ubuntu packages

In the manifest, `ubuntu` maps descriptor filenames to source package, exact
version (including epoch) and uses. Match a binary to its source using the
solver pack's `sources.json` or the AppImage notices. Each signed or unsigned
`.dsc` is accompanied by all the archive files it references, including Ubuntu
packaging and patches. Shared sources appear once. The `files` entries record
byte length and SHA-256.

For example, in a disposable Ubuntu 24.04 amd64 build environment with
`build-essential`, `dpkg-dev` and the relevant Ubuntu package repositories enabled,
use the following commands to unpack GLib, apply the distribution patches and
build local packages. Edit the unpacked source before building. For another
package, substitute its descriptor. Some packages require additional resources
or a particular version of a build dependency.

```sh
dpkg-source -x ubuntu/glib2.0_*.dsc glib-local
cd glib-local
sudo apt-get build-dep .
dpkg-buildpackage -b -us -uc
cd ..
```

Use `dpkg-deb -x` on the resulting package to get a replacement library.
Keep its original ABI and SONAME. For a header library such as CGAL or Boost,
install the changed development package in the disposable build environment
and recompile its consumers.

## Solver and Python bindings

Install `build-essential`, `cmake`, `pkg-config`, `patchelf`, `libhdf5-dev`,
`libtinyxml-dev`, `libboost-all-dev`, `libcgal-dev` and `libvtk9-dev` on
Ubuntu 24.04 amd64. Use CPython 3.13.15 with development headers and venv
support. Start in the extracted archive root with Bash. The three component
trees are unmodified Git archives. The version overrides restore Python
metadata normally derived from Git. CMake uses its base version string when
Git history is absent.

```bash
set -eu
mkdir src
python3 -c 'import json; print(json.dumps(json.load(open("scripts/linux-source-inputs.json"))["native"]))' > src/sources.json
for c in fparser CSXCAD openEMS; do
  mkdir "src/$c"
  tar xf solver/"$c"-*.tar.gz -C "src/$c" --strip-components=1
done
```

Make local edits now. For a different source release, update the source
manifest and version overrides to describe the code actually used.

```bash
prefix="$PWD/prefix"
for c in fparser CSXCAD openEMS; do
  cmake -S "src/$c" -B "build-$c" -DCMAKE_BUILD_TYPE=Release \
    "-DCMAKE_INSTALL_PREFIX=$prefix" "-DCMAKE_PREFIX_PATH=$prefix" \
    "-DFPARSER_ROOT_DIR=$prefix" "-DCSXCAD_ROOT_DIR=$prefix" \
    "-DCMAKE_INSTALL_RPATH=$prefix/lib;$prefix/lib64"
  cmake --build "build-$c" --parallel 2
  cmake --install "build-$c"
done
python3.13 -m venv "$prefix/venv"
py="$prefix/venv/bin/python"
"$py" -m pip install setuptools==84.2.1 wheel==0.48.0 setuptools-scm==10.3.4 \
  cython==3.3.2 numpy==2.5.5 h5py==3.16.0 matplotlib==3.11.2
export CSXCAD_INSTALL_PATH="$prefix" OPENEMS_INSTALL_PATH="$prefix"
export LD_LIBRARY_PATH="$prefix/lib:$prefix/lib64"
SETUPTOOLS_SCM_PRETEND_VERSION=0.7.0rc3.post1.dev1+gbd2c13339 \
  "$py" -m pip install --no-build-isolation --no-deps src/CSXCAD/python
SETUPTOOLS_SCM_PRETEND_VERSION=0.37.0rc3.post1.dev11+g12cd91de2 \
  CSXCAD_PYSRC_PATH='git+https://github.com/thliebig/CSXCAD.git@bd2c133392d93251b640da1f8e2367163f00b7f5#subdirectory=python' \
  "$py" -m pip install --no-build-isolation --no-deps src/openEMS/python
python3 scripts/build-openems-linux-pack.py --prefix "$prefix" --venv "$prefix/venv" \
  --source-manifest src/sources.json --out pack
(cd pack && sha256sum -c ./*.sha256)
tar xf pack/*.tar.gz -C pack
unset LD_LIBRARY_PATH
```

The CSXCAD URL supplies dependency metadata. The commands install the local
trees. The packer relocates libraries and bindings with `patchelf` and writes
three wheels. To use a changed pack, install all three with
`python -m pip install --force-reinstall --no-deps pack/*/*.whl` into a
separate CPython 3.13 environment containing Fairbeam's runtime dependencies.
Alternatively replace an ABI-compatible library in that environment's
`site-packages/fairbeam_openems_libs`, preserving the filename and
`$ORIGIN` search path. Select the environment's Python in desktop setup.
Verify the imports with `python -c 'import CSXCAD, openEMS'`. The managed
installer checks the official pack hash, and repair can replace local changes.

## Desktop libraries and launchers

In a fresh directory run `./Fairbeam.AppImage --appimage-extract` using your
actual AppImage filename. Change the relevant library under `squashfs-root/usr`,
preserving symlinks. Check the original runpath with `patchelf --print-rpath`
and set the same path on the replacement if needed. Run
`./squashfs-root/AppRun` to use the extracted application. Check loaded paths
with `LD_DEBUG=libs` or the process's memory map.

The outer `AppRun` and `apprun-hooks/linuxdeploy-plugin-gtk.sh` inside the
extracted tree are editable shell scripts. The GTK hook generator is in
`helpers/linuxdeploy-plugin-gtk-dda522b.tar.gz`. For `AppRun.wrapped`,
extract `helpers/AppImageKit-5735cc5.tar.gz`, enter its source root, edit
`src/AppRun.c` and compile it with the definitions from `src/CMakeLists.txt`.

```sh
cc -O2 -D_FILE_OFFSET_BITS=64 -DENABLE_BINRELOC -DGIT_COMMIT='"5735cc5"' \
  src/AppRun.c -o AppRun.wrapped
```

Copy the result over `squashfs-root/AppRun.wrapped`. To rebuild the Fairbeam
executable, see `docs/LINUX.md` in the matching Fairbeam source checkout.

## Relink the AppImage runtime with a modified libfuse

The ELF runtime preceding SquashFS statically links libfuse 3.15.0 and
squashfuse 0.5.2. Changing the host's FUSE library cannot change this runtime.
The full runtime source includes its linker script, Makefile and upstream
`patches/libfuse/mount.c.diff`. The build compiles the application code and
links it with the new static library. No Fairbeam signing key is needed to
run a modified local image.

From the archive root, prepare the upstream Docker build for Linux amd64.
The following changes select the archived inputs while preserving the
upstream checksum checks and build flags.

```bash
mkdir type2
tar xf helpers/type2-runtime-fedfad51.tar.gz -C type2 --strip-components=1
cp helpers/fuse-3.15.0.tar.xz helpers/squashfuse-0.5.2.tar.gz type2/
cd type2
echo 'https://github.com/AppImage/type2-runtime/commit/fedfad5' > src/runtime/version
sed -i '/^COPY patches/i COPY fuse-3.15.0.tar.xz squashfuse-0.5.2.tar.gz /tmp/' scripts/docker/Dockerfile
sed -i -e '/^wget .*libfuse/c cp /tmp/fuse-3.15.0.tar.xz .' \
       -e '/^wget .*squashfuse/c cp /tmp/squashfuse-0.5.2.tar.gz 0.5.2.tar.gz' \
       scripts/common/install-dependencies.sh
```

Put your patch in `patches/libfuse/local.diff`. In
`scripts/common/install-dependencies.sh`, after the existing mount patch
and before `mkdir build`, add `patch -p1 < /tmp/patches/libfuse/local.diff`.
This applies your changes to the patched tree before Meson builds libfuse.
In a rootless build container, add `-Duseroot=false` to `meson setup` in
that script to skip device creation and privileged installation of the mount
helper. The runtime only needs the static library and headers.

The original [upstream build](https://github.com/AppImage/type2-runtime/actions/runs/39320578745/job/118293253809)
used Alpine 3.21 with image digest
`sha256:ce64758a109eb420d874a118f87920e625e12d3634e03b4a5573fd9f6e5d3507`.
Its other static dependencies were musl 1.2.5-r11, zstd 1.5.6-r2,
zlib 1.3.2-r1 and mimalloc2 2.1.7-r0. The Dockerfile uses live APK repositories.
To build those packages yourself, use the corresponding `helpers/alpine`
recipes with Alpine's `abuild -r`, placing the tarballs from `helpers` in
the abuild source cache. Install the resulting development and static packages
in the build container before the dependency script runs. The mimalloc2
recipe supplies the secure static build.

```bash
ARCH=x86_64 bash scripts/docker/build-with-docker.sh
cd ..
ARCH=x86_64 appimagetool --runtime-file type2/runtime-x86_64 \
  squashfs-root Fairbeam-local.AppImage
```

Use an x86-64 `appimagetool` and set the extracted tree path as appropriate.
Test the new image on a FUSE-capable desktop to exercise the recompiled
library. The official update signature covers only the original image.

A local test used these helper sources in an unprivileged Alpine 3.21.10
container under WSL. The modified `fuse_kern_mount` printed a diagnostic
while mounting a one-file test image. Its launcher ran on a FUSE filesystem
and exited successfully despite a warning about finding a mount helper.
This test used newer musl, zlib and zstd packages from Alpine and a private
mount namespace. It did not test Docker, appimagetool or the Fairbeam GUI.

## Recreate the source archive

From the matching checkout, run the following with the three directories from
the unpacked archive or equivalent staging directories. The output must be new.

```sh
python3 scripts/linux-corresponding-source.py --out fairbeam-linux-x86_64-sources-1.tar \
  --solver fairbeam-linux-sources/solver --ubuntu fairbeam-linux-sources/ubuntu \
  --helpers fairbeam-linux-sources/helpers
```

For fresh inputs, use `apt-get source --download-only PACKAGE=VERSION` or
the exact Ubuntu source publication on Launchpad. Use the manifest's
`helper_urls` and the three native Git revisions. For each native repository,
use `git archive --format=tar.gz --prefix=NAME-REVISION/ REVISION`. The
packer checks archived files against the locked bytes. Compression tools or
upstream hosting can produce different bytes for identical trees.

The source archive has deterministic metadata. A full rebuild from these
instructions remains unverified. Compiler versions, system
packages, Git metadata, paths and timestamps can change the resulting binaries.
This archive excludes the full toolchain, separate Python downloads and
Fairbeam's own application source. Before distributing any new binary, compare
its actual contents to the inventory and make the matching source and notices
available with it.
