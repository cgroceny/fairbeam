#!/usr/bin/env python3
"""analyze_s11.py - reflection metrics from Fairbeam results (result-report skill).

Adapted from cst-paper-sim-skills by Neil2DP (MIT); see agent-skills/NOTICE.md.

Input: one or more Fairbeam result bundles (``*.json``, ``fairbeam.project/1``), Touchstone files
(``.s1p`` ... ``.sNp`` as written by ``export_touchstone`` or any v1/v2 file with S data), or a
Fairbeam study file (``fairbeam.study/1``: its member bundles are analyzed).

Output (JSON, stdout or --json-out): per file and per reflection port: minimum |S11|, resonances
(prominent |S11| minima) with Zin and VSWR, the matched bands below the threshold (default -10 dB)
with interpolated edges, plus run, mesh, solver and far-field facts from a bundle. The numbers are
openEMS (FDTD) simulations, not measurements.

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

NOTE = "Simulated with openEMS (FDTD) in Fairbeam; not a measurement."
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
    meta = {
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


def load_bundle(path, data=None):
    """Curves of a Fairbeam result bundle. Multiport bundles with ``results.sparams`` use the matrix
    diagonal (as Fairbeam's plots and exports do) and add a coupling summary."""
    b = data if data is not None else _read_json(path)
    r = b.get("results")
    if not isinstance(r, dict) or not r.get("frequency"):
        raise ValueError(f"{path}: no results (was the model simulated?)")
    f = np.asarray(r["frequency"], dtype=float)
    meta = _bundle_meta(b)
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
            p = ports.get(phys) or {}
            zin = (np.asarray(p["zin_re"]) + 1j * np.asarray(p["zin_im"])) if "zin_re" in p else None
            z_ref = (sp.get("z_ref") or [None] * n)[k - 1]
            s = np.asarray(e["re"]) + 1j * np.asarray(e["im"])
            if zin is None and isinstance(z_ref, (int, float)):
                zin = z_ref * (1 + s) / (1 - s)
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
        zin = (np.asarray(p["zin_re"]) + 1j * np.asarray(p["zin_im"])) if "zin_re" in p else None
        curves.append(Curve(path, meta.get("name") or os.path.basename(path), str(key), f, s, zin, p.get("z_ref"), meta))
    if not curves:
        raise ValueError(f"{path}: the bundle has no port reflection data")
    return curves


_UNITS = {"HZ": 1.0, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9, "THZ": 1e12}


def load_touchstone(path):
    """Touchstone v1/v2 S data (RI, MA or DB; any unit). Returns one Curve per port (S_kk)."""
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    unit, fmt, z0, param = "GHZ", "MA", 50.0, "S"
    n = None
    m = re.search(r"\.s(\d+)p$", path, re.IGNORECASE)
    if m:
        n = int(m.group(1))
    order_12_21 = False
    option_seen = False
    tokens = []
    header = []
    for raw in text.splitlines():
        line = raw.split("!", 1)[0].strip()
        if raw.strip().startswith("!"):
            header.append(raw.strip()[1:].strip())
        if not line:
            continue
        if line.startswith("#"):
            if option_seen:
                continue
            option_seen = True
            parts = line[1:].split()
            i = 0
            while i < len(parts):
                u = parts[i].upper()
                if u in _UNITS:
                    unit = u
                elif u in ("RI", "MA", "DB"):
                    fmt = u
                elif u in ("S", "Y", "Z", "H", "G"):
                    param = u
                elif u == "R" and i + 1 < len(parts):
                    z0 = float(parts[i + 1])
                    i += 1
                i += 1
            continue
        if line.startswith("["):
            kw = line.lower()
            if kw.startswith("[number of ports]"):
                n = int(line.split("]", 1)[1])
            elif kw.startswith("[two-port data order]"):
                order_12_21 = "12_21" in line
            elif kw.startswith("[noise data]") or kw.startswith("[end]"):
                break
            continue
        tokens.extend(float(t.replace("d", "e").replace("D", "e")) for t in line.split())
    if param != "S":
        raise ValueError(f"{path}: only S-parameter Touchstone files are supported (found {param})")
    if not n:
        raise ValueError(f"{path}: cannot tell the number of ports (use a .sNp name)")
    per = 1 + 2 * n * n
    f, mats = [], []
    k = 0
    while k + per <= len(tokens):
        fk = tokens[k] * _UNITS[unit]
        if f and fk <= f[-1] and n == 2:
            break  # v1 noise block
        vals = tokens[k + 1:k + per]
        pairs = [(vals[2 * i], vals[2 * i + 1]) for i in range(n * n)]
        if fmt == "RI":
            c = [a + 1j * b for a, b in pairs]
        elif fmt == "MA":
            c = [a * np.exp(1j * math.radians(b)) for a, b in pairs]
        else:
            c = [10 ** (a / 20) * np.exp(1j * math.radians(b)) for a, b in pairs]
        mat = np.zeros((n, n), dtype=complex)
        if n == 2 and not order_12_21:
            mat[0, 0], mat[1, 0], mat[0, 1], mat[1, 1] = c
        else:
            mat[:, :] = np.asarray(c).reshape(n, n)
        f.append(fk)
        mats.append(mat)
        k += per
    if not f:
        raise ValueError(f"{path}: no network data")
    f = np.asarray(f)
    S = np.asarray(mats)
    meta = {"name": os.path.basename(path), "touchstone_header": header[:6], "z0_ohm": z0}
    curves = []
    for p in range(n):
        s = S[:, p, p]
        zin = z0 * (1 + s) / (1 - s)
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
    if re.search(r"\.s\d+p$", path, re.IGNORECASE):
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
        if c.zin is not None:
            item["zin_ohm"] = [round(float(c.zin[i].real), 2), round(float(c.zin[i].imag), 2)]
        res.append(item)
    out = {
        "source": c.source, "label": c.label, "port": c.port,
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
    if c.zin is not None:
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
    lines = [f"{'file':42s} {'port':>4s} {'min S11':>16s} {'-10 dB bands (GHz)':30s} resonances (GHz/dB)"]
    for fe in report["files"]:
        for p in fe["ports"]:
            m = p["min_s11"]
            bands = ", ".join(f"{b['f_lo_ghz']:.4g}-{b['f_hi_ghz']:.4g}{'*' if b['touches_band_edge'] else ''}"
                              for b in p["matched_bands"]) or "none"
            rs = "  ".join(f"{r['f_ghz']:.5g}/{r['s11_db']:.1f}" for r in p["resonances"]) or "none"
            lines.append(f"{os.path.basename(fe['file'])[:42]:42s} {p['port']:>4s} "
                         f"{m['s11_db']:7.2f} dB@{m['f_ghz']:<7.5g} {bands[:30]:30s} {rs}")
    lines.append("* band touches the simulated range; its true edge lies outside. " + NOTE)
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
