# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise both openEMS patch recipes in disposable clones of a local source checkout."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

PACKAGE = Path(__file__).resolve().parents[1]


def check_clone(source, revision, autocrlf, holes):
    with TemporaryDirectory(prefix="openems-recipe-") as temp:
        root = Path(temp) / "source"
        subprocess.run(["git", "clone", "--quiet", "--no-hardlinks", "--no-checkout",
                        str(source), str(root)], check=True)

        def git(*args):
            return subprocess.check_output(["git", "-C", str(root), *args])

        def patch(*args, reject=False):
            p = subprocess.run([sys.executable, str(PACKAGE / "apply.py"),
                                "--source", str(root), *args], capture_output=True, text=True)
            if reject:
                if not p.returncode:
                    raise AssertionError(f"Unexpectedly accepted {args}")
                return
            if p.returncode:
                raise AssertionError(p.stderr)
            result = json.loads(p.stdout)
            if result["files_verified"] != (44 if holes else 43):
                raise AssertionError(result)

        git("config", "core.autocrlf", autocrlf)
        git("checkout", "--quiet", "--detach", revision)
        flag = ["--orthogonal-holes"]
        options = flag if holes else []
        patch(*options, "--check")
        if git("status", "--porcelain=v1", "--untracked-files=all"):
            raise AssertionError("--check changed the checkout")
        patch(*options)
        patch(*options, "--verify")
        patch(*options, reject=True)
        patch(*([] if holes else flag), "--verify", reject=True)
        with (root / "FDTD/extensions/volume_surface_geometry.h").open("ab") as file:
            file.write(b"\n")
        patch(*options, "--verify", reject=True)
        print(f"Passed core.autocrlf={autocrlf}, orthogonal_holes={holes}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    revision = json.loads((PACKAGE / "source.json").read_text(encoding="utf-8"))["source_revision"]
    for autocrlf in ("false", "true"):
        for holes in (False, True):
            check_clone(args.source.resolve(strict=True), revision, autocrlf, holes)
