"""Compare selected final consolidated models with the original frozen auditor."""

import argparse, json, gzip, sys, os, subprocess, hashlib
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
import numpy as np


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--cases", type=int, default=8)
    a = p.parse_args()
    if os.environ.get("NADOC_VALIDATION_SCOPE") != "1":
        return subprocess.call(
            ["scripts/validation_guard.sh", sys.executable, __file__, *sys.argv[1:]]
        )
    root = a.root.resolve()
    m = json.load(open(root / "manifest.json"))
    summary = json.load(open(root / "summary.json"))
    sys.path.insert(0, m["frozen"])
    from backend.core.atomistic import Atom, AtomisticModel
    from backend.core.corner_seam_clashes import find_clashes
    from scripts.study_corner_phase_library import load_input
    from scripts import (
        study_corner_angle_library as study,
        benchmark_corner_warm_start as benchmark,
    )
    from scripts.run_corner_angle_campaign_fast import cached_screen, cached_piercings

    chosen = []
    for key in (
        lambda r: r["refitted_representatives"],
        lambda r: r["after"] - r["endpoint_classes"],
        lambda r: r["removed_conformers"],
        lambda r: int(r["configuration"].split("-")[1][1:]),
    ):
        for family in ("hc", "square"):
            rows = [
                r
                for r in summary["configurations"]
                if r["configuration"].startswith(family + "-")
                and r["configuration"] not in chosen
            ]
            if rows:
                chosen.append(max(rows, key=key)["configuration"])
    results = []
    with ExitStack() as stack:
        stack.enter_context(
            patch("backend.core.atomistic_validation._find_clashes", find_clashes)
        )
        stack.enter_context(
            patch("backend.core.ring_piercing.model_piercings", cached_piercings)
        )
        stack.enter_context(patch.object(study, "screen", cached_screen))
        stack.enter_context(patch.object(benchmark, "screen", cached_screen))
        for name in chosen[: a.cases]:
            folder = root / "cases" / name
            r = json.load(open(folder / "report.json"))
            with np.load(folder / "coordinates.npz") as z:
                for i, c in enumerate(r["contexts"]):
                    path, stage = c["key"].rsplit("/", 1)
                    source = Path(path)
                    size = "small" if stage.startswith("small") else "large"
                    design = load_input(source / (size + "-input.json.gz"))
                    with gzip.open(source / (size + "-atoms.json.gz"), "rt") as f:
                        raw = json.load(f)
                    model = AtomisticModel(
                        [Atom(**atom) for atom in raw["atoms"]],
                        [tuple(b) for b in raw["bonds"]],
                    )
                    xyz = z[f"context-{i}-final"]
                    for atom, point in zip(model.atoms, xyz):
                        atom.x, atom.y, atom.z = map(float, point)
                    actual = study.audit(design, model)
                    assert actual == c["final"], (name, stage)
                    results.append(
                        dict(
                            case=name,
                            context=c["key"],
                            exact_original_report=True,
                            passed=actual["passed"],
                            changed=bool(c["changed_atoms"]),
                        )
                    )
            print("original auditor matched", name, flush=True)
    result = dict(
        verified=True,
        scope="Selected final-model spot check, not a new full sweep",
        cases=len(set(r["case"] for r in results)),
        contexts=results,
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    )
    (root / "native-sample-verification.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
