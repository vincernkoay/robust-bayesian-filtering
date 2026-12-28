"""Gaussian reference filter for scalar position observations at one-second intervals."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.special import ndtri

from .filtering import POSITION_LEVELS, SENSOR_VARIANCE, as_observations
from .simulation import F, PRIOR_COV, PRIOR_MEAN, Q

_H = np.array([1.0, 0.0])
_IDENTITY = np.eye(2)
_CRITICAL_VALUES = ndtri((1.0 + np.asarray(POSITION_LEVELS)) / 2.0)


@dataclass(frozen=True, eq=False)
class KalmanResult:
    """Filtered estimates and one-step observation diagnostics for T samples.

    mean[t] holds position (m) and velocity (m/s). covariance[t] is their
    2-by-2 posterior covariance. position_intervals has shape (T, 3, 2),
    with lower and upper bounds in metres at each level in POSITION_LEVELS.

    innovation[t] is the observed minus predicted position, or NaN if absent.
    innovation_variance[t] is the variance of a hypothetical reading before
    seeing it, so it remains defined even at prediction-only steps.
    """

    mean: NDArray[np.float64]
    covariance: NDArray[np.float64]
    position_intervals: NDArray[np.float64]
    innovation: NDArray[np.float64]
    innovation_variance: NDArray[np.float64]


def kalman_filter(observations: ArrayLike) -> KalmanResult:
    """Filter a nonempty sequence of positions under unit-variance Gaussian noise.

    Assimilate the first observation directly into the initial prior. At later
    samples predict one second forward, even when the observation is missing.
    NaN or a masked reading skips the update. No state uses future readings.
    """
    readings = as_observations(observations)
    n = readings.size
    means = np.empty((n, 2))
    covariances = np.empty((n, 2, 2))
    innovations = np.full(n, np.nan)
    variances = np.empty(n)

    mean, cov = PRIOR_MEAN, PRIOR_COV
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        for t, reading in enumerate(readings):
            if t:
                mean = F @ mean
                cov = F @ cov @ F.T + Q

            # The sensor observes only position, so H P Hᵀ is P[0, 0].
            variances[t] = cov[0, 0] + SENSOR_VARIANCE
            if not np.isnan(reading):
                innovations[t] = reading - mean[0]
                gain = cov[:, 0] / variances[t]
                mean = mean + gain * innovations[t]

                # Joseph form keeps both positive semidefinite terms explicit.
                residual_map = _IDENTITY - np.outer(gain, _H)
                cov = residual_map @ cov @ residual_map.T
                cov += SENSOR_VARIANCE * np.outer(gain, gain)

            cov = (cov + cov.T) * 0.5
            means[t] = mean
            covariances[t] = cov

        radius = np.sqrt(covariances[:, 0, 0, None]) * _CRITICAL_VALUES
        position = means[:, 0, None]
        intervals = np.stack((position - radius, position + radius), axis=-1)

    return KalmanResult(means, covariances, intervals, innovations, variances)
