"""Offline packer contracts; no installed openEMS, ELF tools, compilers or solver required."""

from __future__ import annotations

import base64
import csv
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile


SCRIPT = Path(__file__).resolve().parents[2] / "scripts/build-openems-linux-pack.py"
SPEC = importlib.util.spec_from_file_location("fairbeam_linux_pack_builder", SCRIPT)
pack = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = pack
SPEC.loader.exec_module(pack)


def elf_bytes(machine=62):
    header = bytearray(64)
    header[:6] = b"\x7fELF\x02\x01"
    header[18:20] = machine.to_bytes(2, "little")
    return bytes(header)


def put(path, data=b"fixture"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def source_component(root, name, libraries=(), packages=(), embedded=()):
    license_path = put(root / (name + "-LICENSE"), b"Test-only license fixture\n")
    return {"name": name, "version": "1.2.3", "license": "MIT", "source": "https://example.test/source/" + name,
            "revision": "a" * 40, "license_files": [str(license_path)], "libraries": list(libraries),
            "packages": list(packages), "embedded_in": list(embedded)}


class LinuxPackBuilder(unittest.TestCase):
    def test_elf_class_machine_and_truncation_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.so"
            put(path, elf_bytes())
            pack.check_elf(path)
            for bad in (b"MZ" + bytes(30), elf_bytes(183), b"\x7fELF", b"\x7fELF\x01\x01" + bytes(30)):
                put(path, bad)
                with self.assertRaisesRegex(ValueError, "ELF64 x86_64"):
                    pack.check_elf(path)

    def test_dynamic_parser_uses_runpath_and_keeps_full_dependency_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = put(Path(tmp) / "a.so", elf_bytes())
            output = """ 0x0001 (NEEDED) Shared library: [liba.so.1]
 0x0001 (NEEDED) Shared library: [/build/libb.so]
 0x000e (SONAME) Library soname: [example.so]
 0x000f (RPATH) Library rpath: [/old]
 0x001d (RUNPATH) Library runpath: [$ORIGIN/../lib:/extra]
"""
            with patch.object(pack, "sh", return_value=output):
                result = pack.elf_info(binary)
            self.assertEqual(result, pack.ElfInfo(("liba.so.1", "/build/libb.so"), ("$ORIGIN/../lib", "/extra"), "example.so"))

    def test_resolve_uses_origin_before_explicit_prefix_and_rejects_unresolved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            loader = put(root / "pkg/module.so", elf_bytes())
            origin = put(root / "native/libA.so", elf_bytes())
            put(root / "prefix/libA.so", elf_bytes())
            info = pack.ElfInfo(("libA.so",), ("${ORIGIN}/../native",))
            result = pack.resolve_dependency("libA.so", loader, info, [root / "prefix"], {})
            self.assertEqual(result, origin.resolve())
            with self.assertRaisesRegex(ValueError, "unresolved ELF dependency"):
                pack.resolve_dependency("missing.so", loader, info, [], {})
            for bad in ("", ".", "relative", "$LIB", "$ORIGIN/$UNKNOWN"):
                with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "search path"):
                    pack.expand_rpath(bad, loader)

    def test_recursive_closure_deduplicates_shared_objects_and_handles_cycles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {name: put(root / name, elf_bytes()) for name in ("root.so", "libA.so", "libB.so", "libstdc++.so.6")}
            graph = {"root.so": ("libA.so", "libB.so"), "libA.so": ("libB.so",),
                     "libB.so": ("libA.so", "libstdc++.so.6"), "libstdc++.so.6": ()}
            def info(path):
                return pack.ElfInfo(graph[path.name], (), path.name)
            with patch.object(pack, "elf_info", side_effect=info):
                libraries, base = pack.collect([files["root.so"]], [root], {})
            self.assertEqual(set(libraries), {"libA.so", "libB.so", "libstdc++.so.6"})
            self.assertEqual(base, set())

    def test_same_basename_with_distinct_sources_is_a_hard_error_even_if_bytes_equal(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Exercise an aliased TEMP on every host, including those without 8.3 names.
            alias = Path(tmp) / "child"
            alias.mkdir()
            root = alias / ".."
            first = put(root / "one/first.so", elf_bytes())
            second = put(root / "two/second.so", elf_bytes())
            put(first.parent / "libcollision.so", elf_bytes())
            put(second.parent / "libcollision.so", elf_bytes())
            # collect() resolves each binary before reading its ELF metadata.
            origins = {first.resolve(strict=True), second.resolve(strict=True)}
            def info(path):
                return pack.ElfInfo(("libcollision.so",), (str(path.parent),)) if path in origins else pack.ElfInfo((), ())
            with patch.object(pack, "elf_info", side_effect=info), self.assertRaisesRegex(ValueError, "basename collision"):
                pack.collect([first, second], [], {})

    def test_soname_collision_is_rejected_even_with_distinct_basenames(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = put(root / "first.so", elf_bytes())
            second = put(root / "second.so", elf_bytes())
            with patch.object(pack, "elf_info", return_value=pack.ElfInfo((), (), "same.so")), \
                    self.assertRaisesRegex(ValueError, "SONAME collision"):
                pack.collect([first, second], [], {})

    def test_base_allowlist_does_not_ignore_cpp_libraries_or_custom_libc(self):
        self.assertFalse(pack.base_library("libstdc++.so.6", Path("/usr/lib/x86_64-linux-gnu/libstdc++.so.6")))
        self.assertFalse(pack.base_library("libgcc_s.so.1", Path("/usr/lib/x86_64-linux-gnu/libgcc_s.so.1")))
        with self.assertRaisesRegex(ValueError, "outside system directories"):
            pack.base_library("libc.so.6", Path("/custom/lib/libc.so.6"))

    def test_rewrite_removes_absolute_needed_and_verifies_relative_runpath(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = put(Path(tmp) / "module.so", elf_bytes())
            initial = pack.ElfInfo(("/build/libA.so", "libc.so.6"), ("/build",))
            expected = pack.ElfInfo(("libA.so", "libc.so.6"), ("$ORIGIN/../../fairbeam_openems_libs",))
            with patch.object(pack, "elf_info", side_effect=[initial, expected]), patch.object(pack, "sh") as command:
                pack.rewrite(binary, expected.rpaths[0], {"libA.so": Path("x")}, {"libc.so.6"})
            self.assertEqual(command.call_args_list[0].args, ("patchelf", "--replace-needed", "/build/libA.so", "libA.so", str(binary)))
            self.assertEqual(command.call_args_list[1].args, ("patchelf", "--set-rpath", expected.rpaths[0], str(binary)))
            with patch.object(pack, "elf_info", return_value=initial), patch.object(pack, "sh"), \
                    self.assertRaisesRegex(ValueError, "verification failed"):
                pack.rewrite(binary, "$ORIGIN", {"libA.so": Path("x")}, {"libc.so.6"})

    def test_source_manifest_refuses_missing_license_revision_and_unsafe_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            component = source_component(root, "openEMS", packages=["openEMS"])
            manifest = root / "sources.json"
            put(manifest, json.dumps({"components": [component]}).encode())
            self.assertEqual(pack.load_sources(manifest)[0]["name"], "openEMS")
            for key, value in (("revision", "main"), ("license_files", []), ("source", "http://example.test"),
                               ("source", "https://user:secret@example.test"), ("libraries", ["../lib.so"]), ("name", "../x")):
                put(manifest, json.dumps({"components": [{**component, key: value}]}).encode())
                with self.subTest(key=key), self.assertRaises(ValueError):
                    pack.load_sources(manifest)

    def test_source_coverage_includes_embedded_components_and_refuses_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = [source_component(root, "openEMS", ["libopenEMS.so*"], ["openEMS"]),
                    source_component(root, "CSXCAD", ["libCSXCAD.so*"], ["CSXCAD"]),
                    source_component(root, "fparser", embedded=["libCSXCAD.so*"])]
            manifest = put(root / "sources.json", json.dumps({"components": rows}).encode())
            components = pack.load_sources(manifest)
            libraries = {name: put(root / name, elf_bytes()) for name in ("libopenEMS.so", "libCSXCAD.so")}
            versions = {"openEMS": "1.2.3", "CSXCAD": "1.2.3"}
            result = pack.write_licenses(root / "licenses", components, libraries, versions)
            self.assertEqual(next(r for r in result if r["name"] == "fparser")["content"], ["embedded:libCSXCAD.so"])
            for row in result:
                for item in row["license_files"]:
                    self.assertEqual(item["sha256"], pack.sha256(root / "licenses" / item["file"]))
            duplicate = {**components[0], "name": "other", "packages": []}
            with self.assertRaisesRegex(ValueError, "multiple source owners"):
                pack.write_licenses(root / "bad-licenses", [*components, duplicate], libraries, versions)
            with self.assertRaisesRegex(ValueError, "matching source version"):
                pack.write_licenses(root / "bad-version", components, libraries, {**versions, "openEMS": "9"})

    def test_debian_library_attribution_retains_source_version_and_copyright(self):
        binary = Path("/usr/lib/x86_64-linux-gnu/libexample.so.1.2")
        alias = Path("/lib/x86_64-linux-gnu/libexample.so.1.2")
        copyright_file = Path("/usr/share/doc/libexample1/copyright")
        common_license = Path("/usr/share/common-licenses/LGPL-3")
        show_format = "--showformat=${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\t${Architecture}\t${db:Status-Status}"
        with tempfile.TemporaryDirectory() as tmp:
            copyright_path = put(Path(tmp) / "copyright", b"Source: source-example\nLicense: MIT\n")
            # Model both layouts explicitly. Never resolve the host's /lib symlink or consume
            # positional mock responses whose meaning changes when usrmerge adds a lookup.
            for usrmerge in (False, True):
                searched = [binary, alias] if usrmerge else [binary]
                files = {binary, copyright_file, common_license}
                if usrmerge:
                    files.add(alias)

                def command(*args):
                    if len(args) == 3 and args[:2] == ("dpkg-query", "--search"):
                        self.assertIn(args[2], [str(path) for path in searched])
                        return "libexample1:amd64: " + args[2] + "\n"
                    self.assertEqual(args, ("dpkg-query", "--show", show_format, "libexample1:amd64"))
                    return "libexample1:amd64\t1.2-3build1\tsource-example\t1.2-3\tamd64\tinstalled"

                with self.subTest(usrmerge=usrmerge), \
                        patch.object(pack, "sh", side_effect=command) as query, \
                        patch.object(pack.Path, "is_file", autospec=True, side_effect=lambda path: path in files), \
                        patch.object(pack.Path, "resolve", autospec=True,
                                     side_effect=lambda path, *a, **kw: binary if usrmerge and path == alias else path), \
                        patch.object(pack.Path, "stat", return_value=copyright_path.stat()), \
                        patch.object(pack.Path, "read_text", return_value="Full license: /usr/share/common-licenses/LGPL-3.\n"):
                    row = pack.debian_component(binary)
                self.assertEqual([call.args for call in query.call_args_list],
                    [("dpkg-query", "--search", str(path)) for path in searched] +
                    [("dpkg-query", "--show", show_format, "libexample1:amd64")])
                self.assertEqual(row["source_package"], "source-example")
                self.assertEqual(row["revision"], "1.2-3")
                self.assertEqual(row["version"], "1.2-3build1")
                self.assertEqual(row["binary_package"], "libexample1:amd64")
                self.assertIn("source-example/1.2-3", row["source"])
                self.assertEqual(row["license_files"], [copyright_file, common_license])

    def test_debian_usrmerge_owner_fallback_checks_matching_alias(self):
        binary = Path("/usr/lib/x86_64-linux-gnu/libexample.so.1.2")
        alias = Path("/lib/x86_64-linux-gnu/libexample.so.1.2")
        with patch.object(pack, "sh", side_effect=[pack.subprocess.CalledProcessError(1, "dpkg-query"),
                "libexample1:amd64: " + str(alias) + "\n",
                "libexample1:amd64\t1.2-3\tsource-example\t1.2-3\tamd64\tinstalled"]), \
                patch.object(pack.Path, "is_file", return_value=True), \
                patch.object(pack.Path, "resolve", return_value=binary), \
                patch.object(pack.Path, "stat") as stat, \
                patch.object(pack.Path, "read_text", return_value="Full license text fixture"):
            stat.return_value.st_size = 40
            row = pack.debian_component(binary)
        self.assertEqual(row["binary_package"], "libexample1:amd64")

    def test_debian_vtk_apache_alias_uses_exact_canonical_file_and_missing_licenses_still_fail(self):
        copyright_path = Path("/usr/share/doc/libvtk9.1t64/copyright")
        apache = Path("/usr/share/common-licenses/Apache-2.0")
        reference = "See /usr/share/common-licenses/Apache-2 for the complete license.\n"
        def inspect(text, files):
            with patch.object(pack, "sh", return_value="libvtk9.1t64:amd64\t9.1-1\tvtk9\t9.1-1\tamd64\tinstalled"), \
                    patch.object(pack.Path, "is_file", autospec=True, side_effect=lambda path: path in files), \
                    patch.object(pack.Path, "stat") as stat, \
                    patch.object(pack.Path, "read_text", return_value=text):
                stat.return_value.st_size = 42
                return pack.debian_package("libvtk9.1t64:amd64")
        row = inspect(reference, {copyright_path, apache})
        self.assertEqual(row["license_files"], [copyright_path, apache])
        # No generic fuzzy resolution, and the canonical target must actually exist.
        for text, files in ((reference, {copyright_path}),
                (reference.replace("Apache-2", "Apache-3"), {copyright_path, apache}),
                (reference.replace("Apache-2", "MIT"), {copyright_path, apache})):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "missing referenced Debian license"):
                inspect(text, files)

    def test_debian_embedded_all_and_amd64_use_installed_source_and_full_licenses(self):
        for architecture in ("all", "amd64"):
            with self.subTest(architecture=architecture), \
                    patch.object(pack, "sh", return_value=f"libcgal-dev\t5.6-1build1\tcgal\t5.6-1\t{architecture}\tinstalled"), \
                    patch.object(pack.Path, "is_file", return_value=True), patch.object(pack.Path, "stat") as stat, \
                    patch.object(pack.Path, "read_text", return_value="Full license: /usr/share/common-licenses/LGPL-3\n"):
                stat.return_value.st_size = 42
                row = pack.debian_package("libcgal-dev", embedded=True)
            self.assertEqual(row["revision"], "5.6-1")
            self.assertEqual(row["architecture"], architecture)
            self.assertEqual(row["license_files"][-1], Path("/usr/share/common-licenses/LGPL-3"))
        for response, embedded in (("libcgal-dev\t5.6-1\tcgal\t5.6-1\tall\tinstalled", False),
                ("libcgal-dev\t5.6-1\tcgal\t5.6-1\tarm64\tinstalled", True),
                ("libcgal-dev\t5.6-1\tcgal\t5.6-1\tamd64\tconfig-files", True),
                ("other-dev\t5.6-1\tcgal\t5.6-1\tamd64\tinstalled", True)):
            with self.subTest(response=response, embedded=embedded), patch.object(pack, "sh", return_value=response), \
                    self.assertRaisesRegex(ValueError, "incomplete Debian source metadata"):
                pack.debian_package("libcgal-dev", embedded=embedded)

    def test_debian_embedded_manifest_records_header_coverage_and_refuses_invalid_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            custom = [source_component(root, name, ["lib" + name + ".so*"], [name]) for name in ("CSXCAD", "openEMS")]
            debian = source_component(root, "deb-libcgal-dev")
            debian.update(revision="5.6-1", source_package="cgal", binary_package="libcgal-dev", architecture="amd64")
            debian["license_files"] = list(map(Path, debian["license_files"]))
            item = {"package": "libcgal-dev", "embedded_in": ["libCSXCAD.so*"]}
            manifest = root / "sources.json"
            def load(items):
                put(manifest, json.dumps({"components": custom, "debian_embedded": items}).encode())
                with patch.object(pack, "debian_package", return_value=dict(debian)) as query:
                    result = pack.load_sources(manifest)
                return result, query
            components, query = load([item])
            query.assert_called_once_with("libcgal-dev", embedded=True)
            libraries = {name: put(root / name, elf_bytes()) for name in ("libCSXCAD.so", "libopenEMS.so")}
            rows = pack.write_licenses(root / "licenses", components, libraries, {"CSXCAD": "1.2.3", "openEMS": "1.2.3"})
            cgal = next(row for row in rows if row["name"] == "deb-libcgal-dev")
            self.assertEqual(cgal["content"], ["embedded:libCSXCAD.so"])
            self.assertEqual(cgal["revision"], "5.6-1")
            self.assertEqual(cgal["source_package"], "cgal")
            for invalid in ({}, [None], [{**item, "revision": "invented"}], [{**item, "embedded_in": []}],
                            [{**item, "embedded_in": ["../lib.so"]}], [item, item]):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    load(invalid)
            unmatched, _ = load([{**item, "embedded_in": ["libNotPresent.so*"]}])
            with self.assertRaisesRegex(ValueError, "covers no packaged content"):
                pack.write_licenses(root / "unused", unmatched, libraries, {"CSXCAD": "1.2.3", "openEMS": "1.2.3"})
            # The separate Debian facility must not allow free-form revisions in custom components.
            custom[0]["revision"] = "5.6-1"
            with self.assertRaisesRegex(ValueError, "full commit or archive SHA-256"):
                load([item])

    def test_wheel_record_hashes_all_files_and_quotes_csv_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = root / "stage"
            put(stage / "sample/file,comma.txt", b"a,b")
            put(stage / "sample/native.so", elf_bytes())
            put(stage / "sample-1.2.3.dist-info/RECORD.jws", b"stale signature")
            wheel = pack.build_wheel(stage, "sample", "1.2.3", root)
            with zipfile.ZipFile(wheel) as archive:
                self.assertNotIn("sample-1.2.3.dist-info/RECORD.jws", archive.namelist())
                rows = list(csv.reader(io.StringIO(archive.read("sample-1.2.3.dist-info/RECORD").decode())))
                self.assertEqual(set(row[0] for row in rows), set(archive.namelist()))
                for filename, digest, size in rows[:-1]:
                    data = archive.read(filename)
                    expected = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
                    self.assertEqual(digest, "sha256=" + expected)
                    self.assertEqual(int(size), len(data))
                self.assertEqual(rows[-1][1:], ["", ""])
                self.assertIn("Tag: cp313-cp313-linux_x86_64", archive.read("sample-1.2.3.dist-info/WHEEL").decode())
                self.assertEqual(archive.getinfo("sample/native.so").external_attr >> 16 & 0o777, 0o755)
            with self.assertRaises(FileExistsError):
                pack.build_wheel(stage, "sample", "1.2.3", root)

    def test_glibc_symbol_requirement_uses_numeric_not_lexical_order(self):
        with patch.object(pack, "sh", return_value="GLIBC_2.9 GLIBC_2.34 GLIBC_PRIVATE GLIBC_2.2.5"):
            self.assertEqual(pack.glibc_versions([Path("fixture")]), ["2.2.5", "2.9", "2.34"])

    def test_complete_fixture_archive_has_three_wheels_marker_and_no_absolute_pack_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            site = root / "site"
            prefix = root / "native"
            metadata = {"site": str(site), "CSXCAD": "1.2.3", "openEMS": "1.2.3", "info": {}}
            for package in ("CSXCAD", "openEMS"):
                put(site / package / "nested/module.so", elf_bytes())
                put(site / package / "__init__.py", b"# fixture only\n")
                directory = site / f"{package}-1.2.3.dist-info"
                put(directory / "METADATA", f"Name: {package}\nVersion: 1.2.3\n".encode())
                metadata["info"][package] = str(directory)
            natives = {name: put(prefix / "lib" / name, elf_bytes()) for name in ("libCSXCAD.so", "libopenEMS.so")}
            rows = [source_component(root, package, [f"lib{package}.so"], [package]) for package in ("CSXCAD", "openEMS")]
            manifest = put(root / "input.json", json.dumps({"components": rows}).encode())
            rewrite_calls = []
            def rewrite(binary, rpath, libraries, base):
                rewrite_calls.append((binary, rpath))
                binary.write_bytes(binary.read_bytes() + rpath.encode())
            def info(binary):
                return pack.ElfInfo((), ("$ORIGIN",))
            with patch.object(pack.sys, "platform", "linux"), patch.object(pack.platform, "machine", return_value="x86_64"), \
                    patch.object(pack.shutil, "which", return_value="tool"), patch.object(pack, "python_metadata", return_value=metadata), \
                    patch.object(pack, "ldconfig_cache", return_value={}), patch.object(pack, "collect", return_value=(natives, {"libc.so.6"})), \
                    patch.object(pack, "rewrite", side_effect=rewrite), patch.object(pack, "elf_info", side_effect=info), \
                    patch.object(pack, "glibc_versions", return_value=["2.38"]), \
                    patch.object(pack.platform, "freedesktop_os_release", return_value={"ID": "ubuntu", "VERSION_ID": "24.04"}):
                result = pack.build(prefix, root / "venv", manifest, root / "out", [])
                with self.assertRaises(FileExistsError):
                    pack.build(prefix, root / "venv", manifest, root / "out", [])
            self.assertEqual([rp for _, rp in rewrite_calls], ["$ORIGIN", "$ORIGIN",
                "$ORIGIN/../../fairbeam_openems_libs", "$ORIGIN/../../fairbeam_openems_libs"])
            archive_path = Path(result["archive"])
            self.assertEqual(result["sha256"], pack.sha256(archive_path))
            self.assertEqual(len(result["wheels"]), 3)
            with tarfile.open(archive_path) as archive:
                marker_name = next(n for n in archive.getnames() if n.endswith("/openems-pack.json"))
                marker = json.load(archive.extractfile(marker_name))
                self.assertEqual(marker["platform"], "linux-x86_64")
                self.assertEqual(marker["python"], "cp313")
                self.assertEqual(marker["glibc_required"], "2.38")
                for name, record in marker["wheels"].items():
                    data = archive.extractfile(marker_name.rsplit("/", 1)[0] + "/" + name).read()
                    self.assertEqual(record["sha256"], hashlib.sha256(data).hexdigest())
                    self.assertEqual(record["size"], len(data))
                for record in marker["libraries"].values():
                    self.assertNotEqual(record["sha256"], record["source_sha256"])
                self.assertNotIn(str(root), json.dumps(marker))


if __name__ == "__main__":
    unittest.main()
