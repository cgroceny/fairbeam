"""Opt-in TE101 and TE102 bulk-copper wall comparison for Example 6.3, p. 287.

Run from python/ with python -m tests.rectangular_bulk_copper_fixture.
The PEC and volume-conductor cases use matching physical cavities and clocks.
The recorded pole is a point comparison on one mesh. The early diagnostic,
native stopping check, and independent mesh comparisons have separate results.
"""

import argparse
from dataclasses import asdict, dataclass
from itertools import product
import json
import math
from pathlib import Path
import re

import numpy as np

from tests import rectangular_cavity_fixture as cavity
from tests.cavity_decay_fit import damped_pole


REFERENCE_STRETCH = 1024
WALL_SKINS = 4
CELLS_PER_SKIN = 6
WALL_EPS0 = 8.8541878128e-12
WALL_MU0 = 1 / (WALL_EPS0 * cavity.C0**2)
SHIFT_LIMIT = .02
MAX_STEPS = 125_000_000
RUN_FILES = ("native.log", "raw/openEMS_stats.txt", "raw/openEMS_run_stats.txt", "raw/u0", "raw/u1")


@dataclass(frozen=True)
class Settings:
    mode: int
    walls: str
    mesh: int = 18
    stretch: int = 1024
    edge_mu_floor: float = .09375
    timestep_fs: float = 64.
    duration_ns: float = 240.

    def __post_init__(self):
        if self.mode not in cavity.MODES or self.walls not in ("pec", "bulk"):
            raise ValueError("Use TE101 or TE102 with PEC or bulk-copper walls")
        if self.mesh not in cavity.MESHES or self.stretch not in (1024, 2048):
            raise ValueError("Use an admitted interior mesh and a declared stretch")
        if not 0 <= self.edge_mu_floor <= 1:
            raise ValueError("The exterior edge permeability floor must be between zero and one")
        if not math.isfinite(self.timestep_fs) or self.timestep_fs <= 0:
            raise ValueError("The timestep must be positive and finite")
        if not 240 <= self.duration_ns <= cavity.MAX_CAP_S * 1e9:
            raise ValueError("Use a duration between 240 and 8000 ns")
        if self.timestep < self.duration_ns / 1e9 / MAX_STEPS:
            raise ValueError(f"The excitation record is limited to {MAX_STEPS:,d} timesteps")

    @property
    def timestep(self):
        return self.timestep_fs / 1e15


