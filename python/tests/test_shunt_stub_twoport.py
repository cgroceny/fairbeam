"""Geometry, two-port inversion and acceptance controls without field runs."""

import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from tests import shunt_stub_twoport_fixture as t

f = t.f


def ideal_matrix(kind):
    gamma = 2j*np.pi*f.FREQUENCIES*np.sqrt(f.EPS_EFF)/f.C0
    prop = np.exp(-gamma*f.D*1e-3)
    ys = 0. if kind == "through" else 1/np.tanh(gamma*f.STUB_LENGTH*1e-3)
    transmission, reflect = 2/(2+ys), -ys/(2+ys)
    s = np.empty((len(prop), 2, 2), complex)
    s[:, 0, 0], s[:, 1, 1] = reflect, reflect*prop**2
    s[:, 0, 1] = s[:, 1, 0] = transmission*prop
    return s


def ideal_fields(n, kind):
    gamma = 2j*np.pi*f.FREQUENCIES*np.sqrt(f.EPS_EFF)/f.C0
    s = ideal_matrix(kind)
    a = np.broadcast_to(np.eye(2), s.shape)
    v0 = ((a+s)*np.sqrt(f.Z0)).transpose(2, 1, 0)
    i0 = ((a-s)/np.sqrt(f.Z0)).transpose(2, 1, 0)
    v = np.empty((2, 2, 2, 3, len(gamma)), complex)
    i = np.empty((2, 2, 2, 2, len(gamma)), complex)
    dx = f.H/n*1e-3
    for side, planes in enumerate(t.PLANES):
        signed = i0[:, side]*(1 if side == 0 else -1)
        forward = (v0[:, side]+f.Z0*signed)/2
        reverse = (v0[:, side]-f.Z0*signed)/2
        for q, plane in enumerate(planes):
            d = (plane-(0., f.D)[side])*1e-3
            exp_v = np.exp(-(d+dx*np.arange(-1, 2))[:, None]*gamma)
            exp_i = np.exp(-(d+dx*np.array([-.5, .5]))[:, None]*gamma)
            v[:, side, q] = forward[:, None]*exp_v+reverse[:, None]/exp_v
            i[:, side, q] = (forward[:, None]*exp_i-reverse[:, None]/exp_i)/f.Z0
    return v, i


