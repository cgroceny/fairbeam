"""Package or verify the Linux third-party sources. See scripts/LINUX-SOURCE.md."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import tarfile

REPO = Path(__file__).resolve().parent.parent
LOCK = "scripts/linux-source-inputs.json"
RECIPES = [LOCK, "scripts/linux-corresponding-source.py", "scripts/LINUX-SOURCE.md",
           "scripts/build-openems-linux-pack.py", "LICENSE"]
ROOT = "fairbeam-linux-sources/"


def inventory():
    lock = json.loads((REPO / LOCK).read_bytes())
    files = lock["files"].copy()
    for name in files:
        if not re.fullmatch(r"(helpers|solver|ubuntu)/[-a-zA-Z0-9_.+~/]+", name):
            raise ValueError(f"invalid source path: {name}")
        if any(part in ("", ".", "..") for part in name.split("/")):
            raise ValueError(f"invalid source path: {name}")
    for name in RECIPES:
        content = (REPO / name).read_bytes()
        files[name] = [len(content), hashlib.sha256(content).hexdigest()]
    return lock, dict(sorted(files.items()))


def member(name, size):
    info = tarfile.TarInfo(ROOT + name)
    info.size = size
    info.mode = 0o644
    return info


def descriptor(data, name, lock):
    """Check source identity and ensure every original and patch archive is included."""
    text = data.decode()
    package, version, *_ = lock["ubuntu"][name.split("/")[-1]]
    for key, value in (("Source", package), ("Version", version)):
        if re.findall(rf"^{key}: (.+)$", text, re.M) != [value]:
            raise ValueError(f"{name}: wrong {key}")
    section, = re.findall(r"^Checksums-Sha256:\n((?: .+\n)+)", text, re.M)
    for line in section.splitlines():
        sha, size, filename = line.split()
        path = "ubuntu/" + filename
        if lock["files"].get(path) != [int(size), sha]:
            raise ValueError(f"{name}: source mismatch for {filename}")
        yield path


def verify(path, lock, files):
    """Check exact USTAR framing, hashes and source references without extracting."""
    expected = {"ubuntu/" + name for name in lock["ubuntu"]}
    expected.update("helpers/" + name for name in lock["helper_urls"])
    expected.update(f"solver/{c['name']}-{c['revision']}.tar.gz"
                    for c in lock["native"]["components"])
    with path.open("rb") as stream:
        for name, (size, sha) in files.items():
            header = member(name, size).tobuf(tarfile.USTAR_FORMAT)
            if stream.read(len(header)) != header:
                raise ValueError(f"unexpected header for {name}")
            h = hashlib.sha256()
            start = stream.tell()
            remaining = size
            while remaining:
                chunk = stream.read(min(remaining, 1024 * 1024))
                if not chunk:
                    raise ValueError(f"truncated member: {name}")
                h.update(chunk)
                remaining -= len(chunk)
            if h.hexdigest() != sha:
                raise ValueError(f"SHA-256 mismatch: {name}")
            if name.endswith(".dsc"):
                stream.seek(start)
                expected.update(descriptor(stream.read(size), name, lock))
            padding = -size % tarfile.BLOCKSIZE
            if stream.read(padding) != bytes(padding):
                raise ValueError(f"invalid padding: {name}")
        tail = 2 * tarfile.BLOCKSIZE
        tail += -(stream.tell() + tail) % tarfile.RECORDSIZE
        if stream.read(tail + 1) != bytes(tail):
            raise ValueError("invalid trailer or extra archive members")
        if expected != set(lock["files"]):
            raise ValueError(f"source membership mismatch: {expected ^ set(lock['files'])}")
        stream.seek(0)
        return hashlib.file_digest(stream, "sha256").hexdigest()


def create(path, roots, lock, files):
    # Exclusive creation protects existing assets even if verification fails.
    with path.open("xb") as output:
        try:
            with tarfile.open(fileobj=output, mode="w", format=tarfile.USTAR_FORMAT) as tar:
                for name, (size, _) in files.items():
                    if name in RECIPES:
                        source = REPO / name
                    else:
                        group, relative = name.split("/", 1)
                        source = roots[group] / relative
                    if not source.is_file() or source.stat().st_size != size:
                        raise ValueError(f"missing file or size mismatch: {name}")
                    with source.open("rb") as content:
                        tar.addfile(member(name, size), content)
            output.close()
            return verify(path, lock, files)
        except BaseException:
            output.close()
            path.unlink()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", type=Path)
    mode.add_argument("--out", type=Path)
    for group in ("solver", "ubuntu", "helpers"):
        parser.add_argument("--" + group, type=Path)
    args = parser.parse_args()
    lock, files = inventory()
    if args.verify:
        sha = verify(args.verify, lock, files)
    else:
        if not (args.solver and args.ubuntu and args.helpers):
            parser.error("--out requires --solver, --ubuntu and --helpers")
        sha = create(args.out, vars(args), lock, files)
    print(f"{sha}  {(args.verify or args.out).name}")


if __name__ == "__main__":
    main()
