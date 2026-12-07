"""Prepare production Corner machine-code caches using an existing saved part.

No authoring, alternative geometry, or saved molecular output. Run with the same
Python/runtime/cache location as the backend, before interactive use. Coverage is
limited to the kernel signatures exercised by the supplied part.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
from time import perf_counter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", type=Path)
    parser.add_argument("--cache-dir", type=Path)
    args = parser.parse_args()
    if args.cache_dir is not None:
        args.cache_dir.mkdir(parents=True, exist_ok=True)
        os.environ["NUMBA_CACHE_DIR"] = str(args.cache_dir.resolve())
    started = perf_counter()
    import numba
    import numpy
    import orjson
    from numba.core.registry import CPUDispatcher
    from backend.core.models import Design
    from backend.core.design_geometry import _positions_for_design
    imported = perf_counter()
    raw = args.part.read_bytes()
    design = Design.from_json(raw.decode())
    before = design.model_dump_json()
    loaded = perf_counter()
    geometry = _positions_for_design(design)
    finished = perf_counter()
    digest = hashlib.sha256(orjson.dumps(geometry, option=orjson.OPT_SERIALIZE_NUMPY)).hexdigest()
    kernels = []
    for module_name, module in sorted(list(sys.modules.items())):
        if not module_name.startswith("backend.core.corner") or module is None:
            continue
        for name, value in sorted(vars(module).items()):
            if isinstance(value, CPUDispatcher) and value.__module__ == module_name and value.signatures:
                kernels.append({"function": f"{module_name}.{name}",
                                "signatures": [str(sig) for sig in value.signatures],
                                "disk_cache_hits": sum(getattr(value, "_cache_hits", {}).values()),
                                "disk_cache_misses": sum(getattr(value, "_cache_misses", {}).values())})
    if not kernels:
        raise RuntimeError("Input did not exercise Corner kernels; no preparation claimed")
    assert design.model_dump_json() == before and args.part.read_bytes() == raw
    print(json.dumps({"schema": 1, "operation": "corner.posed_display",
                      "source_sha256": hashlib.sha256(raw).hexdigest(), "source_unchanged": True,
                      "display_sha256": digest, "imports_seconds": imported-started,
                      "decode_seconds": loaded-imported, "geometry_seconds": finished-loaded,
                      "python": platform.python_version(), "numba": numba.__version__, "numpy": numpy.__version__,
                      "kernels": kernels, "cache_dir": os.environ.get("NUMBA_CACHE_DIR", "Numba default per-module cache"),
                      "scope": "Existing posed part; production calculation unchanged; no straight view, HTTP or renderer."}))


if __name__ == "__main__":
    main()
