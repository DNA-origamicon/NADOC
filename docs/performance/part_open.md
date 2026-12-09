# Nvidia v10 cold opening — December 9, 2026

The final implementation displayed the editable model in 2.92–2.99 seconds in
three consecutive fresh Chromium/backend runs on the RTX 3080 Ti workstation.
Actual canvas selection was confirmed in 3.43–3.48 seconds, including a screenshot
before the gesture. This is local browser evidence, not a guarantee across
hardware, network connections, arbitrary files or every editing operation.

## Boundary and behavior

The clock starts at the real library-row click. Each invocation starts a new
backend, Vite cache, browser profile, native display cache and Numba cache; browser
HTTP caching is disabled. OS filesystem caches are not flushed. Full representation
and the ordinary initial camera are retained for timing. Screenshots and a real
canvas click establish visible content and selection. A later review camera looks
along the model's thinnest dimension; offscreen/restored/empty controls run outside
the measured interval. Nothing preloads this part through an API before clicking.

Opening requests the existing canonical base-level display immediately. Exact
Corner/Join seam reconstruction and advisory checking run in the existing
background worker after display, without a progress toast. Completed native
geometry replaces only derived display, guarded by document/revision/preview
ownership. Actual failures/findings and Retry remain available. The background
native packet is published before the advisory audit, so a finding cannot leave
the initial display stranded indefinitely. This is **not** a claim that full
atomistic reconstruction or validation finishes within five seconds.

Opening uses the existing lossless NDGB binary64 codec (7.75 MB for this input,
versus 33.47 MB of JSON). Ordinary geometry consumers retain JSON by default;
neither molecular constants nor the native reconstruction algorithm changed.
The initial base-level packet is not synchronously written to the disposable
display cache. The library response also bypasses FastAPI's redundant recursive
JSON conversion. `GET /design` no longer runs optional whole-history cache
preparation synchronously; actual history edits/audits retain their proof gates.

## Measurements

Input: existing `Nvidia v10.nadoc`, 15,277,022 bytes, 120 helices, 329 strands,
58 feature entries. SHA-256:
`cbc8fbbe28eda19122e0701930af83072acd607a02bca5e7de381e6802e3f258`.
Renderer: ANGLE / NVIDIA GeForce RTX 3080 Ti / OpenGL 4.5.0. Headed Chromium;
software renderers fail acceptance. Every run checked the original file hash.

| Run / implementation | Visible ready (s) | Screenshot completed (s) | Selection confirmed (s) |
| --- | ---: | ---: | ---: |
| Original baseline | 66.399 | 66.788 | 66.958 |
| Deferred rebuild, JSON | 7.157 | 7.600 | 7.804 |
| Binary transport | 2.899 | 3.306 | 3.512 |
| Silent background, completion checked | 2.757 | 3.096 | 3.238 |
| Intermediate repeat, before direct library encoding | 6.380 | 6.760 | 6.910 |
| Final 1 (`final-3`) | 2.990 | 3.337 | 3.483 |
| Final 2 (`final-4`) | 2.966 | 3.334 | 3.475 |
| Final 3 (`final-5`) | 2.916 | 3.291 | 3.435 |

The original geometry request took 64.932 seconds. Its later empty-document
control failed because the New menu opened another tab; the recorded initial
display/gesture timings and screenshots preceded that failure. The control now
uses the real create-design command in the isolated current session. An earlier
launch failed before opening Chromium with an overly long scratch path; shortening
the configured scratch path fixed that failure. Neither failed attempt is a pass.
The 6.380-second intermediate repeat is retained, not omitted from the evidence.

The background-completion run independently fetched the ordinary native geometry
and compared every displayed backbone/base/slab pose and Corner insert exactly.
It matched at 71.273 seconds after the click, while the initial display and
selection had already passed the five-second threshold. Document identity and
all 58 feature entries were retained. Native geometry review is separate evidence;
this responsiveness check does not certify the source's chemistry or provenance.

Focused regression: 33 backend tests (deferred/native display, lossless transport,
partial refresh, display-cache restart/failure paths, background cancellation and
library metadata provenance) and 29 frontend tests (opening, compact decoding,
quiet background progress, stale/preview ownership and sequence geometry reuse).
The existing unrelated `crud.py` F841 at its simulation-loadout validation remains;
changed/new focused modules pass Ruff. `main.js` LOC delta for this task: 0.

## Reproduce

Set `NADOC_PART_OPEN_SOURCE` to the absolute existing input file and
`NADOC_PART_OPEN_REPORT` to an owned absolute evidence directory. Configure an
existing, sufficiently short `NADOC_TEST_SCRATCH_ROOT` with sufficient space;
set `NADOC_TEST_SCRATCH_MOUNT` when the local storage policy requires it.

```sh
NADOC_HISTORY_E2E_CONFIG=playwright.part-open.config.js \
  scripts/validation_guard.sh .venv/bin/python scripts/run_deformation_history_e2e.py
```

Repeat the entire command for separate cold starts. Add
`NADOC_PART_OPEN_VERIFY_BACKGROUND=1` to check eventual native equality. Baseline
mode (`NADOC_PART_OPEN_BASELINE=1`) records failures of the time target without
relaxing visual/interaction checks; acceptance runs must omit it.

