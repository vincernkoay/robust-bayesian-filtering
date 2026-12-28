# Gaussian reference filter

[Protocol](protocol.md) · [Implementation](../src/robust_tracking/kalman.py) · [Independent checks](../tests/test_kalman_reference.py)

The filter estimates position and velocity from one position reading per second. It receives no ground truth or fault labels. Under the specified Gaussian dynamics, prior and observation noise it gives the exact filtering posterior. Under other sensor conditions its uncertainty still reflects the assumed Gaussian model.

## Reproduce the outage check

After [installing the package](../README.md#reproduce-the-pilot), run the following example. The first simulation seed is reserved for development.

```python
from robust_tracking.kalman import kalman_filter
from robust_tracking.simulation import simulate

run = simulate("outage", seed=10_000)
estimate = kalman_filter(run.observations)
for t in (99, 139, 140):
    lower, upper = estimate.position_intervals[t, 2]
    print(t, round(upper - lower, 2))
```

| Time | Readings available | Posterior position SD | Full 95% interval width |
|---:|---|---:|---:|
| 99 s | Last reading before the outage | 0.685 m | 2.68 m |
| 139 s | 40 missed readings | 32.237 m | 126.37 m |
| 140 s | First reading after the outage | 1.000 m | 3.92 m |

The intervals describe the latent position. An interval for the next sensor reading would also need to account for motion and observation noise. A narrow interval after the first reading returns does not by itself satisfy the [five-update recovery rule](protocol.md#4-outcomes).

## Timing and update

At time zero, update the prior directly. At every subsequent step, predict using the transition matrix and process covariance from the [motion model](protocol.md#1-simulated-motion).

$$
m^- = Fm, \qquad P^- = FPF^\top + Q.
$$

Write $H = [1\;0]$ and $R=1$ m². If a reading is missing, keep the predicted mean and covariance. For an available reading $y$, compute the innovation, its variance and the gain.

$$
v = y-Hm^-, \qquad S = HP^-H^\top + R, \qquad K=P^-H^\top/S.
$$

Update the state and use the Joseph form for the covariance. The two terms keep the contributions of the prediction and the measurement explicit and avoid subtracting nearly equal covariance matrices.

$$
m=m^-+Kv, \qquad A=I-KH, \qquad P=AP^-A^\top + KRK^\top.
$$

The implementation averages the covariance with its transpose to remove roundoff asymmetry. The covariance update depends on which readings are available and the assumed model. It never uses the magnitude of the innovation. This explains why a sustained bias can move the estimated position without widening its interval.

## Output conventions

For a sequence of length T, each row uses observations only through the corresponding timestamp. Supply NaN or masked entries for gaps. Removing an entry would shorten elapsed time.

| Field | Shape | Meaning |
|---|---|---|
| `mean` | T × 2 | Filtered position in metres and velocity in metres per second |
| `covariance` | T × 2 × 2 | Joint state covariance in the same coordinate order |
| `position_intervals` | T × 3 × 2 | Lower and upper bounds for central 50%, 80% and 95% position intervals |
| `innovation` | T | Reading minus predicted position, NaN for missing readings |
| `innovation_variance` | T | Predicted reading variance, defined even when the observation is missing |

## Verification

The [reference tests](../tests/test_kalman_reference.py) construct the joint Gaussian distribution of latent states and available observations. They condition on each prefix separately to avoid using future readings. During the outage they also integrate the continuous acceleration model over each elapsed horizon and check the update at 140 s.

The [behavioral tests](../tests/test_kalman.py) check initial timing, missing readings, interval tails, covariance symmetry and positivity, response to bias, input validation and the absence of lookahead. Run both sets with `python -m unittest discover -s tests -p 'test_kalman*.py' -v`.
