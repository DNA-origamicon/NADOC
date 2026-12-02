"""Bounded cold/warm flex comparison with exact source-specific cache eviction.

Only the selected DCD pages and benchmark-owned compact cache are evicted from
Linux's page cache (advisory); no global cache flushing or source writes.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager, nullcontext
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
from backend.core.md_flex_stream import calculate_flex
from scripts.native_flex_worker import NativeFlexWorker


@contextmanager
def sequential(ctx, _indices):
    """The pre-change single-frame reuse behavior, without read-ahead."""
    original = ctx["dcd_prefix"]

    class Current:
        last_index = None
        value = None

        def frame(self, index):
            if index != self.last_index:
                self.value = original.frame(index)
                self.last_index = index
            return self.value

    ctx["dcd_prefix"] = Current()
    try:
        yield
    finally:
        ctx["dcd_prefix"] = original


def identity(path):
    stat = path.stat()
    return [str(path.resolve()), stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns]


def io_counts():
    return {
        k: int(v)
        for k, v in (
            line.split(":") for line in Path("/proc/self/io").read_text().splitlines()
        )
    }


def evict(reader, indices, compact):
    """Evict full pages covering only the requested coordinate/cell reads."""
    page = os.sysconf("SC_PAGESIZE")
    for index in indices:
        part = int(np.searchsorted(reader.ends, index, side="right"))
        first = 0 if part == 0 else int(reader.ends[part - 1])
        r = reader.readers[part]
        base = r.frame_start + (index - first) * r.frame_bytes
        spans = [(base, r.cell_record_bytes)] if r.cell_record_bytes else []
        spans += [
            (
                base + r.cell_record_bytes + axis * r.coord_record_bytes + 4,
                r.prefix_atoms * 4,
            )
            for axis in range(3)
        ]
        for offset, length in spans:
            start = offset // page * page
            end = (offset + length + page - 1) // page * page
            os.posix_fadvise(r.fd, start, end - start, os.POSIX_FADV_DONTNEED)
    for path in compact.glob("*.npz"):
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)  # allow our newly written cache pages to be evicted
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        finally:
            os.close(fd)


def run(args, inputs, design, selection, scratch, mode, cold):
    psf, pdb, segments = inputs
    use_cache = mode.startswith("compact") or mode == "build"
    compact = Path(scratch) / "prefix"
    env = {
        "NADOC_MD_PREFIX_CACHE": "1" if use_cache else "0",
        "NADOC_MD_PREFIX_CACHE_DIR": str(compact),
        "NADOC_MD_PLAYBACK_CACHE_DIR": str(Path(scratch) / "tables"),
    }
    with patch.dict(os.environ, env):
        setup_start = time.perf_counter()
        ctx = _build_playback_ctx(psf, [s[2] for s in segments], pdb, design)
        setup = time.perf_counter() - setup_start
        reader = ctx["dcd_prefix"]
        raw_reads = []
        for r in reader.readers:
            raw = getattr(r, "reader", r)
            original = raw.frame

            def counted(i, original=original):
                raw_reads.append(i)
                return original(i)

            raw.frame = counted
        indices = range(selection["start"] - 1, selection["end"])
        if cold:
            evict(reader, indices, compact)
        checkpoint = Path(scratch) / f"{mode}-checkpoint.npz"
        checkpoint.unlink(missing_ok=True)
        publications = []

        def progress(*_args):
            pass

        progress.publish = lambda *row: publications.append(row[1:4])
        before = io_counts()
        started = time.perf_counter()
        worker_context = (
            NativeFlexWorker(args.worker)
            if mode == "compact_cpp"
            else nullcontext(None)
        )
        try:
            with worker_context as worker:
                operation = (
                    patch(
                        "backend.core.atomistic_to_nadoc.reassemble_to_posed_reference",
                        worker.reassemble,
                    )
                    if worker
                    else nullcontext()
                )
                ahead = (
                    patch("backend.core.md_read_ahead.read_ahead", sequential)
                    if mode in ("original", "compact_sequential")
                    else nullcontext()
                )
                with (
                    operation,
                    ahead,
                    patch(
                        "backend.core.md_trajectory._build_playback_ctx",
                        return_value=ctx,
                    ),
                    patch(
                        "backend.core.md_flex_stream._checkpoint_path",
                        return_value=checkpoint,
                    ),
                ):
                    result = calculate_flex.__wrapped__(
                        psf,
                        segments,
                        pdb,
                        design,
                        frame_range=selection,
                        progress=progress,
                    )
        finally:
            reader.close()
        elapsed = time.perf_counter() - started
        after = io_counts()
        numeric = np.array(
            [
                v
                for row in result["rmsf"]["positions"]
                for v in [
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
        assert result["ready"] and result["rmsf"]["n_frames"] == len(indices)
        cache_stats = {
            k: sum(getattr(r, "stats", {}).get(k, 0) for r in reader.readers)
            for k in ("source_reads", "cache_hits", "block_reads", "block_writes")
        }
        row = dict(
            mode=mode,
            cold=cold,
            seconds=elapsed,
            metadata_setup_seconds=setup,
            source_frame_reads=len(raw_reads),
            io_delta={k: after[k] - before[k] for k in before},
            cache_stats=cache_stats,
            publications=publications,
            compact_bytes=sum(p.stat().st_size for p in compact.glob("*.npz")),
        )
        checkpoint.unlink(missing_ok=True)
        return row, numeric


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--frames", type=int, default=200)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if not 1 <= args.frames <= 500 or not 1 <= args.repeats <= 5:
        parser.error("choose 1–500 frames and 1–5 repeats")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    job = json.loads((args.job / "job.json").read_text())
    run_dir = args.job / job["package_subdir"]
    stem = job["name_stem"]
    psf, pdb = run_dir / f"{stem}.psf", run_dir / f"{stem}.pdb"
    segments = [
        (s["name"], s.get("stage", ""), run_dir / "output" / f"{s['name']}.dcd")
        for s in job["segments"]
        if not s.get("skipped")
    ]
    sources = [
        args.job / "job.json",
        args.job / "design.json",
        psf,
        pdb,
        *(s[2] for s in segments),
    ]
    before = [identity(p) for p in sources]
    design = Design.model_validate_json((args.job / "design.json").read_text())
    from backend.core.dcd_fast import read_layout

    total = sum(read_layout(s[2]).n_frames for s in segments)
    selection = dict(start=max(1, total - args.frames + 1), end=total, interval=1)
    report = dict(
        job_id=job["job_id"],
        selection=selection,
        source_identity=before,
        platform=platform.platform(),
        numpy=np.__version__,
        cold_method="POSIX_FADV_DONTNEED on selected DCD pages and benchmark-owned compact blocks; device caches uncontrolled",
        measurements=[],
        max_output_error=0.0,
        code_sha256={},
        worker_sha256=hashlib.sha256(args.worker.read_bytes()).hexdigest()
        if args.worker
        else None,
    )
    for path in map(
        Path,
        [
            __file__,
            "backend/core/md_prefix_cache.py",
            "backend/core/md_playback_context.py",
            "backend/core/md_read_ahead.py",
            "backend/core/md_flex_stream.py",
            "backend/core/md_trajectory.py",
            "backend/core/atomistic_to_nadoc.py",
        ],
    ):
        report["code_sha256"][str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    reference = None
    with tempfile.TemporaryDirectory(
        prefix="flex-io-", dir=args.output.parent
    ) as scratch:
        modes = ["original", "read_ahead", "compact_sequential", "compact"] + (
            ["compact_cpp"] if args.worker else []
        )
        # A true cache-miss pass measures the one-time build cost separately.
        row, reference = run(
            args, (psf, pdb, segments), design, selection, scratch, "original", True
        )
        report["initial_original"] = row
        print(json.dumps(row), flush=True)
        row, values = run(
            args, (psf, pdb, segments), design, selection, scratch, "build", True
        )
        np.testing.assert_array_equal(values, reference)
        report["cache_build"] = row
        print(json.dumps(row), flush=True)
        for cold in (True, False):
            for repeat in range(args.repeats):
                order = modes[repeat % len(modes) :] + modes[: repeat % len(modes)]
                for mode in order:
                    row, values = run(
                        args,
                        (psf, pdb, segments),
                        design,
                        selection,
                        scratch,
                        mode,
                        cold,
                    )
                    np.testing.assert_allclose(
                        values, reference, rtol=1e-10, atol=1e-10
                    )
                    error = float(np.max(np.abs(values - reference)))
                    if mode != "compact_cpp":
                        np.testing.assert_array_equal(values, reference)
                    report["max_output_error"] = max(report["max_output_error"], error)
                    row.update(repeat=repeat, max_output_error=error)
                    report["measurements"].append(row)
                    print(json.dumps(row), flush=True)
        report["sources_unchanged"] = before == [identity(p) for p in sources]
        assert report["sources_unchanged"]
        report["medians"] = {
            label: {
                mode: float(
                    np.median(
                        [
                            r["seconds"]
                            for r in report["measurements"]
                            if r["mode"] == mode and r["cold"] == cold
                        ]
                    )
                )
                for mode in modes
            }
            for label, cold in [("cold", True), ("warm", False)]
        }
        args.output.write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report["medians"], indent=2))


if __name__ == "__main__":
    main()
