"""Build an isolated CPU experiment from the pinned sources. Never installs or runs a solver."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
REVISION = "12cd91de21548987b835ce21f10fd8421d74da78"
HEADER = "v0.37.0-rc3-11-g12cd91d"
PACK = "319c84dc44d3a8e98c02d54eaed71afe7bf243f5755d7149c214619b4b63cd36"
SOURCE = "3419ac91b204d5c15d55aa25bef4c1bbdba442c3a285cbdb139dcf62c6ab72f6"
TRIPLET = "x64-windows-cpu-study"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("native", "pack", "source-pack", "installed", "toolchain", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if sys.platform != "win32" or os.getenv("VSCMD_ARG_TGT_ARCH") != "x64":
        parser.error("Use an x64 MSVC developer prompt with CMake and Ninja on PATH")
    if digest(args.pack) != PACK or digest(args.source_pack) != SOURCE:
        parser.error("Expected the original ncpu1-tdio1-r1 Windows archives")
    native = args.native.resolve(strict=True)
    installed = args.installed.resolve(strict=True)
    dep = (installed / TRIPLET).resolve(strict=True)
    toolchain = args.toolchain.resolve(strict=True)
    if not (native / ".git").exists():
        parser.error("Supply a local openEMS clone with the rc3 tag and revision")
    work = args.out.resolve()
    if work.is_relative_to(native) or work.is_relative_to(HERE.parents[1]):
        parser.error("Build outside the source checkouts")
    work.mkdir()  # refuses existing directories
    src, obj, prefix = work / "src", work / "obj", work / "openEMS"
    subprocess.run(["git", "clone", "--no-hardlinks", "--no-checkout", "-c",
                    "core.autocrlf=false", "-c", "core.eol=lf", native, src], check=True)
    subprocess.run(["git", "checkout", "--detach", REVISION], cwd=src, check=True)
    header = subprocess.check_output(["git", "describe", "--tags"], cwd=src, text=True).strip()
    if header != HEADER:
        raise ValueError("Unexpected git describe output: " + header)
    subprocess.run([sys.executable, HERE / "apply-closed-alpha-sheets.py", "--source", src], check=True)

    # Overlay exactly the ten disjoint CPU and HDF5 files used by the released pack.
    cpu = dict(re.findall(r'"(FDTD/[^ ]+) ([a-f0-9]{64})"', (HERE / "apply-macos.sh").read_text()))
    io = json.loads((HERE / "hdf5-td-batch.json").read_bytes())
    if len(cpu) != 7 or len(io["files"]) != 3 or io["base_commit"] != REVISION:
        raise ValueError("Incompatible CPU or HDF5 recipe")
    with zipfile.ZipFile(args.source_pack) as z:
        for name, expected in (cpu | io["files"]).items():
            data = z.read("openEMS/" + name)
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError("Unexpected source file: " + name)
            (src / name).write_bytes(data)
    with zipfile.ZipFile(args.pack) as z:
        z.extractall(work)

    flags = "/MD /O2 /Ob2 /DNDEBUG /fp:precise"
    options = dict(
        CMAKE_BUILD_TYPE="Release", CMAKE_WINDOWS_EXPORT_ALL_SYMBOLS="ON",
        CMAKE_EXPORT_COMPILE_COMMANDS="ON", CMAKE_INSTALL_PREFIX=work / "stage",
        CMAKE_C_FLAGS_RELEASE=flags, CMAKE_CXX_FLAGS_RELEASE=flags,
        CMAKE_TOOLCHAIN_FILE=toolchain, VCPKG_MANIFEST_MODE="OFF", VCPKG_APPLOCAL_DEPS="OFF",
        VCPKG_INSTALLED_DIR=installed, VCPKG_TARGET_TRIPLET=TRIPLET, VCPKG_HOST_TRIPLET="x64-windows",
        VCPKG_OVERLAY_TRIPLETS=HERE / "triplets",
        CMAKE_FIND_USE_PACKAGE_REGISTRY="FALSE", CMAKE_FIND_USE_SYSTEM_PACKAGE_REGISTRY="FALSE",
        CMAKE_PREFIX_PATH=f"{dep.as_posix()};{prefix.as_posix()}",
        TinyXML_ROOT_DIR=dep, HDF5_ROOT=dep, Boost_DIR=dep / "share/boost",
        VTK_DIR=dep / "share/vtk", CGAL_DIR=dep / "share/cgal",
        Boost_USE_STATIC_LIBS="OFF", Boost_USE_STATIC_RUNTIME="OFF",
        ENABLE_CUDA="OFF", ENABLE_FLUSH_TO_ZERO="ON",
        CSXCAD_ROOT_DIR=prefix, FPARSER_ROOT_DIR=prefix, CSXCAD_INCLUDE_DIR=prefix / "include/CSXCAD",
        CSXCAD_LIBRARIES=prefix / "lib/CSXCAD.lib", fparser_LIBRARIES=prefix / "lib/fparser.lib",
    )
    definitions = [f"-D{k}={v.as_posix() if isinstance(v, Path) else v}" for k, v in options.items()]
    subprocess.run(["cmake", "-S", src, "-B", obj, "-G", "Ninja", *definitions], check=True)
    subprocess.run(["cmake", "--build", obj, "--target", "openEMS", "--parallel", "1"], check=True)
    dll = obj / "openEMS.dll"
    if b"Experimental periodic conducting-sheet topology enabled" not in dll.read_bytes():
        raise ValueError("Built library has no periodic sheet activation marker")
    sha = digest(dll)
    # Fairbeam uses the pack marker to enable defaults for released libraries.
    # Remove that status before replacing the DLL, even if copying later fails.
    (prefix / "openems-pack.json").rename(work / "original-pack.json")
    shutil.copyfile(dll, prefix / dll.name)
    if digest(prefix / dll.name) != sha:
        raise ValueError("Staged library differs")
    (work / "experiment.json").write_text(json.dumps(dict(
        revision=REVISION, dll=sha, compiler=os.getenv("VCToolsVersion"),
        sdk=os.getenv("WindowsSDKVersion"), definitions=definitions,
        commands=digest(obj / "compile_commands.json"), qualified=False), indent=2), encoding="utf-8")
    print("Local experimental openEMS.dll SHA-256", sha)


if __name__ == "__main__":
    main()
