"""Linux managed-runtime selection, pack validation and offline bootstrap fixtures."""

from contextlib import contextmanager, redirect_stderr, redirect_stdout
import hashlib
import http.server
import importlib.util
from importlib import metadata
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock


REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("fairbeam_runtime_linux_install", REPO / "runtime/install.py")
install = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(install)


def add_bytes(archive, name, data, mode=0o644):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = mode
    archive.addfile(info, BytesIO(data))


@contextmanager
def archive_http(payload, status=200):
    """Serve fixture bytes on loopback; bypass ambient proxies, never contact the network."""
    requests = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            self.send_response(status)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    opener = install.urllib.request.build_opener(install.urllib.request.ProxyHandler({}))
    try:
        with mock.patch.object(install.urllib.request, "urlopen", side_effect=opener.open):
            yield f"http://127.0.0.1:{server.server_address[1]}/native.tar.gz", requests
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


class RuntimeArchiveDownload(unittest.TestCase):
    def test_http_download_does_not_follow_predictable_part_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cache = base / "cache"
            cache.mkdir()
            dest = cache / "native.tar.gz"
            sentinel = base / "outside.txt"
            sentinel.write_bytes(b"outside sentinel")
            old_part = dest.with_suffix(dest.suffix + ".part")
            try:
                old_part.symlink_to(sentinel)
            except OSError as error:
                self.skipTest(f"symlinks unavailable: {error}")
            payload = b"verified archive fixture"
            with archive_http(payload) as (url, requests), mock.patch.object(install, "progress"):
                self.assertEqual(install.download(url, dest, hashlib.sha256(payload).hexdigest(), None, "fixture"), dest)
            self.assertEqual(requests, ["/native.tar.gz"])
            self.assertEqual(dest.read_bytes(), payload)
            self.assertEqual(sentinel.read_bytes(), b"outside sentinel")
            self.assertTrue(old_part.is_symlink())
            self.assertEqual(sorted(p.name for p in cache.iterdir()), ["native.tar.gz", "native.tar.gz.part"])

    def test_hash_failure_preserves_previous_cache_and_removes_owned_partial(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "native.tar.gz"
            previous = b"previous verified build"
            dest.write_bytes(previous)
            wanted = hashlib.sha256(b"new pinned build").hexdigest()
            with archive_http(b"corrupt response") as (url, requests), \
                    mock.patch.object(install, "progress"), redirect_stderr(StringIO()), \
                    self.assertRaises(SystemExit):
                install.download(url, dest, wanted, None, "fixture")
            self.assertEqual(requests, ["/native.tar.gz"])
            self.assertEqual(dest.read_bytes(), previous)
            self.assertEqual(list(dest.parent.iterdir()), [dest])

    def test_http_error_preserves_previous_cache_and_closes_partial(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "native.tar.gz"
            dest.write_bytes(b"previous verified build")
            with archive_http(b"not found", status=404) as (url, requests), \
                    mock.patch.object(install, "progress"), redirect_stderr(StringIO()), \
                    self.assertRaises(SystemExit):
                install.download(url, dest, "0" * 64, None, "fixture")
            self.assertEqual(requests, ["/native.tar.gz"])
            self.assertEqual(dest.read_bytes(), b"previous verified build")
            self.assertEqual(list(dest.parent.iterdir()), [dest])

    def test_verified_cache_skips_download_and_temp_file_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "native.tar.gz"
            payload = b"already verified"
            dest.write_bytes(payload)
            with mock.patch.object(install.urllib.request, "urlopen") as request, \
                    mock.patch.object(install.tempfile, "mkstemp") as create, \
                    mock.patch.object(install, "progress"):
                self.assertEqual(install.download("https://unused.invalid/native.tar.gz", dest,
                    hashlib.sha256(payload).hexdigest(), None, "fixture"), dest)
            request.assert_not_called()
            create.assert_not_called()
            self.assertEqual(dest.read_bytes(), payload)


class LinuxRuntimeInstall(unittest.TestCase):
    def test_managed_linux_environment_does_not_inherit_appimage_library_paths(self):
        inherited = {"LD_LIBRARY_PATH": "/other/lib", "LD_PRELOAD": "/other/preload.so", "KEEP_FIXTURE": "yes"}
        with mock.patch.dict(os.environ, inherited), mock.patch.object(install.sys, "platform", "linux"):
            env = install.child_env(Path("runtime"))
        self.assertNotIn("LD_LIBRARY_PATH", env)
        self.assertNotIn("LD_PRELOAD", env)
        self.assertEqual(env["KEEP_FIXTURE"], "yes")
        with mock.patch.dict(os.environ, inherited), mock.patch.object(install.sys, "platform", "darwin"):
            self.assertEqual(install.child_env(Path("runtime"))["LD_LIBRARY_PATH"], "/other/lib")

    def test_platform_selection_preserves_windows_and_macos(self):
        for system, machine, expected in (("linux", "x86_64", "linux-x86_64"),
                ("linux", "AMD64", "linux-x86_64"), ("win32", "AMD64", "windows-x64"),
                ("darwin", "arm64", "macos-arm64")):
            with self.subTest(system=system, machine=machine), \
                    mock.patch.object(install.sys, "platform", system), \
                    mock.patch.object(install.platform, "machine", return_value=machine):
                self.assertEqual(install.platform_key(), expected)
        with mock.patch.object(install.sys, "platform", "linux"), \
                mock.patch.object(install.platform, "machine", return_value="aarch64"), \
                redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            install.platform_key()

    def test_linux_pack_is_flattened_and_stamped_only_after_identity_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "native.tar.gz"
            with tarfile.open(archive, "w:gz") as tar:
                add_bytes(tar, "pack/openems-pack.json", b'{"platform":"linux-x86_64"}')
                add_bytes(tar, "pack/wheels/openEMS-1-cp313-cp313-linux_x86_64.whl", b"fixture")
            with mock.patch.object(install, "progress"):
                target = install.unpack_openems(archive, "linux-pack", root, "fixture-hash")
            self.assertEqual(target, root / "openEMS")
            self.assertTrue((target / "wheels/openEMS-1-cp313-cp313-linux_x86_64.whl").is_file())
            self.assertEqual(json.loads((target / install.STAMP).read_text())["sha256"], "fixture-hash")

    def test_wrong_platform_or_escaping_linux_pack_preserves_existing_tree(self):
        for bad in ("macos-arm64", "missing-marker", "escaping-member"):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                old = root / "openEMS/keep.txt"
                old.parent.mkdir()
                old.write_bytes(b"working runtime")
                archive = root / "wrong.tar.gz"
                with tarfile.open(archive, "w:gz") as tar:
                    if bad != "missing-marker":
                        add_bytes(tar, "pack/openems-pack.json", json.dumps({"platform": bad}).encode())
                    if bad == "escaping-member":
                        add_bytes(tar, "../../escaped.txt", b"must not escape")
                with mock.patch.object(install, "progress"), redirect_stderr(StringIO()), \
                        self.assertRaises((SystemExit, tarfile.FilterError)):
                    install.unpack_openems(archive, "linux-pack", root, "different-hash")
                self.assertEqual(old.read_bytes(), b"working runtime")
                self.assertFalse((root / "escaped.txt").exists())
                self.assertEqual(sorted(p.name for p in root.iterdir()), ["openEMS", "wrong.tar.gz"])

    def test_linux_verify_rejects_missing_foreign_and_deleted_solver_libraries(self):
        expected = "/managed runtime/fairbeam_openems_libs"
        good = [expected + "/libCSXCAD.so.0", expected + "/libopenEMS.so.0"]
        variants = [good, good[:1], ["/usr/lib/libCSXCAD.so.0", good[1]],
                    good + ["/usr/lib/libopenEMS.so.0"], [good[0], good[1] + " (deleted)"]]
        for paths in variants:
            with self.subTest(paths=paths):
                maps = "\n".join("001-002 r-xp 0000 01:01 1 " + p for p in paths)
                modules = {name: SimpleNamespace(__version__="fixture") for name in ("CSXCAD", "openEMS", "fairbeam")}

                def run(command, **kwargs):
                    output = StringIO()
                    try:
                        with redirect_stdout(output):
                            exec(command[2], {})
                    except RuntimeError as error:
                        return subprocess.CompletedProcess(command, 1, output.getvalue(), str(error))
                    return subprocess.CompletedProcess(command, 0, output.getvalue(), "")

                with mock.patch.object(install.sys, "platform", "linux"), \
                        mock.patch.dict(sys.modules, modules), \
                        mock.patch.object(metadata, "distribution", return_value=SimpleNamespace(locate_file=lambda _: expected)), \
                        mock.patch.object(metadata, "version", return_value="fixture"), \
                        mock.patch.object(Path, "read_text", return_value=maps), \
                        mock.patch.object(install.subprocess, "run", side_effect=run), \
                        mock.patch.object(install, "progress"), redirect_stderr(StringIO()):
                    if paths == good:
                        self.assertEqual(install.verify(Path("python"), Path("runtime"), "fairbeam_openems_libs")["openems"], "fixture")
                        self.assertEqual(install.verify(Path("python"), Path("runtime"))["openems"], "fixture")
                    else:
                        with self.assertRaises(SystemExit):
                            # An app-only refresh (no explicit libs argument) must check too.
                            install.verify(Path("python"), Path("runtime"))


@unittest.skipUnless(sys.platform == "linux", "Linux POSIX bootstrap fixture")
class LinuxBootstrapShell(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="fairbeam-linux-bootstrap-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "user data/runtime"
        self.resources = self.base / "app resources"
        (self.resources / "runtime").mkdir(parents=True)
        (self.resources / "runtime/pins.json").write_text("{}")
        (self.resources / "runtime/install.py").write_text("# stage 2 fixture")
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.archive = self.base / "uv.tar.gz"
        uv = b'''#!/bin/sh
set -eu
case "$1" in
  --version) printf 'uv 0.12.19\\n';;
  python) mkdir -p "$UV_PYTHON_INSTALL_DIR";;
  venv)
    mkdir -p "$2/bin"
    cat > "$2/bin/python" <<'STAGE2'
#!/bin/sh
set -eu
test -z "${PYTHONPATH:-}"
test -z "${UV_PYTHON_INSTALL_MIRROR:-}"
test -z "${FAIRBEAM_BOOTSTRAP_UV_URL:-}"
printf '%s\\n' "$@" > "$FIXTURE_RESULT"
STAGE2
    chmod +x "$2/bin/python";;
  *) exit 71;;
esac
'''
        with tarfile.open(self.archive, "w:gz") as tar:
            add_bytes(tar, "uv-linux/uv", uv, 0o755)
        self.write_tool("curl", '''#!/bin/sh
set -eu
printf 'download\\n' >> "$FIXTURE_DOWNLOADS"
while [ "$#" -gt 0 ]; do
  if [ "$1" = -o ]; then cp "$FIXTURE_ARCHIVE" "$2"; exit 0; fi
  shift
done
exit 72
''')
        for name in ("python", "python3", "jq", "plutil"):
            self.write_tool(name, "#!/bin/sh\nexit 73\n")
        self.env = dict(os.environ, PATH=str(self.bin) + ":/usr/bin:/bin",
            FAIRBEAM_BOOTSTRAP_UV_URL="https://example.invalid/uv.tar.gz",
            FAIRBEAM_BOOTSTRAP_UV_SHA256=hashlib.sha256(self.archive.read_bytes()).hexdigest(),
            FAIRBEAM_BOOTSTRAP_UV_VERSION="0.12.19", FAIRBEAM_BOOTSTRAP_PYTHON="3.13",
            FIXTURE_ARCHIVE=str(self.archive), FIXTURE_DOWNLOADS=str(self.base / "downloads.txt"),
            FIXTURE_RESULT=str(self.base / "result.txt"), PYTHONPATH="/unrelated/python",
            UV_PYTHON_INSTALL_MIRROR="https://unrelated.invalid")

    def write_tool(self, name, content):
        target = self.bin / name
        target.write_text(content)
        target.chmod(0o755)

    def bootstrap(self, *args, root=None):
        return subprocess.run(["/bin/sh", str(REPO / "runtime/setup-runtime-linux.sh"),
            "--runtime-root", str(root or self.root), "--resources", str(self.resources), *args],
            env=self.env, capture_output=True, text=True, timeout=10)

    def test_fresh_bootstrap_needs_no_system_python_and_forwards_spaced_paths(self):
        result = self.bootstrap("--openems-archive", "/local archive/solver.tar.gz")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.base / "downloads.txt").read_text(), "download\n")
        self.assertEqual((self.base / "result.txt").read_text().splitlines(), [
            str(self.resources / "runtime/install.py"), "--runtime-root", str(self.root),
            "--resources", str(self.resources), "--openems-archive", "/local archive/solver.tar.gz"])

    def test_bad_hash_on_repair_preserves_existing_python(self):
        sentinel = self.root / "venv/keep.txt"
        sentinel.parent.mkdir(parents=True)
        sentinel.write_text("working")
        self.env["FAIRBEAM_BOOTSTRAP_UV_SHA256"] = "0" * 64
        result = self.bootstrap("--repair")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SHA-256 mismatch", result.stderr)
        self.assertEqual(sentinel.read_text(), "working")
        self.assertFalse((self.root / "uv/uv").exists())
        self.assertFalse((self.base / "result.txt").exists())
        self.assertEqual(list((self.root / "downloads").iterdir()), [])

    def test_repair_recreates_only_managed_python_and_reuses_verified_uv(self):
        first = self.bootstrap()
        self.assertEqual(first.returncode, 0, first.stderr)
        stale = self.root / "venv/stale.txt"
        stale.write_text("old environment")
        project = self.root.parent / "project.design.json"
        project.write_text("keep user work")
        repaired = self.bootstrap("--repair")
        self.assertEqual(repaired.returncode, 0, repaired.stderr)
        self.assertFalse(stale.exists())
        self.assertEqual(project.read_text(), "keep user work")
        self.assertEqual((self.base / "downloads.txt").read_text(), "download\n")
        self.assertEqual((self.base / "result.txt").read_text().splitlines()[-1], "--repair")

    def test_cache_links_cannot_redirect_downloads_outside_runtime(self):
        cache = self.root / "downloads"
        cache.mkdir(parents=True)
        sentinel = self.base / "outside.txt"
        sentinel.write_bytes(b"outside sentinel")
        part_link = cache / "uv-0.12.19.tar.gz.part"
        part_link.symlink_to(sentinel)
        # An existing archive symlink must also be replaced itself, not followed as a directory.
        outside = self.base / "outside directory"
        outside.mkdir()
        archive_link = cache / "uv-0.12.19.tar.gz"
        archive_link.symlink_to(outside, target_is_directory=True)
        result = self.bootstrap()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sentinel.read_bytes(), b"outside sentinel")
        self.assertTrue(part_link.is_symlink())
        self.assertFalse(archive_link.is_symlink())
        self.assertEqual(archive_link.read_bytes(), self.archive.read_bytes())
        self.assertEqual(list(outside.iterdir()), [])
        self.assertEqual(sorted(p.name for p in cache.iterdir()),
                         ["uv-0.12.19.tar.gz", "uv-0.12.19.tar.gz.part"])

    def test_cached_uv_symlink_is_rejected_without_executing_target(self):
        target = self.base / "external uv"
        executed = self.base / "executed.txt"
        target.write_text('#!/bin/sh\nprintf executed > "$FIXTURE_EXECUTED"\nprintf "uv 0.12.19\\n"\n')
        target.chmod(0o755)
        self.env["FIXTURE_EXECUTED"] = str(executed)
        uv = self.root / "uv/uv"
        uv.parent.mkdir(parents=True)
        uv.symlink_to(target)
        result = self.bootstrap()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("executable must not be a symbolic link", result.stderr)
        self.assertFalse(executed.exists())
        self.assertTrue(uv.is_symlink())
        self.assertFalse((self.base / "downloads.txt").exists())

    def test_linked_ancestor_is_allowed_but_runtime_root_link_is_rejected(self):
        actual = self.base / "physical"
        actual.mkdir()
        alias = self.base / "alias"
        alias.symlink_to(actual, target_is_directory=True)
        result = self.bootstrap(root=alias / "runtime")
        self.assertEqual(result.returncode, 0, result.stderr)
        bad_parent = self.base / "bad"
        bad_parent.mkdir()
        linked_root = bad_parent / "runtime"
        linked_root.symlink_to(actual / "runtime", target_is_directory=True)
        result = self.bootstrap("--repair", root=linked_root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must not be symbolic links", result.stderr)
        self.assertTrue((actual / "runtime/venv/bin/python").is_file())

    def test_missing_pin_fails_before_download_or_directory_creation(self):
        del self.env["FAIRBEAM_BOOTSTRAP_UV_SHA256"]
        result = self.bootstrap()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.root.exists())
        self.assertFalse((self.base / "downloads.txt").exists())


if __name__ == "__main__":
    unittest.main()
