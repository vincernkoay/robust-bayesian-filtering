"""Accuracy, position interval quality and fixed-horizon tracking recovery."""

from collections.abc import Iterable

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .filtering import POSITION_LEVELS
from .simulation import FAULT_END, STEPS

_HORIZON = STEPS - FAULT_END
_STREAK = 5


def _finite(values: ArrayLike, name: str) -> NDArray[np.float64]:
    """Reject missing or nonnumeric scores instead of silently dropping updates."""
    raw = np.asarray(values)
    if raw.dtype.kind not in "iuf" or np.ma.is_masked(values):
        raise ValueError(f"{name} must contain real, unmasked values")
    data = raw.astype(np.float64, copy=False)
    if not np.isfinite(data).all():
        raise ValueError(f"{name} must contain only finite values")
    return data


def score(truth: ArrayLike, mean: ArrayLike, position_intervals: ArrayLike) -> dict[str, float]:
    """Score a single path or phase, including prediction-only updates.

    State arrays have shape (T, 2) in metres and metres per second. Intervals
    have shape (T, 3, 2) in ascending nominal coverage and lower/upper order.
    Coverage includes the endpoints. Widths and interval scores are in metres.
    """
    actual = _finite(truth, "truth")
    estimate = _finite(mean, "mean")
    bounds = _finite(position_intervals, "position_intervals")
    if actual.ndim != 2 or actual.shape[1] != 2 or len(actual) == 0:
        raise ValueError("truth must have shape (T, 2) with T positive")
    if estimate.shape != actual.shape:
        raise ValueError("mean must have the same shape as truth")
    if bounds.shape != (len(actual), len(POSITION_LEVELS), 2):
        raise ValueError("position_intervals must have shape (T, 3, 2)")
    lower, upper = bounds[:, :, 0], bounds[:, :, 1]
    if np.any(lower > upper):
        raise ValueError("Interval lower endpoints cannot exceed upper endpoints")

    with np.errstate(over="raise", invalid="raise"):
        errors = np.abs(estimate - actual)
        rmse = np.sqrt(np.mean(errors**2, axis=0))
        mae = errors.mean(axis=0)
        metrics = {
            "position_rmse": float(rmse[0]),
            "velocity_rmse": float(rmse[1]),
            "position_mae": float(mae[0]),
            "velocity_mae": float(mae[1]),
            "position_p95": float(np.quantile(errors[:, 0], 0.95, method="linear")),
        }

        position = actual[:, :1]
        width = upper - lower
        outside = np.maximum(lower - position, 0) + np.maximum(position - upper, 0)
        penalties = 2.0 / (1.0 - np.asarray(POSITION_LEVELS))
        interval_score = width + penalties * outside
        for i, level in enumerate(POSITION_LEVELS):
            label = round(100 * level)
            metrics[f"coverage_{label}"] = float(np.mean(outside[:, i] == 0))
            metrics[f"width_{label}"] = float(width[:, i].mean())
            metrics[f"interval_score_{label}"] = float(interval_score[:, i].mean())
    return metrics


def recovery(position_errors: ArrayLike, threshold: float = 2.0) -> tuple[int, bool]:
    """Return the one-based confirmation update and whether recovery occurred.

    Pass only the 100 signed position errors from 140 to 239 s. Confirmation
    requires five consecutive absolute errors at or below the threshold in
    metres. (100, True) and (100, False) distinguish last-step success from
    right-censoring at the common end of follow-up.
    """
    errors = _finite(position_errors, "position_errors")
    if errors.shape != (_HORIZON,):
        raise ValueError(f"Expected {_HORIZON} post-fault position errors")
    limit = _finite(threshold, "threshold")
    if limit.ndim != 0 or limit <= 0:
        raise ValueError("threshold must be a positive scalar")

    streak = 0
    for update, inside in enumerate(np.abs(errors) <= limit, start=1):
        streak = streak + 1 if inside else 0
        if streak == _STREAK:
            return update, True
    return _HORIZON, False


def summarize_recovery(
    pairs: Iterable[tuple[int, bool]],
) -> dict[str, float | int | None]:
    """Aggregate recovery outcomes with a common censoring time of 100 updates.

    The median is the first update at which at least half of all paths have
    confirmed. When fewer than half confirm, the median is unidentified.
    """
    times = []
    events = []
    for updates, confirmed in pairs:
        if not isinstance(confirmed, (bool, np.bool_)):
            raise ValueError("confirmed must be a boolean")
        if not isinstance(updates, (int, np.integer)) or not _STREAK <= updates <= _HORIZON:
            raise ValueError(f"updates must be an integer from {_STREAK} to {_HORIZON}")
        if not confirmed and updates != _HORIZON:
            raise ValueError(f"Unconfirmed paths must be censored at update {_HORIZON}")
        times.append(int(updates))
        if confirmed:
            events.append(int(updates))
    if not times:
        raise ValueError("At least one recovery pair is required")

    rank = (len(times) + 1) // 2
    return {
        "confirmation_rate": len(events) / len(times),
        "capped_mean": sum(times) / len(times),
        "median": sorted(events)[rank - 1] if len(events) >= rank else None,
    }
