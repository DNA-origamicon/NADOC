# Cadnano fine-routing latency — December 6, 2026

The topology edits are fast; the largest regression comes from the 3D sibling
starting another geometry refresh for every edit. Requests accumulate while HC
corner geometry is still being built. Refresh coalescing and related fixes are
implemented. The final visible-browser run has **316/320 edits below 200 ms**;
occasional collection and response-delivery spikes still miss that target.
ISSUE-336 remains open for those residual stalls.

## Inputs and measurement

- Join: `.nadoc-workspace/Join Tests/T-shape_HC1.nadoc`, 28 helices. The saved
  construction ends at Join and contains no ordinary scaffold crossovers.
  Nick/ligate cover this saved state. A native Seamed Autoscaffold operation
  creates the state used for all four browser operations, including scaffold
  crossover deletion and recreation. Seamless routing is not substituted.
- Control: `workspace/Torsion/Basic Beams/6HB seamless gauge 84 bp.nadoc`,
  six helices, native Extrude → Seamless Autoscaffold → Full Autostaple history.
- Source hashes, exact selections, individual samples, replay fingerprints and
  test receipts are in [the compact raw report](raw/fine-routing-latency-2026-12-06.json).
  Both source files stayed unchanged. No new user design is published.

Native HTTP timings use the real commands with the same skip-geometry header as
cadnano, five repetitions per operation. Separate profiling is outside those
timed calls. Browser measurements use isolated Chromium and the real cadnano
API/store/render path, twenty repetitions of nick → ligate → delete scaffold
crossover → recreate crossover, first alone and then with the actual 3D model
visible. The selected nick lies inside a long scaffold domain; the crossover
pair comes from the native scaffold-crossover enumeration.

Browser timing begins immediately before the API action and ends after two
animation-frame callbacks. It includes response handling and a paint opportunity,
but does not measure physical mouse input or hardware presentation. The initial
model is loaded before timing; subsequent geometry work can overlap edits. Tests
wait for sibling refreshes to drain and compare final strands/crossovers in both
stores. This does not assert completion of every subsequent all-atom validation.
The HC screenshot still shows the background-checking notification after editing.

## Final browser results

All values are milliseconds: **median / p95 / maximum**, with nearest-rank p95.
Each cell has 20 samples. The two models differ in size as well as geometry;
this is a comparison with a small control, not a size-normalized experiment.

| Operation | 6HB alone | 6HB + visible 3D | HC Join alone | HC Join + visible 3D |
|---|---:|---:|---:|---:|
| Nick | 29.2 / 37.3 / 43.6 | 34.3 / 38.9 / 42.6 | 41.0 / 46.8 / 51.1 | 57.7 / 127.8 / 186.5 |
| Ligate | 30.1 / 35.8 / 127.7 | 32.7 / 40.0 / **220.7** | 42.2 / 46.0 / 46.9 | 58.6 / 69.8 / **817.9** |
| Delete scaffold crossover | 29.8 / 35.1 / 111.7 | 34.8 / 38.7 / 38.9 | 41.2 / 45.3 / **241.2** | 56.2 / 64.3 / **311.5** |
| Create scaffold crossover | 29.7 / 39.7 / 182.8 | 31.7 / 38.0 / 38.8 | 41.2 / 46.4 / 46.6 | 57.2 / 61.9 / 62.9 |

There are four samples over 200 ms: one 6HB ligation, one standalone HC crossover
deletion, and one HC ligation/deletion each with 3D. No operation failed. Both
viewer/editor topology comparisons and all geometry HTTP status assertions pass.
There are no browser page exceptions. Four HC status polls are aborted during
invalidation/teardown; these are recorded separately from failed mutations.

## Native edit cost and bottlenecks

Native HTTP baseline, **median / maximum** milliseconds:

| Operation | Seamless 6HB | Saved HC Join | HC Join after Seamed |
|---|---:|---:|---:|
| Nick | 3.42 / 7.14 | 5.16 / 6.10 | 5.74 / 7.84 |
| Ligate | 3.48 / 87.37 | 5.24 / 5.85 | 5.59 / 6.45 |
| Delete scaffold crossover | 3.36 / 4.05 | N/A | 5.75 / 123.56 |
| Create scaffold crossover | 3.46 / 4.28 | N/A | 5.36 / 6.48 |

None exceeds 200 ms. Profiling points to ordinary deep undo snapshots and
reconciliation/validation rather than a slow nick or crossover graph algorithm.
Snapshots remain independent and native feature history remains complete.

The identified costs and corrections are:

1. **Accumulating sibling refreshes.** The old listener issued overlapping
   design/geometry reads for each broadcast. `design_refresh_queue.js` now keeps
   one active refresh and merges pending invalidations, preserving full/partial
   scope and lifecycle suppression until the queue drains. Superseded design
   reads skip their obsolete geometry request. No artificial debounce is used.
