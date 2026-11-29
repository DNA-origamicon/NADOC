"""One low-priority process: lookup, assembled screen, bounded refinement."""

import os
import pickle
import struct
from multiprocessing.shared_memory import SharedMemory
from pathlib import Path
from dataclasses import asdict
from time import monotonic

import orjson
from backend.api.part_verification_worker import VerificationWorker, _BoundedInput


def evaluate(design, key):
    from backend.library.corner_runtime_store import save, load
    from backend.api.corner_background_geometry import geometry
    from experiments.corner_lookup_fast import FastLookup
    from experiments.corner_lookup import lookup_screen, LookupNeedsNativeFit
    from experiments.corner_lookup_repair import repair
    from backend.core.atomistic import build_atomistic_model

    start = monotonic()
    table = Path(__file__).resolve().parents[1] / "library/corner_tables/square-v1"
    provenance = {"method": "native", "table": None}
    try:
        lookup = FastLookup(root=table, donors=table / "no-donors")
        model = lookup.build(design)
        provenance = {
            "method": "exact-lookup",
            "table": lookup.input_hashes,
            "matches": lookup.events,
        }
    except ValueError as error:
        if not isinstance(error, LookupNeedsNativeFit) and not str(error).startswith("LOOKUP_MISS:"):
            raise
        save(
            key,
            {
                "status": "refining",
                "geometry": (load(key) or {}).get("geometry"),
                "detail": ("Additional strand geometry requires native fitting."
                           if isinstance(error, LookupNeedsNativeFit)
                           else "No exact compatible lookup; fitting corner geometry."),
                "elapsed_seconds": monotonic() - start,
            },
        )
        model = build_atomistic_model(design)
    preview = geometry(design, model)
    save(
        key,
        {
            "status": "checking",
            "geometry": preview,
            "provenance": provenance,
            "detail": (
                "Lookup placement found. "
                if provenance["method"] == "exact-lookup"
                else "Placement fitted. "
            )
            + "Checking contacts, rings, bonds and angles.",
            "elapsed_seconds": monotonic() - start,
        },
    )
    screen = lookup_screen(design, model)
    if not screen["passed"]:
        save(
            key,
            {
                "status": "refining",
                "geometry": preview,
                "provenance": provenance,
                "detail": "Refining corner geometry after a failed check.",
                "elapsed_seconds": monotonic() - start,
            },
        )
        # A native fit is an alternative to incompatible assembled lookup seams.
        if provenance["method"] == "exact-lookup":
            model = build_atomistic_model(design)
            provenance["fallback"] = "native"
        model, events = repair(design, model)
        provenance["repair_events"] = events
        screen = lookup_screen(design, model)
    value = {
        "status": "validated" if screen["passed"] else "issues",
        "geometry": geometry(design, model),
        "screen": screen,
        "provenance": provenance,
        "elapsed_seconds": monotonic() - start,
        "detail": "Corner geometry checked."
        if screen["passed"]
        else "Corner geometry needs review; automatic refinement did not clear every issue.",
    }
    if screen["passed"]:
        value["model"] = asdict(model)
    save(key, value)
    return {"status": "verified", "issues": [], "corner_status": value["status"]}


def _run(input_name, input_size, output_name):
    for name in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        os.environ[name] = "1"
    os.environ["NADOC_CORNER_WORKER"] = "1"
    if hasattr(os, "nice"):
        os.nice(5)
    source, output = SharedMemory(name=input_name), SharedMemory(name=output_name)
    try:
        design, key = pickle.loads(source.buf[:input_size])
        try:
            result = evaluate(design, key)
        except Exception as error:
            from backend.library.corner_runtime_store import save, load

            try:
                save(
                    key,
                    {
                        **(load(key) or {}),
                        "status": "issues",
                        "detail": str(error)[:2048],
                    },
                )
            except Exception:
                pass  # Parent receives the bounded error even if persistence failed.
            result = {"status": "failed", "issues": [{"detail": str(error)[:2048]}]}
        encoded = orjson.dumps(result)
        output.buf[4 : 4 + len(encoded)] = encoded
        struct.pack_into("!I", output.buf, 0, len(encoded))
    finally:
        source.close()
        output.close()


class CornerBackgroundWorker(VerificationWorker):
    def __init__(self, design, key):
        stream = _BoundedInput(16 * 1024**2)
        pickle.dump((design, key), stream, protocol=pickle.HIGHEST_PROTOCOL)
        self._initialize_input(
            (stream.getvalue(),),
            _target=_run,
            _result_limit=16384,
            _name="nadoc-corner-background",
        )