class TwoPortShuntStubTests(unittest.TestCase):
    def test_edge_rules_and_independent_boundary(self):
        for n, cells in zip(t.MESHES, (247434, 496272, 776457, 1188260), strict=True):
            x, y, z = t.mesh(n)
            self.assertEqual(np.prod([len(a) for a in (x, y, z)]), cells)
            half, dx = f.W/2, f.H/n
            for axis in (x, y):
                inside = axis[abs(axis) <= half]
                np.testing.assert_allclose(inside[[0, -1]], [-half+dx/3, half-dx/3], atol=2e-12)
            enlarged = t.mesh(n, True)
            np.testing.assert_array_equal(enlarged[0], x)
            for old, new in zip((y, z), enlarged[1:]):
                self.assertTrue(np.isin(old, new).all())
                self.assertGreater(len(new), len(old))
            self.assertGreater(min(np.diff(y)), dx/5)
            for kind in t.KINDS:
                for p in (1, 2):
                    sim = t.build(n, kind, p)
                    self.assertEqual(sim.max_timesteps, t.clock(n)[1])
        self.assertEqual(t.identity(4, "tee", 1, False, True)["cells"], 244398)

    def test_two_independent_waves_and_external_load(self):
        n = 6
        v, i = ideal_fields(n, "through")
        dx = f.H/n*1e-3
        g, z, _ = f.line_parameters(v, i, dx)
        g, z = g.mean(axis=(0, 1, 2)), z.mean(axis=(0, 1, 2))
        for kind in t.KINDS:
            v, i = ideal_fields(n, kind)
            for a in (0, 1):
                for b in (0, 1):
                    observed = t.wave_matrix(v, i, g, z, (a, b), dx)
                    np.testing.assert_allclose(observed, ideal_matrix(kind), rtol=0, atol=2e-11)
                    target = f.reference("bare" if kind == "through" else "stub")
                    np.testing.assert_allclose(t.terminate(observed)[0], target, rtol=1e-10, atol=2e-9)
        with self.assertRaises(ValueError):
            t.wave_matrix(v*0, i*0, g, z, (0, 0), dx)

    def test_complete_cohort_requires_natural_mesh_and_boundary_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for n, expanded in [(n, False) for n in f.MESHES]+[(8, True)]:
                for kind in t.KINDS:
                    for p in (1, 2):
                        path = t.case_path(root, n, kind, p, expanded)
                        path.mkdir(parents=True)
                        (path/"report.json").touch()

            def records(path, n, kind, p, expanded=False, legacy_edges=False):
                v, i = ideal_fields(n, kind)
                row = dict(engine="gpu", kind=kind, natural=True, dt_s=t.clock(n)[0])
                return row, v[p-1], i[p-1]

            with patch.object(t, "read_case", side_effect=records):
                result = t.compare(root)
                self.assertTrue(result["qualified"], result)
                self.assertEqual(len(result["differences"]), 3)
                missing = t.case_path(root, 8, "tee", 2, True)/"report.json"
                missing.unlink()
                self.assertFalse(t.compare(root)["qualified"])
                missing.touch()
                self.assertFalse(t.compare(root, (6, 8, 10))["qualified"])
                with self.assertRaises(ValueError):
                    t.compare(root, (4, 8, 10))

            def capped(*args, **kwargs):
                row, v, i = records(*args, **kwargs)
                row["natural"] = False
                return row, v, i

            with patch.object(t, "read_case", side_effect=capped):
                self.assertFalse(t.compare(root)["qualified"])

            def different_boundary(path, n, kind, p, expanded=False, legacy_edges=False):
                row, v, i = records(path, n, kind, p, expanded, legacy_edges)
                if expanded and kind == "tee":
                    v = 1.02*v
                return row, v, i

            with patch.object(t, "read_case", side_effect=different_boundary):
                result = t.compare(root)
                self.assertFalse(result["qualified"])
                self.assertFalse(result["differences"][-1]["passes"])

            def different_engine(path, n, kind, p, expanded=False, legacy_edges=False):
                row, v, i = records(path, n, kind, p, expanded, legacy_edges)
                if expanded:
                    row["engine"] = "cpu"
                return row, v, i

            with patch.object(t, "read_case", side_effect=different_engine):
                self.assertFalse(t.compare(root)["qualified"])

    def test_native_receipt_rejects_wrong_input_and_retains_capped_diagnosis(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"source"
            t.prepare(path, 4, "tee", 1)
            plan = t.identity(4, "tee", 1, False, False)
            dt, steps = t.clock(4)
            raw = path/"raw"
            raw.mkdir()
            np.savetxt(raw/"openEMS_stats.txt", [plan["cells"], dt, steps, dt*steps, 1., 1.])
            t.write_json(path/"report.json", dict(engine="gpu", operator_dt_s=dt*2, run=dict(
                engine="gpu", threads=f.THREADS, grid=plan["grid"], timesteps=steps,
                converged=False, hit_timestep_limit=True, final_energy_db=-80.)))

            def probes(names, *_):
                return SimpleNamespace(ui_f_val=np.ones((len(names), len(f.FREQUENCIES))))

            with patch.object(f, "UI_data", side_effect=probes):
                self.assertFalse(t.read_case(path, 4, "tee", 1)[0]["natural"])
                report = json.loads((path/"report.json").read_text(encoding="utf-8"))
                report["operator_dt_s"] = dt
                (path/"report.json").write_text(json.dumps(report), encoding="utf-8")
                with self.assertRaises(ValueError):
                    t.read_case(path, 4, "tee", 1)
                with (path/"input.xml").open("a", encoding="utf-8") as stream:
                    stream.write("\n")
                with self.assertRaisesRegex(ValueError, "retained geometry"):
                    t.read_case(path, 4, "tee", 1)


if __name__ == "__main__":
    unittest.main()
