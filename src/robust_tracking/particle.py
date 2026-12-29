"""Bootstrap state estimation with Gaussian or unit-variance Student t sensor noise."""

from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .filtering import POSITION_LEVELS, SENSOR_VARIANCE, as_observations
from .simulation import F, PRIOR_COV, PRIOR_MEAN, Q

Likelihood = Literal["gaussian", "student_t"]
_TAILS = (1 - np.asarray(POSITION_LEVELS)) / 2
_PROBS = np.column_stack((_TAILS, 1 - _TAILS))
_INITIAL_ROOT = np.linalg.cholesky(PRIOR_COV)
_PROCESS_ROOT = np.linalg.cholesky(Q)


@dataclass(frozen=True, eq=False)
class ParticleResult:
    """Pre-resampling posterior summaries and the decision at each time step.

    mean is (T, 2) in position and velocity order. position_intervals is
    (T, 3, 2) with lower and upper bounds for each level in POSITION_LEVELS.
    ess and resampled are length T. A true flag indicates a population reset
    by systematic resampling immediately after recording the estimates.
    """

    mean: NDArray[np.float64]
    position_intervals: NDArray[np.float64]
    ess: NDArray[np.float64]
    resampled: NDArray[np.bool_]


def _log_likelihood(reading, positions, likelihood):
    """Log densities up to a particle-independent additive constant."""
    if likelihood == "gaussian":
        # Subtract the log density of the closest particle before squaring
        # could erase differences in the presence of an extreme observation.
        anchor = np.clip(reading, positions.min(), positions.max())
        delta = positions - anchor
        return delta * ((reading - anchor) - 0.5 * delta) / SENSOR_VARIANCE

    # t(3) with scale sqrt(R/3) has log kernel -2 log(1 + error²/R).
    # hypot avoids squaring a potentially enormous measurement error.
    return -4 * np.log(np.hypot(1.0, (reading - positions) / np.sqrt(SENSOR_VARIANCE)))


def _intervals(positions, weights):
    """Invert the weighted empirical CDF at the six central tail probabilities."""
    order = np.argsort(positions)
    cdf = np.cumsum(weights[order])
    indices = np.searchsorted(cdf, _PROBS * cdf[-1], side="left")
    return positions[order[indices]]


def _systematic(weights, offset):
    """Return ancestor indices given one uniform draw in [0, 1)."""
    n = weights.size
    cdf = np.cumsum(weights)
    cdf /= cdf[-1]
    points = (np.arange(n) + offset) / n
    # Rounding can push the last point to one. Skip zero-mass CDF plateaus.
    points[-1] = min(points[-1], np.nextafter(1.0, 0.0))
    return np.searchsorted(cdf, points, side="right")


def particle_filter(
    observations: ArrayLike,
    *,
    likelihood: Likelihood = "gaussian",
    seed: int,
    n_particles: int = 1024,
) -> ParticleResult:
    """Filter scalar positions using the state transition as the proposal.

    Use the same trajectory seed and budget for paired likelihood comparisons.
    NaN and masked observations cause prediction only. Weights accumulate until
    effective sample size drops strictly below half the particle count.
    """
    readings = as_observations(observations)
    if likelihood not in ("gaussian", "student_t"):
        raise ValueError("likelihood must be 'gaussian' or 'student_t'")
    for name, value, minimum in (("seed", seed, 0), ("n_particles", n_particles, 2)):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, np.integer))
            or value < minimum
        ):
            raise ValueError(f"{name} must be an integer >= {minimum}")

    n = int(n_particles)
    # Namespace separate from the simulator. Draw offsets even at steps that
    # skip resampling, so different decisions cannot shift the paired streams.
    streams = np.random.SeedSequence([int(seed), n, 731]).spawn(3)
    initial, motion, resampling = map(np.random.default_rng, streams)
    particles = PRIOR_MEAN + initial.standard_normal((n, 2)) @ _INITIAL_ROOT.T
    offsets = resampling.random(readings.size)
    log_weights = np.zeros(n)
    weights = np.full(n, 1.0 / n)

    means = np.empty((readings.size, 2))
    intervals = np.empty((readings.size, len(POSITION_LEVELS), 2))
    ess = np.empty(readings.size)
    resampled = np.zeros(readings.size, dtype=bool)

    with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
        for t, reading in enumerate(readings):
            if t:
                noise = motion.standard_normal((n, 2)) @ _PROCESS_ROOT.T
                particles = particles @ F.T + noise

            if not np.isnan(reading):
                log_weights += _log_likelihood(reading, particles[:, 0], likelihood)
                log_weights -= log_weights.max()
                weights = np.exp(log_weights)
                weights /= weights.sum()

            means[t] = weights @ particles
            intervals[t] = _intervals(particles[:, 0], weights)
            ess[t] = np.clip(1.0 / (weights @ weights), 1.0, n)
            if ess[t] < n / 2:
                particles = particles[_systematic(weights, offsets[t])]
                log_weights.fill(0.0)
                weights.fill(1.0 / n)
                resampled[t] = True

    return ParticleResult(means, intervals, ess, resampled)
