# Robust Bayesian State Estimation Under Non-Gaussian Noise

[![Tests](https://github.com/vincernkoay/robust-bayesian-filtering/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/vincernkoay/robust-bayesian-filtering/actions/workflows/test.yml)
[Research paper (PDF)](paper/report.pdf) · [Filter walkthrough](notebooks/01_filter_mechanics.ipynb) · [Paired analysis](notebooks/02_paired_evaluation.ipynb) · [Protocol](docs/protocol.md)

**When should a tracker discount an unexpected reading?** On simulated paths with 5% contamination, switching from Gaussian to Student t particle weights cut mean position RMSE from **1.725 m to 0.774 m**. After a sustained sensor bias, the same switch delayed recovery by **0.91 updates** at the primary 2 m tolerance.

Each of 128 trajectories follows a moving target for 240 one-second samples. A Kalman filter and two bootstrap particle filters receive identical readings within each condition. The Gaussian particle filter approximates the Kalman solution. Switching the likelihood at the same budget of 1,024 particles tests how much the sensor model matters.

[![Student t minus Gaussian particle RMSE across six sensor conditions. The largest reduction is 0.951 m under contamination, with a paired 95% interval for the reduction of 0.857 to 1.053 m.](figures/accuracy.png)](figures/accuracy.pdf)

## Where the choice matters

| Mean position RMSE (m) | Kalman | Gaussian particles | Student t particles |
|---|---:|---:|---:|
| Gaussian | 0.689 | 0.691 | 0.731 |
| Student t | 0.670 | 0.687 | 0.579 |
| Contamination | 1.521 | 1.725 | 0.774 |
| Bias | 2.572 | 2.570 | 2.594 |
| Outage | 5.529 | 5.562 | 5.560 |
| Combined | 2.608 | 2.609 | 2.566 |

We calculate each trajectory’s RMSE first, then average across paths. The chart uses 5,000 paired bootstrap draws of whole paths. Its pointwise intervals describe simulation uncertainty under fixed dynamics. The contamination mixture changes both tail behavior and variance.

- **Calibration.** During a 6 m offset the Kalman 95% interval stayed 2.68 m wide and covered the true position only once in 5,120 steps. Even Student t coverage fell to 4.16%. None of the filters estimates a bias state. [See coverage, width and interval scores](docs/study.md#calibration-under-bias).
- **Recovery.** Five consecutive errors within 2 m confirm recovery. All paths confirmed within 100 updates. Tightening the tolerance to 1 m reversed the particle filter ranking after the combined fault. [Compare thresholds and censoring rules](docs/study.md#recovery-after-restoration).
- **Particle budget.** On 32 matched paths, median Gaussian effective sample size fell from 794 to 27 when readings resumed. Quadrupling the budget roughly tripled runtime and changed mean absolute error at that step by only +0.002 m. [Inspect the outage and cost analysis](docs/budgets.md).

## Installation

Use Python 3.12 from the repository root. The simulator supplies the data and ground truth.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e . --no-deps
make test
```

## Reproduce the results

| Command | What it does |
|---|---|
| `make pilot` | Run eight development paths under six sensor conditions in `results/pilot/`. |
| `make reproduce` | Run the full experiment, bootstrap and budget checks, then compare all ten CSVs in `build/study/` with the [published tables](results/study/). |
| `make verify` | Check an existing run again without simulating paths. Timing measurements may vary. |

The [experiment guide](docs/experiment.md) explains the output columns, verification tolerances and separate run directories. CI runs the tests, checks the sensor audit, renders the study figures and executes both notebooks. The full Monte Carlo run is a separate command.

### Explore the estimators

Start with the [six sensor traces](figures/sensor-errors.png) and [pilot sensor audit](results/sensor_audit.csv). Follow the [Kalman update](docs/kalman.md) through missing readings, then compare [particle estimates](docs/particles.md) with the exact Gaussian solution. Run `python scripts/check_particles.py` to repeat that comparison.

### Rebuild the notebooks and paper

```bash
python -m pip install -r requirements-notebooks.txt
make notebooks
make paper
```

The notebooks run in fresh kernels and write to `build/notebooks/`. The paired analysis and four paper figures read the published tables. Run `make figures` for the charts alone, or `python scripts/plot_study.py --study-dir build/study --output-dir build/figures` to chart a fresh run.

The paper target rebuilds the figures and compiles [the LaTeX source](paper/report.tex) with latexmk and pdfLaTeX. Install TeX Live with the recommended LaTeX and font packages. The paper’s tables and text describe the published run. The [reading list](docs/reading.md) connects each method to its source.
