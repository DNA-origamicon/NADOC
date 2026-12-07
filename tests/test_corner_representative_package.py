"""A replacement must preserve aliases and every untested library conformation."""

import gzip
import importlib.util
import json
from pathlib import Path
import numpy as np

spec = importlib.util.spec_from_file_location(
    "consolidate", Path(__file__).parents[1] / "scripts/consolidate_corner_library.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_package_keeps_untested_coordinates_and_all_aliases(tmp_path):
    lib = tmp_path / "library"
    lib.mkdir()
    root = tmp_path / "output"
    root.mkdir()
    folder = root / "cases/example"
    folder.mkdir(parents=True)
    meta = {
        "classes": [
            {
                "anchor_array": "a0",
                "conformers": [
                    {"id": "one", "array": "f0", "aliases": ["one", "one-copy"]},
                    {"id": "two", "array": "f1", "aliases": ["two"]},
                ],
            },
            {
                "anchor_array": "a1",
                "conformers": [{"id": "other", "array": "f2", "aliases": ["other"]}],
            },
        ]
    }
    with gzip.open(lib / "exact.json.gz", "wt") as f:
        json.dump(meta, f)
    original = {
        k: np.arange(6.0).reshape(2, 3) + i
        for i, k in enumerate(("a0", "a1", "f0", "f1", "f2"))
    }
    np.savez_compressed(lib / "exact.npz", **original)
    chosen = np.ones((2, 3)) * 42
    np.savez_compressed(folder / "coordinates.npz", **{"class-0": chosen})
    (folder / "report.json").write_text(
        json.dumps(
            {
                "summary": {"configuration": "example"},
                "classes": [
                    {"accepted": True, "class_index": 0, "candidate": "refit-10"}
                ],
            }
        )
    )
    module.package(
        root,
        {"library": str(lib), "label": "diagnostic", "plan": [{"name": "example"}]},
    )
    with gzip.open(root / "representatives.json.gz", "rt") as f:
        packed = json.load(f)
    variants = packed["classes"][0]["conformers"]
    assert len(variants) == 1
    assert variants[0]["aliases"] == ["one", "one-copy", "two"]
    assert variants[0]["representative_provenance"]["candidate"] == "refit-10"
    with np.load(root / "representatives.npz") as z:
        assert set(z.files) == set(original) - {"f1"}
        np.testing.assert_array_equal(z["f0"], chosen)
        for k in ("a0", "a1", "f2"):
            np.testing.assert_array_equal(z[k], original[k])
    with np.load(lib / "exact.npz") as z:
        np.testing.assert_array_equal(z["f0"], original["f0"])
    summary = json.loads((root / "summary.json").read_text())
    assert (summary["before_conformers"], summary["after_conformers"]) == (3, 2)


def test_assignment_search_preserves_two_context_specific_representatives():
    from experiments.corner_representative_search import assignments

    trials = list(assignments(3, 3, 2))
    assert (0, 1, 0) in trials  # One representative shared across two contexts.
    assert len(trials) == 18 and len(set(trials)) == 18
    assert all(len(set(trial)) == 2 for trial in trials)
    extended = list(assignments(3, 3, 3))
    assert extended[:18] == trials
    assert all(len(set(trial)) == 3 for trial in extended[18:])
    assert list(assignments(3, 3, 3, budget=4)) == trials[:4]


def test_two_representatives_keep_disjoint_alias_ownership(tmp_path):
    lib = tmp_path / "library"
    lib.mkdir()
    root = tmp_path / "output"
    root.mkdir()
    folder = root / "cases/example"
    folder.mkdir(parents=True)
    meta = {
        "classes": [
            {
                "anchor_array": "anchor",
                "conformers": [
                    {"id": str(i), "array": f"f{i}", "aliases": [str(i)]}
                    for i in range(3)
                ],
            }
        ]
    }
    with gzip.open(lib / "exact.json.gz", "wt") as f:
        json.dump(meta, f)
    np.savez_compressed(
        lib / "exact.npz",
        anchor=np.zeros((2, 3)),
        **{f"f{i}": np.ones((2, 3)) * i for i in range(3)},
    )
    np.savez_compressed(
        folder / "coordinates.npz",
        first=np.ones((2, 3)) * 8,
        second=np.ones((2, 3)) * 9,
    )
    (folder / "report.json").write_text(
        json.dumps(
            {
                "summary": {},
                "classes": [
                    {
                        "accepted": True,
                        "class_index": 0,
                        "representatives": [
                            {"candidate": "a", "array": "first", "aliases": ["0", "2"]},
                            {"candidate": "b", "array": "second", "aliases": ["1"]},
                        ],
                    }
                ],
            }
        )
    )
    module.package(
        root,
        {"library": str(lib), "label": "diagnostic", "plan": [{"name": "example"}]},
    )
    with gzip.open(root / "representatives.json.gz", "rt") as f:
        packed = json.load(f)
    variants = packed["classes"][0]["conformers"]
    assert [v["aliases"] for v in variants] == [["0", "2"], ["1"]]
    with np.load(root / "representatives.npz") as z:
        assert set(z.files) == {"anchor", "f0", "f1"}
        np.testing.assert_array_equal(z["f0"], np.ones((2, 3)) * 8)
        np.testing.assert_array_equal(z["f1"], np.ones((2, 3)) * 9)
