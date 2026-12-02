"""Read-only surface benchmark: isolated process RSS, timing and wire digest.

Run each sample in a fresh process through `just validate-safe`. A baseline
directory contains pre-change surface.py, surface_tiled.py, surface_remesh.py
and oxdna_health.py sources, never a generated molecular structure.
"""

import argparse
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--detail", default="chimerax", choices=["fine", "chimerax"])
    args = parser.parse_args()
    os.environ["NADOC_SURFACE_GPU"] = "0"
    import backend.core

    if args.baseline:
        for name in ("surface", "surface_tiled", "surface_remesh", "oxdna_health"):
            spec = importlib.util.spec_from_file_location(
                f"backend.core.{name}", args.baseline / f"{name}.py"
            )
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            setattr(backend.core, name, module)
            spec.loader.exec_module(module)

    from backend.api.routes_display_geometry import _build_design_surface_mesh
    from backend.core.models import Design
    from backend.core.surface import _stamp_spheres, surface_to_json
    from backend.core.oxdna_health import pack_surface_bin
    from backend.core.surface_progress import reporting

    warm_start = time.perf_counter()
    _stamp_spheres(np.zeros((5, 5, 5), bool), np.array([[2, 2, 2]]), 1.0)
    if not args.baseline and args.detail == "chimerax":
        from backend.core.surface_kernels import refine_faces
        from backend.core.surface_remesh import _edge_table, _normals

        _stamp_spheres(
            np.zeros((5, 5, 5), bool), np.array([[2, 2, 2]]), 1.0, compiled=True
        )
        refine_faces(np.array([[0, 1, 2]]), np.array([[3, 4, 5]]))
        _edge_table(np.array([[0, 1, 2]]))
        _normals(np.zeros((3, 3)), np.array([[0, 1, 2]]))
    warm_seconds = time.perf_counter() - warm_start
    source = Path("tests/fixtures/voltroncore_surface_input.json.gz")
    with gzip.open(source, "rt") as stream:
        design = Design.model_validate(json.load(stream))
    source_root = args.baseline or Path("backend/core")
    source_hashes = {
        name: hashlib.sha256((source_root / f"{name}.py").read_bytes()).hexdigest()
        for name in ("surface", "surface_tiled", "surface_remesh", "oxdna_health")
    }
    if not args.baseline:
        source_hashes["surface_kernels"] = hashlib.sha256(
            Path("backend/core/surface_kernels.py").read_bytes()
        ).hexdigest()
    memory_stages = []

    def memory_checkpoint(event):
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
        if not memory_stages or peak > memory_stages[-1]["peak_rss_mib"] + 64:
            memory_stages.append(dict(event, peak_rss_mib=peak))

    start = time.perf_counter()
    with reporting(memory_checkpoint):
        mesh = _build_design_surface_mesh(design, 0.2, 0.06, 1.3, 15, args.detail)
    generated = time.perf_counter()
    mesh_peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    payload = pack_surface_bin(surface_to_json(mesh, design, array_payload=True))
    packed = time.perf_counter()
    result = dict(
        baseline=str(args.baseline) if args.baseline else None,
        detail=args.detail,
        cpu_only=True,
        probe_nm=0.06,
        input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        source_sha256=source_hashes,
        warmup_s=warm_seconds,
        mesh_s=generated - start,
        pack_s=packed - generated,
        total_s=packed - start,
        peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        mesh_peak_rss_mib=mesh_peak,
        memory_stages=memory_stages,
        vertices=len(mesh.vertices),
        faces=len(mesh.faces),
        payload_bytes=len(payload),
        payload_sha256=hashlib.sha256(payload).hexdigest(),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
