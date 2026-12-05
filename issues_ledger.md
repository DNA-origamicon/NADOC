# Issues & bugs ledger — "fix next issue" loop

## ISSUE-303 — [x] Welcome activity lost Delta identity (2026-12-04)

The activity summary omitted cluster_name, resolved GPUs only against Alpine, and
hardcoded oxDNA as local. Preserve top-level/nested saved cluster identity and
actual execution target; display Delta GPU/scheduler badges for part and assembly
rows. Regression coverage includes API, rendering and completion clearing.
Read-only native evidence also confirms skip acceleration on Delta Slurm 25000605:
four plateau bridges bypassed 13 relaxation chunks; completed 0:0 in 34m14s.

## ISSUE-302 — [x] Delta parity and destination progress (2026-12-04)

Extend shared cluster execution to oxDNA, SNUPI and mrDNA, including assemblies.
Persist the actual destination through submission, reconciliation and results;
show Delta in progress and card details. Native NAMD is verified; other engines
have UI/API and lifecycle coverage with native qualification explicitly pending.
See `docs/delta_integration.md`.

## ISSUE-301 — [x] Delta wizard selection did not select a remote execution target (2026-12-04)

Delta discovery previously left the wizard's runnable target local. Carry the saved
Delta cluster/account/partition through the shared Slurm lifecycle, isolate sessions,
and synchronize the Clusters card. Also fix orphan preparation progress, show GPU
time limits, and include minimization in Display MD Refresh. Live Delta NAMD,
cancellation, frame retrieval and verified downloads demonstrated; see
`docs/delta_integration.md` for evidence and remaining live qualification scope.


## ISSUE-300 — oxDNA start/resume tests outpace asynchronous settings save (2026-12-04, OPEN)

Focused `oxdna_jobs_panel.test.js` has five failing assertions: three never-run
job states expect `startOxdnaJob` before it is called; polling expects Starting
while the control still says Saving settings; the following production-resume
case observes the prior slow-start call. The suite uses fixed microtask flushes.
An isolated copy of HEAD's unchanged `oxdna_jobs_panel.js` with the same test
file reproduces exactly 5 failures / 142 passes, matching the Delta-pane change.
This establishes that the Delta additions do not introduce these failures; the
underlying save/start timing contract still needs diagnosis. Temporary baseline
source/test copies were removed in a finally block. No simulations were run.

## ISSUE-299 — Sweep edit leaves scaffold sequence target stale (2026-12-04, FIXED)

G-clef loadout editing fails at F5 Assign scaffold sequence after changing a
Sweep point: native scaffold routing changes its nick-derived strand identity,
but the downstream explicit sequence selector retains the old ID. Reproduced
with native Sweep → Auto Scaffold → Full Sequence. Edit-time binding now uses
independently replayed source selections and unique directed-helix ownership;
it persists the new selector in the rebuilt feature. Missing or ambiguous
ownership still refuses atomically. Source files/loadouts are not migrated.
Focused coverage includes independent replay and undo/redo, split ownership
refusal, and new-loadout UI Apply/save/reopen.
Validation: two focused regression tests, eight recipe-edit tests, and the
isolated new-loadout browser test pass; scratch cleanup verified.

## ISSUE-302 — Free Corner-style Join is confused with opposed-cluster Corner (2026-12-02, OPEN, experimental)

A `FreeClusterJoinRequest(method='corner', mode='free')` also contains
`fixed_cluster_id`. `part_join_command.is_cluster_corner` therefore returns true
and selects the older `propose_corner_join` replay path instead of the recorded
free-pose builder. `corner_seam_placement.corner_insert_links` uses the same
insufficient method/field discriminator and can assign the older Corner fitting
provider to the new free-style operation. Imported point-picked Join passes;
that does not qualify free-movement replay or molecular placement. Preserve the
separation described in `docs/cluster_join.md`; correcting provider admission
needs focused replay and geometry validation. No geometry change made here.
Schema-only reproduction (no design generated):
`.development-artifacts/git-corner-join-integration-20261202/free-join-classifier.json`.

## ISSUE-301 — [x] Beveled Join browser test selects two Method controls (2026-12-02)

The imported browser test used an unscoped exact `Method` label, matching both
the existing workflow selector and new seam-method selector. Scope it to the
`Joining method` group. Isolated Corner-style preview/Apply now passes; preview
visually checked, test designs/revision stores/screenshots/credentials cleaned.
