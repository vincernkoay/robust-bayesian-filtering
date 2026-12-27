"""Check the tracking experiment's clock, paired draws and noise distributions."""

import unittest

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal

from robust_tracking.simulation import (
    F,
    FAULT_END,
    FAULT_START,
    PRIOR_COV,
    PRIOR_MEAN,
    Q,
    SCENARIOS,
    STEPS,
    simulate,
)


class SimulationTest(unittest.TestCase):
    def test_contract_and_reproducibility(self):
        self.assertEqual((STEPS, FAULT_START, FAULT_END), (240, 100, 140))
        self.assertEqual(
            SCENARIOS, ("gaussian", "student_t", "contamination", "bias", "outage", "combined")
        )
        truth = simulate("gaussian", 42).truth
        self.assertFalse(np.array_equal(truth, simulate("gaussian", 43).truth))
        for scenario in SCENARIOS:
            with self.subTest(scenario=scenario):
                run = simulate(scenario, 42)
                repeat = simulate(scenario, 42)
                self.assertEqual(run.truth.shape, (240, 2))
                self.assertEqual(run.observations.shape, (240,))
                assert_array_equal(run.truth, truth)
                assert_array_equal(run.observations, repeat.observations)
                self.assertTrue(np.isfinite(run.truth).all())
                if scenario not in ("outage", "combined"):
                    self.assertTrue(np.isfinite(run.observations).all())

    def test_time_zero_is_measured_before_first_transition(self):
        assert_array_equal(PRIOR_MEAN, [0.0, 1.0])
        assert_array_equal(PRIOR_COV, [[4.0, 0.0], [0.0, 0.25]])
        assert_array_equal(F, [[1.0, 1.0], [0.0, 1.0]])
        assert_allclose(Q, [[0.04 / 3, 0.02], [0.02, 0.04]])
        run = simulate("gaussian", 17)
        dynamics, sensor = map(np.random.default_rng, np.random.SeedSequence(17).spawn(2))
        expected = [0.0, 1.0] + np.array([2.0, 0.5]) * dynamics.standard_normal(2)
        assert_allclose(run.truth[0], expected)
        self.assertAlmostEqual(run.observations[0], expected[0] + sensor.standard_normal())

    def test_bias_and_outage_are_paired_on_the_exact_half_open_window(self):
        clean = simulate("gaussian", 11).observations
        biased = simulate("bias", 11).observations
        lost = simulate("outage", 11).observations
        fault = (np.arange(STEPS) >= 100) & (np.arange(STEPS) < 140)
        assert_array_equal(biased[~fault], clean[~fault])
        assert_allclose(biased[fault] - clean[fault], 6)
        assert_array_equal(np.isnan(lost), fault)
        assert_array_equal(lost[~fault], clean[~fault])

    def test_combined_preserves_t_errors_and_drops_only_inside_window(self):
        lost = []
        for seed in range(64):
            base = simulate("student_t", seed).observations
            observed = simulate("combined", seed).observations
            expected = base.copy()
            expected[100:140] += 6
            keep = np.isfinite(observed)
            assert_array_equal(observed[keep], expected[keep])
            assert_array_equal(observed[:100], base[:100])
            assert_array_equal(observed[140:], base[140:])
            lost.append(np.isnan(observed[100:140]))
        self.assertAlmostEqual(np.mean(lost), 0.40, delta=0.05)
        self.assertGreater(np.std(np.sum(lost, axis=1)), 1.0)

    def test_motion_and_gaussian_sensor_statistics(self):
        runs = [simulate("gaussian", seed) for seed in range(256)]
        truth = np.stack([run.truth for run in runs])
        noise = np.stack([run.observations for run in runs]) - truth[:, :, 0]
        increments = (truth[:, 1:] - truth[:, :-1] @ F.T).reshape(-1, 2)
        assert_allclose(increments.mean(axis=0), 0, atol=0.005)
        assert_allclose(np.cov(increments.T), Q, rtol=0.04)
        self.assertAlmostEqual(noise.mean(), 0.0, delta=0.02)
        self.assertAlmostEqual(noise.std(), 1.0, delta=0.02)
        corr = np.corrcoef(np.vstack((increments.T, noise[:, 1:].ravel())))
        assert_allclose(corr[-1, :2], 0, atol=0.02)

    def test_student_t_shares_normal_numerator_with_correct_scale(self):
        errors = []
        for seed in range(64):
            run = simulate("student_t", seed)
            error = run.observations - run.truth[:, 0]
            gaussian = simulate("gaussian", seed).observations - run.truth[:, 0]
            assert_array_equal(np.sign(error), np.sign(gaussian))
            errors.append(error)
        # For Z = t(3)/sqrt(3), P(|Z| <= 1) = 1/2 + 1/pi. This bounded
        # statistic is more stable than sample variance under heavy tails.
        self.assertAlmostEqual(np.mean(np.abs(errors) <= 1), 0.5 + 1 / np.pi, delta=0.015)

    def test_contamination_replaces_gaussian_draws_throughout(self):
        baseline = []
        replacements = []
        mask = []
        for seed in range(128):
            run = simulate("contamination", seed)
            clean = simulate("gaussian", seed).observations
            changed = run.observations != clean
            mask.append(changed)
            replacements.extend((run.observations - run.truth[:, 0])[changed])
            baseline.extend((clean - run.truth[:, 0])[changed])
        for block in (slice(0, 100), slice(100, 140), slice(140, 240)):
            self.assertAlmostEqual(np.mean(np.array(mask)[:, block]), 0.05, delta=0.015)
        self.assertAlmostEqual(np.std(replacements), 10.0, delta=1.0)
        self.assertAlmostEqual(np.corrcoef(baseline, replacements)[0, 1], 0, delta=0.08)

    def test_invalid_inputs(self):
        with self.assertRaisesRegex(ValueError, "scenario"):
            simulate("unknown", 1)
        for seed in (-1, None, 1.5, True):
            with self.subTest(seed=seed), self.assertRaisesRegex(ValueError, "seed"):
                simulate("gaussian", seed)


if __name__ == "__main__":
    unittest.main()
