"""Offline license provenance regressions, without running the inventory collector.

The collector has top-level Cargo/download/generation work. Extract only named pure
functions from its AST; synthetic wheel bytes below are not native build evidence.
No network, installed runtime, Linux host or retained release archive is required.
"""

import ast
import copy
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
import unittest
import zipfile


COLLECTOR = Path(__file__).resolve().parents[2] / "scripts/third-party-licenses.py"
PURE_FUNCTIONS = {"archive", "texts", "item", "compatible_wheel", "select_runtime_wheels",
                  "select_standalone_python", "linux_pack_notices"}
TREE = ast.parse(COLLECTOR.read_text(encoding="utf-8"))
FUNCTIONS = [node for node in TREE.body if isinstance(node, ast.FunctionDef) and node.name in PURE_FUNCTIONS]
if {node.name for node in FUNCTIONS} != PURE_FUNCTIONS:
    raise RuntimeError("license collector's pure test entry points changed")
COLLECT = {"hashlib": hashlib, "io": io, "json": json, "re": re, "tarfile": tarfile,
           "zipfile": zipfile, "Path": Path, "PurePosixPath": PurePosixPath}
exec(compile(ast.Module(body=FUNCTIONS, type_ignores=[]), str(COLLECTOR), "exec"), COLLECT)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def wheel(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return stream.getvalue()


def fixture(mutate_components=None, mutate_contents=None):
    """Independent tiny pack with two bindings, native libs and an embedded header."""
    components = []
    licenses = {}
    for name in ("CSXCAD", "openEMS"):
        filename = name + "-0-copying"
        licenses[filename] = (name + " synthetic license fixture").encode()
        components.append({"name": name, "version": "1", "license": "MIT",
            "source": "https://example.test/source/" + name, "revision": "a" * 40,
            "content": ["lib" + name + ".so", "python:" + name],
            "license_files": [{"file": filename, "sha256": digest(licenses[filename])}]})
    # This name deliberately does not match the collector's generic license regex.
    licenses["deb-cgal-0-copyright"] = b"Synthetic embedded CGAL header license"
    components.append({"name": "cgal", "version": "5.6", "license": "GPL-3.0-or-later",
        "source": "https://example.test/cgal", "revision": "5.6-1", "binary_package": "libcgal-dev",
        "source_package": "cgal", "architecture": "all", "content": ["embedded:libCSXCAD.so"],
        "license_files": [{"file": "deb-cgal-0-copyright", "sha256": digest(licenses["deb-cgal-0-copyright"])}]})
    if mutate_components:
        mutate_components(components)
    sources = json.dumps({"input_sha256": "b" * 64, "components": components}).encode()
    shared = {"fairbeam_openems_libs/sources.json": sources,
              "fairbeam_openems_libs/NOTICE.md": b"Synthetic pack notice"}
    shared.update({"fairbeam_openems_libs/licenses/" + name: data for name, data in licenses.items()})
    libraries = {}
    for name in ("CSXCAD", "openEMS"):
        data = b"\x7fELF" + name.encode()
        shared["fairbeam_openems_libs/lib" + name + ".so"] = data
        libraries["lib" + name + ".so"] = {"sha256": digest(data), "source_sha256": digest(data)}
    payloads = {"CSXCAD": {"CSXCAD/x.so": b"\x7fELFcsxextension"},
                "openEMS": {"openEMS/x.so": b"\x7fELFopenextension"}, "fairbeam_openems_libs": shared}
    extensions = {name: {"sha256": digest(data), "source_sha256": digest(data)}
                  for package in ("CSXCAD", "openEMS") for name, data in payloads[package].items()}
    if mutate_contents:
        mutate_contents(payloads)
    tag = "cp313-cp313-linux_x86_64"
    files = {"pack/sources.json": sources, "pack/NOTICE.md": b"Synthetic pack notice"}
    files.update({"pack/licenses/" + name: data for name, data in licenses.items()})
    wheels = {}
    for name, content in payloads.items():
        filename = name + "-1-" + tag + ".whl"
        data = wheel(content)
        files["pack/" + filename] = data
        wheels[filename] = {"sha256": digest(data), "size": len(data)}
    marker = {"kind": "linux-pack", "platform": "linux-x86_64", "python": "cp313", "wheel_tag": tag,
        "csxcad": "1", "openems": "1", "libraries": libraries, "extensions": extensions,
        "wheels": wheels, "source_manifest_sha256": digest(sources)}
    files["pack/openems-pack.json"] = json.dumps(marker).encode()
    return files


def edit_marker(files, mutate):
    marker = json.loads(files["pack/openems-pack.json"])
    mutate(marker)
    files["pack/openems-pack.json"] = json.dumps(marker).encode()
    return files


class RuntimeNoticeSelection(unittest.TestCase):
    def test_linux_abi_and_platform_do_not_select_other_native_artifacts(self):
        valid = ("cp313-cp313-manylinux_2_28_x86_64", "cp313-cp313-manylinux_2_17_x86_64.manylinux2014_x86_64",
                 "cp38-abi3-manylinux2014_x86_64", "cp313-cp313-linux_x86_64", "py2.py3-none-any")
        invalid = ("cp313-cp313-musllinux_1_2_x86_64", "cp313-cp313-manylinux_2_28_aarch64",
                   "cp313t-cp313t-manylinux_2_28_x86_64", "cp313-cp313t-manylinux_2_28_x86_64",
                   "cp314-abi3-manylinux_2_28_x86_64", "cp312-cp312-manylinux_2_28_x86_64",
                   "cp313-cp313-win_amd64", "cp313-cp313-macosx_11_0_arm64")
        for suffix, expected in [(s, True) for s in valid] + [(s, False) for s in invalid]:
            with self.subTest(suffix=suffix):
                self.assertEqual(COLLECT["compatible_wheel"]("sample-1-" + suffix + ".whl", "linux-x86_64"), expected)

    def test_existing_windows_and_macos_architecture_selection_is_preserved(self):
        for target, suffix in (("windows-x64", "cp313-cp313-win_amd64"),
                               ("macos-arm64", "cp313-cp313-macosx_11_0_arm64"),
                               ("macos-arm64", "cp38-abi3-macosx_11_0_universal2")):
            with self.subTest(target=target, suffix=suffix):
                self.assertTrue(COLLECT["compatible_wheel"]("sample-1-" + suffix + ".whl", target))
        self.assertFalse(COLLECT["compatible_wheel"]("sample-1-cp313-cp313-macosx_10_13_x86_64.whl", "macos-arm64"))
        self.assertFalse(COLLECT["compatible_wheel"]("sample-1-cp313-cp313-win_arm64.whl", "windows-x64"))

    def test_one_deterministic_artifact_per_platform_and_no_sdist_substitution(self):
        rows = [{"filename": "sample-1-" + tag + ".whl", "url": "fixture:" + tag} for tag in
            ("cp313-cp313-win_amd64", "cp313-cp313-macosx_11_0_arm64",
             "cp313-cp313-manylinux_2_28_x86_64", "cp313-cp313-manylinux_2_17_x86_64",
             "cp313-cp313-musllinux_1_2_x86_64", "cp313-cp313-manylinux_2_17_aarch64")]
        picked = COLLECT["select_runtime_wheels"](list(reversed(rows)), "sample")
        self.assertEqual([target for target, _ in picked], ["macos-arm64", "windows-x64", "linux-x86_64"])
        self.assertTrue(picked[-1][1]["filename"].endswith("manylinux_2_17_x86_64.whl"))
        without_linux = [row for row in rows if "manylinux" not in row["filename"]]
        without_linux.append({"filename": "sample-1.tar.gz", "packagetype": "sdist"})
        with self.assertRaisesRegex(ValueError, "linux-x86_64 notice evidence"):
            COLLECT["select_runtime_wheels"](without_linux, "sample")

    def test_pure_python_wheel_can_cover_all_platforms(self):
        artifact = {"filename": "sample-1-py3-none-any.whl", "url": "fixture:pure"}
        selected = COLLECT["select_runtime_wheels"]([artifact], "sample")
        self.assertEqual(len(selected), 3)
        self.assertTrue(all(row is artifact for _, row in selected))

    def test_standalone_uses_pinned_minor_gnu_and_baseline_architecture(self):
        baseline = {"name": "cpython", "major": 3, "minor": 13, "patch": 1, "build": "20260901",
                    "arch": {"family": "x86_64", "variant": None}, "os": "linux", "libc": "gnu",
                    "variant": None, "prerelease": "", "url": "fixture:gnu"}
        newer = {**baseline, "patch": 2, "url": "fixture:newer-gnu"}
        wrong = [{**baseline, "patch": 99, "libc": "musl"}, {**baseline, "patch": 99, "minor": 14},
                 {**baseline, "patch": 99, "variant": "freethreaded"},
                 {**baseline, "patch": 99, "arch": {"family": "x86_64", "variant": "v3"}},
                 {**baseline, "patch": 99, "arch": {"family": "aarch64", "variant": None}},
                 {**baseline, "patch": 99, "prerelease": "rc1"}]
        metadata = {str(index): row for index, row in enumerate([baseline, newer, *wrong])}
        selected = COLLECT["select_standalone_python"](metadata, "3.13", "linux", "x86_64")
        self.assertEqual(selected["url"], "fixture:newer-gnu")
        with self.assertRaisesRegex(ValueError, "No pinned uv CPython"):
            COLLECT["select_standalone_python"]({str(i): row for i, row in enumerate(wrong)}, "3.13", "linux", "x86_64")


class LinuxPackNoticeEvidence(unittest.TestCase):
    def inspect(self, files):
        return COLLECT["linux_pack_notices"](files, "openems", "3.13")

    def test_embedded_debian_copyright_is_retained_without_filename_guessing(self):
        records, notices = self.inspect(fixture())
        self.assertEqual(len(records), 3)
        self.assertEqual(len(notices), 2)
        cgal = next(record for record in records if record["name"] == "openems Linux cgal")
        self.assertEqual(cgal["texts"], [{"name": "deb-cgal-0-copyright", "text": "Synthetic embedded CGAL header license"}])
        self.assertIn("embedded:libCSXCAD.so", cgal["evidence"])
        self.assertIn("5.6-1", cgal["evidence"])

    def test_platform_python_and_source_identity_fail_closed(self):
        for key, value in (("platform", "macos-arm64"), ("python", "cp314"),
                           ("wheel_tag", "cp313-cp313-musllinux_1_2_x86_64"),
                           ("source_manifest_sha256", "0" * 64)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.inspect(edit_marker(fixture(), lambda marker: marker.update({key: value})))

    def test_wheel_bytes_size_and_inventory_must_match(self):
        for failure in ("bytes", "size", "missing", "extra"):
            files = fixture()
            name = next(name for name in files if name.endswith(".whl"))
            if failure == "bytes":
                files[name] += b"modified"
            elif failure == "size":
                edit_marker(files, lambda marker: next(iter(marker["wheels"].values())).update(size=0))
            elif failure == "missing":
                del files[name]
            else:
                files["pack/undeclared.whl"] = b"extra"
            with self.subTest(failure=failure), self.assertRaises(ValueError):
                self.inspect(files)

    def test_native_hash_and_actual_elf_inventory_must_match(self):
        def change_binary(payloads):
            payloads["fairbeam_openems_libs"]["fairbeam_openems_libs/libCSXCAD.so"] += b"changed"
        def add_binary(payloads):
            payloads["fairbeam_openems_libs"]["fairbeam_openems_libs/unattributed.so"] = b"\x7fELFextra"
        for change in (change_binary, add_binary):
            with self.subTest(change=change.__name__), self.assertRaises(ValueError):
                self.inspect(fixture(mutate_contents=change))
        with self.assertRaisesRegex(ValueError, "Original ELF hash is absent"):
            self.inspect(edit_marker(fixture(), lambda m: next(iter(m["libraries"].values())).update(source_sha256="unknown")))

    def test_source_and_license_mirrors_inside_wheel_must_equal_root_evidence(self):
        for path in ("fairbeam_openems_libs/sources.json", "fairbeam_openems_libs/NOTICE.md",
                     "fairbeam_openems_libs/licenses/deb-cgal-0-copyright"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.inspect(fixture(mutate_contents=lambda payloads: payloads["fairbeam_openems_libs"].update({path: b"different"})))
        files = fixture()
        files["pack/licenses/CSXCAD-0-copying"] = b"changed text"
        with self.assertRaisesRegex(ValueError, "mismatched Linux pack evidence"):
            self.inspect(files)

    def test_missing_or_duplicate_source_ownership_is_rejected(self):
        for change in (lambda c: c.pop(0), lambda c: c.append(copy.deepcopy(c[0])),
                       lambda c: c[0].update(content=["libCSXCAD.so", "python:openEMS"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.inspect(fixture(mutate_components=change))

    def test_source_revision_binding_version_and_license_hash_are_required(self):
        for change in (lambda c: c[0].update(revision="main"), lambda c: c[0].update(version="2"),
                       lambda c: c[0].update(license_files=[]),
                       lambda c: c[0]["license_files"][0].update(sha256="0" * 64),
                       lambda c: c[0]["license_files"][0].update(file="../COPYING")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.inspect(fixture(mutate_components=change))

    def test_architecture_all_is_header_only_and_embedded_target_must_exist(self):
        for change in (lambda c: c[-1].update(content=["embedded:absent.so"]),
                       lambda c: c[-1].update(architecture="arm64"),
                       lambda c: c[-1].update(content=["libCSXCAD.so"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.inspect(fixture(mutate_components=change))


if __name__ == "__main__":
    unittest.main()
