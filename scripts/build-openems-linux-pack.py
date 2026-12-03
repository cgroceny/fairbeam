"""Package an existing Linux x86_64 CPython 3.13 openEMS build; compile nothing.

Usage: python scripts/build-openems-linux-pack.py --prefix /opt/openEMS \
    --venv /opt/openEMS/venv --source-manifest sources.json --out dist-runtime

The JSON input has a ``components`` list. Each source-built component requires name,
version, license, source (HTTPS URL), revision (commit or source archive SHA-256),
license_files (paths relative to the JSON or absolute), and library basename globs
in ``libraries``. The CSXCAD/openEMS entries also name their Python ``packages``.
Statically linked dependencies can declare ``embedded_in`` library globs. Header-only
Debian dependencies use top-level ``debian_embedded`` entries, for example
{"package": "libcgal-dev", "embedded_in": ["libCSXCAD.so*"]}. Their source version
and license texts are read from the installed Debian package, never invented as a
source commit. Debian libraries not explicitly declared use dpkg's installed version,
source package/version and copyright file. Missing attribution is a hard error.

Only glibc's explicitly listed base libraries remain external. All other DT_NEEDED
dependencies are copied into one wheel, with relative $ORIGIN RUNPATHs on every
ELF. This is a native linux_x86_64 wheel, NOT a manylinux portability claim. The
manifest records required GLIBC symbol versions and the build distribution.
Nothing is downloaded, installed, signed, published or run through ldd.

References: https://man7.org/linux/man-pages/man8/ld.so.8.html
https://github.com/NixOS/patchelf
https://packaging.python.org/en/latest/specifications/binary-distribution-format/
"""

from __future__ import annotations

import argparse
import base64
import csv
import fnmatch
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, urlparse


LIBS_PKG = "fairbeam_openems_libs"
TAG = "cp313-cp313-linux_x86_64"
BASE_LIBS = frozenset({"libc.so.6", "libm.so.6", "libdl.so.2", "libpthread.so.0",
    "librt.so.1", "libresolv.so.2", "libutil.so.1", "libanl.so.1", "ld-linux-x86-64.so.2"})


def sh(*args: str) -> str:
    env = {k: v for k, v in os.environ.items() if k not in
           {"LD_LIBRARY_PATH", "LD_PRELOAD", "PYTHONPATH", "PYTHONHOME"}}
    env["LC_ALL"] = "C"
    return subprocess.run(list(map(str, args)), check=True, capture_output=True,
                          text=True, env=env, stdin=subprocess.DEVNULL).stdout


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_elf(path: Path) -> bool:
    with path.open("rb") as stream:
        return stream.read(4) == b"\x7fELF"


def check_elf(path: Path) -> None:
    with path.open("rb") as stream:
        header = stream.read(20)
    if (len(header) < 20 or header[:6] != b"\x7fELF\x02\x01"
            or int.from_bytes(header[18:20], "little") != 62):
        raise ValueError(f"not a little-endian ELF64 x86_64 binary: {path}")


@dataclass(frozen=True)
class ElfInfo:
    needed: tuple[str, ...]
    rpaths: tuple[str, ...]
    soname: str | None = None


def elf_info(path: Path) -> ElfInfo:
    check_elf(path)
    text = sh("readelf", "--wide", "--dynamic", str(path))
    values = re.findall(r"\((NEEDED|RPATH|RUNPATH|SONAME)\).*?\[([^\]]*)\]", text)
    needed = tuple(value for key, value in values if key == "NEEDED")
    # RUNPATH replaces RPATH if both occur. Each copied object gets its own RUNPATH.
    run = [value for key, value in values if key == "RUNPATH"]
    paths = run or [value for key, value in values if key == "RPATH"]
    names = [value for key, value in values if key == "SONAME"]
    if len(names) > 1:
        raise ValueError(f"multiple ELF SONAMEs: {path}")
    return ElfInfo(needed, tuple(item for value in paths for item in value.split(":")),
                   names[0] if names else None)


def ldconfig_cache() -> dict[str, list[Path]]:
    result: dict[str, list[Path]] = {}
    command = shutil.which("ldconfig") or "/sbin/ldconfig"
    for line in sh(command, "-p").splitlines():
        match = re.match(r"\s*(\S+)\s+\(([^)]*)\)\s+=>\s+(\S+)\s*$", line)
        if match and "x86-64" in match[2]:
            result.setdefault(match[1], []).append(Path(match[3]))
    return result


