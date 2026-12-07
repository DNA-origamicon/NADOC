"""Prepare/run/resume isolated continuity refits and withheld interpolation tests.

Default qualification panel is balanced across lattice, step type and roughness.
Use init --all in a NEW output root for the complete eligible queue.
"""

import argparse, hashlib, json, os, shutil, sys, subprocess, threading, signal, fcntl
from importlib.metadata import version
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed


def read(p):
    return json.loads(p.read_text())


def write(p, v):
    p.write_text(json.dumps(v, indent=2) + "\n")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def initialize(args):
    root = args.root
    root.mkdir(parents=True, exist_ok=False)
    lib = args.library.resolve()
    similar = args.similarity.resolve()
    rank = args.ranking.resolve()
    tracks = read(similar / "tracks.json")
    info = {e["id"]: e for t in tracks for e in t["items"]}
    flags = read(rank / "reevaluation-candidates.json")
    windows = read(similar / "continuity-ranking.json")
    groups = {}
    for r in flags:
        groups.setdefault((r["family"], r["dimension"]), []).append(r)
    plan = []
    used_models = set()
    for key, rows in sorted(groups.items()):
        n = 0
        for r in rows:
            a, b = info[r["left_id"]], info[r["right_id"]]
            models = [
                (x["family"], x["angle"], x["position"], x["size"]) for x in (a, b)
            ]
            if not args.all and any(k in used_models for k in models):
                continue
            used_models.update(models)
            for target, donor in ((a, b), (b, a)):
                plan.append(
                    dict(
                        name=f"refit-{len(plan):05d}",
                        mode="refit",
                        dimension=r["dimension"],
                        target=target,
                        donors=[donor],
                        ranking=r,
                    )
                )
            n += 1
            if not args.all and n >= args.per_group:
                break
    groups = {}
    for r in windows:
        if r["same_cohort"]:
            groups.setdefault((r["center"]["family"], r["dimension"]), []).append(r)
    withheld = set()
    retained = set()
    target_models = set()
    for key, rows in sorted(groups.items()):
        for bucket, ordered in [
            ("smooth", sorted(rows, key=lambda r: r["mean_fit_rmsd_nm"])),
            (
                "rough",
                sorted(rows, key=lambda r: r["excess_over_anchor_nm"], reverse=True),
            ),
        ]:
            n = 0
            for r in ordered:
                a, b, c = r["left"], r["center"], r["right"]
                model = (b["family"], b["angle"], b["position"], b["size"])
                if (
                    b["id"] in retained
                    or b["id"] in withheld
                    or any(x["id"] in withheld for x in (a, c))
                    or model in target_models
                ):
                    continue
                target_models.add(model)
                withheld.add(b["id"])
                retained.update((a["id"], c["id"]))
                plan.append(
                    dict(
                        name=f"interpolate-{len(plan):05d}",
                        mode="interpolate",
                        dimension=r["dimension"],
                        bucket=bucket,
                        target=b,
                        donors=[a, c],
                        fraction=0.5,
                        ranking=r,
                    )
                )
                n += 1
                if not args.all and n >= args.per_group:
                    break
    frozen = (lib.parent / "corner-template-campaign-frozen").resolve()
    paths = [
        Path(__file__),
        Path("scripts/corner_continuity_case.py"),
        Path("scripts/run_corner_campaign_parallel.py"),
        Path("experiments/corner_continuity_math.py"),
        Path("experiments/corner_continuity_package.py"),
        Path("scripts/qualify_corner_continuity.py"),
    ]
    (root / "code").mkdir()
    for p in paths:
        shutil.copy2(p, root / "code" / p.name)
    manifest = dict(
        label="A/B diagnostic — not an authored design or approved production geometry.",
        authorization="A/B testing authorized",
        request="Ok, implement the workflow.",
        scope="Existing HC6/14 and square4/16; neighbor-seeded refits, topology-compatible withheld interpolation, all-context removal qualification. No production changes.",
        library=str(lib),
        similarity=str(similar),
        ranking=str(rank),
        frozen=str(frozen),
        full_queue=args.all,
        plan=plan,
        maxiter=args.maxiter,
        rmsd_tolerance_nm=0.05,
        max_atom_tolerance_nm=0.2,
        refit_minimum_improvement_nm=0.02,
        code={p.name: sha(root / "code" / p.name) for p in paths},
        source_hashes={
            str(p): sha(p)
            for p in (
                similar / "tracks.json",
                similar / "continuity-ranking.json",
                rank / "reevaluation-candidates.json",
                lib / "manifest.json",
                lib / "exact.json.gz",
                lib / "exact.npz",
            )
        },
        recipe=[
            "Pin screened inputs and solver runtime; never modify topology or source documents.",
            "Refit large compatible jumps from neighboring donor poses; accept only whole-model passing and closer results.",
            "Interpolate rigid inserted-residue rotations by SLERP and translations/free phosphate coordinates linearly; project with unchanged compiled closure objective when needed.",
            "Overwrite all withheld fit coordinates BEFORE constructing the closure problem. Exact target endpoints and surrounding atoms are constraints, not withheld flexible coordinates.",
            "Test geometry and reconstruction error against withheld reference only after candidate construction. Keep rejected originals.",
            "Use validated refits as donor knots only if they do not depend on the withheld target.",
            "Independently replay all trials in fresh processes; only sealed cases enter recipe selection.",
            "Remove a compact conformer only after checking every recorded alias context and retained-knot dependencies. Numeric-storage cost includes donor knots and sidecar recipes.",
        ],
    )
    manifest["runtime_versions"] = {
        n: version(n) for n in ("numpy", "scipy", "numba", "pydantic")
    }
    manifest["frozen_sources"] = {
        str(p): sha(p)
        for sub in ("backend", "experiments", "scripts")
        for p in (frozen / sub).rglob("*.py")
    }
    write(root / "manifest.json", manifest)
    edges = read(similar / "adjacent-comparisons.json")
    edge_map = {(r["dimension"], r["left"]["id"], r["right"]["id"]): r for r in edges}
    flagged = {(r["dimension"], r["left_id"], r["right_id"]) for r in flags}
    branches = []
    for track in tracks:
        segment = []
        for item in track["items"]:
            if segment:
                key = (track["dimension"], segment[-1], item["id"])
                edge = edge_map.get(key)
                if (
                    edge is None
                    or edge["topology_transition"]
                    or key in flagged
                    or edge["left"]["cohort"] != edge["right"]["cohort"]
                ):
                    branches.append(dict(track=track["prefix"], knots=segment))
                    segment = []
            segment.append(item["id"])
        if segment:
            branches.append(dict(track=track["prefix"], knots=segment))
    write(
        root / "branches.json",
        dict(
            status="Candidate branches, not continuous-geometry certification",
            rule="Split on topology/key mismatch, flagged jumps, missing edges and cohort changes. Keep all knots until withheld and all-context gates pass.",
            branches=branches,
        ),
    )
    print(
        "prepared", len(plan), "cases", len(branches), "candidate branches", flush=True
    )


