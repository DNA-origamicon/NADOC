"""One configuration, joint representative substitutions, exact independent replay."""

import sys, gzip, json, pickle, hashlib
from pathlib import Path
from copy import deepcopy
from contextlib import ExitStack
from unittest.mock import patch
import numpy as np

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
SPEC = next(s for s in M["plan"] if s["name"] == NAME)
F = ROOT / "cases" / NAME
sys.path.insert(0, M["frozen"])
from backend.core.atomistic import Atom, AtomisticModel
from backend.core.corner_seam_clashes import find_clashes
from experiments.corner_endpoint_templates import (
    EndpointCloud,
    NativeEndpointIndex,
    compare_endpoints,
)
from experiments.corner_lookup import tuples, fit_atoms
from scripts.study_corner_phase_library import load_input
from scripts import (
    study_corner_angle_library as study,
    benchmark_corner_warm_start as benchmark,
)
from scripts.run_corner_angle_campaign_fast import cached_screen, cached_piercings
from scripts.benchmark_corner_warm_start import coordinates, compare


def setxyz(model, xyz):
    for a, p in zip(model.atoms, xyz):
        a.x, a.y, a.z = map(float, p)


def run():
    lib = Path(M["library"])
    hashes = {}
    contexts = {}
    placements = {}
    refit_used = 0
    with gzip.open(lib / "exact.json.gz", "rt") as f:
        meta = json.load(f)
    partition = lib / "partitions" / ("-".join(NAME.split("-")[:2]) + ".pkl.gz")
    hashes[str(partition)] = sha(partition)
    assert (
        hashes[str(partition)]
        == read(lib / "manifest.json")["partition_sha256"][partition.name]
    )
    with gzip.open(partition, "rb") as f:
        entries = {e["id"]: e for e in pickle.load(f) if e["id"].startswith(NAME + "-")}

    def placement(alias):
        e = entries[alias]
        s = e["source"]
        folder = Path(s["cohort"]) / "cases" / s["name"]
        review = s["review"]
        size = "small" if "-small-" in review else "large"
        stage = (
            "mixed-final"
            if "-mixed-" in review
            else size + ("-native" if review.endswith("-native") else "-final")
        )
        key = str(folder) + "/" + stage
        if key not in contexts:
            for n in (
                size + "-input.json.gz",
                size + "-atoms.json.gz",
                "coordinates.npz",
            ):
                hashes[str(folder / n)] = sha(folder / n)
            design = load_input(folder / (size + "-input.json.gz"))
            with gzip.open(folder / (size + "-atoms.json.gz"), "rt") as f:
                raw = json.load(f)
            model = AtomisticModel(
                [Atom(**a) for a in raw["atoms"]], [tuple(b) for b in raw["bonds"]]
            )
            with np.load(folder / "coordinates.npz") as z:
                xyz = z[stage].copy()
            setxyz(model, xyz)
            audit = study.audit(design, model)
            contexts[key] = dict(
                design=design,
                model=model,
                baseline=xyz,
                index=NativeEndpointIndex(design, model),
                baseline_audit=audit,
                changed=set(),
                aliases=[],
            )
        ctx = contexts[key]
        index = ctx["index"]
        labels = s["phase_keys"]["helix_labels"]
        pair = next(p for p in index.pairs if [index.labels[h] for h in p] == labels)
        anchor = index.candidates(pair, max_retreat=0)[0]
        keys, ids = fit_atoms(index, pair, anchor, ctx["model"])
        assert keys == e["fit_keys"]
        ctx["aliases"].append(alias)
        return key, anchor, ids

    with np.load(lib / "exact.npz") as z:
        classes = {i: meta["classes"][i] for i in SPEC["classes"]}
        numeric = {
            v["array"]: z[v["array"]] for c in classes.values() for v in c["conformers"]
        }
        anchors = {
            i: EndpointCloud(tuples(c["anchor_keys"]), z[c["anchor_array"]])
            for i, c in classes.items()
        }
    for i, c in classes.items():
        if len(c["conformers"]) > 1:
            placements[i] = [
                (a, *placement(a)) for v in c["conformers"] for a in v["aliases"]
            ]
    rows = []
    arrays = {}
    removed = 0
    for i, c in classes.items():
        if i not in placements:
            continue
        original = [numeric[v["array"]] for v in c["conformers"]]
        candidates = [
            (v["id"], numeric[v["array"]], "original") for v in c["conformers"]
        ]
        for ref in M["refits"].get(str(i), []):
            p = Path(M["sweep"]) / "cases" / ref["case"] / "coordinates.npz"
            assert sha(p) == ref["coordinates_sha256"]
            hashes[str(p)] = ref["coordinates_sha256"]
            entry = entries[ref["target"]["id"]]
            t = compare_endpoints(entry["anchor"], anchors[i])
            assert t["max_nm"] < 1e-6
            with np.load(p) as z:
                xyz = z["chosen_fit"] @ t["rotation"] + t["translation"]
            candidates.append((ref["case"], xyz, "refit"))

        def score(candidate):
            return float(
                np.mean(
                    [
                        np.sqrt(np.mean(np.sum((candidate[1] - x) ** 2, axis=1)))
                        for x in original
                    ]
                )
            )

        candidates.sort(key=lambda candidate: (score(candidate), candidate[0]))
        affected = sorted({key for _, key, _, _ in placements[i]})
        before = {key: coordinates(contexts[key]["model"]) for key in affected}
        trials = []
        selected = None
        for candidate, xyz, kind in candidates:
            trialxyz = {key: value.copy() for key, value in before.items()}
            seen = {}
            for alias, key, anchor, ids in placements[i]:
                t = compare_endpoints(anchors[i], anchor)
                assert t["max_nm"] < 1e-6
                points = xyz @ t["rotation"] + t["translation"]
                identity = (key, tuple(ids))
                if identity in seen:
                    np.testing.assert_allclose(
                        points, seen[identity], atol=1e-10, rtol=0
                    )
                seen[identity] = points
                trialxyz[key][ids] = points
            verdicts = {}
            for key in affected:
                ctx = contexts[key]
                setxyz(ctx["model"], trialxyz[key])
                verdicts[key] = study.audit(ctx["design"], ctx["model"])
            passed = all(v["passed"] for v in verdicts.values())
            trials.append(
                dict(
                    candidate=candidate,
                    kind=kind,
                    mean_rmsd_to_originals_nm=score((candidate, xyz, kind)),
                    passed=passed,
                    contexts=verdicts,
                )
            )
            if passed:
                selected = (candidate, xyz, kind)
                for _, key, _, ids in placements[i]:
                    contexts[key]["changed"].update(ids)
                break
            for key in affected:
                setxyz(contexts[key]["model"], before[key])
        multiple = None
        if selected is None and len(original) > 2:
            from corner_representative_search import assignments

            slots = {}
            for alias, key, anchor, ids in placements[i]:
                slot = slots.setdefault(
                    (key, tuple(ids)), dict(key=key, anchor=anchor, ids=ids, aliases=[])
                )
                slot["aliases"].append(alias)
            slots = list(slots.values())
            for assignment in assignments(
                len(candidates), len(slots), len(original) - 1
            ):
                trialxyz = {key: value.copy() for key, value in before.items()}
                for slot, candidate_index in zip(slots, assignment):
                    t = compare_endpoints(anchors[i], slot["anchor"])
                    trialxyz[slot["key"]][slot["ids"]] = (
                        candidates[candidate_index][1] @ t["rotation"]
                        + t["translation"]
                    )
                verdicts = {}
                for key in affected:
                    ctx = contexts[key]
                    setxyz(ctx["model"], trialxyz[key])
                    verdicts[key] = study.audit(ctx["design"], ctx["model"])
                passed = all(v["passed"] for v in verdicts.values())
                trials.append(
                    dict(
                        assignment=[candidates[j][0] for j in assignment],
                        slots=[slot["aliases"] for slot in slots],
                        passed=passed,
                        contexts=verdicts,
                    )
                )
                if passed:
                    multiple = []
                    for number, j in enumerate(sorted(set(assignment))):
                        array = f"class-{i}-representative-{number}"
                        arrays[array] = candidates[j][1]
                        multiple.append(
                            dict(
                                candidate=candidates[j][0],
                                kind=candidates[j][2],
                                array=array,
                                aliases=[
                                    alias
                                    for slot, k in zip(slots, assignment)
                                    if k == j
                                    for alias in slot["aliases"]
                                ],
                            )
                        )
                    for slot in slots:
                        contexts[slot["key"]]["changed"].update(slot["ids"])
                    removed += len(original) - len(multiple)
                    refit_used += sum(rep["kind"] == "refit" for rep in multiple)
                    break
                for key in affected:
                    setxyz(contexts[key]["model"], before[key])
        row = dict(
            class_index=i,
            before=len(original),
            accepted=selected is not None or multiple is not None,
            trials=trials,
        )
        if selected:
            row.update(candidate=selected[0], kind=selected[2])
            arrays[f"class-{i}"] = selected[1]
            removed += len(original) - 1
            refit_used += selected[2] == "refit"
        if multiple:
            row["representatives"] = multiple
        rows.append(row)
        print(NAME, "class", i, "accepted", row["accepted"], flush=True)
    context_reports = []
    for n, (key, ctx) in enumerate(sorted(contexts.items())):
        xyz = coordinates(ctx["model"])
        other = np.ones(len(xyz), bool)
        other[list(ctx["changed"])] = False
        np.testing.assert_array_equal(xyz[other], ctx["baseline"][other])
        final = study.audit(ctx["design"], ctx["model"])
        assert not ctx["changed"] or final["passed"]
        baseline = deepcopy(ctx["model"])
        setxyz(baseline, ctx["baseline"])
        context_reports.append(
            dict(
                key=key,
                aliases=ctx["aliases"],
                baseline=ctx["baseline_audit"],
                final=final,
                changed_atoms=sorted(ctx["changed"]),
                outside_exact=True,
                bonds_unchanged=baseline.bonds == ctx["model"].bonds,
                comparison=compare(ctx["design"], baseline, ctx["model"])
                if ctx["changed"]
                else None,
            )
        )
        arrays[f"context-{n}-baseline"] = ctx["baseline"]
        arrays[f"context-{n}-final"] = xyz
    summary = dict(
        configuration=NAME,
        before=SPEC["before"],
        after=SPEC["before"] - removed,
        endpoint_classes=SPEC["floor"],
        merged_classes=sum(r["accepted"] for r in rows),
        removed_conformers=removed,
        refitted_representatives=refit_used,
        contexts=len(contexts),
        baseline_invalid_contexts=sum(
            not c["baseline_audit"]["passed"] for c in contexts.values()
        ),
    )
    result = dict(
        label=M["label"],
        summary=summary,
        source_hashes=hashes,
        classes=rows,
        contexts=context_reports,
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
    print(summary, flush=True)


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
