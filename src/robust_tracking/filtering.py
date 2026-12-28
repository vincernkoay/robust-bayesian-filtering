"""Observation and interval conventions shared by the tracking estimators."""

import numpy as np
from numpy.typing import ArrayLike, NDArray

POSITION_LEVELS = (0.50, 0.80, 0.95)
SENSOR_VARIANCE = 1.0  # m²


def as_observations(values: ArrayLike) -> NDArray[np.float64]:
    """Validate scalar readings in time order, retaining NaN for missed samples."""
    raw = np.asarray(values)
    if raw.ndim != 1 or raw.size == 0:
        raise ValueError("Expected a nonempty one-dimensional observation sequence")
    if raw.dtype.kind not in "iuf":
        raise ValueError("Observations must be real numbers or NaN")
    if np.ma.isMaskedArray(values):
        # np.asarray alone would expose the hidden values as real measurements.
        readings = values.astype(np.float64).filled(np.nan)
    else:
        readings = np.asarray(raw, dtype=np.float64)
    if np.isinf(readings).any():
        raise ValueError("Infinite observations are invalid. Use NaN for missing readings")
    return readings
