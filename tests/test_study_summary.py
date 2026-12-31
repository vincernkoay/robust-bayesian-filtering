"""Reconcile the published evaluation with per-trajectory observations."""

import csv
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
import unittest

from scripts.summarize_study import summarize

DATA = Path(__file__).resolve().parents[1] / "results" / "study"


def read(name):
    with (DATA / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


class StudySummaryTests(unittest.TestCase):
    def test_regeneration(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("scores.csv", "timing.csv"):
                (root / name).write_bytes((DATA / name).read_bytes())
            summarize(root)
            for name in ("summary.csv", "costs.csv"):
                self.assertEqual((root / name).read_bytes(), (DATA / name).read_bytes())

    def test_recovery_denominators(self):
        groups = {}
        for r in read("recovery"):
            key = (r["scenario"], r["method"], r["n_particles"], r["threshold"])
            pairs = groups.setdefault(key, {})
            self.assertNotIn(r["seed"], pairs)
            self.assertIn(r["confirmed"], ("True", "False"))
            if r["confirmed"] == "False":
                self.assertEqual(r["updates"], "100")
            pairs[r["seed"]] = int(r["updates"]), r["confirmed"] == "True"
        for r in read("recovery_summary"):
            key = (r["scenario"], r["method"], r["n_particles"], r["threshold"])
            pairs = groups.pop(key)
            size = 128 if r["n_particles"] in ("0", "1024") else 32
            self.assertEqual(set(map(int, pairs)), set(range(20_000, 20_000 + size)))
            updates, flags = zip(*pairs.values())
            self.assertAlmostEqual(float(r["confirmation_rate"]), mean(flags))
            self.assertAlmostEqual(float(r["capped_mean"]), mean(updates))
        self.assertFalse(groups)
