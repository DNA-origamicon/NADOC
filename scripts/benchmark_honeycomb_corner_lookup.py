"""Audit exact HC motif transfer on native sources, including the user's platform."""

import argparse
import ast
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter


def run(args):
    from experiments.honeycomb_corner_sources import source, PLATFORM
    from experiments.corner_lookup import lookup_screen
    from experiments.corner_lookup_fast import FastLookup
    from backend.api.part_proof_commands import dependencies, execute
    from backend.core.part_history_contract import assess_part_history
    from backend.core.atomistic import build_atomistic_model
    from backend.core.corner_seam_cache import clear_fit_cache
    from backend.core.corner_seam_projection import clear_projection_cache
    from backend.core.atomistic_cache import clear_atomistic_cache
    from backend.core.corner_seam_dependencies import clear_dependencies
    from backend.api.corner_fit_review import implementation_digest
    from scripts.benchmark_corner_lookup import finite_metrics

    if args.coherent_context:
        from experiments.honeycomb_context_lookup import ContextLookup

        library_type = ContextLookup
        from experiments import honeycomb_context_lookup

        selection_digest = sha256(
            Path(honeycomb_context_lookup.__file__).read_bytes()
        ).hexdigest()
    else:
        library_type = FastLookup
        selection_digest = None
    library = library_type(root=args.table, donors=args.table / "no-donors")
    if args.radial_18:
        from experiments.honeycomb_radial_sources import RADIAL_18_CELLS
    else:
        RADIAL_18_CELLS = None
    provider = implementation_digest()
    platform_hash = sha256(PLATFORM.read_bytes()).hexdigest()
    rows = []
    for position in args.positions:
        for angle in args.angles:
            for direction in args.directions:
                row = {
                    "angle": angle,
                    "direction": direction,
                    "position": position,
                    "platform": args.platform,
                    "rings": args.rings,
                    "radial_18": args.radial_18,
                    "coherent_context": args.coherent_context,
                }
                design = source(
                    angle,
                    direction,
                    position=position,
                    platform=args.platform,
                    rings=args.rings,
                    cells=RADIAL_18_CELLS,
                )
                proof = assess_part_history(
                    design, execute=execute, dependencies=dependencies
                )
                assert proof["status"] == "verified", proof
                row["source_proof"] = proof
                row["source_sha256"] = sha256(
                    design.model_dump_json().encode()
                ).hexdigest()
                from backend.core.corner_seam_placement import corner_insert_links

                links = corner_insert_links(design)
                groups = {}
                for link in links:
                    pair = tuple(
                        sorted((link.three_prime_helix_id, link.five_prime_helix_id))
                    )
                    groups.setdefault(pair, []).append(link)
                labels = {
                    h.id: h.label if h.label is not None else i
                    for i, h in enumerate(design.helices)
                }
                row["motifs"] = [
                    {
                        "helix_labels": [labels[h] for h in pair],
                        "tips_bp": [[l.three_prime_bp, l.five_prime_bp] for l in items],
                        "insert_lengths": [len(l.extra_bases) for l in items],
                    }
                    for pair, items in groups.items()
                ]
                baseline = None
                if not args.lookup_only:
                    clear_fit_cache()
                    clear_projection_cache()
                    clear_atomistic_cache()
                    clear_dependencies()
                    start = perf_counter()
                    baseline = build_atomistic_model(design)
                    row["native_seconds"] = perf_counter() - start
                    start = perf_counter()
                    row["native_screen"] = lookup_screen(design, baseline)
                    row["native_screen_seconds"] = perf_counter() - start
                library.events = []
                start = perf_counter()
                try:
                    candidate = library.build(design)
                    row["lookup_seconds"] = perf_counter() - start
                    if baseline is not None:
                        assert candidate.bonds == baseline.bonds
                    start_screen = perf_counter()
                    row["lookup_screen"] = lookup_screen(design, candidate)
                    row["lookup_screen_seconds"] = perf_counter() - start_screen
                except ValueError as error:
                    row["lookup_seconds"] = perf_counter() - start
                    row["error"] = str(error)
                    if str(error).startswith("LOOKUP_MISS: "):
                        row["missing_pairs"] = ast.literal_eval(
                            str(error).removeprefix("LOOKUP_MISS: ")
                        )
                if args.retreat and row.get("missing_pairs"):
                    from experiments.corner_endpoint_templates import (
                        NativeEndpointIndex,
                        search_templates,
                    )

                    if baseline is None:
                        raise ValueError(
                            "Endpoint search requires a native baseline; omit --lookup-only"
                        )
                    idx = NativeEndpointIndex(design, baseline)
                    templates = {
                        entry["id"]: entry["anchor"] for entry in library.entries
                    }
                    row["endpoint_search"] = []
                    missing = {tuple(sorted(v)) for v in row["missing_pairs"]}
                    for pair in idx.pairs:
                        if tuple(sorted(idx.labels[h] for h in pair)) not in missing:
                            continue
                        result = search_templates(
                            idx.candidates(pair, max_retreat=args.retreat), templates
                        )
                        row["endpoint_search"].append(
                            {"helix_labels": [idx.labels[h] for h in pair], **result}
                        )
                    row["endpoint_search_note"] = (
                        "Read-only inward retreats; anchor matches alone do not qualify insert topology or assembled placement."
                    )
                row["matches"] = list(library.events)
                row["matched_pairs"] = len(library.events)
                row["total_pairs"] = len(groups)
                rows.append(finite_metrics(row))
                payload = {
                    "implementation_sha256": provider,
                    "platform_sha256": platform_hash,
                    "table_inputs": library.input_hashes,
                    "selection_algorithm_sha256": selection_digest,
                    "table_entries": len(library.entries),
                    "cases": rows,
                    "scope": "Isolated numerical transfer; native authoring and independent source replay; cold geometry caches, warm process. No simulation qualification.",
                }
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(json.dumps(payload, indent=2, allow_nan=False))
                print(
                    json.dumps(
                        {
                            k: v
                            for k, v in row.items()
                            if k not in ("source_proof", "motifs", "matches")
                        }
                    ),
                    flush=True,
                )
    assert implementation_digest() == provider
    assert sha256(PLATFORM.read_bytes()).hexdigest() == platform_hash


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--table",
        type=Path,
        default=Path("workspace/Shared Designs/Corner Studies/HC Lookup/table-6hb"),
    )
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--platform", action="store_true")
    p.add_argument("--radial-18", action="store_true")
    p.add_argument(
        "--platform-table",
        action="store_true",
        help="Use the expanded shared platform table",
    )
    p.add_argument(
        "--coherent-context",
        action="store_true",
        help="Keep a complete geometrically matching donor together; still require whole-model screening",
    )
    p.add_argument(
        "--rings",
        type=int,
        help="Native strip with this many edge-sharing six-helix units",
    )
    p.add_argument("--retreat", type=int, default=0, choices=range(33))
    p.add_argument(
        "--lookup-only",
        action="store_true",
        help="Test matching and assembled screening without a native timing baseline",
    )
    p.add_argument("--angles", type=int, nargs="+", default=list(range(45, 91, 5)))
    p.add_argument("--directions", type=int, nargs="+", default=[0, 30])
    p.add_argument("--positions", type=int, nargs="+", default=[84])
    args = p.parse_args()
    if args.radial_18 and (args.platform or args.rings):
        p.error("--radial-18 cannot be combined with --platform or --rings")
    if args.platform_table:
        args.table = Path(
            "workspace/Shared Designs/Corner Studies/HC Lookup/table-platform"
        )
    with tempfile.TemporaryDirectory(prefix="nadoc-hc-transfer-") as scratch:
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
        run(args)
    assert not Path(scratch).exists()
