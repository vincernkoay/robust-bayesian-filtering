# Benchmark protocol

[Overview](../README.md) · [Simulation](../src/robust_tracking/simulation.py) · [Sensor audit](../results/sensor_audit.csv) · [Reading list](reading.md)

The primary question is whether a heavy-tailed measurement likelihood can limit tracking error and maintain credible interval coverage without slowing recovery when the sensor returns. The protocol fixes the main comparisons before estimating filter performance. Keep exploratory changes separate.

## 1. Simulated motion

A point moves along one axis. The sensor is sampled once per second for 240 steps. Position is in metres and velocity in metres per second. The initial state is sampled from a Gaussian with mean (0, 1) and covariance diag(4, 0.25). Update from the prior with the reading at time zero. There are 239 transitions.

$$
x_t=F x_{t-1}+w_t,\qquad y_t=[1\;0]x_t+e_t,\qquad w_t\sim\mathcal N(0,Q)
$$

$$
F=\begin{bmatrix}1&1\\0&1\end{bmatrix},\qquad
Q=0.04\begin{bmatrix}1/3&1/2\\1/2&1\end{bmatrix}
$$

All methods use these same dynamics. Gaussian process noise comes from integrating continuous white acceleration. Only the measurement process changes. The benchmark has access to ground truth for scoring and hides it from the estimators.

## 2. Observation regimes

| Regime | Base position error | Change at 100 ≤ t < 140 seconds |
|---|---|---|
| Gaussian | Normal with mean 0 and standard deviation 1 m | None |
| Student t | Three degrees of freedom, scale 1/√3 m | None |
| Contamination | Independent 5% chance of replacing the Gaussian error with a draw of standard deviation 10 m | None |
| Bias | Gaussian | Add 6 m |
| Outage | Gaussian | Remove every reading |
| Combined | Student t | Add 6 m and independently remove each reading with probability 0.40 |

Gaussian and Student t errors have equal variance. The contamination mixture deliberately raises variance to 5.95 m². It tests robustness to large errors and a change in scale together. Each transient ends before the observation at 140 s. Missing values are NaN. They convey no position information.

The Gaussian and Student t cases are paired through a shared normal numerator. For independent standard normal Z and chi-squared U with three degrees of freedom, the standardized t error is Z/√U. Each simulation seed fixes the same true trajectory across all six regimes. Independent streams generate dynamics, sensor noise, scale, contamination indicators, replacement errors and missingness.

## 3. Estimators

| Method | Observation likelihood | Purpose |
|---|---|---|
| Kalman | Gaussian, variance 1 m² | Exact linear Gaussian reference |
| Bootstrap particle filter | Gaussian, variance 1 m² | Measure the cost of Monte Carlo approximation |
| Bootstrap particle filter | Student t, three degrees of freedom, scale 1/√3 m | Isolate the effect of changing the likelihood at the same particle budget |

No method receives the fault label, schedule or bias magnitude. All predict through missing readings. Use the filtering distribution after processing the current reading, with no future observations. Use the Joseph covariance update for Kalman filtering. Each particle filter starts from the common prior, propagates particles through the state transition, and normalizes in log space. Use 1,024 particles and systematic resampling when the effective sample size falls below half the population. Record means, weighted empirical quantiles and effective sample size **before** resampling. Flag numerical failures explicitly. A collapsed particle cloud can produce very narrow but inaccurate intervals after an outage.

## 4. Outcomes

Use the posterior mean for both states. Keep position and velocity errors in their own units. Score all updates, including prediction-only steps. Report the full run, then the periods 0–99, 100–139 and 140–239 s separately. Interpret the middle period as a fault only for the three transient regimes.

- **Accuracy.** Compute RMSE and mean absolute error within each trajectory and phase. Report the average across trajectories. Include the 95th percentile of absolute position error as a tail diagnostic.
- **Calibration.** Compare 50%, 80% and 95% central posterior position intervals with true positions. Report observed coverage and average width together. For nominal coverage 1 − α, compute the interval score below. Narrow intervals are rewarded when they cover the state and penalized when they miss it. Lower scores are better.
- **Recovery.** Starting at 140 s, count the number of one-second updates up to and including the first confirmation of five consecutive absolute position errors at or below 2 m. The earliest confirmation is update 5. Score only bias, outage and combined. A run that never meets the rule is right-censored after update 100. Record the event indicator separately. Report the fraction confirmed by 100 and the average of the time capped at 100, including censored cases. Report a median only when at least half recover. The threshold measures operational accuracy, even if a filter stayed accurate throughout the fault.

$$
S_{\alpha}(L,U;x)=(U-L)+\frac{2}{\alpha}\max(L-x,0)+\frac{2}{\alpha}\max(x-U,0)
$$

## 5. Reproducibility and inference

The sensor audit uses seeds 10000–10127 and the illustration uses 10000. Those paths are reserved for development. Run the main study on **128 fresh trajectories** with seeds 20000–20127, paired across filters and scenarios. Use a distinct particle random stream derived from the trajectory seed and particle budget. Match initial particles and random-number inputs between likelihoods where possible. Report particle budget, resampling rate, minimum effective sample size and runtime with hardware context.

For each regime, compare Student t particles with Gaussian particles, then compare Gaussian particles with the exact Kalman reference. Keep signed paired differences in the original units. Resample whole trajectory IDs with replacement 5,000 times using seed 31000. Use the same sampled IDs for both methods, and give the 2.5th and 97.5th percentiles of the mean differences. Never treat adjacent time steps as independent trials. These intervals describe simulation uncertainty under the chosen settings.

Check particle budgets of 256 and 4,096 on the first 32 evaluation seeds under Gaussian noise, contamination and outage. Compare those runs with the same 32 seeds at 1,024 particles. Recalculate recovery for 1 m and 3 m thresholds as secondary checks. Keep the original five-update requirement.

## 6. Scope

Synthetic data provide exact states and controlled faults. Results may differ under correlated sensor drift, unknown dynamics, informative missingness or nonlinear measurements. A heavy-tailed likelihood can downweight isolated bad readings and can also reject good readings when the prediction has drifted. A lower RMSE alone does not establish good calibration or reliable recovery.
