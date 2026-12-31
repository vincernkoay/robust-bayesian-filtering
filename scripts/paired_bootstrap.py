"""Paired trajectory bootstrap of the primary study, using method minus reference."""

import argparse
import csv
from itertools import product
from pathlib import Path

import numpy as np

from robust_tracking.experiment import EVALUATION, PHASES, PRIMARY_BUDGET, TRANSIENT
from robust_tracking.simulation import SCENARIOS

PARTICLE_METHODS = ("student_t_pf", "gaussian_pf")
THRESHOLDS = ("1", "2", "3")
COMPARISONS = (("student_t_pf", "gaussian_pf"), ("gaussian_pf", "kalman"))
SCORE_METRICS = (
    "position_rmse",
    "velocity_rmse",
    "position_mae",
    "velocity_mae",
    "position_p95",
    *(
        f"{metric}_{level}"
        for level in (50, 80, 95)
        for metric in ("coverage", "width", "interval_score")
    ),
)
RECOVERY_METRICS = ("capped_mean", "confirmation_rate")


def _recovery_values(row):
    """Keep censored trajectories in both the capped time and event indicator."""
    updates = int(row["updates"])
    flag = row["confirmed"]
    if flag not in ("True", "False") or not 5 <= updates <= 100:
        raise ValueError("Invalid recovery outcome")
    if flag == "False" and updates != 100:
        raise ValueError("Unconfirmed paths must be censored at update 100")
    return updates, float(flag == "True")


def _read_primary(path: Path, *, recovery: bool):
    """Align each scenario, phase or threshold, and method by evaluation seed."""
    scenarios = TRANSIENT if recovery else SCENARIOS
    groups = THRESHOLDS if recovery else PHASES
    field = "threshold" if recovery else "phase"
    metrics = RECOVERY_METRICS if recovery else SCORE_METRICS
    methods = (*PARTICLE_METHODS, "kalman")
    index = {seed: i for i, seed in enumerate(EVALUATION)}
    values = {
        key: np.full((len(index), len(metrics)), np.nan)
        for key in product(scenarios, groups, methods)
    }
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        required = {"method", "n_particles", "seed", "scenario", field}
        required.update(("updates", "confirmed") if recovery else metrics)
        if missing_fields := required.difference(reader.fieldnames or ()):
            raise ValueError(f"Missing {path.name} columns: {sorted(missing_fields)}")
        for row in reader:
            method, budget = row["method"], int(row["n_particles"])
            if method in PARTICLE_METHODS and budget in (256, 4096):
                continue  # Secondary particle budgets are separate comparisons.
            key = row["scenario"], row[field], method
            seed = int(row["seed"])
            if key not in values or seed not in index:
                raise ValueError(f"Unexpected {path.name} key {key}, seed {seed}")
            if budget != (0 if method == "kalman" else PRIMARY_BUDGET):
                raise ValueError(f"Invalid particle budget for {key}, seed {seed}")
            target = values[key][index[seed]]
            if not np.isnan(target[0]):
                raise ValueError(f"Duplicate {path.name} row for {key}, seed {seed}")
            target[:] = _recovery_values(row) if recovery else [float(row[m]) for m in metrics]
            if not np.isfinite(target).all():
                raise ValueError(f"Nonfinite outcome for {key}, seed {seed}")

    for key, data in values.items():
        missing = np.flatnonzero(np.isnan(data[:, 0]))
        if missing.size:
            raise ValueError(
                f"Missing {path.name} row for {key}, seed {EVALUATION[missing[0]]}"
            )
    return values, metrics, scenarios, groups


def contrasts(directory: Path) -> list[dict]:
    """Use a single set of paired draws for every metric and comparison.

    Rows in each array correspond to the same ordered trajectory IDs. Subtract
    first, then draw whole rows with replacement. Each interval is pointwise.
    """
    n = len(EVALUATION)
    draws = np.random.default_rng(31_000).integers(n, size=(5_000, n))
    rows = []
    for recovery in (False, True):
        path = directory / ("recovery.csv" if recovery else "scores.csv")
        data, metrics, scenarios, groups = _read_primary(path, recovery=recovery)
        for scenario, group, (method, reference) in product(scenarios, groups, COMPARISONS):
            diff = data[scenario, group, method] - data[scenario, group, reference]
            for metric, series in zip(metrics, diff.T, strict=True):
                means = series[draws].mean(axis=1)
                low, high = np.quantile(means, [0.025, 0.975])
                rows.append(
                    dict(
                        scenario=scenario,
                        phase="after" if recovery else group,
                        threshold=group if recovery else "",
                        method=method,
                        reference=reference,
                        metric=metric,
                        trajectories=n,
                        delta=series.mean(),
                        low=low,
                        high=high,
                    )
                )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-dir", type=Path, default=Path("results/study"))
    directory = parser.parse_args().study_dir
    rows = contrasts(directory)
    output = directory / "contrasts.csv"
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} primary paired comparisons to {output}")


if __name__ == "__main__":
    main()
