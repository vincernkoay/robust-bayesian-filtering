# Bootstrap particle filters

[Implementation](../src/robust_tracking/particle.py) · [Kalman reference](kalman.md) · [Protocol](protocol.md)

## How close is the approximation?

With Gaussian position noise and the specified motion model, the Kalman filter gives the exact conditional mean. The Gaussian particle filter approximates the same quantity. The table measures the difference between their estimates, **not** the error against the simulated target.

| Sensor | Particles | Position difference (m) | Velocity difference (m/s) |
|---|---:|---:|---:|
| Gaussian | 256 | 0.10151 | 0.04261 |
| Gaussian | 1,024 | 0.04703 | 0.02217 |
| Gaussian | 4,096 | 0.02239 | 0.01014 |
| 40-second outage | 256 | 0.58950 | 0.06914 |
| 40-second outage | 1,024 | 0.19740 | 0.03075 |
| 40-second outage | 4,096 | 0.10997 | 0.01371 |

Run `python scripts/check_particles.py` from the repository root after installation. The script computes the root mean square difference over 240 steps for each pilot trajectory, then averages over seeds 10000–10007. More particles reduced disagreement in both pilot conditions. The outage lets the population spread out. Once readings resume, only a few particles may be near the observed position.

## Observation models

The bootstrap proposal draws the initial particles from the state prior and propagates them with the simulator's transition law from the second sample onward. Write $r$ for the observed minus predicted position of one particle in metres. The two log likelihoods, up to constants shared across particles, are

$$
\ell_G(r)=-r^2/2,\qquad \ell_t(r)=-2\log(1+r^2).
$$

The Student t model uses three degrees of freedom and scale $1/\sqrt{3}$ m, giving the same variance of 1 m² as the Gaussian. It has a sharper peak and heavier tails. A reading far from the whole cloud therefore has less influence on relative weights. This can help with isolated outliers and can slow reacquisition after an outage.

## One filtering step

1. Propagate the state unless this is the first sample. Keep the previous log weights. Skip the likelihood contribution if the observation is missing.
2. For an available reading, add the log likelihood, subtract the largest log weight, exponentiate and normalize. The Gaussian implementation subtracts a common reference log density before weighting. The Student t calculation uses a hypotenuse to avoid overflow from squaring large residuals.
3. Record weighted state means and 50%, 80% and 95% central position intervals. Each endpoint is the smallest position at which the weighted empirical cumulative distribution reaches the target probability.
4. Compute effective sample size $1/\sum_i w_i^2$ for normalized weights. If it falls strictly below half the population, resample from the cumulative weights at $N$ evenly spaced points with a single random offset. Reset weights to uniform for the next step.

All reported statistics describe the population **before resampling**. A high effective sample size only indicates balanced weights. Repeated copies of a single ancestor may have equal weights and little diversity.

## Reproducibility and checks

The trajectory seed and particle budget select separate random streams for initialization, motion and resampling. Offsets are drawn for every time step, including those that skip resampling. Both likelihoods therefore use matched random inputs even if their resampling decisions diverge.

The [reference tests](../tests/test_particle_reference.py) compare Gaussian filtering through missing readings with Kalman and verify the Student t first update by numerical integration. The [behavioral checks](../tests/test_particle.py) cover both likelihoods, weighted quantiles, resampling, extreme observations, missing data and temporal ordering.
