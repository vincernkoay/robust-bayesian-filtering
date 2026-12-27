"""Render one preselected run of every sensor model, before filtering."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from robust_tracking.simulation import FAULT_END, FAULT_START, SCENARIOS, simulate

SEED = 10_000
FIGURES = Path(__file__).resolve().parents[1] / "figures"
INK = "#132E43"
SLATE = "#435E70"
TEAL = "#007978"
RUST = "#BE3D19"
BAND = "#FFDFB7"
GRID = "#DDE7EB"

LABELS = {
    "gaussian": ("Gaussian", "1 m standard deviation"),
    "student_t": ("Heavy tails", "Student t, 3 df, 1 m SD"),
    "contamination": ("Outliers", "5% with a 10 m noise SD"),
    "bias": ("Bias", "+6 m during the fault"),
    "outage": ("Outage", "No readings during the fault"),
    "combined": ("Combined", "Heavy tails, bias and gaps"),
}


def plot_scenarios() -> plt.Figure:
    """Plot observed minus true position. Keep gaps and isolated points visible."""
    fig, axes = plt.subplots(len(SCENARIOS), 1, figsize=(12.8, 9), sharex=True)
    fig.subplots_adjust(left=0.278, right=0.958, top=0.825, bottom=0.092, hspace=0.16)
    fig.text(
        0.035, 0.923, "One trajectory, six sensor conditions", weight="bold", size=23, color=INK
    )
    fig.text(
        0.036, 0.872, "Position error (m) = observed − true position", size=12, color=SLATE
    )
    fig.legend(
        handles=[
            Patch(color=BAND, label=f"Fault interval [{FAULT_START}, {FAULT_END}) s"),
            Line2D(
                [], [], marker="|", color=RUST, ms=11, mew=2, ls="", label="Missing reading"
            ),
        ],
        loc="center right",
        bbox_to_anchor=(0.967, 0.878),
        ncol=2,
        frameon=False,
        handlelength=1.2,
        columnspacing=1.5,
        labelcolor=SLATE,
        fontsize=11,
    )

    for scenario, ax in zip(SCENARIOS, axes, strict=True):
        run = simulate(scenario, SEED)
        error = run.observations - run.truth[:, 0]
        time = np.arange(len(error))
        name, detail = LABELS[scenario]
        mid = (ax.get_position().y0 + ax.get_position().y1) / 2
        fig.text(0.035, mid + 0.012, name, color=INK, weight="bold", size=14, va="center")
        fig.text(0.035, mid - 0.017, detail, color=SLATE, size=10.5, va="center")

        if scenario in ("bias", "outage", "combined"):
            ax.axvspan(FAULT_START, FAULT_END, color=BAND, lw=0, zorder=-2)
        ax.axhline(0, color="#9FBAC7", lw=0.8)
        ax.plot(time, error, lw=1.25, color=TEAL, marker=".", ms=2.8)
        if scenario == "contamination":
            for i in (np.nanargmin(error), np.nanargmax(error)):
                ax.annotate(
                    f"{error[i]:+.1f} m",
                    (i, error[i]),
                    xytext=(7, 0),
                    textcoords="offset points",
                    va="center",
                    color=INK,
                    size=10,
                )
        missing = time[np.isnan(error)]
        # A rug on the bottom edge reports missingness without imputing any value.
        ax.plot(
            missing,
            np.full(missing.shape, 0.08),
            transform=ax.get_xaxis_transform(),
            ls="",
            marker="|",
            color=RUST,
            ms=9,
            mew=1.6,
        )
        if missing.size:
            ax.text(
                (FAULT_START + FAULT_END) / 2,
                -3.2,
                f"{missing.size} missing",
                color=INK,
                va="center",
                ha="center",
                fontsize=10,
            )
        tick = 20 if scenario == "contamination" else 8
        ax.set(
            xlim=(-0.5, 240),
            ylim=(-1.25 * tick, 1.25 * tick),
            yticks=(-tick, 0, tick),
            xticks=np.arange(0, 241, 40),
        )
        ax.grid(axis="x", color=GRID, lw=0.7)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, labelsize=10, colors=SLATE, pad=6)
    axes[-1].set_xlabel("Elapsed time (s)", fontsize=11, color=SLATE, labelpad=8)
    fig.text(0.035, 0.027, f"Simulation seed {SEED:,}", size=10, color=SLATE)
    fig.text(0.958, 0.027, "Wider scale for outliers", ha="right", size=10, color=SLATE)
    return fig


def main() -> None:
    FIGURES.mkdir(exist_ok=True)
    with plt.rc_context({"pdf.fonttype": 42}):
        fig = plot_scenarios()
        fig.savefig(FIGURES / "sensor-errors.png", dpi=180)
        fig.savefig(FIGURES / "sensor-errors.pdf", metadata={"CreationDate": None})
        plt.close(fig)


if __name__ == "__main__":
    main()