def build(settings):
    ref = cavity.reference(settings.mode, "copper_sheet")
    full = np.array([ref["a_mm"], ref["b_mm"], ref["length_mm"]])
    half = full / 2
    counts = np.ceil(settings.mesh * half / min(full)).astype(int)
    dual = np.array((True, False, settings.mode == 1))
    spacing = half / (counts - .5 * dual)
    # Hold physical backing depth fixed at four skin depths of the reference face.
    omega = 2 * np.pi * cavity.F0
    admittance = cavity.SIGMA / REFERENCE_STRETCH + 1j * omega * WALL_EPS0 * REFERENCE_STRETCH
    reference_skin = 1 / np.sqrt(1j * omega * (WALL_MU0 / REFERENCE_STRETCH) * admittance).real
    skin = reference_skin * (settings.stretch / REFERENCE_STRETCH)
    depth_cells = WALL_SKINS * CELLS_PER_SKIN
    outer = -1e3 * skin / CELLS_PER_SKIN * np.arange(depth_cells, 0, -1)
    axes = [np.r_[outer, step * np.arange(count + 1)]
            for step, count in zip(spacing, counts, strict=True)]
    physical = np.array([values[-2:].mean() if on_dual else values[-1]
                         for values, on_dual in zip(axes, dual, strict=True)])
    steps = math.ceil(settings.duration_ns / 1e9 / settings.timestep)
    boundaries = ["PEC", "PMC", "PEC", "PEC", "PEC", "PMC" if settings.mode == 1 else "PEC"]
    sim = cavity.CavitySimulation(4.5e9, 5.5e9, boundaries=boundaries,
                                  end_criteria_db=cavity.END_DB, max_timesteps=steps)
    for name, values in zip("xyz", axes, strict=True):
        sim.mesh.AddLine(name, values)
    sim.fdtd.SetTimeStep(settings.timestep)
    sim.fdtd.SetNumberOfTimeSteps(steps)
    sim.fdtd.SetOverSampling(4)
    upper = np.array([values[-1] for values in axes])
    sim.dielectric("fill", cavity.ER).AddBox(np.zeros(3), upper, priority=1)
    for exterior in product((False, True), repeat=3):
        if not any(exterior):
            continue
        mask = np.asarray(exterior)
        name = "wall_" + "".join(axis for axis, ext in zip("xyz", mask, strict=True) if ext)
        lower_box = np.where(mask, outer[0], 0.)
        upper_box = np.where(mask, 0., upper)
        if settings.walls == "pec":
            material = sim.metal(name)
        else:
            # Coordinate stretch at the three faces and their intersections.
            jacobian = np.where(mask, settings.stretch, 1.)
            permeability = jacobian**2 / jacobian.prod()
            epsilon = [1 / min(np.delete(permeability, i)) for i in range(3)]
            conductivity = permeability * cavity.SIGMA
            # The optional floor affects only the exterior edge and corner tensors.
            if sum(exterior) >= 2:
                permeability = np.maximum(permeability, settings.edge_mu_floor)
            material = sim.csx.AddMaterial(name)
            material.SetIsotropy(False)
            material.SetMaterialProperty(mue=permeability.tolist(), epsilon=epsilon,
                                         kappa=conductivity.tolist())
        material.AddBox(lower_box, upper_box, priority=2)
    source = sim.csx.AddExcitation("mode_source", exc_type=0, exc_val=[0., 1., 0.])
    source.SetWeightFunction(["0", f"sin(pi*x/{full[0]:.17g})*sin({settings.mode}*pi*z/{full[2]:.17g})", "0"])
    source.AddBox(np.zeros(3), physical)
    for name, (x, z) in enumerate(((full[0] / 3, full[2] / (3 * settings.mode)),
                                   (full[0] / 5, full[2] / (4 * settings.mode)))):
        x = float(axes[0][np.argmin(abs(axes[0] - x))])
        z = float(axes[2][np.argmin(abs(axes[2] - z))])
        sim.csx.AddProbe(f"u{name}", p_type=0).AddBox([x, 0., z], [x, physical[1], z])
    if sim.csx.Update():
        raise ValueError("The cavity geometry failed CSXCAD's checks")
    return sim, dict(settings=asdict(settings), grid=list(map(len, axes)), steps=steps,
                     interior_spacing_mm=spacing.tolist(), physical_half_mm=physical.tolist(),
                     reference=ref)


def write_input(settings, path):
    sim, plan = build(settings)
    path.mkdir(parents=True, exist_ok=False)
    sim.fdtd.Write2XML(str(path / "input.xml"))
    plan["input_sha256"] = cavity.sha(path / "input.xml")
    cavity.save(path / "plan.json", plan)
    return sim, plan


def acquire(settings, path, engine):
    path = path.resolve()
    sim, plan = write_input(settings, path)
    operator, _ = build(settings)
    operator.fdtd.SetTimeStep(0.)
    operator.fdtd.SetNumberOfTimeSteps(1024)
    operator.max_timesteps = 1024
    setup = operator.run(str(path / "operator"), engine="cpu", threads=cavity.THREADS,
                         exact=False, setup_only=True)
    cavity.save(path / "operator.json", setup)
    if (setup.get("grid") != plan["grid"] or setup.get("energy_trace") or "timesteps" in setup
            or not 0 < settings.timestep <= .97 * setup.get("timestep_s", 0.)):
        raise ValueError("The requested clock does not fit the native operator's measured limit")
    log = path / "native.log"
    with log.open("x", encoding="utf-8") as stream:
        def record(line, _emit):
            print(line, file=stream)

        report = sim.run(str(path / "raw"), engine=engine, threads=cavity.THREADS, echo=True,
                         exact=engine == "cpu", dump_statistics=True, on_output_line=record)
    if report.get("engine") != engine or report.get("threads") != cavity.THREADS:
        raise ValueError("The acquisition must use the selected engine and four threads")
    receipt = {name: cavity.sha(path / name) for name in RUN_FILES}
    cavity.save(path / "run.json", dict(run=report, plan_sha256=cavity.sha(path / "plan.json"),
                                       sha256=receipt))


