#!/usr/bin/env python3
"""analyze_s11.py - reflection metrics from Fairbeam results (result-report skill).

Adapted from cst-paper-sim-skills by Neil2DP (MIT); see agent-skills/NOTICE.md.

Input: one or more Fairbeam result bundles (``*.json``, ``fairbeam.project/1``), Touchstone files
(``.sNp`` and ``.ts``; v2 and Y/Z data use the Fairbeam Python runtime), or a
Fairbeam study file (``fairbeam.study/1``: its member bundles are analyzed).

Output (JSON, stdout or --json-out): per file and per reflection port: minimum |S11|, resonances
(prominent |S11| minima) with Zin and VSWR, the matched bands below the threshold (default -10 dB)
with interpolated edges, plus run, mesh, solver and far-field facts from a bundle. The source file determines whether the data are simulated, measured or synthetic.

    python3 analyze_s11.py result.json [more.json | file.s1p ...] [--json-out m.json]
            [--threshold-db -10] [--min-depth-db -6] [--min-prominence-db 3] [--port 1] [--text]

Only numpy is needed. No network access. Other scripts of this skill import this file.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys

import numpy as np

NOTE = "Source files determine whether curves are simulated, measured or synthetic."
C0 = 299792458.0


# ----------------------------------------------------------------------------- loading

class Curve:
    """One reflection curve: frequency (Hz), complex S_kk, optional complex Zin, reference (ohm)."""

    def __init__(self, source, label, port, f_hz, s, zin=None, z_ref=None, meta=None, extra=None):
        self.source, self.label, self.port = source, label, port
        self.f = np.asarray(f_hz, dtype=float)
        self.s = np.asarray(s, dtype=complex)
        self.zin = None if zin is None else np.asarray(zin, dtype=complex)
        self.z_ref = z_ref
        self.meta = meta or {}
        self.extra = extra or {}  # e.g. coupling summary for multiport

    @property
    def db(self):
        return 20.0 * np.log10(np.maximum(np.abs(self.s), 1e-12))


def _param_values(bundle):
    model = bundle.get("model") if isinstance(bundle.get("model"), dict) else {}
    out = {}
    for p in model.get("params") or []:
        if isinstance(p, dict) and "key" in p:
            out[p["key"]] = p.get("value", p.get("default"))
    return out


def _bundle_meta(b):
    run = b.get("run") or {}
    solver = b.get("solver") or {}
    mesh = b.get("mesh") or {}
    model = b.get("model") if isinstance(b.get("model"), dict) else {"id": b.get("model")}
    reference = b.get("reference") if isinstance(b.get("reference"), dict) else {}
    meta = {
        "source_kind": f"Imported {reference.get('source', 'reference')} data" if reference else "Fairbeam result bundle",
        "name": b.get("name"),
        "model_id": model.get("id"),
        "created": b.get("created"),
        "params": _param_values(b),
        "run": {k: run.get(k) for k in ("converged", "hit_timestep_limit", "timesteps", "final_energy_db",
                                        "final_energy_bound_db", "engine", "solver_time_s", "wall_time_s",
                                        "wall_time_total_s") if run.get(k) is not None},
        "solver": {k: solver.get(k) for k in ("end_criteria_db", "max_timesteps", "boundaries") if solver.get(k) is not None},
        "mesh": {k: mesh.get(k) for k in ("cells", "total_cells", "min_cell", "max_cell") if mesh.get(k) is not None},
    }
    ff = []
    for x in (b.get("results") or {}).get("farfield") or []:
        if isinstance(x, dict) and "f" in x:
            item = {"f_ghz": round(x["f"] / 1e9, 9)}
            for k in ("dmax_dbi", "gain_dbi", "realized_gain_dbi", "rad_efficiency", "port"):
                v = x.get(k)
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    item[k] = round(float(v), 4)
            if x.get("qa_warnings"):
                item["qa_warnings"] = x["qa_warnings"]
            ff.append(item)
    if ff:
        meta["far_field"] = ff
    return meta


def _real_reference(v):
    """A finite positive real reference in ohm, else None."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    v = float(v)
    return v if np.isfinite(v) and v > 0 else None


