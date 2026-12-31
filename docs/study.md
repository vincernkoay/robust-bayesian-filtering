# Paired evaluation

[Protocol](protocol.md) · [Trajectory tables](../results/study/) · [Particle budgets and outages](budgets.md)

The study follows 128 simulated paths under six sensor regimes. Each trajectory contains 240 samples at one-second intervals, from 0 through 239 s. Each estimator gets the same observations for a given seed and regime. The primary comparison uses 1,024 particles. All 128 seeds (20000–20127) are distinct from the development sample.

## Reading the comparisons

We compute errors and interval statistics within each trajectory, then average those statistics across paths. For example, position RMSE is the mean of 128 path-level RMSEs. Each 95th percentile is computed within a path before averaging. Positions, interval widths and interval scores use metres. Velocity uses metres per second.

The [contrasts](../results/study/contrasts.csv) subtract the reference method on each matched path before averaging. Negative differences favor the first method for loss measures. Higher coverage alone need not indicate better calibration. Read it against the nominal level and check width and interval score.

Uncertainty ranges are pointwise 95% percentile intervals from 5,000 paired bootstrap replicates (seed 31000). We resample whole trajectory IDs, preserving dependence among steps. The ranges reflect simulation uncertainty under these conditions. They do not account for multiple comparisons or establish performance on real instruments.

## Accuracy across all 240 samples

| Sensor | Method | Position RMSE | Position MAE | Position p95 | Velocity RMSE |
|---|---|---:|---:|---:|---:|
| gaussian | kalman | 0.689 | 0.551 | 1.349 | 0.337 |
| gaussian | gaussian_pf | 0.691 | 0.552 | 1.354 | 0.337 |
| gaussian | student_t_pf | 0.731 | 0.583 | 1.427 | 0.346 |
| student_t | kalman | 0.670 | 0.495 | 1.297 | 0.334 |
| student_t | gaussian_pf | 0.687 | 0.507 | 1.383 | 0.336 |
| student_t | student_t_pf | 0.579 | 0.445 | 1.162 | 0.317 |
| contamination | kalman | 1.521 | 0.899 | 3.009 | 0.515 |
| contamination | gaussian_pf | 1.725 | 1.075 | 4.042 | 0.515 |
| contamination | student_t_pf | 0.774 | 0.609 | 1.501 | 0.353 |
| bias | kalman | 2.572 | 1.482 | 6.436 | 0.401 |
| bias | gaussian_pf | 2.570 | 1.485 | 6.439 | 0.402 |
| bias | student_t_pf | 2.594 | 1.512 | 6.467 | 0.402 |
| outage | kalman | 5.529 | 2.268 | 15.487 | 0.471 |
| outage | gaussian_pf | 5.562 | 2.283 | 15.583 | 0.472 |
| outage | student_t_pf | 5.560 | 2.309 | 15.569 | 0.477 |
| combined | kalman | 2.608 | 1.434 | 6.524 | 0.402 |
| combined | gaussian_pf | 2.609 | 1.442 | 6.542 | 0.403 |
| combined | student_t_pf | 2.566 | 1.380 | 6.484 | 0.383 |

## Recovery after restoration

The [complete table](../results/study/recovery_summary.csv) includes thresholds of 1, 2 and 3 m. Here the tolerance is 2 m. Confirmation requires five consecutive updates. The mean counts every unconfirmed run as 100 updates, with a separate event flag distinguishing last-step success. The median is the first update by which half the sample has confirmed.

| Fault | Method | Confirmed / 128 | Capped mean | Median |
|---|---|---:|---:|---:|
| bias | kalman | 128 | 6.359 | 6 |
| bias | gaussian_pf | 128 | 6.945 | 7 |
| bias | student_t_pf | 128 | 7.852 | 7 |
| outage | kalman | 128 | 5.125 | 5 |
| outage | gaussian_pf | 128 | 5.242 | 5 |
| outage | student_t_pf | 128 | 5.188 | 5 |
| combined | kalman | 128 | 5.945 | 6 |
| combined | gaussian_pf | 128 | 6.227 | 6 |
| combined | student_t_pf | 128 | 7.023 | 6 |

### Student t particles minus Gaussian particles

The first two rows measure contamination errors in metres. The rest give differences in mean capped recovery time in one-second updates. The second column gives the tolerance in metres for recovery.

| Scenario | Metric or tolerance | Difference | Lower | Upper |
|---|---|---:|---:|---:|
| contamination | position_rmse | -0.951 | -1.053 | -0.857 |
| contamination | position_p95 | -2.541 | -2.789 | -2.307 |
| bias | 1 | +1.195 | +0.234 | +2.172 |
| bias | 2 | +0.906 | +0.586 | +1.242 |
| bias | 3 | +0.898 | +0.758 | +1.047 |
| outage | 1 | +0.828 | +0.078 | +1.602 |
| outage | 2 | -0.055 | -0.195 | +0.070 |
| outage | 3 | -0.039 | -0.117 | +0.000 |
| combined | 1 | -0.766 | -1.430 | -0.094 |
| combined | 2 | +0.797 | +0.531 | +1.094 |
| combined | 3 | +0.891 | +0.680 | +1.117 |

## Calibration under bias

Each cell lists empirical coverage in percent, mean width in metres and mean interval score in metres. The clean control shares the same motion and noise draws. The bias adds 6 m from 100 through 139 seconds.

