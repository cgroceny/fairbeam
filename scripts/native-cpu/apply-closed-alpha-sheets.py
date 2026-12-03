"""Apply the opt-in closed-alpha conducting-sheet correction to a clean LF checkout.

This combined patch includes the seam and magnetic-coefficient changes.
It does not enable the option, build a library or install a runtime.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

REVISION = "12cd91de21548987b835ce21f10fd8421d74da78"
HERE = Path(__file__).resolve().parent
PATCH = HERE / "openems-closed-alpha-sheets-12cd91de2.patch"
PATCH_SHA = "850d24f5f6786b2429eaafc02d9680493774864119cd98e811835868ca640275"
HARNESS = HERE / "tests/closed_alpha_sheets_harness.cpp"
HARNESS_SHA = "a6a44483dffd5a3c14fd8c9ebf345dc8078355308adfdcd089dbb3e89ed7fb91"
HEADER = "FDTD/extensions/conducting_sheet_periodic_topology.h"
BEFORE = {
    "FDTD/extensions/operator_ext_conductingsheet.cpp": "1a557d02e2dbf3ced5245814e51a38b90353683abc21e6cf2d1d547f2361b4dd",
    "FDTD/extensions/operator_ext_conductingsheet.h": "a2e7b55a1c66872bf7e2d44d9ed4694bd975d561b7ca8b5eca3da53ee241d503",
}
AFTER = {
    HEADER: "f41f18888843415df4eeb7506bc711e63d99cdd432478afc420e6d2096921b23",
    "FDTD/extensions/operator_ext_conductingsheet.cpp": "d79de3913cedfb04134242979ca0911834afe32fa4d89a73afa50ad12421a814",
    "FDTD/extensions/operator_ext_conductingsheet.h": "ff7c07159e5694f1fc41dbf3a3e2b0def9cda57a53d76d3695adf41bff31269f",
}


def verified(path, sha):
    if not path.is_file() or path.resolve() != path:
        raise ValueError(f"Expected a regular file at {path}")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"SHA-256 mismatch at {path}. Use the exact LF bytes.")
    return data


def git(root, *args, data=None):
    return subprocess.run(
        ["git", "--no-optional-locks", "-C", str(root), "-c", "core.autocrlf=false",
         "-c", "core.eol=lf", *args], input=data, stdout=subprocess.PIPE, check=True
    ).stdout


def apply(source, *, check_only=False):
    root = Path(source).resolve(strict=True)
    if git(root, "rev-parse", "--show-prefix").strip() or not (root / ".git").exists():
        raise ValueError("Select the openEMS checkout root")
    if git(root, "rev-parse", "HEAD").strip().decode("ascii") != REVISION:
        raise ValueError(f"Expected openEMS revision {REVISION}")
    patch = verified(PATCH, PATCH_SHA)
    verified(HARNESS, HARNESS_SHA)
    if (root / HEADER).exists() or (root / HEADER).is_symlink():
        raise ValueError("The periodic sheet header already exists")
    for name, sha in BEFORE.items():
        verified(root / name, sha)
    if git(root, "status", "--porcelain=v1", "--untracked-files=all"):
        raise ValueError("Use a clean source checkout before applying other patches")
    git(root, "apply", "--check", "--whitespace=nowarn", data=patch)
    if not check_only:
        git(root, "apply", "--intent-to-add", "--whitespace=nowarn", data=patch)
        for name, sha in AFTER.items():
            verified(root / name, sha)
        git(root, "diff", "--check")
    return dict(status="checked" if check_only else "applied", source_revision=REVISION,
                patch_sha256=PATCH_SHA, harness_sha256=HARNESS_SHA,
                files_changed=0 if check_only else len(AFTER),
                source_sha256=BEFORE if check_only else AFTER)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="check the inputs without applying the patch")
    args = parser.parse_args()
    print(json.dumps(apply(args.source, check_only=args.check)))
