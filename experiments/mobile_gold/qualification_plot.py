"""Standalone scientific figure from the retained equilibrium statistics."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def plot(source, destination, *, system_label="Mobile gold + one-nucleotide graft"):
    result = json.loads(Path(source).read_text())
    fig, axes = plt.subplots(2, 2, figsize=(10, 7), constrained_layout=True)
    labels = {
        "r": "Graft–backbone distance (nm)",
        "c": "Graft vector · outward normal (cosine)",
        "v": "Backbone offset · core-to-backbone vector (cosine)",
    }
    colors = {"0.002": "#0072B2", "0.001": "#D55E00"}
    for ax, key in zip(axes.flat, ("r", "c", "v")):
        ref = result["reference"][key]
        scale = 0.8518 if key == "r" else 1
        ax.plot(
            np.array(ref["cdf_grid"]) * scale,
            ref["cdf"],
            "k--",
            label="Boltzmann reference",
            linewidth=1.5,
        )
        for dt, color in colors.items():
            row = result["cdf"][dt][key]
            x, y, ci = (
                np.array(row["grid"]) * scale,
                np.array(row["mean"]),
                np.array(row["simultaneous_ci_half_width"]),
            )
            ax.plot(x, y, color=color, label=f"MD dt={dt}")
            ax.fill_between(
                x, np.clip(y - ci, 0, 1), np.clip(y + ci, 0, 1), alpha=0.17, color=color
            )
        ax.set(xlabel=labels[key], ylabel="Cumulative probability", ylim=(-0.02, 1.02))
        ax.grid(alpha=0.2)
    axes[0, 0].legend(fontsize=8)
    ax = axes[1, 1]
    keys = ("dna_translation", "dna_rotation", "core0_translation", "core0_rotation")
    for offset, (dt, color) in zip((-0.08, 0.08), colors.items()):
        rows = [result["equilibrium"][dt][k] for k in keys]
        ax.errorbar(
            np.arange(4) + offset,
            [r["mean"] for r in rows],
            yerr=[r["ci95_half_width"] for r in rows],
            fmt="o",
            capsize=3,
            color=color,
            label=f"dt={dt}",
        )
    ax.axhline(1, color="black", linestyle="--")
    ax.axhspan(
        0.85, 1.15, color="gray", alpha=0.12, label="Predeclared equivalence region"
    )
    ax.set(
        xticks=np.arange(4),
        xticklabels=(
            "DNA\ntranslation",
            "DNA\nrotation",
            "Gold\ntranslation",
            "Gold\nrotation",
        ),
        ylabel="Kinetic temperature / target",
    )
    ax.grid(axis="y", alpha=0.2)
    verdict = "PASS" if result["passed"] else "NOT QUALIFIED"
    counts = {
        dt: sum(row["run"].endswith(f"-{dt}") for row in result["per_run"])
        for dt in colors
    }
    count_label = (
        f"{counts['0.002']} completed seeds per timestep"
        if counts["0.002"] == counts["0.001"]
        else f"completed seeds: dt=.002: {counts['0.002']}, dt=.001: {counts['0.001']}"
    )
    fig.suptitle(
        f"{system_label}: equilibrium qualification — {verdict}\n"
        f"32 separated pairs × {count_label}; 50% burn-in; pair-series uncertainty",
        fontsize=12,
    )
    fig.savefig(destination)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    plot(args.source, args.destination)
