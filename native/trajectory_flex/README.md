# Experimental compiled flex worker

A C++17 executable for the pose-first periodic-image reconstruction used by MD
flex maps. It implements `atomistic_to_nadoc.reassemble_to_posed_reference`,
including circular centroid, proper Kabsch fits, inlier refinement, whole-strand
median image shifts, snap masks, and the unchanged/translated/posed candidate
selection with the existing 1e-9 tie threshold. It uses LAPACK for 3×3 SVDs.

This is an isolated **hybrid benchmark**, not a complete native flex implementation
or an enabled application backend. Python still reads DCDs, unwraps strands,
maintains sequential alignment, extracts bases/termini/atoms, accumulates RMSF,
and handles previews/checkpoints/results. The benchmark temporarily substitutes
only the PBC operation in its own process. No application source dispatch changes.
No relaxed geometry or authored design is produced or promoted.

## Build and compare

Run from the repository root. Requires a Linux little-endian host, a C++17
compiler, CMake, and a compatible LP64 LAPACK runtime. Choose development storage
according to the repository's local scratch policy before creating artifacts.

```sh
just validate-safe cmake -S native/trajectory_flex \
  -B .development-artifacts/compiled-flex/build -DCMAKE_BUILD_TYPE=Release
just validate-safe cmake --build .development-artifacts/compiled-flex/build --parallel 1
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 just validate-safe \
  .venv/bin/python scripts/benchmark_native_flex.py JOB_DIRECTORY \
  --worker .development-artifacts/compiled-flex/build/nadoc_flex_worker \
  --output .development-artifacts/compiled-flex/comparison.json \
  --frames 200 --repeats 5
```

The driver selects the last 200 consecutive frames (maximum permitted: 500),
alternates engine order, and reports file-backed and memory-resident core timings.
It separately exercises the actual uncached `calculate_flex` function, including
its 32-frame tail preview, final chronological pass, checkpoint writes, 10 ms
chunk yields, and result formatting. Source job caches are never used or written.
Metadata tables and checkpoints go to a temporary directory beside the report,
removed on success or failure. The final 200-frame statistics do not double-count
the preview. No HTTP, UI drawing, admission queue, or result-cache hit is timed.

Cold metadata construction is reported separately; steady-state timings reuse
those tables. File-backed repeats normally benefit from the operating system's
file cache. The driver does not flush global disk caches. Memory mode explicitly
loads the selected DNA prefixes and reports its time and size separately.

Every trial compares all accumulation arrays and final RMSF; full-worker trials
also compare final backbone/normal/base-center and atomistic outputs. The report
records source file sizes/mtimes, selected raw-frame SHA-256, code/executable
SHA-256, frame indices, every timing, and numerical errors. It checks source
identities again on completion. The entire DCD is not hashed or read.

```sh
NADOC_FLEX_TEST_WORKER="$PWD/.development-artifacts/compiled-flex/build/nadoc_flex_worker" \
  just test-focused tests/test_native_flex_worker.py
```

Tests cover 120 randomized parity cases, process cleanup, invalid arrays, truncated
protocol messages, and excessive request sizes. Without an explicit binary, the
fixture builds a temporary worker on supported Linux hosts; other hosts skip.

## Private prototype protocol

One persistent subprocess per trial; binary pipes avoid JSON coordinates. Trusted
adapter input only, not a network service. Each request contains little-endian
uint32 `N`, then float64 box[3], equilibrium centroid[3], input[N,3],
equilibrium[N,3], then uint8 rigid[N], snap[N], strand-start[N]. The response is
float64 corrected[N,3], circular centroid[3]. Requests are capped at 10 million
points. The Python adapter validates shapes and finite coordinates. EOF exits;
truncation/oversize/SVD errors exit nonzero. The adapter closes and, if necessary,
kills its owned subprocess. No fast-math flags are used.

This protocol is experimental and unversioned. Production integration would need
versioning, cancellation/timeouts during requests, supported-platform packaging,
and wider real-job numerical/branch coverage. No general speedup or molecular
validation claim follows from this one job's benchmark.

Measured results: [Construct4 comparison](../../docs/performance/construct4_native_flex_2026-11-30.md).

The arithmetic benchmark explicitly disables the persistent raw-prefix cache to
retain its original scope. For the subsequent cache/read-ahead implementation and
cold-I/O measurements, see [the I/O comparison](../../docs/performance/construct4_flex_io_2026-11-30.md).
