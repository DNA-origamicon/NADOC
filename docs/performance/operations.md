# Standard operation metrics

This is the master index for reproducible responsiveness measurements. Regression
tests establish correctness and bounded work; they are not a latency history.
Never compare CPU component time, renderer-ready time and visible-frame latency
as if they were the same measurement. No wall-time pass/fail thresholds have yet
been calibrated across supported hardware.

## Initial baseline — November 30, 2026

AMD Ryzen 9 9950X, Python 3.12.3. Alternating warm runs, 21 samples per variant,
garbage collection enabled. Input is the existing Wheel reinforced display data,
7,298 nucleotides. The batch workload uses twelve cached copies of that payload
under distinct source keys to isolate transport scaling; it is **not** a measured
twelve-part authored assembly. The optimized batch requests three of those keys.

| Operation ID | Measurement boundary | Baseline median / p95 (ms) | Current median / p95 (ms) | Work / correctness |
|---|---|---:|---:|---|
| `geometry.encode_ndgb` | Warm CPU encoding only | 14.42 / 18.39 | 13.33 / 15.33 | 1,376,088 bytes in both; exact packet equality |
| `assembly.partial_batch_encode` | Warm CPU encoding only | 204.22 / 216.05 | 40.74 / 72.47 | 12 → 3 sources; 16,521,848 → 4,129,496 bytes; selected payloads equal |
| `assembly.geometry_request_decode` | Browser request start through decoded result | Not yet established | Collected per session | Request scope, returned sources, complete/partial/failed |
| `assembly.rebuild` | Queued build execution through renderer readiness | Not yet established | Collected per session | Instance/source counts, fetched/built/reused sources; failed and superseded retained |
| Assembly move with linkers | Commit through visible frame | Not measured | Not measured | Whole-linker refresh remains a separate target |
| Assembly cold open | Open through first visible frame | Not measured in this change | Not measured | Include source resolution, geometry, transfer, scene and GPU costs |
| Scaffold crossover place/move/delete | Input through visible frame | Not measured | Existing design operation traces | Recording and topology must remain included |

Raw samples, input and code hashes, revision, platform and timestamp:
[assembly-refresh-2026-11-30.json](raw/assembly-refresh-2026-11-30.json).
The 5.01× batch component result combines narrower scope and the encoder change;
it is not an end-to-end speedup claim. Compiled single-payload encoding improves
by approximately 8%, so eliminating unrelated work is the principal gain here.

### Browser observations: existing HC24 30-mer

Chromium headless shell 145.0.7632.6, 30 instances of one source. Continuous
software rasterization was paused; one final Cylinders frame was explicitly
drawn and its frame-counter advance checked. **One sample per phase: these
are initial observations, not medians/p95 or end-to-end interaction timings.**

| Operation / scenario | Observed ms | Sources fetched / built / reused |
|---|---:|---|
| `assembly.rebuild`: initial source preparation | 313.9 | 1 / 1 / 0 |
| `assembly.rebuild`: prepared Full | 0.8 | 0 / 0 / 1 |
| `assembly.rebuild`: Full → Beads | 0.6 | 0 / 0 / 1 |
| `assembly.rebuild`: Beads → Cylinders | 0.7 | 0 / 0 / 1 |
| `assembly.rebuild`: Cylinders → Full | 0.7 | 0 / 0 / 1 |
| `assembly.geometry_request_decode`: explicit three-instance selection | 954.2 | One unique source returned; includes HTTP and decoding |

The real browser check exposed a missing freshness contract: portable source
identity had replaced the live geometry version in assembly responses, preventing
reuse. The response now carries separate `geometry_source_key` evidence; the
frontend retains it as non-persisted metadata. Before this fix the integration
check observed a source rebuild on representation changes; afterwards it verifies
zero builds/fetches. There is no paired pre-fix browser latency measurement.
The explicit geometry request remains comparatively expensive and warrants
separate transfer/decoding profiling; warm switches avoid that request entirely.
Evidence: [browser observations](raw/assembly-refresh-browser-2026-11-30.json).

## Reproduce and extend

Build the optional accelerator for the active Python runtime (C++17 compiler and
Python development headers required; currently exercised on Linux):

```sh
scripts/validation_guard.sh .venv/bin/python scripts/build_geometry_columns.py
scripts/validation_guard.sh .venv/bin/python -m scripts.benchmark_assembly_refresh \
  --part 'workspace/Shared Designs/Wheel reinforced.nadoc' \
  --output .development-artifacts/assembly-refresh-current.json
```

`NADOC_CXX` selects a compiler. Restart an already-running backend after building.
The extension is optional: missing/incompatible imports retain Python encoding.
It accelerates the server used by the browser as well as the desktop backend;
this is not a browser WebAssembly module. No placement arithmetic or topology is
changed. Do not deploy the generated binary to a different Python ABI; rebuild it.

Keep new measurement files rather than overwriting a historical baseline. Each
row needs a stable operation ID, input hash, workload size, representation,
cold/warm condition, exact start/end boundary, hardware/runtime, sample count,
raw samples, median/p95, revision/code hashes, and a correctness result. Store
development logs locally; retain small, useful benchmark JSON here. Add browser,
GPU and desktop measurements as separate rows, including renderer/GPU versions.

## Diagnose a sluggish session

Assembly request/decode and rebuild timings also appear in the existing **Process
Log** as `Assembly performance`. The last 128 records are available locally:

```js
window.__NADOC_OPERATION_METRICS__.snapshot()
window.__NADOC_OPERATION_METRICS__.clear()
```

No designs, source paths or request bodies are retained in these rows. The
rebuild timer starts when a queued job executes, excluding queue wait. Its
`fetched_sources` counts sources requiring retrieval, not successful responses;
`built_sources` counts source-build calls. A representation switch should retain
supported prepared Full meshes: zero fetches/builds after preparation. A changed
source should leave unrelated sources reused. Failed/superseded rows are not
successful latency samples. The request/decode duration is nested within rebuild
where applicable; **do not add the durations together**. Neither timer proves
that the compositor displayed a frame.

## Verification entry points

```sh
just test-smart tests/test_assembly_geometry_selection.py tests/test_geometry_columns_native.py tests/test_native_geometry_binary.py tests/test_assembly_source_versions.py
just test-frontend src/api/client_assembly_geometry_selection.test.js src/shared/operation_metrics.test.js src/scene/assembly_renderer_shared.reuse.test.js src/scene/assembly_rebuild_queue.test.js
NADOC_HISTORY_E2E_ASSEMBLY_REFRESH=1 scripts/validation_guard.sh .venv/bin/python scripts/run_deformation_history_e2e.py
```

The native parity test skips when the optional extension is unavailable; build it
first to qualify compiled output. Browser validation uses the existing HC24-30mer
and its original source, preserving their bytes, under the isolated launcher.
It writes no new molecular design and checks selected transport, representation
reuse, session metrics and a renderer frame. Its one-sample phase durations are
diagnostics, not a p95 baseline.
