"""Exterior boundary shared by paired CPW and screened microstrip ports.

The mesh, finite-thickness conductors, launch profile and broadband modal bank
are supplied by the caller. The native backend checks each metric against the
assembled grid. All coordinates are native Yee-grid indices. This supports a
single lower-face launch and reports its complex one-port response.
"""
from contextlib import contextmanager
import ctypes
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys

import numpy as np


_SPECTRA = "exterior_port_v26_spectra"
_DIRECTIONS = {"x": 0, "y": 1, "z": 2}
_CORNER_METRIC = math.sqrt(0.5)
_FEATURE = "FAIRBEAM_EXPERIMENTAL_"
_ENABLED = (
    "VOLUME_SIBC", "VOLUME_IMPEDANCE", "CONFORMAL_CURL", "BOUNDARY_FLUX_TRACE",
    "PLANAR_NORMAL_TRACE_V17", "LOCAL_CURRENT_V20", "RING_LINE_GEOMETRY_V21",
    "IDEAL_PEC_CONSTRAINTS_V22", "CUT_DISPERSION_V24", "SIDE_NORMAL_AFFINE_V25",
    "ADE_VOLUME_AVERAGE_V28", "EXTERIOR_PORT_V1", "EXTERIOR_MUR_V2",
    "PORT_REACTION_OBSERVER_V26", "PAIRED_FEED",
)
_MODE_KEYS = ("frequency_hz", "u", "h", "power_current_ohm",
              "entry_direction", "entry_i", "entry_j", "entry_k")
_NATIVE_PREFIXES = (_FEATURE, "FAIRBEAM_EXTERIOR_", "FAIRBEAM_PORT_REACTION_",
                    "FAIRBEAM_PASSIVE_MODAL_", "FAIRBEAM_VOLUME_SIBC_")
_NATIVE_AUDITS = ("FAIRBEAM_CONFORMAL_METRICS_PATH", "FAIRBEAM_CONSTITUTIVE_OPERATOR_AUDIT_PATH",
                  "FAIRBEAM_CUT_DISPERSION_AUDIT_PATH")


@dataclass(frozen=True)
class ExteriorPortResult:
    frequency_hz: np.ndarray
    s11: np.ndarray
    reference_ohm: float
    stats: dict
    native_sha256: str


# Preserve the public CPW result type for existing callers.
PairedCPWResult = ExteriorPortResult


def _digest(path):
    with path.open("rb") as file:
        h = hashlib.sha256()
        for block in iter(lambda: file.read(2**20), b""):
            h.update(block)
    return h.hexdigest()


def _native_digest(expected, *, holes=False):
    if sys.platform != "win32":
        raise RuntimeError("The exterior port backend requires the patched Windows CUDA openEMS runtime")
    if not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise ValueError("native_sha256 must identify the patched openEMS.dll")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel.GetModuleHandleW
    handle.argtypes = (ctypes.c_wchar_p,)
    handle.restype = ctypes.c_void_p
    loaded = handle("openEMS.dll")
    path_name = kernel.GetModuleFileNameW
    path_name.argtypes = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar), ctypes.c_uint32)
    path_name.restype = ctypes.c_uint32
    buffer = ctypes.create_unicode_buffer(32768)
    count = path_name(loaded, buffer, len(buffer)) if loaded else 0
    if not 0 < count < len(buffer):
        raise RuntimeError("The loaded openEMS library could not be identified")
    path = Path(buffer.value)
    if _digest(path) != expected:
        raise RuntimeError("Loaded openEMS.dll differs from the declared exterior port runtime")
    binary = path.read_bytes()
    required = ("PAIRED_FEED", "ELECTRIC_CORNER_PLAN", "MAGNETIC_CORNER_PLAN", "EXTERIOR_MUR_V2",
                "PORT_REACTION_OBSERVER_V26")
    if any((_FEATURE + name).encode("ascii") not in binary for name in required):
        raise RuntimeError("The selected openEMS library lacks the paired CPW backend")
    if holes and b"Volume holes require exactly orthogonal finite rings" not in binary:
        raise RuntimeError("The USMP port requires the orthogonal-hole build of openEMS.dll")
    return expected


