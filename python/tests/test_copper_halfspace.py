"""Opt-in one-frequency bulk-copper reflection and skin-depth comparison.

From python, use python -m tests.test_copper_halfspace --fdtd n4 --out <directory>.
Repeat for n6, n8, and n8-deep. Then use --compare with the same root.
Ordinary unittest discovery runs the analytical and input checks only.
"""

import argparse
import json
import math
from pathlib import Path
import re
import unittest

import numpy as np
from openEMS.physical_constants import C0, EPS0, MUE0

from fairbeam.simulation import Simulation
from tests.microstrip_dispersion_fixture import graded


FREQUENCY = 1e9
OMEGA = 2 * math.pi * FREQUENCY
SIGMA = 5.813e7
AIR_IMPEDANCE = math.sqrt(MUE0 / EPS0)
GAMMA = complex(np.sqrt(1j * OMEGA * MUE0 * (SIGMA + 1j * OMEGA * EPS0)))
METAL_IMPEDANCE = 1j * OMEGA * MUE0 / GAMMA
SKIN_MM = 1e3 / GAMMA.real
# Cells per skin depth, metal depth in skin depths, and time cap in seconds.
CASES = {"n4": (4, 12, 24e-9), "n6": (6, 12, 48e-9),
         "n8": (8, 12, 48e-9), "n8-deep": (8, 18, 48e-9)}
END_DB = -74.0
TARGET = {"skin": .02, "gamma": .02, "impedance": .02, "transmission": .05, "reflection": .002}
MESH = {"skin": .015, "gamma": .015, "impedance": .015, "transmission": .03, "reflection": .0007}
DEPTH = {"skin": .01, "gamma": .01, "impedance": .01, "transmission": .01, "reflection": .0002}
AIR_PLANES = {"air_outer": -75., "air_inner": -37.5}
PROBE_INDEX = re.compile(r"-> \[(\d+),(\d+),(\d+)\]")


def grid(case):
    samples, depth, _ = CASES[case]
    dz = SKIN_MM / samples
    air = -graded(30., dz, 2.5)[::-1]
    z = np.r_[np.arange(-430., -30., 2.5), air, np.arange(1, depth * samples + 1) * dz]
    xy = np.linspace(-4., 4., 3)
    dt = .8 * min(np.min(np.diff(z)), np.min(np.diff(xy))) * 1e-3 / C0
    return xy, z, dt


def probes(z):
    positions = dict(AIR_PLANES)
    positions.update({f"cu_{i}": i * SKIN_MM for i in (1, 2, 3)})
    result = {}
    for station, axial in positions.items():
        i = int(np.argmin(abs(z - axial)))
        if not math.isclose(z[i], axial, abs_tol=1e-10, rel_tol=0):
            raise ValueError(f"Missing anchored probe plane for {station}")
        result[f"{station}_e"] = (2, z[i])
        result[f"{station}_h_minus"] = (3, (z[i-1] + z[i]) / 2)
        result[f"{station}_h_plus"] = (3, (z[i+1] + z[i]) / 2)
    return result


def air_ramp():
    low, high = -430., -335.
    optical_depth = 5.
    scale = 4 * optical_depth / ((high - low) * 1e-3)
    nodes = np.linspace(low, high, 20)
    for start, stop in zip(nodes[:-1], nodes[1:]):
        alpha = scale * ((high - (start + stop) / 2) / (high - low)) ** 3
        yield start, stop, float(EPS0 * C0 * alpha), float(MUE0 * C0 * alpha)


def build(case):
    xy, z, dt = grid(case)
    count = math.ceil(CASES[case][2] / dt)
    sim = Simulation(.75e9, 1.7e9, boundaries=["PMC", "PMC", "PEC", "PEC", "MUR", "PEC"],
                     end_criteria_db=END_DB, max_timesteps=count)
    for axis, lines in zip("xyz", (xy, xy, z)):
        sim.mesh.AddLine(axis, lines)
    sim.fdtd.SetTimeStep(dt)
    sim.fdtd.SetOverSampling(12)
    sim.csx.AddMaterial("bulk_copper", epsilon=1., mue=1., kappa=SIGMA).AddBox(
        [xy[0], xy[0], 0.], [xy[-1], xy[-1], z[-1]], priority=1)
    sim.csx.AddExcitation("air_source", exc_type=0, exc_val=[0., 1., 0.]).AddBox(
        [xy[0], xy[0], -245.], [xy[-1], xy[-1], -245.])
    for name, (kind, plane) in probes(z).items():
        transverse = 0. if kind == 2 else 2.
        point = [transverse, transverse, plane]
        sim.csx.AddProbe(name, p_type=kind).AddBox(point, point)
    # Equal electric and magnetic loss rates preserve the normal-incidence
    # impedance in the incident air. The lossy ramp occupies fixed grid cells.
    for index, (start, stop, kappa, sigma) in enumerate(air_ramp()):
        sim.csx.AddMaterial(f"matched_air_{index}", epsilon=1., mue=1., kappa=kappa, sigma=sigma).AddBox(
            [xy[0], xy[0], start], [xy[-1], xy[-1], stop], priority=2)
    return sim


