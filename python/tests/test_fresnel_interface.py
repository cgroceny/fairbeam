"""Opt-in TE/TM reflection check for a planar dielectric interface.

From python, run the unit checks with python -m unittest tests.test_fresnel_interface.
Use python -m tests.test_fresnel_interface --fdtd n12 --out <new external directory>,
then repeat with n18, n24, and n24-enclosure at the same output root.
Use --compare with that root to check the published convergence limits.
"""

import argparse
import json
import math
from pathlib import Path
import re
import unittest

import numpy as np
from openEMS.physical_constants import C0

from fairbeam.simulation import Simulation


FREQUENCY = 3e9
RELATIVE_PERMITTIVITY = 2.55
ANGLE = math.pi / 4
END_DB = -70.0
CASES = {"n12": (12, 0), "n18": (18, 0), "n24": (24, 0), "n24-enclosure": (24, 16)}
POLARIZATIONS = ("te", "tm")
MATERIALS = ("through", "interface")
LIMITS = {
    "reflection_target_abs": 0.0075, "reflection_mesh_abs": 0.008,
    "reflection_enclosure_abs": 0.001, "beta_target_rel": 0.01,
    "beta_mesh_rel": 0.005, "beta_enclosure_rel": 0.003,
    "fit_residual": 0.002, "probe_tail_db": -56.0,
}
BETA = 2 * math.pi * FREQUENCY / C0 * math.cos(ANGLE)
SOURCE_LENGTH = re.compile(r"^Excitation signal length is: ([1-9]\d*) timesteps \((\S+)s\)$", re.M)
PROBE_INDEX = re.compile(r"-> \[(\d+),(\d+),(\d+)\]")


def reflection_reference(polarization, angle=ANGLE):
    """Fresnel voltage reflection with one fixed tangential E axis."""
    incident_cos = math.cos(angle)
    index = math.sqrt(RELATIVE_PERMITTIVITY)
    transmitted_cos = math.sqrt(1 - (math.sin(angle) / index) ** 2)
    if polarization == "te":
        z_incident, z_transmitted = 1 / incident_cos, 1 / (index * transmitted_cos)
    else:
        z_incident, z_transmitted = incident_cos, transmitted_cos / index
    return (z_transmitted - z_incident) / (z_transmitted + z_incident)


def grid(case, polarization):
    n, enclosure = CASES[case]
    magnetic = polarization == "tm"
    wavelength = C0 / FREQUENCY * 1e3
    width = wavelength / (2 * math.sin(ANGLE))
    dy = wavelength / 24
    dz = wavelength / (math.sqrt(RELATIVE_PERMITTIVITY) * n)
    block = math.ceil(wavelength / (8 * math.cos(ANGLE) * dz))
    x = width / n * (np.arange(n + 2) - 0.5) if magnetic else np.linspace(0, width, n + 1)
    y = np.linspace(0, 2 * dy, 3)
    z = dz * np.arange(-14 * block, 10 * block + 1)
    extension = np.arange(1, 17 + enclosure) * dz
    z = np.r_[z[0] - extension[::-1], z, z[-1] + extension]
    shift = dz / 2 if magnetic else 0.0
    planes = -block * dz * np.array([3, 2, 1]) + shift
    dt = min(width / n, dy, dz) * 1e-3 / (4 * C0)
    df = 0.3 * FREQUENCY * (1 - math.sin(ANGLE))
    steps = math.ceil(8 / df / dt)
    return (x, y, z), width, block, dz, shift, planes, dt, df, steps


def build(case, polarization, material):
    axes, width, block, dz, shift, planes, dt, df, steps = grid(case, polarization)
    x, y, z = axes
    magnetic = polarization == "tm"
    mirror = "PMC" if magnetic else "PEC"
    sim = Simulation(FREQUENCY - df, FREQUENCY + df, excitation="gauss",
                     boundaries=[mirror] * 4 + ["PML_24"] * 2,
                     end_criteria_db=END_DB, max_timesteps=steps)
    for axis, points in zip("xyz", axes):
        sim.mesh.AddLine(axis, points)
    sim.fdtd.SetTimeStep(dt)
    sim.fdtd.SetOverSampling(8)
    if material == "interface":
        sim.dielectric("dielectric_half_space", RELATIVE_PERMITTIVITY).AddBox(
            [x[0], 0.0, 0.0], [x[-1], y[-1], z[-1]], priority=1)
    # PEC reflects E on the primary grid; PMC reflects H at dual midpoints.
    # The TM x-grid has an extra half cell at each end so H has the same modal width.
    source_z = -7 * block * dz + shift
    source = sim.csx.AddExcitation("modal_sheet", exc_type=2 if magnetic else 0, exc_val=[0., 1., 0.])
    source.SetWeightFunction(["0", f"sin(pi*x/{width:.17g})", "0"])
    source.AddBox([x[0], 0., source_z], [x[-1], y[-1], source_z])
    y_probe = (y[1] + y[2]) / 2 if magnetic else y[1]
    for index, z_probe in enumerate(planes):
        point = [width / 2, y_probe, z_probe]
        sim.csx.AddProbe(f"m{index}", p_type=3 if magnetic else 2).AddBox(point, point)
    return sim


