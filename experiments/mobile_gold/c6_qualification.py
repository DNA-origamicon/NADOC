"""Native numerical qualification of the explicit C6 harmonic approximation.

No AC-block or chemical-calibration claim is made by these single-graft tests.
Run sequentially under the validation resource guard.
"""

import argparse
import json
from pathlib import Path
import shutil

from backend.physics.oxdna_gold_linkers import C6Thiol
from experiments.mobile_gold.qualification_fixture import (
    export,
    fixture,
    ensemble_fixture,
)
from experiments.mobile_gold.qualification_mechanics import kick
from experiments.mobile_gold.qualification_equilibrium import analyze, SEEDS
from experiments.mobile_gold.qualification_run import engine_identity, run


def main(root):
    root.mkdir(exist_ok=False, parents=True)
    identity = engine_identity()
    (root / "engine.json").write_text(json.dumps(identity, indent=2) + "\n")
    profile = C6Thiol()
    (root / "profile.json").write_text(json.dumps(profile.manifest(), indent=2) + "\n")
    checks = []
    for end in ("5p", "3p"):
        source = root / f"{end}-source"
        export(
            fixture(
                end=end,
                rotation=(0.73, -0.41, 1.13),
                scheme="alkyl_thiol",
                spacer_nm=1.4,
            ),
            source,
            c6_linkers={"graft": profile},
        )
        for edge in (False, True):
            checks.append(kick(source, root / f"kick-{end}-{edge}", edge=edge))
        checks.append(kick(source, root / f"kick-{end}-periodic", wrap=True))
    (root / "mechanics.json").write_text(json.dumps(checks, indent=2) + "\n")
    print("C6 reciprocal force/torque checks passed", flush=True)
    source = root / "ensemble-source"
    d = ensemble_fixture(scheme="alkyl_thiol", spacer_nm=1.4)
    export(d, source, c6_linkers={c.id: profile for c in d.nanoparticle_conjugations})
    for seed in SEEDS:
        for dt in (0.002, 0.001):
            target = root / f"ensemble-{seed}-{dt}"
            run(
                source,
                target,
                steps=round(600 / dt),
                dt=dt,
                seed=seed,
                thermostat="langevin",
                sample=round(0.4 / dt),
            )
            print(f"Completed {target.name}", flush=True)
    result = analyze(root)
    if engine_identity() != identity:
        raise RuntimeError("Native engine/source changed during C6 qualification")
    print(json.dumps(result, indent=2), flush=True)
    return result


def followup(root, seed):
    """One explicitly recorded extra seed; retain the original inconclusive run."""
    identity = engine_identity()
    if identity != json.loads((root / "engine.json").read_text()):
        raise RuntimeError("Engine changed since initial C6 campaign")
    if seed in SEEDS or (root / "followup.json").exists():
        raise ValueError("Only one new follow-up seed is admitted")
    original = json.loads((root / "equilibrium_results.json").read_text())
    if not original["complete"]:
        raise ValueError("Complete the initial campaign before a follow-up")
    for name in ("equilibrium_results.json", "equilibrium_pair_statistics.json"):
        shutil.copyfile(root / name, root / ("initial_" + name))
    (root / "followup.json").write_text(
        json.dumps(
            {
                "seed": seed,
                "maximum_additional_seeds": 1,
                "reason": "Initial dt=.002 v stationarity discrepancy+CI=0.0625144246 exceeds 0.060 equivalence margin",
                "scope": "600 time units at each dt, same parameters, burn-in and thresholds",
                "inference": "Post-hoc bounded follow-up; intervals are nominal, not sequential-test confidence guarantees",
            },
            indent=2,
        )
        + "\n"
    )
    source = root / "ensemble-source"
    for dt in (0.002, 0.001):
        run(
            source,
            root / f"ensemble-{seed}-{dt}",
            steps=round(600 / dt),
            dt=dt,
            seed=seed,
            thermostat="langevin",
            sample=round(0.4 / dt),
        )
        print(f"Completed follow-up seed {seed}, dt={dt}", flush=True)
    result = analyze(root, seeds=(*SEEDS, seed))
    if engine_identity() != identity:
        raise RuntimeError("Engine changed during C6 follow-up")
    print(
        json.dumps({"complete": result["complete"], "passed": result["passed"]}),
        flush=True,
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--follow-up-seed", type=int)
    args = parser.parse_args()
    result = (
        followup(args.output, args.follow_up_seed)
        if args.follow_up_seed is not None
        else main(args.output)
    )
    raise SystemExit(0 if result["passed"] else 1)
