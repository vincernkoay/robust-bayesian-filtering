"""Summarize raw sensor errors independently of any state estimator."""
import csv
from pathlib import Path

import numpy as np

from robust_tracking.simulation import FAULT_END, FAULT_START, SCENARIOS, simulate

ROOT = Path(__file__).resolve().parents[1]
PILOT_SEEDS = range(10_000, 10_128)
PHASES = {
    "before": slice(None, FAULT_START),
    "during": slice(FAULT_START, FAULT_END),
    "after": slice(FAULT_END, None),
}


def summarize(errors):
    """Report the denominator even when all observations are missing."""
    recorded = errors[~np.isnan(errors)]
    if not np.all(np.isfinite(recorded)):
        raise ValueError("Expected finite readings or NaN")
    row = {"scheduled": errors.size, "observed": recorded.size}
    if not recorded.size:
        return {**row, "mean_m": "", "rms_m": "", "p99_abs_m": "", "share_gt_3m": ""}
    return {
        **row,
        "mean_m": f"{recorded.mean():.5f}",
        "rms_m": f"{np.sqrt(np.mean(recorded**2)):.5f}",
        "p99_abs_m": f"{np.quantile(np.abs(recorded), 0.99):.5f}",
        "share_gt_3m": f"{np.mean(np.abs(recorded) > 3):.6f}",
    }


def rows():
    for scenario in SCENARIOS:
        paths = [simulate(scenario, seed) for seed in PILOT_SEEDS]
        errors = np.stack([p.observations - p.truth[:, 0] for p in paths])
        for name, phase in PHASES.items():
            yield {"scenario": scenario, "phase": name, **summarize(errors[:, phase])}


def main():
    output = ROOT / "results" / "sensor_audit.csv"
    output.parent.mkdir(exist_ok=True)
    records = list(rows())
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    print(f"Wrote {len(records)} sensor checks to {output.name}.")


if __name__ == "__main__":
    main()
