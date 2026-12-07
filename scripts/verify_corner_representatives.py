"""Independently verify a completed representative package against sealed cases."""

import argparse, gzip, json, hashlib, os, sys, subprocess
from pathlib import Path
from collections import Counter
import numpy as np


def read(p):
    return json.loads(p.read_text())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify(root):
    m = read(root / "manifest.json")
    lib = Path(m["library"])
    summary = read(root / "summary.json")
    checked = {}

    def check(path, digest):
        key = str(path.resolve())
        if key in checked:
            assert checked[key] == digest
        else:
            assert sha(path) == digest, key
            checked[key] = digest

    for n, h in m["code"].items():
        check(root / "code" / n, h)
    for p, h in {**m["source_hashes"], **m.get("frozen_sources", {})}.items():
        check(Path(p), h)
    with gzip.open(lib / "exact.json.gz", "rt") as f:
        original = json.load(f)
    with gzip.open(root / "representatives.json.gz", "rt") as f:
        packed = json.load(f)
    assert len(original["classes"]) == len(packed["classes"])
    changes = {}
    rows = []
    contexts = Counter()
    kinds = Counter()
    blocked = 0
    for number, s in enumerate(m["plan"]):
        folder = root / "cases" / s["name"]
        seal = read(folder / "complete.json")
        for n, h in seal["files"].items():
            check(folder / n, h)
        assert read(folder / "replay.json")["exact"]
        adapter = seal.get("execution_adapter_sha256")
        if adapter:
            p = root / "execution-adapter.json"
            if sha(p) != adapter:
                p = root / "execution-adapters" / (adapter + ".json")
            check(p, adapter)
            for n, h in read(p)["files"].items():
                check(root / n, h)
        r = read(folder / "report.json")
        assert r["summary"]["configuration"] == s["name"]
        rows.append(r["summary"])
        for p, h in r["source_hashes"].items():
            check(Path(p), h)
        with np.load(folder / "coordinates.npz") as z:
            for i, c in enumerate(r["contexts"]):
                assert c["outside_exact"] and c["bonds_unchanged"]
                contexts["total"] += 1
                baseline = z[f"context-{i}-baseline"]
                final = z[f"context-{i}-final"]
                fixed = np.ones(len(baseline), bool)
                fixed[c["changed_atoms"]] = False
                np.testing.assert_array_equal(baseline[fixed], final[fixed])
                if c["changed_atoms"]:
                    assert c["final"]["passed"]
                    contexts["changed_passing"] += 1
                elif c["final"]["passed"]:
                    contexts["unchanged_passing"] += 1
                else:
                    assert not c["baseline"]["passed"]
                    contexts["unchanged_preexisting_failure"] += 1
            for row in r["classes"]:
                ci = row["class_index"]
                assert ci in s["classes"]
                if not row["accepted"]:
                    blocked += 1
                    continue
                assert ci not in changes
                selections = row.get("representatives") or [
                    dict(
                        candidate=row["candidate"],
                        array=f"class-{ci}",
                        aliases=[
                            a
                            for v in original["classes"][ci]["conformers"]
                            for a in v["aliases"]
                        ],
                        kind=row["kind"],
                    )
                ]
                changes[ci] = [
                    (rep, z[rep["array"]].copy(), s["name"]) for rep in selections
                ]
                kinds.update(rep["kind"] for rep in selections)
        if number % 100 == 0:
            print("verified cases", number + 1, flush=True)
    expected_names = set()
    original_aliases = Counter()
    packed_aliases = Counter()
    distribution = Counter()
    with (
        np.load(lib / "exact.npz") as baseline,
        np.load(root / "representatives.npz") as candidate,
    ):
        for ci, (old, new) in enumerate(zip(original["classes"], packed["classes"])):
            assert {k: v for k, v in old.items() if k != "conformers"} == {
                k: v for k, v in new.items() if k != "conformers"
            }
            anchor = old["anchor_array"]
            expected_names.add(anchor)
            np.testing.assert_array_equal(baseline[anchor], candidate[anchor])
            distribution[len(new["conformers"])] += 1
            original_aliases.update(a for v in old["conformers"] for a in v["aliases"])
            packed_aliases.update(a for v in new["conformers"] for a in v["aliases"])
            if ci not in changes:
                assert old["conformers"] == new["conformers"]
                for v in old["conformers"]:
                    expected_names.add(v["array"])
                    np.testing.assert_array_equal(
                        baseline[v["array"]], candidate[v["array"]]
                    )
            else:
                assert (
                    len(new["conformers"]) == len(changes[ci]) < len(old["conformers"])
                )
                for number, (rep, xyz, case) in enumerate(changes[ci]):
                    expected = dict(old["conformers"][number])
                    expected["aliases"] = rep["aliases"]
                    expected["representative_provenance"] = dict(
                        case=case, candidate=rep["candidate"]
                    )
                    actual = new["conformers"][number]
                    assert actual == expected
                    expected_names.add(actual["array"])
                    np.testing.assert_array_equal(candidate[actual["array"]], xyz)
                assert Counter(
                    a for v in old["conformers"] for a in v["aliases"]
                ) == Counter(a for v in new["conformers"] for a in v["aliases"])
        assert set(candidate.files) == expected_names
    assert original_aliases == packed_aliases
    before = sum(len(c["conformers"]) for c in original["classes"])
    after = sum(len(c["conformers"]) for c in packed["classes"])
    assert (
        summary["before_conformers"] == before
        and summary["after_conformers"] == after
        and summary["removed_conformers"] == before - after
    )
    assert summary["configurations"] == rows and len(rows) == len(m["plan"])
    for key, base, names in [
        ("before_bytes", lib, ("exact.npz", "exact.json.gz")),
        ("after_bytes", root, ("representatives.npz", "representatives.json.gz")),
    ]:
        assert summary[key] == sum((base / n).stat().st_size for n in names)
    result = dict(
        verified=True,
        cases=len(rows),
        before_conformers=before,
        after_conformers=after,
        aliases_preserved=sum(original_aliases.values()),
        endpoint_classes=len(original["classes"]),
        representatives_per_class=dict(distribution),
        representative_sources=dict(kinds),
        retained_multi_variant_classes=blocked,
        contexts=dict(contexts),
        saved_bytes=summary["saved_bytes"],
        checked_input_files=len(checked),
        files={
            n: sha(root / n)
            for n in (
                "manifest.json",
                "summary.json",
                "representatives.npz",
                "representatives.json.gz",
            )
        },
        verifier_sha256=sha(Path(__file__)),
    )
    (root / "package-verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    a = p.parse_args()
    if os.environ.get("NADOC_VALIDATION_SCOPE") != "1":
        return subprocess.call(
            ["scripts/validation_guard.sh", sys.executable, __file__, *sys.argv[1:]]
        )
    verify(a.root.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
