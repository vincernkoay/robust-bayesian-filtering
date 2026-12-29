"""Large-sample checks against two independently computed filtering posteriors."""

import unittest
from math import exp, inf

import numpy as np
from numpy.testing import assert_allclose
from scipy.integrate import quad

from robust_tracking.filtering import POSITION_LEVELS
from robust_tracking.kalman import kalman_filter
from robust_tracking.particle import particle_filter
from robust_tracking.simulation import simulate


class ParticleReferenceTests(unittest.TestCase):
    def test_gaussian_tracks_kalman_through_a_gap(self):
        for seed in (10_000, 10_001):
            with self.subTest(seed=seed):
                readings = simulate("gaussian", seed).observations[:9].copy()
                readings[3:5] = np.nan
                exact = kalman_filter(readings)
                sample = particle_filter(
                    readings, likelihood="gaussian", seed=seed, n_particles=65_536
                )

                # Scale errors by posterior standard deviation to compare both
                # state units and allow for increasing spread during the gap.
                sd = np.sqrt(np.diagonal(exact.covariance, axis1=1, axis2=2))
                assert_allclose((sample.mean - exact.mean) / sd, 0.0, atol=0.06)
                error = sample.position_intervals - exact.position_intervals
                assert_allclose(error / sd[:, 0, None, None], 0.0, atol=0.12)

    def test_first_student_t_update_matches_quadrature(self):
        reading = 3.0
        result = particle_filter(
            [reading], likelihood="student_t", seed=10_000, n_particles=65_536
        )

        def density(x):
            # N(0, 4) prior times a t(3) likelihood of scale 1/sqrt(3),
            # dropping constants independent of position.
            return exp(-(x**2) / 8) / (1 + (reading - x) ** 2) ** 2

        mass = quad(density, -inf, inf)[0]
        mean = quad(lambda x: x * density(x), -inf, inf)[0] / mass
        # Velocity is independent of position at time zero.
        assert_allclose(result.mean[0], [mean, 1.0], rtol=0.0, atol=0.04)
        for level, (lo, hi) in zip(POSITION_LEVELS, result.position_intervals[0], strict=True):
            with self.subTest(level=level):
                left = quad(density, -inf, lo)[0] / mass
                right = quad(density, hi, inf)[0] / mass
                assert_allclose([left, right], (1 - level) / 2, atol=0.02)
