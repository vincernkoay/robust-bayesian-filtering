"""Verify a rerun against the ordered CSV tables from the published study."""

import argparse
import csv
import math
import sys
from itertools import zip_longest
from pathlib import Path

# Expected data rows for the fixed study plan, excluding each header.
ROW_COUNTS = {
    "scores.csv": 10_752,
    "timing.csv": 2_688,
    "diagnostics.csv": 5_632,
    "summary.csv": 72,
    "costs.csv": 18,
    "recovery.csv": 3_840,
    "recovery_summary.csv": 39,
    "contrasts.csv": 708,
    "budgets.csv": 18,
    "outage.csv": 77,
}
RUNTIME = {
    "timing.csv": {"seconds"},
    "costs.csv": {"median_ms"},
    "budgets.csv": {"median_ms", "runtime_ratio"},
}
EXACT = {
    "scenario",
    "seed",
    "method",
    "n_particles",
    "phase",
    "reference",
    "metric",
    "trajectories",
    "t",
    "threshold",
    "updates",
    "confirmed",
    "resampled",
    "median",
}
TOLERANCE = 1e-10


def check_value(name: str, line: int, field: str, original: str, new: str) -> None:
    """Check one field with the comparison rule for its role in the table."""
    location = f"{name} row {line}, column {field}"
    runtime = field in RUNTIME.get(name, ())
    if field in EXACT or (not original and not runtime):
        equal = original == new
    else:
        try:
            a, b = float(original), float(new)
        except ValueError as exc:
            raise ValueError(
                f"{location} expects numbers, got {original!r} and {new!r}"
            ) from exc
        if not math.isfinite(a) or not math.isfinite(b):
            raise ValueError(f"{location} requires finite values, got {a} and {b}")
        if runtime:
            if min(a, b) <= 0:
                raise ValueError(f"{location} requires positive values, got {a} and {b}")
            return
        equal = math.isclose(a, b, rel_tol=TOLERANCE, abs_tol=TOLERANCE)
    if not equal:
        raise ValueError(f"{location} expected {original!r}, got {new!r}")


def check_table(reference: Path, candidate: Path) -> int:
    """Compare one CSV in file order. Discrete fields and missing values must match exactly."""
    name = reference.name
    if reference.samefile(candidate):
        raise ValueError(f"{name} shares a file with the reference")
    timing = RUNTIME.get(name, set())
    with (
        reference.open(encoding="utf-8", newline="") as ref,
        candidate.open(encoding="utf-8", newline="") as run,
    ):
        expected = csv.reader(ref, strict=True)
        actual = csv.reader(run, strict=True)
        fields = next(expected, [])
        header = next(actual, [])
        if not fields or "" in fields or len(set(fields)) != len(fields):
            raise ValueError(f"{name} has a missing or invalid reference header")
        if header != fields:
            raise ValueError(f"{name} header mismatch, expected {fields}, got {header}")
        if not timing.issubset(fields):
            raise ValueError(
                f"{name} missing runtime columns {sorted(timing.difference(fields))}"
            )

        count = 0
        for line, (left, right) in enumerate(zip_longest(expected, actual), start=2):
            if left is None or right is None:
                issue = "extra" if left is None else "missing"
                raise ValueError(f"{name} row {line} is {issue} in the rerun")
            if len(left) != len(fields) or len(right) != len(fields):
                raise ValueError(
                    f"{name} row {line} expects {len(fields)} fields, "
                    f"found {len(left)} in reference and {len(right)} in rerun"
                )
            count += 1
            for field, original, new in zip(fields, left, right, strict=True):
                check_value(name, line, field, original, new)
        if count != ROW_COUNTS[name]:
            raise ValueError(f"{name} expects {ROW_COUNTS[name]} data rows, found {count}")
        return count


def verify_study(study_dir: Path, reference_dir: Path) -> int:
    """Require two distinct study directories and the complete CSV manifest."""
    for folder in (reference_dir, study_dir):
        if not folder.is_dir():
            raise ValueError(f"Missing study directory {folder}")
        tables = {p.name for p in folder.glob("*.csv") if p.is_file()}
        missing = sorted(ROW_COUNTS.keys() - tables)
        extra = sorted(tables - ROW_COUNTS.keys())
        if missing or extra:
            raise ValueError(f"{folder} has missing CSVs {missing} and unexpected CSVs {extra}")
    if study_dir.samefile(reference_dir):
        raise ValueError("Rerun and reference must be different directories")
    return sum(check_table(reference_dir / name, study_dir / name) for name in ROW_COUNTS)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-dir", type=Path, default=Path("build/study"))
    parser.add_argument("--reference-dir", type=Path, default=Path("results/study"))
    args = parser.parse_args()
    try:
        rows = verify_study(args.study_dir, args.reference_dir)
    except (ValueError, OSError, csv.Error) as exc:
        print(f"Study verification failed. {exc}", file=sys.stderr)
        return 1
    print(
        f"Verified {rows:,} rows in {len(ROW_COUNTS)} tables at absolute and relative "
        f"tolerance {TOLERANCE:g}. Runtime measurements and ratios are finite and positive."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
