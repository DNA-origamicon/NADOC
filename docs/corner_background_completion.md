# Corner frontend and backend completion

Implemented November 28, 2026. Apply commits the native Corner command and its
feature history, transfers provisional base-level geometry, and closes the tool.
It does not wait for molecular fitting or the whole-model screen. Topology
validation and truthful recipe recording remain synchronous; editing an older
Corner still proves/replays its source and suffix before committing.

A nonmodal spinner reports placement/checking/refinement. The editor remains
available. Compatible table placements are projected as soon as the worker has
constructed them. A lookup miss initially keeps the base-level preview, then uses
the native fit. This implementation does **not** deform an incompatible nearby
angle into a purported exact lookup result. After screening/refinement, only the
derived display is replaced. Failures remain visible with Retry.

The screen checks whole-model severe contacts, ring piercing, backbone bond
lengths and Corner bridge angles. It is geometric screening, not oxDNA/NAMD
validation. The unfolded illustration remains the inexpensive straight-view
projection; the verdict applies to the posed model. No molecular phase constants
or part topology are changed by background results.

## Ownership and persistence

- One low-priority spawned worker, one native math thread, at most eight document
  snapshots waiting; a ten-minute deadline stops runaway searches.
- A content key binds the entire molecular environment, current provider/runtime
  code and table bytes. Document metadata (including its name) and construction-history blobs
  are excluded. Geometry/sequence edits invalidate the result; metadata edits
  reuse it. This is conservative whole-model invalidation, not a claim that an
  edit to any distant cluster can always reuse a contact screen.
- Results never write to the active Design. The frontend checks document,
  revision and object ownership before applying them. Active interactive tool
  previews defer the display replacement until they close. Closing the document
  cancels its job; server shutdown reaps the process and shared memory.
- A bounded local SQLite cache retains provisional display, screening/provenance
  and checked atomistic models. Save/reopen can reuse these results on this
  computer. A missing cache starts the checks again; cache contents are not part
  of the portable `.nadoc` construction history.
- Native geometry-dependent exports and new native-input simulation jobs require
  a checked input. Sequence exports remain available. The canonical atomistic
  builder and its memory cache reuse the checked model, including native PDB's
  fast-bridge request. Explicit trajectory/custom-coordinate reconstruction
  retains its own provider and existing checks; this screen does not certify
  such separately supplied coordinates or physical simulation results.

The packaged numeric archive and its provenance limits are described in
`backend/library/corner_tables/square-v1/README.md`. Existing source-sidecar
contracts retain support for future oxDNA receipts. None are supplied here.

## Verification

Focused backend checks cover provisional creation without an atomistic build,
native replay, edit/suffix replay, undo/redo, stale prepared commits, cache identity,
worker failure/cleanup, persistence across the worker process and serialized
reopen, whole-model validity of a 2x3 80-degree lookup, and exact reuse of the
checked atomistic model. Focused frontend checks cover asynchronous completion,
editing/undo/document changes, assembly transitions, active-preview deferral,
retry, prepared Apply and API synchronization.

The isolated browser workflow creates native 2x3 square bundles of 203 bp, cuts
at 100 bp, applies 80- and 82-degree corners, performs a metadata edit while the
spinner is present, and waits for a successful terminal screen. It asserts that
the popup closes before validation completion and retains exactly one Corner
feature. Both tested angles pass the geometric screen. No simulation is launched.
The 80-degree resulting scene was visually inspected.

Reproduction (serial, with the launcher's failure-safe scratch cleanup):

```sh
NADOC_HISTORY_E2E_CORNER_PROGRESS=1 just validate-safe .venv/bin/python scripts/run_deformation_history_e2e.py
```

Browser timings are end-to-end observations in software-rendered Chromium, not
solver-only timings. The five-second cold completion target must not be inferred
from the asynchronous workflow. Final measured timings are recorded below.


The final timing harness starts its clock in the browser's Apply click handler,
rather than before Playwright's actionability wait. Popup-close observations are
conservative end-to-end measurements; completion is timestamped by the frontend
validation event. Earlier automation-start measurements are superseded.

| 2x3 square, cut at 100 bp | Apply click → editor ready | Apply click → checked result shown | Worker fit/screen/projection | Metadata edit during check |
|---|---:|---:|---:|---:|
| 80° exact lookup | 5.14 s | 20.92 s | 9.25 s | 1.54 s |
| 82° off-table native search | 5.05 s | 43.10 s | 36.94 s | 1.23 s |

Each reported case started with a fresh isolated server/cache. These are single
observations in software-rendered Chromium, not a universal latency bound.
Worker time excludes process/import startup, final model serialization/cache
writing and frontend delivery/rendering. Both models passed contact, ring,
backbone-bond and bridge-angle checks. The strict five-second target remains
**unmet**, although editing resumes well before checking finishes.

The final timing run exposed ISSUE-278: a null placement during an off-table
search caused status-poll HTTP 500 responses. The worker still completed, but the
console-error gate correctly failed the run. The status payload fix and two
regression cases pass, and the fresh 82-degree app rerun passes without console
errors. The passing 80-degree timing does not use that null-placement branch.
All five browser/smoke scratch roots were independently verified absent.

Legacy/patterned seams with remapped IDs remain subject to the existing
`CORNER-PATTERN-FIT-20261128` recognition limitation in the issues ledger. This
change does not alter that molecular dispatch or establish sub-five-second
performance for arbitrary cross-sections, pattern copies or every editor tool.

Focused results: 44 backend tests and 63 frontend tests passed. All 29 required
UI smoke checks passed; smoke scratch was verified absent. `main.js` line-count
delta for this task: 0.
