"""Regressions for port-specific report values: matched input impedance of assembled multiport
matrices, per-port far-field rows and resonance minima tied with a range edge."""
import copy
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[2]
sys.path.insert(0, str(SKILL / "scripts"))
import analyze_s11 as analysis
import paper_compare as paper


def _two_port(refs=None, phase_known=True, ports_meta=None):
    """A reciprocal two-port bundle with S11 = 0.2 and S22 = -0.2 at two frequencies."""
    s = {"1,1": {"re": [0.2, 0.2], "im": [0, 0]}, "2,2": {"re": [-0.2, -0.2], "im": [0, 0]},
         "2,1": {"re": [0.5, 0.5], "im": [0, 0]}, "1,2": {"re": [0.5, 0.5], "im": [0, 0]}}
    raw = {"s11_re": [0.9, 0.9], "s11_im": [0, 0], "zin_re": [1.0, 1.0], "zin_im": [0, 0], "z_ref": 50.0}
    b = {"results": {"frequency": [1e9, 2e9],
                     "ports": {"1": copy.deepcopy(raw), "2": copy.deepcopy(raw)},
                     "sparams": {"ports": [1, 2], "z_ref": refs or [50.0, 50.0], "s": s}}}
    if not phase_known:
        b["reference"] = {"source": "CSV", "phaseKnown": False}
    if ports_meta:
        b["ports"] = ports_meta
    return b


class MatchedInputImpedance(unittest.TestCase):
    def test_wilkinson_zin_follows_reported_s11_not_raw_drive(self):
        path = ROOT / "public/projects/wilkinson-divider.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        port1 = analysis.load_bundle(str(path), data)[0]
        self.assertEqual(port1.port, "1")
        k = 397
        self.assertEqual(port1.f[k], 2.48875e9)
        raw = data["results"]["ports"]["1"]
        self.assertAlmostEqual(raw["zin_re"][k], 48.96, places=2)
        np.testing.assert_allclose(port1.zin[k], 50 * (1 + port1.s[k]) / (1 - port1.s[k]))
        self.assertAlmostEqual(port1.zin[k].real, 51.3543, places=3)
        self.assertAlmostEqual(port1.zin[k].imag, -4.2212, places=3)

    def test_frequency_dependent_real_reference(self):
        b = _two_port()
        b["results"]["ports"]["1"]["z_ref_f"] = [40.0, 60.0]
        p1, p2 = analysis.load_bundle("x.json", b)
        np.testing.assert_allclose(p1.zin, [40 * 1.2 / 0.8, 60 * 1.2 / 0.8])
        np.testing.assert_allclose(p2.zin, [50 * 0.8 / 1.2] * 2)

    def test_unknown_phase_or_invalid_reference_omits_zin(self):
        cases = {
            "unknown phase": _two_port(phase_known=False),
            "zero reference": _two_port(refs=[0.0, 50.0]),
            "nonfinite reference": _two_port(refs=[float("nan"), 50.0]),
            "boolean reference": _two_port(refs=[True, 50.0]),
            "waveguide without per-frequency reference":
                _two_port(ports_meta=[{"number": 1, "type": "waveguide"}, {"number": 2, "type": "lumped"}]),
        }
        disagreeing = _two_port()
        disagreeing["results"]["ports"]["1"].update({"z_ref": 75.0, "z_ref_f": [75.0, 75.0]})
        cases["port and matrix summaries disagree"] = disagreeing
        short = _two_port()
        short["results"]["ports"]["1"]["z_ref_f"] = [50.0]
        cases["short per-frequency reference"] = short
        negative = _two_port()
        negative["results"]["ports"]["1"]["z_ref_f"] = [50.0, -50.0]
        cases["negative per-frequency reference"] = negative
        for name, bundle in cases.items():
            with self.subTest(name):
                p1 = analysis.load_bundle("x.json", bundle)[0]
                self.assertIsNone(p1.zin)
                self.assertNotIn("zin_ohm", analysis.analyze_curve(p1)["min_s11"])


@unittest.skipUnless(__import__("importlib.util").util.find_spec("matplotlib"), "matplotlib required")
class PerPortFarField(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import plot_report
        cls.plot = plot_report

    def test_array_port_two_uses_its_own_far_field(self):
        path = ROOT / "public/projects/patch-array-4x1.json"
        with tempfile.TemporaryDirectory() as out:
            self.assertEqual(self.plot.main([str(path), "--out-dir", out, "--port", "2"]), 0)
            with open(Path(out) / "metrics.csv", encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh))
            metrics = json.loads((Path(out) / "metrics.json").read_text(encoding="utf-8"))
        self.assertEqual([(r["port"], r["dmax_dbi"], r["rad_efficiency"]) for r in rows], [("2", "6.604", "0.8726")])
        ff = metrics["results"][0]["far_field"]
        self.assertEqual([(e["f_ghz"], e["port"]) for e in ff], [(2.4525, 2.0)])

    def test_trend_uses_port_specific_directivity(self):
        curves = analysis.load_any(str(ROOT / "public/projects/patch-array-4x1.json"))
        for c in curves:
            c.n_source_ports = len(curves)
        dmax = {c.port: self.plot.far_field_for(c)[0]["dmax_dbi"] for c in curves}
        self.assertEqual(dmax, {"1": 6.661, "2": 6.604, "3": 6.604, "4": 6.661})

    def test_unlabeled_far_field_only_for_single_port_results(self):
        c = analysis.Curve("x.json", "x", "1", [1e9, 2e9], [0.1, 0.1],
                           meta={"far_field": [{"f_ghz": 1.5, "dmax_dbi": 5.0}]})
        c.n_source_ports = 1
        self.assertEqual(self.plot.far_field_for(c), [{"f_ghz": 1.5, "dmax_dbi": 5.0}])
        c.n_source_ports = 2
        self.assertEqual(self.plot.far_field_for(c), [])


class EdgeTiedMinimum(unittest.TestCase):
    def test_minimum_tied_with_either_edge_is_not_compared(self):
        f = np.array([1., 2., 3.])
        interior = np.array([-3., -12., -4.])
        for name, tied in [("right", np.array([-3., -10., -10.])), ("left", np.array([-10., -10., -3.]))]:
            with self.subTest(name):
                for sim, ref in [(tied, interior), (interior, tied)]:
                    result = paper.compare(f, sim, f, ref)
                    self.assertEqual(result["comparison_status"], "minimum_at_range_edge")
                    self.assertNotIn("resonance_verdict", result)
        self.assertEqual(paper.compare(f, interior, f, interior)["comparison_status"], "compared")


if __name__ == "__main__":
    unittest.main()
