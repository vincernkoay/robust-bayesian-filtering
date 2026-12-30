"""Paired trajectory experiments. Only the scoring layer sees the true states."""

import csv
from collections import defaultdict
from pathlib import Path
from time import perf_counter

from .kalman import kalman_filter
from .metrics import recovery, score, summarize_recovery
from .particle import particle_filter
from .simulation import FAULT_END, FAULT_START, SCENARIOS, simulate

PHASES = {
    "full": slice(None),
    "before": slice(None, FAULT_START),
    "during": slice(FAULT_START, FAULT_END),
    "after": slice(FAULT_END, None),
}
TRANSIENT = ("bias", "outage", "combined")
PRIMARY_BUDGET = 1024
PILOT = range(10_000, 10_008)
EVALUATION = range(20_000, 20_128)
TABLES = ("scores", "recovery", "diagnostics", "timing")


def run_trial(scenario: str, seed: int, n_particles: int = PRIMARY_BUDGET) -> dict[str, list]:
    """Use one sensor trace for all three methods and matched particle streams."""
    path = simulate(scenario, seed)
    tables = {name: [] for name in TABLES}
    for method in ("kalman", "gaussian_pf", "student_t_pf"):
        exact = method == "kalman"
        key = dict(
            scenario=scenario, seed=seed, method=method, n_particles=0 if exact else n_particles
        )
        start = perf_counter()
        if exact:
            result = kalman_filter(path.observations)
            reference = result.mean[:, 0]
        else:
            result = particle_filter(
                path.observations,
                likelihood=method.removesuffix("_pf"),
                seed=seed,
                n_particles=n_particles,
            )
        elapsed = perf_counter() - start
        tables["timing"].append(
            dict(
                **key,
                seconds=elapsed,
                min_ess=None if exact else result.ess.min(),
                resampling_rate=None if exact else result.resampled.mean(),
            )
        )
        for phase, window in PHASES.items():
            values = score(
                path.truth[window], result.mean[window], result.position_intervals[window]
            )
            tables["scores"].append(dict(**key, phase=phase, **values))

        errors = result.mean[:, 0] - path.truth[:, 0]
        if scenario in TRANSIENT:
            for threshold in (1, 2, 3):
                updates, confirmed = recovery(errors[FAULT_END:], threshold=threshold)
                tables["recovery"].append(
                    dict(**key, threshold=threshold, updates=updates, confirmed=confirmed)
                )

        if scenario == "outage":
            for t in range(FAULT_END - 5, FAULT_END + 6):
                tables["diagnostics"].append(
                    dict(
                        **key,
                        t=t,
                        position_error=errors[t],
                        kalman_difference=result.mean[t, 0] - reference[t],
                        ess=None if exact else result.ess[t],
                        resampled=None if exact else result.resampled[t],
                    )
                )
    return tables


def trial_plan(study: bool = False):
    """Yield primary trials first, then the protocol's two sensitivity budgets."""
    for seed in EVALUATION if study else PILOT:
        for scenario in SCENARIOS:
            yield scenario, seed, PRIMARY_BUDGET
    if study:
        for seed in EVALUATION[:32]:
            for scenario in ("gaussian", "contamination", "outage"):
                for budget in (256, 4096):
                    yield scenario, seed, budget


def recovery_summary(records):
    """Summarize each sensor, method, budget and tolerance separately."""
    fields = ("scenario", "method", "n_particles", "threshold")
    groups = defaultdict(list)
    for row in records:
        key = tuple(row[field] for field in fields)
        groups[key].append((row["updates"], row["confirmed"]))
    return [
        dict(zip(fields, key), trajectories=len(pairs), **summarize_recovery(pairs))
        for key, pairs in groups.items()
    ]


def run_experiment(output: Path, *, study: bool = False) -> None:
    """Collect per-trajectory records and write CSVs only after all trials finish."""
    tables = {name: [] for name in TABLES}
    for scenario, seed, budget in trial_plan(study):
        trial = run_trial(scenario, seed, budget)
        for name, rows in trial.items():
            # Recompute the reference for diagnostics but store it only once.
            tables[name].extend(
                row for row in rows if budget == PRIMARY_BUDGET or row["method"] != "kalman"
            )
    tables["recovery_summary"] = recovery_summary(tables["recovery"])
    output.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with (output / f"{name}.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
