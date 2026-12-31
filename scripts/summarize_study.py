"""Validate the primary panel and average scores over trajectories, never time rows."""

import argparse
import csv
from itertools import product
from pathlib import Path
from statistics import fmean, median

import numpy as np

from robust_tracking.experiment import EVALUATION, PHASES, PRIMARY_BUDGET
from robust_tracking.simulation import SCENARIOS

METHODS = ("kalman", "gaussian_pf", "student_t_pf")


def primary_rows(path, phases):
    """Require exactly one primary record per key for every scheduled trajectory."""
    rows = {}
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            budget = int(row["n_particles"])
            if budget in (256, 4096):
                continue
            if budget != (0 if row["method"] == "kalman" else PRIMARY_BUDGET):
                raise ValueError(f"Unexpected budget in {path}")
            key = (row["scenario"], row["method"], row.get("phase"), int(row["seed"]))
            if key in rows:
                raise ValueError(f"Duplicate record {key}")
            rows[key] = row
    if rows.keys() != set(product(SCENARIOS, METHODS, phases, EVALUATION)):
        raise ValueError(f"Incomplete or unexpected panel in {path}")
    return rows


def column(records, name):
    values = [float(row[name]) for row in records]
    if not np.isfinite(values).all():
        raise ValueError(f"Nonfinite value in {name}")
    return values


def summarize(directory):
    scores = primary_rows(directory / "scores.csv", PHASES)
    times = primary_rows(directory / "timing.csv", [None])
    summary, costs = [], []
    for scenario, method in product(SCENARIOS, METHODS):
        key = dict(scenario=scenario, method=method, trajectories=len(EVALUATION))
        for phase in PHASES:
            group = [scores[scenario, method, phase, seed] for seed in EVALUATION]
            means = {
                name: fmean(column(group, name))
                for name in group[0]
                if name not in {"scenario", "method", "phase", "seed", "n_particles"}
            }
            summary.append(dict(**key, phase=phase, **means))

        group = [times[scenario, method, None, seed] for seed in EVALUATION]
        particle = method != "kalman"
        costs.append(
            dict(
                **key,
                median_ms=1000 * median(column(group, "seconds")),
                min_ess=min(column(group, "min_ess")) if particle else None,
                mean_resampling_rate=(
                    fmean(column(group, "resampling_rate")) if particle else None
                ),
            )
        )
    for name, records in (("summary", summary), ("costs", costs)):
        with (directory / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-dir", type=Path, default=Path("results/study"))
    summarize(parser.parse_args().study_dir)
