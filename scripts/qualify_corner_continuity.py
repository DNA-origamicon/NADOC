"""All-context screening and conservative portable recipe packaging (diagnostic only)."""

import argparse, gzip, json, sys, pickle, hashlib, os, subprocess, shutil
from pathlib import Path
from dataclasses import asdict
from contextlib import ExitStack
from unittest.mock import patch
import numpy as np


def read(p):
    return json.loads(p.read_text())


def write(p, v):
    p.write_text(json.dumps(v, indent=2) + "\n")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--replay", action="store_true")
    args = p.parse_args()
    if os.environ.get("NADOC_VALIDATION_SCOPE") != "1":
        return subprocess.call(
            ["scripts/validation_guard.sh", sys.executable, __file__, *sys.argv[1:]]
        )
    root = args.root.resolve()
    m = read(root / "manifest.json")
    lib = Path(m["library"])
    qualification_code = {str(Path(__file__).resolve()): sha(Path(__file__))}
    for name in ("corner_continuity_package.py", "corner_continuity_math.py"):
        source = root / "code" / name
        if not source.exists():
            source = Path(__file__).resolve().parents[1] / "experiments" / name
            shutil.copy2(source, root / "code" / name)
        qualification_code[str(root / "code" / name)] = sha(root / "code" / name)
    sys.path[:0] = [
        str(root / "code"),
        m["frozen"],
        str(Path(__file__).resolve().parents[1] / "experiments"),
    ]
    from corner_continuity_package import decode
    from backend.core.atomistic import Atom, AtomisticModel
    from experiments.corner_endpoint_templates import (
        EndpointCloud,
        NativeEndpointIndex,
        compare_endpoints,
    )
    from experiments.corner_lookup import fit_atoms
    from scripts.study_corner_phase_library import load_input
    from scripts import (
        study_corner_angle_library as study,
    )
    from scripts.benchmark_corner_warm_start import coordinates

    with gzip.open(lib / "exact.json.gz", "rt") as f:
        meta = json.load(f)
    variants = {
        alias: (c, v)
        for c in meta["classes"]
        for v in c["conformers"]
        for alias in v["aliases"]
    }
    cache = {}
    source_hashes = {}

    def getentry(alias):
        # Prefixes are stable campaign identifiers, independent of review-stage suffixes.
        family, angle = alias.split("-")[:2]
        key = f"{family}-{angle}.pkl.gz"
        if key not in cache:
            path = lib / "partitions" / key
            h = sha(path)
            assert h == read(lib / "manifest.json")["partition_sha256"][key]
            source_hashes[str(path)] = h
            with gzip.open(path, "rb") as f:
                cache[key] = {e["id"]: e for e in pickle.load(f)}
        return cache[key][alias]

    def context(e):
        s = e["source"]
        folder = Path(s["cohort"]) / "cases" / s["name"]
        review = s["review"]
        size = "small" if "-small-" in review else "large"
        stage = (
            "mixed-final"
            if "-mixed-" in review
            else size + ("-native" if review.endswith("-native") else "-final")
        )
        for n in (size + "-input.json.gz", size + "-atoms.json.gz", "coordinates.npz"):
            source_hashes[str(folder / n)] = sha(folder / n)
        design = load_input(folder / (size + "-input.json.gz"))
        with gzip.open(folder / (size + "-atoms.json.gz"), "rt") as f:
            raw = json.load(f)
        model = AtomisticModel(
            [Atom(**a) for a in raw["atoms"]], [tuple(b) for b in raw["bonds"]]
        )
        with np.load(folder / "coordinates.npz") as z:
            xyz = z[stage].copy()
        setxyz(model, xyz)
        index = NativeEndpointIndex(design, model)
        labels = s["phase_keys"]["helix_labels"]
        pair = next(p for p in index.pairs if [index.labels[h] for h in p] == labels)
        anchor = index.candidates(pair, max_retreat=0)[0]
        keys, ids = fit_atoms(index, pair, anchor, model)
        assert keys == e["fit_keys"]
        return design, model, index, anchor, ids

    def setxyz(model, xyz):
        for a, p in zip(model.atoms, xyz):
            a.x, a.y, a.z = map(float, p)

    reports = []
    complete = []
    for s in m["plan"]:
        folder = root / "cases" / s["name"]
        if not (folder / "complete.json").exists():
            continue
        for n, h in read(folder / "complete.json")["files"].items():
            assert sha(folder / n) == h
        r = read(folder / "report.json")
        reports.append(r)
        complete.append(s["name"])
    donor_variants = {
        variants[d["id"]][1]["array"]
        for r in reports
        if r["spec"]["mode"] == "interpolate"
        for d in r["spec"]["donors"]
    }
    rows = []
    recipes = {}
    removed = set()
    with np.load(lib / "exact.npz") as original:
        # Arrays retained in memory only for this serialized final packaging step.
        arrays = {k: original[k] for k in original.files}
        for r in reports:
            s = r["spec"]
            if s["mode"] != "interpolate" or not r["accepted"]:
                continue
            c, v = variants[s["target"]["id"]]
            row = dict(
                case=s["name"],
                variant=v["array"],
                aliases=len(v["aliases"]),
                checks=[],
                removed=False,
            )
            rows.append(row)
            if r["chosen"] != "raw":
                row["reason"] = (
                    "Requires runtime projection; retain numeric conformation"
                )
                continue
            if v["array"] in donor_variants or v["array"] in removed:
                row["reason"] = "Required retained knot or already represented"
                continue
            e = getentry(s["target"]["id"])
            design, model, index, anchor, fitids = context(e)
            audit = study.audit(design, model)
            ids = next(
                t["atom_serials"]
                for t in audit["templates"]
                if t["helix_labels"] == s["target"]["helix_labels"]
            )
            remap = {a: i for i, a in enumerate(ids)}
            atoms = []
            for i, serial in enumerate(ids):
                a = asdict(model.atoms[serial])
                a["serial"] = i
                if serial in fitids:
                    a.update(x=0.0, y=0.0, z=0.0)
                atoms.append(a)
            donors = []
            for d in s["donors"]:
                dc, dv = variants[d["id"]]
                donors.append(dict(anchor=dc["anchor_array"], fit=dv["array"]))
            recipe = dict(
                atoms=atoms,
                bonds=[
                    (remap[a], remap[b])
                    for a, b in model.bonds
                    if a in remap and b in remap
                ],
                anchor_keys=anchor.keys,
                anchor_xyz=anchor.xyz.tolist(),
                canonical_anchor=c["anchor_array"],
                fit_ids=[remap[i] for i in fitids],
                donors=donors,
                fraction=s["fraction"],
                case=s["name"],
            )
            # Overrides would need an additional retained knot; never silently use the old donor.
            if any("/cases/refit-" in key for key in r["source_hashes"]):
                row["reason"] = (
                    "Refitted donor requires extra knot; retain numeric conformation"
                )
                continue
            canonical = decode(recipe, arrays)
            with np.load(root / "cases" / s["name"] / "coordinates.npz") as z:
                rawfit = z["raw"][fitids]
            match = compare_endpoints(
                EndpointCloud(anchor.keys, arrays[c["anchor_array"]]), anchor
            )
            np.testing.assert_allclose(
                canonical @ match["rotation"] + match["translation"],
                rawfit,
                atol=1e-10,
                rtol=0,
            )
            for alias in v["aliases"]:
                e = getentry(alias)
                design, model, index, anchor, fitids = context(e)
                baseline = coordinates(model)
                baseline_audit = study.audit(design, model)
                transform = compare_endpoints(
                    EndpointCloud(anchor.keys, arrays[c["anchor_array"]]), anchor
                )
                candidate = baseline.copy()
                candidate[fitids] = (
                    canonical @ transform["rotation"] + transform["translation"]
                )
                setxyz(model, candidate)
                verdict = study.audit(design, model)
                delta = np.linalg.norm(candidate[fitids] - baseline[fitids], axis=1)
                rms = float(np.sqrt(np.mean(delta**2)))
                maximum = float(delta.max())
                ok = bool(
                    baseline_audit["passed"]
                    and verdict["passed"]
                    and rms <= m["rmsd_tolerance_nm"]
                    and maximum <= m["max_atom_tolerance_nm"]
                )
                row["checks"].append(
                    dict(
                        alias=alias,
                        passed=ok,
                        rmsd_nm=rms,
                        max_nm=maximum,
                        audit=verdict,
                    )
                )
            if all(check["passed"] for check in row["checks"]):
                recipes[v["array"]] = recipe
                removed.add(v["array"])
                row["removed"] = True
                row["reason"] = "All recorded contexts pass"
            else:
                row["reason"] = "At least one recorded context rejected reconstruction"
            print("qualified", s["name"], row["reason"], flush=True)
        package = dict(meta)
        package["recipes"] = recipes
        package["label"] = m["label"]
        package["decoder"] = "corner_continuity_package.py"
        package["qualification_scope"] = (
            "Recorded aliases only; unobserved intermediate coordinates require fresh whole-model screening."
        )
        for c in package["classes"]:
            for v in c["conformers"]:
                if v["array"] in removed:
                    v["recipe"] = v.pop("array")
        metrics = {}
        for mode in ("refit", "interpolate"):
            rr = [r for r in reports if r["spec"]["mode"] == mode]
            metrics[mode] = dict(
                completed=len(rr),
                accepted=sum(r["accepted"] for r in rr),
                raw_accepted=sum(r["chosen"] == "raw" for r in rr),
                projected_accepted=sum(r["chosen"] == "projected" for r in rr),
            )
        result = dict(
            label=m["label"],
            planned=len(m["plan"]),
            completed=len(reports),
            complete_cases=complete,
            metrics=metrics,
            qualification=rows,
            source_hashes=source_hashes,
            qualification_code=qualification_code,
            removed_conformers=len(removed),
            before_conformers=sum(len(c["conformers"]) for c in meta["classes"]),
            after_conformers=sum(len(c["conformers"]) for c in meta["classes"])
            - len(removed),
            all_cases_complete=len(reports) == len(m["plan"]),
        )
        if args.replay:
            previous = read(root / "qualification.json")
            assert previous == result
            with gzip.open(root / "continuous.json.gz", "rt") as f:
                assert json.load(f) == json.loads(json.dumps(package))
            with np.load(root / "continuous.npz") as z:
                assert set(z.files) == set(arrays) - removed
                for k in z.files:
                    np.testing.assert_array_equal(z[k], arrays[k])
                for k, recipe in recipes.items():
                    np.testing.assert_array_equal(
                        decode(recipe, z), decode(recipe, arrays)
                    )
            write(
                root / "qualification-replay.json",
                dict(
                    exact=True,
                    files={
                        n: sha(root / n)
                        for n in (
                            "qualification.json",
                            "continuous.json.gz",
                            "continuous.npz",
                        )
                    },
                ),
            )
        else:
            np.savez_compressed(
                root / "continuous.npz",
                **{k: v for k, v in arrays.items() if k not in removed},
            )
            with gzip.open(root / "continuous.json.gz", "wt") as f:
                json.dump(package, f)
            write(root / "qualification.json", result)
        storage = dict(
            before_bytes=sum(
                (lib / n).stat().st_size for n in ("exact.npz", "exact.json.gz")
            ),
            after_bytes=sum(
                (root / n).stat().st_size
                for n in ("continuous.npz", "continuous.json.gz")
            )
            + sum(
                (root / "code" / n).stat().st_size
                for n in ("corner_continuity_package.py", "corner_continuity_math.py")
            ),
        )
        storage["saved_bytes"] = storage["before_bytes"] - storage["after_bytes"]
        storage["recommended_package"] = (
            "continuous" if storage["saved_bytes"] > 0 else "existing exact"
        )
        write(root / "storage.json", storage)
        print(json.dumps(metrics), "removed", len(removed), storage, flush=True)
    return 0


if __name__ == "__main__":
    # Keep all numerical gates identical to the campaign.
    if os.environ.get("NADOC_VALIDATION_SCOPE") == "1":
        root = Path(sys.argv[sys.argv.index("--root") + 1])
        m = read(root / "manifest.json")
        sys.path.insert(0, m["frozen"])
        from scripts import (
            study_corner_angle_library as study,
            benchmark_corner_warm_start as benchmark,
        )
        from scripts.run_corner_angle_campaign_fast import (
            cached_screen,
            cached_piercings,
        )
        from backend.core.corner_seam_clashes import find_clashes

        with ExitStack() as stack:
            stack.enter_context(
                patch("backend.core.atomistic_validation._find_clashes", find_clashes)
            )
            stack.enter_context(
                patch("backend.core.ring_piercing.model_piercings", cached_piercings)
            )
            stack.enter_context(patch.object(study, "screen", cached_screen))
            stack.enter_context(patch.object(benchmark, "screen", cached_screen))
            raise SystemExit(main())
    else:
        raise SystemExit(main())
