"""Check the patch in a temporary local clone and optionally run the C++ helper test.

The input repository must contain the pinned openEMS commit. Its working files
are never changed or used. This check does not build or run a solver.
"""
import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "sheets", Path(__file__).resolve().parents[1] / "apply-closed-alpha-sheets.py")
sheets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sheets)


def snapshot(src):
    return {name: (src/name).read_bytes() if (src/name).exists() else None for name in sheets.AFTER}


def refused(src, reason):
    before = snapshot(src)
    try:
        sheets.apply(src)
    except ValueError as error:
        if reason not in str(error):
            raise
    else:
        raise AssertionError("Expected refusal: " + reason)
    if snapshot(src) != before:
        raise AssertionError("Refusal changed native source")


def check(src, tmp):
    before = snapshot(src)
    report = sheets.apply(src, check_only=True)
    if report["files_changed"] != 0 or snapshot(src) != before:
        raise AssertionError("Dry run changed native source")

    with patch.object(sheets, "REVISION", "0" * 40):
        refused(src, "revision")
    for item in ("HARNESS", "PATCH"):
        changed = tmp / item
        changed.write_bytes(getattr(sheets, item).read_bytes() + b"\n")
        with patch.object(sheets, item, changed):
            refused(src, "SHA-256")
    name = next(iter(sheets.BEFORE))
    (src/name).write_bytes(before[name].replace(b"\n", b"\r\n"))
    refused(src, "SHA-256")
    (src/name).write_bytes(before[name])
    unrelated = src/"unrelated-file"
    unrelated.touch()
    refused(src, "clean source")
    unrelated.unlink()

    report = sheets.apply(src)
    if report["files_changed"] != 3 or any(b"\r" in data for data in snapshot(src).values()):
        raise AssertionError("Expected three LF source files")
    names = sheets.git(src, "diff", "--name-only").decode().splitlines()
    if set(names) != set(sheets.AFTER):
        raise AssertionError("Unexpected patch scope: " + str(names))
    refused(src, "already exists")
    print("PASS: pinned sources, dry run, refusal cases, LF and patched hashes", flush=True)


def harness(src, tmp, compiler):
    exe = tmp / ("sheet-test.exe" if os.name == "nt" else "sheet-test")
    include = src / "FDTD/extensions"
    if Path(compiler).stem.lower() == "cl":
        options = ["/nologo", "/EHsc", "/std:c++14", "/W4", "/WX", "/O2",
                   "/I" + str(include), str(sheets.HARNESS), "/Fe:" + str(exe)]
    else:
        options = ["-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                   "-I" + str(include), str(sheets.HARNESS), "-o", str(exe)]
    subprocess.run([compiler, *options], check=True, cwd=tmp)
    subprocess.run([str(exe)], check=True, cwd=tmp)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="read-only local openEMS repository")
    parser.add_argument("--compiler", help="cl in an x64 MSVC shell, or a C++11 compiler")
    args = parser.parse_args()
    compiler = shutil.which(args.compiler) if args.compiler else None
    if args.compiler and not compiler:
        parser.error("compiler not found")
    with tempfile.TemporaryDirectory(prefix="closed-alpha-") as folder:
        tmp = Path(folder).resolve()
        src = tmp/"openEMS"
        sheets.git(tmp, "clone", "--quiet", "--local", "--no-hardlinks", "--no-checkout",
                   str(args.source.resolve(strict=True)), str(src))
        sheets.git(src, "checkout", "--quiet", "--detach", sheets.REVISION)
        check(src, tmp)
        if compiler:
            harness(src, tmp, os.path.abspath(compiler))
        else:
            print("C++ harness skipped (no --compiler requested).")