def _matrix_references(b, phys, scalar, n_freq):
    """Per-frequency real references of one assembled-matrix port, or None when unknown or ambiguous.
    Mirrors Fairbeam's Touchstone export: the port's ``z_ref_f`` when present (its scalar summary must
    agree with the matrix reference), otherwise the matrix scalar; waveguide ports need ``z_ref_f``."""
    z = _real_reference(scalar)
    pr = ((b.get("results") or {}).get("ports") or {})
    pr = pr.get(phys) if isinstance(pr, dict) else None
    pr = pr if isinstance(pr, dict) else {}
    if "z_ref_f" in pr:
        refs = pr["z_ref_f"]
        if z is None or _real_reference(pr.get("z_ref")) != z or not isinstance(refs, list) or len(refs) != n_freq:
            return None
        refs = [_real_reference(v) for v in refs]
        return None if any(v is None for v in refs) else np.asarray(refs, dtype=float)
    if any(str(p.get("number")) == phys and p.get("type") == "waveguide"
           for p in b.get("ports") or [] if isinstance(p, dict)):
        return None
    return None if z is None else np.full(n_freq, z)


def _zin_from_reflection(s, z_ref):
    """Input impedance seen through reflection ``s`` normalized to the real reference(s) ``z_ref``."""
    zin = np.full(s.shape, complex(np.nan, np.nan))
    np.divide(z_ref * (1 + s), 1 - s, out=zin, where=s != 1)
    return zin


def load_bundle(path, data=None):
    """Curves of a Fairbeam result bundle. Multiport bundles with ``results.sparams`` use the matrix
    diagonal (as Fairbeam's plots and exports do) and add a coupling summary."""
    b = data if data is not None else _read_json(path)
    r = b.get("results")
    if not isinstance(r, dict) or not r.get("frequency"):
        raise ValueError(f"{path}: no results (was the model simulated?)")
    f = np.asarray(r["frequency"], dtype=float)
    meta = _bundle_meta(b)
    reference = b.get("reference")
    phase_known = not isinstance(reference, dict) or reference.get("phaseKnown") is not False
    ports = r.get("ports") or {}
    if isinstance(ports, list):
        ports = {str(i + 1): p for i, p in enumerate(ports)}
    curves = []
    sp = r.get("sparams") or {}
    smat = sp.get("s") or {}
    numbers = sp.get("port_numbers") or sp.get("ports") or []
    if smat and len(numbers) > 1:
        n = len(numbers)
        for k in range(1, n + 1):
            e = smat.get(f"{k},{k}")
            if not e:
                continue
            phys = str(numbers[k - 1])
            z_ref = (sp.get("z_ref") or [None] * n)[k - 1]
            s = np.asarray(e["re"]) + 1j * np.asarray(e["im"])
            # Sii of the assembled matrix belongs to the matrix references, not to the raw drive's
            # zin_re/zin_im; derive Zin from the same diagonal (as Fairbeam's study summary does).
            refs = _matrix_references(b, phys, z_ref, len(f)) if phase_known else None
            zin = _zin_from_reflection(s, refs) if refs is not None else None
            coupling = []
            for i in range(1, n + 1):
                if i == k or f"{i},{k}" not in smat:
                    continue
                q = smat[f"{i},{k}"]
                db = 20 * np.log10(np.maximum(np.hypot(q["re"], q["im"]), 1e-12))
                j = int(np.argmax(db))
                coupling.append({"to_port": str(numbers[i - 1]), "max_db": round(float(db[j]), 2),
                                 "f_max_ghz": round(f[j] / 1e9, 9)})
            curves.append(Curve(path, meta.get("name") or os.path.basename(path), phys, f, s, zin, z_ref, meta,
                                {"coupling_from_this_port": coupling} if coupling else {}))
        if curves:
            qa = sp.get("qa") or {}
            for c in curves:
                c.extra["sparams_qa"] = {k: qa.get(k) for k in ("reciprocity_max", "passive", "passivity_max") if k in qa}
                c.extra["sparams_complete"] = sp.get("complete")
            return curves
    for key, p in ports.items():
        if not isinstance(p, dict) or "s11_re" not in p:
            continue
        s = np.asarray(p["s11_re"]) + 1j * np.asarray(p["s11_im"])
        zin = (np.asarray(p["zin_re"]) + 1j * np.asarray(p["zin_im"])) if phase_known and "zin_re" in p else None
        curves.append(Curve(path, meta.get("name") or os.path.basename(path), str(key), f, s, zin, p.get("z_ref"), meta))
    if not curves:
        raise ValueError(f"{path}: the bundle has no port reflection data")
    return curves


_UNITS = {"HZ": 1.0, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9, "THZ": 1e12}


