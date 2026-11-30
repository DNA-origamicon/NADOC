"""Prepare replayed HC Corner review donors and losslessly compile numeric data."""

import argparse
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter

ROOT = Path("workspace/Shared Designs/Corner Studies/HC Lookup")


def prepare(angles, directions, position, platform, radial_18=False):
    from experiments.honeycomb_corner_sources import source
    from backend.api.corner_fit_review import (
        ReviewCommand,
        record_review,
        replay_review,
    )

    if radial_18:
        from experiments.honeycomb_radial_sources import radial_source
    root = ROOT / ("platform-reviews" if platform else "reviews")
    root.mkdir(parents=True, exist_ok=True)
    for angle in angles:
        for direction in directions:
            name = f"a{angle}-d{direction}-bp{position}"
            path = root / (name + ".json.gz")
            if path.exists():
                print("RETAINED", name, flush=True)
                continue
            start = perf_counter()
            design = (radial_source(angle, direction, position=position) if radial_18
                      else source(angle, direction, position=position, platform=platform))
            evidence = record_review(
                design, ReviewCommand(profile="repair-piercing-v1")
            )
            # Reopen the exact serialized review and independently execute it.
            raw = gzip.compress(json.dumps(evidence, allow_nan=False).encode())
            reopened = json.loads(gzip.decompress(raw))
            reopened["independent_replay"] = replay_review(reopened)
            with path.open("xb") as stream:
                stream.write(
                    gzip.compress(json.dumps(reopened, allow_nan=False).encode())
                )
            print(
                json.dumps(
                    {
                        "case": name,
                        "platform": platform,
                        "seconds": perf_counter() - start,
                        "screen": reopened["table_screen"],
                        "templates": len(reopened["lookup_templates"]),
                        "repairs": [
                            v
                            for v in reopened["evaluation_events"]
                            if "repair" in str(v.get("stage"))
                        ],
                    }
                ),
                flush=True,
            )


def compile_table(include_platform=False):
    import numpy as np
    from backend.api.corner_fit_review import geometry_digest, implementation_digest
    from experiments.corner_lookup import Lookup

    arrays = {}
    cases = []
    inputs = {}
    rejected = []
    origins = {}
    files = list((ROOT / "reviews").glob("*.json.gz"))
    if include_platform:
        files += list((ROOT / "platform-reviews").glob("*.json.gz"))
    for path in sorted(files):
        raw = path.read_bytes()
        e = json.loads(gzip.decompress(raw))
        journal = e["review_feature_log"][0]
        assert journal["implementation_sha256"] == implementation_digest(), path
        assert journal["output_sha256"] == geometry_digest(e), path
        assert e["independent_replay"]["status"] == "verified", path
        if not e["table_screen"]["passed"]:
            rejected.append(str(path))
            continue
        inputs[str(path)] = sha256(raw).hexdigest()
        origins[str(path)] = (
            "native-fit" if e["displacement"]["max_nm"] == 0 else "ring-repair"
        )
        for row in e["lookup_templates"]:
            name = f"template-{len(cases):04d}"
            cases.append(
                {
                    "case": name,
                    "source": {
                        "review": str(path),
                        "source_sha256": journal["source_sha256"],
                    },
                    "numeric_atom_keys": {
                        "0": {"anchors": row["anchor_keys"], "fit": row["fit_keys"]}
                    },
                }
            )
            arrays[name + "-0-anchors"] = np.array(row["anchors"])
            arrays[name + "-0-fit"] = np.array(row["xyz"])
    root = ROOT / ("table-platform" if include_platform else "table-6hb")
    root.mkdir(parents=True, exist_ok=True)
    (root / "scan.json").write_text(
        json.dumps(
            {
                "schema": "nadoc.corner-numeric-table.v1",
                "cases": cases,
                "provenance_inputs": inputs,
                "implementation_sha256": implementation_digest(),
                "scope": "Honeycomb; exact endpoint and chemical identity only; independently replayed native/repair review donors.",
                "admission": "Isolated candidate library; whole-model screen mandatory; no physical validation.",
                "rejected_sources": rejected,
            },
            indent=2,
        )
    )
    np.savez_compressed(root / "numeric-clouds.npz", **arrays)
    library = Lookup(root=root, donors=root / "no-donors")
    assert len(library.entries) == len(cases)
    for i, entry in enumerate(library.entries):
        assert np.array_equal(entry["xyz"], arrays[f"template-{i:04d}-0-fit"])
        assert np.array_equal(
            entry["anchor"].xyz, arrays[f"template-{i:04d}-0-anchors"]
        )
    from backend.library.corner_lookup_sources import catalog_for_table, load_catalog

    catalog = catalog_for_table(root, root=Path.cwd(), table_id=root.name)
    for placement in catalog.tables[0].placements:
        placement.origin = origins[placement.process.path]
    catalog_path = root / "sources.json"
    catalog_path.write_text(catalog.model_dump_json(indent=2))
    checked = load_catalog(catalog_path, root=Path.cwd())
    assert len(checked.candidates()) == len(cases)
    assert not checked.candidates(engine="oxDNA")
    print(
        json.dumps(
            {
                "table": str(root),
                "entries": len(cases),
                "buckets": len(library.groups),
                "rejected": rejected,
                "lossless_reopen": True,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["donors", "compile"])
    parser.add_argument("--angles", type=int, nargs="+", default=list(range(45, 91, 5)))
    parser.add_argument("--directions", type=int, nargs="+", default=[0, 30])
    parser.add_argument("--position", type=int, default=84)
    parser.add_argument("--platform", action="store_true")
    parser.add_argument("--radial-18", action="store_true")
    args = parser.parse_args()
    if args.radial_18:
        if args.platform or args.stage != "donors":
            parser.error("--radial-18 supports isolated donors only")
        ROOT = ROOT.parent / "HC Radial 18HB"
    with tempfile.TemporaryDirectory(prefix="nadoc-hc-lookup-") as scratch:
        os.environ.update(
            NADOC_WORKSPACE=str(Path(scratch) / "workspace"),
            NADOC_DISPLAY_CACHE_DIR=str(Path(scratch) / "cache"),
            NADOC_DISABLE_SESSION_CACHE="1",
            NADOC_CORNER_WORKER="1",
            OMP_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
        )
        print("Scratch:", scratch, flush=True)
        if args.stage == "donors":
            prepare(args.angles, args.directions, args.position, args.platform, args.radial_18)
        else:
            compile_table(args.platform)
    assert not Path(scratch).exists()
