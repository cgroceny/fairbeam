#!/bin/sh
# Linux x86_64 managed runtime bootstrap. The desktop shell parses bundled pins.json and
# supplies the four FAIRBEAM_BOOTSTRAP_* values below. No host Python, jq, sudo or shell eval.
set -eu
umask 022

root=
res=
repair=
archive=
tmp=
fail() { printf 'Fairbeam runtime: error: %s\n' "$*" >&2; exit 1; }
# Messages here are fixed strings or validated versions; stage 2 handles arbitrary JSON text.
progress() { printf 'FAIRBEAM-PROGRESS {"step":"%s","message":"%s"}\n' "$1" "$2"; }
while [ "$#" -gt 0 ]; do
    case "$1" in
        --runtime-root) [ "$#" -ge 2 ] || fail "missing value for $1"; root=$2; shift 2;;
        --resources) [ "$#" -ge 2 ] || fail "missing value for $1"; res=$2; shift 2;;
        --repair) repair=--repair; shift;;
        --openems-archive) [ "$#" -ge 2 ] || fail "missing value for $1"; archive=$2; shift 2;;
        *) fail "unknown argument: $1";;
    esac
done
[ -n "$root" ] && [ -n "$res" ] || fail "runtime root and bundled resources are required"
while [ "$root" != / ] && [ "${root%/}" != "$root" ]; do root=${root%/}; done
case "$root" in /*/runtime) ;; *) fail "the runtime root must be an absolute dedicated folder named 'runtime'";; esac
case "$res" in /*) ;; *) fail "the resource directory must be absolute";; esac
[ "$(uname -s)/$(uname -m)" = Linux/x86_64 ] || fail "this script is for Linux x86_64"
[ -f "$res/runtime/install.py" ] && [ -f "$res/runtime/pins.json" ] || fail "bundled runtime resources are missing"
for directory in "$root" "$root/uv" "$root/downloads" "$root/python" "$root/venv" "$root/cache" "$root/logs"; do
    [ ! -L "$directory" ] || fail "runtime directories must not be symbolic links: $directory"
done

uv_url=${FAIRBEAM_BOOTSTRAP_UV_URL:-}
uv_sha=${FAIRBEAM_BOOTSTRAP_UV_SHA256:-}
uv_version=${FAIRBEAM_BOOTSTRAP_UV_VERSION:-}
py_ver=${FAIRBEAM_BOOTSTRAP_PYTHON:-}
case "$uv_url" in https://*.tar.gz) ;; *) fail "missing or invalid pinned Linux uv URL";; esac
case "$uv_url" in *[[:space:][:cntrl:]]*) fail "invalid pinned Linux uv URL";; esac
[ "${#uv_sha}" -eq 64 ] || fail "missing or invalid pinned Linux uv SHA-256"
case "$uv_sha" in *[!0-9a-f]*) fail "invalid pinned Linux uv SHA-256";; esac
printf '%s\n' "$uv_version" | LC_ALL=C grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$' || fail "invalid pinned uv version"
printf '%s\n' "$py_ver" | LC_ALL=C grep -Eq '^[0-9]+\.[0-9]+(\.[0-9]+)?$' || fail "invalid pinned Python version"
for tool in curl sha256sum tar mktemp find head cut sed; do
    command -v "$tool" >/dev/null 2>&1 || fail "required Linux bootstrap tool is missing: $tool"
done

# Inherited uv configuration must not redirect this managed install into another environment.
for name in $(env | sed -n 's/^\(UV_[A-Z0-9_]*\)=.*/\1/p'); do unset "$name"; done
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV LD_LIBRARY_PATH LD_PRELOAD
export UV_CACHE_DIR="$root/cache"
export UV_PYTHON_INSTALL_DIR="$root/python"
export UV_NO_CONFIG=1
mkdir -p "$root/uv" "$root/downloads" "$root/logs"
uv=$root/uv/uv
[ ! -L "$uv" ] || fail "the managed uv executable must not be a symbolic link"

cleanup() { if [ -n "$tmp" ]; then rm -rf -- "$tmp"; fi; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
if [ ! -x "$uv" ] || [ "$("$uv" --version 2>/dev/null | cut -d' ' -f2)" != "$uv_version" ]; then
    progress download-uv "Downloading the pinned Linux uv"
    tgz=$root/downloads/uv-$uv_version.tar.gz
    # Never let curl follow a pre-existing cache .part symlink. Download and unpack in one
    # exclusively created directory, then atomically replace the cache filename itself (-T).
    tmp=$(mktemp -d "$root/downloads/uv.XXXXXX")
    part=$tmp/archive.tar.gz
    curl -fsSL --retry 3 --proto '=https' --proto-redir '=https' -o "$part" -- "$uv_url" || fail "could not download pinned uv"
    got=$(sha256sum -- "$part" | cut -d' ' -f1)
    [ "$got" = "$uv_sha" ] || fail "uv SHA-256 mismatch"
    mv -fT -- "$part" "$tgz"
    mkdir "$tmp/unpacked"
    tar -xzf "$tgz" -C "$tmp/unpacked" --no-same-owner
    found=$(find "$tmp/unpacked" -type f -name uv | head -n 1)
    [ -n "$found" ] || fail "uv binary not found in the verified archive"
    mv -fT -- "$found" "$uv"
    chmod 755 "$uv"
    cleanup
    tmp=
fi
# Delay destructive repair until the bootstrap executable is verified and available.
if [ -n "$repair" ]; then rm -rf -- "$root/venv" "$root/python"; fi
progress install-python "CPython $py_ver"
"$uv" python install "$py_ver" --no-bin --quiet || fail "uv could not install CPython $py_ver"
if [ ! -x "$root/venv/bin/python" ]; then
    progress create-venv "Creating the managed Python environment"
    "$uv" venv "$root/venv" --python "$py_ver" --managed-python --quiet || fail "uv could not create the venv"
fi
unset FAIRBEAM_BOOTSTRAP_UV_URL FAIRBEAM_BOOTSTRAP_UV_SHA256 FAIRBEAM_BOOTSTRAP_UV_VERSION FAIRBEAM_BOOTSTRAP_PYTHON
set -- --runtime-root "$root" --resources "$res"
[ -z "$repair" ] || set -- "$@" --repair
[ -z "$archive" ] || set -- "$@" --openems-archive "$archive"
exec "$root/venv/bin/python" "$res/runtime/install.py" "$@"
