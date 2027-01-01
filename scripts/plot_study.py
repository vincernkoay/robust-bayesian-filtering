"""Render the four paper exhibits from the aggregated evaluation tables."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[1]
SIZE = (7, 3.3)
INK, TEAL, RUST = "#132E43", "#007978", "#BE3D19"
SLATE, GRID, SHADE = "#486175", "#D6E2E7", "#EFF4F6"
SENSORS = {
    "gaussian": "Gaussian",
    "student_t": "Student t",
    "contamination": "Contamination",
    "bias": "Bias",
    "outage": "Outage",
    "combined": "Combined",
}
METHODS = {"kalman": "Kalman", "gaussian_pf": "Gaussian PF", "student_t_pf": "Student t PF"}
STYLE = {
    "font.size": 9,
    "pdf.fonttype": 42,
    "axes.spines.top": False,
    "axes.spines.bottom": False,
    "axes.spines.left": False,
    "axes.spines.right": False,
    "axes.axisbelow": True,
    "text.color": INK,
    "axes.labelcolor": INK,
    "xtick.color": SLATE,
    "ytick.color": SLATE,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "grid.linewidth": 0.6,
    "grid.color": GRID,
    "legend.frameon": False,
}


def read(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def pf_contrasts(rows, metric):
    """Index paired contrasts by sensor and recovery threshold, if applicable."""
    return {
        (r["scenario"], r["threshold"]): tuple(float(r[k]) for k in ("delta", "low", "high"))
        for r in rows
        if r["method"] == "student_t_pf"
        and r["reference"] == "gaussian_pf"
        and r["metric"] == metric
        and r["phase"] == ("after" if r["threshold"] else "full")
    }


def signed(value, digits=3):
    return f"{value:+.{digits}f}".replace("-", "−")


def interval_color(low, high):
    """Use ink when the paired interval contains zero."""
    return TEAL if high < 0 else RUST if low > 0 else INK


def accuracy(rows):
    data = pf_contrasts(rows, "position_rmse")
    fig = plt.figure(figsize=SIZE)
    ax = fig.add_axes([0.218, 0.186, 0.435, 0.68])
    ax.set(xlim=(-1.11, 0.18), ylim=(5.5, -0.5), yticks=[], xticks=np.arange(-1, 0.01, 0.25))
    ax.grid(axis="x")
    ax.axvline(0, lw=1, color=SLATE)
    for x, text, ha in [
        (0.01, "Sensor", "left"),
        (0.435, "Position RMSE difference (m)", "center"),
        (0.718, "Mean", "center"),
        (0.893, "95% interval", "center"),
    ]:
        fig.text(x, 0.92, text, ha=ha, va="center", weight="bold")
    for y, (key, label) in enumerate(SENSORS.items()):
        delta, low, high = data[key, ""]
        color = interval_color(low, high)
        ax.hlines(y, low, high, color=color, lw=1.7)
        ax.plot([low, high], [y, y], "|", color=color, ms=7, mew=1.1)
        ax.plot(delta, y, "o", color=color, ms=6, mec="white", mew=0.6)
        center = fig.transFigure.inverted().transform(ax.transData.transform((0, y)))[1]
        fig.text(0.01, center, label, va="center")
        fig.text(
            0.718, center, signed(delta), ha="center", va="center", color=color, weight="bold"
        )
        fig.text(
            0.893,
            center,
            f"[{signed(low)}, {signed(high)}]",
            ha="center",
            va="center",
            family="DejaVu Sans Mono",
            size=8.4,
        )
    fig.text(0.435, 0.025, "Student t PF minus Gaussian PF", ha="center", color=SLATE)
    return fig


def calibration(rows):
    data = {(r["scenario"], r["method"]): r for r in rows if r["phase"] == "during"}
    fig, axes = plt.subplots(1, 3, figsize=SIZE)
    fig.subplots_adjust(left=0.18, right=0.985, top=0.755, bottom=0.025, wspace=0.17)
    columns = (
        ("coverage_95", "Coverage at 95%", 1.0),
        ("width_95", "95% width (m)", 3.0),
        ("interval_score_95", "95% interval score (m)", 200.0),
    )
    for ax, (metric, label, limit) in zip(axes, columns, strict=True):
        ax.set(xlim=(0, 1.57), ylim=(2.5, -0.5), xticks=[], yticks=[])
        ax.set_title(label, size=9, weight="bold", loc="left", color=INK)
        for i, method in enumerate(METHODS):
            if ax is axes[0]:
                ax.text(-0.08, i, METHODS[method], va="center", ha="right")
            for scenario, shift, color in (("gaussian", -0.17, TEAL), ("bias", 0.17, RUST)):
                value = float(data[scenario, method][metric])
                y = i + shift
                ax.barh(y, 1, height=0.25, color=SHADE)
                ax.barh(y, value / limit, height=0.25, color=color)
                number = f"{value:.2%}" if metric == "coverage_95" else f"{value:.2f}"
                ax.text(1.57, y, number, ha="right", va="center", size=8.6, color=color)
    fig.legend(
        handles=[
            Patch(color=TEAL, label="Clean Gaussian sensor"),
            Patch(color=RUST, label="Same sensor with +6 m bias"),
        ],
        loc="upper center",
        ncol=2,
        handlelength=1.3,
        borderaxespad=0.25,
    )
    return fig


def recovery(rows):
    data = pf_contrasts(rows, "capped_mean")
    fig, axes = plt.subplots(1, 3, figsize=SIZE, sharey=True)
    fig.subplots_adjust(left=0.095, right=0.986, top=0.85, bottom=0.19, wspace=0.095)
    for ax, key in zip(axes, ("bias", "outage", "combined"), strict=True):
        ax.set_title(SENSORS[key], color=INK, weight="bold", size=10, pad=9)
        ax.set(
            ylim=(-1.68, 2.54),
            yticks=[-1, 0, 1, 2],
            xlim=(0.5, 3.5),
            xticks=[1, 2, 3],
            xticklabels=["1 m", "2 m", "3 m"],
        )
        ax.axvspan(1.57, 2.43, color=SHADE, lw=0, zorder=-1)
        ax.grid(axis="y")
        ax.axhline(0, color=SLATE, lw=0.9)
        for threshold in (1, 2, 3):
            delta, low, high = data[key, str(threshold)]
            color = interval_color(low, high)
            ax.vlines(threshold, low, high, color=color, lw=1.5)
            ax.plot([threshold] * 2, [low, high], "_", color=color, ms=7, mew=1.25)
            ax.plot(threshold, delta, "o", color=color, ms=6, mec="white", mew=0.6)
            ax.text(
                threshold,
                high + 0.13,
                signed(delta, 2),
                va="bottom",
                ha="center",
                color=color,
                weight="bold",
                size=8.5,
            )
    axes[0].set_ylabel("Difference in mean updates", labelpad=6)
    fig.text(0.54, 0.035, "Position tolerance for five consecutive updates", ha="center")
    return fig


def depletion(rows):
    data = {(r["method"], int(r["t"])): r for r in rows if int(r["n_particles"]) == 1024}
    time = np.arange(135, 146)
    fig, axes = plt.subplots(1, 2, figsize=SIZE)
    fig.subplots_adjust(left=0.088, right=0.98, top=0.755, bottom=0.19, wspace=0.22)
    columns = (
        ("median_ess", "Median effective sample size", [0, 256, 512, 768, 1024], 1060),
        ("position_mae", "Mean absolute position error (m)", [0, 5, 10, 15, 20], 23),
    )
    for ax, (metric, label, ticks, maximum) in zip(axes, columns, strict=True):
        ax.set_title(label, loc="left", color=INK, weight="bold", size=9, pad=9)
        ax.set(
            xlim=(134.76, 145.24),
            xticks=[135, 137, 140, 143, 145],
            ylim=(-0.04 * maximum, maximum),
            yticks=ticks,
        )
        ax.axvspan(134.76, 139.5, color=SHADE, lw=0, zorder=-1)
        ax.grid(axis="y")
        ax.axvline(140, color=SLATE, lw=0.9, ls=(0, (3, 3)))
        for method, color, mark in (("gaussian_pf", TEAL, "o"), ("student_t_pf", RUST, "s")):
            y = [float(data[method, t][metric]) for t in time]
            # The two errors almost coincide after restoration. A larger hollow
            # circle remains visible around a smaller filled square.
            circle = method == "gaussian_pf"
            ax.plot(
                time,
                y,
                marker=mark,
                lw=1.5,
                color=color,
                ms=5.4 if circle else 3.5,
                mfc="white" if circle else color,
                mec=color if circle else "white",
                mew=1.1 if circle else 0.4,
                label=METHODS[method],
            )
    lines, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        lines + [Patch(color=SHADE)],
        labels + ["Sensor outage"],
        ncol=3,
        loc="upper center",
        borderaxespad=0.3,
    )
    fig.text(0.53, 0.035, "Elapsed time (s)", ha="center")
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-dir", type=Path, default=ROOT / "results/study")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "figures")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    contrasts = read(args.study_dir / "contrasts.csv")
    with plt.rc_context(STYLE):
        for build, rows in [
            (accuracy, contrasts),
            (calibration, read(args.study_dir / "summary.csv")),
            (recovery, contrasts),
            (depletion, read(args.study_dir / "outage.csv")),
        ]:
            fig = build(rows)
            path = args.output_dir / build.__name__
            fig.savefig(path.with_suffix(".pdf"), metadata={"CreationDate": None})
            fig.savefig(path.with_suffix(".png"), dpi=240)
            plt.close(fig)


if __name__ == "__main__":
    main()