def _paired_rows(electric_plan, magnetic_plan, axis):
    def entries(file, header, factor):
        with file.open(encoding="ascii") as stream:
            if stream.readline().strip() != header:
                raise ValueError(f"Unexpected CPW plan header in {file.name}")
            rows = set()
            for line in stream:
                direction, i, j, k, scale, metric = line.split()
                coord = tuple(int(v) for v in (i, j, k))
                direction = int(direction)
                if direction not in {0, 1, 2} - {axis} or min(coord) < 0:
                    raise ValueError("CPW plans require nonnegative transverse Yee-grid coordinates")
                if not math.isclose(float(scale), factor, abs_tol=0, rel_tol=1e-12):
                    raise ValueError("Invalid CPW corner factor")
                if not math.isfinite(float(metric)) or float(metric) <= 0:
                    raise ValueError("Expected corner metrics must be finite and positive")
                key = (direction, *coord)
                if key in rows:
                    raise ValueError("Duplicate CPW corner coordinate")
                rows.add(key)
        return rows

    electric = entries(electric_plan, "direction i j k scale expected_C_F", _CORNER_METRIC)
    magnetic = entries(magnetic_plan, "direction i j k scale expected_L_H", 1 / _CORNER_METRIC)
    expected = {(3 - axis - d, i, j, k) for d, i, j, k in electric}
    if not electric or magnetic != expected:
        raise ValueError("Incomplete reciprocal electric and magnetic corner plans")
    return len(electric)


def _load_modes(file, axis):
    with np.load(file, allow_pickle=False) as bank:
        mode = {name: bank[name] for name in _MODE_KEYS}
    f = mode["frequency_hz"]
    z = mode["power_current_ohm"]
    if (f.ndim != 1 or not 1 <= f.size <= 401 or np.iscomplexobj(f) or not np.isfinite(f).all()
            or f[0] <= 0 or np.any(np.diff(f) <= 0)):
        raise ValueError("Supply 1–401 positive and strictly increasing exterior modal frequencies")
    if z.shape != f.shape or np.iscomplexobj(z) or not np.all(np.isfinite(z) & (z > 0)):
        raise ValueError("exterior modal impedances must be positive and real")
    columns = [np.asarray(mode[name]) for name in _MODE_KEYS[4:]]
    if any(c.ndim != 1 or c.size != columns[0].size or c.dtype.kind not in "iu" or np.any(c < 0)
           for c in columns):
        raise ValueError("Exterior mode entries must have equally sized integer coordinate vectors")
    keys = np.column_stack(columns)
    if (not len(keys) or not np.all(np.isin(keys[:, 0], list({0, 1, 2} - {axis})))
            or np.any(keys[:, 1 + axis]) or len(np.unique(keys, axis=0)) != len(keys)):
        raise ValueError("Exterior modes require unique transverse entries on the lower face")
    u, h = mode["u"], mode["h"]
    if any(v.shape != (f.size, len(keys)) or not np.isfinite(v).all() for v in (u, h)):
        raise ValueError("Exterior modes must give finite electric and magnetic weights for every entry")
    if np.any(np.real(np.einsum("fi,fi->f", u, h.conj())) <= 0):
        raise ValueError("Exterior modes must carry positive forward power")
    return f, z, keys, u, h


