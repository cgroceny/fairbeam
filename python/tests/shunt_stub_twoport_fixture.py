"""Opt-in two-port shorted-stub comparison (Example 5.2, p. 235).

Through and tee runs share a grid. The perpendicular strip uses the same
transverse one-third edge rule as the main line. The RC is applied as an ideal
external load to the measured two-port. No lumped contact geometry is implied.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from tests import shunt_stub_fixture as f

PLANES = ((-8., -6.), (f.D, f.D+2.))
KINDS = ("through", "tee")
MESHES = (4, 6, 8, 10)
DURATION_S = 48e-9
PROTOCOL = "planar-shunt-stub-twoport-v1"


def mesh(n, expanded=False, legacy_edges=False):
    if n not in MESHES:
        raise ValueError("Use a declared transverse mesh level")
    delta, maximum = f.H/n, 4*f.H/n
    half_width = f.W/2
    tip = f.STUB_LENGTH+half_width
    air = 3.
    y = f._axis([-air-8*maximum, -half_width-2*delta/3, -half_width+delta/3,
                0., half_width-delta/3, half_width+2*delta/3, f.STUB_LENGTH,
                f.STUB_LENGTH+air+8*maximum], delta, maximum)
    z = np.r_[np.linspace(0., f.H, n+1), f.H+f.graded(air, delta, maximum)[1:],
              f.H+air+maximum*np.arange(1, 9)]
    # Retain the exact short plane and avoid almost coincident tip nodes.
    y = np.sort(np.r_[y[abs(y-tip) >= delta/4], tip])
    if legacy_edges:
        edges = (-half_width, half_width)
    else:
        edges = (-half_width-2*delta/3, -half_width+delta/3,
                 half_width-delta/3, half_width+2*delta/3)
    anchors = [-18., -14., -2., 0., *edges, f.D+14., f.D+18.]
    for side in PLANES:
        for plane in side:
            anchors.extend((plane-delta, plane, plane+delta))
    x = f._axis(anchors, delta, maximum)
    if any(np.min(np.diff(a)) < delta/5 for a in (x, y, z)):
        raise ValueError("The declared grid contains a near-coincident line")
    if expanded:
        # Keep all interior lines and the source/measurement coordinates.
        extra = maximum*np.arange(1, math.ceil(3./maximum)+1)
        y = np.r_[y[0]-extra[::-1], y, y[-1]+extra]
        z = np.r_[z, z[-1]+extra]
    return x, y, z


def clock(n, legacy_edges=False):
    axes = mesh(n, legacy_edges=legacy_edges)
    dt = .5/(f.C0*np.sqrt(sum((min(np.diff(a))*1e-3)**-2 for a in axes)))
    return float(dt), math.ceil(DURATION_S/dt)


def build(n, kind, port, expanded=False, legacy_edges=False):
    if kind not in KINDS or port not in (1, 2):
        raise ValueError("Declare a through/tee and one driven port")
    x, y, z = mesh(n, expanded, legacy_edges)
    dt, steps = clock(n, legacy_edges)
    delta, width, tip = f.H/n, f.W/2, f.STUB_LENGTH+f.W/2
    sim = f.Simulation(.5e9, 3.5e9, boundaries=["PML_8"]*4+["PEC", "PML_8"],
                       end_criteria_db=f.END_DB, max_timesteps=steps)
    for name, lines in zip("xyz", (x, y, z), strict=True):
        sim.mesh.AddLine(name, lines)
    sim.dielectric("substrate", f.ER).AddBox([x[0], y[0], 0.], [x[-1], y[-1], f.H], priority=1)
    metal = sim.metal("conductors")
    metal.AddBox([x[0], y[0], 0.], [x[-1], y[-1], 0.], priority=10)
    metal.AddBox([x[0], -width, f.H], [x[-1], width, f.H], priority=10)
    if kind == "tee":
        metal.AddBox([-width, 0., f.H], [width, tip, f.H], priority=10)
        metal.AddBox([-width, tip, 0.], [width, tip, f.H], priority=10)
    for number, (edge, stop) in enumerate(((x[0], -2.), (x[-1], f.D-2.)), 1):
        sim.fdtd.AddMSLPort(number, metal, [edge, -width, f.H], [stop, width, 0.],
                            "x", "z", excite=-1 if number == port else 0, FeedShift=4.,
                            MeasPlaneShift=abs(edge-PLANES[number-1][0]), priority=10)
    iy = np.flatnonzero(abs(y) < width)
    yl, yh = (y[iy[0]-1]+y[iy[0]])/2, (y[iy[-1]]+y[iy[-1]+1])/2
    iz = int(np.flatnonzero(z == f.H)[0])
    zl, zh = (z[iz-1]+f.H)/2, (f.H+z[iz+1])/2
    for p, planes in enumerate(PLANES):
        for q, plane in enumerate(planes):
            ix = int(np.flatnonzero(x == plane)[0])
            row = x[ix-1:ix+2]
            np.testing.assert_allclose(row, plane+delta*np.arange(-1, 2), rtol=0., atol=2e-12)
            for j, position in enumerate(row):
                sim.csx.AddProbe(f"v{p}_{q}_{j}", p_type=0).AddBox([position, 0., f.H], [position, 0., 0.])
            for j, position in enumerate((row[:-1]+row[1:])/2):
                sim.csx.AddProbe(f"i{p}_{q}_{j}", p_type=1, norm_dir=0).AddBox(
                    [position, yl, zl], [position, yh, zh])
    if x[8] > -14. or x[-9] < f.D+14. or sim.csx.Update():
        raise ValueError("Invalid physical line or source clearance")
    sim.fdtd.SetTimeStep(dt)
    sim.fdtd.SetNumberOfTimeSteps(steps)
    sim.fdtd.SetOverSampling(4)
    return sim


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identity(n, kind, port, expanded, legacy_edges):
    dt, steps = clock(n, legacy_edges)
    axes = mesh(n, expanded, legacy_edges)
    grid = [len(a) for a in axes]
    return dict(protocol=PROTOCOL, mesh=n, kind=kind, port=port, expanded=expanded,
                legacy_edges=legacy_edges, grid=grid, cells=math.prod(grid), dt_s=dt,
                max_steps=steps, fixture_sha256=sha(__file__), source_ids=f.source_ids())


def case_path(root, n, kind, port, expanded=False, legacy_edges=False):
    variant = "legacy" if legacy_edges else "matched"
    return Path(root)/variant/f"n{n}{'-air' if expanded else ''}"/kind/f"port{port}"


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def prepare(path, n, kind, port, expanded=False, legacy_edges=False):
    sim = build(n, kind, port, expanded, legacy_edges)
    path.mkdir(parents=True, exist_ok=False)
    sim.fdtd.Write2XML(str(path/"input.xml"))
    plan = identity(n, kind, port, expanded, legacy_edges)
    write_json(path/"plan.json", {**plan, "input_sha256": sha(path/"input.xml")})
    return sim


def run(path, n, kind, port, expanded=False, legacy_edges=False, engine="gpu"):
    sim = prepare(path, n, kind, port, expanded, legacy_edges)
    operator = build(n, kind, port, expanded, legacy_edges)
    operator.fdtd.SetTimeStep(0.)
    check = operator.run(str(path/"operator"), threads=f.THREADS, setup_only=True, exact=True)
    dt, _ = clock(n, legacy_edges)
    if not 0 < dt <= .8*check.get("timestep_s", 0.) or check.get("timesteps") is not None:
        raise ValueError("The native setup did not confirm the declared stable clock")
    sim.run(str(path/"raw"), engine=engine, threads=f.THREADS, exact=True, dump_statistics=True)
    write_json(path/"report.json", {"run": sim.run_stats, "engine": engine,
                                    "operator_dt_s": check["timestep_s"]})
    return read_case(path, n, kind, port, expanded, legacy_edges)[0]


def read_case(path, n, kind, port, expanded=False, legacy_edges=False):
    plan = json.loads((path/"plan.json").read_text(encoding="utf-8"))
    expected = identity(n, kind, port, expanded, legacy_edges)
    if any(plan.get(k) != v for k, v in expected.items()) or plan["input_sha256"] != sha(path/"input.xml"):
        raise ValueError("The retained geometry or source identity differs")
    report = json.loads((path/"report.json").read_text(encoding="utf-8"))
    native = report["run"]
    stats = np.loadtxt(path/"raw/openEMS_stats.txt", comments="%")
    if (stats.shape != (6,) or not np.isfinite(stats).all() or np.any(stats <= 0)
            or stats[0] != expected["cells"] or not math.isclose(stats[1], expected["dt_s"], rel_tol=1e-12)
            or stats[2] != native.get("timesteps") or not 0 < stats[2] <= expected["max_steps"]
            or not np.isclose(stats[3], stats[1]*stats[2], rtol=1e-10, atol=0.)
            or native.get("grid") != expected["grid"] or native.get("threads") != f.THREADS
            or report["engine"] not in ("cpu", "gpu") or report["engine"] != native.get("engine")
            or not 0 < stats[1] <= .8*report["operator_dt_s"]):
        raise ValueError("Invalid native grid, time step or engine receipt")
    end_db = native.get("final_energy_db")
    if end_db is None:
        end_db = native.get("final_energy_bound_db")
    natural = bool(native.get("converged") is True and native.get("hit_timestep_limit") is False
                   and stats[2] < expected["max_steps"] and end_db is not None
                   and np.isfinite(end_db) and end_db <= f.END_DB
                   and stats[3] > f.excitation.dgauss_duration_s(3.5e9))
    raw = str(path/"raw")
    v = np.asarray(f.UI_data([f"v{p}_{q}_{j}" for p in range(2) for q in range(2) for j in range(3)],
                            raw, f.FREQUENCIES).ui_f_val).reshape(2, 2, 3, -1)
    i = np.asarray(f.UI_data([f"i{p}_{q}_{j}" for p in range(2) for q in range(2) for j in range(2)],
                            raw, f.FREQUENCIES).ui_f_val).reshape(2, 2, 2, -1)
    if not np.isfinite(v).all() or not np.isfinite(i).all():
        raise ValueError("Nonfinite physical probe spectrum")
    row = dict(mesh=n, kind=kind, port=port, cells=expected["cells"], dt_s=float(stats[1]),
               steps=int(stats[2]), seconds=float(stats[4]), physical_s=float(stats[3]),
               engine=report["engine"], natural=natural, end_db=end_db)
    return row, v, i


def reflection(z):
    return (z-f.Z0)/(z+f.Z0)


def terminate(s):
    load = f.LOAD_R+1/(2j*np.pi*f.FREQUENCIES*f.LOAD_C)
    g = reflection(load)
    den = 1-s[:, 1, 1]*g
    if np.min(abs(den)) < .1:
        raise ValueError("Ill-conditioned ideal external RC termination")
    r = s[:, 0, 0]+s[:, 0, 1]*s[:, 1, 0]*g/den
    return f.Z0*(1+r)/(1-r), r


def wave_matrix(v, i, gamma, zc, planes, dx):
    states = []
    for side, plane in enumerate(planes):
        voltage = v[:, side, plane, 1, :]
        current = i[:, side, plane].mean(axis=1)/np.cosh(gamma*dx/2)
        distance = ((0., f.D)[side]-PLANES[side][plane])*1e-3
        c, s = np.cosh(gamma*distance), np.sinh(gamma*distance)
        u = c*voltage-zc*s*current
        j = (c*current-s*voltage/zc)*(1 if side == 0 else -1)
        states.append(((u+f.Z0*j)/(2*np.sqrt(f.Z0)), (u-f.Z0*j)/(2*np.sqrt(f.Z0))))
    a, b = (np.asarray([row[k] for row in states]).transpose(2, 0, 1) for k in (0, 1))
    if not np.isfinite(a).all() or not np.isfinite(b).all() or np.max(np.linalg.cond(a)) > 30.:
        raise ValueError("Ill-conditioned incident-wave matrix")
    return np.linalg.solve(a.transpose(0, 2, 1), b.transpose(0, 2, 1)).transpose(0, 2, 1)


def evaluate(root, n, expanded=False, legacy_edges=False):
    sources = {kind: [read_case(case_path(root, n, kind, p, expanded, legacy_edges),
                                n, kind, p, expanded, legacy_edges) for p in (1, 2)] for kind in KINDS}
    return evaluate_columns(sources, n, expanded, legacy_edges)


def evaluate_columns(sources, n, expanded=False, legacy_edges=False):
    """Evaluate all independent source columns on the declared mesh."""
    if len({r[0]["engine"] for rows in sources.values() for r in rows}) != 1:
        raise ValueError("Use one native engine for all source columns")
    fields = {kind: [np.stack([row[k] for row in rows]) for k in (1, 2)] for kind, rows in sources.items()}
    dx = f.H/n*1e-3
    gm, zm, _ = f.line_parameters(*fields["through"], dx)
    gamma, zc = gm.mean(axis=(0, 1, 2)), zm.mean(axis=(0, 1, 2))
    beta = 2*np.pi*f.FREQUENCIES*np.sqrt(f.EPS_EFF)/f.C0
    calibration = dict(calibration_beta_rel=float(np.max(abs(gm.imag-beta)/beta)),
                       calibration_z_rel=float(np.max(abs(zm-f.Z0)/f.Z0)),
                       calibration_spread_rel=float(max(np.max(abs(gm-gamma)/abs(gamma)),
                                                        np.max(abs(zm-zc)/abs(zc)))))
    metrics, z_values, r_values = [], [], []
    target = f.reference("stub")
    for a in (0, 1):
        for b in (0, 1):
            through, tee = (wave_matrix(*fields[kind], gamma, zc, (a, b), dx) for kind in KINDS)
            z, r = terminate(tee)
            if not np.isfinite(z).all() or not np.isfinite(r).all():
                raise ValueError("Nonfinite loaded impedance")
            z_values.append(z)
            r_values.append(r)
            metrics.append(dict(planes=[a, b], z_target_rel=float(max(abs(z-target)/abs(target))),
                                gamma_target_abs=float(max(abs(r-reflection(target)))),
                                through_gamma_abs=float(max(abs(terminate(through)[1]-reflection(f.reference("bare"))))),
                                reciprocity_abs=float(np.max(abs(tee-tee.transpose(0, 2, 1)))),
                                singular_power_excess=float(max(0., np.max(np.linalg.svd(tee, compute_uv=False)**2)-1.))))
    zs, rs = np.asarray(z_values), np.asarray(r_values)
    spread = float(np.max(abs(zs[:, None, :]-zs[None, :, :])/abs(target)))
    rows = [r[0] for group in sources.values() for r in group]
    natural = all(row["natural"] for row in rows)
    line_pass = all(v <= f.LIMITS[k] for k, v in calibration.items())
    controls_pass = line_pass and spread <= f.LIMITS["calibration_spread_rel"] and all(
        m["through_gamma_abs"] <= f.LIMITS["gamma_target_abs"]
        and m["reciprocity_abs"] <= f.LIMITS["calibration_spread_rel"]
        and m["singular_power_excess"] <= f.LIMITS["power_rel"] for m in metrics)
    target_pass = all(m[k] <= f.LIMITS[k] for m in metrics for k in ("z_target_rel", "gamma_target_abs"))
    result = dict(mesh=n, expanded=expanded, legacy_edges=legacy_edges, rows=rows,
                  calibration=calibration, metrics=metrics, plane_spread_rel=spread,
                  natural=natural, controls_pass=controls_pass, target_pass=target_pass)
    return result, zs, rs


def compare(root, levels=f.MESHES):
    levels = tuple(levels)
    if levels not in (MESHES[:3], MESHES[1:]):
        raise ValueError("Compare three consecutive declared mesh levels")
    points = [(n, False) for n in levels]+[(levels[-1], True)]
    records, missing = {}, []
    for n, expanded in points:
        paths = [case_path(root, n, kind, p, expanded) for kind in KINDS for p in (1, 2)]
        absent = [str(path) for path in paths if not (path/"report.json").is_file()]
        missing.extend(absent)
        if not absent:
            records[n, expanded] = evaluate(root, n, expanded)
    return summarize(records, missing, levels)


def summarize(records, missing, levels):
    points = [(n, False) for n in levels]+[(levels[-1], True)]
    pairs = [(a, b, "mesh") for a, b in zip(points[:-2], points[1:-1])]
    pairs.append((points[-2], points[-1], "boundary"))
    differences = []
    target = f.reference("stub")
    for a, b, gate in pairs:
        if a not in records or b not in records:
            continue
        ra, z1, g1 = records[a]
        rb, z2, g2 = records[b]
        z = float(np.max(abs(z1-z2)/abs(target)))
        g = float(np.max(abs(g1-g2)))
        same_clock = ra["rows"][0]["dt_s"] == rb["rows"][0]["dt_s"]
        passes = z <= f.LIMITS[f"z_{gate}_rel"] and g <= f.LIMITS[f"gamma_{gate}_abs"]
        differences.append(dict(cases=[a, b], gate=gate, z_rel=z, gamma_abs=g,
                                same_clock=same_clock, passes=passes and (same_clock or gate == "mesh")))
    rows = [r[0] for r in records.values()]
    engines = {source["engine"] for row in rows for source in row["rows"]}
    # Coarse points measure discretization error. The final grid and its
    # independently expanded enclosure must both satisfy the analytical target.
    qualified = (not missing and len(engines) == 1 and all(r["natural"] and r["controls_pass"] for r in rows)
                 and all(records[point][0]["target_pass"] for point in points[-2:])
                 and len(differences) == len(pairs) and all(d["passes"] for d in differences))
    return dict(protocol=PROTOCOL, levels=levels, points=rows, differences=differences, missing=missing,
                qualified=qualified, limits=f.LIMITS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "run", "evaluate", "compare"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mesh", type=int, choices=MESHES, default=4)
    parser.add_argument("--levels", type=int, choices=MESHES, nargs=3, default=f.MESHES)
    parser.add_argument("--kind", choices=KINDS, default="through")
    parser.add_argument("--port", type=int, choices=(1, 2), default=1)
    parser.add_argument("--expanded", action="store_true")
    parser.add_argument("--legacy-edges", action="store_true")
    parser.add_argument("--engine", choices=("cpu", "gpu"), default="gpu")
    args = parser.parse_args()
    params = (args.mesh, args.kind, args.port, args.expanded, args.legacy_edges)
    path = case_path(args.out.resolve(), *params)
    if args.action == "prepare":
        prepare(path, *params)
        result = identity(*params)
    elif args.action == "run":
        result = run(path, *params, args.engine)
    elif args.action == "evaluate":
        result = evaluate(args.out, args.mesh, args.expanded, args.legacy_edges)[0]
    else:
        result = compare(args.out, args.levels)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
