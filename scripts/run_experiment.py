"""Run the development pilot by default. Reserve --study for the evaluation sample."""

import argparse
from pathlib import Path

from robust_tracking.experiment import run_experiment


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", action="store_true", help="run the full benchmark")
    parser.add_argument("--output-root", type=Path, default=Path("results"))
    args = parser.parse_args()
    output = args.output_root / ("study" if args.study else "pilot")
    run_experiment(output, study=args.study)
    print(f"Wrote paired trajectory tables to {output}")


if __name__ == "__main__":
    main()
