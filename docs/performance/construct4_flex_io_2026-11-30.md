# Construct4 P1: compact trajectory cache and read-ahead

The normal MD playback context now uses a persistent cache of exact raw DNA-prefix
coordinates and box dimensions. Flex analysis overlaps the next selected frame's
read with current-frame computation. On the same 200 Construct4 P1 frames, the
full worker's median cold time fell from **3.427 s to 0.301 s (11.4×)** after the
compact cache existed. Its first creation still costs a source read.

## Implementation

- `backend/core/md_prefix_cache.py` stores partial blocks of at most 32 frames
  or 8 MiB of array payload. Only requested frames are read. One block is retained
  per file reader; merging/loading/writing can transiently hold additional block
  buffers. Frames larger than the block budget bypass the optional cache.
- Coordinates retain the reader's exact float32 values in Å, and box dimensions
  retain float64 precision. There is no resampling, alignment, transformation,
  topology edit, or molecular reconstruction in the cache.
- Default destination: the source job's `analysis_cache/dna_prefix/`. The cache
  key includes format version, resolved source path, device/inode, size, mtime,
  ctime, prefix atom count, and block size. A changed source disables the current
  reader's cache; a reopened reader obtains a new key. Descriptor identity is
  checked against the source pathname during setup to detect replacement races.
- Partial blocks merge under a file lock and publish via atomic replacement.
  Readers check archive sizes, CRCs, array shapes and dtypes. Damaged or unavailable
  cache entries fall back to source reads. Interrupted temporary writes are cleaned
  under the writer lock; valid cached frames are retained.
- Disk storage is capped at 512 MiB per job cache directory by evicting oldest
  written blocks. Writers require a further 64 MiB of free disk space. Only files
  owned by this cache are pruned. Source trajectories and result caches are untouched.
- `md_playback_context` wraps its prefix readers, so normal playback and existing
  background MD preparation populate the cache as they read. There is no new
  whole-trajectory scan, download, background queue, or forced reprocessing of
  jobs already marked prepared. Unvisited frames are filled on demand.
- Flex now uses the shared bounded `md_read_ahead` helper. It retains the current
  frame for coarse and heavy extraction and fetches at most the next requested
  frame on one worker thread. Preview and chronological passes keep their existing
  alignment order, weighting, progress, checkpoint, and cancellation behavior.
- `NADOC_MD_PREFIX_CACHE=0` disables caching. `NADOC_MD_PREFIX_CACHE_DIR` explicitly
  redirects the cache for isolated benchmarks. Ordinary non-job DCD readers are
  unchanged unless an explicit cache directory is supplied.

The earlier C++ worker remains a benchmark-only prototype. The raw cache and
read-ahead are enabled in normal Python playback/flex paths independently of it.

## Bounded real-job comparison

Input: completed Alpine job `d115818897b3`, `Construct4`, 200 ns production,
frames **9,801–10,000** of 10,000. The source DCD is 23,405,120,276 bytes.
The longer continuation was not read. Hardware is the same Ryzen 9 9950X Linux
workstation and Archive filesystem as the earlier native-worker benchmark.
BLAS and OMP threads were limited to one.

Three repetitions per mode, with rotated execution order. Each full-worker trial
includes the 32-frame tail preview, 200-frame final pass, actual checkpoint writes,
chunk yields, result publications and formatting. A fresh worker context is used;
metadata setup is timed separately. HTTP transfer, admission queues and UI drawing
are excluded. Analysis-result caching is bypassed. No full trajectory was scanned.

| Full flex worker | Cold median | Warm median |
| --- | ---: | ---: |
| Original DCD reader, no read-ahead/cache | 3.427 s | 0.264 s |
| DCD with read-ahead only | 3.468 s | 0.282 s |
| Compact cache, sequential reads | 0.344 s | 0.274 s |
| Compact cache + read-ahead (normal implementation) | **0.301 s** | **0.280 s** |
| Compact cache + read-ahead + C++ prototype | 0.242 s | 0.196 s |

Cache creation plus the full flex calculation took **3.483 s**; initial uncached
metadata construction separately took 0.222 s. The resulting partial-block cache
occupied **8,367,086 bytes** for these 200 frames. It read each selected source
frame once, reusing the preview frames during the final pass. Preparing these
frames before interactive use moves this one-time cost out of that interaction;
previously unseen data still has to be read once.

Read-ahead alone did not improve this workload, and warm Python performance is
slightly slower due to thread/cache overhead. The compact on-disk layout is the
substantial improvement. Cold compact timings varied from 0.297–0.420 s; three
trials characterize this sample, not every storage device or construct.

## Cold methodology and actual I/O

Before each cold trial, Linux `POSIX_FADV_DONTNEED` was applied only to pages
covering the selected DCD coordinate/cell reads and to benchmark-owned compact
blocks. Newly written compact blocks were synced before eviction. No global
cache flushing, source rewriting, or modification of the user's job caches was
performed. Eviction is advisory; drive/controller caches remain uncontrolled.

`/proc/self/io` confirmed **9,924,608 storage-read bytes** per original cold run
versus **8,372,224 bytes** per compact cold run. The original path made 232 source
frame reads (including preview); the compact path made **zero source DCD frame
reads**, loading nine compact blocks across preview/final passes. Reduction in
scattered access, rather than a large reduction in total bytes, explains most
of the measured benefit. Read counters include the benchmark parent and its
read-ahead thread, not the C++ child process's dynamic-library reads.

## Verification and reproduction

Python output is **exactly equal** across original, read-ahead, newly built cache,
and reopened-cache runs. C++ comparisons differ by at most **1.2887e-13** in the
compared numeric outputs (including RMSF in nm). Source identity checks remained
unchanged throughout. The benchmark created no cache in the source job.

Forty focused tests cover raw precision, source mutation/replacement, partial
block merges, corruption, interrupted writes, disk/memory bounds, read-ahead
lifecycle, playback mapping, frame ranges, preview weighting, and flex resume.
Targeted lint passes. `just lint` retains the same five unrelated findings as the
previous task. No frontend changes; `main.js` LOC Δ: 0. These are backend-worker
measurements, not an in-app latency measurement.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 just validate-safe \
  .venv/bin/python scripts/benchmark_flex_io.py JOB_DIRECTORY \
  --output .development-artifacts/flex-io/comparison.json \
  --frames 200 --repeats 3
```

Optionally add `--worker PATH_TO_COMPILED_WORKER` for the C++ comparison. Follow
local scratch configuration rules before running. The harness redirects caches
and checkpoints into a temporary directory beside the report and removes them
on success/failure. The source-specific eviction benchmark requires Linux.

Raw rows, source identities and code/executable fingerprints are retained in
`.development-artifacts/compact-flex-20261130/comparison.json`; initial comparisons
and the lint output are alongside it. Temporary raw caches/checkpoints are removed.

Related: [initial compiled-worker comparison](construct4_native_flex_2026-11-30.md).
