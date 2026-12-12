"""Pure controls for the optional native interface measurement reader."""
import math
import struct
import unittest

from tests import lorentz_interface_fixture as f


def synthetic(width, enabled, *, reverse=False):
    lines = ["preprocessing only", "Multithreaded operator using 1 threads.", "Max. number of timesteps: 100000"]
    if enabled:
        lines.append("Experimental electric Lorentz quadrature enabled")
    for z in (3, 5):
        ratio = 1 if z == 3 else (1 + width) / 2
        area = 1e-6 * ratio
        vacuum = f.EPS0 * 1e-3
        mass = vacuum * (3.5 if z == 3 else (3.5 + width) / 2)
        participating = (vacuum * 1.75) if enabled and z == 5 else mass
        if reverse and z == 5:
            participating = vacuum * (3.5 - width) / 2
        l_h = 1 / ((math.tau * 2e9)**2 * participating)
        r = l_h / 50e-12
        c = 1 / ((math.tau * 1e10)**2 * l_h)
        dt = 1e-13
        vi = dt / mass
        a = (2*l_h - dt*r) / (2*l_h + dt*r)
        b = dt * vi / (l_h + .5*dt*r)
        g = dt / (vi * c)
        lines.append("FB380 " + " ".join(map(str, (z, dt, mass, l_h, r, c, vi, a, b, g, area, .001))))
        stored = struct.unpack("fff", struct.pack("fff", a, b, g))
        lines.append(f"FBSTORE {z} " + " ".join(map(str, stored)))
    return "\n".join(lines)


class LorentzInterface(unittest.TestCase):
    def test_only_polarized_mass_contributes(self):
        for width in (1, 1.5, 3):
            for enabled in (False, True):
                with self.subTest(upper_mm=width, enabled=enabled):
                    row = f.read_log(synthetic(width, enabled), 1, False, enabled, width)
                    self.assertLess(row["homogeneous"]["loss_rel"], 1e-4)
                    self.assertAlmostEqual(row["interface"]["loss_rel"], 0 if enabled else width / 3.5,
                                           delta=1e-4)

    def test_equal_size_error_in_the_other_direction_is_not_the_stock_control(self):
        with self.assertRaisesRegex(ValueError, "bias"):
            f.read_log(synthetic(1, False, reverse=True), 1, False, False, 1)

    def test_replay_requires_finished_setup_both_edges_and_stored_values(self):
        text = synthetic(1, True)
        for changed in (text.replace("Max. number", "Missing"), text + "\nTimestep: 1",
                        text.replace("FB380 3", "FB380 5"), text.replace("FBSTORE 5", "FBSTORE 5 0"),
                        text.replace("FBSTORE 3", "missing"), text + "\nwarning",
                        synthetic(1, False) + "\nExperimental electric Lorentz quadrature enabled"):
            with self.assertRaises(ValueError):
                f.read_log(changed, 1, False, True, 1)
        for args in [(0, False, True, 1), (1, True, True, 1), (1, False, False, 1), (1, False, True, 3)]:
            with self.assertRaises(ValueError):
                f.read_log(text, *args)