def measure(path):
    plan = json.loads((path / "plan.json").read_bytes())
    report = json.loads((path / "run.json").read_bytes())
    if (cavity.sha(path / "input.xml") != plan["input_sha256"]
            or cavity.sha(path / "plan.json") != report["plan_sha256"]
            or set(report["sha256"]) != set(RUN_FILES)
            or any(cavity.sha(path / name) != report["sha256"][name] for name in RUN_FILES)):
        raise ValueError("The retained cavity inputs or fields changed")
    settings = Settings(**plan["settings"])
    raw = path / "raw"
    native = np.loadtxt(raw / "openEMS_stats.txt", comments="%")
    elapsed = float(native[3])
    run = report["run"]
    if (native[0] != math.prod(plan["grid"]) or run["grid"] != plan["grid"]
            or not math.isclose(native[1], settings.timestep, rel_tol=1e-10)
            or not 0 < native[2] == run["timesteps"] <= plan["steps"]
            or not math.isclose(elapsed, native[2] * native[1], rel_tol=5e-6)
            or run["threads"] != cavity.THREADS):
        raise ValueError("The native size or timing differs from the prepared model")
    end_db = run.get("final_energy_db", run.get("final_energy_bound_db", 0.))
    natural = bool(run["converged"] and native[2] < plan["steps"] and end_db <= cavity.END_DB)
    windows = cavity.WINDOWS
    if settings.walls == "bulk" and elapsed >= 1.1e-6:
        starts = (.32e-6, .46 * elapsed, .84 * elapsed)
        windows += tuple((start, start + .16e-6) for start in starts)
    fits = []
    left, right = [np.loadtxt(raw / f"u{index}", comments="%", ndmin=2) for index in range(2)]
    if not np.array_equal(left[:, 0], right[:, 0]):
        raise ValueError("The voltage probes must use the same native sample clock")
    for lo, hi in windows:
        early = hi <= cavity.WINDOWS[-1][1]
        for t, u in (left.T, right.T):
            if t[0] > lo or t[-1] < hi:
                raise ValueError("A prescribed ring-down window is incomplete")
            take = (t >= lo) & (t < hi)
            fits.append(damped_pole(t[take], u[take]) | dict(window_s=[lo, hi], early=early))
    early_fits = [pole for pole in fits if pole["early"]]
    frequency = float(np.mean([pole["f_hz"] for pole in early_fits]))
    q = None
    energy = None
    if settings.walls == "bulk" and all(pole["q"] is not None for pole in early_fits):
        q = float(np.mean([pole["q"] for pole in early_fits]))
        energy = measure_energy(path, run, native[1], frequency, q, natural)
    return plan, dict(frequency_hz=frequency, q=q, elapsed_field_s=elapsed,
                      solver_wall_s=float(native[4]), natural_stop=natural, final_energy_db=end_db,
                      native_cells=int(native[0]), pole_fits=fits, energy=energy)


