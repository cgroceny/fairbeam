"""Offline contracts for the screened exterior microstrip port."""
from contextlib import nullcontext
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from fairbeam import Simulation
from fairbeam.usmp import USMP, build_usmp, run_usmp, _check_aperture


def model():
    geometry = USMP(board=(-32., 32., -35., 35.), patch=(-14., 14., -10., 12.),
                    strip_width=3.4, inset_gap=.8, inset_end=-3.,
                    bar=(-.5, .5), arm=(3.8, 4.8, 10.), height=1.524, copper=.035,
                    aperture=(7.052, 6.893), launch_y=(-35., -34.87, -34.74))
    return build_usmp(geometry, level=0, f_min=1.8e9, f_max=6.2e9, laminate=3.55)


class USMPPortTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.out = self.root / "output"
        self.params = dict(timestep_s=6e-14, steps=10, native_sha256="a"*64,
                           profile=self.root / "drive.csv", mode_bank=self.root / "mode.npz")

    def test_rejects_wrong_simulation_and_bad_prefixes(self):
        with self.assertRaisesRegex(ValueError, "USMP model"):
            run_usmp(Simulation(2e9, 6e9), self.out, **self.params)
        sim = model()
        for times in ((-1,), (0,), (10,), (4, 3), (3, 3), (3.4,), (1, 2, 3, 4, 5)):
            with self.subTest(times=times), self.assertRaisesRegex(ValueError, "Prefix"):
                run_usmp(sim, self.out, prefixes=times, **self.params)
        with self.assertRaisesRegex(ValueError, "stability"):
            run_usmp(sim, self.out, **{**self.params, "timestep_s": 2*sim.cfl_timestep()})
        self.assertFalse(self.out.exists())

    def test_rejects_partial_or_mismatched_drive(self):
        path = self.root / "entries.csv"
        header = "mode_u,mode_h,electric_mass,open_fraction\n"
        mode = (None, None, None, np.ones((1, 1)), np.ones((1, 1)))
        log = "recommended_timestep_s=1e-13"
        for row in ("1,1,-.1,1", "1,1,.1,.5", "2,1,.1,1", "1,2,.1,1"):
            path.write_text(header + row + "\n")
            with self.subTest(row=row), self.assertRaises(ValueError):
                _check_aperture(path, mode, log, 6e-14)
        with self.assertRaisesRegex(RuntimeError, "timestep"):
            _check_aperture(path, mode, log, 9e-14)

    def test_setup_isolates_coplanar_environment_and_checks_free_trace(self):
        sim = model()
        np.savez(self.params["mode_bank"], frequency_hz=[2e9], power_current_ohm=[50.],
                 entry_direction=[0], entry_i=[3], entry_j=[0], entry_k=[3], u=[[1.]], h=[[1.]])
        self.params["profile"].write_text("axis,direction,i,j,k,u,h,y\n1,0,3,0,3,1,1,1\n")
        log = b"""EXPERIMENTAL_VOLUME_IMPEDANCE_V16:
ADE_VOLUME_AVERAGE_V28:
EXPERIMENTAL_EXTERIOR_PORT_V1: axis=1; edges=1;
PORT_REACTION_OBSERVER_V26: frequencies=1;
EXPERIMENTAL_EXTERIOR_MUR_V2:
Create FDTD engine (GPU, backend: CUDA)
Engine_GPU: all extensions run on the device
gershgorin_dt2_bound=2.1; recommended_timestep_s=1e-13
"""
        cpw = "FAIRBEAM_EXPERIMENTAL_PAIRED_FEED"
        plan = "FAIRBEAM_EXPERIMENTAL_ELECTRIC_CORNER_PLAN"

        def setup(path, **kw):
            self.assertTrue(kw["setup_only"])
            self.assertNotIn(cpw, os.environ)
            self.assertNotIn(plan, os.environ)
            self.assertEqual(os.environ["FAIRBEAM_PORT_REACTION_PREFIX_STEPS_V26"], "5,8")
            raw = Path(path)
            raw.mkdir()
            (raw / "exterior_port_v26_entries.csv").write_text(
                "direction,i,j,k,mode_u,mode_h,electric_mass,open_fraction\n0,3,0,3,1,1,.1,1\n")
            return dict(engine="gpu", timesteps=0, timestep_s=6e-14)

        with patch.dict(os.environ, {cpw: "1", plan: "previous"}), \
                patch("fairbeam.paired_cpw._native_digest", return_value="a"*64), \
                patch("fairbeam.simulation._capture_output", return_value=nullcontext([log])), \
                patch.object(sim, "run", side_effect=setup):
            result = run_usmp(sim, self.out, prefixes=(5, 8), setup_only=True, **self.params)
            self.assertEqual(result["timesteps"], 0)
            self.assertEqual(os.environ[cpw], "1")
            self.assertEqual(os.environ[plan], "previous")
            self.assertFalse((self.out / "s11.csv").exists())
