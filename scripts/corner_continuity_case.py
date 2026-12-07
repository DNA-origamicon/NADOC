"""Replayable isolated neighbor fitting / withheld interpolation worker."""

import sys, json, gzip, pickle, hashlib
from pathlib import Path
from copy import deepcopy
from dataclasses import replace
from time import perf_counter
from contextlib import ExitStack
from unittest.mock import patch
import numpy as np
from scipy.optimize import minimize

ROOT = Path(sys.argv[1])
NAME = sys.argv[2]
REPLAY = sys.argv[3] == "replay"


def read(p):
    return json.loads(p.read_text())


def write(p, v):
    p.write_text(json.dumps(v, indent=2) + "\n")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


M = read(ROOT / "manifest.json")
S = next(s for s in M["plan"] if s["name"] == NAME)
sys.path.insert(0, M["frozen"])
from corner_continuity_math import blend_parameters, overwrite_selected
from backend.core.atomistic import Atom, AtomisticModel
from backend.core.corner_seam_closure import ComponentClosure
from backend.core.corner_seam_clashes import find_clashes
from experiments.corner_endpoint_templates import NativeEndpointIndex, compare_endpoints
from experiments.corner_lookup import fit_atoms
from experiments.square_corner_units import seeded_vector
from scripts.study_corner_phase_library import load_input
from scripts import (
    benchmark_corner_warm_start as benchmark,
    study_corner_angle_library as study,
)
from scripts.run_corner_angle_campaign_fast import cached_screen, cached_piercings

F = ROOT / "cases" / NAME
hashes = {}


def entry(info):
    p = Path(M["library"]) / "partitions" / f"{info['family']}-a{info['angle']}.pkl.gz"
    hashes[str(p)] = sha(p)
    assert (
        hashes[str(p)]
        == read(Path(M["library"]) / "manifest.json")["partition_sha256"][p.name]
    )
    with gzip.open(p, "rb") as f:
        return next(e for e in pickle.load(f) if e["id"] == info["id"])


def setxyz(model, xyz):
    for a, p in zip(model.atoms, xyz):
        a.x, a.y, a.z = map(float, p)


