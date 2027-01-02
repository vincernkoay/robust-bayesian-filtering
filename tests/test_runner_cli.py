"""Check the runner's output paths without launching a Monte Carlo study."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import run_experiment as runner


class OutputPathTests(unittest.TestCase):
    def test_separate_defaults(self):
        with patch.object(runner, "run_experiment") as run, redirect_stdout(io.StringIO()):
            runner.main([])
            run.assert_called_once_with(Path("results/pilot"), study=False)
            runner.main(["--study"])
            run.assert_called_with(Path("build/study"), study=True)

    def test_cannot_overwrite_reference(self):
        root = Path(runner.__file__).resolve().parents[1] / "build" / ".." / "results"
        with patch.object(runner, "run_experiment") as run, redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                runner.main(["--study", "--output-root", str(root)])
            self.assertEqual(error.exception.code, 2)
            run.assert_not_called()
