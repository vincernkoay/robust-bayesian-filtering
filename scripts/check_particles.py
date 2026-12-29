"""Measure Monte Carlo disagreement with the Kalman reference on development data."""

import numpy as np

from robust_tracking.kalman import kalman_filter
from robust_tracking.particle import particle_filter
from robust_tracking.simulation import simulate


def check(scenario: str, count: int) -> tuple[float, float]:
    """Return mean per-path RMS differences in position and velocity."""
    errors = []
    for seed in range(10_000, 10_008):
        y = simulate(scenario, seed).observations
        exact = kalman_filter(y)
        sample = particle_filter(y, likelihood="gaussian", seed=seed, n_particles=count)
        errors.append(np.sqrt(np.mean((sample.mean - exact.mean) ** 2, axis=0)))
    position, velocity = np.mean(errors, axis=0)
    return position, velocity


if __name__ == "__main__":
    print("scenario,particles,position_m,velocity_m_per_s")
    for name in ("gaussian", "outage"):
        for budget in (256, 1024, 4096):
            position, velocity = check(name, budget)
            print(f"{name},{budget},{position:.5f},{velocity:.5f}")
