"""Ensemble equilibrium checks with independent-pair uncertainty estimates.

One complete time-series mean per noninteracting pair is the statistical unit;
trajectory frames are never counted as independent samples. This conservatively
retains temporal correlation, including slow core and nucleotide rotation.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import t as student_t

from experiments.mobile_gold.qualification_fixture import ensemble_fixture, export
from experiments.mobile_gold.qualification_reference import (
    boltzmann,
    kinetic_ratios,
    minimum_image,
    observables,
)
from experiments.mobile_gold.qualification_run import (
    engine_identity,
    run,
    read_configuration,
    trajectory,
)

# The fourth seed is the bounded follow-up to one inconclusive angular
# stationarity gate in the original three-seed campaign. No margins were changed.
SEEDS = (1701, 2903, 4109, 5303)
# Predeclared practical equivalence bounds, not experimental error bars.
MARGINS = {
    "r": 0.02,
    "r_second": 0.04,
    "c": 0.06,
    "c_second": 0.06,
    "v": 0.06,
    "v_second": 0.06,
    "dna_translation": 0.15,
    "dna_rotation": 0.15,
    "core0_translation": 0.15,
    "core0_rotation": 0.15,
}
CDF_MARGIN = 0.08


def pair_model(model, j):
    core = {**model["cores"][j], "index": 1}
    grafts = [g for g in model["grafts"] if g["core"] == j]
    if len(grafts) != 1:
        raise ValueError("Exactly one graft per independent core required")
    return {
        **model,
        "dna_count": 1,
        "n_cores": 1,
        "cores": [core],
        "grafts": [{**grafts[0], "dna": 0, "core": 0}],
    }


def independence(frames, model, box):
    """Reject every sampled foreign DNA/core contact or nearby DNA pair."""
    n = model["dna_count"]
    if n != len(model["cores"]) or n != len(model["grafts"]):
        raise ValueError("Independent fixture census mismatch")
    smallest_dna, smallest_foreign_surface, smallest_core_gap = np.inf, np.inf, np.inf
    for j, g in enumerate(model["grafts"]):
        ci = model["cores"][g["core"]]["index"]
        i = g["dna"]
        for h in model["grafts"][:j]:
            d = minimum_image(frames[:, i, :3] - frames[:, h["dna"], :3], box)
            smallest_dna = min(smallest_dna, np.linalg.norm(d, axis=1).min())
        for k, other in enumerate(model["cores"]):
            if k == g["core"]:
                continue
            d = minimum_image(frames[:, i, :3] - frames[:, other["index"], :3], box)
            smallest_foreign_surface = min(
                smallest_foreign_surface,
                (
                    np.linalg.norm(d, axis=1)
                    - other["radius"]
                    - model["clearance_nm"] / 0.8518
                ).min(),
            )
            d = minimum_image(frames[:, ci, :3] - frames[:, other["index"], :3], box)
            smallest_core_gap = min(
                smallest_core_gap,
                (
                    np.linalg.norm(d, axis=1)
                    - other["radius"]
                    - model["cores"][g["core"]]["radius"]
                ).min(),
            )
    if smallest_dna < 6 or min(smallest_foreign_surface, smallest_core_gap) <= 0:
        raise ValueError(
            "Independent replicas interacted or approached interaction range"
        )
    return {
        "min_dna_separation": float(smallest_dna),
        "min_foreign_clearance": float(smallest_foreign_surface),
        "min_core_gap": float(smallest_core_gap),
        "scope": "all saved frames; large clearance relative to between-frame displacement required",
    }


def interval(values, target, margin):
    values = np.asarray(values)
    mean = float(values.mean())
    se = float(values.std(ddof=1) / np.sqrt(len(values)))
    half = float(student_t.ppf(0.975, len(values) - 1) * se)
    return {
        "mean": mean,
        "target": float(target),
        "ci95_half_width": half,
        "independent_pair_series": len(values),
        "equivalence_margin": margin,
        "passed": abs(mean - target) + half <= margin,
    }


def analyze(root, *, seeds=SEEDS):
    source = root / "ensemble-source"
    model = json.loads((source / "mobile_gold.json").read_text())
    reference = boltzmann(pair_model(model, 0), order=160)
    refined = boltzmann(pair_model(model, 0), order=240)
    error = max(
        abs(reference[k][m] - refined[k][m])
        for k in reference
        for m in ("mean", "second")
    )
    cdf_error = max(
        np.max(np.abs(np.array(reference[k]["cdf"]) - refined[k]["cdf"]))
        for k in ("r", "c", "v")
    )
    if error > 1e-5 or cdf_error > 0.003:
        raise ValueError("Boltzmann reference quadrature has not converged")
    reference = refined
    groups, halves, cdfs, clearance, per_run = {}, {}, {}, [], []
    for dt in (0.002, 0.001):
        groups[dt], halves[dt], cdfs[dt] = {}, {}, {k: [] for k in ("r", "c", "v")}
        for seed in seeds:
            directory = root / f"ensemble-{seed}-{dt}"
            receipt_path = directory / "run_receipt.json"
            if (
                not receipt_path.exists()
                or json.loads(receipt_path.read_text()).get("returncode") != 0
            ):
                continue
            box, start = read_configuration(directory / "conf.dat")
            steps, frames = trajectory(directory / "trajectory.dat", len(start))
            expected = json.loads(receipt_path.read_text())["stage"]["steps"]
            cadence = json.loads(receipt_path.read_text())["stage"][
                "print_conf_interval_override"
            ]
            if not np.array_equal(steps, np.arange(cadence, expected + 1, cadence)):
                raise ValueError("Incomplete requested simulation interval")
            clearance.append(
                {"run": directory.name, **independence(frames, model, box)}
            )
            # Discard the first half (300 time units for the default campaign).
            samples = frames[steps > expected // 2]
            run_means = {}
            for j, core in enumerate(model["cores"]):
                local = pair_model(model, j)
                dna = next(g["dna"] for g in model["grafts"] if g["core"] == j)
                pair = samples[:, [dna, core["index"]], :]
                obs = observables(pair, local, box)
                if np.max(obs["penetration"]) > 1e-6:
                    raise ValueError("Physical core penetration in equilibrium sample")
                values = {k: obs[k] for k in ("r", "c", "v")}
                values.update({k + "_second": obs[k] ** 2 for k in ("r", "c", "v")})
                values.update(kinetic_ratios(pair, local))
                for k, v in values.items():
                    groups[dt].setdefault(k, []).append(float(v.mean()))
                    mid = len(v) // 2
                    halves[dt].setdefault(k, []).append(
                        float(v[mid:].mean() - v[:mid].mean())
                    )
                    run_means.setdefault(k, []).append(float(v.mean()))
                for k in cdfs[dt]:
                    cdfs[dt][k].append(
                        [(obs[k] <= x).mean() for x in reference[k]["cdf_grid"]]
                    )
            per_run.append(
                {
                    "run": directory.name,
                    "means": {k: float(np.mean(v)) for k, v in run_means.items()},
                }
            )
    result = {
        "reference": reference,
        "quadrature_moment_error": error,
        "quadrature_cdf_error": float(cdf_error),
        "equilibrium": {},
        "stationarity": {},
        "cdf": {},
        "timestep": {},
        "clearance": clearance,
        "per_run": per_run,
        "uncertainty_method": "Student t intervals across independent pair time-series means; 50% burn-in",
        "complete": len(per_run) == 2 * len(seeds),
        "seeds": list(seeds),
    }
    # Compact sufficient statistics allow interval/CDF audit without bulk trajectories.
    (root / "equilibrium_pair_statistics.json").write_text(
        json.dumps(
            {
                "means": groups,
                "second_half_minus_first_half": halves,
                "cdfs": cdfs,
                "ordering": "declared seed order, then core order; completed runs only",
                "seeds": list(seeds),
            },
            indent=2,
        )
        + "\n"
    )
    for dt, group in groups.items():
        (
            result["equilibrium"][str(dt)],
            result["stationarity"][str(dt)],
            result["cdf"][str(dt)],
        ) = {}, {}, {}
        for k, values in group.items():
            target = (
                reference[k]["mean"]
                if k in reference
                else (
                    reference[k.removesuffix("_second")]["second"]
                    if k.endswith("_second")
                    else 1.0
                )
            )
            result["equilibrium"][str(dt)][k] = interval(values, target, MARGINS[k])
            result["stationarity"][str(dt)][k] = interval(
                halves[dt][k], 0.0, MARGINS[k]
            )
        for k, values in cdfs[dt].items():
            if not values:
                continue
            values = np.asarray(values)
            # Simultaneous Bonferroni 95% band over this 31-point marginal CDF.
            z = student_t.ppf(1 - 0.05 / (2 * values.shape[1]), len(values) - 1)
            upper = (
                abs(values.mean(axis=0) - reference[k]["cdf"])
                + z * values.std(axis=0, ddof=1) / np.sqrt(len(values))
                + cdf_error
            )
            result["cdf"][str(dt)][k] = {
                "max_difference_plus_simultaneous_ci": float(upper.max()),
                "grid": reference[k]["cdf_grid"],
                "mean": values.mean(axis=0).tolist(),
                "simultaneous_ci_half_width": (
                    z * values.std(axis=0, ddof=1) / np.sqrt(len(values))
                ).tolist(),
                "equivalence_margin": CDF_MARGIN,
                "passed": bool(upper.max() <= CDF_MARGIN),
            }
    if result["complete"]:
        for k in groups[0.002]:
            # Same initial pair/seed at both timesteps; paired uncertainty is appropriate.
            result["timestep"][k] = interval(
                np.array(groups[0.002][k]) - groups[0.001][k], 0.0, MARGINS[k]
            )
    checks = [
        v["passed"]
        for name in ("equilibrium", "stationarity", "cdf")
        for group in result[name].values()
        for v in group.values()
    ]
    checks += [v["passed"] for v in result["timestep"].values()]
    result["passed"] = result["complete"] and bool(checks) and all(checks)
    (root / "equilibrium_results.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--analyze-only", action="store_true")
    args = parser.parse_args()
    root = args.output
    if not args.analyze_only:
        root.mkdir(exist_ok=False)
        identity = engine_identity()
        (root / "engine.json").write_text(json.dumps(identity, indent=2) + "\n")
        export(ensemble_fixture(), root / "ensemble-source")
        for seed in SEEDS:
            for dt, steps in ((0.002, 300000), (0.001, 600000)):
                run(
                    root / "ensemble-source",
                    root / f"ensemble-{seed}-{dt}",
                    steps=steps,
                    dt=dt,
                    seed=seed,
                    thermostat="langevin",
                    sample=200 if dt == 0.002 else 400,
                )
                print(f"Completed seed={seed}, dt={dt}", flush=True)
        if engine_identity() != identity:
            raise RuntimeError(
                "Engine/source identity changed during equilibrium campaign"
            )
    result = analyze(root)
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in ("reference", "clearance")},
            indent=2,
        )
    )
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
