# Shared part history

Status: verified in the running app on December 8, 2026. Scope is ordinary
part editing through one backend process; see the durability and distributed
ownership limits below.

## Contract

Loadouts retain separate construction feature histories. Undo/redo is a single
chronological editing chain for the part, spanning its loadouts and editor
handles. Selecting a loadout is navigation: it neither adds an undo step nor
clears undo/redo. Editing Main, selecting Alternative, editing Alternative and
undoing twice must reverse those two edits.

The feature log is not the complete do/undo journal. It describes the current
loadout's construction, including recorded edits to that construction. Saved
project revisions retain earlier saved states. The existing undo implementation
is an in-memory, 50-step chain; this change does not yet provide durable undo
across server restart or closing the last handle.

## Implementation

`shared_part_sessions.py` binds ordinary document handles with the same part ID
to shared content, loadouts, undo/redo, revision and save cursors. Handle lifetime
identities remain distinct so closing/reopening a window cannot revive an old
asynchronous publication permit. Opening another part and Save As detach the
handle; they do not overwrite sibling windows' state. Calculation/build scratch
sessions remain explicit transient scopes, excluded from recovery and editor
discovery. They are not alternative editable owners.

`part_session_recovery.py` reconciles cached handles by exact content and saved
revision ancestry, never by mtime. Conflicting unsaved states are preserved and
reported, and cannot be reopened as independent writable histories. Recovery
runs before cache pruning so unresolved alternatives cannot be discarded first.

Recovery writes one compressed atomic owner record per part, with lightweight
handle references. The record names all handles so a crash between individual
window writes cannot restore parallel unsaved versions. Missing owner records
fail closed; preserved legacy files are not silently substituted.

Server-sent revision invalidations reach independent browser contexts and API
writers. Same-origin broadcasts also match the part ID. Refreshes are coalesced;
unknown remote history changes invalidate cached recovery bodies. Full-history
backfills are bound to the exact source revision to reject late responses.
The invalidation poll is 100 ms with a 150 ms client delay to allow the originating
response to arrive; these are scheduling intervals, not measured end-to-end
latency guarantees.

Workspace saves serialize revision publication and atomic portable-file
replacement. Undo across loadouts restores inactive branch bodies before
advancing observed save cursors, so an old body cannot be mislabeled as a newer
saved revision.

This implementation shares ownership within one backend process. Independent
servers/offline file copies still require revision conflict detection; universal
distributed single-writer ownership has not been implemented or verified.

## Nvidia v10 investigation

The runtime workspace file had SHA-256
`587992a648a47a8d2e15a0e52f63dfc07caa8ddbbac2af9c8eb14717ed535ddd`.
Its Main branch contained 58 features and matched the revision-store head
`64f77b6fd32438069359f7e435ad92c9887536ae115029dccfcc4c770baa3b72`
in all content fields. Its nine revision objects formed one linear chain.

Five recovery handles referenced this part. Their feature counts were 58, 77,
78, 79 and 79. Each entire cached content state—not just its feature log—matched
its recorded saved revision. These are stale ancestors, not unsaved alternatives.
No source design was modified, republished or certified by this investigation.
The final read-only running-server audit confirms all five handles share one
owner, expose 58 features, and match the entire saved document. Its source hash
is unchanged. No history rows or molecular content were rewritten.

## Focused verification

- 238 backend checks passed: shared sessions/cache/recovery, cross-loadout undo,
  save snapshots/conflicts, assembly-context editing, asynchronous lifetime,
  headless construction and response caching.
- The 74 selected headless oxDNA checks initially had 70 passes and four failures:
  job-origin lookup assumed every legacy feature had a label. Optional labels now
  remain null; all five affected iteration tests passed on recheck.
- 48 frontend checks passed; the final sync retry refinement passed all five
  module checks (49 distinct frontend cases overall).
- Actual Chromium flow passed in three independent browser contexts: two 3D
  editors and cadnano. It exercised shared edits, real loadout selection,
  keyboard undo twice and redo twice across loadouts/windows, plus cadnano undo.
  Observing one remote edit in both editors took 517 ms including mutation and
  assertion polling. This is one small-part observation, not a latency guarantee
  for Nvidia or every operation.
- Nvidia's five live handles match the whole saved document and share one owner.
  The file hash above was checked again after validation.
- Isolated browser workspace, display cache, test bridge, reports and traces were
  removed; no test part was published. Main `frontend/src/main.js` LOC delta: zero.

Evidence: `.development-artifacts/shared-part-history-20261208/`. Full-suite
regression debt is unchanged. Ruff found an existing unused `report` assignment
in `crud.py` outside this change; other checked changed Python modules passed.

## HC3 coordination

HC3 was paused at the user's request to release the shared validation lock.
Completed checkpoints were retained. Three unfinished chemistry stages were
stopped and their partial outputs retained under the evidence directory;
resumption reruns those stages. After validation, the queued service relaunched
the same frozen runtime and campaign arguments under the original resource
wrapper, using `campaign-history-validation-resume-20261208` for execution logs.
The new coordinator's status is `running`, and worker admissions were observed.
