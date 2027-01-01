# Robust Bayesian State Estimation Under Non-Gaussian Noise

[Research paper (PDF)](paper/report.pdf) · [Filter walkthrough](notebooks/01_filter_mechanics.ipynb) · [Paired analysis](notebooks/02_paired_evaluation.ipynb)

[Benchmark protocol](docs/protocol.md) · [Simulator](src/robust_tracking/simulation.py) · [Sensor audit](results/sensor_audit.csv) · [Reading list](docs/reading.md)

**When a sensor starts reporting bad positions, how quickly can a tracker recover without becoming overconfident?**

This Python benchmark follows a moving target through six controlled sensor conditions. The experiment compares a Kalman filter with two bootstrap particle filters. One uses the same Gaussian observation model as the Kalman filter. The other uses a Student t likelihood to reduce the influence of extreme readings.

**Student t weighting helped most with isolated outliers.** Across 128 paired trajectories under contamination, it reduced mean position RMSE by 0.951 m versus Gaussian particles (95% paired bootstrap interval for the reduction, 0.857–1.053 m). After a sustained bias, it took 0.91 more updates to confirm recovery at the 2 m threshold.

| Mean position RMSE (m) | Kalman | Gaussian particles | Student t particles |
|---|---:|---:|---:|
| Gaussian | 0.689 | 0.691 | 0.731 |
| Student t | 0.670 | 0.687 | 0.579 |
| Contamination | 1.521 | 1.725 | 0.774 |
| Bias | 2.572 | 2.570 | 2.594 |
| Outage | 5.529 | 5.562 | 5.560 |
| Combined | 2.608 | 2.609 | 2.566 |

[Full evaluation and uncertainty](docs/study.md) · [Particle budget comparison](docs/budgets.md) · [Results tables](results/study/)

[![Paired position RMSE differences across six conditions. Student t weights improve accuracy most under contamination.](figures/accuracy.png)](figures/accuracy.pdf)

The traces below show raw sensor errors before filtering.

[![Six error paths from identical simulated motion under Gaussian noise, heavy tails, contamination, bias, outage and combined faults.](figures/sensor-errors.png)](figures/sensor-errors.pdf)

## How different are the sensors?

The simulator pairs each true path across all six conditions. In a pilot of 128 paths with 240 observations each, the two equal-variance sensors differed sharply in the frequency of large errors.

| Sensor | Absolute errors over 3 m | Share of 30,720 readings |
|---|---:|---:|
| Gaussian | 89 | 0.29% |
| Student t, 3 degrees of freedom | 414 | 1.35% |
| Gaussian with 5% contamination | 1,253 | 4.08% |

During the 40-second fault window, the biased sensor read **6.003 m high** on average. The outage removed all 5,120 scheduled readings. The combined condition retained 3,067 readings and added a 6 m offset. The [phase-level audit](results/sensor_audit.csv) leaves error statistics blank when no measurements exist.

## What happens when the sensor goes silent?

The [Kalman reference](docs/kalman.md) predicts through each missing reading. Its 95% position interval widens from **2.68 m** before the outage to **126.37 m** after 40 missed readings. The first returning measurement narrows it to **3.92 m**.

A sensor that keeps reporting a biased position presents a different problem. The filter still assumes a working sensor, so its interval stays narrow even as its position estimate shifts by nearly 6 m. The [independent checks](tests/test_kalman_reference.py) verify the state and covariance by conditioning directly on past measurements.

## How many particles are enough?

On eight Gaussian pilot paths, the average RMS difference between the particle and Kalman position estimates fell from 10.2 cm at 256 particles to 2.2 cm at 4,096. With a 40-second outage, the corresponding differences were 58.9 cm and 11.0 cm. These numbers measure approximation error relative to Kalman. The [particle filter notes](docs/particles.md) explain the comparison and the separate numerical check for the Student t update.

## How are the estimates scored?

| Outcome | Measurement |
|---|---|
| Accuracy | Position and velocity RMSE and mean absolute error, measured separately |
| Uncertainty | Coverage, width and interval score for 50%, 80% and 95% position intervals |
| Recovery | Updates needed to confirm five consecutive position errors within 2 m after the fault ends |

The main benchmark used 128 trajectories distinct from the pilot. Each estimator sees only the measurements available at that time. Runs that fail to recover before the end of the trace remain in the analysis.

### Recovery in the main study

All 128 paths per method and fault met the primary criterion within 100 updates. The table reports mean updates to confirmation. Five is the earliest possible result.

| Fault | Kalman | Gaussian particles | Student t particles |
|---|---:|---:|---:|
| Bias | 6.36 | 6.95 | 7.85 |
| Outage | 5.13 | 5.24 | 5.19 |
| Combined | 5.95 | 6.23 | 7.02 |

The combined-fault ranking of the particle methods reverses when the threshold tightens from 2 m to 1 m. See the [paired sensitivity checks](docs/study.md#student-t-particles-minus-gaussian-particles). Fast recovery after an outage can coexist with large errors while the sensor is silent.

## Reproduce the pilot

Use Python 3.12 from the repository root. No external dataset or API key is required.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e . --no-deps
python -m unittest discover -s tests -v
python scripts/audit_sensors.py
python scripts/plot_scenarios.py
python scripts/check_particles.py
python scripts/run_experiment.py
```

For the full benchmark, run `make study` after installation. It writes to `build/study/` and keeps the published tables intact. See the [runner guide](docs/experiment.md).

To check how paired scenarios work, compare a clean reading with a biased one on the same trajectory.

```python
from robust_tracking.simulation import simulate

clean = simulate("gaussian", seed=10_000)
biased = simulate("bias", seed=10_000)

print(biased.observations[110] - clean.observations[110])  # 6 m
print(biased.observations[140] - clean.observations[140])  # 0 m
```

The study uses synthetic one-dimensional motion with known ground truth. Its conclusions depend on the chosen dynamics, sensor faults and particle budget.

## Rebuild the paper and notebooks

After installing the project above, run these commands from the repository root.

```bash
python -m pip install -r requirements-notebooks.txt
make notebooks
make paper
```

The [notebook runner](notebooks/execute.py) executes each notebook in a fresh kernel and writes copies to `build/notebooks/`. The second notebook and all four report figures use the published study tables. To chart a fresh simulation separately, run `python scripts/plot_study.py --study-dir build/study --output-dir build/figures` after `make study`.

Run `make figures` for the charts alone. The paper target rebuilds the figures and compiles [the LaTeX source](paper/report.tex) into `paper/report.pdf`. It requires latexmk and pdfLaTeX with the recommended LaTeX and font packages from TeX Live. The prose and tables describe the published run, including its machine-specific timings.
