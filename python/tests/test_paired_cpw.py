"""Reciprocal corner plans and exterior-port spectral provenance."""
from contextlib import nullcontext
import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from fairbeam import Simulation
from fairbeam.paired_cpw import _check_setup, _paired_rows, _response


class PairedCPWTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.directory = Path(scratch.name)

    def test_requires_reciprocal_pairs(self):
        electric = self.directory / "electric.txt"
        magnetic = self.directory / "magnetic.txt"
        electric.write_text("direction i j k scale expected_C_F\n0 3 0 3 0.7071067811865475 1e-15\n")
        magnetic.write_text("direction i j k scale expected_L_H\n2 3 0 3 1.4142135623730951 1e-10\n")
        self.assertEqual(_paired_rows(electric, magnetic, 1), 1)
        magnetic.write_text("direction i j k scale expected_L_H\n2 3 1 3 1.4142135623730951 1e-10\n")
        with self.assertRaisesRegex(ValueError, "Incomplete reciprocal"):
            _paired_rows(electric, magnetic, 1)

    def test_stock_runtime_cannot_silently_accept_backend(self):
        with self.assertRaisesRegex(RuntimeError, "assemble the declared CUDA CPW port"):
            _check_setup("stock openEMS", {"engine": "gpu"}, 12, 1, 4, 2, 1e-14)
        sim = Simulation(2e9, 6e9)
        with self.assertRaisesRegex(ValueError, "one lower Cartesian"):
            sim.run_paired_cpw(self.directory / "new", axis="-y", profile=None, electric_plan=None,
                               magnetic_plan=None, mode_bank=None, steps=5, timestep_s=1.e-14,
                               native_sha256="0" * 64)
        self.assertFalse((self.directory / "new").exists())

    def test_boundary_uses_native_integer_and_reaches_input_validation(self):
        sim = Simulation(2e9, 6e9, boundaries=("PML_8", "PML_8", -1, "PML_8", "PML_8", "PML_8"))
        with self.assertRaises(FileNotFoundError):
            sim.run_paired_cpw(self.directory / "new", axis="y", profile=self.directory / "missing",
                               electric_plan=None, magnetic_plan=None, mode_bank=None,
                               steps=5, timestep_s=1.e-14, native_sha256="0" * 64)
        self.assertFalse((self.directory / "new").exists())

    def test_response_uses_real_reference_and_checks_clock(self):
        f = np.array([2e9, 3e9])
        keys = np.array([[0, 1, 0, 1]])
        mode = (f, np.array([60., 60.]), keys, np.ones((2, 1)), np.ones((2, 1)))
        steps, dt = 10, 1.e-12
        meta = dict(schema_version="1.0.0", read_only=True, complete_declared_horizon=True,
                    steps=steps, timestep_s=dt, voltage_clock="(n+1)dt", current_clock="(n+1/2)dt",
                    current_sign="positive into computational domain", boundary_operator="projected-mur-v2")
        path = self.directory / "exterior_port_v26_spectra_metadata.json"
        path.write_text(json.dumps(meta))
        spectrum = self.directory / "exterior_port_v26_spectra.csv"
        with spectrum.open("w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(("frequency_hz", "direction", "i", "j", "k", "voltage_re", "voltage_im",
                             "current_re", "current_im"))
            for hz in f:
                writer.writerow((hz, *keys[0], 1, .1, .8, .2))
        z_in = 60 * (1 + .1j) / (.8 + .2j)
        np.testing.assert_allclose(_response(self.directory, mode, 50, dt, steps), (z_in - 50) / (z_in + 50))
        with self.assertRaisesRegex(RuntimeError, "unexpected clock"):
            _response(self.directory, mode, 50, np.nextafter(dt, 0), steps)
        prefix = self.directory / "exterior_port_v26_prefix_8_spectra_metadata.json"
        prefix.write_text(json.dumps(dict(meta, steps=8)))
        with self.assertRaisesRegex(RuntimeError, "unexpected clock"):
            _response(self.directory, mode, 50, dt, 8, prefix=True)
        prefix.write_text(json.dumps(dict(meta, steps=8, complete_declared_horizon=False)))
        (self.directory / "exterior_port_v26_prefix_8_spectra.csv").write_bytes(spectrum.read_bytes())
        np.testing.assert_allclose(_response(self.directory, mode, 50, dt, 8, prefix=True),
                                   (z_in - 50) / (z_in + 50))
        meta["current_clock"] = "(n+1)dt"
        path.write_text(json.dumps(meta))
        with self.assertRaisesRegex(RuntimeError, "unexpected clock"):
            _response(self.directory, mode, 50, dt, steps)

    def test_spectrum_uses_full_precision_clock_when_log_is_rounded(self):
        dt, steps = 2.2395359040029255e-14, 10
        logged = float(f"{dt:.16g}")
        self.assertNotEqual(logged, dt)
        sim = Simulation(2e9, 6e9, boundaries=("PML_8", "PML_8", -1, "PML_8", "PML_8", "PML_8"))
        electric = self.directory / "electric.txt"
        magnetic = self.directory / "magnetic.txt"
        profile = self.directory / "profile.csv"
        bank = self.directory / "bank.npz"
        electric.write_text("direction i j k scale expected_C_F\n0 3 0 3 0.7071067811865475 1e-15\n")
        magnetic.write_text("direction i j k scale expected_L_H\n2 3 0 3 1.4142135623730951 1e-10\n")
        profile.touch()
        np.savez(bank, frequency_hz=[2.e9], power_current_ohm=[50.], u=[[1.]], h=[[1.]],
                 entry_direction=[0], entry_i=[3], entry_j=[0], entry_k=[3])
        log = b"""EXPERIMENTAL_ELECTRIC_CORNER: scaled electric edges=1
EXPERIMENTAL_MAGNETIC_CORNER: scaled magnetic faces=1
EXPERIMENTAL_EXTERIOR_PORT_V1: axis=1; edges=1;
PORT_REACTION_OBSERVER_V26: frequencies=1;
EXPERIMENTAL_EXTERIOR_MUR_V2:
Create FDTD engine (GPU, backend: CUDA)
Engine_GPU: all extensions run on the device
EXTERIOR_PORT_V1_CUDA:
EXTERIOR_MUR_V2_CUDA:
gershgorin_dt2_bound=2.9
"""

        def emit_spectrum(folder, **kwargs):
            raw = Path(folder)
            raw.mkdir()
            (raw / "exterior_port_v26_entries.csv").write_text("direction,i,j,k\n0,3,0,3\n")
            meta = dict(schema_version="1.0.0", read_only=True, complete_declared_horizon=True,
                        steps=steps, timestep_s=dt, voltage_clock="(n+1)dt", current_clock="(n+1/2)dt",
                        current_sign="positive into computational domain", boundary_operator="projected-mur-v2")
            (raw / "exterior_port_v26_spectra_metadata.json").write_text(json.dumps(meta))
            (raw / "exterior_port_v26_spectra.csv").write_text(
                "frequency_hz,direction,i,j,k,voltage_re,voltage_im,current_re,current_im\n"
                "2e9,0,3,0,3,1,0,1,0\n")
            return dict(engine="gpu", timesteps=steps, timestep_s=logged)

        with patch("fairbeam.paired_cpw._native_digest", return_value="0" * 64), \
                patch("fairbeam.simulation._capture_output", return_value=nullcontext([log])), \
                patch.object(sim, "run", side_effect=emit_spectrum):
            result = sim.run_paired_cpw(self.directory / "out", axis="y", profile=profile,
                                        electric_plan=electric, magnetic_plan=magnetic, mode_bank=bank,
                                        steps=steps, timestep_s=dt, native_sha256="0" * 64)
        np.testing.assert_array_equal(result.s11, [0j])
