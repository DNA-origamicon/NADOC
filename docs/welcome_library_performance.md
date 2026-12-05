# Welcome library performance

Nested Git design repositories (2026-11-04): hidden entries such as `.git` are
pruned at every depth before scanning. Ordinary nested design folders remain
selectable, including an empty `Shared Designs` checkout. Setup and explicit Git
handoff are documented in `START.md`; this does not add automatic synchronization.

The welcome screen waits for current file metadata before exposing initial click
targets. Simulation-size enrichment then updates cells without rebuilding rows.

## Loading sequence

1. `ui/library_panel.js` reads `nadoc:library-files:v1` from `localStorage` as
   a fallback. Initial loading shows “Loading files…” rather than stale targets.
2. `GET /api/library/files` returns current `.nadoc` / `.nass` metadata and
   folders. This walk prunes engine-owned simulation trees.
3. `GET /api/library/disk-usage` returns simulation bytes keyed by normalized
   design path. The frontend merges these values into the visible rows without
   replacing rows, losing focus, or changing their order. Even with Size selected,
   background replies leave ordering stable; explicit sort/filter actions use the
   latest sizes. This avoids a full tree rebuild on every disk-usage retry.

Network failure restores the cached or already-loaded tree. A generation
counter prevents an older refresh from overwriting a newer one.

## Lightweight startup (December 3, 2026)

`src/startup.js` starts the current file request while the small welcome UI loads.
It does not statically import the editor. Job/peer polling waits behind the first
listing; the editor module graph starts once the lightweight panel is mounted,
in parallel with completion of the listing. Development builds also warm the
module graph at server start and preload the entry at low priority. The welcome panel
no longer pulls the editor client through `job_activity.js`'s imports.

`app/welcome_startup.js` hands the existing panel to the editor without recreating
rows, timers, or a second initial scan. Early menu and keyboard actions wait for the
editor's explicit readiness promise and retain the chosen target. Early part
clicks overlap server preparation with editor initialization; see
`docs/part_loading_performance.md`. Direct New,
Open, part-instance, and shared links retain their editor boot path.

Local Chromium/Vite measurements against the real workspace (414 metadata entries):
initial navigation to rendered file targets fell from 8.79 s to 1.13, 0.95, and
1.08 s in three repeated startup measurements. The final strict startup/handoff check
passed at 1.17 s, including early-menu action and stable-row assertions. File
responses in these runs took 126–185 ms. This measures welcome plus usable file targets, not completion of
3D-editor initialization. An earlier immediate-close/restart run had a 10.19 s
backend response, and a combined functional/performance run reached 2.97 s
(1.83 s in the file response). These results do not guarantee two seconds under
backend load. Run the timing spec independently with `--workers=1` to separate
startup cost from preceding editor workloads.

`frontend/e2e/welcome_startup.spec.js` records navigation-relative first-row paint,
enforces a two-second budget, checks one listing request, preserves row identity
and position through editor handoff, and
exercises an early File → New click without creating a design.

## Identity migration

Legacy duplicate design identities still receive the same whole-workspace
reconciliation, but it is not part of the listing response. The first library
request schedules one deduplicated background audit per workspace/backend
process. Opening a `.nadoc` continues to reconcile that file authoritatively.

Any migration write uses a temporary sibling plus `os.replace`, so a concurrent
open can see either the old complete JSON or the new complete JSON, never a
partially-written file.

## Simulation directories

The metadata walk returns an engine-owned root folder so the existing “show sim
folders” option remains meaningful, but it does not descend into job/run
contents. These trees can contain thousands of trajectory and checkpoint files
that are irrelevant to the design-file tree.

The pruned root names must stay aligned with `frontend/src/ui/sim_folders.js`.
Names ending in `_jobs` are also pruned by convention.

## Validation results (2026-11-02)

The metadata walker uses `os.scandir` and checks root exclusions once instead of
repeatedly constructing and relativizing paths for every nested entry. Under the
top-level `validation` directory it discovers `.nadoc` / `.nass` files at any
depth, but only stats and returns folders that are ancestors of those documents.
Result-only folders are omitted; ordinary empty user folders remain visible.
No files are moved, rewritten, or deleted, and every refresh discovers additions
and removals without a stale listing cache.

On the current workspace this reduced the response from 3,624 entries to 222,
preserving all 204 parts/assemblies (including the three validation parts).
Standalone listing time fell from 0.69–0.70 s to 0.10–0.11 s. Live request timing
remained variable; this does not establish the cause or resolution of the
reported 20-second quick-open/close stall. Regression coverage is in
`tests/test_workspace_listing.py`.

## Running simulation location

While the welcome screen is visible, `ui/library_panel.js` polls
`GET /api/jobs/active` every four seconds. A design with an active simulation
shows a spinner and an execution-location tag immediately after its part name:

- `Local` for work running on the NADOC host;
- `Alpine(GPU type)` for a remote SLURM job, with the GPU inferred from its
  selected Alpine partition; or
- `RunPod(GPU type)` for a rented pod, using the GPU selected for that job.

The active-job response carries the display-only `accelerator_name`; simulation
ownership and concurrency decisions continue to use `execution_target` and
`resource_class`. Missing hardware metadata degrades to `Alpine` or `RunPod`
rather than hiding the active simulation.

## Historical performance reference (before the December 3 stability change)

Measured 2026-08-09 against the development workspace (75 GB, 8,459 files, 193
`.nadoc` files):

| Operation | Before | After |
|---|---:|---:|
| Welcome listing response path | ~4.22 s | ~22 ms |
| Disk-usage enrichment | included above | ~66 ms cold / ~12 ms warm |
| Browser reload first paint | waited for network | immediate from cache |

The former response synchronously parsed about 89 MB of design JSON for the
identity audit and recursively traversed the complete simulation tree.

## Regression coverage

- `tests/test_design_identity_api.py` covers asynchronous legacy-identity repair.
- `tests/test_design_disk_usage.py` covers split disk enrichment and simulation
  tree pruning.
- `frontend/src/ui/library_panel.test.js` covers cache persistence and disk-usage
  merging.
- `frontend/src/ui/job_activity.test.js` covers execution-location tag formatting.
- `tests/test_jobs_active_execution_target.py` covers remote GPU-name enrichment.

## Cluster activity identity (December 4, 2026)

The existing four-second activity poll preserves `cluster_name` in `/jobs/active`
for NAMD/oxDNA and nested solver settings. GPU labels resolve from that cluster's
profile. Remote oxDNA retains its actual execution target, so welcome badges say
Delta and local resource guards do not mistake it for desktop load. The same row
renderer handles part and assembly files; finished jobs lose their activity badge.
