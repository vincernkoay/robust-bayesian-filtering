"""Hand-calculated checks of phase scores and right-censored recovery."""

import unittest

import numpy as np

from robust_tracking.metrics import recovery, score, summarize_recovery


class ScoreTest(unittest.TestCase):
    def test_units_quantiles_and_interval_penalties(self):
        truth = np.array([[-3, 2], [1, -2], [4, 0]])
        mean = truth + [[-3, 1], [4, -2], [0, 2]]
        intervals = [[[-1, 1], [-2, 2], [-3, 4]]] * 3
        actual = score(truth, mean, intervals)

        # For the 50% band, the two misses are 2 m below and 3 m above.
        # The 80% band has misses of 1 and 2 m. The 95% endpoints count as hits.
        expected = {
            "position_rmse": np.sqrt(25 / 3),
            "velocity_rmse": np.sqrt(3),
            "position_mae": 7 / 3,
            "velocity_mae": 5 / 3,
            "position_p95": 3.9,
            "coverage_50": 1 / 3,
            "width_50": 2,
            "interval_score_50": 2 + 4 * 5 / 3,
            "coverage_80": 1 / 3,
            "width_80": 4,
            "interval_score_80": 4 + 10 * 3 / 3,
            "coverage_95": 1,
            "width_95": 7,
            "interval_score_95": 7,
        }
        self.assertEqual(actual.keys(), expected.keys())
        for metric, value in expected.items():
            with self.subTest(metric=metric):
                self.assertAlmostEqual(actual[metric], value)

    def test_single_update_with_collapsed_intervals(self):
        metrics = score([[3, 0]], [[1, 0]], [[[1, 1]] * 3])
        self.assertEqual(metrics["position_p95"], 2)
        self.assertEqual(metrics["width_95"], 0)
        self.assertEqual(metrics["coverage_95"], 0)
        self.assertAlmostEqual(metrics["interval_score_95"], 80)

    def test_scores_include_every_update(self):
        intervals = [[[0, 0]] * 3, [[-3, 3]] * 3]
        metrics = score([[0, 0], [0, 0]], [[0, 0], [6, 0]], intervals)
        self.assertEqual(metrics["width_80"], 3)
        self.assertEqual(metrics["coverage_80"], 1)
        self.assertEqual(metrics["position_mae"], 3)

    def test_invalid_phase_data(self):
        state = np.zeros((2, 2))
        intervals = np.zeros((2, 3, 2))
        flipped = intervals.copy()
        flipped[1, 0] = [3, -1]
        for inputs in (
            (state[:0], state[:0], intervals[:0]),
            (state[:, 0], state, intervals),
            (state, state[:1], intervals),
            (state, state, intervals[:, :2]),
            (state, state, flipped),
            (state + np.nan, state, intervals),
            (state, state + np.inf, intervals),
            (state, state, intervals + np.nan),
            (state, np.ma.masked_all_like(state), intervals),
            (state, state.astype(complex), intervals),
        ):
            with self.subTest(inputs=inputs), self.assertRaises(ValueError):
                score(*inputs)


class RecoveryTest(unittest.TestCase):
    def test_confirmation_counts_five_updates_and_includes_boundaries(self):
        errors = np.tile([-2.0, 2.0], 50)
        self.assertEqual(recovery(errors), (5, True))
        self.assertEqual(recovery(errors, threshold=1), (100, False))
        self.assertEqual(recovery(errors, threshold=3), (5, True))

    def test_single_miss_resets_streak(self):
        errors = np.zeros(100)
        errors[4] = -2.001
        self.assertEqual(recovery(errors), (10, True))

    def test_last_possible_confirmation_is_distinct_from_censoring(self):
        errors = np.full(100, 5.0)
        errors[-4:] = 0
        self.assertEqual(recovery(errors), (100, False))
        errors[-5] = 2
        self.assertEqual(recovery(errors), (100, True))

    def test_invalid_window_and_threshold(self):
        for errors in (
            [],
            np.zeros(99),
            np.zeros(240),
            np.zeros((100, 1)),
            [0] * 99 + [np.nan],
        ):
            with self.subTest(errors=errors), self.assertRaises(ValueError):
                recovery(errors)
        for threshold in (0, -1, np.inf, np.nan, True, [1]):
            with self.subTest(threshold=threshold), self.assertRaises(ValueError):
                recovery(np.zeros(100), threshold)

    def test_summary_counts_censored_paths_in_denominator_and_mean(self):
        summary = summarize_recovery([(100, False), (5, True), (100, True), (100, False)])
        self.assertEqual(
            summary, {"confirmation_rate": 0.5, "capped_mean": 76.25, "median": 100}
        )

    def test_median_is_first_confirmation_time_reaching_half(self):
        pairs = [(95, True), (6, True), (8, True), (18, True)]
        self.assertEqual(summarize_recovery(pairs)["median"], 8)
        self.assertIsNone(summarize_recovery([(5, True), (100, False), (100, False)])["median"])
        self.assertIsNone(summarize_recovery([(100, False)])["median"])

    def test_invalid_summary_inputs(self):
        for pairs in ([], [(4, True)], [(101, True)], [(6.5, True)], [(7, False)], [(100, 1)]):
            with self.subTest(pairs=pairs), self.assertRaises(ValueError):
                summarize_recovery(pairs)
