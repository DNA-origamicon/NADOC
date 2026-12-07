"""Isolated same-endpoint representative consolidation with joint context gates."""

import argparse, gzip, json, hashlib, sys, os, subprocess, shutil, threading, signal, fcntl
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np


def read(p):
    return json.loads(p.read_text())


def write(p, v):
    p.write_text(json.dumps(v, indent=2) + "\n")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def prepare(args):
    root = args.root
    root.mkdir(parents=True, exist_ok=False)
    sweep = args.sweep.resolve()
    old = read(sweep / "manifest.json")
    lib = Path(old["library"])
    with gzip.open(lib / "exact.json.gz", "rt") as f:
        meta = json.load(f)
    alias = {
        a: i
        for i, c in enumerate(meta["classes"])
        for v in c["conformers"]
        for a in v["aliases"]
    }
    groups = {}
    for i, c in enumerate(meta["classes"]):
        configurations = {
            "-".join(a.split("-")[:4]) for v in c["conformers"] for a in v["aliases"]
        }
        assert len(configurations) == 1
        groups.setdefault(next(iter(configurations)), []).append(i)
    summaries = []
    refits = {}
    counts = {}
    for number, s in enumerate(old["plan"]):
        folder = sweep / "cases" / s["name"]
        seal = read(folder / "complete.json")
        # Stream reports instead of retaining whole-model audit trees in memory.
        p = folder / "report.json"
        assert sha(p) == seal["files"]["report.json"]
        r = read(p)
        assert sha(folder / "replay.json") == seal["files"]["replay.json"]
        assert read(folder / "replay.json")["exact"]
        counts.setdefault(s["mode"], [0, 0])
        counts[s["mode"]][0] += 1
        counts[s["mode"]][1] += r["accepted"]
        if s["mode"] == "refit" and r["accepted"]:
            ci = alias[s["target"]["id"]]
            if len(meta["classes"][ci]["conformers"]) > 1:
                refits.setdefault(str(ci), []).append(
                    dict(
                        case=s["name"],
                        target=s["target"],
                        coordinates_sha256=seal["files"]["coordinates.npz"],
                    )
                )
        if number % 500 == 0:
            print("reviewed", number, flush=True)
    for name, ids in groups.items():
        n = sum(len(meta["classes"][i]["conformers"]) for i in ids)
        summaries.append(
            dict(
                name=name,
                classes=ids,
                before=n,
                floor=len(ids),
                refits=sum(len(refits.get(str(i), [])) for i in ids),
            )
        )
    summaries.sort(
        key=lambda r: (r["refits"] > 0, r["before"] - r["floor"]), reverse=True
    )
    if not args.all:
        selected = []
        for family in ("hc", "square"):
            candidates = [s for s in summaries if s["name"].startswith(family + "-")]
            selected += candidates[: args.per_family]
    else:
        selected = [s for s in summaries if s["before"] > s["floor"]]
    code = root / "code"
    code.mkdir()
    for p in (
        Path(__file__),
        Path("scripts/consolidate_corner_case.py"),
        Path("scripts/run_corner_campaign_parallel.py"),
        Path("experiments/corner_representative_search.py"),
    ):
        shutil.copy2(p, code / p.name)
    manifest = dict(
        label="A/B diagnostic; not authored or approved production geometry",
        authorization="A/B testing authorized",
        scope="Same HC6/14 and square4/16 campaign; same-endpoint shared representatives from original and replayed refitted solutions. Whole recorded contexts checked jointly. No topology or production changes.",
        sweep=str(sweep),
        library=str(lib),
        frozen=old["frozen"],
        frozen_sources=old.get("frozen_sources", {}),
        plan=selected,
        refits=refits,
        review_counts=counts,
        all_configurations=summaries,
        code={p.name: sha(p) for p in code.iterdir()},
        source_hashes={
            str(lib / n): sha(lib / n)
            for n in ("manifest.json", "exact.json.gz", "exact.npz")
        },
        recipe=[
            "Verify sealed source trials and their exact replay.",
            "Partition by configuration and exact ordered endpoint/chemistry class. Different classes are never merged.",
            "Rank existing and refitted candidates by mean coordinate RMSD to existing alternatives; ranking does not grant acceptance.",
            "For each class, replace every alias in every affected source context together. Accept only if every affected whole model passes unchanged isolated-template, clash, piercing, backbone and angle gates.",
            "If one representative fails, try assignments using 2 through n-1 representatives, in increasing count, capped at 500 assignments; all affected contexts must pass jointly.",
            "Apply subsequent classes to the already consolidated contexts, rechecking interactions. Retain originals when the bounded search finds no passing reduction.",
            "Assert exact outside coordinates/bonds and final model gates; independently replay in a new process.",
            "Package only sealed replacements; retain untested original arrays and account for all metadata bytes.",
        ],
    )
    write(root / "manifest.json", manifest)
    print("prepared", len(selected), "configurations", counts, flush=True)


