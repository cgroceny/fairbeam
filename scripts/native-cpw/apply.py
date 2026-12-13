# SPDX-License-Identifier: GPL-3.0-or-later
"""Check, apply or verify the paired CPW feed patch on the pinned openEMS GPU source."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *args, data=None):
    result = subprocess.run(["git", "-C", str(root), *args], input=data, capture_output=True)
    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git {args[0]} failed: {detail}")
    return result.stdout


def read_regular_file(root, relative):
    path = root / relative
    for part in (path, *path.parents):
        if part == root:
            break
        if part.is_symlink() or part.is_junction():
            raise ValueError(f"{relative} traverses a link")
    if path.is_file():
        return path.read_bytes()
    if path.exists():
        raise ValueError(f"{relative} is not a regular file")
    return None


def snapshot(root, files):
    return {relative: read_regular_file(root, relative) for relative in files}


def normalize(data):
    return data.replace(b"\r\n", b"\n")


def restore_endings(data, recipe):
    if recipe.get("crlf"):
        return data.replace(b"\n", b"\r\n")
    lines = data.split(b"\n")
    for line in recipe.get("crlf_lines", []):
        lines[line] += b"\r"
    return b"\n".join(lines)


def check_source(root, recipe, *, verify_only):
    branch = git(root, "rev-parse", "HEAD").decode().strip()
    origin = Path(git(root, "rev-parse", "--show-toplevel").decode("utf-8").strip()).resolve()
    if origin != root or branch != recipe["source_revision"]:
        raise ValueError(f"Use the openEMS checkout root at {recipe['source_revision']}")
    status = git(root, "-c", "core.quotepath=false", "status", "--porcelain=v1",
                 "--untracked-files=all", "--no-renames", "-z").decode("utf-8").split("\0")
    for entry in filter(None, status):
        if not verify_only or entry[3:] not in recipe["files"] or entry[:3] not in (" M ", "?? "):
            raise ValueError("Use a dedicated openEMS checkout without unrelated or staged changes")


def make_patched_payload(original, recipe, patch):
    # Compose and check the complete patch before writing anything to the source tree.
    with TemporaryDirectory(prefix="openems-paired-cpw-") as temp:
        scratch = Path(temp)
        for relative, contents in original.items():
            expected = recipe["files"][relative]["base_lf_sha256"]
            actual = None if contents is None else digest(normalize(contents))
            if actual != expected:
                raise ValueError(f"{relative} does not match the pinned source")
            if contents is not None:
                destination = scratch / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(normalize(contents))
        # The diff file is LF. Reconstruct the exact validated source bytes below.
        git(scratch, "-c", "core.autocrlf=false", "apply", "--whitespace=nowarn", "-", data=patch)
        patched = snapshot(scratch, original)
        for relative, contents in patched.items():
            if contents is None:
                raise RuntimeError(f"Patch did not produce {relative}")
            patched[relative] = restore_endings(contents, recipe["files"][relative])
        return patched


def verify_hashes(files, recipe):
    for path, data in files.items():
        expected = recipe["files"][path]["patched_sha256"]
        if data is None or digest(data) != expected:
            raise ValueError(f"Patched source fingerprint differs for {path}")


def apply(source, *, check_only=False, verify_only=False):
    root = Path(source).resolve(strict=True)
    recipe = json.loads((HERE / "source.json").read_text(encoding="utf-8"))
    patch = normalize((HERE / "openems-paired-cpw.patch").read_bytes())
    if digest(patch) != recipe["patch_sha256"]:
        raise ValueError("Patch fingerprint differs")
    check_source(root, recipe, verify_only=verify_only)
    original = snapshot(root, recipe["files"])
    if verify_only:
        verify_hashes(original, recipe)
        status = "verified"
    else:
        patched = make_patched_payload(original, recipe, patch)
        verify_hashes(patched, recipe)
        status = "checked"
        if not check_only:
            if original != snapshot(root, recipe["files"]):
                raise RuntimeError("openEMS sources changed during patch preparation")
            written = []
            try:
                for name, data in patched.items():
                    path = root / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open("wb" if original[name] is not None else "xb") as file:
                        written.append(name)
                        file.write(data)
                verify_hashes(snapshot(root, recipe["files"]), recipe)
            except (OSError, ValueError):
                for name in reversed(written):
                    path = root / name
                    if original[name] is None:
                        path.unlink(missing_ok=True)
                    else:
                        path.write_bytes(original[name])
                raise
            status = "applied"
    return {"status": status, "source_revision": recipe["source_revision"],
            "patch_sha256": recipe["patch_sha256"], "files_verified": len(recipe["files"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="prepare and check the patch without writing it")
    mode.add_argument("--verify", action="store_true", help="verify an already patched source tree")
    args = parser.parse_args()
    try:
        result = apply(args.source, check_only=args.check, verify_only=args.verify)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
