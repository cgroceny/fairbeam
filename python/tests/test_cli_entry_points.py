"""Normal Fairbeam CLI and isolated experimental console entry points."""

import contextlib
import importlib
import io
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fairbeam import cli  # noqa: E402

PYPROJECT = Path(__file__).resolve().parent.parent / "pyproject.toml"


def scripts() -> dict:
    """The [project.scripts] table (a small reader: tomllib needs Python 3.11, the package 3.10)."""
    text = PYPROJECT.read_text(encoding="utf-8")
    body = re.search(r"^\[project\.scripts\]\n(.*?)(?=^\[|\Z)", text, re.M | re.S)
    assert body, "pyproject.toml has no [project.scripts]"
    return dict(re.findall(r'^([\w-]+)\s*=\s*"([^"]+)"', body.group(1), re.M))


class EntryPoints(unittest.TestCase):
    def test_normal_and_experimental_scripts_are_separate(self):
        table = scripts()
        self.assertEqual(table, {"fairbeam": "fairbeam.cli:main",
                                 "fairbeam-elmer": "fairbeam_elmer:main",
                                 "fairbeam-research-plan": "fairbeam.research_plan:main"})
        module, _, attr = table["fairbeam"].partition(":")
        self.assertIs(getattr(importlib.import_module(module), attr), cli.main)
        experiment = importlib.import_module("fairbeam_elmer")
        self.assertIsNot(experiment.main, cli.main)
        preparation = importlib.import_module("fairbeam.research_plan")
        self.assertIsNot(preparation.main, cli.main)
        self.assertIsNot(preparation.main, experiment.main)

    def test_the_package_name_is_fairbeam(self):
        text = PYPROJECT.read_text(encoding="utf-8")
        self.assertRegex(text, r'(?m)^name = "fairbeam"$')
        self.assertRegex(text, r'(?m)^packages = \["fairbeam"\]$')

    def test_help_names_the_command(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as raised:
            cli.main(["--help"])
        self.assertEqual(raised.exception.code, 0)
        self.assertIn("usage: fairbeam ", out.getvalue())

    def test_run_desktop_project_points_to_design_export(self):
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder) / "My antenna.FB"
            project.write_text('{"schema":"fairbeam.document/1"}', encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "fairbeam", "run", str(project),
                                     "--threads", "2", "--engine", "cpu"],
                                    cwd=PYPROJECT.parent, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(project.name, result.stderr)
        self.assertIn("Export > Current design JSON", result.stderr)
        self.assertIn(".design.json", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_run_missing_project_reports_the_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            missing = Path(folder) / "absent.fb"
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(cli.main(["run", str(missing)]), 2)
        self.assertIn(f"model file not found: {missing}", err.getvalue())
        self.assertNotIn("Export", err.getvalue())

    def test_run_accepts_python_and_exported_design_files(self):
        design = PYPROJECT.parents[1] / "examples/designs/hf_dipole_7mhz.design.json"
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder) / "toy.py"
            model.write_text("MODEL = {'id': 'toy', 'name': 'Toy'}\nPARAMS = []\n"
                             "def build(values): return None\n", encoding="utf-8")
            for path, model_id in [(model, "toy"), (design, "hf-dipole-7mhz")]:
                with self.subTest(path=path), mock.patch("fairbeam.design.build"), mock.patch.object(cli, "_run") as run:
                    self.assertEqual(cli.main(["run", str(path), "--sim-root", folder, "--out", folder]), 0)
                    run.assert_called_once()
                    args, loaded = run.call_args.args[:2]
                    self.assertEqual(loaded.MODEL["id"], model_id)
                    self.assertEqual(args._saved_source, path.read_bytes())


if __name__ == "__main__":
    unittest.main()
