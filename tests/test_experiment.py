"""Check trial records against direct filtering of the same pilot observations."""

import csv
import unittest
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from robust_tracking.experiment import run_experiment, run_trial
from robust_tracking.kalman import kalman_filter
from robust_tracking.particle import particle_filter
from robust_tracking.simulation import simulate

SEED = 10_007
BUDGET = 128
METHODS = ("kalman", "gaussian_pf", "student_t_pf")
PHASES = {
    "full": slice(0, 240),
    "before": slice(0, 100),
    "during": slice(100, 140),
    "after": slice(140, 240),
}


class ExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trial = run_trial("outage", SEED, n_particles=BUDGET)
        path = simulate("outage", SEED)
        cls.truth = path.truth
        y = path.observations
        cls.reference = {"kalman": kalman_filter(y)}
        for law in ("gaussian", "student_t"):
            cls.reference[f"{law}_pf"] = particle_filter(
                y, likelihood=law, seed=SEED, n_particles=BUDGET
            )

    def test_complete_paired_records(self):
        dimensions = {
            "scores": ("phase", PHASES),
            "recovery": ("threshold", (1, 2, 3)),
            "diagnostics": ("t", range(135, 146)),
        }
        for table, (field, keys) in dimensions.items():
            pairs = [(row["method"], row[field]) for row in self.trial[table]]
            self.assertCountEqual(pairs, product(METHODS, keys))
        self.assertCountEqual([r["method"] for r in self.trial["timing"]], METHODS)
        for table in self.trial.values():
            for r in table:
                self.assertEqual((r["scenario"], r["seed"]), ("outage", SEED))
                self.assertEqual(r["n_particles"], 0 if r["method"] == "kalman" else BUDGET)

    def test_manual_scores_include_prediction_only_steps(self):
        for row in self.trial["scores"]:
            with self.subTest(method=row["method"], phase=row["phase"]):
                estimate = self.reference[row["method"]]
                window = PHASES[row["phase"]]
                truth = self.truth[window]
                errors = estimate.mean[window] - truth
                for label, e in zip(("position", "velocity"), errors.T):
                    rmse = np.linalg.norm(e) / np.sqrt(len(e))
                    self.assertAlmostEqual(row[f"{label}_rmse"], rmse)
                    self.assertAlmostEqual(row[f"{label}_mae"], abs(e).mean())
                self.assertAlmostEqual(
                    row["position_p95"], np.percentile(abs(errors[:, 0]), 95)
                )
                for i, level in enumerate((50, 80, 95)):
                    lo, hi = estimate.position_intervals[window, i].T
                    x = truth[:, 0]
                    # Distance to the nearest covered point is zero for a hit.
                    miss = abs(x - np.clip(x, lo, hi))
                    score = hi - lo + 200 * miss / (100 - level)
                    self.assertAlmostEqual(row[f"coverage_{level}"], (miss == 0).mean())
                    self.assertAlmostEqual(row[f"width_{level}"], (hi - lo).mean())
                    self.assertAlmostEqual(row[f"interval_score_{level}"], score.mean())

    def test_recovery_starts_at_first_restored_reading(self):
        for row in self.trial["recovery"]:
            position = self.reference[row["method"]].mean[:, 0]
            error = abs(position[140:] - self.truth[140:, 0])
            within = error <= row["threshold"]
            # Five hits in a length-five window confirm recovery at its last sample.
            counts = np.convolve(within.astype(int), np.ones(5), mode="valid")
            starts = np.flatnonzero(counts == 5)
            self.assertEqual(row["confirmed"], bool(starts.size))
            self.assertEqual(row["updates"], starts[0] + 5 if starts.size else 100)

    def test_outage_trace_matches_independent_filter_calls(self):
        kalman = self.reference["kalman"]
        for row in self.trial["diagnostics"]:
            t = row["t"]
            estimate = self.reference[row["method"]]
            position = estimate.mean[t, 0]
            self.assertAlmostEqual(row["position_error"], position - self.truth[t, 0])
            self.assertAlmostEqual(row["kalman_difference"], position - kalman.mean[t, 0])
            if row["method"] == "kalman":
                self.assertIsNone(row["ess"])
                self.assertIsNone(row["resampled"])
            else:
                self.assertAlmostEqual(row["ess"], estimate.ess[t])
                self.assertEqual(row["resampled"], estimate.resampled[t])

    def test_only_transients_have_recovery_and_only_outage_has_trace(self):
        for scenario in ("gaussian", "student_t", "contamination", "bias", "combined"):
            with self.subTest(scenario=scenario):
                trial = run_trial(scenario, 10_000, n_particles=64)
                self.assertFalse(trial["diagnostics"])
                expected = 9 if scenario in ("bias", "combined") else 0
                self.assertEqual(len(trial["recovery"]), expected)

    def test_runtime_records_summarize_the_same_cloud(self):
        for row in self.trial["timing"]:
            self.assertGreaterEqual(row["seconds"], 0)
            if row["method"] == "kalman":
                self.assertIsNone(row["min_ess"])
                self.assertIsNone(row["resampling_rate"])
            else:
                estimate = self.reference[row["method"]]
                self.assertAlmostEqual(row["min_ess"], min(estimate.ess))
                self.assertAlmostEqual(row["resampling_rate"], estimate.resampled.mean())

    def test_scientific_outputs_repeat_independently_of_timing(self):
        again = run_trial("outage", SEED, n_particles=BUDGET)
        for key in ("scores", "recovery", "diagnostics"):
            self.assertEqual(self.trial[key], again[key])

    def test_csv_keeps_one_reference_and_separates_particle_budgets(self):
        # Two primary paths and a sensitivity run on just the first path.
        trials = [("outage", 10_000, 1024), ("outage", SEED, 1024), ("outage", 10_000, 256)]
        with TemporaryDirectory() as directory:
            out = Path(directory)
            with patch("robust_tracking.experiment.trial_plan", return_value=trials):
                run_experiment(out)

            def rows(name):
                with (out / f"{name}.csv").open(encoding="utf-8", newline="") as f:
                    return list(csv.DictReader(f))

            expected = [(seed, "kalman", 0) for seed in (10_000, SEED)]
            expected += [(seed, method, n) for _, seed, n in trials for method in METHODS[1:]]
            for name, repeat in (
                ("scores", 4),
                ("recovery", 3),
                ("diagnostics", 11),
                ("timing", 1),
            ):
                actual = [
                    (int(r["seed"]), r["method"], int(r["n_particles"])) for r in rows(name)
                ]
                self.assertCountEqual(actual, expected * repeat, name)

            counts = [
                (
                    r["method"],
                    int(r["n_particles"]),
                    int(r["threshold"]),
                    int(r["trajectories"]),
                )
                for r in rows("recovery_summary")
            ]
            groups = [("kalman", 0, 2)]
            groups += [
                (method, n, size) for method in METHODS[1:] for n, size in [(1024, 2), (256, 1)]
            ]
            expected_counts = [(m, n, k, size) for m, n, size in groups for k in (1, 2, 3)]
            self.assertCountEqual(counts, expected_counts)
