#!/usr/bin/env python3
"""Check the Linux desktop notices offline or verify a built AppImage without running it.

Regenerate APPIMAGE-NOTICES.txt from a reviewed manifest with --write --archives DIR
and the original Ubuntu build system's /usr/share (or --sysroot ROOT). A different
binary, source archive or license needs a new review. No network requests are made.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "scripts/licenses/linux-appimage"
MANIFEST = BASE / "manifest.json"
NOTICE = BASE / "APPIMAGE-NOTICES.txt"
STATIC = {"musl", "mimalloc", "zlib", "zstd", "libfuse", "squashfuse"}
HELPERS = STATIC | {"AppRun.wrapped", "linuxdeploy-plugin-gtk", "type2-runtime"}
PREFIX = "usr/lib/Fairbeam/"
BINARY = "usr/bin/fairbeam"
DELIMITER = b"\n\n========= SHA-256 "


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def match(actual, expected, label):
    require(actual == expected, f"{label}: expected {expected}, got {actual}")


def same_set(actual, expected, label):
    actual, expected = set(actual), set(expected)
    require(actual == expected, f"{label}: missing {sorted(expected - actual)}, "
            f"unexpected {sorted(actual - expected)}")


def validate(m):
    owners = {row["owner"] for row in m["files"].values() if "owner" in row}
    same_set(m["helpers"], HELPERS, "Helper components")
    same_set(owners, set(m["packages"]) | {"AppRun.wrapped", "linuxdeploy-plugin-gtk"},
             "Desktop file owners")
    same_set(m["sources"], (p["source"] for p in m["packages"].values()), "Source packages")
    for path, row in m["files"].items():
        require(("owner" in row) != ("generated" in row), f"Ambiguous ownership of {path}")
    require(not m["links"].keys() & m["files"].keys(), "Duplicate file and link")
    for name, pkg in m["packages"].items():
        doc = f"/usr/share/doc/{name.split(':')[0]}/copyright"
        require(doc in pkg["notices"], f"Missing copyright for {name}")
    for name, helper in m["helpers"].items():
        require(helper["notices"], f"Missing license for {name}")

    lock = json.loads((ROOT / "scripts/linux-source-inputs.json").read_bytes())
    pins = json.loads((ROOT / "runtime/pins.json").read_bytes())
    match(lock["pack_sha256"], pins["openems"]["linux-x86_64"]["sha256"], "Linux solver pack")
    desktop = {
        " ".join(row[:2]): {"dsc": name, "sha256": lock["files"]["ubuntu/" + name][1]}
        for name, row in lock["ubuntu"].items() if "desktop" in row[2:]
    }
    require(m["sources"] == desktop, "Desktop source records disagree with linux-source-inputs.json")
    for helper in m["helpers"].values():
        archive = helper["archive"]
        match(helper["sha256"], lock["files"]["helpers/" + archive][1], archive)
        match(helper["url"], lock["helper_urls"][archive], archive)


def collect(m, sysroot, archives):
    texts = {}

    def record(digest, data, origin):
        match(sha(data), digest, origin)
        texts[digest] = data

    for pkg in m["packages"].values():
        for name, digest in pkg["notices"].items():
            record(digest, (sysroot / name.lstrip("/")).read_bytes(), name)
    for helper in m["helpers"].values():
        path = archives / helper["archive"]
        match(file_hash(path), helper["sha256"], path.name)
        with tarfile.open(path) as archive:
            for ref in helper["notices"]:
                member = ref["member"]
                with archive.extractfile(member) as src:
                    if "offset" in ref:
                        src.seek(ref["offset"])
                        body = src.read(ref["length"])
                    else:
                        body = src.read()
                record(ref["sha256"], body, member)
    return texts


def render(m, texts):
    lines = [
        "Fairbeam Linux x86-64 AppImage",
        "Desktop libraries, deployment helpers and runtime notices",
        "",
        "See THIRD-PARTY-NOTICES.md for the application and solver notices.",
        "APPIMAGE-MANIFEST.json records the bundled desktop paths and source versions.",
        "Linuxdeploy generated the AppRun shell wrapper and adjusted library search paths.",
        "GNU build IDs associate adjusted binaries with the Ubuntu source packages.",
        "",
        "Each original text appears once below the index. Search for its SHA-256",
        "to find it. Ubuntu package notices cover entire source trees, including",
        "files outside this image. The terms in each notice apply to the files it names.",
        "",
        "Ubuntu binary packages",
    ]
    refs = set()

    def index(name, digest):
        refs.add(digest)
        lines.append(f"  {name}\n    {digest}")

    for name, pkg in sorted(m["packages"].items()):
        source = pkg["source"]
        lines.extend(["", f"{name} {pkg['version']} ({pkg['architecture']})",
                      f"  Source package {source} ({m['sources'][source]['dsc']})"])
        for origin, digest in sorted(pkg["notices"].items()):
            index(origin, digest)
    lines.extend([
        "", "Launch helpers and outer AppImage runtime", "",
        "The type2-runtime statically links libfuse, mimalloc, musl, squashfuse,",
        "zlib and zstd. Its source includes a patch for libfuse. The libfuse",
        "license index assigns LGPL 2.1 to the library. Zstd offers a choice",
        "of licenses. Source-file notices may also cover other architectures",
        "and upstream tools. Shared notices list a representative source file.",
    ])
    for name, helper in sorted(m["helpers"].items()):
        lines.extend(["", f"{name} {helper['version']}", f"  {helper['url']}"])
        for ref in helper["notices"]:
            label = ref["member"] + (" (source comment)" if "offset" in ref else "")
            index(label, ref["sha256"])

    same_set(texts, refs, "License texts")
    chunks = ["\n".join(lines).encode()]
    for digest, body in sorted(texts.items()):
        match(sha(body), digest, "License text")
        require(body.strip() and DELIMITER not in body, f"Invalid license body {digest}")
        chunks.extend([DELIMITER, digest.encode(), b" =========\n\n", body])
    return b"".join(chunks)


def check_notice(m, data):
    texts = {}
    for block in data.split(DELIMITER)[1:]:
        digest, body = block.split(b" =========\n\n", 1)
        texts[digest.decode()] = body
    require(render(m, texts) == data, "Notice index or text order differs from the manifest")
    return len(texts)


def resources(root):
    tauri = root / "src-tauri"
    patterns = {}
    for config in ["tauri.conf.json", "tauri.linux.release.conf.json"]:
        patterns.update(json.loads((tauri / config).read_bytes())["bundle"]["resources"])
    expected = {}
    for pattern, dest in patterns.items():
        count = 0
        for src in tauri.glob(pattern):
            contents = sorted(src.rglob("*")) if src.is_dir() else [src]
            for item in contents:
                require(not item.is_symlink(), f"Symlink in Fairbeam resources: {item}")
                if item.is_dir():
                    continue
                if src.is_dir():
                    rel = Path(dest) / item.relative_to(src)
                else:
                    rel = Path(dest) / item.name if dest.endswith("/") else Path(dest)
                require(not rel.is_absolute() and ".." not in rel.parts, f"Invalid resource: {rel}")
                name = PREFIX + rel.as_posix()
                require(name not in expected, f"Duplicate resource: {name}")
                expected[name] = item
                count += 1
        require(count, f"No files for Tauri resource {pattern}. Keep the dist used in the build.")
    for name, src in [("APPIMAGE-NOTICES.txt", NOTICE), ("APPIMAGE-MANIFEST.json", MANIFEST)]:
        require(PREFIX + name in expected and expected[PREFIX + name].resolve() == src,
                f"Tauri Linux resource mapping missing for {name}")
    return expected


def verify_outer(artifact, outer):
    # The pinned type2 ELF declares a 16-byte .digest_md5 slot. Appimagetool
    # fills it per bundle. The asset SHA-256 covers every other runtime byte.
    size, slot = outer["size"], outer["md5Offset"]
    require(0 < slot <= size - 16, "Invalid runtime digest offset")
    with artifact.open("rb") as stream:
        header = bytearray(stream.read(size))
        require(len(header) == size and any(header[slot:slot + 16]), "Missing AppImage digest")
        header[slot:slot + 16] = bytes(16)
        match(sha(header), outer["sha256"], "Outer runtime")
        superblock = stream.read(96)
        require(len(superblock) == 96 and superblock.startswith(b"hsqs"),
                "SquashFS must immediately follow the pinned runtime")
        used = int.from_bytes(superblock[40:48], "little")
        payload = artifact.stat().st_size - size
        require(96 <= used <= payload and payload in (used, (used + 4095) // 4096 * 4096),
                "Invalid SquashFS size or trailing data")
        stream.seek(size + used)
        require(not any(stream.read()), "Unexpected bytes in SquashFS padding")


def entries(directory):
    # Never traverse a symlink, even when it points to a directory.
    for item in directory.iterdir():
        mode = item.lstat().st_mode
        require(not (mode & 0o6000), f"Unexpected set-ID mode: {item}")
        if stat.S_ISDIR(mode):
            yield from entries(item)
        else:
            require(stat.S_ISREG(mode) or stat.S_ISLNK(mode), f"Special file: {item}")
            yield item


def verify_tree(m, tree, expected):
    paths = {p.relative_to(tree).as_posix(): p for p in entries(tree)}
    links = {name: os.readlink(p) for name, p in paths.items() if p.is_symlink()}
    same_set(links, m["links"], "AppImage symlinks")
    for name, target in links.items():
        match(target, m["links"][name], name)
    desktop = paths.keys() - links.keys()
    packaged = {name for name in desktop if name.startswith(PREFIX)}
    same_set(desktop - packaged, set(m["files"]) | {BINARY}, "Desktop payload")
    for name, ref in m["files"].items():
        path = paths[name]
        match(file_hash(path), ref["sha256"], name)
        match(bool(path.stat().st_mode & stat.S_IXUSR), ref.get("executable", False),
              name + " executable bit")

    # The Fairbeam binary changes on rebuild and linuxdeploy adjusts its RPATH.
    # Validate its format and mode here. This does not verify its source identity.
    exe = paths[BINARY]
    with exe.open("rb") as stream:
        head = stream.read(64)
    require(len(head) == 64 and head.startswith(b"\x7fELF\x02\x01\x01")
            and head[16:20] in (b"\x02\0>\0", b"\x03\0>\0")
            and exe.stat().st_mode & stat.S_IXUSR, "Expected executable x86-64 Fairbeam ELF")
    same_set(packaged, expected, "Fairbeam resources")
    for name, source in expected.items():
        path = paths[name]
        with path.open("rb") as stream:
            require(stream.read(4) != b"\x7fELF", f"Unreviewed native resource: {name}")
        match(file_hash(path), file_hash(source), name)
    return file_hash(exe)


def verify_artifact(m, artifact):
    expected = resources(ROOT)
    before = file_hash(artifact)
    verify_outer(artifact, m["outer"])
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "payload"
        subprocess.run(["unsquashfs", "-strict-errors", "-no-progress", "-processors", "2",
                        "-o", str(m["outer"]["size"]), "-d", str(tree), str(artifact)],
                       check=True, stdout=subprocess.DEVNULL)
        executable = verify_tree(m, tree, expected)
    match(file_hash(artifact), before, "AppImage changed during verification")
    print(f"Desktop files {len(m['files'])}, links {len(m['links'])}, resources {len(expected)}")
    print(f"Fairbeam ELF SHA-256 {executable}\nAppImage SHA-256 {before}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--artifact", type=Path, help="verify the SquashFS using unsquashfs")
    action.add_argument("--write", action="store_true", help="regenerate the notice")
    parser.add_argument("--sysroot", type=Path, default=Path("/"))
    parser.add_argument("--archives", type=Path, help="directory of pinned helper source archives")
    args = parser.parse_args()
    if args.write != bool(args.archives):
        parser.error("--archives and --write must be used together")
    m = json.loads(MANIFEST.read_bytes())
    validate(m)
    if args.write:
        NOTICE.write_bytes(render(m, collect(m, args.sysroot, args.archives)))
    n = check_notice(m, NOTICE.read_bytes())
    print(f"AppImage notices verified for {len(m['packages'])} Ubuntu packages and "
          f"{len(m['helpers'])} helpers ({n} distinct texts)")
    if args.artifact:
        verify_artifact(m, args.artifact.resolve())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Linux AppImage check failed: {exc}")
