#!/usr/bin/env python3
"""plot_report.py - grouped comparison plots for several Fairbeam results (result-report skill).

Adapted from cst-paper-sim-skills by Neil2DP (MIT); see agent-skills/NOTICE.md.

Inputs are Fairbeam result bundles, Touchstone files, or study files (``fairbeam.study/1``: a
parameter sweep or mesh convergence; every member is plotted). Either list them on the command
line, or give a JSON config (see ../templates/plots_config_example.json) for named groups,
colors and paper target bands.

    python3 plot_report.py a.json b.json c.json --out-dir figs [--label-param length] [--port 1]
    python3 plot_report.py --study studies/dipole-length-sweep.json --out-dir figs --trend length
    python3 plot_report.py --config plots_config.json

Writes (all labels in English):
  s11_overlay.png    every curve on one axis (only when there are at most 6 curves)
  s11_panorama.png   1 x N panels of at most 4 curves each (config groups or automatic chunks)
  zin.png            real and imaginary input impedance of the same curves (when available)
  trend.png          resonance frequency, min |S11| and Dmax against a parameter (--trend KEY)
  metrics.json/.csv  the analyze_s11 metrics of every curve, with the parameter values
Each curve retains its input source. Requires numpy and matplotlib.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import sys

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("fb_analyze_s11", os.path.join(_here, "analyze_s11.py"))
A = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(A)

PALETTE = ["#1f4e9c", "#c0392b", "#2e8b57", "#d4880f", "#8e44ad", "#5d6d7e", "#16a085", "#b03a7a"]
FOOT = A.NOTE


def _params(c):
    p = dict(c.meta.get("params") or {})
    p.update(c.meta.get("study_params") or {})
    return p


def _label(c, keys):
    if keys:
        p = _params(c)
        text = ", ".join(f"{k}={p.get(k)}" for k in keys)
    else:
        text = c.meta.get("name") or os.path.basename(c.source)
    return f"{text} (P{c.port})"


def _load(path, port):
    curves = A.load_any(path)
    ports_per_source = {}
    for c in curves:
        ports_per_source.setdefault(c.source, set()).add(c.port)
    for c in curves:
        c.n_source_ports = len(ports_per_source[c.source])
    if port is not None:
        curves = [c for c in curves if c.port == str(port)]
    elif curves:
        curves = [c for c in curves if c.port == curves[0].port]  # first port only unless asked
    return curves


def _same_port(a, b):
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return str(a) == str(b)


def far_field_for(c):
    """Far-field entries of the curve's own port. Entries without a port label are kept only when
    the result has a single port, where they cannot belong to another excitation."""
    entries = [e for e in c.meta.get("far_field") or [] if isinstance(e, dict)]
    if any("port" in e for e in entries):
        return [e for e in entries if "port" in e and _same_port(e["port"], c.port)]
    return entries if getattr(c, "n_source_ports", None) == 1 else []


def _target(ax, band, modes):
    if band:
        ax.axvspan(band[0], band[1], color="#2e8b57", alpha=0.08, label="Paper target band")
    for i, m in enumerate(modes or []):
        ax.axvline(m, color="#2e8b57", lw=0.9, ls=":", alpha=0.8, label="Paper resonances" if i == 0 else None)


def _style(ax, thr, xlim, ylim):
    ax.axhline(thr, color="k", lw=0.8, ls="--", alpha=0.6)
    ax.set_xlabel("Frequency (GHz)")
    ax.grid(True, alpha=0.3)
    if xlim:
        ax.set_xlim(*xlim)
    if ylim:
        ax.set_ylim(*ylim)


def _auto_ylim(curves):
    low = min(float(np.min(c.db)) for c in curves)
    return [max(-60.0, 5 * np.floor(low / 5) - 5), 2.0]


def build(groups, out_dir, cfg):
    os.makedirs(out_dir, exist_ok=True)
    thr = float(cfg.get("threshold_db", -10.0))
    band = cfg.get("paper_band")
    modes = cfg.get("paper_modes") or []
    xlim = cfg.get("f_range")
    all_curves = [c for g in groups for (c, _, _) in g["curves"]]
    ylim = cfg.get("db_range") or _auto_ylim(all_curves)
    written = []
    title = cfg.get("title", "Reflection comparison")

    unique = []
    seen = set()
    for g in groups:
        for item in g["curves"]:
            key = (item[0].source, item[0].port)
            if key not in seen:
                seen.add(key)
                unique.append(item)

    if len(unique) <= 6:
        fig, ax = plt.subplots(figsize=(8.5, 5.2), dpi=150)
        for c, label, color in unique:
            ax.plot(c.f / 1e9, c.db, "-", color=color, lw=1.5, label=label)
        _target(ax, band, modes)
        _style(ax, thr, xlim, ylim)
        ax.set_ylabel("Reflection magnitude (dB)")
        ax.set_title(title)
        ax.legend(loc=cfg.get("legend_loc", "lower left"), fontsize=8, framealpha=0.9)
        fig.text(0.01, 0.005, FOOT, fontsize=6.5, color="0.4")
        fig.tight_layout(rect=[0, 0.02, 1, 1])
        path = os.path.join(out_dir, cfg.get("overlay_out", "s11_overlay.png"))
        fig.savefig(path)
        plt.close(fig)
        written.append(path)

    n = len(groups)
    fig, axes = plt.subplots(1, n, figsize=(5.0 * n, 4.8), dpi=150, sharey=True, squeeze=False)
    for ax, g in zip(axes[0], groups):
        for c, label, color in g["curves"]:
            ax.plot(c.f / 1e9, c.db, "-", color=color, lw=1.3, label=label)
        _target(ax, band, modes)
        _style(ax, thr, xlim, ylim)
        ax.set_title(g["title"], fontsize=10)
        ax.legend(loc="lower left", fontsize=7, framealpha=0.9)
    axes[0][0].set_ylabel("Reflection magnitude (dB)")
    fig.suptitle(cfg.get("panorama_title", title), fontsize=12)
    fig.text(0.01, 0.005, FOOT, fontsize=6.5, color="0.4")
    fig.tight_layout(rect=[0, 0.02, 1, 0.95])
    path = os.path.join(out_dir, cfg.get("panorama_out", "s11_panorama.png"))
    fig.savefig(path)
    plt.close(fig)
    written.append(path)

    with_z = [(c, label, color) for c, label, color in unique if c.zin is not None]
    if with_z and len(with_z) <= 8:
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.5, 6.4), dpi=150, sharex=True)
        for c, label, color in with_z:
            ax1.plot(c.f / 1e9, c.zin.real, "-", color=color, lw=1.3, label=label)
            ax2.plot(c.f / 1e9, c.zin.imag, "-", color=color, lw=1.3)
        z0 = with_z[0][0].z_ref
        if isinstance(z0, (int, float)):
            ax1.axhline(z0, color="k", lw=0.8, ls="--", alpha=0.6)
        ax2.axhline(0, color="k", lw=0.8, ls="--", alpha=0.6)
        ax1.set_ylabel("Re Zin (ohm)")
        ax2.set_ylabel("Im Zin (ohm)")
        ax2.set_xlabel("Frequency (GHz)")
        zlim = cfg.get("zin_range")
        for ax in (ax1, ax2):
            ax.grid(True, alpha=0.3)
            if xlim:
                ax.set_xlim(*xlim)
            if zlim:
                ax.set_ylim(*zlim)
        ax1.set_title("Input impedance")
        ax1.legend(loc="upper right", fontsize=7, framealpha=0.9)
        fig.text(0.01, 0.005, FOOT, fontsize=6.5, color="0.4")
        fig.tight_layout(rect=[0, 0.02, 1, 1])
        path = os.path.join(out_dir, cfg.get("zin_out", "zin.png"))
        fig.savefig(path)
        plt.close(fig)
        written.append(path)
    return unique, written


def trend_plot(rows, key, out_dir):
    pts = []
    for r in rows:
        try:
            x = float(r["params"].get(key))
        except (TypeError, ValueError):
            continue
        res = r["resonances"][0] if r["resonances"] else None
        f_res = res["f_ghz"] if res else r["min_s11"]["f_ghz"]
        s_res = res["s11_db"] if res else r["min_s11"]["s11_db"]
        dmax = next((ff.get("dmax_dbi") for ff in r.get("far_field") or [] if "dmax_dbi" in ff), None)
        pts.append((x, f_res, s_res, dmax))
    if len(pts) < 2:
        print(f"trend: fewer than two results carry parameter {key!r}; skipped", file=sys.stderr)
        return None
    pts.sort()
    xs = [p[0] for p in pts]
    panels = [("Resonance (GHz)", [p[1] for p in pts]), ("Reflection at resonance (dB)", [p[2] for p in pts])]
    if all(p[3] is not None for p in pts):
        panels.append(("Dmax (dBi)", [p[3] for p in pts]))
    fig, axes = plt.subplots(1, len(panels), figsize=(4.2 * len(panels), 3.8), dpi=150, squeeze=False)
    for ax, (name, ys) in zip(axes[0], panels):
        ax.plot(xs, ys, "o-", color=PALETTE[0], lw=1.3, ms=4)
        ax.set_xlabel(key)
        ax.set_ylabel(name)
        ax.grid(True, alpha=0.3)
    fig.suptitle(f"Trend against {key}", fontsize=11)
    fig.text(0.01, 0.005, FOOT, fontsize=6.5, color="0.4")
    fig.tight_layout(rect=[0, 0.03, 1, 0.93])
    path = os.path.join(out_dir, "trend.png")
    fig.savefig(path)
    plt.close(fig)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="*", help="bundles, Touchstone files or study files")
    ap.add_argument("--study", action="append", default=[], help="a fairbeam.study/1 file (repeatable)")
    ap.add_argument("--config", help="JSON config with groups (see templates/plots_config_example.json)")
    ap.add_argument("--out-dir", help="output folder (config: out_dir)")
    ap.add_argument("--port", help="port number to plot (default: the first port of each result)")
    ap.add_argument("--label-param", action="append", default=[], help="label curves by this parameter (repeatable)")
    ap.add_argument("--trend", help="parameter for trend.png (a sweep axis or a mesh density)")
    ap.add_argument("--group-size", type=int, default=4, help="curves per panorama panel (default 4)")
    ap.add_argument("--title", help="figure title")
    a = ap.parse_args(argv)

    cfg = {}
    if a.config:
        with open(a.config, "r", encoding="utf-8") as fh:
            cfg = json.load(fh)
    base = os.path.dirname(os.path.abspath(a.config)) if a.config else os.getcwd()

    def resolve(p):
        return p if os.path.isabs(p) else os.path.join(base, cfg.get("results_dir", ""), p)

    out_dir = a.out_dir or (resolve(cfg["out_dir"]) if cfg.get("out_dir") else None)
    if not out_dir:
        sys.exit("give --out-dir (or out_dir in the config)")
    if a.title:
        cfg["title"] = a.title
    port = a.port or cfg.get("port")
    label_keys = a.label_param or cfg.get("label_params") or []

    groups = []
    k = 0
    if cfg.get("groups"):
        for g in cfg["groups"]:
            items = []
            for spec in g["curves"]:
                for c in _load(resolve(spec["file"]), spec.get("port", port)):
                    items.append((c, spec.get("label") or _label(c, label_keys),
                                  spec.get("color") or PALETTE[k % len(PALETTE)]))
                    k += 1
            groups.append({"title": g.get("title", ""), "curves": items})
    else:
        paths = list(a.inputs) + list(a.study)
        if not paths:
            sys.exit("no inputs: give result files, --study or --config")
        curves = [c for p in paths for c in _load(p, port)]
        if not curves:
            sys.exit("no reflection data found")
        items = [(c, _label(c, label_keys), PALETTE[i % len(PALETTE)]) for i, c in enumerate(curves)]
        size = max(1, a.group_size)
        for i in range(0, len(items), size):
            chunk = items[i:i + size]
            span = f"result {i + 1}" if len(chunk) == 1 else f"results {i + 1}-{i + len(chunk)}"
            groups.append({"title": f"({chr(97 + i // size)}) {span}", "curves": chunk})

    unique, written = build(groups, out_dir, cfg)

    thr = float(cfg.get("threshold_db", -10.0))
    rows = []
    for c, label, _ in unique:
        r = A.analyze_curve(c, thr)
        r["label"] = label
        r["params"] = _params(c)
        r["run"] = c.meta.get("run")
        r["far_field"] = far_field_for(c)
        r["mesh"] = c.meta.get("mesh")
        rows.append(r)
    if a.trend or cfg.get("trend"):
        t = trend_plot(rows, a.trend or cfg.get("trend"), out_dir)
        if t:
            written.append(t)
    mpath = os.path.join(out_dir, "metrics.json")
    with open(mpath, "w", encoding="utf-8") as fh:
        json.dump({"note": A.NOTE, "threshold_db": thr, "results": rows}, fh, indent=1, ensure_ascii=False)
    cpath = os.path.join(out_dir, "metrics.csv")
    with open(cpath, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["label", "file", "port", "min_s11_db", "f_min_s11_ghz", "first_band_lo_ghz", "first_band_hi_ghz",
                    "first_band_fbw_pct", "zin_re_at_min", "zin_im_at_min", "dmax_dbi", "rad_efficiency",
                    "converged", "hit_timestep_limit", "cells", "source_kind"])
        for r in rows:
            b = r["matched_bands"][0] if r["matched_bands"] else {}
            z = r["min_s11"].get("zin_ohm") or ["", ""]
            ff = (r.get("far_field") or [{}])[0]
            run = r.get("run") or {}
            w.writerow([r["label"], r["source"], r["port"], r["min_s11"]["s11_db"], r["min_s11"]["f_ghz"],
                        b.get("f_lo_ghz", ""), b.get("f_hi_ghz", ""), b.get("fractional_bw_pct", ""), z[0], z[1],
                        ff.get("dmax_dbi", ""), ff.get("rad_efficiency", ""), run.get("converged", ""),
                        run.get("hit_timestep_limit", ""), (r.get("mesh") or {}).get("total_cells", ""), r["source_kind"]])
    written += [mpath, cpath]
    for p in written:
        print("wrote", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