def expand_rpath(value: str, loader: Path) -> Path:
    expanded = value.replace("${ORIGIN}", str(loader.parent)).replace("$ORIGIN", str(loader.parent))
    if not value or "$" in expanded or not Path(expanded).is_absolute():
        raise ValueError(f"unsupported or relative original ELF search path {value!r}: {loader}")
    return Path(expanded)


def resolve_dependency(name: str, loader: Path, info: ElfInfo,
                       search: list[Path], cache: dict[str, list[Path]]) -> Path:
    if "/" in name:
        candidate = expand_rpath(name, loader)
        candidates = [candidate]
    else:
        # The caller's prefix/search dirs are explicit build inputs, not the shell's
        # mutable LD_LIBRARY_PATH. Original object paths take precedence.
        candidates = [directory / name for directory in
                      [*(expand_rpath(r, loader) for r in info.rpaths), *search]]
        candidates += cache.get(name, [])
    for candidate in candidates:
        if candidate.is_file():
            real = candidate.resolve(strict=True)
            check_elf(real)
            return real
    raise ValueError(f"unresolved ELF dependency {name!r}, needed by {loader}")


def base_library(name: str, real: Path) -> bool:
    if name not in BASE_LIBS:
        return False
    trusted = {Path(p).resolve() for p in ("/lib/x86_64-linux-gnu", "/usr/lib/x86_64-linux-gnu", "/lib64", "/usr/lib64")}
    if real.parent not in trusted:
        raise ValueError(f"base library {name} resolved outside system directories: {real}")
    return True


def collect(roots: list[Path], search: list[Path], cache: dict[str, list[Path]]) -> tuple[dict[str, Path], set[str]]:
    found: dict[str, Path] = {}
    base: set[str] = set()
    todo = list(roots)
    seen: set[Path] = set()
    sonames: dict[str, Path] = {}
    while todo:
        binary = todo.pop().resolve(strict=True)
        if binary in seen:
            continue
        seen.add(binary)
        info = elf_info(binary)
        if info.soname:
            old = sonames.setdefault(info.soname, binary)
            if old != binary:
                raise ValueError(f"ELF SONAME collision {info.soname}: {old} and {binary}")
        for name in info.needed:
            real = resolve_dependency(name, binary, info, search, cache)
            base_name = Path(name).name
            if base_library(base_name, real):
                base.add(base_name)
                continue
            if not re.fullmatch(r"[A-Za-z0-9_.+\-]+", base_name):
                raise ValueError(f"unsafe dependency basename: {name!r}")
            old = found.setdefault(base_name, real)
            if old != real:
                raise ValueError(f"library basename collision {base_name}: {old} and {real}")
            todo.append(real)
    return found, base


def rewrite(binary: Path, runpath: str, libraries: dict[str, Path], base: set[str]) -> None:
    original = elf_info(binary)
    for name in original.needed:
        basename = Path(name).name
        if basename not in libraries and basename not in base:
            raise ValueError(f"uncollected dependency {name}: {binary}")
        if name != basename:
            sh("patchelf", "--replace-needed", name, basename, str(binary))
    os.chmod(binary, 0o755)
    sh("patchelf", "--set-rpath", runpath, str(binary))
    if original.soname and "/" in original.soname:
        sh("patchelf", "--set-soname", Path(original.soname).name, str(binary))
    actual = elf_info(binary)
    if actual.rpaths != (runpath,) or any("/" in n for n in actual.needed):
        raise ValueError(f"ELF relocation verification failed: {binary}")