def run():
    target = S["target"]
    original = entry(target)
    source = Path(target["cohort"]) / "cases" / original["source"]["name"]
    size = target["size"]
    for n in (f"{size}-input.json.gz", f"{size}-atoms.json.gz", "coordinates.npz"):
        hashes[str(source / n)] = sha(source / n)
    design = load_input(source / f"{size}-input.json.gz")
    with gzip.open(source / f"{size}-atoms.json.gz", "rt") as f:
        raw = json.load(f)
    model = AtomisticModel(
        [Atom(**a) for a in raw["atoms"]], [tuple(b) for b in raw["bonds"]]
    )
    with np.load(source / "coordinates.npz") as z:
        baseline = z[size + "-final"].copy()
    setxyz(model, baseline)
    audit = study.audit(design, model)
    assert audit["passed"]
    index = NativeEndpointIndex(design, model)
    pair = next(
        p for p in index.pairs if [index.labels[h] for h in p] == target["helix_labels"]
    )
    anchor = index.candidates(pair, max_retreat=0)[0]
    keys, fitids = fit_atoms(index, pair, anchor, model)
    placed = []
    transforms = []
    overrides = (
        read(ROOT / "refit-overrides.json") if S["mode"] == "interpolate" else {}
    )
    for d in S["donors"]:
        e = entry(d)
        assert keys == e["fit_keys"] and anchor.keys == e["anchor"].keys
        xyz = e["xyz"]
        override = overrides.get(d["id"])
        if override and target["id"] not in override["dependencies"]:
            p = ROOT / "cases" / override["case"] / "coordinates.npz"
            hashes[str(p)] = sha(p)
            with np.load(p) as z:
                xyz = z["chosen_fit"].copy()
        t = compare_endpoints(e["anchor"], anchor)
        placed.append(xyz @ t["rotation"] + t["translation"])
        transforms.append(
            {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in t.items()}
        )
    # Poison the withheld solution before creating any closure reference geometry.
    poisoned = baseline.copy()
    poisoned[fitids] = np.nan
    seed = overwrite_selected(poisoned, fitids, placed[0])
    seedmodel = deepcopy(model)
    setxyz(seedmodel, seed)
    ids = next(
        t["atom_serials"]
        for t in audit["templates"]
        if t["helix_labels"] == target["helix_labels"]
    )
    remap = {s: i for i, s in enumerate(ids)}
    local = AtomisticModel(
        [replace(seedmodel.atoms[s], serial=i) for i, s in enumerate(ids)],
        [(remap[a], remap[b]) for a, b in model.bonds if a in remap and b in remap],
    )
    outside = sorted(set(range(len(baseline))) - set(ids))
    problem = ComponentClosure(local, environment=seed[outside])
    assert {ids[i] for i in problem.movable} <= set(fitids)
    x = problem.x0.copy()
    if len(placed) == 2:
        desired = overwrite_selected(seed, fitids, placed[1])[ids]
        x = blend_parameters(problem, x, seeded_vector(problem, desired), S["fraction"])

    def candidate(parameters):
        xyz = baseline.copy()
        xyz[ids] = problem.coordinates(parameters)[0]
        other = np.ones(len(xyz), bool)
        other[fitids] = False
        np.testing.assert_array_equal(xyz[other], baseline[other])
        result = deepcopy(model)
        setxyz(result, xyz)
        assert result.bonds == model.bonds
        return xyz, study.audit(design, result)

    started = perf_counter()
    rawxyz, rawaudit = candidate(x)
    raw_seconds = perf_counter() - started
    started = perf_counter()
    solution = minimize(
        problem.objective,
        x,
        jac=True,
        method="L-BFGS-B",
        options=dict(maxiter=M["maxiter"], ftol=1e-12, gtol=1e-7),
    )
    solve_seconds = perf_counter() - started
    projected, projectedaudit = candidate(solution.x)

    def metrics(xyz):
        distances = np.linalg.norm(xyz[fitids] - baseline[fitids], axis=1)
        neighbor = float(
            np.sqrt(np.mean(np.sum((xyz[fitids] - placed[0]) ** 2, axis=1)))
        )
        return dict(
            rmsd_nm=float(np.sqrt(np.mean(distances**2))),
            max_nm=float(distances.max()),
            neighbor_rmsd_nm=neighbor,
        )

    before = metrics(baseline)
    trials = []
    for name, xyz, a in [
        ("raw", rawxyz, rawaudit),
        ("projected", projected, projectedaudit),
    ]:
        v = metrics(xyz)
        eligible = (
            (
                before["neighbor_rmsd_nm"] - v["neighbor_rmsd_nm"]
                >= M["refit_minimum_improvement_nm"]
            )
            if S["mode"] == "refit"
            else (
                v["rmsd_nm"] <= M["rmsd_tolerance_nm"]
                and v["max_nm"] <= M["max_atom_tolerance_nm"]
            )
        )
        trials.append(
            dict(
                stage=name, accepted=bool(a["passed"] and eligible), audit=a, metrics=v
            )
        )
    chosen = next((t for t in trials if t["accepted"]), None)
    xyz = (
        {"raw": rawxyz, "projected": projected}[chosen["stage"]] if chosen else baseline
    )
    result = dict(
        label=M["label"],
        spec=S,
        source_hashes=hashes,
        transforms=transforms,
        selected_atom_serials=fitids,
        outside_exact=True,
        topology_unchanged=True,
        withheld_seed_poisoned=True,
        baseline=audit,
        before=before,
        trials=trials,
        accepted=chosen is not None,
        chosen=chosen["stage"] if chosen else "original",
        solver=dict(
            iterations=int(solution.nit),
            converged=bool(solution.success),
            message=str(solution.message),
            objective=float(solution.fun),
        ),
    )
    arrays = dict(
        baseline=baseline,
        raw=rawxyz,
        projected=projected,
        chosen_fit=xyz[fitids],
        initial_parameters=x,
        final_parameters=solution.x,
    )
    if REPLAY:
        assert read(F / "report.json") == result
        with np.load(F / "coordinates.npz") as z:
            for k, v in arrays.items():
                np.testing.assert_array_equal(z[k], v)
        write(F / "replay.json", dict(exact=True))
    else:
        write(F / "report.json", result)
        np.savez_compressed(F / "coordinates.npz", **arrays)
        write(
            F / "timings.json",
            dict(
                raw_realization_and_audit_seconds=raw_seconds,
                projection_solver_seconds=solve_seconds,
            ),
        )
    print(
        NAME,
        "replay",
        REPLAY,
        "accepted",
        result["accepted"],
        "chosen",
        result["chosen"],
        flush=True,
    )


with ExitStack() as stack:
    stack.enter_context(
        patch("backend.core.atomistic_validation._find_clashes", find_clashes)
    )
    stack.enter_context(
        patch("backend.core.ring_piercing.model_piercings", cached_piercings)
    )
    stack.enter_context(patch.object(study, "screen", cached_screen))
    stack.enter_context(patch.object(benchmark, "screen", cached_screen))
    run()
