"""Behavioral checks for the Gaussian reference estimator."""

import unittest

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal
from scipy.special import ndtr

from robust_tracking.filtering import POSITION_LEVELS
from robust_tracking.kalman import kalman_filter
from robust_tracking.simulation import (
    FAULT_END,
    FAULT_START,
    PRIOR_COV,
    PRIOR_MEAN,
    SCENARIOS,
    STEPS,
    simulate,
)


class KalmanTest(unittest.TestCase):
    def test_initial_reading_updates_the_prior_before_motion(self):
        result = kalman_filter([5])
        # Prior position variance 4 and sensor variance 1 imply gain 4/5.
        assert_allclose(result.mean[0], [4, 1])
        assert_allclose(result.covariance[0], np.diag([0.8, 0.25]))
        assert_allclose(result.innovation, [5])
        assert_allclose(result.innovation_variance, [5])

    def test_missing_first_reading_and_later_zero_measurement(self):
        result = kalman_filter([np.nan, 0.0])
        assert_array_equal(result.mean[0], PRIOR_MEAN)
        assert_array_equal(result.covariance[0], PRIOR_COV)
        assert_allclose(result.innovation, [np.nan, -1.0])
        assert_allclose(result.innovation_variance, [5.0, 4.0 + 0.25 + 0.04 / 3 + 1])
        self.assertLess(result.mean[1, 0], 1.0)

    def test_masked_readings_cannot_leak_into_estimates(self):
        y = np.ma.array([1, 999, 3], mask=[False, True, False])
        masked = kalman_filter(y)
        expected = kalman_filter([1.0, np.nan, 3.0])
        assert_array_equal(masked.mean, expected.mean)
        assert_array_equal(masked.covariance, expected.covariance)
        assert_array_equal(masked.innovation, expected.innovation)

    def test_all_missing_keeps_predicting(self):
        result = kalman_filter([np.nan] * 12)
        assert_allclose(result.mean[:, 0], np.arange(12))
        assert_allclose(result.mean[:, 1], 1)
        self.assertTrue(np.isnan(result.innovation).all())
        self.assertTrue(np.all(np.diff(result.innovation_variance) > 0))

    def test_no_lookahead_or_input_mutation(self):
        y = simulate("combined", 10_000).observations
        original = y.copy()
        stop = FAULT_START + 15
        short = kalman_filter(y[:stop])
        full = kalman_filter(y)
        assert_array_equal(y, original)
        assert_array_equal(full.mean[:stop], short.mean)
        assert_array_equal(full.covariance[:stop], short.covariance)
        assert_array_equal(full.position_intervals[:stop], short.position_intervals)

    def test_all_regimes_have_valid_covariance_and_central_intervals(self):
        self.assertEqual(POSITION_LEVELS, (0.50, 0.80, 0.95))
        for scenario in SCENARIOS:
            with self.subTest(scenario=scenario):
                y = simulate(scenario, 10_000).observations
                result = kalman_filter(y)
                self.assertEqual(result.mean.shape, (STEPS, 2))
                self.assertEqual(result.covariance.shape, (STEPS, 2, 2))
                self.assertEqual(result.position_intervals.shape, (STEPS, 3, 2))
                assert_array_equal(np.isnan(result.innovation), np.isnan(y))
                self.assertTrue(np.isfinite(result.mean).all())
                self.assertTrue(np.isfinite(result.innovation_variance).all())
                cov = result.covariance
                assert_allclose(cov, cov.swapaxes(1, 2), atol=1e-14)
                self.assertTrue(np.all(np.linalg.eigvalsh(cov) > 0))

                low, high = result.position_intervals.transpose(2, 0, 1)
                center = result.mean[:, 0, None]
                sd = np.sqrt(cov[:, 0, 0])[:, None]
                # Test both tail probabilities separately to detect shifted intervals.
                tails = np.broadcast_to((1 - np.array(POSITION_LEVELS)) / 2, low.shape)
                assert_allclose(ndtr((low - center) / sd), tails, atol=1e-12)
                assert_allclose(ndtr((center - high) / sd), tails, atol=1e-12)

    def test_bias_shifts_estimate_without_changing_assumed_uncertainty(self):
        clean = kalman_filter(simulate("gaussian", 10_000).observations)
        biased = kalman_filter(simulate("bias", 10_000).observations)
        assert_array_equal(clean.covariance, biased.covariance)
        assert_array_equal(clean.mean[:FAULT_START], biased.mean[:FAULT_START])
        shift = biased.mean[FAULT_END - 1, 0] - clean.mean[FAULT_END - 1, 0]
        self.assertAlmostEqual(shift, 6.0, delta=0.001)

    def test_invalid_readings_are_rejected(self):
        for y in ([], 2.0, [[1.0]], [np.inf], [-np.inf], [1j], ["bad"]):
            with self.subTest(values=y), self.assertRaises(ValueError):
                kalman_filter(y)

    def test_unrepresentable_innovation_raises(self):
        limit = np.finfo(np.float64).max
        with self.assertRaises(FloatingPointError):
            kalman_filter([limit, -limit])


if __name__ == "__main__":
    unittest.main()