def run(args):
    root = args.root.resolve()
    m = read(root / "manifest.json")
    lock = (root / "run.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    for n, h in m["code"].items():
        assert sha(root / "code" / n) == h
    for p, h in {**m["source_hashes"], **m.get("frozen_sources", {})}.items():
        assert sha(Path(p)) == h
    sys.path.insert(0, str(root / "code"))
    from run_corner_campaign_parallel import run_child, child_environment, Cancelled

    adapter_path = root / "execution-adapter.json"
    adapter = read(adapter_path) if adapter_path.exists() else None
    if adapter:
        assert (
            adapter["reference_worker_sha256"]
            == m["code"]["consolidate_corner_case.py"]
        )
        for name, digest in adapter["files"].items():
            assert sha(root / name) == digest
        assert adapter["qualification"]["exact_reference_replay"]
    worker_script = (
        root / adapter["worker"]
        if adapter
        else root / "code" / "consolidate_corner_case.py"
    )
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())

    # Three ordinary contexts fit below the validation scope's high-memory mark.
    # Extended donor configurations reserve two slots and cannot overlap each other.
    with gzip.open(Path(m["library"]) / "exact.json.gz", "rt") as stream:
        metadata = json.load(stream)
    weights = {
        spec["name"]: 2
        if any(
            (
                "remaining-85" in v["source"]["cohort"]
                or "duplex-support" in v["source"]["cohort"]
            )
            for ci in spec["classes"]
            for v in metadata["classes"][ci]["conformers"]
        )
        else 1
        for spec in m["plan"]
    }
    del metadata
    budget = threading.Condition()
    active_weight = 0

    def bounded_case(spec):
        nonlocal active_weight
        weight = weights[spec["name"]]
        with budget:
            while (
                active_weight + weight
                > (4 if adapter and adapter.get("partitioned_metadata") else 3)
                and not stop.is_set()
            ):
                budget.wait(0.5)
            if stop.is_set():
                return spec["name"], "interrupted"
            active_weight += weight
        try:
            return case(spec)
        finally:
            with budget:
                active_weight -= weight
                budget.notify_all()

    def case(s):
        folder = root / "cases" / s["name"]
        folder.mkdir(parents=True, exist_ok=True)
        if (folder / "complete.json").exists():
            for n, h in read(folder / "complete.json")["files"].items():
                assert sha(folder / n) == h
            for p, h in read(folder / "report.json")["source_hashes"].items():
                assert sha(Path(p)) == h
            return s["name"], "verified"
        times = {}
        for stage in ("evaluate", "replay"):
            evaluated = folder / "evaluated.json"
            if stage == "evaluate" and evaluated.exists():
                receipt = read(evaluated)
                if all(
                    sha(folder / name) == digest
                    for name, digest in receipt["files"].items()
                ):
                    continue
            write(
                folder / "state.json",
                dict(
                    status="running",
                    stage=stage,
                    adapter=sha(adapter_path) if adapter else None,
                ),
            )
            if stop.is_set():
                return s["name"], "interrupted"
            try:
                code, elapsed = run_child(
                    [
                        sys.executable,
                        str(worker_script),
                        str(root),
                        s["name"],
                        stage,
                    ],
                    Path.cwd(),
                    child_environment(1, folder / "cache"),
                    folder / (stage + ".log"),
                    7200,
                    stop,
                )
            except Cancelled:
                write(folder / "state.json", dict(status="interrupted", stage=stage))
                return s["name"], "interrupted"
            except subprocess.TimeoutExpired:
                write(folder / "state.json", dict(status="timeout", stage=stage))
                return s["name"], "error"
            times[stage] = elapsed
            if code:
                write(
                    folder / "state.json",
                    dict(status="error", stage=stage, exit_code=code),
                )
                return s["name"], "error"
            if stage == "evaluate":
                write(
                    evaluated,
                    dict(
                        files={
                            name: sha(folder / name)
                            for name in ("report.json", "coordinates.npz")
                        }
                    ),
                )
        write(
            folder / "complete.json",
            dict(
                files={
                    n: sha(folder / n)
                    for n in ("report.json", "coordinates.npz", "replay.json")
                },
                elapsed_seconds=times,
                execution_adapter_sha256=sha(adapter_path) if adapter else None,
            ),
        )
        write(folder / "state.json", dict(status="verified"))
        return s["name"], "verified"

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        outcomes = []
        for future in as_completed([pool.submit(bounded_case, s) for s in m["plan"]]):
            row = future.result()
            outcomes.append(row)
            print(row, flush=True)
    if stop.is_set():
        return 130
    if any(status != "verified" for _, status in outcomes):
        return 1
    package(root, m)
    return 0