| Sensor | Phase | Method | 50% | 80% | 95% |
|---|---|---|---:|---:|---:|
| gaussian | before | kalman | 50.16% / 0.93 / 1.76 | 79.66% / 1.77 / 2.43 | 94.69% / 2.70 / 3.23 |
| gaussian | during | kalman | 49.84% / 0.92 / 1.75 | 79.92% / 1.75 / 2.43 | 94.63% / 2.68 / 3.22 |
| gaussian | after | kalman | 49.66% / 0.92 / 1.76 | 79.54% / 1.75 / 2.43 | 94.71% / 2.68 / 3.23 |
| gaussian | before | gaussian_pf | 49.74% / 0.93 / 1.77 | 79.47% / 1.76 / 2.45 | 94.62% / 2.69 / 3.24 |
| gaussian | during | gaussian_pf | 49.67% / 0.92 / 1.76 | 79.67% / 1.75 / 2.44 | 94.41% / 2.67 / 3.26 |
| gaussian | after | gaussian_pf | 49.48% / 0.92 / 1.76 | 79.32% / 1.75 / 2.44 | 94.59% / 2.67 / 3.24 |
| gaussian | before | student_t_pf | 40.77% / 0.79 / 1.90 | 69.04% / 1.52 / 2.71 | 89.04% / 2.40 / 3.83 |
| gaussian | during | student_t_pf | 39.26% / 0.78 / 1.89 | 69.26% / 1.50 / 2.68 | 88.46% / 2.37 / 3.75 |
| gaussian | after | student_t_pf | 40.42% / 0.78 / 1.91 | 68.91% / 1.51 / 2.71 | 88.45% / 2.38 / 3.80 |
| bias | before | kalman | 50.16% / 0.93 / 1.76 | 79.66% / 1.77 / 2.43 | 94.69% / 2.70 / 3.23 |
| bias | during | kalman | 0.00% / 0.92 / 23.11 | 0.02% / 1.75 / 53.05 | 0.02% / 2.68 / 189.30 |
| bias | after | kalman | 47.50% / 0.92 / 1.94 | 76.92% / 1.75 / 2.79 | 92.70% / 2.68 / 4.23 |
| bias | before | gaussian_pf | 49.74% / 0.93 / 1.77 | 79.47% / 1.76 / 2.45 | 94.62% / 2.69 / 3.24 |
| bias | during | gaussian_pf | 0.02% / 0.89 / 23.00 | 0.04% / 1.70 / 52.93 | 0.10% / 2.59 / 189.55 |
| bias | after | gaussian_pf | 46.49% / 0.91 / 2.02 | 75.82% / 1.73 / 3.01 | 91.22% / 2.64 / 5.31 |
| bias | before | student_t_pf | 40.77% / 0.79 / 1.90 | 69.04% / 1.52 / 2.71 | 89.04% / 2.40 / 3.83 |
| bias | during | student_t_pf | 1.48% / 0.82 / 22.64 | 2.73% / 1.59 / 52.39 | 4.16% / 2.50 / 188.47 |
| bias | after | student_t_pf | 38.22% / 0.80 / 2.34 | 65.64% / 1.55 / 3.65 | 84.82% / 2.43 / 6.91 |

During the bias, the Kalman 95% interval covered the truth at just one of 5,120 steps. It kept the same 2.68 m width as the clean control. Student t weighting helped with isolated outliers, yet its nominal 95% interval covered fewer than 5% of positions during the sustained offset. None of the estimators includes a bias state.

## Where the ranking changes

Under contamination, Student t weighting reduced both mean position RMSE and the average within-path 95th percentile of absolute error. Under clean Gaussian readings it increased mean RMSE by 0.040 m (95% paired interval 0.035 to 0.044 m).

At 2 m, Student t particles took longer to confirm recovery after bias and combined faults. The outage difference was inconclusive. Tightening the criterion to 1 m reversed the combined-fault comparison. The ordering depends on what counts as operational recovery. Every run confirmed within 100 updates, so the data provide no direct comparison of censoring risk beyond this horizon.

## Timing and reproduction

The run used Python 3.12.14, NumPy 2.3.5 and SciPy 1.17.0 on a shared Linux x86-64 computer with an Intel Xeon Platinum 8573C, a two-CPU quota and one OpenBLAS thread. Wall time covers a filter call with its posterior summaries. It excludes simulation, scoring and file writes. The fixed execution order and machine load limit precise speed comparisons.

After [installation](../README.md#reproduce-the-pilot), run `make study` to write a new copy under `build/study/`. The [experiment guide](experiment.md) defines the five input tables. The following scripts use the published tables by default and accept `--study-dir build/study` for a fresh run.

| Script in scripts/ | Outputs in results/study/ |
|---|---|
| summarize_study.py | [Phase means](../results/study/summary.csv) and [runtime and particle diagnostics](../results/study/costs.csv) |
| paired_bootstrap.py | [Paired differences](../results/study/contrasts.csv) for both method comparisons |
| budget_analysis.py | [Matched budgets](../results/study/budgets.csv) and [outage trace](../results/study/outage.csv) |

Reruns produce new timing observations. Compare numerical results separately from wall time. The budget analysis uses just the first 32 IDs at all budgets. It includes no extra independent trajectories.
