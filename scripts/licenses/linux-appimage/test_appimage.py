"""Focused Linux AppImage checks. No download, build or desktop required."""
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest

api = runpy.run_path(str(Path(__file__).resolve().parents[2] / "check-linux-appimage.py"))


class NoticeTest(unittest.TestCase):
    def setUp(self):
        self.m = json.loads(api["MANIFEST"].read_bytes())
        self.data = api["NOTICE"].read_bytes()

    def test_reviewed_manifest(self):
        api["validate"](self.m)
        self.assertEqual(len(self.m["packages"]), 128)
        self.assertEqual(len(self.m["sources"]), 88)
        self.assertEqual(len(self.m["helpers"]), 9)
        self.assertEqual(len(self.m["files"]), 261)
        self.assertEqual(len(self.m["links"]), 30)
        self.assertEqual(api["check_notice"](self.m, self.data), 237)

    def test_rejects_stale_index_or_modified_text(self):
        for changed in [b"x" + self.data, self.data[:-1]]:
            with self.assertRaises(ValueError):
                api["check_notice"](self.m, changed)

    def test_rejects_different_source_archive(self):
        self.m["helpers"]["musl"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "musl"):
            api["validate"](self.m)

    def test_rejects_missing_static_library(self):
        del self.m["helpers"]["mimalloc"]
        with self.assertRaisesRegex(ValueError, "mimalloc"):
            api["validate"](self.m)


class RuntimeTest(unittest.TestCase):
    def test_only_digest_slot_varies(self):
        header = b"runtime!" + bytes(16) + b"tail"
        outer = {"size": len(header), "md5Offset": 8, "sha256": api["sha"](header)}
        body = b"hsqs" + bytes(36) + (96).to_bytes(8, "little") + bytes(48)
        image = b"runtime!" + b"x" * 16 + b"tail" + body
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.AppImage"
            path.write_bytes(image)
            api["verify_outer"](path, outer)
            for bad in [header + body, image[1:], image + b"x", b"x" + image[1:]]:
                path.write_bytes(bad)
                with self.assertRaises(ValueError):
                    api["verify_outer"](path, outer)


@unittest.skipUnless(os.name == "posix", "AppImage file modes and symlinks require POSIX")
class PayloadTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tree = Path(tmp.name) / "payload"

        def create(name, data):
            path = self.tree / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            return path

        self.exe = create(api["BINARY"], b"\x7fELF\x02\x01\x01" + bytes(9)
                          + b"\x03\0>\0" + bytes(44))
        self.exe.chmod(0o755)
        self.desktop = create("cache", b"cache")
        self.link = self.tree / "link"
        self.link.symlink_to("cache")
        key = api["PREFIX"] + "APPIMAGE-NOTICES.txt"
        self.embedded = create(key, b"notice")
        source = Path(tmp.name) / "original"
        source.write_bytes(b"notice")
        self.resources = {key: source}
        self.m = {"files": {"cache": {"sha256": api["sha"](b"cache")}},
                  "links": {"link": "cache"}}

    def verify(self):
        return api["verify_tree"](self.m, self.tree, self.resources)

    def test_rebuilt_application(self):
        old = self.verify()
        self.exe.write_bytes(self.exe.read_bytes() + b"new build")
        self.assertNotEqual(self.verify(), old)
        self.exe.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "executable"):
            self.verify()

    def test_changed_or_missing_payload(self):
        for path in [self.desktop, self.embedded]:
            data = path.read_bytes()
            path.write_bytes(data + b"!")
            with self.assertRaisesRegex(ValueError, path.name):
                self.verify()
            path.unlink()
            with self.assertRaisesRegex(ValueError, "missing"):
                self.verify()
            path.write_bytes(data)

    def test_new_file_and_retargeted_link(self):
        extra = self.tree / "new.so"
        extra.touch()
        with self.assertRaisesRegex(ValueError, "new.so"):
            self.verify()
        extra.unlink()
        self.link.unlink()
        self.link.symlink_to("../original")
        with self.assertRaisesRegex(ValueError, "link"):
            self.verify()


if __name__ == "__main__":
    unittest.main()