The launcher owns and removes the copied input, isolated session/project stores,
browser profiles, caches and child processes on success/failure. The original is
read-only. No authored part is delivered. Review PNGs are inspected and removed;
timing JSON and execution logs remain under
`.development-artifacts/part-open-cold-20261208/`. HC3 was gracefully drained under
explicit user authorization; pause/resume receipts are retained there separately.

## Cross-design regression runner

`scripts/benchmark_part_open.py` accepts an explicit list of existing parts and
runs the same real-browser check with fresh processes and caches for every
repeat. It keeps each result (including failures), source hash, file size,
helix/strand/domain-base counts, deformation count and feature-log length in
`summary.json`. Its output directory must be new, so a later run cannot silently
replace earlier evidence. Run it under the validation guard, with the scratch
root/mount configured as above:

```sh
scripts/validation_guard.sh .venv/bin/python scripts/benchmark_part_open.py \
  /absolute/path/to/first.nadoc /absolute/path/to/second.nadoc \
  --repeats 3 --output /absolute/path/to/new-evidence-directory
```

The runner enforces the five-second threshold; it does not inherit baseline
mode. Missing measurements, visual failures and failed selection gestures fail
the run. A high feature count and large serialized file are included in corpus
selection because geometric size alone does not capture loading cost.

## Generality follow-up — December 9, 2026

The comparison corpus adds distinct straight, deformed, routed, joined and
extension-bearing parts, with 16–202 helices, 13,786–29,904 domain bases, up to
449 strands, 436 feature entries and 56.25 MB serialized input. Counts describe
saved domain ranges; skipped positions and extension beads make actual rendered
record counts differ. No code branches on a filename, document ID or this corpus.

The first six-design matrix passed ten of twelve runs. VoltronCoreArmV2 failed
both, displaying in 11.25–11.35 seconds. Profiling traced most of its geometry
cost to constructing atoms for extension ring slabs and then recursively charging
the model's memory for discretionary cache retention. Cache-admission bookkeeping,
a no-match terminal-T motif precheck, initial cache-I/O removal and the existing
scoped cyclic-GC pause reduced intermediate display times to 6.79 and 5.22 seconds;
both still failed acceptance and remain in the evidence.

Extension-bearing designs now use the existing silent worker too. Initial display
keeps the native extension arc, all backbone beads and selection identities;
measured extension ring slabs arrive after the full atomic reconstruction. This
uses the existing explicit slabless extension authority, not a substitute slab
placement. Ordinary native requests still compute the full slabs. The worker's
`extension-display-only` completion scope explicitly does not certify chemistry.
The same document/revision/preview guards protect this derived update. The native
model, topology, placement algorithms and recorded process remain unchanged.

The worker now admits up to 64 MiB of compressed local input (previously 32 MiB),
with its independent 64 MiB expanded-input ceiling retained. Voltron's intact
history exceeded the old wire cap; it is never stripped to make transport fit.
A real background-completion run displayed in 2.827 seconds, confirmed selection
in 4.117 seconds and matched every native display pose at 17.073 seconds. Its
122 feature entries and document identity remained intact.

Additional failed attempts are retained: an initial gesture sampler only examined
the last backbone mesh, which can be offscreen; a completion run exposed the wire
cap; and a run interrupted by a development hot reload never installed a design.
The sampler now walks visible meshes and checks canvas occlusion. The final matrix
runs with application code unchanged throughout.

Evidence is under `.development-artifacts/part-open-generality-20261209/`, including
per-run timing, server timing, original-file hashes, profiles and HC3 receipts.

### Final seven-design matrix

Two fresh starts per design, all fourteen passing. Application code hashes were
checked unchanged across the final runs. The batch interrupted by SIGTERM retains
its two completed Nvidia v10 results and its incomplete third attempt; the six
remaining designs were rerun in a new output directory.

| Design | Helices | Domain bases | Features | Display (s) | Selection confirmed (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nvidia v10 | 120 | 22,224 | 58 | 2.183–2.696 | 2.756–3.198 |
| Nvidia v8 | 120 | 22,146 | 75 | 2.851–2.905 | 3.426–3.517 |
| VoltronCoreArmV2 | 71 | 29,904 | 122 | 3.310–3.431 | 4.710–4.808 |
| D005 | 60 | 15,119 | 436 | 2.307–2.904 | 3.057–3.673 |
| Tangential paired wheel | 202 | 13,786 | 33 | 2.097–2.465 | 2.507–3.008 |
| revolute_test | 16 | 16,800 | 8 | 1.848–2.067 | 2.207–2.357 |
| Brick-like | 42 | 14,994 | 2 | 1.116–1.711 | 1.403–2.015 |

All source hashes and feature counts remained unchanged; all runs used the RTX
3080 Ti hardware renderer and passed offscreen/restored/empty controls. This
establishes the target for this measured size/complexity range on this workstation,
not an unconditional latency guarantee on other machines or arbitrary designs.

Focused regressions: 64 backend and 11 frontend tests passed. A separate SIGTERM
runner check verified that interruption terminates and waits for its child cleanup.
The runner now handles SIGTERM explicitly. Task `main.js` LOC delta remains 0.
Temporary browser/backend workspaces and reviewed PNGs were removed; structured
results and failed attempts remain.

HC3 resumed on its unchanged frozen runtime after validation, with all 1,808
completed cases retained and eight new active workers confirmed. Pause/resume
and cleanup receipts are in the same evidence directory; 33 scratch workspaces
were verified absent and 71 temporary review PNGs removed.