@contextmanager
def _port_environment(values):
    keys = set(values) | {k for k in os.environ if k.startswith(_NATIVE_PREFIXES) or k in _NATIVE_AUDITS}
    previous = {k: os.environ.get(k) for k in keys}
    try:
        for key in keys - values.keys():
            os.environ.pop(key, None)
        os.environ.update(values)
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def _check_setup(log, stats, rows, axis, entries, points, timestep, steps=None):
    expected = (
        rf"(?m)^EXPERIMENTAL_ELECTRIC_CORNER: scaled electric edges={rows}\s*$",
        rf"(?m)^EXPERIMENTAL_MAGNETIC_CORNER: scaled magnetic faces={rows}\s*$",
    ) if rows is not None else (
        r"(?m)^EXPERIMENTAL_VOLUME_IMPEDANCE_V16:",
        r"(?m)^ADE_VOLUME_AVERAGE_V28:",
    )
    if rows is None and ("EXPERIMENTAL_ELECTRIC_CORNER:" in log or "EXPERIMENTAL_MAGNETIC_CORNER:" in log):
        raise RuntimeError("A microstrip aperture cannot use CPW corner metrics")
    expected += (
        rf"(?m)^EXPERIMENTAL_EXTERIOR_PORT_V1:[^\n]*axis={axis}; edges={entries};",
        rf"(?m)^PORT_REACTION_OBSERVER_V26:[^\n]*frequencies={points};",
        r"(?m)^EXPERIMENTAL_EXTERIOR_MUR_V2:",
        r"(?m)^Create FDTD engine \(GPU, backend: CUDA",
        r"(?m)^Engine_GPU: all extensions run on the device",
    )
    if steps is not None:
        expected += (r"(?m)^EXTERIOR_PORT_V1_CUDA:", r"(?m)^EXTERIOR_MUR_V2_CUDA:")
    if stats.get("engine") != "gpu" or any(re.search(pattern, log) is None for pattern in expected):
        kind = "CPW" if rows is not None else "microstrip"
        raise RuntimeError(f"The native solver did not assemble the declared CUDA {kind} port")
    if stats.get("timesteps") not in ((steps,) if steps is not None else (None, 0)):
        raise RuntimeError("The native port step count differs from the declared horizon")
    if not math.isclose(stats.get("timestep_s", 0), timestep, rel_tol=1e-12):
        raise RuntimeError("The native port clock differs from the declared timestep")
    bound = re.search(r"gershgorin_dt2_bound=([0-9.eE+-]+)", log)
    if not bound or not 0 < float(bound[1]) <= 1.8**2:
        raise RuntimeError("The conformal curl stability bound requires a smaller timestep")


def _response(raw, mode, reference, timestep, steps, *, prefix=False):
    f, z, keys, u, h = mode
    stem = f"exterior_port_v26_prefix_{steps}_spectra" if prefix else _SPECTRA
    meta = json.loads((raw / (stem + "_metadata.json")).read_text(encoding="utf-8"))
    required = {"schema_version": "1.0.0", "read_only": True, "complete_declared_horizon": not prefix,
                "steps": steps, "timestep_s": timestep, "voltage_clock": "(n+1)dt",
                "current_clock": "(n+1/2)dt", "current_sign": "positive into computational domain",
                "boundary_operator": "projected-mur-v2"}
    if any(meta.get(k) != val for k, val in required.items()):
        raise RuntimeError("The port spectrum has an unexpected clock, sign or run horizon")
    file = raw / (stem + ".csv")
    reflection = np.empty(f.size, complex)
    incident = np.empty(f.size, complex)
    with file.open(encoding="ascii") as source:
        if source.readline().strip() != "frequency_hz,direction,i,j,k,voltage_re,voltage_im,current_re,current_im":
            raise ValueError("Unexpected port spectrum columns")
        # Read one frequency at a time. A fine mesh can produce a gigabyte-scale CSV.
        for index, frequency in enumerate(f):
            block = np.loadtxt(source, delimiter=",", max_rows=len(keys), ndmin=2)
            if (block.shape != (len(keys), 9) or not np.isfinite(block).all()
                    or not np.all(block[:, 0] == frequency) or not np.array_equal(block[:, 1:5], keys)):
                raise ValueError("Port spectrum and modal bank have different grids or entry ordering")
            # Lorentz reaction is bilinear. The CSV already carries the two staggered clocks.
            v = np.dot(block[:, 5] + 1j * block[:, 6], h[index])
            i = np.dot(block[:, 7] + 1j * block[:, 8], u[index])
            incident[index] = v + i
            total = z[index] * v + reference * i
            if abs(total) <= 64 * np.finfo(float).eps * (abs(z[index] * v) + abs(reference * i)):
                raise ValueError("Incident response at the requested reference impedance is unresolved")
            reflection[index] = (z[index] * v - reference * i) / total
        if any(line.strip() for line in source):
            raise ValueError("Unexpected extra samples in the port spectrum")
    if not np.isfinite(incident).all() or np.max(abs(incident)) == 0 or np.min(abs(incident)) <= 1e-6 * np.max(abs(incident)):
        raise ValueError("Incident port mode is unresolved on the specified frequency grid")
    if not np.isfinite(reflection).all() or np.max(abs(reflection)) > 1.001:
        raise ValueError("The port response failed its one-port passivity check")
    return reflection