def package(root, m):
    lib = Path(m["library"])
    with gzip.open(lib / "exact.json.gz", "rt") as f:
        meta = json.load(f)
    with np.load(lib / "exact.npz") as z:
        arrays = {k: z[k] for k in z.files}
    before_count = sum(len(c["conformers"]) for c in meta["classes"])
    results = []
    removed = 0
    for s in m["plan"]:
        folder = root / "cases" / s["name"]
        r = read(folder / "report.json")
        results.append(r["summary"])
        with np.load(folder / "coordinates.npz") as z:
            for row in r["classes"]:
                if not row["accepted"]:
                    continue
                c = meta["classes"][row["class_index"]]
                old = c["conformers"]
                selections = row.get("representatives") or [
                    dict(
                        candidate=row["candidate"],
                        array=f"class-{row['class_index']}",
                        aliases=[a for v in old for a in v["aliases"]],
                    )
                ]
                removed += len(old) - len(selections)
                assert sorted(
                    a for rep in selections for a in rep["aliases"]
                ) == sorted(a for v in old for a in v["aliases"])
                for v in old:
                    arrays.pop(v["array"])
                new = []
                for number, selection in enumerate(selections):
                    representative = dict(old[number])
                    representative["aliases"] = selection["aliases"]
                    representative["representative_provenance"] = dict(
                        case=s["name"], candidate=selection["candidate"]
                    )
                    arrays[representative["array"]] = z[selection["array"]]
                    new.append(representative)
                c["conformers"] = new
    np.savez_compressed(root / "representatives.npz", **arrays)
    with gzip.open(root / "representatives.json.gz", "wt") as f:
        json.dump(meta, f)
    with np.load(root / "representatives.npz") as z:
        assert set(z.files) == set(arrays)
        for k, v in arrays.items():
            np.testing.assert_array_equal(z[k], v)
    before = sum((lib / n).stat().st_size for n in ("exact.npz", "exact.json.gz"))
    after = sum(
        (root / n).stat().st_size
        for n in ("representatives.npz", "representatives.json.gz")
    )
    write(
        root / "summary.json",
        dict(
            label=m["label"],
            configurations=results,
            removed_conformers=removed,
            before_conformers=before_count,
            after_conformers=before_count - removed,
            before_bytes=before,
            after_bytes=after,
            saved_bytes=before - after,
            replayed=True,
        ),
    )
    print("removed", removed, "saved bytes", before - after, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["prepare", "run"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument(
        "--sweep",
        type=Path,
        default=Path(".development-artifacts/corner-continuity-full-20261202-v2"),
    )
    p.add_argument("--all", action="store_true")
    p.add_argument("--per-family", type=int, default=2)
    p.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    args = p.parse_args()
    if os.environ.get("NADOC_VALIDATION_SCOPE") != "1":
        return subprocess.call(
            ["scripts/validation_guard.sh", sys.executable, __file__, *sys.argv[1:]]
        )
    if args.command == "prepare":
        prepare(args)
        return 0
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
