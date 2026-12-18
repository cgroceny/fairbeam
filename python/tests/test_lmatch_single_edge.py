"""Pure geometry and acceptance checks for the opt-in single-edge circuit."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from tests import lmatch_fixture as reference
from tests import lmatch_single_edge_fixture as fixture


class SingleEdgeLMatchTests(unittest.TestCase):
    def test_element_geometry_and_fixed_branch_cells(self):
        counts = [12180, 14880, 17952, 45540, 12180]
        for case, count in zip(fixture.CASES, counts):
            with self.subTest(case=case):
                sim = fixture.build(case)
                axes = {axis: sim.mesh.GetLines(axis) for axis in "xyz"}
                self.assertEqual(int(np.prod([len(a) for a in axes.values()])), count)
                self.assertEqual(sim.max_timesteps, fixture.max_steps(case, "native"))
                self.assertEqual(len(sim.lumped_elements), 4)
                self.assertEqual(sim.boundaries, ["PML_8"]*4+["PEC", "PML_8"])
                for name in fixture.BRANCHES:
                    a, b, axis = fixture.span(name, fixture.CASES[case][1])
                    for k, key in enumerate("xyz"):
                        for value in (a[k], b[k]):
                            self.assertTrue(np.any(np.isclose(axes[key], value, atol=1e-12, rtol=0)))
                    n = "xyz".index(axis)
                    self.assertFalse(np.any((axes[axis] > a[n]+1e-12) & (axes[axis] < b[n]-1e-12)))
                for element in sim.lumped_elements:
                    self.assertEqual(element["topology"], "parallel")
                    self.assertEqual(len(set(element) & {"R", "L", "C"}), 1)

    def test_explicit_closed_exterior_and_clock(self):
        sim = fixture.build("n3", "pec", "18fs")
        self.assertEqual(sim.boundaries, ["PEC"]*6)
        self.assertEqual(sim.max_timesteps, fixture.max_steps("n3", "18fs"))
        with self.assertRaises(ValueError):
            fixture.build("n3", "other")

    def synthetic(self, root, exterior="pml", clock="native"):
        freq = reference.FREQUENCIES
        z, _, ratio = reference.reference("series-c")
        voltage = np.ones_like(z)
        load = reference.LOAD_R+1/(2j*np.pi*freq*reference.LOAD_C)
        vr = ratio/load*reference.LOAD_R
        for case in fixture.CASES:
            path = root/case
            fixture.prepare(case, path, exterior, clock)
            raw = path/"raw"
            raw.mkdir()
            meta = fixture.identity(case, exterior, clock)
            dt = fixture.FIXED_STEP_S if clock == "18fs" else 2e-14
            steps = int(np.ceil(20e-9/dt))
            self.assertLess(steps, meta["max_timesteps"])
            np.savetxt(raw/"openEMS_stats.txt", [meta["cells"], dt, steps, dt*steps,
                                                1., meta["cells"]*steps])
            fixture.write_json(path/"report.json", dict(run=dict(
                grid=meta["grid"], timesteps=steps, engine="gpu", threads=fixture.THREADS,
                converged=True, hit_timestep_limit=False, final_energy_bound_db=reference.END_DB,
            )))
            np.savez(path/"data.npz", f=freq, v=voltage, i=voltage/z,
                     vr=vr, gamma=(z-reference.Z0)/(z+reference.Z0))

    def test_cohort_requires_every_natural_point_and_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.synthetic(root)
            self.assertTrue(fixture.compare(root)["qualified"])
            missing = root/"half-n1/report.json"
            saved = missing.read_bytes()
            missing.unlink()
            self.assertEqual(fixture.compare(root)["missing_cases"], ["half-n1"])
            self.assertFalse(fixture.compare(root)["qualified"])
            missing.write_bytes(saved)
            path = root/"n3-air/report.json"
            good = json.loads(path.read_text(encoding="utf-8"))
            bad = json.loads(json.dumps(good))
            bad["run"]["converged"] = False
            bad["run"]["hit_timestep_limit"] = True
            path.write_text(json.dumps(bad), encoding="utf-8")
            self.assertFalse(fixture.compare(root)["qualified"])
            path.write_text(json.dumps(good), encoding="utf-8")
            # The independent boundary comparison requires a matched native clock.
            stats_path = root/"n3-air/raw/openEMS_stats.txt"
            stats = np.loadtxt(stats_path)
            stats[1] *= .99
            stats[3] *= .99
            np.savetxt(stats_path, stats)
            self.assertFalse(fixture.compare(root)["qualified"])

    def test_fixed_clock_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.synthetic(root, "pec", "18fs")
            self.assertTrue(fixture.compare(root, "pec", "18fs")["qualified"])
            stats_path = root/"n2/raw/openEMS_stats.txt"
            stats = np.loadtxt(stats_path)
            stats[1] *= .99
            stats[3] *= .99
            np.savetxt(stats_path, stats)
            with self.assertRaises(ValueError):
                fixture.compare(root, "pec", "18fs")

    def test_stale_input_and_mismatched_spectra_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.synthetic(root)
            path = root/"n1"
            input_path = path/"input.xml"
            with input_path.open("a", encoding="utf-8") as stream:
                stream.write("\n")
            with self.assertRaises(ValueError):
                fixture.read_case("n1", path)
            other = root/"n2"
            with np.load(other/"data.npz", allow_pickle=False) as saved:
                data = dict(saved)
            z = data["v"]/data["i"]
            data["i"] *= -1
            data["gamma"] = (-z-reference.Z0)/(-z+reference.Z0)
            np.savez(other/"data.npz", **data)
            with self.assertRaisesRegex(ValueError, "Nonpositive accepted power"):
                fixture.read_case("n2", other)
            data["f"] += 1.
            np.savez(other/"data.npz", **data)
            with self.assertRaises(ValueError):
                fixture.read_case("n2", other)


if __name__ == "__main__":
    unittest.main()
