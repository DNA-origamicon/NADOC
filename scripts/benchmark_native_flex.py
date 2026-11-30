"""Compare the existing flex pipeline with a C++ PBC worker on bounded MD frames.

Read-only job inputs. Output consists of timings, hashes, and numeric differences;
no molecular structures or application analysis caches are published.
"""

from __future__ import annotations

import argparse
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from backend.core.models import Design
from backend.core.md_trajectory import _build_playback_ctx
from backend.core.md_flex_stream import _empty, _add, _render, _average
from scripts.native_flex_worker import NativeFlexWorker


def full_worker_trials(ctx_args, selection, worker_path, scratch, repeats):
    """Include real preview, checkpoint, yield and result assembly behavior."""
    from backend.core.md_flex_stream import calculate_flex

    class Progress:
        def __init__(self):
            self.previews = 0

        def __call__(self, *_args):
            pass

        def publish(self, *_args):
            self.previews += 1

    rows, expected, max_error = [], None, 0.0
    for repeat in range(repeats):
        for engine in ("python", "cpp") if repeat % 2 == 0 else ("cpp", "python"):
            checkpoint = Path(scratch) / f"{repeat}-{engine}.npz"
            progress = Progress()
            started = time.perf_counter()
            worker_context = (
                NativeFlexWorker(worker_path) if engine == "cpp" else nullcontext(None)
            )
            with worker_context as worker:
                patched = (
                    patch(
                        "backend.core.atomistic_to_nadoc.reassemble_to_posed_reference",
                        worker.reassemble,
                    )
                    if worker
                    else nullcontext()
                )
                with (
                    patched,
                    patch(
                        "backend.core.md_flex_stream._checkpoint_path",
                        return_value=checkpoint,
                    ),
                ):
                    result = calculate_flex.__wrapped__(
                        *ctx_args, frame_range=selection, progress=progress
                    )
            elapsed = time.perf_counter() - started
            if (
                not result["ready"]
                or result["rmsf"]["n_frames"]
                != selection["end"] - selection["start"] + 1
            ):
                raise AssertionError("incomplete full-worker result")
            numeric = np.array(
                [
                    number
                    for row in result["rmsf"]["positions"]
                    for number in [
                        *row["backbone_position"],
                        row["nx"],
                        row["ny"],
                        row["nz"],
                        row["rmsf"],
                        *row.get("base_position", []),
                    ]
                ]
                + result["average"]["atomistic"]
            )
            if expected is None:
                expected = numeric
            np.testing.assert_allclose(numeric, expected, rtol=1e-10, atol=1e-10)
            max_error = max(max_error, float(np.max(np.abs(numeric - expected))))
            if not checkpoint.is_file():
                raise AssertionError("checkpoint was not written")
            rows.append(
                dict(
                    engine=engine,
                    repeat=repeat,
                    seconds=elapsed,
                    publications=progress.previews,
                )
            )
            checkpoint.unlink()
    return dict(
        measurements=rows,
        max_absolute_output_error=max_error,
        medians={
            engine: float(
                np.median([r["seconds"] for r in rows if r["engine"] == engine])
            )
            for engine in ("python", "cpp")
        },
    )


def identity(path):
    stat = path.stat()
    return dict(path=str(path.resolve()), size=stat.st_size, mtime_ns=stat.st_mtime_ns)


def compare(expected, actual):
    errors = {}
    for key, value in expected.items():
        np.testing.assert_allclose(
            actual[key], value, rtol=1e-10, atol=1e-10, err_msg=key
        )
        errors[key] = (
            float(
                np.max(
                    np.abs(
                        np.asarray(actual[key], dtype=float)
                        - np.asarray(value, dtype=float)
                    )
                )
            )
            if value.size
            else 0.0
        )
    return errors


