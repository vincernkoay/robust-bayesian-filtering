"""Check pair alignment, budget contrasts and pre-resampling diagnostics."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from scripts import budget_analysis as budget


class BudgetTests(unittest.TestCase):
    def test_matching_is_by_seed_and_uses_full_paths_only(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "scores.csv"
            rows = ["scenario,seed,method,n_particles,phase,position_rmse"]
            for s in reversed(budget.SEEDS):
                rows.append(f"gaussian,{s},gaussian_pf,256,full,{s}")
                rows.append(f"gaussian,{s},gaussian_pf,256,during,999")
            rows.append("gaussian,20032,gaussian_pf,256,full,999")
            path.write_text("\n".join(rows), encoding="utf-8")
            groups = budget.read_table(path)
            key = ("gaussian", "gaussian_pf", 256, None)
            self.assertEqual(len(groups[key]), 32)
            np.testing.assert_array_equal(
                budget.series(groups, key, "position_rmse"), range(20_000, 20_032)
            )
            path.write_text("\n".join(rows + [rows[1]]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "repeats"):
                budget.read_table(path)

    def test_no_silent_path_loss_or_nonfinite_outcomes(self):
        data = {s: {"value": "1.0"} for s in budget.SEEDS}
        data[20_000]["value"] = "nan"
        with self.assertRaisesRegex(ValueError, "Nonfinite"):
            budget.series({"key": data}, "key", "value")
        del data[20_000]
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            budget.series({"key": data}, "key", "value")

    def test_constant_paired_shift_has_zero_bootstrap_spread(self):
        draws = np.random.default_rng(12).integers(32, size=(100, 32))
        x = np.arange(32)
        self.assertEqual(budget.paired_change(x - 2, x, draws), (-2, -2, -2))

    @patch.object(budget, "SEEDS", (1, 2))
    def test_outage_separates_truth_and_kalman_error(self):
        # Opposite signs ensure that averaging signed errors would fail.
        rows = {
            ("outage", "kalman", 0, 135): {
                1: {"position_error": 2, "kalman_difference": 0},
                2: {"position_error": -1, "kalman_difference": 0},
            }
        }
        for n in (256, 1024):
            rows["outage", "gaussian_pf", n, 135] = {
                1: {
                    "position_error": 5,
                    "kalman_difference": 3,
                    "ess": 10,
                    "resampled": "True",
                },
                2: {
                    "position_error": -3,
                    "kalman_difference": -2,
                    "ess": n / 2,
                    "resampled": "False",
                },
            }
        draws = np.array([[0, 1], [1, 1]])
        result = budget.outage_rows(rows, draws)
        self.assertIsNone(next(result)["median_ess"])
        first = next(result)
        self.assertEqual(first["position_mae"], 4)
        self.assertEqual(first["mean_abs_kalman_difference"], 2.5)
        self.assertEqual(first["min_ess"], 10)
        self.assertEqual(first["median_ess"], 69)
        self.assertEqual(first["resampling_rate"], 0.5)

        rows["outage", "gaussian_pf", 256, 135][2]["resampled"] = "True"
        with self.assertRaisesRegex(ValueError, "resampling"):
            list(budget.outage_rows(rows, draws))

    @patch.object(budget, "SEEDS", (1, 2))
    def test_full_run_contrast_and_runtime_match_paired_budget(self):
        scores, timings = {}, {}
        for n, seconds in ((256, 0.01), (1024, 0.02)):
            key = ("gaussian", "gaussian_pf", n, None)
            scores[key] = {
                seed: dict(
                    position_rmse=seed + (n == 256),
                    velocity_rmse=0.1,
                    position_mae=0.5,
                    coverage_95=0.95,
                    width_95=1.2,
                    interval_score_95=1.3,
                )
                for seed in (1, 2)
            }
            timings[key] = {
                seed: dict(seconds=seconds * seed, min_ess=10, resampling_rate=0.5)
                for seed in (1, 2)
            }
        draws = np.array([[0, 1], [1, 1]])
        first = next(budget.budget_rows(scores, timings, draws))
        self.assertEqual(first["position_rmse"], 2.5)
        self.assertEqual(first["delta_position_rmse"], 1.0)
        self.assertEqual(first["runtime_ratio"], 0.5)
        self.assertAlmostEqual(first["median_ms"], 15.0)
