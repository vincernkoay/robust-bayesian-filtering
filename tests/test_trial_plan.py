"""Check evaluation pairing without generating any evaluation trajectories."""

import unittest
from itertools import product

from robust_tracking.experiment import trial_plan
from robust_tracking.simulation import SCENARIOS


class TrialPlanTest(unittest.TestCase):
    def test_pilot_is_disjoint_from_evaluation(self):
        self.assertCountEqual(trial_plan(), product(SCENARIOS, range(10_000, 10_008), (1024,)))

    def test_study_reuses_primary_seeds_for_both_budget_checks(self):
        expected = list(product(SCENARIOS, range(20_000, 20_128), (1024,)))
        expected.extend(
            product(("gaussian", "contamination", "outage"), range(20_000, 20_032), (256, 4096))
        )
        self.assertCountEqual(trial_plan(study=True), expected)
