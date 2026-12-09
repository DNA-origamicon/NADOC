# Feature selection and multi-delete — December 8, 2026

## Add loops/skips output selection

Selecting an Add loops/skips row now requests its historical output through a
read-only endpoint. Native history navigation (or retained legacy recovery)
resolves the before/after states; only newly added marks or changed insertion
counts are returned, with document, revision and feature identity. Unrecoverable
legacy entries report an error instead of attributing current marks to history.
The request never moves the live history cursor or commits a design change.

Both editors reveal and highlight those glyphs despite the ordinary loop/skip
display toggle. Removed marks are temporary historical annotations on surviving
helices in the current layout, not restored topology; missing helices cannot be
displayed. Clearing selection restores the ordinary display preference. Late
responses are discarded after selection, document or revision changes.

This historical-output request is separate from the synchronous ordinary-row
timings below and the local Add Loops/Skips duplicate-check guard. No latency or
app-validation claim is made for it yet: HC3 holds the shared validation lock.
Focused regressions and the extended sweep browser flow are pending. Scoped Ruff
and JavaScript syntax checks pass. Follow-up `main.js` LOC delta: 0.

## Incremental deletion follow-up

The original 32.865-second Nvidia UI deletion below is the baseline. The follow-up
separates native replay, coarse display dependencies, transport, and browser paint:

- Document opening prepares native whole-feature replay boundaries. Deletion may
  reuse an independently executed exact tip plus the boundary before the edit;
  complete source-authoring comparison, revision checks and native regeneration
  remain mandatory. Private process-local execution bytes avoid retaining a large
  garbage-collected model graph. These bytes never come from saved recovery bodies.
- Exact lattice adjacency, occupancy inputs and completed numeric routing solves
  are cached. Sequence/color changes do not rebuild unchanged topology checks.
  Numeric solver reuse includes objective, integrality, bounds, sparse constraints
  and solver options; unsuccessful/unfinished solves are not retained (proved
  infeasibility is reusable). A cached result is copied before return.
- Appearance/sequence replacement emits no geometry. Local routing updates only
  affected helices in both posed and straight views. Corner landmarks are reused
  only with unchanged ownership, link records and exact underlying endpoint
  frames. The existing authoritative path handles unsupported scopes/cache misses.
- Recovery bodies are omitted only after exact content acknowledgement. Raw JSON
  serialization avoids a redundant conversion walk. Rebuilt scene meshes receive
  their final colors directly, without first recoloring the discarded meshes.
  A one-use synchronous receipt avoids rewriting freshly built native matrices
  in the following deformation subscriber; overlays still update, and straight,
  unfolded, preview and later animation transitions keep their normal path.

Initial follow-up measurements on the **77-row workspace Nvidia v10**: preparation
8.8–9.0 s (one-time opening work), isolated native group deletion 223 ms, local
crossover deletion 219 ms. Partial geometry matched the full authoritative kernel
exactly, including all records outside the affected scope; independent command
replay verified the survivors. The earlier sequence deletion initially took
2.742 s; exact topology/solver caching reduced it to 738 ms server-side, followed
by successful independent replay with those check caches cleared.

Browser measurements must identify the graphics backend. Headless Chromium's
SwiftShader took 10.46–10.71 s through paint even after server work fell below
0.6 s. A profiled hardware-accelerated run on the RTX 3080 Ti took 1.479 s; a later
run measured 1.236 s for the group, 786 ms for color and 864 ms for local routing.
Those runs do **not** establish the sub-second group target. The test records the
Delete keydown through the next completed animation-frame opportunity after the
feature count changes; it also retains the full operation trace. Playwright's
wall-clock interaction time is reported separately.

Final hardware app validation (`app-final3.log`): **3/3 flows passed** with a
strict `<1000 ms` assertion for each tested Nvidia deletion:

| Nvidia deletion | Delete keydown → completed frame opportunity | Server stages combined |
| --- | ---: | ---: |
| Last routing group (six children) | 928.2 ms | 236.9 ms |
| Color child | 611.6 ms | 183.6 ms |
| Local routing child | 947.3 ms | 241.7 ms |
| Earlier sequence feature (F70) | 958.1 ms | 649.5 ms |

Each deletion used real keyboard input and undo restored the original command
count. This is one run per case, not a percentile or a guarantee for arbitrary
history edits. The preceding run, before native-matrix reuse, measured 999.9 ms
for the group and failed at 1053.1 ms for local routing; retain that evidence.
Server timings exclude HTTP encoding, transport and browser processing. Local
routing regenerated two helices; the group regenerated ten. Changed scaffold
coverage still requires a complete viewport mesh rebuild, now the main remaining
cost for those two cases. The sequence case spends most of its server time in
surviving downstream replay. Whole-document initial display construction and
Corner/Join edits are outside this measured deletion contract. Unsupported
synthetic/atom-level/domain-scoped dependencies retain the conservative full path.

