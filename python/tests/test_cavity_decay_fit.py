import unittest

import numpy as np

from tests import cavity_decay_fit as decay
from tests.cylindrical_cavity_fixture import GATES


class DirectCavityPole(unittest.TestCase):
    def test_signed_damping_and_dc_offset(self):
        t = np.arange(4000)*22e-12
        frequency = 4.87e9
        for alpha in (2.1e6, -1.2e6):
            with self.subTest(alpha=alpha):
                y = .17 + 2.2*np.exp(-alpha*t)*np.cos(2*np.pi*frequency*t+.31)
                fit = decay.damped_pole(t, y)
                self.assertAlmostEqual(fit["f_hz"]/frequency, 1., places=11)
                self.assertAlmostEqual(fit["alpha_s"]/alpha, 1., places=8)
                self.assertLess(fit["relative_residual"], 1e-10)
                if alpha > 0:
                    self.assertAlmostEqual(fit["q"]/(np.pi*frequency/alpha), 1., places=8)
                else:
                    self.assertIsNone(fit["q"])

    def test_small_unresolved_tone_biases_ar2_damping(self):
        t = np.arange(23000)*22e-12
        frequency, expected_q = 4.996e9, 29350.
        primary = np.exp(-np.pi*frequency/expected_q*t)*np.cos(2*np.pi*frequency*t+.2)
        remainder = .0012*np.cos(2*np.pi*9.22e9*t-.7)
        fits = decay.compare_window(t, [primary+remainder, .8*primary-remainder], 0., t[-1])
        for row in fits:
            with self.subTest(probe=row["probe"]):
                self.assertGreater(abs(row["ar2"]["q"]/expected_q-1), .02)
                self.assertLess(abs(row["direct"]["q"]/expected_q-1), .001)
                self.assertLess(row["direct"]["relative_residual"], GATES["residual"])

    def test_weak_residual_with_thousands_of_carrier_cycles(self):
        elapsed = np.arange(22_544)*22.202316992317595e-12
        frequency, expected_q = 4_995_531_926., 29_414.
        alpha = np.pi*frequency/expected_q
        primary = np.exp(-alpha*elapsed)*np.cos(2*np.pi*frequency*elapsed-2.1035)
        secondary = np.zeros_like(elapsed)
        for tone, amplitude, phase in [
            (9.22e9, 2.8889e-5, -.086291),
            (11.371e9, 4.6524e-5, .62053),
            (7.061e9, 3.6418e-5, .1958),
            (13.21e9, 3.864e-5, -.77049),
        ]:
            secondary += amplitude*np.cos(2*np.pi*tone*elapsed+phase)

        result = decay.damped_pole(elapsed+2.4e-6, .17+primary+secondary)
        self.assertLess(abs(result["f_hz"]/frequency-1.), 1e-8)
        self.assertLess(abs(result["q"]/expected_q-1.), 1e-4)
        self.assertLess(result["relative_residual"], 2e-4)

    def test_large_mode_mixture_remains_visible_in_residual(self):
        t = np.arange(7500)*22e-12
        y = np.exp(-1e6*t)*np.cos(2*np.pi*5e9*t) + .05*np.cos(2*np.pi*5.13e9*t)
        result = decay.damped_pole(t, y)
        self.assertGreater(result["relative_residual"], GATES["residual"])

    def test_gaps_across_window_edges_are_rejected_before_fitting(self):
        t = np.arange(500) * 22e-12
        voltage = np.exp(-2e6 * t) * np.cos(2 * np.pi * 5e9 * t)
        for edge in (5e-9, 10e-9):
            keep = np.abs(t - edge) > .5e-9
            with self.subTest(edge=edge), self.assertRaisesRegex(ValueError, "Incomplete"):
                decay.compare_window(t[keep], [voltage[keep]], 5e-9, 10e-9)

    def test_missing_and_invalid_samples_are_rejected(self):
        t = np.arange(500)*22e-12
        y = np.cos(2*np.pi*5e9*t)
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            decay.compare_window(t, [y], 0., 2*t[-1])
        with self.assertRaises(ValueError):
            decay.compare_window(t[::-1], [y], 0., t[-1])
        for signal in (y[:-1], np.zeros_like(y), y*np.nan):
            with self.subTest(shape=signal.shape):
                with self.assertRaises(ValueError):
                    decay.damped_pole(t, signal)


if __name__ == "__main__":
    unittest.main()
