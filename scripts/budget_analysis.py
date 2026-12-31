"""Compare three particle budgets on the same 32 trajectories and inspect the outage."""

import argparse
import csv
from itertools import product
from pathlib import Path

import numpy as np

SEEDS = range(20_000, 20_032)
SCENARIOS = ("gaussian", "contamination", "outage")
METHODS = ("gaussian_pf", "student_t_pf")
BUDGETS = (256, 1024, 4096)


def read_table(path):
    """Index the matched subset by method, count, step and trajectory ID."""
    groups = {}
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            seed = int(row["seed"])
            if seed not in SEEDS or row["scenario"] not in SCENARIOS:
                continue
            if row.get("phase", "full") != "full":
                continue
            step = int(row["t"]) if "t" in row else None
            key = row["scenario"], row["method"], int(row["n_particles"]), step
            group = groups.setdefault(key, {})
            if seed in group:
                raise ValueError(f"{path.name} repeats {key} for seed {seed}")
            group[seed] = row
    return groups


def series(groups, key, field):
    """Align by seed even if two CSVs arrive in different orders."""
    try:
        values = np.array([float(groups[key][s][field]) for s in SEEDS])
    except KeyError as exc:
        raise ValueError(f"Incomplete {field} data for {key}: {exc}") from exc
    if not np.isfinite(values).all():
        raise ValueError(f"Nonfinite {field} data for {key}")
    return values


def paired_change(values, baseline, draws):
    """Bootstrap the mean of within-trajectory differences."""
    differences = values - baseline
    lo, hi = np.quantile(differences[draws].mean(axis=1), [0.025, 0.975])
    return differences.mean(), lo, hi


def budget_rows(scores, timing, draws):
    """Full-path accuracy and cost with 1,024 particles as the paired baseline."""
    for scenario, method, n in product(SCENARIOS, METHODS, BUDGETS):
        key = scenario, method, n, None
        reference = scenario, method, 1024, None
        rmse = series(scores, key, "position_rmse")
        baseline = series(scores, reference, "position_rmse")
        delta, lo, hi = paired_change(rmse, baseline, draws)
        seconds = series(timing, key, "seconds")
        baseline_seconds = series(timing, reference, "seconds")
        if min(seconds.min(), baseline_seconds.min()) <= 0:
            raise ValueError(f"Nonpositive runtime for {key}")
        yield dict(
            scenario=scenario,
            method=method,
            n_particles=n,
            trajectories=len(SEEDS),
            position_rmse=rmse.mean(),
            velocity_rmse=series(scores, key, "velocity_rmse").mean(),
            position_mae=series(scores, key, "position_mae").mean(),
            coverage_95=series(scores, key, "coverage_95").mean(),
            width_95=series(scores, key, "width_95").mean(),
            interval_score_95=series(scores, key, "interval_score_95").mean(),
            delta_position_rmse=delta,
            delta_low=lo,
            delta_high=hi,
            median_ms=1_000 * np.median(seconds),
            runtime_ratio=np.median(seconds) / np.median(baseline_seconds),
            min_ess=series(timing, key, "min_ess").min(),
            resampling_rate=series(timing, key, "resampling_rate").mean(),
        )


def outage_rows(diagnostics, draws):
    """Evaluate each return-window step separately, including the Kalman reference."""
    for t in range(135, 146):
        kalman = series(diagnostics, ("outage", "kalman", 0, t), "position_error")
        for method, n in [("kalman", 0), *product(METHODS, BUDGETS)]:
            key = "outage", method, n, t
            error = series(diagnostics, key, "position_error")
            gap = series(diagnostics, key, "kalman_difference")
            if not np.allclose(error - kalman, gap, rtol=1e-10, atol=1e-10):
                raise ValueError(f"Kalman difference does not match paired errors for {key}")
            row = dict(
                t=t,
                method=method,
                n_particles=n,
                trajectories=len(SEEDS),
                position_mae=abs(error).mean(),
                mean_abs_kalman_difference=abs(gap).mean(),
                delta_position_mae=None,
                delta_low=None,
                delta_high=None,
                median_ess=None,
                min_ess=None,
                median_ess_fraction=None,
                resampling_rate=None,
            )
            if n:
                base = series(diagnostics, ("outage", method, 1024, t), "position_error")
                delta, lo, hi = paired_change(abs(error), abs(base), draws)
                ess = series(diagnostics, key, "ess")
                if (ess < 1).any() or (ess > n).any():
                    raise ValueError(f"ESS outside [1, N] for {key}")
                flags = [diagnostics[key][s]["resampled"] for s in SEEDS]
                if flags != [str(value < n / 2) for value in ess]:
                    raise ValueError(f"Inconsistent resampling flags for {key}")
                row.update(
                    delta_position_mae=delta,
                    delta_low=lo,
                    delta_high=hi,
                    median_ess=np.median(ess),
                    min_ess=ess.min(),
                    median_ess_fraction=np.median(ess) / n,
                    resampling_rate=flags.count("True") / len(SEEDS),
                )
            yield row


def analyze(directory):
    scores, timing, diagnostics = (
        read_table(directory / f"{name}.csv") for name in ("scores", "timing", "diagnostics")
    )
    draws = np.random.default_rng(31_000).integers(len(SEEDS), size=(5_000, len(SEEDS)))
    tables = {
        "budgets": list(budget_rows(scores, timing, draws)),
        "outage": list(outage_rows(diagnostics, draws)),
    }
    for name, rows in tables.items():
        output = directory / f"{name}.csv"
        with output.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(f"Wrote {len(rows)} budget comparison rows to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-dir", type=Path, default=Path("results/study"))
    analyze(parser.parse_args().study_dir)