Nvidia highlight activation: single selection ≤0.3 ms, all-row range 1.0 ms,
Ctrl-toggle 0.6 ms. Small-part three-feature UI deletion: 80.7 ms; activation
≤0.1 ms in both the small 3D and cadnano checks. Screenshot inspected: actual
rendered backbone and selection halo are visible (close camera framing).
`browser-final.json` retains measurements and complete operation traces.

Follow-up focused checks passed: 34 backend tests across replay-cache exactness,
recipe edits, multi-delete, scoped geometry and topology-cache invalidation;
12 frontend tests across partial response handling, native-pose transitions and
mesh/color updates. Earlier affected-consumer checks also passed (lattice graph,
occupancy uniqueness and scaffold routing). No broad suite was run. Scoped Ruff
and whitespace checks pass. Follow-up `main.js` delta is zero (+3 thin wiring
lines from the original selection feature).

Temporary parts, workspace, browser profiles and caches remain isolated and are
removed by launcher `finally` cleanup. Original Nvidia bytes are checked unchanged.
Follow-up evidence is under `.development-artifacts/feature-delete-incremental-20261208/`.
HC3 resumed after these checks using its unchanged, hash-verified frozen runtime;
`hc3-resume.json` records the new coordinator and retained-receipt resumption.
No Corner/Join fitting algorithm, phase constant, or molecular placement was changed.

Feature rows support click to replace selection, Ctrl/Meta-click to toggle,
Shift-click for an anchored range, and Ctrl/Meta-Shift-click to add a range.
Clicking outside a feature row clears the selected rows, live highlights and range
anchor in both editors; row edit/expand controls preserve the selection.
Delete removes the selected native commands in one transaction and one undo.
Selecting a parent and its child does not delete the child twice. Dependencies
outside the selection still require the existing cascade/revert decision.
Assembly-owned rows use assembly history; part-owned rows require the source editor.

The 3D layer prebuilds point indices from the displayed backbone and recorded live
targets when the document/display changes. Clicking only toggles prebuilt objects.
Cadnano preindexes domain/crossover elements and schedules its normal canvas draw.
Neither click path replays history or requests geometry. Timing below measures
synchronous highlight activation; presentation still waits for a display frame.
Removed entities and nonspatial commands have no live geometry to highlight.
Footprints describe surviving inputs/targets; they are not historical ghost
geometry, and generated protein/nanoparticle outputs are not indexed by this DNA
backbone overlay.

## Native deletion benchmark

A temporary 2×3 square lattice, 32 bp, was constructed through native bundle and
sequence-assignment operations. Nvidia v10 used the existing native 79-row capture.
Each candidate was serialized/reopened and independently replayed from recorded
inputs, without recovery snapshots as proof. No authored design was published.

| Input / selected entries | Cold native deletion | Warm native deletion |
| --- | ---: | ---: |
| 2×3: one sequence feature | 4.07 ms | 2.80 ms |
| 2×3: three sequence features | 1.97 ms | 1.92 ms |
| Nvidia: F78 sequence feature | 8.278 s | 186.05 ms |
| Nvidia: F78 + last F79 routing child | 7.464 s | 190.96 ms |

Cold means the process-local replay-prefix cache was cleared; warm repeats the
same deletion against the same original input. These are individual measurements,
not percentile estimates. They time candidate preparation/replay/validation, not
HTTP transport, response geometry, UI synchronization or independent post-run audit.
Tests ran serially under the validation guard after draining HC3 admissions; the
user's separate app remained active, so this is not an idle-machine benchmark.

Response generation after the warm three-feature small deletion took 0.12 ms
(`geometry_unchanged=true`). Nvidia's mixed sequence/color deletion needed 61.652 s
of response geometry (`geometry_unchanged=false`), and succeeded. Independent replay
verified all candidates. Nvidia's existing two scaffold sequence-length mismatches
remained identical before/after; these measurements do not certify its geometry or
repair those source errors. The original workspace file was byte-for-byte unchanged.

## App validation

Initial real-browser run: small-part highlight activation max 0.30 ms over 20
clicks; three-feature Delete through UI 249.97 ms. Cadnano activation 0.20 ms,
range deletion and undo passed. OFF/ON screenshots show the actual green 3D halo
and cadnano selected domain. Empty/offscreen/restored controls passed.

Initial Nvidia 3D loading failed before selection with SQLite display-cache
contention. Optional cache writes now fail open; model compression occurs before
the write transaction, and failed schema initialization closes its connection.
Cache failure tests verify unavailable storage and validated-result preservation.
The geometry algorithm and molecular source were not changed.

