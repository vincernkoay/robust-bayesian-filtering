# How many particles are enough when the sensor returns?

**The 1,024-particle budget is a reasonable choice for these paths.** At the first reading after 40 seconds of silence, the Gaussian filter with 256 particles had 0.183 m more mean absolute error than the same filter with 1,024 particles. Increasing the budget to 4,096 changed that error by just +0.002 m and tripled median runtime.

## What happens at 140 seconds?

While readings are absent, the particles spread out under the motion model. Their weights stay fixed. The first returning measurement concentrates most of the weight on a small part of that cloud. All 32 paths triggered resampling at 140 s for **both likelihoods at every budget**. None triggered it at 139 s. At 141 s the resampling rate ranged from 25% to 44%.

The table reports median effective sample size (ESS) **before resampling** at each step. Both position columns show mean absolute differences at 140 s. The Kalman reference itself had a 0.875 m mean absolute error against truth.

| Likelihood | Particles | ESS at 139 s | ESS at 140 s | ESS at 141 s | Error vs truth (m) | Gap vs Kalman (m) |
|---|---:|---:|---:|---:|---:|---:|
| Gaussian | 256 | 212.4 | 6.0 | 164.0 | 1.049 | 0.304 |
| Gaussian | 1,024 | 794.3 | 26.9 | 637.6 | 0.865 | 0.094 |
| Gaussian | 4,096 | 3,183.9 | 103.0 | 2,822.2 | 0.867 | 0.058 |
| Student t | 256 | 256.0 | 4.9 | 151.8 | 0.858 | 0.255 |
| Student t | 1,024 | 1,024.0 | 19.6 | 558.1 | 0.871 | 0.081 |
| Student t | 4,096 | 4,096.0 | 82.1 | 2,280.1 | 0.880 | 0.036 |

ESS measures how evenly the posterior weight is distributed. A high ESS during an outage can coexist with poor accuracy. At 139 s, the Gaussian filter with 1,024 particles had median ESS 794 but mean absolute error **21.23 m**.

More particles brought the Gaussian estimate closer to the exact Kalman posterior mean. For Student t, disagreement with Kalman also reflects a different likelihood. Its low ESS at 256 particles did not translate into higher mean error at 140 s. The [step-by-step results](../results/study/outage.csv) cover 135–145 s.

## Accuracy and compute cost over all 240 steps

Each cell gives **mean position RMSE in metres / median runtime in milliseconds**. RMSE is computed separately on each trajectory. Time covers one complete filter call, including interval estimation.

| Sensor | Likelihood | 256 particles | 1,024 particles | 4,096 particles |
|---|---|---:|---:|---:|
| Gaussian | Gaussian | 0.681 / 41.0 | 0.676 / 85.8 | 0.675 / 268.5 |
| Gaussian | Student t | 0.714 / 43.2 | 0.710 / 99.4 | 0.709 / 324.4 |
| Contamination | Gaussian | 1.835 / 44.8 | 1.695 / 87.8 | 1.718 / 267.5 |
| Contamination | Student t | 0.766 / 44.2 | 0.752 / 98.6 | 0.751 / 318.6 |
| Outage | Gaussian | 5.025 / 39.2 | 5.058 / 82.6 | 4.974 / 248.5 |
| Outage | Student t | 5.225 / 37.9 | 5.199 / 94.7 | 5.130 / 295.0 |

At 4,096 particles, median runtime rose to 3.01–3.26 times the 1,024-particle cost. All six paired 95% intervals for the full-run change in position RMSE included zero. Under contamination, changing the likelihood at 1,024 particles reduced average RMSE by 0.943 m. Quadrupling the Gaussian budget left the model vulnerable to outliers.

## How to read the comparison

- The [budget table](../results/study/budgets.csv) and outage table use the same 32 trajectory IDs (20000–20031) at every budget. Every delta subtracts the matching 1,024-particle result. Negative error deltas favor the alternative budget.
- At 140 s, the Gaussian absolute error difference has a 95% interval of **[+0.044, +0.370] m** at 256 and **[−0.043, +0.047] m** at 4,096. Intervals use 5,000 paired trajectory bootstrap draws with seed 31000. They are pointwise across steps and budgets. Small samples and a single particle draw per path and budget limit precision.
- Timings depend on system load. This run used a shared Linux VM with a two-CPU quota on an Intel Xeon Platinum 8573C and one OpenBLAS thread.

Run `python scripts/budget_analysis.py` to regenerate the two published tables from `results/study/`. After `make study`, use `python scripts/budget_analysis.py --study-dir build/study` to analyze the fresh copy instead.