2. **Lost scope and incomplete refresh contracts.** Cadnano now broadcasts
   `deferred_geometry_helix_ids`. Filtered Corner responses now include
   `partial_geometry` and `changed_helix_ids`, so the client retains untouched
   helices. The background completion poller now recognizes corner-style Join
   features, including End to side.
3. **Cold preserved-corner projection in the editing process.** Pending display
   projection uses the existing bounded worker with `include_straight=False`.
   The exact native atom provider and coordinates are retained; unnecessary
   straight atomistic projection is avoided on this path. A native regression
   forbids parent-process atom construction and checks exact display equality.

A controlled browser comparison restores only the previous concurrent listener
against the same current backend. With clean instrumentation it produces 20
geometry reads for 20 paired edits, and an HC maximum of **21,495.8 ms**. The
coalesced control has two reads for 80 edits and an HC maximum of **345.4 ms**.
These controls measure background sibling synchronization: their Welcome screen
concealed the actual model. They also use different sample counts (5 versus 20
cycles). They establish the request-backlog failure and its removal, not an
equivalent visible-rendering speedup ratio. The table above is the separate final
visible-model run, also with two edit-triggered geometry reads per model.

Remaining costs are measured separately:

- **Cyclic collection:** the final run's slow server ligation/deletion requests
  overlap generation-2 pauses of 182.1, 192.0 and 235.6 ms. The corresponding
  server request spans are 193.0, 205.6 and 257.8 ms. Collection settings were
  left intact; shifting or disabling collection would not remove its cost.
- **Browser/transport delivery:** the 817.9 ms HC ligation has a 783.0 ms
  resource duration but only 11.3 ms to response start. Its delay is principally
  after response start while the sibling view is refreshing, not in the routing
  command. This observation does not isolate the exact browser/GPU subcomponent.
- **Full HC geometry:** the two edit-triggered reads in the final run take
  13.48 and 10.20 seconds, versus 0.87 and 0.03 seconds for the 6HB. Coalescing
  prevents a queue of these builds; it does not make cold all-atom display or
  validation finish within 200 ms. Reusing unchanged geometry and reducing
  allocation/display-install cost are the next optimization targets.

After 80 paired edits, both undo stacks stay at the configured 50 snapshots.
Complete histories independently replay 103 commands for the 6HB and 104 for
the HC Join, including the preparatory native operations. This checks bounded
undo retention and replay; it is not a general memory-leak proof. No routing,
placement or geometry-acceptance thresholds changed in this task.

## Validation and limitations

Passed: 18 focused frontend tests, 16 focused backend tests, and the two final
browser cases (320 edits). Backend coverage includes exact worker projection,
background cache/cancellation, partial response semantics and the previously
approved HC corner-preservation path through cold replay. Scoped Ruff checks and
CLI missing-input cleanup also pass. Both `main.js` task LOC deltas are zero.

Earlier exploratory runs exposed benchmark errors and are excluded from the final
table: waiting for network idle conflicted with native polling; synchronous
per-request timing-file writes blocked the event loop; a temporary workspace
alone did not isolate the detached Alpine client. Final runs buffer metrics in
memory and point that client at an empty owned directory. One diagnostic run
with a 250 ms faulthandler timer ended in an API-server SIGSEGV. Its cause is not
proved; the timer was removed and subsequent ordinary runs passed. The raw report
records each run's disposition rather than treating incomplete runs as successes.

The native editor and fully framed 3D screenshots were inspected for both models.
Screenshots, copied inputs, temporary saved processes and diagnostic captures are
pruned after review; compact timing, failure, hash and cleanup receipts remain.
All isolated servers/scratch are removed. User servers and source designs are
preserved. Cleanup removed 138 files totaling 89,435,395 bytes, including the
identified test-server crash dump; hashes and a compact cleanup receipt remain.
Arbitrary editing positions, much larger histories and physical
desktop interaction remain unverified; the 200 ms ceiling is not guaranteed.

## Reproduction

Use fresh output directories. The first command prepares native recorded inputs
for the second; these temporary fixtures should be pruned after inspection.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  bash scripts/validation_guard.sh .venv/bin/python -m scripts.benchmark_fine_routing \
  --routed --cycles 5 --output .development-artifacts/fine-routing-new/native

NADOC_FINE_CYCLES=20 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  bash scripts/validation_guard.sh .venv/bin/python -m scripts.run_fine_routing_e2e \
  --inputs .development-artifacts/fine-routing-new/native \
  --output .development-artifacts/fine-routing-new/browser
```

`--join` and `--control` override source paths. The browser runner also offers
`--legacy-sync` for the isolated previous-handler comparison. Run heavy checks
serially under the validation guard. `just test-focused` takes one test file or
node; frontend checks can target the three affected test files together.
