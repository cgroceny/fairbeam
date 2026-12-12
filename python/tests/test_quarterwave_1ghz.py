"""Opt-in 1 GHz vacuum TEM transformer fixture for Example 2.5 (p. 73)."""

from contextlib import contextmanager
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import numpy as np

from tests import quarterwave_fixture as fixture
from tests import test_quarterwave as study


MODULE = "tests.test_quarterwave_1ghz"
PROTOCOL = "tem-quarterwave-50-to-100-mur"
SCOPE = "1 GHz vacuum PEC/PMC TEM height step with 50/100-ohm references and axial MUR"
F0 = 1e9
REFERENCES = (50.0, 100.0)
HEIGHTS_MM = (0.25, 0.5)
CAP_NS = 36.0


@contextmanager
def configuration():
    """Reuse the unequal-reference fixture inside the opt-in test process."""
    reference = fixture.reference
    simulation = fixture.Simulation
    source_ids = fixture.source_ids
    launch = fixture.popen_group
    compare = study.compare
    frequencies = np.linspace(0.5e9, 1.5e9, 151)
    length_mm = fixture.C0 / (4 * F0) * 1e3
    transformer_ohm = np.sqrt(np.prod(REFERENCES))
    height = HEIGHTS_MM[0] * transformer_ohm / REFERENCES[0]
    width = np.sqrt(fixture.MUE0 / fixture.EPS0) * HEIGHTS_MM[0] / REFERENCES[0]

    def input_simulation(lower_hz, upper_hz, *, boundaries, **options):
        return simulation(lower_hz / 3, upper_hz / 3,
                          boundaries=["MUR", "MUR", *boundaries[2:]], **options)

    def input_reference(kind, freq=frequencies):
        return reference(kind, freq)

    def clock(mesh, expanded=False):
        spacing_m = np.array([float(np.min(np.diff(axis))) * 1e-3
                              for axis in fixture.mesh_lines(mesh, expanded)])
        step = 0.8 / (fixture.C0 * np.linalg.norm(1 / spacing_m))
        return float(step), int(np.ceil(CAP_NS * 1e-9 / step))

    def provenance():
        path = Path(__file__)
        return {**source_ids(), path.name: hashlib.sha256(path.read_bytes()).hexdigest()}

    def launch_worker(command, **options):
        if command[:3] != [sys.executable, "-m", "tests.test_quarterwave"]:
            raise ValueError("Unexpected quarter-wave fixture worker")
        return launch([*command[:2], MODULE, *command[3:]], **options)

    def report(root):
        return {**compare(root), "scope": SCOPE}

    with patch.multiple(
        fixture,
        F0=F0,
        Z_LEFT=REFERENCES[0],
        Z_RIGHT=REFERENCES[1],
        H_LEFT=HEIGHTS_MM[0],
        H_RIGHT=HEIGHTS_MM[1],
        ZT=transformer_ohm,
        H_TRANSFORMER=height,
        W=width,
        D=length_mm,
        FREQUENCIES=frequencies,
        TARGETS=(0.0, length_mm),
        PLANES=((-30.0, -25.0), (length_mm + 25.0, length_mm + 30.0)),
        SOURCES=(-50.0, length_mm + 50.0),
        PROTOCOL=PROTOCOL,
        CAP_NS=CAP_NS,
        reference=input_reference,
        Simulation=input_simulation,
        time_settings=clock,
        source_ids=provenance,
        popen_group=launch_worker,
    ), patch.object(study, "compare", report):
        yield


class Quarterwave1GHzTests(unittest.TestCase):
    def test_target_uses_distinct_real_references(self):
        before = fixture.source_ids(), fixture.F0, fixture.Z_RIGHT
        with configuration():
            self.assertEqual(fixture.port_spec("transformer")[0].tolist(), [50.0, 100.0])
            np.testing.assert_allclose(fixture.reference("transformer")[75],
                                       [[0, -1j], [-1j, 0]], atol=1e-14)
            np.testing.assert_allclose(fixture.analytic_band(),
                                       [608173447.9693927, 1391826552.0306075], atol=1e-6, rtol=0)
        self.assertEqual((fixture.source_ids(), fixture.F0, fixture.Z_RIGHT), before)

    def test_fixed_clock_and_axial_boundaries(self):
        with configuration(), tempfile.TemporaryDirectory() as temp:
            for mesh, expanded, expected in ((4, False, 16050), (6, False, 21285),
                                             (8, False, 26820), (6, True, 23925)):
                with self.subTest(mesh=mesh, expanded=expanded):
                    sim = fixture.build(mesh, "transformer", expanded=expanded)
                    self.assertEqual(np.prod([len(sim.mesh.GetLines(axis)) for axis in "xyz"]),
                                     expected)
                    step, cap = fixture.time_settings(mesh, expanded)
                    self.assertGreaterEqual(step * cap, CAP_NS * 1e-9)
                    self.assertLess(step, sim.cfl_timestep())
                    xml = Path(temp) / "model.xml"
                    sim.fdtd.Write2XML(str(xml))
                    boundaries = ET.parse(xml).getroot().find("FDTD/BoundaryCond")
                    self.assertEqual(boundaries.attrib, dict(
                        xmin="MUR", xmax="MUR", ymin="PMC", ymax="PMC", zmin="PEC", zmax="PEC"))

    def test_serial_worker_preserves_opt_in_configuration(self):
        arguments = ["--fdtd", "--worker", "--mesh", "6", "--expanded"]
        with patch.object(fixture, "popen_group") as launch, configuration():
            fixture.popen_group([sys.executable, "-m", "tests.test_quarterwave", *arguments],
                                cwd="python")
            launch.assert_called_once_with([sys.executable, "-m", MODULE, *arguments],
                                           cwd="python")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        unittest.main()
    else:
        with configuration():
            study.main()
