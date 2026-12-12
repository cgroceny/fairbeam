#!/usr/bin/env python3
"""paper_compare.py - overlay a Fairbeam S11 curve with S11 points digitized from a paper.

Adapted from cst-paper-sim-skills by Neil2DP (MIT); see agent-skills/NOTICE.md.

The paper data are CSV files with two columns, frequency and |S11| in dB (a header line is
optional; comma, semicolon, tab or space separated). They come from digitizing the paper's figure
(by the user or an agent), so their accuracy is that of the digitization: say so in the report.

    python3 paper_compare.py --sim result.json --paper fig5_measured.csv --paper-label "Paper, measured"
        [--paper fig5_sim.csv --paper-label "Paper, CST"] [--paper-freq-unit GHz] [--port 1]
        --out compare.png [--json-out compare.json] [--title "..."] [--fmin 2 --fmax 3] [--ymin -40]

Output: a PNG (English labels) and a JSON with, per paper curve: resonance (deepest point) of the
paper and of the simulation, their deviation in percent of the paper value and a verdict
(< 1 % match, 1-10 % close, > 10 % gap), -10 dB band edges of both, and the RMS difference in dB
over the common frequency range. Resonance verdicts require interior minima in both curves within that range.
The input curve can also come from an imported Touchstone file. Needs numpy and matplotlib only.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import sys

import numpy as np

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("fb_analyze_s11", os.path.join(_here, "analyze_s11.py"))
A = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(A)

UNITS = {"hz": 1e-9, "khz": 1e-6, "mhz": 1e-3, "ghz": 1.0}


def read_csv(path, unit="GHz"):
    """Two numeric columns: frequency (in `unit`) and S11 in dB. Returns (f_ghz, db) sorted by f."""
    scale = UNITS[unit.lower()]
    f, s = [], []
    header_allowed = True
    with open(path, "r", encoding="utf-8-sig") as fh:
        for line_number, line in enumerate(fh, 1):
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            if ";" in line or "\t" in line:
                delimiter = ";" if ";" in line else "\t"
                fields = next(csv.reader([line], delimiter=delimiter))
                fields = [v.strip().replace(",", ".") for v in fields]
            elif "," in line:
                fields = next(csv.reader([line], skipinitialspace=True))
            else:
                fields = line.split()
            try:
                a, b = map(float, fields)
            except ValueError as exc:
                if header_allowed and fields and fields[0].strip().lower().startswith(("f", "x")):
                    header_allowed = False
                    continue
                raise ValueError(f"{path}:{line_number}: expected two numeric columns (frequency, S11 dB)") from exc
            header_allowed = False
            if not np.isfinite([a, b]).all() or a < 0:
                raise ValueError(f"{path}:{line_number}: nonnegative finite frequency and finite S11 required")
            f.append(a * scale)
            s.append(b)
    if len(f) < 2:
        raise ValueError(f"{path}: need at least two numeric rows (frequency, S11 dB)")
    order = np.argsort(f)
    freq = np.asarray(f)[order]
    if np.any(np.diff(freq) <= 0):
        raise ValueError(f"{path}: frequencies must be distinct")
    return freq, np.asarray(s)[order]


def band_edges(f, db, thr=-10.0):
    """Widest contiguous band below thr with linearly interpolated edges, or None."""
    best = None
    for b in A.matched_bands(np.asarray(f) * 1e9, np.asarray(db), thr):
        if best is None or b["f_hi_ghz"] - b["f_lo_ghz"] > best["f_hi_ghz"] - best["f_lo_ghz"]:
            best = b
    return None if best is None else {"f_lo_ghz": best["f_lo_ghz"], "f_hi_ghz": best["f_hi_ghz"],
                                      "touches_range_edge": best["touches_band_edge"]}


def verdict(dev_pct):
    a = abs(dev_pct)
    return "match (<1 %)" if a < 1 else "close (1-10 %)" if a <= 10 else "gap (>10 %)"


def _edge_minimum(db, k):
    """True when the minimum lies on, or is tied with, either end of the compared range: the true
    minimum may then lie outside it."""
    return db[0] <= db[k] or db[-1] <= db[k]


def compare(sim_f, sim_db, pf, pdb, thr=-10.0):
    lo, hi = max(sim_f[0], pf[0]), min(sim_f[-1], pf[-1])
    if hi <= lo:
        return {"comparison_status": "no_common_range", "common_range_ghz": None}
    sim_mask = (sim_f >= lo) & (sim_f <= hi)
    paper_mask = (pf >= lo) & (pf <= hi)
    out = {"common_range_ghz": [float(lo), float(hi)],
           "n_sim_points_compared": int(sim_mask.sum()), "n_paper_points_compared": int(paper_mask.sum())}
    if sim_mask.sum() < 2 or paper_mask.sum() < 2:
        out["comparison_status"] = "insufficient_common_samples"
        return out
    ref_f, ref_db = pf[paper_mask], pdb[paper_mask]
    case_f, case_db = sim_f[sim_mask], sim_db[sim_mask]
    kp, ks = int(np.argmin(ref_db)), int(np.argmin(case_db))
    fp, fs = float(ref_f[kp]), float(case_f[ks])
    out["paper_resonance"] = {"f_ghz": round(fp, 9), "s11_db": round(float(ref_db[kp]), 2)}
    out["sim_resonance_in_paper_range"] = {"f_ghz": round(fs, 9), "s11_db": round(float(case_db[ks]), 2)}
    out["paper_band"] = band_edges(ref_f, ref_db, thr)
    out["sim_band"] = band_edges(case_f, case_db, thr)
    interp = np.interp(ref_f, sim_f, sim_db)
    out["rms_difference_db"] = round(float(np.sqrt(np.mean((interp - ref_db) ** 2))), 2)
    if _edge_minimum(ref_db, kp) or _edge_minimum(case_db, ks):
        out["comparison_status"] = "minimum_at_range_edge"
    else:
        out["comparison_status"] = "compared"
        dev = 100.0 * (fs - fp) / fp
        out["resonance_deviation_pct"] = round(dev, 2)
        out["resonance_verdict"] = verdict(dev)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sim", required=True, help="Fairbeam bundle JSON or Touchstone .sNp")
    ap.add_argument("--port", default=None, help="port number (default: the first)")
    ap.add_argument("--sim-label", default=None, help="legend text for the simulation")
    ap.add_argument("--paper", action="append", required=True, help="digitized CSV (repeatable)")
    ap.add_argument("--paper-label", action="append", default=[], help="legend text per --paper")
    ap.add_argument("--paper-freq-unit", default="GHz", choices=["Hz", "kHz", "MHz", "GHz"])
    ap.add_argument("--threshold-db", type=float, default=-10.0)
    ap.add_argument("--out", required=True, help="PNG path")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--title", default="Reflection comparison with paper data")
    ap.add_argument("--fmin", type=float, help="x-axis start, GHz")
    ap.add_argument("--fmax", type=float, help="x-axis end, GHz")
    ap.add_argument("--ymin", type=float, help="y-axis bottom, dB")
    ap.add_argument("--ymax", type=float, default=2.0, help="y-axis top, dB")
    a = ap.parse_args(argv)

    curves = A.load_any(a.sim)
    if a.port is not None:
        curves = [c for c in curves if c.port == str(a.port)]
    if not curves:
        sys.exit(f"no reflection data for port {a.port} in {a.sim}")
    c = curves[0]
    sf, sdb = c.f / 1e9, c.db
    sim_label = a.sim_label or f"{c.label}, port {c.port}"

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8.5, 5.2), dpi=150)
    ax.plot(sf, sdb, "-", color="#1f4e9c", lw=1.8, label=sim_label, zorder=3)
    styles = [("#c0392b", "o", "--"), ("#2e8b57", "s", ":"), ("#8e44ad", "^", "-."), ("#d4880f", "d", "--")]
    report = {"note": A.NOTE + " For figure-derived references, account for digitization uncertainty.",
              "sim": {"file": a.sim, "source_kind": c.meta.get("source_kind"), "port": c.port, "z_ref_ohm": c.z_ref}, "threshold_db": a.threshold_db, "papers": []}
    papers = [(path, *read_csv(path, a.paper_freq_unit)) for path in a.paper]
    for i, (path, pf, pdb) in enumerate(papers):
        label = a.paper_label[i] if i < len(a.paper_label) else os.path.splitext(os.path.basename(path))[0]
        col, mk, ls = styles[i % len(styles)]
        ax.plot(pf, pdb, ls, color=col, lw=1.2, marker=mk, ms=3.5, label=label, zorder=2)
        r = compare(sf, sdb, pf, pdb, a.threshold_db)
        r.update({"file": path, "label": label})
        report["papers"].append(r)
        if "paper_resonance" in r:
            ax.axvline(r["paper_resonance"]["f_ghz"], color=col, lw=0.8, ls=":", alpha=0.7, zorder=1)
    ax.axhline(a.threshold_db, color="k", lw=0.8, ls="--", alpha=0.6, zorder=1)
    fmin = a.fmin if a.fmin is not None else min([sf[0]] + [p[1][0] for p in papers])
    fmax = a.fmax if a.fmax is not None else max([sf[-1]] + [p[1][-1] for p in papers])
    ax.set_xlim(fmin, fmax)
    lowest = min([float(np.min(sdb))] + [float(np.min(p[2])) for p in papers])
    ax.set_ylim(a.ymin if a.ymin is not None else max(-60.0, 5 * np.floor(lowest / 5) - 5), a.ymax)
    ax.set_xlabel("Frequency (GHz)")
    ax.set_ylabel("Reflection magnitude (dB)")
    ax.set_title(a.title)
    ax.grid(True, alpha=0.3)
    # deviation note in a corner with a white backing so it never hides a curve
    lines = []
    for paper in report["papers"]:
        if paper["comparison_status"] == "compared":
            lines.append(f"{paper['label']}: reference {paper['paper_resonance']['f_ghz']:.4g} GHz, "
                         f"input {paper['sim_resonance_in_paper_range']['f_ghz']:.4g} GHz "
                         f"({paper['resonance_deviation_pct']:+.1f} %)")
        else:
            lines.append(f"{paper['label']}: {paper['comparison_status'].replace('_', ' ')}")
    ax.text(0.99, 0.02, "\n".join(lines), transform=ax.transAxes, ha="right", va="bottom", fontsize=7.5,
            bbox=dict(fc="white", ec="0.8", alpha=0.9), zorder=5)
    ax.legend(loc="lower left", fontsize=8, framealpha=0.9)
    fig.text(0.01, 0.005, A.NOTE,
             fontsize=6.5, color="0.4")
    fig.tight_layout(rect=[0, 0.02, 1, 1])
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    fig.savefig(a.out)
    plt.close(fig)
    report["figure"] = a.out
    text = json.dumps(report, indent=1, ensure_ascii=False)
    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