def measure_energy(path, run, dt, frequency, q, natural):
    log = (path / "native.log").read_text(encoding="utf-8", errors="replace")
    if run["engine"] == "gpu" and "v0.37.0-beta1+gpu" in log:
        interval = re.search(r"Nyquist rate:\s+(\d+) timesteps", log)
        stride = max(int(interval[1]), 100) if interval else None
    else:
        interval = re.search(r"Exact-endcriteria: evaluating the end criteria every (\d+) timestep", log)
        stride = int(interval[1]) if interval else None
    if not stride:
        return dict(fit=None, reason="The native energy sample cadence could not be established")
    raw = np.loadtxt(path / "raw/openEMS_run_stats.txt", comments="%", ndmin=2)
    progress = raw[:, 1].astype(np.int64)
    if (not np.array_equal(progress, raw[:, 1])
            or not np.array_equal(progress, [row["timestep"] for row in run["energy_trace"]])):
        raise ValueError("The raw energy progress steps disagree with the captured native log")
    # The most recent sampled energy is reported on the later progress step.
    clock = progress // stride * stride * dt
    values = raw[:, 3]
    use = (clock >= 20e-9) & (values > 0)
    if natural and np.any(use):
        level = values / np.max(values[use])
        use &= (level <= .1) & (level >= 1e-6)
    try:
        fit = cavity.energy_decay(clock[use], values[use], frequency, phase_corrected=True)
    except ValueError as failure:
        return dict(fit=None, reason=str(failure))
    return dict(fit=fit, sample_stride_steps=stride, relative_q_difference=abs(fit["q"] / q - 1.))


def compare(pec, copper):
    baseline, empty = measure(pec)
    candidate, filled = measure(copper)
    left, right = Settings(**baseline["settings"]), Settings(**candidate["settings"])
    # The long conductor window can be compared with the same early PEC windows.
    keys = ("mode", "mesh", "stretch", "timestep_fs")
    if (left.walls != "pec" or right.walls != "bulk"
            or any(getattr(left, k) != getattr(right, k) for k in keys)
            or baseline["grid"] != candidate["grid"]):
        raise ValueError("The PEC and copper data must use a matched cavity, mesh and timestep")
    source = cavity.reference(left.mode, "copper_sheet", frequency=empty["frequency_hz"])
    q_reference = source["q_unloaded"]
    shift_reference = -empty["frequency_hz"] / (2 * q_reference)
    delta = filled["frequency_hz"] - empty["frequency_hz"]
    point_errors = dict(q=None if filled["q"] is None else abs(filled["q"] / q_reference - 1.),
                        shift=abs(delta / shift_reference - 1.))
    limits = dict(q=cavity.GATES["q_target"], shift=SHIFT_LIMIT)
    point_checks = {name: error is not None and error <= limits[name]
                    for name, error in point_errors.items()}
    return dict(pec=empty, bulk=filled, frequency_shift_hz=delta, q_reference=q_reference,
                shift_reference_hz=shift_reference, relative_errors=point_errors,
                point_limits=limits, point_checks=point_checks, qualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "run"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--out", type=Path, required=True)
        cmd.add_argument("--mode", type=int, choices=cavity.MODES, required=True)
        cmd.add_argument("--walls", choices=("pec", "bulk"), required=True)
        cmd.add_argument("--mesh", type=int, choices=cavity.MESHES, default=18)
        cmd.add_argument("--stretch", type=int, choices=(1024, 2048), default=1024)
        cmd.add_argument("--edge-mu-floor", type=float, default=.09375)
        cmd.add_argument("--timestep-fs", type=float, default=64.)
        cmd.add_argument("--duration-ns", type=float, default=240.)
        if name == "run":
            cmd.add_argument("--engine", choices=("cpu", "gpu"), default="gpu")
    compare_cmd = commands.add_parser("compare")
    compare_cmd.add_argument("--pec", type=Path, required=True)
    compare_cmd.add_argument("--bulk", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "compare":
        print(json.dumps(compare(args.pec, args.bulk), indent=2, allow_nan=False))
        return
    settings = Settings(args.mode, args.walls, args.mesh, args.stretch, args.edge_mu_floor,
                        args.timestep_fs, args.duration_ns)
    if args.command == "run":
        acquire(settings, args.out, args.engine)
    else:
        _, plan = write_input(settings, args.out)
        print(json.dumps(plan, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