def measure_surface(planes, through, sample, polarization):
    """Fit the incident and reflected modal fields with the measured through phase."""
    gamma = -np.log(through[1:] / through[:-1]) / np.diff(planes)
    propagation = np.mean(gamma)
    if not np.isfinite(propagation) or propagation.imag <= 0 or np.linalg.norm(sample) == 0:
        raise ValueError("Missing forward modal signal")
    waves = np.stack((np.exp(-propagation * planes), np.exp(propagation * planes)), axis=1)
    fit = np.linalg.lstsq(waves, sample, rcond=None)[0]
    if abs(fit[0]) < np.finfo(float).eps * np.linalg.norm(sample):
        raise ValueError("Missing incident modal amplitude")
    # Hy takes the opposite sign under reflection for a fixed tangential E axis.
    reflection = complex(fit[1] / fit[0]) * (-1 if polarization == "tm" else 1)
    residual = float(np.linalg.norm(waves @ fit - sample) / np.linalg.norm(sample))
    return reflection, float(propagation.imag), residual


def read_probe(path, grid_z, plane, dt, steps, *, magnetic):
    with path.open(encoding="utf-8") as stream:
        next(stream)
        start = PROBE_INDEX.search(next(stream))
        stop = PROBE_INDEX.search(next(stream))
    if not start or not stop or start.groups() != stop.groups():
        raise ValueError(f"Expected a point probe in {path}")
    index = int(start[3])
    if index >= len(grid_z) - int(magnetic):
        raise ValueError(f"Probe {path} outside the grid")
    z = (grid_z[index] + grid_z[index + 1]) / 2 if magnetic else grid_z[index]
    if not math.isclose(z, plane, abs_tol=1e-9, rel_tol=0):
        raise ValueError(f"Wrong Yee plane in {path}")
    data = np.loadtxt(path, comments="%", ndmin=2)
    if data.shape[1] != 4 or len(data) < 8 or not np.all(np.isfinite(data)):
        raise ValueError(f"Missing finite modal samples in {path}")
    time, signal = data[:, 0], data[:, 2]
    stride = round(np.median(np.diff(time)) / dt)
    clock = (int(magnetic) / 2 + stride * np.arange(len(time))) * dt
    if stride < 1 or not np.allclose(time, clock, rtol=1e-9, atol=1e-7 * dt):
        raise ValueError(f"Invalid Yee time grid in {path}")
    if not -dt <= steps * dt - time[-1] <= (stride + 2) * dt:
        raise ValueError(f"Incomplete modal trace in {path}")
    peak = float(np.max(abs(signal)))
    tail = float(np.max(abs(signal[-max(3, len(signal) // 20):])))
    if not peak or tail > peak * 10 ** (LIMITS["probe_tail_db"] / 20):
        raise ValueError(f"Absent or insufficiently settled modal signal in {path}")
    return np.dot(np.exp(-2j * np.pi * FREQUENCY * time), signal) * stride * dt


def read_acquisition(root, case, polarization, material):
    axes, _, _, _, _, planes, dt, _, max_steps = grid(case, polarization)
    key = f"{polarization}-{material}"
    path = root / case / key
    stats = json.loads((path / "report.json").read_text(encoding="utf-8"))["native"]
    steps = stats["timesteps"]
    energies = [stats[k] for k in ("final_energy_db", "final_energy_bound_db") if k in stats]
    if (not 0 < steps < max_steps or not math.isclose(stats["timestep_s"], dt, rel_tol=5e-6)
            or stats["grid"] != [len(axis) for axis in axes] or stats["threads"] != 1
            or stats["engine"] != "cpu" or stats["exact_endcriteria"] is not True
            or stats["converged"] is not True or stats["hit_timestep_limit"] is not False
            or not energies or any(not math.isfinite(energy) or energy > END_DB for energy in energies)):
        raise ValueError(f"Expected a natural stop on the specified grid in {path}")
    [(pulse_steps, duration)] = SOURCE_LENGTH.findall(
        (path.parent / f"{key}.log").read_text(encoding="utf-8"))
    pulse_steps = int(pulse_steps)
    source = np.loadtxt(path / "raw" / "et", ndmin=2)
    if (not 0 < pulse_steps < steps or source.shape != (pulse_steps, 2)
            or not np.all(np.isfinite(source)) or not np.any(source[:, 1])
            or not math.isclose(float(duration), pulse_steps * dt, rel_tol=6e-6)
            or not np.allclose(source[:, 0], np.arange(pulse_steps) * dt, rtol=6e-6, atol=0)):
        raise ValueError(f"Incomplete or inconsistent Gaussian source in {path}")
    return np.array([read_probe(path / "raw" / f"m{i}", axes[2], plane, dt, steps,
                                magnetic=(polarization == "tm")) for i, plane in enumerate(planes)])


def compare(root):
    result = {}
    for polarization in POLARIZATIONS:
        reflection, beta, residual = [], [], []
        for case in CASES:
            through, sample = (read_acquisition(root, case, polarization, material) for material in MATERIALS)
            planes_m = grid(case, polarization)[5] * 1e-3
            r, b, error = measure_surface(planes_m, through, sample, polarization)
            reflection.append(r)
            beta.append(b)
            residual.append(error)
        target = reflection_reference(polarization)
        checks = {
            "reflection_target_abs": abs(reflection[2] - target),
            "reflection_mesh_abs": float(np.max(abs(np.diff(reflection[:3])))),
            "reflection_enclosure_abs": abs(reflection[3] - reflection[2]),
            "beta_target_rel": abs(beta[2] / BETA - 1),
            "beta_mesh_rel": float(np.max(abs(np.diff(beta[:3]))) / BETA),
            "beta_enclosure_rel": abs(beta[3] - beta[2]) / BETA,
            "fit_residual": max(residual),
        }
        result[polarization] = {
            "reflection_target": target, "reflection": [[value.real, value.imag] for value in reflection],
            "beta_rad_m": beta, "checks": checks, "passed": all(value <= LIMITS[name] for name, value in checks.items()),
        }
    return result


def run_case(root, case):
    folder = root / case
    folder.mkdir(parents=True, exist_ok=False)
    for polarization in POLARIZATIONS:
        for material in MATERIALS:
            key = f"{polarization}-{material}"
            path = folder / key
            path.mkdir()
            sim = build(case, polarization, material)
            sim.fdtd.Write2XML(str(path / "input.xml"))
            with (folder / f"{key}.log").open("x", encoding="utf-8") as log:
                def write_line(line, _emit):
                    log.write(line + "\n")

                native = sim.run(str(path / "raw"), threads=1, exact=True, on_output_line=write_line)
            (path / "report.json").write_text(json.dumps({"native": native}, indent=2, allow_nan=False),
                                              encoding="utf-8")
            read_acquisition(root, case, polarization, material)


class FresnelInterfaceTest(unittest.TestCase):
    def test_reference_sign_and_brewster_angle(self):
        self.assertAlmostEqual(reflection_reference("te"), -0.3388092431408653)
        self.assertAlmostEqual(reflection_reference("tm"), -0.11479170323768606)
        brewster = math.atan(math.sqrt(RELATIVE_PERMITTIVITY))
        self.assertAlmostEqual(reflection_reference("tm", brewster), 0.0)

    def test_modal_fit_preserves_fixed_e_sign(self):
        planes = np.array([-60., -40., -20.]) * 1e-3
        forward = np.exp(-1j * BETA * planes)
        for polarization, sign in (("te", 1), ("tm", -1)):
            expected = -0.3 + 0.05j
            sample = forward + sign * expected * np.conj(forward)
            reflection, beta, residual = measure_surface(planes, forward, sample, polarization)
            self.assertAlmostEqual(reflection, expected)
            self.assertAlmostEqual(beta, BETA)
            self.assertLess(residual, 1e-12)

    def test_tm_dual_boundaries_have_the_same_width_as_te(self):
        te, width, *_ = grid("n24", "te")
        tm, _, *_ = grid("n24", "tm")
        np.testing.assert_allclose([np.mean(tm[0][:2]), np.mean(tm[0][-2:])], [0., width])
        np.testing.assert_array_equal(te[2], tm[2])
        np.testing.assert_array_equal(te[2][16:-16], grid("n24-enclosure", "te")[0][2][32:-32])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fdtd", choices=CASES)
    mode.add_argument("--compare", action="store_true")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.fdtd:
        run_case(args.out.resolve(), args.fdtd)
    else:
        result = compare(args.out.resolve())
        print(json.dumps(result, indent=2))
        if not all(row["passed"] for row in result.values()):
            raise SystemExit(1)
