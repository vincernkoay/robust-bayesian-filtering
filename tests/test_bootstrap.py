"""Verify paired estimates against direct resampling of fabricated study records."""

import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from numpy.testing import assert_allclose

from scripts import paired_bootstrap as bootstrap


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        # Retain the full set of 128 trajectory IDs on a single test scenario.
        self.enterContext(
            patch.multiple(
                bootstrap, SCENARIOS=("outage",), TRANSIENT=("outage",), PHASES=("after",)
            )
        )
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.scores, self.recoveries = [], []
        seeds = range(20_000, 20_128)
        for method in ("student_t_pf", "gaussian_pf", "kalman"):
            # Reverse one method so matching by file order gives incorrect intervals.
            for seed in reversed(seeds) if method == "gaussian_pf" else seeds:
                key = dict(
                    scenario="outage",
                    seed=seed,
                    method=method,
                    n_particles=0 if method == "kalman" else 1024,
                )
                i = seed - 20_000
                base = (127 - i) / 256
                offset = {"student_t_pf": (i / 256) ** 2, "gaussian_pf": 0, "kalman": 0.125}
                values = dict.fromkeys(bootstrap.SCORE_METRICS, base + offset[method])
                self.scores.append(dict(**key, phase="after", **values))
                for threshold in (1, 2, 3):
                    missed = method == "student_t_pf" and i % 2 == 0
                    self.recoveries.append(
                        dict(
                            **key,
                            threshold=threshold,
                            updates=100 if missed else 10 - threshold,
                            confirmed=not missed,
                        )
                    )

    def write(self):
        for table, rows in (("scores", self.scores), ("recovery", self.recoveries)):
            with (self.directory / f"{table}.csv").open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)

    def test_shared_draws_across_metrics_and_methods(self):
        self.scores.append(dict(self.scores[0], n_particles=256, position_mae=999))
        self.recoveries.append(
            dict(self.recoveries[0], n_particles=4096, updates=5, confirmed=True)
        )
        self.write()
        rows = bootstrap.contrasts(self.directory)
        self.assertEqual(len(rows), 2 * (14 + 3 * 2))
        # Use explicit sampled seed IDs and evaluate the known effect for each ID.
        rng = np.random.default_rng(31_000)
        sampled = rng.choice(range(20_000, 20_128), size=(5000, 128)) - 20_000
        indices = np.arange(128)
        for row in rows:
            self.assertEqual(row["trajectories"], 128)
            self.assertEqual(row["phase"], "after")
            if row["method"] == "student_t_pf":
                self.assertEqual(row["reference"], "gaussian_pf")
                if row["threshold"]:
                    multiplier = (
                        (90 + int(row["threshold"])) if row["metric"] == "capped_mean" else -1
                    )
                    effect = (indices % 2 == 0) * multiplier
                else:
                    effect = (indices / 256) ** 2
            else:
                self.assertEqual((row["method"], row["reference"]), ("gaussian_pf", "kalman"))
                effect = np.full(128, 0.0 if row["threshold"] else -0.125)
            limits = np.percentile(effect[sampled].mean(axis=1), [2.5, 97.5])
            self.assertAlmostEqual(row["delta"], effect.mean())
            assert_allclose([row["low"], row["high"]], limits, atol=1e-12)

    def test_reject_missing_method_seed_pair(self):
        self.recoveries.pop()
        self.write()
        with self.assertRaisesRegex(ValueError, "Missing.*20127"):
            bootstrap.contrasts(self.directory)

    def test_reject_duplicate_before_resampling(self):
        self.scores.append(self.scores[0])
        self.write()
        with self.assertRaisesRegex(ValueError, "Duplicate.*20000"):
            bootstrap.contrasts(self.directory)

    def test_reject_unexpected_id_budget_or_nonfinite_metric(self):
        for key, value in (("seed", 10000), ("n_particles", 512), ("velocity_mae", "nan")):
            with self.subTest(key=key), patch.dict(self.scores[0], {key: value}):
                self.write()
                with self.assertRaises(ValueError):
                    bootstrap.contrasts(self.directory)

    def test_reject_invalid_censoring(self):
        self.recoveries[0].update(confirmed=False, updates=99)
        self.write()
        with self.assertRaisesRegex(ValueError, "censored"):
            bootstrap.contrasts(self.directory)
