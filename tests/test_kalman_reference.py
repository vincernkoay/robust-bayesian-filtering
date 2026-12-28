"""Independent Gaussian conditioning checks for the recursive tracking filter."""

import unittest

import numpy as np
from numpy.testing import assert_allclose

from robust_tracking.kalman import kalman_filter
from robust_tracking.simulation import F, FAULT_END, FAULT_START, PRIOR_COV, PRIOR_MEAN, Q


def condition_prefix(readings):
    """Condition the last state on all available readings in a short prefix."""
    n = len(readings)
    # Map independent inputs (x0, w1, ..., w_{n-1}) into stacked latent states.
    # Row t has blocks [F^t, F^(t-1), ..., I, 0, ...]. No filtering recursion.
    powers = [np.linalg.matrix_power(F, lag) for lag in range(n)]
    loading = np.zeros((2 * n, 2 * n))
    for t in range(n):
        loading[2 * t : 2 * t + 2, : 2 * t + 2] = np.hstack(powers[t::-1])
    input_cov = np.kron(np.eye(n), Q)
    input_cov[:2, :2] = PRIOR_COV
    mean = loading[:, :2] @ PRIOR_MEAN
    cov = loading @ input_cov @ loading.T

    # Even-numbered coordinates of the stacked state are positions. Restrict
    # the joint Gaussian to observed coordinates and add unit sensor variance.
    indices = 2 * np.flatnonzero(~np.isnan(readings))
    if indices.size == 0:
        return mean[-2:], cov[-2:, -2:]
    residual = readings[indices // 2] - mean[indices]
    sensor_cov = cov[np.ix_(indices, indices)] + np.eye(indices.size)
    cross = cov[-2:, indices]
    weights = np.linalg.solve(sensor_cov, cross.T).T
    return mean[-2:] + weights @ residual, cov[-2:, -2:] - weights @ cross.T


class KalmanReferenceTests(unittest.TestCase):
    def test_each_filtered_state_matches_its_own_observation_prefix(self):
        for path in (
            [2.25, -1.0, 2.7, 3.4, 3.4, 8.1, -4.0],
            [np.nan, np.nan, 1.6, np.nan, 2.0, -0.4, np.nan],
            [np.nan] * 6,
        ):
            readings = np.array(path)
            result = kalman_filter(readings)
            self.assertEqual(result.mean.shape, (len(path), 2))
            self.assertEqual(result.covariance.shape, (len(path), 2, 2))
            for t in range(len(path)):
                with self.subTest(path=path, t=t):
                    mean, cov = condition_prefix(readings[: t + 1])
                    assert_allclose(result.mean[t], mean, atol=1e-11, rtol=1e-11)
                    assert_allclose(result.covariance[t], cov, atol=1e-11, rtol=1e-11)

    def test_outage_matches_integrated_acceleration_and_first_return(self):
        readings = np.full(FAULT_END + 1, np.nan)
        seconds = np.arange(FAULT_START)
        readings[:FAULT_START] = 0.8 * seconds + np.sin(seconds / 3)
        readings[FAULT_END] = 122.5
        result = kalman_filter(readings)
        anchor = FAULT_START - 1
        pre_mean, pre_cov = condition_prefix(readings[:FAULT_START])

        # From the last reading at 99 s to the last missing one at 139 s,
        # integrate continuous white acceleration directly over each horizon.
        for t in range(FAULT_START, FAULT_END):
            h = t - anchor
            transition = np.array([[1.0, h], [0.0, 1.0]])
            process = 0.04 * np.array([[h**3 / 3, h**2 / 2], [h**2 / 2, h]])
            expected_cov = transition @ pre_cov @ transition.T + process
            with self.subTest(seconds_missing=h):
                assert_allclose(result.mean[t], transition @ pre_mean, atol=1e-9, rtol=1e-10)
                assert_allclose(result.covariance[t], expected_cov, atol=1e-9, rtol=1e-10)

        # A fresh reading at 140 s follows one more transition.
        mean, cov = condition_prefix(readings)
        assert_allclose(result.mean[FAULT_END], mean, atol=1e-9, rtol=1e-10)
        assert_allclose(result.covariance[FAULT_END], cov, atol=1e-9, rtol=1e-10)
