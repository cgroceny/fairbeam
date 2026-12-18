"""Fast checks for the opt-in cavity wall fixture. No native field stepping."""

from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import numpy as np

from tests import rectangular_bulk_copper_fixture as fixture


class CavityGeometry(unittest.TestCase):
    def test_octant_physical_extent_and_matched_baselines(self):
        for mode, expected_cells in ((1, 53_550), (2, 65_790)):
            settings = fixture.Settings(mode, "bulk")
            bulk, plan = fixture.build(settings)
            pec, baseline = fixture.build(replace(settings, walls="pec"))
            self.assertEqual(np.prod(plan["grid"]), expected_cells)
            self.assertEqual(plan["steps"], 3_750_000)
            self.assertEqual(plan["grid"], baseline["grid"])
            ref = plan["reference"]
            expected = np.array([ref["a_mm"], ref["b_mm"], ref["length_mm"]]) / 2
            for axis, target, staggered in zip("xyz", expected, (True, False, mode == 1), strict=True):
                copper = np.asarray(bulk.mesh.GetLines(axis))
                np.testing.assert_array_equal(copper, pec.mesh.GetLines(axis))
                self.assertAlmostEqual(copper[-2:].mean() if staggered else copper[-1], target)
                self.assertEqual(np.count_nonzero(copper < 0), 24)

    def test_permeability_control_changes_only_exterior_edges(self):
        with TemporaryDirectory() as directory:
            low, high = [Path(directory) / label for label in ("low", "high")]
            settings = fixture.Settings(1, "bulk")
            fixture.write_input(settings, low)
            fixture.write_input(replace(settings, edge_mu_floor=1.), high)
            trees = [ElementTree.parse(path / "input.xml") for path in (low, high)]
            floors = []
            for tree in trees:
                edges = {}
                for parent in tree.iter():
                    for color in parent.findall("FillColor") + parent.findall("EdgeColor"):
                        parent.remove(color)
                for material in tree.findall(".//Properties/Material"):
                    name = material.get("Name", "")
                    if name.startswith("wall_") and len(name) > len("wall_x"):
                        tensor = material.find("Property")
                        edges[name] = np.fromstring(tensor.attrib.pop("Mue"), sep=",")
                floors.append(edges)
            self.assertEqual(ElementTree.tostring(trees[0].getroot()), ElementTree.tostring(trees[1].getroot()))
            self.assertEqual(set(floors[0]), {"wall_xy", "wall_xz", "wall_yz", "wall_xyz"})
            for name, values in floors[0].items():
                np.testing.assert_array_equal(floors[1][name], np.maximum(values, 1.))

    def test_run_size_guard(self):
        with self.assertRaisesRegex(ValueError, "excitation record is limited"):
            fixture.Settings(1, "bulk", timestep_fs=5.2, duration_ns=5200.)
        fixture.Settings(2, "bulk", duration_ns=7500.)


class NativeEnergy(unittest.TestCase):
    def test_sampling_clock_recovers_the_field_q(self):
        stride, dt, frequency, q = 1420, 64e-15, 4.9936e9, 8368.
        steps = np.arange(70_345, 2_600_000, 56_457, dtype=np.int64)
        clock = steps // stride * stride * dt
        phase = 4 * np.pi * frequency * clock
        energy = np.exp(-2 * np.pi * frequency / q * clock) * (2 + .6 * np.cos(phase) + .3 * np.sin(phase))
        run = dict(engine="gpu", energy_trace=[dict(timestep=int(step)) for step in steps])
        with TemporaryDirectory() as directory:
            path = Path(directory)
            raw = path / "raw"
            raw.mkdir()
            (path / "native.log").write_text("openEMS v0.37.0-beta1+gpu\nNyquist rate: 1420 timesteps\n",
                                             encoding="utf-8")
            samples = np.column_stack((np.arange(len(steps)), steps, np.ones(len(steps)), energy))
            np.savetxt(raw / "openEMS_run_stats.txt", samples)
            result = fixture.measure_energy(path, run, dt, frequency, q, natural=False)
            self.assertEqual(result["sample_stride_steps"], stride)
            self.assertLess(result["relative_q_difference"], 1e-10)

            run["energy_trace"][0]["timestep"] += 1
            with self.assertRaisesRegex(ValueError, "disagree"):
                fixture.measure_energy(path, run, dt, frequency, q, natural=False)

    def test_long_window_record_is_json_serializable(self):
        settings = fixture.Settings(1, "bulk", duration_ns=1500.)
        elapsed = 1.2e-6
        steps = round(elapsed / settings.timestep)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "copper"
            _, plan = fixture.write_input(settings, path)
            raw = path / "raw"
            raw.mkdir()
            np.savetxt(raw / "openEMS_stats.txt", [np.prod(plan["grid"]), settings.timestep, steps, elapsed, 4.])
            times = np.linspace(0., elapsed, 1201)
            for probe in ("u0", "u1"):
                np.savetxt(raw / probe, np.column_stack((times, np.ones_like(times))))
            (path / "native.log").write_text("synthetic run", encoding="utf-8")
            (raw / "openEMS_run_stats.txt").write_text("", encoding="utf-8")
            run = dict(grid=plan["grid"], timesteps=steps, threads=fixture.cavity.THREADS,
                       converged=True, final_energy_bound_db=fixture.cavity.END_DB)
            hashes = {name: fixture.cavity.sha(path / name) for name in fixture.RUN_FILES}
            fixture.cavity.save(path / "run.json", dict(run=run, sha256=hashes,
                                                       plan_sha256=fixture.cavity.sha(path / "plan.json")))
            with patch.object(fixture, "damped_pole", return_value=dict(f_hz=5e9, q=8400.)), \
                    patch.object(fixture, "measure_energy", return_value=None):
                _, measurement = fixture.measure(path)
            restored = json.loads(json.dumps(measurement, allow_nan=False))
            self.assertTrue(restored["natural_stop"])
            self.assertEqual([pole["early"] for pole in restored["pole_fits"]], [True] * 6 + [False] * 6)