def run(args):
    root = args.root.resolve()
    manifest = read(root / "manifest.json")
    for n, h in manifest["code"].items():
        assert sha(root / "code" / n) == h, n
    for n, h in {
        **manifest["source_hashes"],
        **manifest.get("frozen_sources", {}),
    }.items():
        assert sha(Path(n)) == h, n
    for n, v in manifest.get("runtime_versions", {}).items():
        assert version(n) == v, n
    sys.path.insert(0, str(root / "code"))
    from run_corner_campaign_parallel import run_child, child_environment, Cancelled

    stop = threading.Event()
    previous = {}
    for sig in (signal.SIGINT, signal.SIGTERM):
        previous[sig] = signal.signal(sig, lambda *_: stop.set())

    def case(spec):
        folder = root / "cases" / spec["name"]
        folder.mkdir(parents=True, exist_ok=True)
        if (folder / "complete.json").exists():
            for n, h in read(folder / "complete.json")["files"].items():
                assert sha(folder / n) == h
            for n, h in read(folder / "report.json")["source_hashes"].items():
                assert sha(Path(n)) == h
            return spec["name"], "verified"
        if stop.is_set():
            return spec["name"], "interrupted"
        for stage in ("evaluate", "replay"):
            write(folder / "state.json", dict(status="running", stage=stage))
            try:
                code, _ = run_child(
                    [
                        sys.executable,
                        str(root / "code" / "corner_continuity_case.py"),
                        str(root),
                        spec["name"],
                        stage,
                    ],
                    Path.cwd(),
                    child_environment(1, folder / "cache"),
                    folder / (stage + ".log"),
                    1800,
                    stop,
                )
            except Cancelled:
                write(folder / "state.json", dict(status="interrupted", stage=stage))
                return spec["name"], "interrupted"
            if code:
                write(
                    folder / "state.json",
                    dict(status="error", stage=stage, exit_code=code),
                )
                return spec["name"], "error"
        files = {
            p.name: sha(p)
            for p in folder.iterdir()
            if p.suffix in (".json", ".npz")
            and p.name not in ("state.json", "complete.json")
        }
        write(folder / "complete.json", dict(files=files))
        write(folder / "state.json", dict(status="verified"))
        return spec["name"], "verified"

    errors = []
    with (root / "run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            for mode in ("refit", "interpolate"):
                tasks = [s for s in manifest["plan"] if s["mode"] == mode]
                if args.limit:
                    tasks = tasks[: args.limit]
                with ThreadPoolExecutor(max_workers=args.workers) as pool:
                    futures = [pool.submit(case, s) for s in tasks]
                    for i, f in enumerate(as_completed(futures)):
                        outcome = f.result()
                        print(mode, i + 1, "/", len(tasks), outcome, flush=True)
                        if outcome[1] == "error":
                            errors.append(outcome[0])
                if mode == "refit":
                    overrides = {}
                    for s in manifest["plan"]:
                        p = root / "cases" / s["name"]
                        if (
                            s["mode"] == "refit"
                            and (p / "complete.json").exists()
                            and read(p / "report.json")["accepted"]
                        ):
                            overrides[s["target"]["id"]] = dict(
                                case=s["name"],
                                dependencies=[d["id"] for d in s["donors"]],
                            )
                    # Keep both ends of an edge from being replaced by reciprocal fits.
                    independent = {}
                    touched = set()
                    for target, value in overrides.items():
                        involved = {target, *value["dependencies"]}
                        if involved & touched:
                            continue
                        independent[target] = value
                        touched.update(involved)
                    path = root / "refit-overrides.json"
                    if any(
                        (root / "cases" / s["name"] / "report.json").exists()
                        for s in manifest["plan"]
                        if s["mode"] == "interpolate"
                    ):
                        assert path.exists(), "Missing frozen donor selection"
                    else:
                        write(path, independent)
                if stop.is_set():
                    return 130
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
    if (
        not errors
        and not stop.is_set()
        and all(
            (root / "cases" / s["name"] / "complete.json").exists()
            for s in manifest["plan"]
        )
    ):
        for extra in ([], ["--replay"]):
            code, _ = run_child(
                [
                    sys.executable,
                    str(root / "code" / "qualify_corner_continuity.py"),
                    "--root",
                    str(root),
                    *extra,
                ],
                Path.cwd(),
                child_environment(1, root / "qualification-cache"),
                root / ("qualification-replay.log" if extra else "qualification.log"),
                7200,
                stop,
            )
            if code:
                return code
    return 1 if errors else 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["init", "run", "status"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument(
        "--library",
        type=Path,
        default=Path(".development-artifacts/corner-compact-20261202"),
    )
    p.add_argument(
        "--similarity",
        type=Path,
        default=Path(".development-artifacts/corner-similarity-20261202"),
    )
    p.add_argument(
        "--ranking",
        type=Path,
        default=Path(".development-artifacts/corner-transition-ranking-20261202"),
    )
    p.add_argument("--per-group", type=int, default=3)
    p.add_argument("--maxiter", type=int, default=800)
    p.add_argument("--all", action="store_true")
    p.add_argument("--workers", type=int, choices=range(1, 5), default=4)
    p.add_argument("--limit", type=int)
    args = p.parse_args()
    if args.command == "init":
        initialize(args)
    elif args.command == "status":
        m = read(args.root / "manifest.json")
        print(
            "planned",
            len(m["plan"]),
            "verified",
            len(list((args.root / "cases").glob("*/complete.json"))),
        )
    else:
        if os.environ.get("NADOC_VALIDATION_SCOPE") != "1":
            raise SystemExit(
                subprocess.call(
                    [
                        "scripts/validation_guard.sh",
                        sys.executable,
                        __file__,
                        *sys.argv[1:],
                    ]
                )
            )
        raise SystemExit(run(args))


if __name__ == "__main__":
    main()
