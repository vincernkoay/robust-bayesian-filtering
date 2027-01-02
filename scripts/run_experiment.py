"""Run the development pilot by default. Reserve --study for the evaluation sample."""

import argparse
from pathlib import Path

from robust_tracking.experiment import run_experiment


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", action="store_true", help="run the full benchmark")
    parser.add_argument("--output-root", type=Path)
    args = parser.parse_args(argv)
    root = args.output_root or Path("build" if args.study else "results")
    output = root / ("study" if args.study else "pilot")
    published = Path(__file__).resolve().parents[1] / "results" / "study"
    references = list(published.glob("*.csv"))
    aliases_reference = any(
        target.samefile(reference)
        for target in output.glob("*.csv")
        if target.is_file()
        for reference in references
    )
    if output.resolve() == published.resolve() or aliases_reference:
        parser.error("Choose a different output root to preserve the published study")
    run_experiment(output, study=args.study)
    print(f"Wrote paired trajectory tables to {output}")


if __name__ == "__main__":
    main()
