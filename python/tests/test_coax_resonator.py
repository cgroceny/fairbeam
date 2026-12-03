r"""Unloaded coaxial resonator checks; native runs are explicitly opt-in.

From python/ with the openEMS environment:
python -m unittest tests.test_coax_resonator -q
python -m tests.test_coax_resonator --preflight --out C:\Temp\coax-preflight
python -m tests.test_coax_resonator --fdtd --case air_copper --cap-ns 300 --out C:\Temp\coax-pilot
python -m tests.test_coax_resonator --fdtd --rate-mcps 100 --out C:\Temp\coax-study
python -m tests.test_coax_resonator --analyse --out C:\Temp\coax-study
python -m tests.test_coax_resonator --fdtd --cases ptfe_dielectric --rate-mcps 70 --out C:\Temp\coax-dielectric

The rate is a conservative measured throughput, not a permission override.
Every owned native worker has a 30-minute, suspend-inclusive deadline. No
ordinary unittest starts FDTD. Results and raw geometry stay outside Git.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import numpy as np

from fairbeam.procutil import popen_group, release_group, terminate_group
from tests import coax_resonator_fixture as fixture
from tests.coax_resonator_fixture import audit_header, configurations, forecast


def cap_seconds(cap_ns):
    # Division preserves the default CAP_S exactly through the CLI round trip;
    # multiplication by the rounded binary literal 1e-9 overshoots the bound.
    return cap_ns / 1e9


def preflight(out, rate_mcps, kinds=fixture.KINDS, seam=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    for name, n, angular, margin in configurations():
        for kind in kinds:
            sim, meta = fixture.build(n, kind, angular, margin)
            path = out / f"{name}_{kind}.xml"
            sim.fdtd.Write2XML(str(path))
            rows.append(dict(config=name, **meta, xml_sha256=fixture.sha(path),
                             estimated_seconds=forecast(meta, rate_mcps)))
    record = dict(source_sha256=fixture.identity(), gates=fixture.GATES,
                  rate_mcps=rate_mcps, rows=rows, qualified=False)
    if seam is not None:
        record["runtime"] = fixture.runtime_identity(seam)
    fixture.save(out / "preflight.json", record)
    return record


def wait_owned(proc, seconds=1800):
    """The wall clock includes laptop suspend; never terminate unrelated PIDs."""
    start, wall = time.monotonic(), time.time()
    while True:
        remaining = seconds - max(time.monotonic() - start, time.time() - wall)
        if remaining <= 0:
            if proc.poll() is None:
                terminate_group(proc.pid, grace=0, job=proc.win_job)
            proc.wait(timeout=15)
            raise TimeoutError(f"owned FDTD worker exceeded its {seconds:g}-second deadline")
        try:
            code = proc.wait(timeout=min(1., remaining))
            if max(time.monotonic() - start, time.time() - wall) > seconds:
                raise TimeoutError(f"owned FDTD worker returned after its {seconds:g}-second deadline")
            return code
        except subprocess.TimeoutExpired:
            pass


def acquire_serial(out, n, kind, angular, margin, cap_s, rate_mcps, seam=None):
    out = Path(out).resolve()
    worker_path = out.with_name(out.name + ".worker.json")
    if out.exists() or worker_path.exists() or worker_path.is_symlink():
        raise ValueError(f"acquisition already exists: {out}")
    _, meta = fixture.build(n, kind, angular, margin, cap_s)
    estimate = forecast(meta, rate_mcps)
    if estimate > 1800:
        raise ValueError(f"forecast {estimate / 60:.1f} minutes exceeds 30; defer this case")
    out.parent.mkdir(parents=True, exist_ok=True)
    log_path = out.with_name(out.name + ".log")
    command = [sys.executable, "-m", "tests.test_coax_resonator", "--fdtd", "--worker-case",
               "--case", kind, "--mesh", str(n), "--angular", str(angular), "--margin", str(margin),
               "--cap-ns", str(cap_s * 1e9), "--out", str(out)]
    if seam is not None:
        command.extend(["--windows-seam", seam])
    with log_path.open("x", encoding="utf-8") as log:
        proc = popen_group(command, cwd=Path(__file__).resolve().parents[1],
                           stdout=log, stderr=subprocess.STDOUT,
                           env={**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
        started, wall = time.monotonic(), time.time()
        code = None
        try:
            code = wait_owned(proc)
        finally:
            if proc.poll() is None:
                terminate_group(proc.pid, grace=0, job=proc.win_job)
                proc.wait(timeout=15)
            release_group(proc)
            record = dict(command=command, pid=proc.pid, exit_code=code,
                          estimated_seconds=estimate, rate_mcps=rate_mcps,
                          monotonic_seconds=time.monotonic() - started, wall_seconds=time.time() - wall)
            with worker_path.open("x", encoding="utf-8") as worker:
                worker.write(json.dumps(record, indent=2, allow_nan=False) + "\n")
    if code:
        raise RuntimeError(f"FDTD worker exit {code}; retained {log_path}")
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    report["native_header"] = audit_header(log_path.read_text(encoding="utf-8"), report, seam)
    if seam is not None:
        report["log_sha256"] = fixture.sha(log_path)
    fixture.save(out / "report.json", report)
    return fixture.read(out, seam)


class CoaxResonatorTests(unittest.TestCase):
    def test_distributed_loss_dimensions(self):
        ref = fixture.reference("air_copper")
        self.assertAlmostEqual(ref["length_m"] * 1e3, 29.9792458, places=7)
        self.assertAlmostEqual(ref["q_unloaded"], 2373.309112, places=5)
        self.assertAlmostEqual(ref["zc_ohm"], 83.1201188, places=6)
        self.assertAlmostEqual(ref["skin_depth_m"] * 1e6, .934590006, places=7)
        # Integrate an independent radial TEM field-energy / wall-loss model.
        r = np.geomspace(fixture.A, fixture.B, 20001)
        radial = np.trapezoid(1 / r, r)
        q = (2 * np.pi * fixture.F0 * fixture.MUE0 * radial /
             (ref["rs_ohm"] * (1 / fixture.A + 1 / fixture.B)))
        self.assertLess(abs(q / ref["q_unloaded"] - 1), 1e-8)

    def test_reciprocal_q_and_constant_dielectric_conductivity(self):
        air = fixture.reference("air_copper")
        copper = fixture.reference("ptfe_copper")
        dielectric = fixture.reference("ptfe_dielectric")
        both = fixture.reference("ptfe_both")
        self.assertEqual(air["qc"], copper["qc"])
        self.assertEqual(dielectric["q_unloaded"], 2500.)
        self.assertAlmostEqual(1 / both["q_unloaded"], 1 / copper["q_unloaded"] + 1 / dielectric["q_unloaded"])
        self.assertAlmostEqual(both["sigma_dielectric"], .000231431211659, places=14)
        self.assertFalse(both["end_cap_loss_included"])

    def test_sheet_surrogate_is_explicit_and_not_fitted(self):
        surrogate = fixture.reference("air_copper")
        native = fixture.reference("air_native_sheet")
        self.assertEqual(surrogate["sheet_sigma"], fixture.SIGMA / 4)
        self.assertEqual(native["sheet_sigma"], fixture.SIGMA)
        self.assertEqual(surrogate["q_unloaded"], native["q_unloaded"])

    def test_free_pole_against_known_damped_oscillator(self):
        t = np.arange(0, 200e-9, 2e-12)
        for q in (1200., 2400.):
            alpha, omega = np.pi * 5e9 / q, 2 * np.pi * 5e9
            y = np.exp(-alpha * t) * np.cos(omega * t + .23) + .013
            result = fixture.field_pole(t, y)
            self.assertLess(abs(result["f_hz"] / 5e9 - 1), 1e-9)
            self.assertLess(abs(result["q"] / q - 1), 1e-7)
            self.assertLess(result["relative_residual"], 1e-12)

    def test_pole_rejects_growth_dc_and_bad_clock(self):
        t = np.arange(2000) * 2e-12
        for y in (np.zeros(len(t)), np.exp(1e7 * t) * np.cos(2 * np.pi * 5e9 * t)):
            with self.assertRaises(ValueError):
                fixture.field_pole(t, y)
        bad = t.copy()
        bad[100] += .8e-12
        with self.assertRaisesRegex(ValueError, "clock"):
            fixture.field_pole(bad, np.cos(2 * np.pi * 5e9 * t))

    def test_mixed_modes_expose_fit_residual(self):
        t = np.arange(6000) * 5e-12
        y = np.exp(-1e7 * t) * (np.cos(2 * np.pi * 5e9 * t) + .5 * np.cos(2 * np.pi * 8e9 * t))
        result = fixture.field_pole(t, y)
        self.assertGreater(result["relative_residual"], fixture.GATES["ar_residual"])

    def test_independent_energy_slope_and_growth_rejection(self):
        t = np.linspace(10e-9, 1e-6, 100)
        f, q = 5e9, 2400.
        result = fixture.energy_decay(t, 3 * np.exp(-2 * np.pi * f * t / q), f)
        self.assertLess(abs(result["q"] / q - 1), 1e-12)
        self.assertGreater(result["fitted_span_db"], 30)
        self.assertLess(result["log_rms"], 1e-12)
        for energy in (np.ones(100), np.exp(t * 1e7), np.zeros(100)):
            with self.assertRaises(ValueError):
                fixture.energy_decay(t, energy, f)
        with self.assertRaisesRegex(ValueError, "20"):
            fixture.energy_decay(t[:19], np.exp(-t[:19] * 1e7), f)

    def test_sparse_noisy_energy_is_not_silently_qualified(self):
        t = np.linspace(10e-9, 1e-6, 40)
        energy = np.exp(-2 * np.pi * 5e9 * t / 2400) * np.exp(np.sin(np.arange(40)) * 2)
        result = fixture.energy_decay(t, energy, 5e9)
        self.assertGreater(result["log_rms"], fixture.GATES["energy_log_rms"])

    def test_phase_corrected_energy_envelope_without_target_q(self):
        rng = np.random.default_rng(31)
        t = np.sort(rng.uniform(20e-9, 1.4e-6, 101))
        f, q = 4.993e9, 1903.
        energy = np.exp(-2 * np.pi * f * t / q) * (1 + .73 * np.cos(4 * np.pi * f * t + .31))
        result = fixture.energy_decay(t, energy, f, phase_corrected=True)
        self.assertLess(abs(result["q"] / q - 1), 1e-7)
        self.assertLess(result["log_rms"], 1e-7)
        self.assertGreater(result["plain_log_fit"]["log_rms"], .4)

    def test_geometry_and_exact_anchors(self):
        sim, meta = fixture.build(12, "ptfe_both")
        radius, angle, z = [np.asarray(sim.mesh.GetLines(axis)) for axis in "xyz"]
        self.assertIn(1., radius)
        self.assertIn(4., radius)
        self.assertGreater(radius[0], 0)
        self.assertEqual(angle[-1], 2 * np.pi)
        self.assertAlmostEqual((z[0] + z[1]) / 2, 0.)
        self.assertAlmostEqual((z[-2] + z[-1]) / 2, meta["reference"]["length_m"] / sim.unit)
        self.assertEqual(sim.boundaries, ["PEC"] * 4 + ["PMC"] * 2)
        self.assertEqual(meta["native_lines"], [17, 6, 122])
        self.assertEqual(meta["reported_grid_lines"], [17, 4, 122])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "input.xml"
            sim.fdtd.Write2XML(str(path))
            xml = ET.parse(path).getroot()
            self.assertEqual(xml.find("FDTD").get("CylinderCoords"), "1")
            properties = xml.find("ContinuousStructure/Properties")
            sheets = properties.findall("ConductingSheet")
            self.assertEqual(len(sheets), 2)
            self.assertTrue(all(float(s.get("Conductivity")) == fixture.SIGMA / 4 for s in sheets))
            metals = properties.findall("Metal")
            self.assertEqual(len(metals), 2)
            self.assertTrue(all(len(m.find("Primitives").findall("Box")) == 1 for m in metals))
        with self.assertRaisesRegex(ValueError, "Cartesian"):
            sim.to_bundle()

    def test_independent_angular_and_enclosure_controls(self):
        sims = [fixture.build(12, "air_copper", angular, margin) for angular, margin in ((4, 2), (8, 2), (4, 3))]
        for _, meta in sims:
            self.assertEqual(meta["reference"], sims[0][1]["reference"])
        self.assertEqual(sims[1][1]["native_lines"][1], 10)
        self.assertEqual(sims[2][1]["native_lines"][0], 19)
        self.assertEqual(sims[0][1]["native_lines"][2], sims[2][1]["native_lines"][2])
        clock = fixture.build(12, "air_copper", angular=16)[1]["declared_dt_s"]
        self.assertEqual(clock, sims[0][1]["declared_dt_s"])
        self.assertEqual(clock, sims[1][1]["declared_dt_s"])

    def test_invalid_mesh_and_budget_rejected_before_run(self):
        for n in (True, 0, 8., 10, 20):
            with self.assertRaises(ValueError):
                fixture.build(n, "air_copper")
        with self.assertRaises(ValueError):
            fixture.build(8, "air_copper", margin=3)
        _, meta = fixture.build(16, "air_copper")
        self.assertGreater(forecast(meta, 1), 1800)
        with tempfile.TemporaryDirectory() as temp:
            with patch(__name__ + ".popen_group") as spawn:
                with self.assertRaisesRegex(ValueError, "defer"):
                    acquire_serial(Path(temp) / "unstarted", 16, "air_copper", 4, 2, fixture.CAP_S, 1)
                spawn.assert_not_called()

    def test_suspend_inclusive_owned_worker_deadline(self):
        class Process:
            pid, win_job = 12345, object()
            def poll(self):
                return None
            def wait(self, timeout):
                return 1
        proc = Process()
        with patch(__name__ + ".time.monotonic", side_effect=[10., 10.1]), \
             patch(__name__ + ".time.time", side_effect=[100., 2000.]), \
             patch(__name__ + ".terminate_group") as stop:
            with self.assertRaises(TimeoutError):
                wait_owned(proc)
            stop.assert_called_once_with(proc.pid, grace=0, job=proc.win_job)

    def test_finished_worker_cannot_hide_suspend_elapsed_time(self):
        class Process:
            def wait(self, timeout):
                return 0
        with patch(__name__ + ".time.monotonic", side_effect=[10., 10.1, 10.2]), \
             patch(__name__ + ".time.time", side_effect=[100., 100.1, 2000.]):
            with self.assertRaisesRegex(TimeoutError, "returned after"):
                wait_owned(Process())

    def test_native_header_audit_rejects_different_engine_grid_and_clock(self):
        meta = dict(reported_grid_lines=[13, 4, 82], native_cells=6396,
                    native=dict(dt_s=6.595721063542681e-13))
        text = ("openEMS 64bit -- version v0.37.0-rc3\nfixed number of threads: 1\n"
                "FDTD simulation size: 13x4x82 --> 6396 FDTD cells\n"
                "Exact-endcriteria: evaluating the end criteria every 137 timestep(s)")
        self.assertEqual(audit_header(text, meta)["nyquist_interval"], 137)
        for old, new in (("0.37.0-rc3", "0.38"), ("13x4", "13x6"), ("every 137", "every 138"),
                         ("threads: 1", "threads: 4")):
            with self.assertRaises(ValueError):
                audit_header(text.replace(old, new), meta)

    def test_study_rejects_duplicate_or_diagnostic_loss_cohorts(self):
        for kinds in ((), ("air_copper", "air_copper"), ("air_native_sheet",)):
            with self.assertRaises(ValueError):
                fixture.study("unused", kinds=kinds)

    def test_seam_requires_actual_loaded_path_and_distinguishes_rebuilds(self):
        with tempfile.TemporaryDirectory() as temp:
            dll = Path(temp).resolve() / "openEMS.dll"
            dll.write_bytes(b"synthetic local build")
            digest = fixture.sha(dll)
            with patch.object(sys, "platform", "win32"), \
                 patch.object(fixture.openEMS, "__version__", "0.37.0rc3"), \
                 patch.dict(os.environ, {"OPENEMS_INSTALL_PATH": temp, fixture.SEAM_FLAG: "periodic"}), \
                 patch.object(fixture, "loaded_openems_dll", return_value=dll) as loaded:
                self.assertEqual(fixture.seam_identity(digest.upper())["build"], "local")
                for token in ("candidate002", "0" * 64, fixture.SEAM_002_SHA256, "yes"):
                    with self.assertRaises(ValueError):
                        fixture.seam_identity(token)
                with patch.object(fixture, "sha", return_value=fixture.SEAM_002_SHA256):
                    self.assertEqual(fixture.seam_identity("candidate002")["build"], "candidate002")
                loaded.return_value = dll.parent / "wrong" / dll.name
                with self.assertRaisesRegex(ValueError, "path"):
                    fixture.seam_identity(digest)
                loaded.return_value = dll
                with patch.dict(os.environ, {fixture.SEAM_FLAG: "1"}), self.assertRaises(ValueError):
                    fixture.seam_identity(digest)
                with patch.object(sys, "platform", "linux"), self.assertRaises(ValueError):
                    fixture.seam_identity(digest)

    def test_seam_reaudits_worker_log_and_declaration(self):
        token = "candidate002"
        meta = dict(kind="air_copper", reported_grid_lines=[13, 4, 82], native_cells=6396, max_timesteps=1000,
                    native=dict(dt_s=6.595721063542681e-13), gates=fixture.GATES,
                    runtime=dict(windows_seam=dict(build=token)), source_sha256=fixture.identity(),
                    input_sha256="test", run=dict(engine="cpu", threads=1, exact_endcriteria=True))
        text = (f"openEMS 64bit -- version {fixture.SEAM_VERSION}\nfixed number of threads: 1\n"
                "FDTD simulation size: 13x4x82 --> 6396 FDTD cells\n"
                "Exact-endcriteria: evaluating the end criteria every 137 timestep(s)\n"
                f"{fixture.SEAM_MARKER}\n")
        with self.assertRaises(ValueError):
            audit_header(text, meta)
        for bad in (text.replace(fixture.SEAM_VERSION, "v0.37.0-rc3"),
                    text.replace(fixture.SEAM_MARKER, ""), text + fixture.SEAM_MARKER,
                    text.replace("threads: 1", "threads: 10")):
            with self.assertRaises(ValueError):
                audit_header(bad, meta, token)
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "run"
            out.mkdir()
            log = out.with_suffix(".log")
            log.write_text(text + json.dumps(meta, indent=2), encoding="utf-8")
            worker = dict(command=["--windows-seam", token], exit_code=0,
                          estimated_seconds=forecast(meta, 50), rate_mcps=50, monotonic_seconds=98, wall_seconds=99)
            fixture.save(out.with_suffix(".worker.json"), worker)
            fixture.save(out / "declared.json", {k: v for k, v in meta.items() if k not in ("run", "native")})
            meta.update(native_header=audit_header(text, meta, token), log_sha256=fixture.sha(log))
            fixture.audit_seam_record(out, meta, token)
            fixture.save(out / "report.json", meta)
            with patch.object(fixture, "runtime_identity", return_value={}), self.assertRaisesRegex(ValueError, "identity"):
                fixture.read(out)
            with self.assertRaisesRegex(ValueError, "gates"):
                fixture.audit_seam_record(out, dict(meta, gates={}), token)
            with self.assertRaisesRegex(ValueError, "max_timesteps"):
                fixture.audit_seam_record(out, dict(meta, max_timesteps=999), token)
            with self.assertRaisesRegex(ValueError, "worker output"):
                fixture.audit_seam_record(out, dict(meta, data_sha256="other"), token)
            for change in (dict(command=[]), dict(exit_code=1), dict(wall_seconds=1801)):
                fixture.save(out.with_suffix(".worker.json"), {**worker, **change})
                with self.assertRaisesRegex(ValueError, "worker"):
                    fixture.audit_seam_record(out, meta, token)
            fixture.save(out.with_suffix(".worker.json"), worker)
            log.write_text(text + "changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "log"):
                fixture.audit_seam_record(out, meta, token)

    def test_seam_study_refuses_another_builds_preflight(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp) / "preflight"
            directory.mkdir()
            record = dict(runtime={"windows_seam": {"build": "local"}}, gates=fixture.GATES,
                          source_sha256=fixture.identity())
            fixture.save(directory / "preflight.json", record)
            with patch.object(fixture, "runtime_identity", return_value={"windows_seam": {"build": "candidate002"}}):
                with self.assertRaisesRegex(ValueError, "preflight"):
                    fixture.study(temp, kinds=["air_copper"], seam="candidate002")

    def test_seam_study_checks_full_plan_and_physical_xml(self):
        runtime = dict(windows_seam={"build": "local"})
        with tempfile.TemporaryDirectory() as temp, patch.object(fixture, "runtime_identity", return_value=runtime):
            root = Path(temp)
            pre = root / "preflight"
            plan = preflight(pre, 100, ["air_copper"], "test")
            for row in plan["rows"]:
                case = root / row["config"] / "air_copper"
                case.mkdir(parents=True)
                xml = pre / (row["config"] + "_air_copper.xml")
                (case / "input.xml").write_bytes(xml.read_bytes())
                fixture.save(case / "report.json", dict(row, runtime=runtime))
            self.assertEqual(fixture.audit_seam_preflight(root, "test"), runtime["windows_seam"])
            for rows in (plan["rows"][:-1], plan["rows"][::-1], [plan["rows"][0]] * 5):
                fixture.save(pre / "preflight.json", dict(plan, rows=rows))
                with self.assertRaisesRegex(ValueError, "preflight"):
                    fixture.audit_seam_preflight(root, "test")
            fixture.save(pre / "preflight.json", plan)
            report = dict(row, runtime=runtime)
            for change in (dict(cap_s=300e-9), dict(n=16)):
                fixture.save(case / "report.json", {**report, **change})
                with self.assertRaisesRegex(ValueError, "full-cap"):
                    fixture.audit_seam_preflight(root, "test")
            fixture.save(case / "report.json", report)
            (case / "input.xml").write_text("<wrong/>", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "physical input"):
                fixture.audit_seam_preflight(root, "test")
            xml.write_text("<wrong/>", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "XML"):
                fixture.audit_seam_preflight(root, "test")
            xml.unlink()
            with self.assertRaises(FileNotFoundError):
                fixture.audit_seam_preflight(root, "test")

    def test_seam_checks_slowest_forecast_before_starting_any_worker(self):
        argv = ["coax", "--fdtd", "--cases", "air_copper", "--windows-seam", "candidate002", "--out", "unused"]
        plan = dict(rows=[dict(estimated_seconds=t) for t in (300, 1801)])
        with patch.object(sys, "argv", argv), patch.object(fixture, "seam_identity"), \
             patch(__name__ + ".preflight", return_value=plan), patch(__name__ + ".acquire_serial") as start:
            with self.assertRaisesRegex(ValueError, "forecast"):
                main()
            start.assert_not_called()

    def test_seam_study_stops_after_first_mismatch(self):
        argv = ["coax", "--fdtd", "--cases", "air_copper", "--windows-seam", "candidate002", "--out", "unused"]
        plan = dict(rows=[dict(estimated_seconds=300)] * 5)
        with patch.object(sys, "argv", argv), patch.object(fixture, "seam_identity"), \
             patch(__name__ + ".preflight", return_value=plan), patch("builtins.print"), \
             patch(__name__ + ".acquire_serial", return_value={"matches": False}) as start:
            with self.assertRaisesRegex(ValueError, "n8"):
                main()
            self.assertEqual(start.call_count, 1)

    def test_failed_worker_evidence_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as temp, patch(__name__ + ".popen_group") as launch:
            for suffix in (".log", ".worker.json"):
                path = Path(temp) / ("test" + suffix)
                path.write_bytes(b"retained")
                with self.assertRaises((FileExistsError, ValueError)):
                    acquire_serial(Path(temp) / "test", 8, "air_copper", 4, 2, fixture.CAP_S, 100)
                self.assertEqual(path.read_bytes(), b"retained")
                path.unlink()
            launch.assert_not_called()

    def test_default_cap_round_trips_through_worker_nanoseconds(self):
        cap = cap_seconds(float(str(fixture.CAP_S * 1e9)))
        self.assertEqual(cap, fixture.CAP_S)
        _, original = fixture.build(8, "ptfe_dielectric")
        _, worker = fixture.build(8, "ptfe_dielectric", cap_s=cap)
        self.assertEqual(original, worker)
        with self.assertRaises(ValueError):
            fixture.build(8, "ptfe_dielectric", cap_s=cap_seconds(1600.001))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--preflight", action="store_true")
    actions.add_argument("--fdtd", action="store_true")
    actions.add_argument("--analyse", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", choices=fixture.KINDS + ("air_native_sheet",))
    parser.add_argument("--cases", nargs="+", choices=fixture.KINDS, default=list(fixture.KINDS),
                        help="loss families for the complete mesh/angular/enclosure study")
    parser.add_argument("--mesh", type=int, default=8)
    parser.add_argument("--angular", type=int, default=4)
    parser.add_argument("--margin", type=int, default=2)
    parser.add_argument("--cap-ns", type=float, default=fixture.CAP_S * 1e9)
    parser.add_argument("--rate-mcps", type=float, default=20.)
    parser.add_argument("--windows-seam", metavar="candidate002|SHA256",
                        help="verify an isolated periodic-sheet Windows DLL for air_copper")
    parser.add_argument("--worker-case", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    seam = args.windows_seam
    if seam is not None:
        if ((args.case and args.case != "air_copper")
                or ((args.preflight or not args.case) and args.cases != ["air_copper"])):
            parser.error("--windows-seam requires --case air_copper or --cases air_copper for a study")
        fixture.seam_identity(seam)
        seam = seam.lower()
    if args.preflight:
        record = preflight(args.out, args.rate_mcps, args.cases, seam)
        print(json.dumps(dict(cases=len(record["rows"]),
                              max_forecast_seconds=max(r["estimated_seconds"] for r in record["rows"]))))
    elif args.analyse:
        result = fixture.read(args.out, seam) if args.case else fixture.study(args.out, kinds=args.cases, seam=seam)
        print(json.dumps(result, indent=2))
    elif args.worker_case:
        if not args.case:
            parser.error("worker requires a case")
        print(json.dumps(fixture.acquire(args.out, args.mesh, args.case, args.angular, args.margin,
                                         cap_seconds(args.cap_ns), seam), indent=2))
    elif args.case:
        print(json.dumps(acquire_serial(args.out, args.mesh, args.case, args.angular, args.margin,
                                        cap_seconds(args.cap_ns), args.rate_mcps, seam), indent=2))
    else:
        plan = preflight(args.out / "preflight", args.rate_mcps, args.cases, seam)
        if seam is not None and any(row["estimated_seconds"] > 1800 for row in plan["rows"]):
            raise ValueError("seam study forecast exceeds 30 minutes for at least one case")
        for name, n, angular, margin in configurations():
            for kind in args.cases:
                row = acquire_serial(args.out / name / kind, n, kind, angular, margin,
                                     fixture.CAP_S, args.rate_mcps, seam)
                print(json.dumps(row), flush=True)
                if seam is not None and not row["matches"]:
                    raise ValueError(f"{name} failed the air_copper limits. Study stopped.")
        result = fixture.study(args.out, kinds=args.cases, seam=seam)
        print(json.dumps(result, indent=2))
        if seam is not None and not result["air_copper"]["qualified"]:
            raise ValueError("air_copper mesh or control comparison failed")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        unittest.main()
    else:
        main()