def _touchstone_reader():
    """Use Fairbeam's parser from the current checkout or the installed runtime."""
    from pathlib import Path

    script = Path(__file__).resolve()
    checkout = None
    if script.parts[-5:-1] == ("agent-skills", "skills", "result-report", "scripts"):
        source = script.parents[4] / "python"
        if (source / "fairbeam" / "touchstone.py").is_file():
            checkout = str(source)
            sys.path.insert(0, checkout)
    try:
        from fairbeam.touchstone import parse_touchstone
    except ImportError as exc:
        # Fairbeam's package initializer also imports its optional native solver.
        # The standalone v1 report only needs NumPy.
        if (exc.name in {"fairbeam", "fairbeam.touchstone"}
                or (exc.name or "").partition(".")[0] in {"CSXCAD", "openEMS"}):
            return None
        raise
    finally:
        if checkout is not None:
            sys.path.remove(checkout)
    return parse_touchstone


def _standalone_snp(text, path):
    """Read full v1 S matrices when the standalone skill has only NumPy."""
    suffix = re.search(r"\.s([1-9]\d*)p$", str(path), re.I)
    if not suffix:
        raise ValueError(f"{path}: Touchstone .ts files require the Fairbeam Python runtime")
    n = int(suffix.group(1))
    width = 1 + 2 * n * n
    unit, fmt, z0 = "GHZ", "MA", 50.0
    option_seen = False
    rows, values, noise = [], [], []
    for raw in text.splitlines():
        line = raw.partition("!")[0].strip()
        if not line:
            continue
        if line.startswith("["):
            raise ValueError(f"{path}: Touchstone v2 keywords require the Fairbeam Python runtime")
        if line.startswith("#"):
            if option_seen:
                continue
            option_seen = True
            fields = iter(line[1:].upper().split())
            for key in fields:
                if key in _UNITS:
                    unit = key
                elif key in {"RI", "MA", "DB"}:
                    fmt = key
                elif key == "R":
                    z0 = float(next(fields, "nan"))
                elif key != "S":
                    raise ValueError(f"{path}: unsupported standalone Touchstone option {key}; "
                                     "use the Fairbeam Python runtime for other network parameters")
            if not math.isfinite(z0) or z0 <= 0:
                raise ValueError(f"{path}: invalid Touchstone reference impedance")
            continue
        samples = [float(t.replace("D", "E").replace("d", "e")) for t in line.split()]
        if noise or (n == 2 and not values and rows and samples[0] <= rows[-1][0]):
            if len(samples) != 5 or not np.isfinite(samples).all():
                raise ValueError(f"{path}: invalid v1 noise record or non-increasing frequency")
            noise.append(samples)
            continue
        values.extend(samples)
        while len(values) >= width:
            rows.append(values[:width])
            del values[:width]
    if not rows or values:
        raise ValueError(f"{path}: incomplete Touchstone network data for {n} port(s)")
    table = np.asarray(rows)
    f = table[:, 0] * _UNITS[unit]
    a, b = table[:, 1::2], table[:, 2::2]
    if fmt == "RI":
        pairs = a + 1j * b
    else:
        magnitude = a if fmt == "MA" else 10.0 ** (a / 20.0)
        pairs = magnitude * np.exp(1j * np.deg2rad(b))
    matrix = pairs.reshape(-1, n, n)
    if n == 2:
        matrix = matrix.transpose(0, 2, 1)
    warnings = [] if option_seen else ["No option line: assumed # GHz S MA R 50"]
    if noise:
        warnings.append(f"Noise parameters ignored ({len(noise)} frequencies)")
    return f, matrix, z0, warnings


def load_touchstone(path):
    """Load reflection and coupling curves using the parsed S-matrix reference."""
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        text = fh.read()
    reader = _touchstone_reader()
    if reader is None:
        f, S, z0, warnings = _standalone_snp(text, path)
    else:
        parsed = reader(text, str(path))
        f, S, z0, warnings = parsed.f, parsed.s, parsed.z0, parsed.warnings
    if not np.isfinite(f).all() or np.any(f < 0) or np.any(np.diff(f) <= 0):
        raise ValueError(f"{path}: Touchstone frequencies must be finite, nonnegative and strictly increasing")
    if not np.isfinite(S).all():
        raise ValueError(f"{path}: nonfinite Touchstone network data")
    n = S.shape[1]
    header = [line.strip()[1:].strip() for line in text.splitlines() if line.strip().startswith("!")]
    meta = {"name": os.path.basename(path), "source_kind": "Touchstone",
            "touchstone_header": header[:6], "z0_ohm": z0, "touchstone_warnings": warnings}
    curves = []
    for p in range(n):
        s = S[:, p, p]
        zin = np.full_like(s, complex(np.nan, np.nan))
        np.divide(z0 * (1 + s), 1 - s, out=zin, where=s != 1)
        extra = {}
        if n > 1:
            coupling = []
            for i in range(n):
                if i == p:
                    continue
                db = 20 * np.log10(np.maximum(np.abs(S[:, i, p]), 1e-12))
                j = int(np.argmax(db))
                coupling.append({"to_port": str(i + 1), "max_db": round(float(db[j]), 2), "f_max_ghz": round(f[j] / 1e9, 9)})
            extra["coupling_from_this_port"] = coupling
        curves.append(Curve(path, os.path.basename(path), str(p + 1), f, s, zin, z0, meta, extra))
    return curves


