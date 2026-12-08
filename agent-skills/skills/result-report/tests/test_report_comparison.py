"""Offline controls for the report tools, using retained Fairbeam spectra and reference fixtures."""
import json
import math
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


class ReportComparison(unittest.TestCase):
    def test_paper_landmarks_in_stored_sierpinski_run(self):
        path = ROOT / "public/projects/sierpinski-monopole--iterations-3.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        result = analysis.analyze_paths([str(path)])["files"][0]
        self.assertEqual(result["source_kind"], "Fairbeam result bundle")
        self.assertEqual(result["run"]["timesteps"], 4930)
        curve = result["ports"][0]
        self.assertEqual(curve["n_points"], 801)
        points = data["results"]["ports"]["1"]
        db = [20 * math.log10(math.hypot(re, im)) for re, im in zip(points["s11_re"], points["s11_im"])]
        frequencies = np.array(data["results"]["frequency"]) / 1e9
        # Scaled Puente et al. measurements reported in docs/RESULTS.md, no measured curve supplied.
        for measured_ghz, expected_ghz in [(1.74, 3.303125), (3.51, 6.21875)]:
            scaled = measured_ghz * 89 / 48
            i = min(np.where(abs(frequencies / scaled - 1) < 0.15)[0], key=db.__getitem__)
            self.assertAlmostEqual(frequencies[i], expected_ghz)
            self.assertIn((expected_ghz, round(db[i], 2)), [(r["f_ghz"], r["s11_db"]) for r in curve["resonances"]])

    def test_imported_references_keep_origin_and_unknown_phase(self):
        p = ROOT / "examples/import-fixtures/patch_75ohm.s1p"
        result = analysis.analyze_paths([str(p)])
        self.assertEqual(result["files"][0]["source_kind"], "Touchstone")
        self.assertNotIn("Simulated with openEMS", analysis.text_table(result))
        reference = {"reference": {"source": "CSV", "phaseKnown": False},
                     "results": {"frequency": [1e9, 2e9], "ports": {"1": {
                         "s11_re": [0.1, 0.2], "s11_im": [0, 0], "zin_re": [None, None], "zin_im": [None, None]}}}}
        curve = analysis.load_bundle("magnitude.json", reference)[0]
        metrics = analysis.analyze_curve(curve)
        self.assertEqual(metrics["source_kind"], "Imported CSV data")
        self.assertNotIn("zin_ohm", metrics["min_s11"])
        json.dumps(metrics, allow_nan=False)

    def test_no_comparison_outside_shared_frequency_range(self):
        low, high = [analysis.load_any(str(ROOT / f"public/projects/hf-dipole-{band}mhz.json"))[0] for band in (7, 14)]
        result = paper.compare(low.f / 1e9, low.db, high.f / 1e9, high.db)
        self.assertEqual(result["comparison_status"], "no_common_range")
        self.assertNotIn("resonance_verdict", result)
        self.assertNotIn("sim_band", result)
        sparse = paper.compare(np.array([1., 2., 3.]), np.array([-10., -20., -12.]),
                               np.array([2.8, 2.9]), np.array([-15., -11.]))
        self.assertEqual(sparse["comparison_status"], "insufficient_common_samples")
        self.assertNotIn("resonance_deviation_pct", sparse)

    def test_partial_overlap_ignores_deeper_minimum_outside_it(self):
        sf, sd = np.array([2., 3., 4., 5., 6.]), np.array([0., -20., 0., -50., 0.])
        rf, rd = np.array([1., 2., 3., 4.]), np.array([-40., 0., -15., 0.])
        result = paper.compare(sf, sd, rf, rd)
        self.assertEqual(result["comparison_status"], "compared")
        self.assertEqual(result["common_range_ghz"], [2., 4.])
        self.assertEqual(result["resonance_deviation_pct"], 0.)
        self.assertEqual(result["paper_resonance"]["s11_db"], -15.)
        self.assertEqual(result["rms_difference_db"], round(math.sqrt(25/3), 2))
        edge = paper.compare(sf, sd, rf, np.array([0., -40., -15., 0.]))
        self.assertEqual(edge["comparison_status"], "minimum_at_range_edge")
        self.assertNotIn("resonance_verdict", edge)

    def test_decimal_comma_reference_and_other_csv_dialects(self):
        f, db = paper.read_csv(ROOT / "examples/import-fixtures/patch_generic_semicolon.csv")
        self.assertEqual(len(f), 201)
        np.testing.assert_allclose([f[0], f[-1], db[0], db[-1]], [1.01, 3.03, -0.0048, -0.1047])
        for separator in [",", ";", "\t", " "]:
            with self.subTest(separator=separator), tempfile.TemporaryDirectory() as folder:
                p = Path(folder) / "paper.csv"
                p.write_text(f"frequency{separator}S11\n1000{separator}-5.25\n2000{separator}-9\n", encoding="utf8")
                f, db = paper.read_csv(p, "MHz")
                np.testing.assert_allclose(f, [1,2])
                np.testing.assert_allclose(db, [-5.25,-9])

    def test_bad_or_ambiguous_reference_fails_at_its_input(self):
        for row in ["2.0,3,4", "2.0,nan", "bad,2", "1,-12"]:
            with self.subTest(row=row), tempfile.TemporaryDirectory() as folder:
                p = Path(folder) / "paper.csv"
                p.write_text(f"f,S11\n1,-10\n{row}\n3,-14\n", encoding="utf8")
                with self.assertRaisesRegex(ValueError, "paper.csv"):
                    paper.read_csv(p)


if __name__ == "__main__":
    unittest.main()
