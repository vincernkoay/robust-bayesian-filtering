"""Run both notebooks with the invoking Python and keep published files intact by default."""

import argparse
import os
import sys
from tempfile import TemporaryDirectory
from pathlib import Path

import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent


def execute(path, output):
    book = nbformat.read(path, as_version=4)
    client = NotebookClient(book, kernel_name="python3", timeout=120, record_timing=False)
    # A registered python3 kernel may point to an unrelated environment.
    client.km = client.create_kernel_manager()
    client.km.kernel_spec.argv = [
        sys.executable,
        "-m",
        "ipykernel_launcher",
        "-f",
        "{connection_file}",
    ]
    with TemporaryDirectory() as cache:
        env = dict(os.environ)
        env.update(
            IPYTHONDIR=cache,
            MPLCONFIGDIR=cache,
            XDG_CACHE_HOME=cache,
            MPLBACKEND="module://matplotlib_inline.backend_inline",
        )
        client.execute(cwd=str(HERE), env=env)
    nbformat.validate(book)
    if not any(
        "image/png" in result.get("data", {})
        for cell in book.cells
        for result in cell.get("outputs", [])
    ):
        raise RuntimeError(f"No inline plots in {path.name}")
    nbformat.write(book, output / path.name)
    print(f"Executed {path.name} with {sys.executable}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=HERE.parent / "build" / "notebooks")
    destination = parser.parse_args().output_dir
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("01_filter_mechanics.ipynb", "02_paired_evaluation.ipynb"):
        execute(HERE / name, destination)
