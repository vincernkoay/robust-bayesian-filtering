"""Check the study verifier on controlled CSVs without running any simulations."""

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts import verify_study as verifier


class VerificationTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.ref, self.run = root / "reference", root / "candidate"
        tables = {
            "timing.csv": "method,seconds,min_ess\nkalman,0.05,\ngaussian_pf,1.5,101\n",
            "costs.csv": "scenario,median_ms,mean_resampling_rate\noutage,10,0.25\n",
            "budgets.csv": "n_particles,median_ms,runtime_ratio,position_rmse\n256,50,0.4,0\n",
            "recovery.csv": "seed,updates,confirmed\n20000,5,True\n20001,100,False\n",
        }
        counts = {name: len(body.splitlines()) - 1 for name, body in tables.items()}
        self.enterContext(patch.object(verifier, "ROW_COUNTS", counts))
        for folder in (self.ref, self.run):
            folder.mkdir()
            for name, body in tables.items():
                (folder / name).write_text(body, encoding="utf-8")

    def change(self, name, old, new, *, reference=False):
        path = (self.ref if reference else self.run) / name
        body = path.read_text(encoding="utf-8")
        self.assertIn(old, body)
        path.write_text(body.replace(old, new), encoding="utf-8")

    def verify(self):
        return verifier.verify_study(self.run, self.ref)

    def test_close_measurements_and_new_wall_times_pass(self):
        self.change("timing.csv", "1.5,101", "3.5,101.000000001")
        self.change("costs.csv", "10,0.25", "80,0.25")
        self.change("budgets.csv", "50,0.4,0", "500,3,8e-11")
        self.assertEqual(self.verify(), 6)

    def test_non_time_fields_in_timing_table_still_compared(self):
        self.change("timing.csv", "1.5,101", "1.5,101.0000001")
        with self.assertRaisesRegex(ValueError, "timing.csv row 3, column min_ess"):
            self.verify()

    def test_flags_and_blanks_are_exact(self):
        self.change("timing.csv", "0.05,\n", "0.05,0\n")
        with self.assertRaisesRegex(ValueError, "min_ess"):
            self.verify()
        self.change("timing.csv", "0.05,0\n", "0.05,\n")
        self.change("recovery.csv", "False", "True")
        with self.assertRaisesRegex(ValueError, "confirmed"):
            self.verify()

    def test_rejects_invalid_runtime_on_both_sides(self):
        for invalid in ("", "-0.1", "0", "nan", "inf"):
            for reference in (False, True):
                with self.subTest(value=invalid, reference=reference):
                    self.change("budgets.csv", ",0.4,", f",{invalid},", reference=reference)
                    with self.assertRaisesRegex(ValueError, "runtime_ratio"):
                        self.verify()
                    self.change("budgets.csv", f",{invalid},", ",0.4,", reference=reference)

    def test_nonfinite_measurements_never_pass_even_when_identical(self):
        for reference in (False, True):
            self.change("costs.csv", "0.25", "inf", reference=reference)
        with self.assertRaisesRegex(ValueError, "finite"):
            self.verify()

    def test_reordered_keys_or_columns_are_rejected(self):
        self.change(
            "recovery.csv", "20000,5,True\n20001,100,False", "20001,100,False\n20000,5,True"
        )
        with self.assertRaisesRegex(ValueError, "row 2, column seed"):
            self.verify()
        self.change("timing.csv", "method,seconds", "seconds,method")
        with self.assertRaisesRegex(ValueError, "header"):
            self.verify()

    def test_missing_extra_or_ragged_rows_are_rejected(self):
        self.change("timing.csv", "gaussian_pf,1.5,101\n", "")
        with self.assertRaisesRegex(ValueError, "missing"):
            self.verify()
        self.change(
            "timing.csv", "kalman,0.05,\n", "kalman,0.05,\n" + "gaussian_pf,1.5,101\n" * 2
        )
        with self.assertRaisesRegex(ValueError, "extra"):
            self.verify()
        self.change("timing.csv", "kalman,0.05,", "kalman,0.05")
        with self.assertRaisesRegex(ValueError, "fields"):
            self.verify()

    def test_reference_and_rerun_cannot_both_be_truncated(self):
        for reference in (False, True):
            self.change("recovery.csv", "20001,100,False\n", "", reference=reference)
        with self.assertRaisesRegex(ValueError, "expects 2 data rows"):
            self.verify()

    def test_no_extra_or_missing_tables(self):
        (self.run / "timing.csv").rename(self.run / "replacement.csv")
        with self.assertRaisesRegex(ValueError, "timing.csv.*replacement.csv"):
            self.verify()

    def test_same_directory_even_by_indirect_path_is_rejected(self):
        for other in (self.ref, self.run / ".." / self.ref.name):
            with self.assertRaisesRegex(ValueError, "different directories"):
                verifier.verify_study(other, self.ref)

    def test_individual_table_cannot_alias_reference(self):
        table = self.run / "timing.csv"
        table.unlink()
        table.hardlink_to(self.ref / table.name)
        with self.assertRaisesRegex(ValueError, "shares a file"):
            self.verify()

    def test_cli_reports_first_failure_with_nonzero_status(self):
        self.change("budgets.csv", "0.4,0", "0.4,9")
        args = [
            "verify_study.py",
            "--study-dir",
            str(self.run),
            "--reference-dir",
            str(self.ref),
        ]
        message = io.StringIO()
        with patch("sys.argv", args), contextlib.redirect_stderr(message):
            self.assertEqual(verifier.main(), 1)
        self.assertIn("budgets.csv row 2, column position_rmse", message.getvalue())