def run_paired_cpw(sim, output, *, axis, profile, electric_plan, magnetic_plan, mode_bank,
                   timestep_s, steps, native_sha256, reference_ohm=50.0, threads=0,
                   echo=True, setup_only=False):
    """Solve one explicitly configured CPW boundary port on a fixed mesh.

    Supply an independent mode bank and matched metric plans for this mesh.
    Use a fresh Simulation and output directory for every call. The native
    setup rejects unstable timesteps before advancing any fields. With
    setup_only=True this returns the setup statistics. A full field run
    returns PairedCPWResult and records the complex response in the output.
    """
    return _run_exterior(sim, output, axis=axis, profile=profile, mode_bank=mode_bank,
                         plans=(electric_plan, magnetic_plan), timestep_s=timestep_s,
                         steps=steps, native_sha256=native_sha256, reference_ohm=reference_ohm,
                         threads=threads, echo=echo, setup_only=setup_only)


def _run_exterior(sim, output, *, axis, profile, plans, mode_bank, timestep_s, steps,
                  native_sha256, reference_ohm, threads, echo, setup_only, prefixes=()):
    from .simulation import _capture_output, _NATIVE_RUN_LOCK

    if axis not in _DIRECTIONS or sim.ports or sim.nf2ff is not None:
        raise ValueError("An exterior port requires one lower Cartesian launch face and no other port or NF2FF")
    if not math.isfinite(timestep_s) or timestep_s <= 0:
        raise ValueError("timestep_s must be positive and finite")
    if type(steps) is not int or not 1 <= steps <= 10_000_000:
        raise ValueError("steps must be an integer between 1 and 10,000,000")
    if not math.isfinite(reference_ohm) or reference_ohm <= 0:
        raise ValueError("reference_ohm must be positive and finite")
    normal = _DIRECTIONS[axis]
    if sim.boundaries[2 * normal] != -1:
        raise ValueError("Set the declared lower boundary to integer -1 for the native exterior port")
    paired = plans is not None
    inputs = (profile, *plans, mode_bank) if paired else (profile, mode_bank)
    paths = [Path(p).resolve(strict=True) for p in inputs]
    if any(not p.is_file() for p in paths):
        raise ValueError("Supply regular files for the exterior port inputs")
    rows = _paired_rows(*paths[1:3], normal) if paired else None
    mode = _load_modes(paths[-1], normal)
    f = mode[0]
    if f.size * len(mode[2]) > 16_000_000:
        raise ValueError("Native port observer limit is 16,000,000 frequency-edge pairs")
    if f[-1] * timestep_s >= .5 or not (sim.f_min <= f[0] <= f[-1] <= sim.f_max):
        raise ValueError("Port mode frequencies must be inside the design band and below Nyquist")
    digest = _native_digest(native_sha256, holes=not paired)
    input_hashes = {str(path): _digest(path) for path in paths}

    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    frequencies = output / "frequencies.csv"
    np.savetxt(frequencies, f, comments="", header="frequency_hz", fmt="%.17g")
    values = {_FEATURE + name: "1" for name in _ENABLED if paired or name != "PAIRED_FEED"}
    values.update(FAIRBEAM_CONFORMAL_FACE_FLOOR="0.001", FAIRBEAM_EXTERIOR_PORT_AXIS=str(normal),
                  FAIRBEAM_EXTERIOR_PORT_ADMIT_ADE="1", FAIRBEAM_EXTERIOR_PORT_FILE=str(paths[0]),
                  FAIRBEAM_EXTERIOR_PORT_TRACE_STEPS=str(steps),
                  FAIRBEAM_PORT_REACTION_FREQUENCIES_V26=str(frequencies),
                  FAIRBEAM_PORT_REACTION_PREFIX_STEPS_V26=",".join(map(str, prefixes)))
    if paired:
        values.update(FAIRBEAM_EXPERIMENTAL_ELECTRIC_CORNER_PLAN=str(paths[1]),
                      FAIRBEAM_EXPERIMENTAL_MAGNETIC_CORNER_PLAN=str(paths[2]))

    def execute(folder):
        log = []
        try:
            with _capture_output(echo) as log:
                stats = sim.run(str(output / folder), threads=threads, echo=True, engine="gpu",
                                exact=False, setup_only=setup_only)
        finally:
            text = b"".join(log).decode("utf-8", errors="replace")
            (output / (folder + ".log")).write_text(text, encoding="utf-8")
        horizon = None if setup_only else steps
        _check_setup(text, stats, rows, normal, len(mode[2]), len(f), timestep_s, horizon)
        entry_file = output / folder / "exterior_port_v26_entries.csv"
        entries = np.loadtxt(entry_file, delimiter=",", skiprows=1, usecols=(0, 1, 2, 3), ndmin=2)
        if not np.array_equal(entries, mode[2]):
            raise ValueError("Native exterior aperture differs from the modal bank")
        if not paired:
            from .usmp import _check_aperture
            _check_aperture(entry_file, mode, text, timestep_s)
        return stats

    # openEMS changes the process working directory and reads the port
    # configuration during native setup. Each native Run assembles its own operator.
    with _NATIVE_RUN_LOCK, _port_environment(values):
        if getattr(sim, "_exterior_port_used", False) or sim.sim_path is not None:
            raise RuntimeError("Build a fresh Simulation for each exterior port run or setup")
        sim._exterior_port_used = True
        # The verified field run is explicit and fixed-horizon.
        sim.fdtd.SetTimeStep(timestep_s)
        sim.fdtd.SetNumberOfTimeSteps(steps)
        sim.fdtd.SetEndCriteria(0.)
        sim.max_timesteps = steps
        sim.end_criteria_db = -math.inf
        stats = execute("setup" if setup_only else "raw")
        if any(_digest(path) != input_hashes[str(path)] for path in paths):
            raise RuntimeError("An exterior port input changed during the run")
        if setup_only:
            return stats
    # _check_setup verified the rounded text log. The spectrum records the exact clock.
    s11 = _response(output / "raw", mode, reference_ohm, timestep_s, steps)
    np.savetxt(output / "s11.csv", np.column_stack((f, s11.real, s11.imag)), delimiter=",",
               comments="", header="frequency_hz,s11_re,s11_im", fmt="%.17g")
    record = dict(axis=axis, reference_ohm=reference_ohm, steps=steps, timestep_s=timestep_s,
                  native_sha256=digest, input_sha256=input_hashes,
                  spectrum_sha256=_digest(output / "s11.csv"), stats=stats)
    receipt = "paired-cpw.json" if paired else "usmp.json"
    if not paired:
        record["prefix_steps"] = list(prefixes)
    (output / receipt).write_text(json.dumps(record, indent=2, allow_nan=False), encoding="utf-8")
    return ExteriorPortResult(f, s11, reference_ohm, stats, digest)