The next retry rendered Nvidia successfully but used row numbers from the
79-row benchmark capture against the 77-row workspace file. The browser check
now derives row count from its actual input and waits for deferred history.
A separate small-part retry timed out on a camera-hover coordinate; its corrected
ordinary mouse-wheel framing passes (max activation 0.30 ms, Delete 238.18 ms).
Neither test-harness correction changes the feature implementation.

Focused validation: 38 unique frontend unit tests and 35 backend tests passed,
including native replay/undo, cache persistence, actual Corner worker round trip,
and optional-storage failures. Scoped Ruff and whitespace checks pass. Repository
`just lint` has nine existing errors in untouched files. Main composition-root
change: +3 lines, only import/factory/callback wiring.

The final combined browser run passed 10 checks (small 3D, cadnano, six app-boot
checks, assembly exit and Close Session). Nvidia rendered 22,092 backbone entries;
its single-selection maximum was 0.60 ms, all-row range 1.90 ms and Ctrl-toggle
0.70 ms. Screenshot inspected. Delete returned a response, but the test's attempt
to reread that large body failed because Chromium had evicted it from its inspector
cache. The retry measures response status plus actual store/UI completion, without
rereading the body. The 77-row workspace file and 79-row retained benchmark capture
are distinct inputs; do not combine their timings as repetitions of one case.
A subsequent cold UI run caught a 14.60 ms first-click outlier (later clicks at
most 0.20 ms, range 2.00 ms, toggle 0.70 ms). The row handler redundantly called
`focus()` after changing row styles, which can force synchronous layout. That
call is removed: native mouse clicks focus the existing `tabIndex=0` row, retaining
Delete keyboard behavior without a layout-triggering focus call in activation.
Final app rerun: **3/3 passed**, including native row focus, click/toggle/range,
Delete and undo in both editors and Nvidia. Final activation maxima: small 3D
**0.10 ms**, cadnano **0.20 ms**, Nvidia single **0.50 ms**, range **1.00 ms**,
toggle **0.70 ms**. Small three-feature UI deletion: **245.44 ms**. Nvidia final
routing-group deletion (six children, 77 → 76 top-level rows): **32.865 s** through
the UI; undo restored 77 rows. The preceding run measured 28.271 s for that same
UI deletion but failed the old first-click latency assertion. These include
native replay, response generation/transport, synchronization and browser wait;
they are not directly comparable to the isolated native timings above.

All 11 distinct focused browser checks now pass across the recorded runs. No
broad suite was run. Original Nvidia bytes remained unchanged. Launcher cleanup
verified every owned temporary workspace/cache/browser root absent; no test part
or assembly was retained. Only reports, scripts and screenshots remain.

## Evidence and reproducibility

- `frontend/e2e/feature_selection.spec.js`: real app click/toggle/range/Delete/undo,
  no selection geometry requests, visible geometry and latency checks. Nvidia test
  requires the local workspace fixture and skips explicitly when absent.
- `tests/test_feature_multi_delete.py`: atomic producer/consumer and routing-child
  deletion, invalid/stale input isolation, one undo and independent native replay;
  assembly source preservation.
- `.development-artifacts/feature-selection-20261208/benchmark.json`: exact timings,
  source digest, baseline/candidate validation, response-phase result.
- Same evidence folder retains benchmark/launcher scripts and named screenshots.
  Temporary workspaces, caches, document sessions and browser profiles are removed
  in launcher `finally` blocks, including after failure.

Earlier benchmark attempts exposed an incorrect validation-report assertion and a
missing multiprocessing main guard; they were corrected before the clean run.
No numbers from those aborted attempts are included in the table.

HC3 admissions were resumed after validation with the same verified frozen runtime
and native/chemistry case receipts. The prior execution record is retained; the
existing progress monitor now follows the new execution folder. Resume receipt:
`.development-artifacts/feature-selection-20261208/hc3-resume.json`.

## Click-away follow-up — December 8, 2026

Document capture handlers clear feature selection/highlights before viewport tools
consume the pointer event. Row controls preserve selection; click-away resets the
Shift anchor, and panel disposal removes the document listeners. Applying
`user-select: none` after host layout initialization prevents lingering native
text selection after Shift-click.

Four focused unit tests and both real-app flows (3D and cadnano) passed. Cadnano's
cleared canvas matches its original unhighlighted pixels; 3D's highlight layer has
no visible children, with the model still visibly rendered. Screenshots inspected.
The first 3D test used a click coordinate outside the resized canvas and timed out;
using the actual canvas width corrected the test. Final combined run: 2/2 passed.
All three isolated browser scratch roots were removed. HC3 was gracefully drained
and resumed with its unchanged frozen runtime and retained receipts. Evidence:
`.development-artifacts/feature-click-away-20261208/`. `main.js` delta: zero.
