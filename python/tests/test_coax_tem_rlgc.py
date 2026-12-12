"""Opt-in 2 GHz annular TEM line comparison using Fairbeam's openEMS runtime.

From python/ in the native environment, run each --fdtd case in a fresh
directory outside Git. Run the cases serially, then use --compare.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import unittest

import numpy as np
from CSXCAD import ContinuousStructure
from openEMS.physical_constants import C0, EPS0, MUE0

from fairbeam.excitation import dgauss_duration_s
from fairbeam.simulation import Simulation


FREQUENCY_HZ = 2e9
DRIVE_MAX_HZ = 3.15e9
OMEGA = 2 * np.pi * FREQUENCY_HZ
INNER_MM, OUTER_MM, ER, LOSS_TANGENT = 1., 3., 2.55, .01
DZ_MM, PROBE_SPACING_MM = 1.5, 15.
PML_CLEARANCE_CELLS = 18
MAX_TIME_S, END_DB, THREADS = 7.5e-9, -72., 2
MESHES, MATERIALS = (8, 12, 16), ("pec", "dielectric")
CASES = {f"n{mesh}-{material}": (mesh, material, False)
         for mesh in MESHES for material in MATERIALS}
CASES.update({f"n16-{material}-wide": (16, material, True) for material in MATERIALS})
LIMITS = {"target": .008, "mesh": .005, "enclosure": .002, "probe_spread": .001}


def reference(material):
    ratio = math.log(OUTER_MM / INNER_MM)
    capacitance = 2 * np.pi * EPS0 * ER / ratio
    inductance = MUE0 * ratio / (2 * np.pi)
    conductance = OMEGA * capacitance * LOSS_TANGENT if material == "dielectric" else 0.
    series = 1j * OMEGA * inductance
    shunt = conductance + 1j * OMEGA * capacitance
    return np.array([np.sqrt(series * shunt), np.sqrt(series / shunt),
                     inductance, capacitance, conductance])


def grid(mesh, expanded):
    dr = (OUTER_MM - INNER_MM) / mesh
    r = INNER_MM + dr * np.arange(-2, mesh + 3)
    r[2], r[mesh + 2] = INNER_MM, OUTER_MM
    phi = np.linspace(0., 2 * np.pi, 5)
    extra = PML_CLEARANCE_CELLS if expanded else 0
    z = DZ_MM * np.arange(-30 - extra, 70 + extra)
    dt = .55e-3 / (C0 * math.sqrt(dr**-2 + (r[0] * phi[1])**-2 + DZ_MM**-2))
    return r, phi, z, dt


def voltage_planes():
    return PROBE_SPACING_MM * np.arange(1, 6)


def probe_radii(mesh, r):
    return {ordinal: (r[2 + ordinal] + r[3 + ordinal]) / 2
            for ordinal in (mesh // 4, 3 * mesh // 4)}


def build(case):
    mesh, material, expanded = CASES[case]
    r, phi, z, dt = grid(mesh, expanded)
    steps = math.ceil(MAX_TIME_S / dt)
    sim = Simulation(.9e9, DRIVE_MAX_HZ, boundaries=["PEC"] * 4 + ["PML_8"] * 2,
                     end_criteria_db=END_DB, max_timesteps=steps)
    csx = ContinuousStructure(CoordSystem=1)
    sim.fdtd.SetCSX(csx)
    sim.csx, sim.mesh = csx, csx.GetGrid()
    sim.mesh.SetDeltaUnit(sim.unit)
    sim.mesh.SetMeshType(1)
    sim.fdtd.SetCoordSystem(1)
    for axis, lines in zip("xyz", (r, phi, z), strict=True):
        sim.mesh.AddLine(axis, lines)
    sim.fdtd.SetTimeStep(dt)
    sim.fdtd.SetOverSampling(10)
    loss = LOSS_TANGENT if material == "dielectric" else 0.
    fill = sim.dielectric("homogeneous_dielectric", ER, tan_d=loss, tan_d_freq=FREQUENCY_HZ)
    fill.AddBox([r[0], 0., z[0]], [r[-1], phi[-1], z[-1]], priority=1)
    sim.metal("inner_pec").AddBox([r[0], 0., z[0]], [INNER_MM, phi[-1], z[-1]], priority=10)
    sim.metal("outer_pec").AddBox([OUTER_MM, 0., z[0]], [r[-1], phi[-1], z[-1]], priority=10)
    source = csx.AddExcitation("coaxial_tem_source", exc_type=0, exc_val=[1., 0., 0.])
    source.SetWeightFunction([f"{INNER_MM:.17g}/rho", "0", "0"])
    source.AddBox([INNER_MM, 0., 0.], [OUTER_MM, phi[-1], 0.])
    planes = voltage_planes()
    radii = probe_radii(mesh, r)
    for index, plane in enumerate(planes):
        csx.AddProbe(f"u{index}", p_type=0).AddBox(
            [INNER_MM, phi[1], plane], [OUTER_MM, phi[1], plane])
        if 0 < index < len(planes) - 1:
            for ordinal, radius in radii.items():
                for name, offset in (("low", -.5), ("high", .5)):
                    point = [radius, phi[1], plane + offset * DZ_MM]
                    csx.AddProbe(f"field_{index}_{ordinal}_{name}", p_type=3).AddBox(point, point)
    return sim


def phasor(path, dt, steps, *, magnetic=False):
    data = np.loadtxt(path, comments="%")
    if (data.ndim != 2 or len(data) < 3 or data.shape[1] <= (2 if magnetic else 1)
            or not np.isfinite(data).all()):
        raise ValueError(f"Expected a finite voltage or magnetic time history in {path}")
    t = data[:, 0]
    samples = data[:, 2 if magnetic else 1]
    gaps = np.diff(t)
    peak = np.max(np.abs(samples))
    start = dt / 2 if magnetic else 0.
    if (gaps[0] <= 0 or not np.allclose(gaps, gaps[0], rtol=3e-5, atol=0)
            or abs(t[0] - start) > 1e-4 * dt
            or not -2 * dt <= steps * dt - t[-1] <= gaps[0] + 3 * dt
            or peak <= 0.):
        raise ValueError(f"Incomplete or incompatible probe time history in {path}")
    tail = max(np.max(np.abs(samples[-max(3, len(t) // 20):])) / peak, 1e-100)
    if 20 * np.log10(tail) > -56.:
        raise ValueError(f"Terminal probe window exceeds -56 dB in {path}")
    return np.exp(-1j * OMEGA * t) @ samples * gaps[0]


def measured_line(raw, mesh, r, dt, steps):
    voltage = np.array([phasor(raw / f"u{i}", dt, steps) for i in range(5)])
    spacing = PROBE_SPACING_MM * 1e-3
    # Equal-spaced voltage samples satisfy this identity for any mixture
    # of the forward and reflected waves on a uniform line.
    waves = np.arccosh((voltage[:-2] + voltage[2:]) / (2 * voltage[1:-1])) / spacing
    gamma = np.mean(np.where(waves.imag < 0, -waves, waves))
    impedances = []
    radii = probe_radii(mesh, r)
    dual_correction = np.cosh(gamma * DZ_MM * .5e-3)
    for i in range(1, len(voltage) - 1):
        forward_difference = (voltage[i - 1] - voltage[i + 1]) / (2 * np.sinh(gamma * spacing))
        for ordinal, radius in radii.items():
            fields = [phasor(raw / f"field_{i}_{ordinal}_{tag}", dt, steps, magnetic=True)
                      for tag in ("low", "high")]
            current = 2 * np.pi * radius * 1e-3 * np.mean(fields) / dual_correction
            impedances.append(forward_difference / current)
    impedance = np.mean(impedances)
    series, shunt = gamma * impedance, gamma / impedance
    values = np.array([gamma, impedance, series.imag / OMEGA, shunt.imag / OMEGA, shunt.real])
    if not np.isfinite(values).all() or impedance.real <= 0.:
        raise ValueError("Invalid TEM propagation or voltage/current orientation")
    return values, float(np.max(np.abs(np.asarray(impedances) - impedance)))


def stop_time(native, axes, requested_dt):
    r, phi, z = axes
    dt, steps, source_steps = (native.get(key) for key in ("timestep_s", "timesteps", "excitation_timesteps"))
    energies = [native[key] for key in ("final_energy_db", "final_energy_bound_db") if key in native]
    if (not isinstance(dt, (int, float)) or not math.isclose(dt, requested_dt, rel_tol=5e-6)
            or type(steps) is not int or type(source_steps) is not int
            or not 0 < source_steps < steps < math.ceil(MAX_TIME_S / requested_dt)
            or abs(source_steps - round(dgauss_duration_s(DRIVE_MAX_HZ) / dt)) > 1
            or native.get("grid") != [len(r), len(phi) - 1, len(z)]
            or native.get("threads") != THREADS or native.get("engine") != "cpu"
            or native.get("exact_endcriteria") is not True or native.get("converged") is not True
            or native.get("hit_timestep_limit") is not False or not energies
            or any(not math.isfinite(db) or db > END_DB for db in energies)):
        raise ValueError("Expected a complete source and a natural -72 dB native stop")
    return dt, steps


def input_hash(path):
    return hashlib.sha256((path / "input.xml").read_bytes()).hexdigest()


def read_case(case, root):
    path = root / case
    report = json.loads((path / "report.json").read_text(encoding="utf-8"))
    if report["case"] != case or report["input_sha256"] != input_hash(path):
        raise ValueError(f"Mismatched fixture or input file in {path}")
    mesh, _, expanded = CASES[case]
    r, phi, z, requested_dt = grid(mesh, expanded)
    dt, steps = stop_time(report["native"], (r, phi, z), requested_dt)
    return measured_line(path / "raw", mesh, r, dt, steps)


def run_case(case, root):
    path = (root / case).resolve()
    path.mkdir(parents=True, exist_ok=False)
    sim = build(case)
    sim.fdtd.Write2XML(str(path / "input.xml"))
    native = sim.run(str(path / "raw"), threads=THREADS, exact=True, engine="cpu")
    record = {"case": case, "input_sha256": input_hash(path), "native": native}
    (path / "report.json").write_text(json.dumps(record, indent=2, allow_nan=False), encoding="utf-8")
    read_case(case, root)


def compare(root):
    results = {}
    for material in MATERIALS:
        measured = [read_case(f"n{mesh}-{material}", root) for mesh in MESHES]
        measured.append(read_case(f"n16-{material}-wide", root))
        values, spreads = zip(*measured, strict=True)
        target = reference(material)
        scales = abs(target)
        if material == "pec":
            scales[-1] = OMEGA * scales[-2]
        values = np.asarray(values)
        errors = abs(values[2] - target) / scales
        if material == "dielectric":
            errors = np.append(errors, abs(values[2, 0].real / target[0].real - 1.))
        maxima = {"target": float(errors.max()),
                  "mesh": (abs(np.diff(values[:3], axis=0)) / scales).max(axis=1).tolist(),
                  "enclosure": float(max(abs(values[3] - values[2]) / scales)),
                  "probe_spread": float(max(spreads) / abs(target[1]))}
        gates = {name: bool(np.max(error) <= LIMITS[name]) for name, error in maxima.items()}
        results[material] = dict(fine=[[v.real, v.imag] for v in values[2]],
                                 reference=[[v.real, v.imag] for v in target],
                                 relative_errors=maxima, gates=gates)
    return dict(frequency_hz=FREQUENCY_HZ, results=results,
                qualified_scope=all(all(row["gates"].values()) for row in results.values()))


class CoaxTEMLineTests(unittest.TestCase):
    def test_reference_from_independent_tem_relations(self):
        pec = reference("pec")
        phase_expected = OMEGA * math.sqrt(ER) / C0
        impedance_expected = math.sqrt(MUE0 / (EPS0 * ER)) * math.log(3.) / (2 * np.pi)
        np.testing.assert_allclose(pec[:2], [1j * phase_expected, impedance_expected])
        dielectric = reference("dielectric")
        self.assertAlmostEqual(dielectric[4].real / (OMEGA * dielectric[3].real), LOSS_TANGENT)
        self.assertGreater(dielectric[0].real, 0.)

    def test_axial_control_preserves_mesh_and_measurement_planes(self):
        r, phi, z, dt = grid(16, False)
        re, pe, ze, dte = grid(16, True)
        np.testing.assert_array_equal(r, re)
        np.testing.assert_array_equal(phi, pe)
        np.testing.assert_array_equal(z, ze[PML_CLEARANCE_CELLS:-PML_CLEARANCE_CELLS])
        self.assertEqual(dt, dte)
        self.assertEqual(probe_radii(16, r), probe_radii(16, re))

    def test_native_admission_refuses_capped_or_incomplete_source(self):
        r, phi, z, dt = grid(8, False)
        pulse = round(dgauss_duration_s(DRIVE_MAX_HZ) / dt)
        native = dict(timestep_s=dt, timesteps=5000, excitation_timesteps=pulse, threads=THREADS,
                      grid=[len(r), len(phi) - 1, len(z)], exact_endcriteria=True, engine="cpu",
                      hit_timestep_limit=False, converged=True, final_energy_bound_db=END_DB)
        self.assertEqual(stop_time(native, (r, phi, z), dt), (dt, 5000))
        for change in ({"hit_timestep_limit": True}, {"excitation_timesteps": 5001},
                       {"final_energy_bound_db": -71.}, {"exact_endcriteria": False}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                stop_time({**native, **change}, (r, phi, z), dt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--fdtd", choices=CASES)
    action.add_argument("--compare", action="store_true")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.fdtd:
        run_case(args.fdtd, args.out)
    else:
        result = compare(args.out)
        print(json.dumps(result, indent=2, allow_nan=False))
        raise SystemExit(0 if result["qualified_scope"] else 1)
