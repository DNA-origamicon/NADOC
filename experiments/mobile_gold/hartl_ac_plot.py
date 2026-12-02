"""Published AC comparison targets, with optional explicitly qualified MD results.

Without --simulation the figure is a reference-data chart, never a simulated
validation result. Input numbers are transcribed from Hartl SI Table S1.
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REFERENCE = Path(__file__).with_name("hartl_ac_reference.json")


def plot(destination, simulation=None):
    reference = json.loads(REFERENCE.read_text())
    simulated = json.loads(Path(simulation).read_text()) if simulation else None
    if simulated and (
        simulated.get("system") != "hartl_ac" or not simulated.get("topology_verified")
    ):
        raise ValueError("AC comparison requires verified Hartl topology")
    fig, (ax, delta) = plt.subplots(
        1,
        2,
        figsize=(11, 5),
        layout="constrained",
        gridspec_kw={"width_ratios": [1.6, 1]},
    )
    methods = [
        ("extended_saxs", "SAXS extended model", "o", "#0072B2"),
        ("simple_saxs", "SAXS simple model", "s", "#56B4E9"),
        ("gift", "GIFT PDDF peak", "^", "#009E73"),
        ("gnom", "GNOM PDDF peak", "v", "#E69F00"),
        ("tem", "Deposited TEM", "D", "#777777"),
    ]
    for j, (method, label, marker, color) in enumerate(methods):
        rows = [reference["variants"][v]["distances"][method] for v in ("T19", "T8")]
        ax.errorbar(
            np.arange(2) + (j - 2) * 0.085,
            [r["value"] for r in rows],
            yerr=[r.get("reported_error", 0) for r in rows],
            fmt=marker,
            color=color,
            capsize=3,
            label=label,
        )
        # No inferred error on a difference without published covariance/error definition.
        delta.plot(rows[0]["value"] - rows[1]["value"], 4 - j, marker, color=color)
    if simulated:
        for x, variant in enumerate(("T19", "T8")):
            r = simulated["variants"][variant]
            ax.errorbar(
                x + 0.29,
                r["mean_nm"],
                yerr=r["ci95_half_width_nm"],
                fmt="*",
                color="#CC79A7",
                markersize=12,
                label="oxDNA pilot, 95% CI" if x == 0 else None,
            )
        subtitle = (
            "Published measurements and oxDNA pilot; inspect health and sampling report"
        )
    else:
        subtitle = (
            "Published reference data only — AC oxDNA results pending verified topology"
        )
    ax.set(
        xticks=[0, 1],
        xticklabels=["A15 / C6–T19", "A9 / C6–T8"],
        ylabel="Gold center-to-center distance (nm)",
        ylim=(17.5, 29.5),
    )
    ax.legend(fontsize=8, loc="lower left")
    delta.set(
        yticks=range(5),
        yticklabels=[m[1] for m in methods[::-1]],
        xlabel="T19 − T8 distance (nm)",
        xlim=(3.8, 6.4),
        ylim=(-0.6, 4.6),
    )
    for a in (ax, delta):
        a.grid(alpha=0.2)
    fig.suptitle("Hartl 2018 AC gold–origami benchmark\n" + subtitle, fontsize=12)
    fig.supxlabel(
        "Source: Supporting Table S1. Bars: reported errors; SAXS fit errors are not population widths.\n"
        "PDDF peaks are not center-distance histograms. TEM is a separate deposited-sample measurement.",
        fontsize=8,
    )
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destination)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("destination", type=Path)
    p.add_argument("--simulation", type=Path)
    args = p.parse_args()
    plot(args.destination, args.simulation)
