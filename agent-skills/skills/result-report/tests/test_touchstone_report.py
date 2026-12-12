"""Regression tests for result-report Touchstone inputs. Run with unittest discover."""
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

SKILL = Path(__file__).resolve().parents[1]
FIXTURES = SKILL.parents[2] / "examples" / "import-fixtures" / "touchstone"
sys.path.insert(0, str(SKILL / "scripts"))
import analyze_s11


class ReportTouchstone(unittest.TestCase):
    def load(self, name):
        return analyze_s11.load_any(str(FIXTURES / name))

    @unittest.skipUnless(analyze_s11._touchstone_reader(), "Fairbeam Python runtime required")
    def test_v2_upper_uses_real_frequencies_and_converted_references(self):
        ports = self.load("v2_upper_3port_reference.ts")
        self.assertEqual(len(ports), 3)
        for curve in ports:
            np.testing.assert_array_equal(curve.f, [1e9, 2e9])
            self.assertEqual(curve.z_ref, 50)
            self.assertEqual(curve.meta["source_kind"], "Touchstone")
        self.assertTrue(any("50, 75, 100 ohm renormalised to 50 ohm" in w
                            for w in ports[0].meta["touchstone_warnings"]))
        np.testing.assert_allclose([p.s[0] for p in ports], [0, 0.2, 1/3], atol=1e-12)
        np.testing.assert_allclose([p.zin[0] for p in ports], [50, 75, 100])
        from_port_one = ports[0].extra["coupling_from_this_port"][0]
        self.assertEqual(from_port_one["f_max_ghz"], 2)
        self.assertEqual(from_port_one["max_db"], round(10*np.log10(0.96), 2))

    @unittest.skipUnless(analyze_s11._touchstone_reader(), "Fairbeam Python runtime required")
    def test_v2_lower_is_mirrored(self):
        ports = self.load("v2_lower_4port.ts")
        self.assertEqual(len(ports), 4)
        np.testing.assert_array_equal(ports[0].f, [1e9, 2e9])
        np.testing.assert_allclose([p.s[0] for p in ports], [.11, .22, .33, .44])
        self.assertEqual(ports[0].extra["coupling_from_this_port"][2]["max_db"],
                         ports[3].extra["coupling_from_this_port"][0]["max_db"])

    @unittest.skipUnless(analyze_s11._touchstone_reader(), "Fairbeam Python runtime required")
    def test_unsupported_network_parameter_is_explicit(self):
        with self.assertRaisesRegex(ValueError, "H-parameters are not supported"):
            self.load("h_params.s2p")

    @unittest.skipUnless(analyze_s11._touchstone_reader(), "Fairbeam Python runtime required")
    def test_standalone_matches_reader_for_v1(self):
        for name in ("noise_block.s2p", "wrapped_4port_db.s4p", "crlf_3port_ma.s3p",
                     "ri_khz_tabs.s1p", "no_option_line.s1p", "wrapped_5port_ri.s5p"):
            with self.subTest(name=name):
                expected = self.load(name)
                with patch.object(analyze_s11, "_touchstone_reader", return_value=None):
                    actual = self.load(name)
                self.assertEqual(len(expected), len(actual))
                for official, standalone in zip(expected, actual):
                    np.testing.assert_array_equal(standalone.f, official.f)
                    np.testing.assert_allclose(standalone.s, official.s)
                    self.assertEqual(standalone.z_ref, official.z_ref)
                    self.assertEqual(standalone.extra, official.extra)

    def test_source_checkout_with_numpy_but_no_native_solver(self):
        # Fresh interpreter: even when the SDK is installed on the test host,
        # the report sees a source checkout with inaccessible native modules.
        code = """
import runpy, sys
class UnavailableNative:
    def find_spec(self, fullname, path, target=None):
        if fullname.split('.')[0] in ('CSXCAD', 'openEMS'):
            raise ModuleNotFoundError('test: missing native solver', name=fullname)
sys.meta_path.insert(0, UnavailableNative())
report = runpy.run_path(sys.argv[1])
curve, = report['load_any'](sys.argv[2])
assert curve.f.tolist() == [1e9, 2e9]
try:
    report['load_any'](sys.argv[3])
except ValueError as exc:
    assert 'require the Fairbeam Python runtime' in str(exc), exc
else:
    raise AssertionError('v2 parsed without a complete Fairbeam runtime')
"""
        proc = subprocess.run([sys.executable, "-I", "-B", "-c", code,
                               str(SKILL / "scripts" / "analyze_s11.py"),
                               str(FIXTURES / "ri_khz_tabs.s1p"),
                               str(FIXTURES / "v2_upper_3port_reference.ts")],
                              capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_standalone_refuses_v2_even_if_renamed(self):
        with patch.object(analyze_s11, "_touchstone_reader", return_value=None):
            with self.assertRaisesRegex(ValueError, "Touchstone .ts files require the Fairbeam"):
                self.load("v2_upper_3port_reference.ts")
        text = (FIXTURES / "v2_upper_3port_reference.ts").read_text()
        with self.assertRaisesRegex(ValueError, "Touchstone v2 keywords require the Fairbeam"):
            analyze_s11._standalone_snp(text, "renamed.s3p")

    def test_standalone_rejects_invalid_network_records(self):
        for data, filename, error in [
            ("# Hz S RI R 50\n1 0 0\n2 0", "bad.s1p", "incomplete"),
            ("# Hz H RI R 50\n1 0 0", "bad.s1p", "unsupported standalone"),
            ("# GHz S RI R 0\n1 0 0", "bad.s1p", "reference impedance"),
        ]:
            with self.subTest(data=data), self.assertRaisesRegex(ValueError, error):
                analyze_s11._standalone_snp(data, filename)