def phasor(path, z, kind, plane, dt, steps):
    with path.open(encoding="utf-8") as stream:
        next(stream)
        first, last = (PROBE_INDEX.search(next(stream)) for _ in range(2))
    if not first or not last or first.groups() != last.groups():
        raise ValueError(f"Expected a single native point in {path}")
    index = int(first[3])
    magnetic = kind == 3
    if index >= len(z) - int(magnetic):
        raise ValueError(f"Probe index outside the grid in {path}")
    actual = (z[index] + z[index+1]) / 2 if magnetic else z[index]
    if not math.isclose(actual, plane, abs_tol=1e-10, rel_tol=0):
        raise ValueError(f"Incorrect native Yee plane in {path}")
    data = np.loadtxt(path, comments="%", ndmin=2)
    if data.shape[1] != 4 or len(data) < 8 or not np.isfinite(data).all():
        raise ValueError(f"Missing finite samples in {path}")
    t, values = data[:, 0], data[:, 1 if magnetic else 2]
    cadence = np.diff(t)
    if (cadence[0] <= 0 or not np.allclose(cadence, cadence[0], rtol=2e-5, atol=0)
            or abs(t[0] - (dt / 2 if magnetic else 0.)) > dt * 2e-5
            or not -dt <= steps * dt - t[-1] <= cadence[0] + 2 * dt):
        raise ValueError(f"Invalid field clock in {path}")
    peak, tail = np.max(abs(values)), np.max(abs(values[-max(3, len(values)//20):]))
    if peak <= 1e-60 or tail > peak * 10 ** (-54 / 20):
        raise ValueError(f"Missing or insufficiently settled fields in {path}")
    return np.dot(np.exp(-1j * OMEGA * t), values) * cadence[0]


def quantities(spectra, positions, samples):
    distance = SKIN_MM * 1e-3
    e = np.array([spectra[f"cu_{i}_e"] for i in (1, 2, 3)])
    gamma_pairs = -np.log(e[1:] / e[:-1]) / distance
    gamma = gamma_pairs.mean()
    h = np.array([spectra[f"cu_{i}_h_minus"] + spectra[f"cu_{i}_h_plus"] for i in (1, 2, 3)])
    h /= 2 * np.cosh(gamma * distance / (2 * samples))
    impedance = -e / h
    surface_e = np.mean(e * np.exp(gamma * distance * np.arange(1, 4)))
    reflected, transmitted = [], []
    for station, plane in AIR_PLANES.items():
        e_air = spectra[f"{station}_e"]
        h_air = spectra[f"{station}_h_minus"] + spectra[f"{station}_h_plus"]
        width = positions[f"{station}_h_plus"][1] - positions[f"{station}_h_minus"][1]
        beta = OMEGA / C0
        h_air /= 2 * np.cos(beta * width * 1e-3 / 2)
        phase = np.exp(-1j * beta * abs(plane) * 1e-3)
        incoming = (e_air - AIR_IMPEDANCE * h_air) * phase / 2
        outgoing = (e_air + AIR_IMPEDANCE * h_air) * phase.conjugate() / 2
        reflected.append(outgoing / incoming)
        transmitted.append(surface_e / incoming)
    return {"skin": 1e6 / gamma.real, "gamma": gamma, "impedance": impedance,
            "reflection": np.array(reflected), "transmission": np.array(transmitted)}, gamma_pairs


def read(case, root):
    path = root / case
    xy, z, dt = grid(case)
    run = json.loads((path / "report.json").read_text(encoding="utf-8"))["native"]
    energy = [run[key] for key in ("final_energy_db", "final_energy_bound_db") if key in run]
    steps = run["timesteps"]
    if (run["grid"] != [len(xy), len(xy), len(z)] or run["engine"] != "cpu" or run["threads"] != 1
            or not run["exact_endcriteria"] or not run["converged"] or run["hit_timestep_limit"]
            or not 0 < run["excitation_timesteps"] < steps < math.ceil(CASES[case][2] / dt)
            or not math.isclose(run["timestep_s"], dt, rel_tol=5e-6)
            or not energy or any(not math.isfinite(db) or db > END_DB for db in energy)):
        raise ValueError(f"Expected a complete source and a natural native stop in {path}")
    positions = probes(z)
    fields = {name: phasor(path / "raw" / name, z, kind, plane, dt, steps)
              for name, (kind, plane) in positions.items()}
    values, pairs = quantities(fields, positions, CASES[case][0])
    return values, float(abs(pairs[0] - pairs[1]) / abs(GAMMA))


def compare(root):
    records = [read(case, root) for case in CASES]
    values, spread = zip(*records, strict=True)
    reference = {"skin": SKIN_MM * 1e3, "gamma": GAMMA, "impedance": METAL_IMPEDANCE,
                 "reflection": (METAL_IMPEDANCE - AIR_IMPEDANCE) / (METAL_IMPEDANCE + AIR_IMPEDANCE),
                 "transmission": 2 * METAL_IMPEDANCE / (METAL_IMPEDANCE + AIR_IMPEDANCE)}

    def errors(a, b):
        return {key: float(np.max(abs(a[key] - b[key])) / (1 if key == "reflection" else abs(reference[key])))
                for key in reference}

    target = errors(values[2], reference)
    mesh = [errors(values[0], values[1]), errors(values[1], values[2])]
    depth = errors(values[2], values[3])

    def passes(values, limits):
        return all(math.isfinite(value) and value <= limits[key] for key, value in values.items())

    gates = {"target": passes(target, TARGET) and spread[2] <= .005,
             "mesh": all(passes(row, MESH) for row in mesh), "depth": passes(depth, DEPTH)}
    return {"target_errors": target, "mesh_changes": mesh, "depth_changes": depth,
            "probe_pair_spread": list(spread), "skin_um": [value["skin"] for value in values],
            "gates": gates, "qualified_scope": all(gates.values())}


def run_case(case, root):
    path = (root / case).resolve()
    path.mkdir(parents=True, exist_ok=False)
    sim = build(case)
    sim.fdtd.Write2XML(str(path / "input.xml"))
    native = sim.run(str(path / "raw"), threads=1, exact=True, engine="cpu")
    (path / "report.json").write_text(json.dumps({"native": native}, indent=2, allow_nan=False), encoding="utf-8")
    read(case, root)


class CopperHalfSpaceTest(unittest.TestCase):
    def test_skin_impedance_and_passive_interface(self):
        skin_limit = math.sqrt(2 / (OMEGA * MUE0 * SIGMA))
        self.assertAlmostEqual(SKIN_MM / (1e3 * skin_limit), 1., places=8)
        resistance = math.sqrt(OMEGA * MUE0 / (2 * SIGMA))
        self.assertAlmostEqual(abs(METAL_IMPEDANCE / (resistance * (1 + 1j)) - 1), 0., places=8)
        self.assertLess(abs((METAL_IMPEDANCE - AIR_IMPEDANCE) / (METAL_IMPEDANCE + AIR_IMPEDANCE)), 1.)

    def test_depth_control_keeps_interface_and_probe_lines(self):
        _, nominal, dt = grid("n8")
        _, extended, dt_extended = grid("n8-deep")
        np.testing.assert_array_equal(nominal, extended[:len(nominal)])
        self.assertEqual(dt, dt_extended)
        self.assertEqual(probes(nominal), probes(extended))

    def test_air_ramp_uses_matched_rates_on_existing_planes(self):
        _, z, _ = grid("n4")
        for low, high, kappa, sigma in air_ramp():
            self.assertIn(low, z)
            self.assertIn(high, z)
            self.assertLess(high, -245.)
            self.assertAlmostEqual(1., kappa * MUE0 / (sigma * EPS0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fdtd", choices=CASES)
    mode.add_argument("--compare", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.fdtd:
        run_case(args.fdtd, args.out)
    else:
        result = compare(args.out)
        print(json.dumps(result, indent=2, allow_nan=False))
        if not result["qualified_scope"]:
            raise SystemExit(1)