def _read_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def study_members(path, data=None):
    """Member bundle paths of a ``fairbeam.study/1`` file, with their parameter labels."""
    d = data if data is not None else _read_json(path)
    base = os.path.dirname(os.path.abspath(path))
    out = []
    for m in d.get("members") or []:
        rel = m.get("file") or m.get("result")
        if not rel:
            continue
        for cand in (os.path.join(os.path.dirname(base), rel), os.path.join(base, rel), rel):
            if os.path.exists(cand):
                out.append((cand, m.get("params") or {}))
                break
        else:
            print(f"warning: study member not found: {rel}", file=sys.stderr)
    return out


def load_any(path):
    """Curves from a bundle, a Touchstone file or every member of a study file."""
    if re.search(r"\.(?:s\d+p|ts)$", os.fspath(path), re.IGNORECASE):
        return load_touchstone(path)
    d = _read_json(path)
    if isinstance(d, dict) and str(d.get("schema", "")).startswith("fairbeam.study"):
        curves = []
        for member, params in study_members(path, d):
            for c in load_bundle(member):
                c.meta.setdefault("study_params", params)
                curves.append(c)
        return curves
    return load_bundle(path, d)


# ----------------------------------------------------------------------------- analysis

def _interp_cross(f0, d0, f1, d1, thr):
    if d1 == d0:
        return f0
    return f0 + (thr - d0) * (f1 - f0) / (d1 - d0)