def main():
    # This earlier benchmark isolates arithmetic, including before/after I/O work.
    # Never populate a source job's persistent prefix cache from this harness.
    os.environ["NADOC_MD_PREFIX_CACHE"] = "0"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("--worker", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--frames", type=int, default=200)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if not 1 <= args.frames <= 500 or not 1 <= args.repeats <= 10:
        parser.error("choose 1–500 frames and 1–10 repeats")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    job = json.loads((args.job / "job.json").read_text())
    run = args.job / job["package_subdir"]
    stem = job["name_stem"]
    psf, pdb = run / f"{stem}.psf", run / f"{stem}.pdb"
    paths = [
        run / "output" / f"{segment['name']}.dcd"
        for segment in job["segments"]
        if not segment.get("skipped")
    ]
    if not paths or any(not p.is_file() for p in paths):
        raise ValueError("all selected job segments must have local DCDs")
    sources = [args.job / "job.json", args.job / "design.json", psf, pdb, *paths]
    before = [identity(p) for p in sources]
    design = Design.model_validate_json((args.job / "design.json").read_text())
    report = dict(
        job_id=job["job_id"],
        design=job["design_name"],
        cluster=job.get("cluster_name"),
        sources=before,
        platform=platform.platform(),
        python=sys.version,
        numpy=np.__version__,
        worker_sha256=hashlib.sha256(args.worker.read_bytes()).hexdigest(),
        source_sha256={
            str(path): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (
                Path(__file__),
                Path("scripts/native_flex_worker.py"),
                Path("native/trajectory_flex/worker.cpp"),
                Path("backend/core/md_flex_stream.py"),
                Path("backend/core/md_trajectory.py"),
                Path("backend/core/atomistic_to_nadoc.py"),
                args.job / "design.json",
            )
        },
        scope="hybrid flex pipeline: C++ pose-first PBC; existing Python reader, sequential alignment, statistics and formatting",
        measurements=[],
        max_absolute_state_errors={},
    )
    with tempfile.TemporaryDirectory(
        dir=args.output.parent, prefix="flex-scratch-"
    ) as scratch:
        with patch.dict(
            os.environ, {"NADOC_MD_PLAYBACK_CACHE_DIR": str(Path(scratch) / "tables")}
        ):
            t = time.perf_counter()
            ctx = _build_playback_ctx(psf, paths, pdb, design)
            report["cold_metadata_setup_seconds"] = time.perf_counter() - t
        reader = ctx["dcd_prefix"]
        count = min(args.frames, ctx["n_frames"])
        indices = list(range(ctx["n_frames"] - count, ctx["n_frames"]))
        report.update(
            total_frames=ctx["n_frames"],
            frame_indices_zero_based=indices,
            bases=len(ctx["p_order"]),
            heavy_atoms=len(ctx["atom_meta"]),
        )
        original_read = reader.frame
        reference_state = None
        memory = {}
        try:
            for mode in ("file", "memory"):
                if mode == "memory":
                    t = time.perf_counter()
                    memory = {i: original_read(i) for i in indices}
                    report["memory_preload_seconds"] = time.perf_counter() - t
                    digest = hashlib.sha256()
                    for xyz, dimensions in memory.values():
                        digest.update(xyz.tobytes())
                        if dimensions is not None:
                            digest.update(dimensions.tobytes())
                    report["selected_raw_frames_sha256"] = digest.hexdigest()
                    report["memory_preload_bytes"] = sum(
                        x.nbytes + (d.nbytes if d is not None else 0)
                        for x, d in memory.values()
                    )
                for repeat in range(args.repeats):
                    for engine in (
                        ("python", "cpp") if repeat % 2 == 0 else ("cpp", "python")
                    ):
                        last = [None, None]

                        def read(index):
                            if index != last[0]:
                                last[:] = [
                                    index,
                                    memory[index]
                                    if mode == "memory"
                                    else original_read(index),
                                ]
                            return last[1]

                        reader.frame = read
                        ctx["R_prev"], ctx["prev_frame_idx"] = None, -999
                        state, reference = _empty(ctx), {}
                        t = time.perf_counter()
                        worker_context = (
                            NativeFlexWorker(args.worker)
                            if engine == "cpp"
                            else nullcontext(None)
                        )
                        with worker_context as worker:
                            patched = (
                                patch(
                                    "backend.core.atomistic_to_nadoc.reassemble_to_posed_reference",
                                    worker.reassemble,
                                )
                                if worker
                                else nullcontext()
                            )
                            with patched:
                                loop_start = time.perf_counter()
                                for index in indices:
                                    _add(ctx, state, index, reference)
                                loop_time = time.perf_counter() - loop_start
                                render_start = time.perf_counter()
                                result = dict(
                                    rmsf=_render(ctx, state, reference),
                                    average=_average(ctx, state),
                                )
                                render_time = time.perf_counter() - render_start
                        total = time.perf_counter() - t
                        # Sufficient statistics compare every mapped base, terminus,
                        # normal, ring center and heavy atom; also check final RMSF.
                        checked = {
                            **state,
                            "rmsf": np.array(
                                [p["rmsf"] for p in result["rmsf"]["positions"]]
                            ),
                        }
                        if reference_state is None:
                            reference_state = {k: v.copy() for k, v in checked.items()}
                        errors = compare(reference_state, checked)
                        for key, error in errors.items():
                            report["max_absolute_state_errors"][key] = max(
                                error, report["max_absolute_state_errors"].get(key, 0)
                            )
                        row = dict(
                            mode=mode,
                            repeat=repeat,
                            engine=engine,
                            loop_seconds=loop_time,
                            formatting_seconds=render_time,
                            total_seconds=total,
                        )
                        report["measurements"].append(row)
                        print(json.dumps(row), flush=True)
        finally:
            reader.frame = original_read
            reader.close()
        segments = [
            (segment["name"], segment.get("stage", ""), path)
            for segment, path in zip(
                [s for s in job["segments"] if not s.get("skipped")], paths
            )
        ]
        with patch.dict(
            os.environ, {"NADOC_MD_PLAYBACK_CACHE_DIR": str(Path(scratch) / "tables")}
        ):
            report["full_worker"] = full_worker_trials(
                (psf, segments, pdb, design),
                dict(start=indices[0] + 1, end=indices[-1] + 1, interval=1),
                args.worker,
                scratch,
                args.repeats,
            )
        report["sources_unchanged"] = before == [identity(p) for p in sources]
        if not report["sources_unchanged"]:
            raise RuntimeError("source metadata changed during benchmark")
        report["medians"] = {
            mode: {
                engine: float(
                    np.median(
                        [
                            r["total_seconds"]
                            for r in report["measurements"]
                            if r["mode"] == mode and r["engine"] == engine
                        ]
                    )
                )
                for engine in ("python", "cpp")
            }
            for mode in ("file", "memory")
        }
        args.output.write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report["medians"], indent=2))


if __name__ == "__main__":
    main()
