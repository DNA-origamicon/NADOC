"""Compare empty versus populated machine-code caches in fresh backend processes.

Each pair shares only Numba disk cache. Geometry/fit/projection results are never
shared across processes. Retain measurements only; verify exact display hashes.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
from time import perf_counter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", type=Path)
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("samples must be positive")
    from scripts.run_deformation_history_e2e import storage_parent
    parent = storage_parent()
    rows = []
    raw = args.part.read_bytes()
    for sample in range(args.samples):
        with tempfile.TemporaryDirectory(prefix="corner-code-benchmark-", dir=parent) as root:
            for condition in ("empty_code_cache", "prepared_code_cache"):
                started = perf_counter()
                run = subprocess.run([sys.executable, "-m", "scripts.prepare_corner_kernels",
                    str(args.part.resolve()), "--cache-dir", str(Path(root)/"numba")],
                    env={**os.environ, "NADOC_DISABLE_SESSION_CACHE": "1",
                         "NADOC_DISPLAY_CACHE_DIR": str(Path(root)/condition),
                         "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"},
                    capture_output=True, text=True, check=True, timeout=300)
                result = json.loads(run.stdout.splitlines()[-1])
                result.update(condition=condition, sample=sample+1, process_seconds=perf_counter()-started)
                result.pop("cache_dir")
                rows.append(result)
                print(condition, result["geometry_seconds"], flush=True)
        assert not Path(root).exists()
        assert rows[-1]["display_sha256"] == rows[-2]["display_sha256"], "Display output changed"
        assert args.part.read_bytes() == raw
    def summary(condition):
        values = [row["geometry_seconds"]*1000 for row in rows if row["condition"] == condition]
        return {"samples_ms": values, "median_ms": statistics.median(values),
                "p95_ms": sorted(values)[math.ceil(.95*len(values))-1]}
    result = {"schema": 1, "operation": "corner.posed_display", "platform": platform.platform(),
              "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
              "source_sha256": hashlib.sha256(raw).hexdigest(), "display_exact": True,
              "scope": "Fresh processes; first call with empty/prepared Numba disk cache. Code preparation shifts compilation before interaction, not faster steady-state fitting. Cold always precedes warm; OS cache/order effects remain. No HTTP, straight view or rendering.",
              "code_sha256": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in
                  [Path(__file__), Path('scripts/prepare_corner_kernels.py')]},
              "summary": {c: summary(c) for c in ("empty_code_cache", "prepared_code_cache")}, "rows": rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    main()
