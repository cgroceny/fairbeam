"""Opt-in ideal, single-edge series-C matching circuit (Example 5.1, p. 231).

The lumped branches use single Yee edges. The surrounding mesh is refined
independently, and a smaller geometric realization checks the ideal-circuit limit.
The PEC lower plane is the common return for this compact circuit. The study
supports an absorbing exterior and a closed PEC enclosure, with explicit
native-clock and fixed-clock cohorts.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from openEMS.physical_constants import C0
from openEMS.ports import UI_data

from tests import lmatch_fixture as lmatch

# (surrounding refinement, element length in mm, exterior padding)
CASES = {
    "n1": (1, .04, 12),
    "n2": (2, .04, 12),
    "n3": (3, .04, 12),
    "n3-air": (3, .04, 18),
    "half-n1": (1, .02, 12),
}
BRANCHES = {
    "source": ((-1, 0, 0), (-1, 0, 1), "z"),
    "series": ((-1, 0, 1), (0, 0, 1), "x"),
    "shunt": ((0, 0, 0), (0, 0, 1), "z"),
    "resistor": ((0, 0, 1), (0, 1, 1), "y"),
    "capacitor": ((0, 1, 1), (1, 1, 1), "x"),
    "return_wire": ((1, 1, 0), (1, 1, 1), "z"),
}
THREADS = 4
DURATION_S = 90e-9
FIXED_STEP_S = 18e-15
CLOCKS = ("native", "18fs")


def mesh(case):
    refinement, length, padding = CASES[case]
    low = np.r_[np.arange(-padding, 0)-1, np.linspace(-1, 0, refinement+1)[:-1]]
    high = np.r_[np.linspace(0, 1, refinement+1)[1:], np.arange(2, padding+2)]
    lines = {}
    for axis, start, stop in (("x", -1, 1), ("y", 0, 1), ("z", 0, 1)):
        left = [] if axis == "z" else start+low
        lines[axis] = length*np.unique(np.r_[left, np.arange(start, stop+1), stop+high])
    return lines


def span(name, length):
    start, stop, axis = BRANCHES[name]
    return (np.array(start)*length).tolist(), (np.array(stop)*length).tolist(), axis



def max_steps(case, clock):
    refinement, length, _ = CASES[case]
    if clock == "18fs":
        return int(np.ceil(DURATION_S/FIXED_STEP_S))
    return int(np.ceil(DURATION_S*C0*np.sqrt(3)*refinement/(length*1e-3)))


def build(case, exterior="pml", clock="native"):
    if case not in CASES:
        raise ValueError("Unknown single-edge circuit case")
    if exterior not in ("pec", "pml"):
        raise ValueError("Unknown compact-circuit exterior")
    if clock not in CLOCKS:
        raise ValueError("Unknown compact-circuit clock policy")
    _, length, _ = CASES[case]
    c = lmatch.COMPONENTS["series-c"]
    face = "PEC" if exterior == "pec" else "PML_8"
    sim = lmatch.Simulation(
        lmatch.FREQUENCIES[0], lmatch.FREQUENCIES[-1],
        boundaries=[face]*4 + ["PEC", face], excitation="dgauss",
        end_criteria_db=lmatch.END_DB, max_timesteps=max_steps(case, clock),
    )
    if clock == "18fs":
        sim.fdtd.SetTimeStep(FIXED_STEP_S)
    for axis, points in mesh(case).items():
        sim.mesh.AddLine(axis, points)
    sim.lumped_port(1, lmatch.Z0, *span("source", length), priority=5)
    sim.lumped_capacitor("series_C", c["series_C"], *span("series", length))
    sim.lumped_inductor("shunt_L", c["shunt_L"], *span("shunt", length))
    sim.lumped_resistor("load_R", lmatch.LOAD_R, *span("resistor", length))
    sim.lumped_capacitor("load_C", lmatch.LOAD_C, *span("capacitor", length))
    start, stop, _ = span("return_wire", length)
    sim.metal("return_wire").AddBox(start, stop, priority=10)
    start, stop, _ = span("resistor", length)
    sim.csx.AddProbe("load_voltage", p_type=0, weight=-1).AddBox(start, stop)
    if sim.csx.Update():
        raise ValueError("Invalid single-edge circuit geometry")
    return sim


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identity(case, exterior="pml", clock="native"):
    refinement, length, padding = CASES[case]
    grid = [len(points) for points in mesh(case).values()]
    return dict(case=case, exterior=exterior, clock=clock, element_length_mm=length, surrounding_refinement=refinement,
                padding_cells=padding, grid=grid, cells=int(np.prod(grid)),
                requested_step_s=FIXED_STEP_S if clock == "18fs" else None,
                max_timesteps=max_steps(case, clock), source_ids=lmatch.source_ids(),
                fixture_sha256=sha(__file__))


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def prepare(case, path, exterior="pml", clock="native"):
    sim = build(case, exterior, clock)
    path = Path(path)
    path.mkdir(parents=True, exist_ok=False)
    sim.fdtd.Write2XML(str(path/"input.xml"))
    write_json(path/"plan.json", {**identity(case, exterior, clock), "input_sha256": sha(path/"input.xml")})
    return sim


def run(case, path, exterior="pml", clock="native"):
    path = Path(path).resolve()
    sim = prepare(case, path, exterior, clock)
    raw = path/"raw"
    sim.run(str(raw), engine="gpu", exact=False, threads=THREADS, dump_statistics=True)
    port = sim._port_objs[0]
    freq = lmatch.FREQUENCIES
    port.CalcPort(str(raw), freq)
    load = UI_data(["load_voltage"], str(raw), freq).ui_f_val[0]
    np.savez_compressed(path/"data.npz", f=freq, v=port.uf_tot, i=port.if_tot,
                        vr=load, gamma=port.uf_ref/port.uf_inc)
    write_json(path/"report.json", dict(run=sim.run_stats))
    return read_case(case, path, exterior, clock)[0]


def read_case(case, path, exterior="pml", clock="native"):
    path = Path(path)
    plan = json.loads((path/"plan.json").read_text(encoding="utf-8"))
    expected = identity(case, exterior, clock)
    if any(plan.get(key) != value for key, value in expected.items()):
        raise ValueError("Stale single-edge fixture or source identity")
    if plan["input_sha256"] != sha(path/"input.xml"):
        raise ValueError("The retained input was changed")
    state = json.loads((path/"report.json").read_text(encoding="utf-8"))["run"]
    stats = np.loadtxt(path/"raw/openEMS_stats.txt", comments="%")
    if (stats.shape != (6,) or not np.isfinite(stats).all() or np.any(stats <= 0)
            or stats[0] != expected["cells"] or stats[2] != state["timesteps"]
            or not 0 < stats[2] <= expected["max_timesteps"]
            or (clock == "18fs" and not np.isclose(stats[1], FIXED_STEP_S, rtol=1e-12, atol=0))
            or not np.isclose(stats[3], stats[1]*stats[2], rtol=1e-10, atol=0)
            or state["grid"] != expected["grid"] or state["engine"] != "gpu"
            or state["threads"] != THREADS):
        raise ValueError("Invalid native grid, clock or engine receipt")
    dt, steps, duration, seconds = map(float, stats[1:5])
    stop = state.get("final_energy_bound_db", state.get("final_energy_db"))
    natural = bool(state["converged"] is True and state["hit_timestep_limit"] is False
                   and stop is not None and np.isfinite(stop) and stop <= lmatch.END_DB
                   and steps < expected["max_timesteps"]
                   and duration > lmatch.excitation.dgauss_duration_s(lmatch.FREQUENCIES[-1]))

    with np.load(path/"data.npz", allow_pickle=False) as data:
        freq = lmatch.FREQUENCIES
        if not np.array_equal(data["f"], freq):
            raise ValueError("Frequency grid differs")
        v, i, load, measured_gamma = (data[k] for k in ("v", "i", "vr", "gamma"))
        if (any(a.shape != freq.shape or not np.isfinite(a).all()
                for a in (v, i, load, measured_gamma))
                or not np.max(abs(i)) or np.any(abs(i) < 1e-3*np.max(abs(i)))):
            raise ValueError("Finite, well-conditioned port spectra are required")
        z = v/i
        gamma = (z-lmatch.Z0)/(z+lmatch.Z0)
        target = lmatch.reference("series-c")[0]
        target_gamma = (target-lmatch.Z0)/(target+lmatch.Z0)
        power = .5*np.real(v*np.conj(i))
        invalid_power = int(np.count_nonzero(power <= 0))
        if invalid_power:
            raise ValueError(f"Nonpositive accepted power at {invalid_power} of {len(power)} frequencies")
        if not np.allclose(gamma, measured_gamma, rtol=1e-10, atol=1e-12):
            raise ValueError("Reflection disagrees with the measured voltage and current")
        metrics = dict(z_target_rel=float(max(abs(z-target)/abs(target))),
                       gamma_target_abs=float(max(abs(gamma-target_gamma))),
                       power_rel=float(max(abs(power-.5*abs(load)**2/lmatch.LOAD_R)/power)))
    passed = natural and all(value <= lmatch.LIMITS[key] for key, value in metrics.items())
    row = dict(case=case, exterior=exterior, clock=clock, cells=expected["cells"], dt_s=dt, steps=int(steps),
               physical_s=duration, seconds=seconds, native_stop_db=stop, natural_stop=natural,
               z_center_ohm=[float(z[100].real), float(z[100].imag)],
               metrics=metrics, point_pass=passed)
    return row, z, gamma


def compare(root, exterior="pml", clock="native"):
    root = Path(root)
    target = lmatch.reference("series-c")[0]
    required = ("plan.json", "input.xml", "report.json", "data.npz", "raw/openEMS_stats.txt")
    missing = [case for case in CASES if not all((root/case/name).is_file() for name in required)]
    records = {case: read_case(case, root/case, exterior, clock) for case in CASES if case not in missing}
    pairs = [
        ("n1", "n2", "mesh"),
        ("n2", "n3", "mesh"),
        ("n3", "n3-air", "boundary"),
        ("n1", "half-n1", "mesh"),
    ]
    differences = []
    for a, b, gate in pairs:
        if a not in records or b not in records:
            continue
        left, z1, g1 = records[a]
        right, z2, g2 = records[b]
        z_change = float(max(abs(z1-z2)/abs(target)))
        gamma_change = float(max(abs(g1-g2)))
        pass_change = (z_change <= lmatch.LIMITS[f"z_{gate}_rel"]
                       and gamma_change <= lmatch.LIMITS[f"gamma_{gate}_abs"])
        same_clock = left["dt_s"] == right["dt_s"]
        differences.append(dict(cases=[a, b], z_rel=z_change, gamma_abs=gamma_change,
                                same_clock=same_clock,
                                passes=bool(pass_change and (same_clock or (clock == "native" and gate != "boundary")))))
    rows = [record[0] for record in records.values()]
    return dict(scope="ideal series-C matching circuit with single-edge elements", exterior=exterior, clock=clock,
                limits=lmatch.LIMITS, rows=rows, differences=differences, missing_cases=missing,
                qualified=not missing and all(row["point_pass"] for row in rows)
                and all(row["passes"] for row in differences))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "run", "compare"))
    parser.add_argument("--case", choices=CASES, default="n1")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--exterior", choices=("pec", "pml"), default="pml")
    parser.add_argument("--clock", choices=CLOCKS, default="native")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.case, args.out, args.exterior, args.clock)
        result = identity(args.case, args.exterior, args.clock)
    elif args.action == "run":
        result = run(args.case, args.out, args.exterior, args.clock)
    else:
        result = compare(args.out, args.exterior, args.clock)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
