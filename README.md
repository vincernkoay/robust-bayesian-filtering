# Robust Bayesian State Estimation Under Non-Gaussian Noise

[Benchmark protocol](docs/protocol.md) · [Simulator](src/robust_tracking/simulation.py) · [Sensor audit](results/sensor_audit.csv) · [Reading list](docs/reading.md)

**When a sensor starts reporting bad positions, how quickly can a tracker recover without becoming overconfident?**

This Python benchmark follows a moving target through six controlled sensor conditions. The experiment compares a Kalman filter with two bootstrap particle filters. One uses the same Gaussian observation model as the Kalman filter. The other uses a Student t likelihood to reduce the influence of extreme readings.

**Current stage.** The simulator and [Gaussian Kalman filter](src/robust_tracking/kalman.py) are implemented and tested. The particle filters and paired comparison are next. The traces below show raw sensor errors before filtering.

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

## What will count as a good estimate?

| Outcome | Measurement |
|---|---|
| Accuracy | Position and velocity RMSE and mean absolute error, measured separately |
| Uncertainty | Coverage, width and interval score for 50%, 80% and 95% position intervals |
| Recovery | Updates needed to confirm five consecutive position errors within 2 m after the fault ends |

The main benchmark reserves 128 fresh trajectories. Each estimator sees only the measurements available at that time. Runs that fail to recover before the end of the trace remain in the analysis.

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
```

To check how paired scenarios work, compare a clean reading with a biased one on the same trajectory.

```python
from robust_tracking.simulation import simulate

clean = simulate("gaussian", seed=10_000)
biased = simulate("bias", seed=10_000)

print(biased.observations[110] - clean.observations[110])  # 6 m
print(biased.observations[140] - clean.observations[140])  # 0 m
```

The study uses synthetic one-dimensional motion with known ground truth. Its conclusions will depend on the chosen dynamics, sensor faults and particle budget.