def load_sources(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    components = data.get("components")
    if not isinstance(components, list) or not components:
        raise ValueError("source manifest needs a nonempty components list")
    names: set[str] = set()
    result = []
    for item in components:
        row = dict(item)
        for key in ("name", "version", "license", "source", "revision"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f"source component missing {key}")
        if not re.fullmatch(r"[A-Za-z0-9_.+\-]+", row["name"]) or row["name"] in names:
            raise ValueError("unsafe or duplicate source component name")
        names.add(row["name"])
        url = urlparse(row["source"])
        if url.scheme != "https" or not url.netloc or url.username or url.password:
            raise ValueError(f"source URL must be HTTPS without credentials: {row['name']}")
        if not re.fullmatch(r"[a-fA-F0-9]{40}|[a-fA-F0-9]{64}", row["revision"]):
            raise ValueError(f"source revision must be a full commit or archive SHA-256: {row['name']}")
        for key in ("libraries", "packages", "embedded_in"):
            value = row.setdefault(key, [])
            if not isinstance(value, list) or any(not isinstance(v, str) or not v or "/" in v or "\\" in v for v in value):
                raise ValueError(f"invalid {key} for {row['name']}")
        files = row.get("license_files")
        if not isinstance(files, list) or not files:
            raise ValueError(f"missing license texts: {row['name']}")
        row["license_files"] = [(path.parent / p).resolve(strict=True) for p in files]
        if any(not p.is_file() or p.stat().st_size == 0 for p in row["license_files"]):
            raise ValueError(f"empty or invalid license text: {row['name']}")
        result.append(row)
    embedded = data.get("debian_embedded", [])
    if not isinstance(embedded, list):
        raise ValueError("debian_embedded must be a list")
    for item in embedded:
        if not isinstance(item, dict) or set(item) != {"package", "embedded_in"}:
            raise ValueError("Debian embedded component needs only package and embedded_in")
        patterns = item["embedded_in"]
        if (not isinstance(patterns, list) or not patterns or
                any(not isinstance(p, str) or not p or "/" in p or "\\" in p for p in patterns)):
            raise ValueError("Debian embedded component needs nonempty library basename patterns")
        row = debian_package(item["package"], embedded=True)
        if row["name"] in names:
            raise ValueError("duplicate source component name")
        names.add(row["name"])
        row["embedded_in"] = list(patterns)
        result.append(row)
    return result


def debian_component(binary: Path) -> dict:
    # Older Debian package file lists may retain /lib although usrmerge resolves
    # the same file under /usr/lib. Query both actual aliases, never guess ownership.
    aliases = [binary]
    if binary.as_posix().startswith("/usr/lib/"):
        alias = Path(binary.as_posix()[4:])
        if alias.is_file() and alias.resolve() == binary.resolve():
            aliases.append(alias)
    owners: set[str] = set()
    for alias in aliases:
        try:
            query = sh("dpkg-query", "--search", str(alias)).splitlines()
        except subprocess.CalledProcessError:
            continue
        owners.update(line.rsplit(": ", 1)[0] for line in query if line.endswith(": " + str(alias)))
    if len(owners) != 1:
        raise ValueError(f"cannot attribute library to one installed Debian package: {binary}")
    return debian_package(owners.pop())


def debian_package(owner: str, *, embedded: bool = False) -> dict:
    """Attribute installed package content; only embedded headers may be arch all."""
    if not isinstance(owner, str) or not re.fullmatch(r"[a-z0-9][a-z0-9+.-]+(?::(?:amd64|all))?", owner):
        raise ValueError("invalid Debian package name")
    fields = sh("dpkg-query", "--show", "--showformat=${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\t${Architecture}\t${db:Status-Status}", owner).split("\t")
    allowed = {"amd64", "all"} if embedded else {"amd64"}
    if (len(fields) != 6 or fields[4] not in allowed or fields[5] != "installed" or not all(fields)
            or fields[0].split(":")[0] != owner.split(":")[0]
            or (":" in owner and owner.rsplit(":", 1)[1] != fields[4])):
        raise ValueError(f"incomplete Debian source metadata for {owner}")
    package, version, source, source_version, architecture, _ = fields
    copyright_path = Path("/usr/share/doc") / package.split(":")[0] / "copyright"
    if not copyright_path.is_file() or not copyright_path.stat().st_size:
        raise ValueError(f"missing Debian copyright text: {owner}")
    # Debian copyright files can refer to the shared full license texts instead
    # of reproducing them. Carry those texts as well, including runtime exceptions
    # when the package's copyright file refers to them.
    licenses = [copyright_path]
    for reference in sorted(set(re.findall(r"/usr/share/common-licenses/[A-Za-z0-9_.+\-]+",
                                           copyright_path.read_text(encoding="utf-8")))):
        text = Path(reference.rstrip("."))
        # Ubuntu libvtk9.1t64's copyright references Apache-2, but Debian's
        # canonical common-license filename is Apache-2.0. Preserve the original
        # copyright verbatim and record/copy the actual filename. This one known
        # alias is not a fallback for any other missing license.
        if text == Path("/usr/share/common-licenses/Apache-2") and not text.is_file():
            text = Path("/usr/share/common-licenses/Apache-2.0")
        if not text.is_file() or not text.stat().st_size:
            raise ValueError(f"missing referenced Debian license text: {text}")
        licenses.append(text)
    return {"name": "deb-" + package.replace(":", "-"), "version": version,
        "license": "See bundled Debian copyright (per-file licenses)",
        "source": f"https://launchpad.net/ubuntu/+source/{quote(source, safe='')}/{quote(source_version, safe='')}",
        "revision": source_version, "source_package": source, "binary_package": package,
        "architecture": architecture,
        "license_files": licenses, "libraries": [], "packages": [], "embedded_in": []}


def write_licenses(dest: Path, components: list[dict], libraries: dict[str, Path], metadata: dict) -> list[dict]:
    dest.mkdir(parents=True)
    selected: dict[str, dict] = {}
    coverage: dict[str, list[str]] = {}
    for package in ("CSXCAD", "openEMS"):
        owners = [c for c in components if package in c["packages"]]
        if len(owners) != 1 or owners[0]["version"] != metadata[package]:
            raise ValueError(f"Python package {package} must have exactly one matching source version")
        selected[owners[0]["name"]] = owners[0]
        coverage.setdefault(owners[0]["name"], []).append("python:" + package)
    for name, binary in sorted(libraries.items()):
        owners = [c for c in components if any(fnmatch.fnmatchcase(name, pattern) for pattern in c["libraries"])]
        if len(owners) > 1:
            raise ValueError(f"multiple source owners of {name}")
        if owners:
            owner = owners[0]
        else:
            owner = debian_component(binary)
        selected[owner["name"]] = owner
        coverage.setdefault(owner["name"], []).append(name)
    for component in components:
        embedded = [name for name in libraries if any(fnmatch.fnmatchcase(name, p) for p in component["embedded_in"])]
        if embedded:
            selected[component["name"]] = component
            coverage.setdefault(component["name"], []).extend("embedded:" + name for name in embedded)
        if component["name"] not in selected:
            raise ValueError(f"source manifest component covers no packaged content: {component['name']}")
    rows = []
    for name, component in sorted(selected.items()):
        row = {k: v for k, v in component.items() if k not in ("license_files", "libraries", "packages", "embedded_in")}
        row["content"] = sorted(coverage[name])
        row["license_files"] = []
        for index, original in enumerate(component["license_files"]):
            target = dest / f"{name}-{index}-{original.name}"
            shutil.copyfile(original, target)
            row["license_files"].append({"file": target.name, "sha256": sha256(target)})
        rows.append(row)
    return rows


def copy_package(source: Path, target: Path) -> None:
    """Do not follow source package links outside the installed distribution."""
    if not source.is_dir() or source.is_symlink():
        raise ValueError(f"missing or linked Python distribution directory: {source}")
    for path in source.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"linked file inside Python distribution: {path}")
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))