def matched_bands(f, db, thr=-10.0):
    below = db < thr
    bands = []
    i, n = 0, len(f)
    while i < n:
        if not below[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and below[j + 1]:
            j += 1
        lo = f[i] if i == 0 else _interp_cross(f[i - 1], db[i - 1], f[i], db[i], thr)
        hi = f[j] if j == n - 1 else _interp_cross(f[j], db[j], f[j + 1], db[j + 1], thr)
        k = i + int(np.argmin(db[i:j + 1]))
        mid = 0.5 * (lo + hi)
        bands.append({
            "f_lo_ghz": round(lo / 1e9, 6), "f_hi_ghz": round(hi / 1e9, 6),
            "f_lo_sample_ghz": round(f[i] / 1e9, 9), "f_hi_sample_ghz": round(f[j] / 1e9, 9),
            "f_mid_ghz": round(mid / 1e9, 6), "f_best_ghz": round(f[k] / 1e9, 9),
            "s11_min_db": round(float(db[k]), 2),
            "bandwidth_mhz": round((hi - lo) / 1e6, 3),
            "fractional_bw_pct": round(100.0 * (hi - lo) / mid, 2),
            "touches_band_edge": bool(i == 0 or j == n - 1),
        })
        i = j + 1
    return bands


def resonances(f, db, min_depth_db=-6.0, min_prominence_db=3.0):
    """Prominent local minima of |S11| in dB: depth below min_depth_db and at least
    min_prominence_db below the higher ground on both sides (topographic prominence)."""
    n = len(db)
    idx = []
    i = 1
    while i < n - 1:
        if db[i] < db[i - 1]:
            j = i
            while j + 1 < n and db[j + 1] == db[i]:
                j += 1
            if j + 1 < n and db[j + 1] > db[i]:
                idx.append((i + j) // 2)
            i = j + 1
        else:
            i += 1
    # global minimum at an end of the band is also reported (flagged)
    edge = []
    if n > 1 and db[0] < db[1]:
        edge.append(0)
    if n > 1 and db[-1] < db[-2]:
        edge.append(n - 1)
    out = []
    for k in sorted(set(idx + edge)):
        if db[k] > min_depth_db:
            continue
        left = k
        lmax = db[k]
        while left > 0 and db[left - 1] >= db[k]:
            left -= 1
            lmax = max(lmax, db[left])
        right = k
        rmax = db[k]
        while right < n - 1 and db[right + 1] >= db[k]:
            right += 1
            rmax = max(rmax, db[right])
        # interior minimum: the lower of the two walls; a minimum at an end has only one wall
        prom = min(lmax, rmax) - db[k] if k not in (0, n - 1) else max(lmax, rmax) - db[k]
        if prom >= min_prominence_db:
            out.append((k, float(prom)))
    return out


def _vswr(mag):
    return None if mag >= 1 else round((1 + mag) / (1 - mag), 3)


def analyze_curve(c, thr=-10.0, min_depth_db=-6.0, min_prominence_db=3.0):
    db = c.db
    f = c.f
    k = int(np.argmin(db))
    res = []
    for i, prom in resonances(f, db, min_depth_db, min_prominence_db):
        item = {"f_ghz": round(f[i] / 1e9, 9), "s11_db": round(float(db[i]), 2),
                "prominence_db": round(prom, 2), "vswr": _vswr(abs(c.s[i])),
                "at_band_edge": bool(i in (0, len(f) - 1))}
        if c.zin is not None and np.isfinite(c.zin[i]):
            item["zin_ohm"] = [round(float(c.zin[i].real), 2), round(float(c.zin[i].imag), 2)]
        res.append(item)
    out = {
        "source": c.source, "source_kind": c.meta.get("source_kind"), "label": c.label, "port": c.port,
        "z_ref_ohm": c.z_ref if not isinstance(c.z_ref, float) else round(c.z_ref, 4),
        "n_points": int(len(f)),
        "band_ghz": [round(f[0] / 1e9, 9), round(f[-1] / 1e9, 9)],
        "min_s11": {"f_ghz": round(f[k] / 1e9, 9), "s11_db": round(float(db[k]), 2), "vswr": _vswr(abs(c.s[k])),
                    "at_band_edge": bool(k in (0, len(f) - 1))},
        "resonances": res,
        "threshold_db": thr,
        "matched_bands": matched_bands(f, db, thr),
        "fraction_below_threshold_pct": round(100.0 * float(np.mean(db < thr)), 1),
    }
    if c.zin is not None and np.isfinite(c.zin[k]):
        out["min_s11"]["zin_ohm"] = [round(float(c.zin[k].real), 2), round(float(c.zin[k].imag), 2)]
    out.update(c.extra)
    return out


def analyze_paths(paths, thr=-10.0, min_depth_db=-6.0, min_prominence_db=3.0, port=None):
    files = []
    for p in paths:
        curves = load_any(p)
        groups = {}
        for c in curves:
            if port is not None and c.port != str(port):
                continue
            groups.setdefault(c.source, []).append(c)
        for src, cs in groups.items():
            meta = dict(cs[0].meta)
            files.append({"file": src, **meta,
                          "ports": [analyze_curve(c, thr, min_depth_db, min_prominence_db) for c in cs]})
    return {"note": NOTE, "threshold_db": thr, "files": files}


def text_table(report):
    band_label = f"{report['threshold_db']:g} dB bands (GHz)"
    lines = [f"{'file':42s} {'port':>4s} {'min reflection':>16s} {band_label:30s} resonances (GHz/dB)"]
    for fe in report["files"]:
        for p in fe["ports"]:
            m = p["min_s11"]
            bands = ", ".join(f"{b['f_lo_ghz']:.4g}-{b['f_hi_ghz']:.4g}{'*' if b['touches_band_edge'] else ''}"
                              for b in p["matched_bands"]) or "none"
            rs = "  ".join(f"{r['f_ghz']:.5g}/{r['s11_db']:.1f}" for r in p["resonances"]) or "none"
            lines.append(f"{os.path.basename(fe['file'])[:42]:42s} {p['port']:>4s} "
                         f"{m['s11_db']:7.2f} dB@{m['f_ghz']:<7.5g} {bands[:30]:30s} {rs}")
    lines.append("* band touches the supplied frequency range; its true edge lies outside. " + NOTE)
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+", help="Fairbeam bundle JSON, study JSON or Touchstone .sNp files")
    ap.add_argument("--json-out", help="write the metrics JSON here (default: stdout)")
    ap.add_argument("--threshold-db", type=float, default=-10.0, help="matched-band threshold (default -10)")
    ap.add_argument("--min-depth-db", type=float, default=-6.0, help="a resonance must dip below this (default -6)")
    ap.add_argument("--min-prominence-db", type=float, default=3.0, help="and stand out by this much (default 3)")
    ap.add_argument("--port", help="only this port number")
    ap.add_argument("--text", action="store_true", help="also print a short table to stderr")
    a = ap.parse_args(argv)
    report = analyze_paths(a.inputs, a.threshold_db, a.min_depth_db, a.min_prominence_db, a.port)
    text = json.dumps(report, indent=1, ensure_ascii=False)
    if a.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(a.json_out)), exist_ok=True)
        with open(a.json_out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"wrote {a.json_out}", file=sys.stderr)
    else:
        print(text)
    if a.text:
        print(text_table(report), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
