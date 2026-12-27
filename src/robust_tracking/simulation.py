"""Seeded trajectories for a one-dimensional constant-velocity tracking study.

Samples are one second apart. Index zero is the initial state drawn from the
prior and has its own observation. A run has 240 sampling times and 239 transitions.
"""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

STEPS = 240
FAULT_START = 100
FAULT_END = 140
SCENARIOS = ("gaussian", "student_t", "contamination", "bias", "outage", "combined")

PRIOR_MEAN = np.array([0.0, 1.0])
PRIOR_COV = np.diag([4.0, 0.25])
F = np.array([[1.0, 1.0], [0.0, 1.0]])
# Continuous white acceleration with spectral density 0.04 at a one-second step.
Q = 0.04 * np.array([[1.0 / 3.0, 0.5], [0.5, 1.0]])

for _matrix in (PRIOR_MEAN, PRIOR_COV, F, Q):
    _matrix.setflags(write=False)


@dataclass(frozen=True, eq=False)
class Trajectory:
    """Ground truth and its aligned scalar position measurements.

    truth[t] contains position in metres and velocity in metres per second.
    observations[t] contains measured position in metres or NaN if unavailable.
    Shapes are (240, 2) and (240,), respectively.
    """

    truth: NDArray[np.float64]
    observations: NDArray[np.float64]


def _trajectory(rng: np.random.Generator) -> NDArray[np.float64]:
    """Draw x[0] from the prior, then apply x[t] = F x[t-1] + w[t]."""
    truth = np.empty((STEPS, 2))
    truth[0] = PRIOR_MEAN + np.linalg.cholesky(PRIOR_COV) @ rng.standard_normal(2)
    noise = rng.standard_normal((STEPS - 1, 2)) @ np.linalg.cholesky(Q).T
    for t, innovation in enumerate(noise, start=1):
        truth[t] = F @ truth[t - 1] + innovation
    return truth


def simulate(scenario: str, seed: int) -> Trajectory:
    """Draw one paired run for a named measurement scenario and nonnegative seed.

    * gaussian adds independent N(0, 1) noise at every sample.
    * student_t adds independent Student t noise with three degrees of
      freedom, scaled by 1/sqrt(3) for unit variance across the full run.
    * contamination independently replaces each Gaussian error with a
      fresh N(0, 100) draw with probability 0.05 throughout the run.
    * bias adds 6 m to Gaussian observations on [100, 140).
    * outage removes all Gaussian observations on [100, 140).
    * combined uses Student t errors throughout. On [100, 140) it adds
      6 m and independently drops each measurement with probability 0.40.

    Reusing a seed pairs all scenarios on the same truth and Gaussian draws.
    Independent streams supply the t scale, contamination mask, replacement
    errors and dropout mask. No global random state is read or modified.
    """
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario {scenario!r}. Choose from {SCENARIOS}.")
    if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a nonnegative integer")

    streams = np.random.SeedSequence(seed).spawn(6)
    dynamics, sensor, scale, mask, outliers, dropout = map(np.random.default_rng, streams)
    truth = _trajectory(dynamics)
    error = sensor.standard_normal(STEPS)
    if scenario in ("student_t", "combined"):
        # If U ~ chi-square(3), then Z / sqrt(U) = t(3) / sqrt(3).
        error /= np.sqrt(scale.chisquare(df=3, size=STEPS))
    elif scenario == "contamination":
        replace = mask.random(STEPS) < 0.05
        error[replace] = outliers.normal(0.0, 10.0, size=replace.sum())

    observations = truth[:, 0] + error
    window = slice(FAULT_START, FAULT_END)
    if scenario in ("bias", "combined"):
        observations[window] += 6.0
    if scenario == "outage":
        observations[window] = np.nan
    elif scenario == "combined":
        missing = dropout.random(FAULT_END - FAULT_START) < 0.40
        observations[window] = np.where(missing, np.nan, observations[window])

    return Trajectory(truth, observations)
