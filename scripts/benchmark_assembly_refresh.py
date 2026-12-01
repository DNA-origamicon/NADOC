"""Read-only paired transport metrics from an existing part; no structures written.

The batch workload repeats its cached display payload under distinct source keys
to isolate transfer/encoding scale. It is not an authored assembly or an app timer.
"""
import argparse
import gc
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time
from unittest.mock import patch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--part", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=21)
    args = parser.parse_args()
    if args.samples < 3:
        parser.error("At least three samples required")
    from backend.core.models import Design
    from backend.core.design_geometry import _geometry_for_design, _compact_geometry_from_nucleotides
    from backend.core import native_geometry_binary as binary
    from backend.core import _geometry_columns_native as native
    classify = native.classify
    raw = args.part.read_bytes()
    design = Design.model_validate_json(raw)
    records = _geometry_for_design(design, measured_positioning=True, junction_balance=True)
    payload = {"nucleotides_compact": _compact_geometry_from_nucleotides(records)}
    samples = []

    def paired(operation, before, after, compare=True, **context):
        expected, actual = before(), after()
        if compare:
            assert expected == actual, operation
        times = {"baseline": [], "candidate": []}
        for i in range(args.samples):
            order = [("baseline", before), ("candidate", after)]
            for label, fn in order if i % 2 else reversed(order):
                start = time.perf_counter()
                fn()
                times[label].append((time.perf_counter() - start) * 1000)
        samples.append({"operation": operation, "boundary": "warm CPU component; excludes HTTP/browser/GPU",
                        **context, "exact_bytes": compare,
                        "bytes": {"baseline": len(expected), "candidate": len(actual)},
                        "samples_ms": times,
                        "median_ms": {k: statistics.median(v) for k, v in times.items()},
                        "p95_ms": {k: sorted(v)[math.ceil(.95 * len(v)) - 1] for k, v in times.items()}})

    def encode(native, value=payload):
        with patch.object(binary, "_classify_column", classify if native else None):
            return binary.pack_geometry_binary(value)

    paired("geometry.encode_ndgb", lambda: encode(False), lambda: encode(True), nucleotides=len(records))
    def batch(count):
        return {"sources": {str(i): payload for i in range(count)},
                "instances": {str(i): str(i) for i in range(count)}, "errors": {}}
    whole, selected = batch(12), batch(3)
    assert all(selected["sources"][key] == whole["sources"][key] for key in selected["sources"])
    paired("assembly.partial_batch_encode", lambda: encode(False, whole), lambda: encode(True, selected),
           compare=False, available_sources=12, requested_sources=3, selected_payloads_equal=True)
    assert args.part.read_bytes() == raw, "Source changed during read-only benchmark"
    result = {"schema": 1, "captured_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
              "platform": platform.platform(), "python": platform.python_version(),
              "command": sys.argv, "gc_enabled": gc.isenabled(),
              "native_binary_sha256": hashlib.sha256(Path(native.__file__).read_bytes()).hexdigest(),
              "cpu": next((line.split(":", 1)[1].strip() for line in (Path('/proc/cpuinfo').read_text().splitlines() if Path('/proc/cpuinfo').exists() else [])
                           if line.startswith('model name')), platform.processor()),
              "input_sha256": hashlib.sha256(raw).hexdigest(), "source_unchanged": True,
              "code_sha256": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in [
                  Path(__file__), Path('native/desktop/geometry_columns.cpp'), Path(binary.__file__)]},
              "scope": "Existing part display data. Synthetic cached-source transport workload; no authored assembly or end-to-end claim.",
              "metrics": samples}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    for row in samples:
        print(row['operation'], row['median_ms'], row['bytes'])


if __name__ == "__main__":
    main()
