"""Numerical and behavioral checks for the paired bootstrap filters."""

import unittest

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal
from scipy.stats import norm, t

from robust_tracking.particle import _intervals, _log_likelihood, _systematic, particle_filter
from robust_tracking.simulation import SCENARIOS, STEPS, simulate


class ParticleTests(unittest.TestCase):
    def test_log_likelihood_ratios_match_scipy(self):
        positions = np.array([-4.0, 0.3, 1.5, 3.0])
        for reading in (-7.0, 0.2, 8.0):
            for model, law in (("gaussian", norm), ("student_t", t(3, scale=1 / np.sqrt(3)))):
                expected = law.logpdf(reading - positions)
                actual = _log_likelihood(reading, positions, model)
                assert_allclose(actual - actual[0], expected - expected[0], atol=1e-12)

    def test_intervals_invert_weighted_cdf(self):
        x = np.array([3.0, 2.0, 1.0, 0.0])
        w = np.array([0.05, 0.20, 0.65, 0.10])
        assert_array_equal(_intervals(x, w), [[1, 1], [0, 2], [0, 3]])

    def test_systematic_uses_one_offset_and_skips_zero_weights(self):
        w = np.array([0, 0.375, 0, 0.625])
        assert_array_equal(_systematic(w, 0), [1, 1, 3, 3])
        assert_array_equal(_systematic(w, 0.75), [1, 3, 3, 3])
        assert_array_equal(_systematic(np.full(4, 0.25), 0.25), np.arange(4))

    def test_gap_preserves_weights_unless_resampled(self):
        result = particle_filter([0.0, np.nan, 100.0, np.nan], seed=10_000)
        self.assertFalse(result.resampled[0])
        self.assertEqual(result.ess[0], result.ess[1])
        self.assertTrue(result.resampled[2])
        self.assertLess(result.ess[2], 512)
        self.assertEqual(result.ess[3], 1024)

    def test_extreme_observation_does_not_underflow_the_population(self):
        normal = particle_filter([1e200], seed=10_000)
        robust = particle_filter([1e200], likelihood="student_t", seed=10_000)
        self.assertTrue(np.isfinite(normal.mean).all())
        self.assertEqual(normal.ess[0], 1)
        self.assertAlmostEqual(robust.ess[0], 1024)
        self.assertGreater(normal.mean[0, 0], robust.mean[0, 0])

    def test_paired_draws_when_all_observations_missing(self):
        y = np.full(8, np.nan)
        a = particle_filter(y, likelihood="student_t", n_particles=64, seed=10_000)
        b = particle_filter(y, n_particles=64, seed=10_000)
        assert_array_equal(a.mean, b.mean)
        assert_array_equal(a.position_intervals, b.position_intervals)
        assert_allclose(a.ess, 64)
        self.assertFalse(a.resampled.any())

    def test_both_models_on_all_scenarios(self):
        for scenario in SCENARIOS:
            y = simulate(scenario, 10_000).observations
            for likelihood in ("gaussian", "student_t"):
                with self.subTest(scenario=scenario, likelihood=likelihood):
                    args = dict(likelihood=likelihood, seed=10_000, n_particles=256)
                    full = particle_filter(y, **args)
                    prefix = particle_filter(y[:120], **args)
                    for field in ("mean", "position_intervals", "ess", "resampled"):
                        assert_array_equal(getattr(full, field)[:120], getattr(prefix, field))
                    self.assertEqual(full.mean.shape, (STEPS, 2))
                    self.assertTrue(np.isfinite(full.mean).all())
                    self.assertTrue(np.all((1 <= full.ess) & (full.ess <= 256)))
                    assert_array_equal(full.resampled, full.ess < 128)
                    bounds = full.position_intervals
                    self.assertTrue(np.isfinite(bounds).all())
                    self.assertTrue(np.all(bounds[:, :, 0] <= bounds[:, :, 1]))
                    self.assertTrue(np.all(np.diff(bounds[:, :, 0], axis=1) <= 0))
                    self.assertTrue(np.all(np.diff(bounds[:, :, 1], axis=1) >= 0))

    def test_bad_settings(self):
        for value in (1, 0, -4, True, 2.5):
            with self.assertRaises(ValueError):
                particle_filter([1], seed=0, n_particles=value)
        for seed in (-1, True, 0.5):
            with self.assertRaises(ValueError):
                particle_filter([1], seed=seed)
        with self.assertRaises(ValueError):
            particle_filter([1], likelihood="cauchy", seed=0)
