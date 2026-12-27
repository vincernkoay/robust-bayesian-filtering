"""Check missing-data handling in the simulation audit."""
import unittest

import numpy as np

from scripts.audit_sensors import summarize


class SensorAuditTests(unittest.TestCase):
    def test_no_observation_is_not_zero_error(self):
        stats = summarize(np.full((4, 3), np.nan))
        self.assertEqual(stats["scheduled"], 12)
        self.assertEqual(stats["observed"], 0)
        self.assertEqual(stats["rms_m"], "")

    def test_tail_rate_uses_only_available_measurements(self):
        stats = summarize(np.array([np.nan, -3.0, 4.0, np.nan]))
        self.assertEqual(stats["observed"], 2)
        self.assertEqual(float(stats["mean_m"]), 0.5)
        self.assertEqual(float(stats["share_gt_3m"]), 0.5)

    def test_infinite_measurements_are_invalid(self):
        with self.assertRaises(ValueError):
            summarize(np.array([np.inf]))