def build_wheel(stage: Path, dist: str, version: str, out: Path) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_.+]+", version):
        raise ValueError(f"unsafe wheel version: {version}")
    info = stage / f"{dist}-{version}.dist-info"
    info.mkdir(exist_ok=True)
    meta = info / "METADATA"
    if not meta.exists():
        meta.write_text(f"Metadata-Version: 2.1\nName: {dist}\nVersion: {version}\n", encoding="utf-8")
    (info / "WHEEL").write_text(f"Wheel-Version: 1.0\nGenerator: fairbeam build-openems-linux-pack\nRoot-Is-Purelib: false\nTag: {TAG}\n", encoding="utf-8")
    for junk in ("RECORD", "RECORD.jws", "RECORD.p7s", "INSTALLER", "REQUESTED", "direct_url.json"):
        (info / junk).unlink(missing_ok=True)
    files = sorted(p for p in stage.rglob("*") if p.is_file())
    record = io.StringIO(newline="")
    writer = csv.writer(record, lineterminator="\n")
    for path in files:
        digest = base64.urlsafe_b64encode(bytes.fromhex(sha256(path))).rstrip(b"=").decode("ascii")
        writer.writerow((path.relative_to(stage).as_posix(), "sha256=" + digest, path.stat().st_size))
    writer.writerow((info.name + "/RECORD", "", ""))
    (info / "RECORD").write_text(record.getvalue(), encoding="utf-8", newline="")
    wheel = out / f"{dist}-{version}-{TAG}.whl"
    with zipfile.ZipFile(wheel, "x", zipfile.ZIP_DEFLATED) as archive:
        for path in [*files, info / "RECORD"]:
            entry = zipfile.ZipInfo(path.relative_to(stage).as_posix(), (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = (0o100755 if is_elf(path) else 0o100644) << 16
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, path.read_bytes())
    return wheel


def python_metadata(venv: Path) -> dict:
    code = """import json, sys, sysconfig
from importlib import metadata as m
assert sys.version_info[:2] == (3, 13) and sys.implementation.name == 'cpython', 'requires CPython 3.13'
assert not sysconfig.get_config_var('Py_GIL_DISABLED'), 'free-threaded Python is not cp313'
print(json.dumps({'site': sysconfig.get_path('platlib'), **{name: m.version(name) for name in ('CSXCAD', 'openEMS')},
  'info': {name: str(m.distribution(name)._path) for name in ('CSXCAD', 'openEMS')}}))
"""
    return json.loads(sh(str(venv / "bin/python"), "-I", "-c", code))


def glibc_versions(binaries: list[Path]) -> list[str]:
    versions = set()
    for binary in binaries:
        versions.update(re.findall(r"\bGLIBC_(\d+(?:\.\d+)+)\b", sh("readelf", "--wide", "--version-info", str(binary))))
    return sorted(versions, key=lambda item: tuple(map(int, item.split("."))))


def build(prefix: Path, venv: Path, source_manifest: Path, out: Path, extra_dirs: list[Path]) -> dict:
    if sys.platform != "linux" or platform.machine() != "x86_64":
        raise ValueError("run this packer on Linux x86_64")
    for command in ("readelf", "patchelf", "dpkg-query"):
        if not shutil.which(command):
            raise ValueError(f"required pack tool is absent: {command}")
    metadata = python_metadata(venv)
    components = load_sources(source_manifest)
    for dist in ("CSXCAD", "openEMS"):
        if not re.fullmatch(r"[A-Za-z0-9_.+]+", metadata[dist]):
            raise ValueError(f"unsafe installed package version: {dist}")
    name = "openems-linux-x86_64-" + metadata["openEMS"].replace("+", "-")
    archive = out / (name + ".tar.gz")
    receipt = out / (name + ".sha256")
    if archive.exists() or receipt.exists():
        raise FileExistsError(f"refusing to replace immutable pack: {archive}")
    site = Path(metadata["site"])
    search = [prefix / "lib", prefix / "lib64", prefix / "lib/x86_64-linux-gnu", *extra_dirs]
    with tempfile.TemporaryDirectory(prefix="fairbeam-linux-pack-") as directory:
        work = Path(directory)
        stages = {}
        extensions = []
        for dist in ("CSXCAD", "openEMS"):
            stage = work / dist
            copy_package(site / dist, stage / dist)
            copy_package(Path(metadata["info"][dist]), stage / f"{dist}-{metadata[dist]}.dist-info")
            stages[dist] = stage
            found = [(path, stage, site / path.relative_to(stage)) for path in (stage / dist).rglob("*")
                     if path.is_file() and is_elf(path)]
            if not found:
                raise ValueError(f"no compiled extension modules in {dist}")
            extensions += found
        libraries, base = collect([original for _, _, original in extensions], search, ldconfig_cache())
        if not any(n.startswith("libCSXCAD.so") for n in libraries) or not any(n.startswith("libopenEMS.so") for n in libraries):
            raise ValueError("expected shared CSXCAD and openEMS libraries are absent")
        lib_stage = work / "shared"
        lib_dir = lib_stage / LIBS_PKG
        lib_dir.mkdir(parents=True)
        (lib_dir / "__init__.py").write_text('"""Relocatable shared libraries for Fairbeam openEMS."""\n', encoding="utf-8")
        library_records = {}
        for basename, original in sorted(libraries.items()):
            target = lib_dir / basename
            shutil.copyfile(original, target)
            rewrite(target, "$ORIGIN", libraries, base)
            library_records[basename] = {"source_sha256": sha256(original), "sha256": sha256(target),
                                          "needed": list(elf_info(target).needed)}
        extension_records = {}
        for target, stage, original in extensions:
            relative = os.path.relpath(stage / LIBS_PKG, target.parent).replace(os.sep, "/")
            rewrite(target, "$ORIGIN/" + relative, libraries, base)
            extension_records[target.relative_to(stage).as_posix()] = {
                "source_sha256": sha256(original), "sha256": sha256(target), "needed": list(elf_info(target).needed)}
        license_rows = write_licenses(lib_dir / "licenses", components, libraries, metadata)
        source_record = {"input_sha256": sha256(source_manifest), "components": license_rows}
        (lib_dir / "sources.json").write_text(json.dumps(source_record, indent=2) + "\n", encoding="utf-8")
        notice = ("# Third-party software in the Linux openEMS pack\n\n"
            "This pack contains source-built CPython bindings and separate, replaceable shared libraries.\n"
            "ELF dependencies are relocated with $ORIGIN paths; glibc and the ELF loader remain external.\n"
            "Exact source versions, attribution and license-text hashes are in sources.json.\n"
            "The scripts/build-openems-linux-pack.py build recipe is in the Fairbeam repository.\n"
            "Corresponding source: use the versioned source locations in sources.json; for the complete\n"
            "corresponding source and build inputs, contact the Fairbeam maintainers at\n"
            "https://github.com/ismailakdag/fairbeam-releases/issues.\n")
        (lib_dir / "NOTICE.md").write_text(notice, encoding="utf-8")
        root = work / name
        root.mkdir()
        wheels = [build_wheel(stage, dist, metadata[dist], root) for dist, stage in stages.items()]
        wheels.append(build_wheel(lib_stage, LIBS_PKG, metadata["openEMS"], root))
        shutil.copytree(lib_dir / "licenses", root / "licenses")
        shutil.copyfile(lib_dir / "sources.json", root / "sources.json")
        (root / "NOTICE.md").write_text(notice, encoding="utf-8")
        versions = glibc_versions([p for p, _, _ in extensions] + [lib_dir / n for n in libraries])
        marker = {"kind": "linux-pack", "platform": "linux-x86_64", "python": "cp313",
            "wheel_tag": TAG, "openems": metadata["openEMS"], "csxcad": metadata["CSXCAD"],
            "glibc_required": versions[-1] if versions else None, "glibc_symbol_versions": versions,
            "build_distribution": platform.freedesktop_os_release(), "base_libraries": sorted(base),
            "libraries": library_records, "extensions": extension_records,
            "wheels": {p.name: {"sha256": sha256(p), "size": p.stat().st_size} for p in wheels},
            "source_manifest_sha256": sha256(root / "sources.json"),
            "verification": "Static dependency closure and wheel hashes; installed imports and solver smoke are separate gates."}
        (root / "openems-pack.json").write_text(json.dumps(marker, indent=2) + "\n", encoding="utf-8")
        out.mkdir(parents=True, exist_ok=True)
        # Open in exclusive mode even after preflight so a concurrent packer cannot clobber it.
        with archive.open("xb") as output:
            with tarfile.open(fileobj=output, mode="w:gz") as tar:
                tar.add(root, arcname=name)
        digest = sha256(archive)
        with receipt.open("x", encoding="ascii") as output:
            output.write(f"{digest}  {archive.name}\n")
        return {"archive": str(archive), "sha256": digest, "size": archive.stat().st_size,
                "wheels": marker["wheels"], "libraries": len(libraries), "glibc_required": marker["glibc_required"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("prefix", "venv", "source-manifest", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--library-dir", type=Path, action="append", default=[])
    args = parser.parse_args()
    result = build(args.prefix.resolve(), args.venv.resolve(), args.source_manifest.resolve(),
                   args.out.resolve(), [p.resolve() for p in args.library_dir])
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
