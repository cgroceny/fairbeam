"""Geometry-only tests of the inset feed, U-slot and launch mesh."""
import unittest

import numpy as np

from fairbeam.usmp import USMP, build_usmp


def make_patch(level=0, **changes):
    dimensions = dict(
        board=(-32., 32., -35., 35.), patch=(-14., 14., -10., 12.),
        strip_width=3.4, inset_gap=.8, inset_end=-3.,
        bar=(-.5, .5), arm=(3.8, 4.8, 10.),
        height=1.524, copper=.035, aperture=(7.052, 6.893),
        launch_y=(-35., -34.87, -34.74),
    )
    geom = USMP(**{**dimensions, **changes})
    sim = build_usmp(geom, level=level, f_min=1.8e9, f_max=6.2e9, laminate=3.55)
    return geom, sim


class USMPMeshTests(unittest.TestCase):
    def check_grid(self, geom, sim, target):
        self.assertEqual(sim.mesh_report["usmp"]["feature_cells"], target)
        x, y, z = (np.asarray(sim.mesh.GetLines(axis)) for axis in range(3))
        cells = [len(axis)-1 for axis in (x, y, z)]
        self.assertEqual(sim.mesh_report["cells"], cells)
        self.assertEqual(sim.mesh_report["total_cells"], np.prod(cells))
        for axis in (x, y, z):
            self.assertTrue(np.all(np.isfinite(axis)) and np.all(np.diff(axis) > 0))
        for axis in (x, y):
            widths = np.diff(axis)
            ratio = widths[1:] / widths[:-1]
            self.assertLessEqual(max(ratio.max(), (1 / ratio).max()), 1.321)

        strip = geom.strip_width / 2
        for anchor in (-geom.aperture[0], -strip, 0., strip, geom.aperture[0]):
            self.assertLess(np.min(abs(x - anchor)), 1e-10)
        np.testing.assert_allclose(y[:3], geom.launch_y, atol=1e-10, rtol=0)
        for surface in (-geom.copper, geom.height):
            i = np.argmin(abs(z - surface))
            np.testing.assert_allclose(z[i:i+2], [surface, surface + geom.copper],
                                       atol=1e-10, rtol=0)
        self.assertLess(np.min(abs(z - geom.aperture[1])), 1e-10)

        # Include cells cut by the two edges. A count of interior lines can
        # miss an under-resolved outer cell in an otherwise fine opening.
        a, b, tip = geom.arm
        gap = geom.inset_gap
        for axis, lo, hi, expected in (
            (x, -strip-gap, -strip, (1/3, 1.)),
            (x, strip, strip+gap, (0., 2/3)),
            (x, -b, -a, (1/3, 2/3)), (x, a, b, (1/3, 2/3)),
            (y, *geom.bar, (1/3, 2/3)),
        ):
            i, j = np.flatnonzero((axis[:-1] < hi-1e-9) & (axis[1:] > lo+1e-9))[[0, -1]]
            widths = np.diff(axis[i:j+2])
            self.assertLessEqual(widths.max(), (hi-lo) / target + 1e-9)
            np.testing.assert_allclose([(lo-axis[i])/widths[0], (hi-axis[j])/widths[-1]],
                                       expected, atol=1e-8, rtol=0)

        cap = min(gap, b-a, geom.bar[1]-geom.bar[0]) / (1.1 * target)
        for axis, points in ((x, geom.patch[:2]), (y, (*geom.patch[2:], geom.inset_end, tip))):
            for point in points:
                i = np.searchsorted(axis, point)
                self.assertAlmostEqual(axis[i] - axis[i-1], cap, places=9)
                self.assertAlmostEqual(min(point-axis[i-1], axis[i]-point), cap/3, places=9)
        return (len(x), len(y), len(z))

    def test_refinement_preserves_slot_and_launch(self):
        previous = (0, 0, 0)
        for level, target in enumerate((3, 4, 6)):
            with self.subTest(level=level):
                counts = self.check_grid(*make_patch(level), target)
                self.assertTrue(all(n > old for n, old in zip(counts, previous)))
                previous = counts

    def test_wider_inset_next_to_fixed_strip(self):
        for level, target in enumerate((3, 4, 6)):
            with self.subTest(level=level):
                patch = make_patch(level, patch=(-14.3, 14.3, -10., 14.3),
                                   inset_gap=1.01, inset_end=-2.46, bar=(-.04, 1.04),
                                   arm=(4.11, 5.11, 12.3))
                self.check_grid(*patch, target)

    def test_screen_is_open_at_the_launch_and_stops_at_its_last_plane(self):
        geom, sim = make_patch()
        width = geom.aperture[0]
        start, middle, end = geom.launch_y
        self.assertEqual(sim.boundaries, ["PML_12", "PML_12", -1, "PML_12", "PML_12", "PML_12"])
        for pt, name in (
            ((0., start, geom.height + geom.copper/2), "usmp_closed_copper"),
            ((0., start, -geom.copper/2), "usmp_ground_copper"),
            ((0., start, geom.height/2), "substrate"),
            ((width+1., start, 3.), "electric_launch_screen"),
            ((width, middle, 3.), "electric_launch_screen"),
        ):
            with self.subTest(point=pt):
                prop = sim.csx.GetPropertyByCoordPriority(list(pt))
                self.assertIsNotNone(prop)
                self.assertEqual(prop.GetName(), name)
        self.assertIsNone(sim.csx.GetPropertyByCoordPriority([width, end+.1, 3.]))

    def test_invalid_geometry(self):
        for changes in (dict(inset_gap=0.), dict(strip_width=np.nan),
                        dict(patch=(-34., 34., -10., 12.)), dict(arm=(4., 3., 10.)),
                        dict(bar=(-4., -3.5)), dict(aperture=(1., 6.)),
                        dict(launch_y=(-35., -34.8, -34.9))):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                make_patch(**changes)

    def test_invalid_level(self):
        for level in (-1, 3, 1.5, True):
            with self.subTest(level=level), self.assertRaises(ValueError):
                make_patch(level)
