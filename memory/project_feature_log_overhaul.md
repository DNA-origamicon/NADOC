---
name: Feature Log Overhaul + Tabbed Sidebar
description: Architecture, critical files, and design decisions for the snapshot-bearing feature log, edit endpoint, broken-delta detection, and the three-tab left sidebar. Read before touching feature_log, mutate_with_feature_log, _seek_feature_log, or the left sidebar tab strip.
type: project
originSessionId: 9f1bf930-958e-498b-bcf5-3b65f7fbdd52
---

# Feature Log Overhaul + Tabbed Sidebar (commit 873f3e6, branch feature-log-update, 2026-05-02)

## Current state and navigation

December 8 pattern replay correction: removed the generic 50,000-nucleotide
command refusal in `part_proof_commands`. It incorrectly multiplied all source
helix spans by pattern instances, including unselected DNA for overhang-only and
nanoparticle-only patterns, and was an unsupported production-size limit.
`Plasmonic_strain_gauge.nadoc` failed at F8 with 7,270 × 12 = 87,240; after the
fix all 12 saved commands independently reproduce. An isolated native attachment
of the first nanoparticle's first handle to the original OH1 succeeded (4.46 s),
and the resulting 13-command recipe independently replayed after JSON reopen.
The workspace source was unchanged; no candidate design was published. Native
input/reference/occupancy validation remains. Regression coverage includes
recorded 12-instance overhang and nanoparticle patterns beyond the old estimate.
Local evidence: `.development-artifacts/plasmonic-pattern-proof-budget.json`.

December 6 linear-pattern stage: ordinary parts accept clusters, strands, indexed
domains, proteins, nanoparticles and native overhangs. Shared tool sections expose
an accumulated, scrollable selected-source table with retained canonical highlights
and automatic validated previews for all six types. December 7: preview solids
use posed DNA-axis cylinders, nanoparticle spheres and atom-bounds protein ovoids
with the existing renderer’s 0.18 nm padding. These are display-only proxies.
Bare nanoparticles/free proteins use immediate local draft transforms with cached
protein bounds and reusable instance buffers; native validation still gates commit.
December 8: next-helical-period overhang drafts use indexed terminal sites and
cell occupancy with the Locations tool's crossover lookup. Both draft and native
copy check the entire overhang span, reserving earlier instances. Period searches
no longer generate source nucleotide geometry. Unsupported poses retain the native
fallback; asynchronous native validation still gates Confirm. Browser measurements:
selection-to-buffer 9–27 ms, draw submission 64–130 ms on SwiftShader. A universal
visible <100 ms guarantee remains unverified. Local/native transforms, commit,
saved reload and independent replay passed; OFF/ON screenshots were inspected.
See the manual-review row for measured local versus rendered-frame latency limits.
Row removal/close releases
selection; stale preview responses are discarded. DNA can create independent translated
copies or occupy unique vacant existing sites (0.05 nm matching tolerance).
Overhangs use valid native staple-end extrusion sites, report skipped positions,
and retain sequence/parent ownership. December 7 adds recorded `next_helical_period`:
per-source same-helix search at 21 bp (HC) / 32 bp (SQ) multiples, skipping unavailable
arrow-valid staple ends and reporting exhaustion. Selection defaults to the attachment
axis; reversed custom axes search backwards. Counts include originals. Initial bounds: unposed XY overhang roots
(with at most one identity frame); existing-site DNA excludes loops/skips,
native residues, binders/extensions and base/domain poses. Authored strand loops
and chained overhangs are refused for independent DNA too. Stable identities, saved inputs and changed
attachment strands survive replay/edit. Assembly patterns remain whole-origami.
See `linear_pattern_selections.spec.js`, `test_linear_pattern_selections.py`,
and **MV-LINEAR-SOURCES-20261206** for coverage and the manual review charter.
Automatic cluster ligation awaits that review. Main.js Δ: 0.

December 8 shared-part history correction is verified in app. Ordinary handles
for one part share content and one chronological undo/redo chain across loadouts;
selection does not clear undo. Distinct async handle lifetimes and transient
calculation scopes remain isolated. Recovery uses one atomic part owner record
and exact saved ancestry; unknown conflicting unsaved legacy states fail closed.
Server invalidations reach independent 3D/cadnano browsers and API writers.
Nvidia v10's five live handles now share the saved 58-row Main, with source hash
unchanged. 238 focused backend checks, frontend contracts and the three-context
browser flow passed. Undo remains in memory (50 steps), and ownership is local
to one backend; distributed/offline ownership is not claimed.
See [contract, evidence and limits](../docs/part_history_sync.md).

December 8 Nvidia deletion follow-up: opening prepares native replay boundaries;
exact tip reuse still compares the complete authoring state. Replay cache stores
private process-local execution bytes, not saved recovery bodies. Exact adjacency,
occupancy and completed routing-solve caches avoid repeated unchanged checks.
`part_edit_geometry.py`/`edit_geometry_dependencies.py` reuse appearance geometry
or regenerate affected helices, preserving solved Corner landmarks only when
owners, links and endpoint frames are identical. Unknown scopes use the full path.
The browser merges partial straight geometry and uses one-use native-mesh receipts
to avoid redundant matrix writes. RTX 3080 Ti keydown-to-frame measurements:
Nvidia group 928 ms, color 612 ms, local routing 947 ms, sequence 958 ms;
strict sub-second assertions passed. These four cases are not an all-feature or
percentile guarantee; full viewport rebuilds on scaffold-coverage changes remain
an optimization opportunity. Initial preparation takes ~9 s. Full evidence and
limits: [feature selection report](../docs/performance/feature_selection.md).


December 8 feature selection: click/Ctrl/Meta/Shift selection is isolated from
history seeking in `ui/feature_log_selection.js`. `scene/feature_highlight_layer.js`
toggles cached 3D point objects, and cadnano uses cached element keys. December 12:
inactive 3D highlights now invalidate without scanning live geometry; the next
selection builds immediately from current display entries. Active selections still
refresh after document/display changes, with duplicate events coalesced. Focused
overlay and loop/skip checks pass. The inactive path was included in the combined
stage22 NP attachment app runs and final 29/29 smoke; its isolated timing benefit
was not measured. See [the attachment qualification](project_nanoparticles.md).
Clicking outside the feature rows
clears selection/highlights and resets the Shift anchor; row controls remain usable.
Delete submits all selected rows
and routing children to one native replay transaction, preserving dependencies,
source/revision checks and one undo. Assembly-owned rows use assembly replay;
embedded part edits remain source-owned. Timings, coverage and limitations:
[feature selection report](../docs/performance/feature_selection.md).



December 8 incremental history edits: native proof can resume at an exact cached
whole-feature boundary before the edit. Cache keys include the executor identity,
root, pinned inputs and ordered command parameters. Recovery snapshots never serve
as proof; final authoring-state comparison and stale-source/CAS checks remain.
Cold independent audits still replay from the root. The cache is process-local;
a fresh worker or eviction still requires cold replay.
Sequence-only replacement and assignment responses compare all authoring fields
before advertising `geometry_unchanged`. Clients retain coarse geometry/axes;
atom inventories and sequence overlays may still refresh for changed chemistry.
The sequence-effects inventory explicitly leaves unknown commands unclassified;
it does not skip arbitrary downstream native commands. History requests avoid the
global busy modal; asynchronous history progress is nonmodal with cancellation.
Later edits remain protected by revision checks, not optimistic merging.
Measured native Nvidia V10 F78 deletion: cold 11.82 s / 235 command executions;
warm 0.437 s / 13 executions, both without viewport geometry generation. Workspace
file unchanged. Focused backend/frontend checks pass. Real Chromium delete click
on a native two-helix fixture preserves geometry, the subsequent color edit and
168 visible backbone entries; zoom works during an artificially delayed response
and no geometry request occurs. Test workspace/caches are removed on exit.
Validation caveat: the combined smoke run hit its authorized 2 GiB development
limit in experimental routing. With those unrelated cases excluded, 25/26 smoke
checks passed; Close Session initially timed out at welcome visibility, then passed
alone (49.5 s). Assembly teardown also passed. Optional SQLite display-cache lock
warnings fell back to native geometry. Do not describe this as a clean full-suite
pass. All owned scratch roots were removed. `main.js` LOC delta: 0.
Evidence: `.development-artifacts/incremental-history-20261208/`.


December 8 production-limit correction: the old 30k-node / 2 MB / 25 ms capture
budgets, fixed replay deadlines, and ordinary history-row ceilings are not product
requirements. The user explicitly withdrew these unsupported constraints. Read
CLAUDE.md's verification law before adopting a historical budget. HC3/test-process
limits apply only to development checks; they must not become design-admission
rules. Cancellation, stale-source checks, truthful replay, and actual format/engine
requirements still apply. Older archived instructions to preserve fixed budgets
are superseded, not evidence that those budgets were measured.
The associated audit found additional specialized restrictions still needing a
transport/schema migration: 16 MB evaluation output buffers, 2 MB transform
prefixes, recipe-envelope byte/node/row ceilings, and the disabled registered
batch host's 64-row scope. Their presence is not evidence for introducing the
same restriction elsewhere. Optional cache eviction and explicitly authorized
numerical scopes are separate. Local detailed findings and test evidence:
`.development-artifacts/production-limits-20261208/`.
Validation: focused regressions pass after replacing obsolete default-limit
expectations with acceptance checks (explicit test-only budgets still tested).
Isolated Nvidia v10 F78 native deletion: 11.176 s, 79 to 78 rows; independent
bare-part audit verified all 228 remaining commands and physical references,
without recovery snapshots. Original workspace file unchanged. This is not a
published-revision audit. Full viewport response succeeded once (~80.5 s), but
a cold straight-view attempt exposed non-finite Corner environment coordinates
(`atomistic_helpers.py:657`); that separate geometry failure remains unresolved.


December 8 optional recovery checkpoints: the cumulative 8 MB encoding refusal
is replaced by bounded copy-on-write checkpoint retention. Full recipe commands
and input sources survive eviction. Native long replay/prefix generation samples
by measured work/row interval; navigation restores a retained checkpoint and
replays missing suffixes, with native fallback for missing/corrupt bodies.
Independent proof never consumes recovery. `NADOC_RECOVERY_CACHE_BYTES` controls
encoded retention (default 8,000,000; zero supported), separate from transport,
execution and process memory limits. Legacy/parked organization recovery stays
intact. Client merges respect explicit body/diff eviction. Nvidia 229-command
rebuild: 10.69 s, 19 checkpoints/5.13 MB, reopened tip 52 ms; no design published.
Focused backend contracts, 18 frontend tests and a zero-cache Chromium flow pass.
See [policy and measured limits](../docs/performance/recovery_checkpoints.md).

December 5 unsupported-history warning: `part_history_support.py` checks roots
and existing versioned command metadata without replay/certification. Read-only
part and instance endpoints drive `ui/part_history_warning.js`: an accessible
warning beside the loadout selector or assembly row explains that the part may
load but its history is not replayable and may result in errors. Assembly checks
are deduplicated and bounded-cached by source version until document reset;
late responses cannot mark a replacement document. Absence of a warning is not
proof of replay. Real part/assembly hover coverage and focused tests passed.
Unsupported legacy regeneration remains open (ISSUE-82).

December 4 cluster selection latency: identity Make Cluster responses and admitted
placement-preserving dissolves now advertise `geometry_unchanged`; desktop clients
retain geometry instead of recomputing/transferring it. Identity exact-base
placement inheritance avoids per-nucleotide ownership scans; posed sources retain
the existing frame comparison. Creation rows expose Revert (truncate this row and
its suffix, undoable), including the rootless overlay recovery route.
`tests/test_cluster_selection_latency.py` constructs a native 2×3 square bundle
(64 bp), groups each 1×3 layer by exact bases, checks fresh geometry equality,
JSON reopen and independent input replay. `frontend/e2e/cluster_latency.spec.js`
exercises strand selection → Make Cluster, dissolution, Revert and Undo with a
500 ms per grouping-operation assertion including two animation frames.

December 4 Sweep edits with explicit scaffold sequencing: `part_recipe_edit`
collects scaffold selection evidence during independent source replay, then
`part_sequence_edit_binding` rebinds a missing sequence target to the unique
scaffold occupying the same directed helices. The rewritten target is stored in
the rebuilt feature parameters; ordinary independent replay remains strict.
Shared/split/merged footprints refuse rebinding. No recovery snapshots or
first-scaffold fallback are used. Regression: `test_sweep_sequence_edit.py`;
the new-loadout browser flow in `sweep_history.spec.js` now includes explicit
scaffold sequencing before the Sweep edit.

December 3 scrubber visibility: `ui/feature_scrub_rail.js` keeps the history
thumb inside the visible sidebar rail, below the sticky loadout bar. Scrolling
clamps only its displayed position; the selected history step stays unchanged.
Part, assembly-feature and assembly-configuration timelines share this behavior.
The panel resolves its current `.sidebar-column-body` after sidebar-stack
reparenting and captures non-bubbling column scrolls; bottom-following uses the
same owner. Five focused unit tests and three browser checks pass, including
read-only full-app VoltronCoreArm (94 entries), pinned through scrolling until
the selected feature enters view. See MV-76 for remaining coverage.

December1 Save Selection as New Part (File menu): `backend/core/part_selection_extract.py`
+ `backend/api/part_selection_save.py` slice a native (empty-root, cursor-at-end) part's
history to the selected helices and the entities wholly on them. Static contracts
cannot do this (extrusions/routing are all `PART_TOPOLOGY` barriers), so rows are
chosen from replayed per-command id effects, rebuilt via `regenerate()`, then
accepted only if replay recreates exactly the selection (no extras), entities and
Full geometry match, and `assess_part_history` verifies. Reported, allowed context
diffs: helix lattice-frame registration to an excluded feature, count-derived
cluster names. A dry-run `/preview` runs first. Boundary-crossing strands/
crossovers/posed clusters → `selection_needs_cut` with cut sites; the UI shows a
real "needs to be nicked/cut" dialog whose Continue is disabled (cutting
unsupported; user direction: focus on easily separable parts). Other refusals:
features that also create unselected entities (e.g. one bundle later split into
two scaffolds — no recorded split step yet), imported roots, protein/NP/part-group
seeds. Open part/session never changes. In-app flow is MV-72. User decision
2026-12-01: the new part's history pertains only to itself; no "derived from" row.
December1 **Import reconstructor** (caDNAno v2 + scadnano; import-dialog option
"Reconstruct features for NADOC?", `reconstruct: true` on `/design/import/{cadnano,scadnano}`):
`backend/core/import_reconstruction.py` compiles the ordinary importer's output into
native ops (helix-add-at-cell, helix-label, loop-skip-insert, strand-add per domain,
crossover-place[-batch], forced-ligation-create, ligate, strand-sequence after all
topology so native overhang detection syncs); `import_reconstruction_recording.py`
constructs via `recorded_authoring.construct`, records extensions (extension-upsert) and
detected clusters (Make Cluster), then requires exact topology/overhangs/extensions/
clusters under fresh uuid5 ids, nucleotide geometry equal up to one reported translation
(import recentring), agent bond-review gate, and verified replay; refusal keeps the
ordinary import + `reconstruction.status=refused`. Tracks reproduced exactly via add → extend
→ new native `helix-trim` (geometry-preserving inverse of extend; Properties panel track row).
New native `helix-label` command (Properties panel). Exact on
2x4sq, 18hb, Gur 6HB, VoltronCore.json (~70 s), Nanosynth arm and VoltronCore.sc (~160 s).
scadnano `?` (unassigned base) imports as N (warning). Voltron_Core_Arm_V6.sc exact (3,607 steps,
436 s — near the 3,800-op recipe cap). Refused: same-helix
bulge loopouts (forced ligation merges contiguous domains; caught by comparison), off-lattice/secondary-frame helices,
drawn loops, connections/proteins/NPs/deformations. MV-73.
Still planned: legacy .nadoc front end (VoltronCoreArmV2). (2) **feature-log reconciler**
— remove rows whose net effect cancels (e.g. end resized then restored), accepted
only by replay equivalence, since intervening rows may have read the transient state.

November24 nanoparticle navigation and group provenance: cold numerical prefixes
use `part_navigation_worker` rather than the synchronous executor that rejects
fits. Suppressed histories use the same prefix replay; suppression from an earlier
cursor reconstructs the complete recipe inside its existing job. Sidebar staple
group edits now record `staple-groups-set` with exact identities/membership, fixing
an unrecorded group change that blocked subsequent NP Apply. Server synchronization
must never trigger a group autosave. See the current nanoparticle project head for
the Plasmonic repair receipt and exact-state preservation.

November23 caDNAno source capacity: the existing pinned import now admits
500,000 source bytes, 16,384 array slots, 256 strands and a conservative
1,024-domain bound. The 16,384-nucleotide ceiling, 32-helix/2,048-width bounds,
source integrity checks and single-module restriction remain unchanged, as do
importer geometry and routing. This admits the original Gür 2016 source through
one replayable Import feature; shared scadnano transport retains its 100 KB cap.
Repair uploads still have their separate 350 KB transport ceiling, so a larger
embedded import can replay but cannot have its source replaced through that
upload host. Boundary coverage lives in `tests/test_part_cadnano_capacity.py`.

November17 Undo/Redo preview safety (ISSUE-215): client history entry points await
Move/Rotate cancellation and display restoration before issuing the history
request. Pending previews never become the base of a committed-pose delta.
Partial/base-selected or overlapping cluster ownership now uses authoritative
native geometry regeneration for cluster-only history responses; whole-helix
incremental transforms cannot express these placements or segmented axes.
Recipe repair checks authored data, not the viewport. Its separate Refresh
displayed geometry action cancels previews and regenerates the disposable display
without changing any feature or authored transform, reporting changed cached
nucleotide coordinates. This also recovers older contaminated display caches.


November15 guide prerequisite: bounded ordinary caDNAno uploads now call the
existing pinned `cadnano-import` command, retaining original source bytes and
F1 instead of beginning with an unrecorded imported snapshot. Optional import
relaxation uses the existing recorded fitting path. Oversize/out-of-contract
uploads keep the legacy path with an explicit unverified history response;
failed recorded construction does not retry legacy conversion. Focused coverage:
`tests/test_ordinary_cadnano_recording.py` verifies exact source bytes, publication,
saved/reopened replay, scope exclusions and failure atomicity. This does not
change the importer’s molecular geometry or broaden its qualification envelope.

November4 All Origami pipeline: `tools.design_archive.shared_pipeline` now builds
D003 from Fig.S71 plus Tables S2/S4 using 1,680 native construction commands from
an empty root, followed by recorded detection and rigid poses for four 22-helix
panels. All 210 staple sequences map exactly; 226 junction bases are explicit.
Source p7 supplies 3 nm spacing beyond image/table recovery. Helix updates record
v2 preserving unedited grid/frame/indel/twist fields; v1 replay remains unchanged.
The agent verifier avoids copying recovery caches while retaining every command
and final physical-state check (ISSUE-175/176). Saved/reopened replay and the
independent figure/table/native export audit gate publication. A converged rigid
fit is still not an equilibrated seed: unpaired scaffold loops retain their drawn
helical sites and junction strain remains. No molecular constants changed.
Only `.nadoc` files enter `workspace/Shared Designs/All Origami`; evidence lives
under `.development-artifacts/all-origami/`. Earlier evidence folders were moved
with a hash-preserving relocation index. Other first-five profiles still stop
before unqualified native compilation. See `tools/design_archive/README.md`,
`tests/test_shared_origami_pipeline.py` and `tests/test_d003_recovery.py`.
The compact qualification, exact artifact hash and general-pipeline gaps are in
`experiments/origami_publication_catalog/recovery/d003_20261104.json`.

November3 master integration: ordinary replayable scadnano import now honors the
optional rigid relaxation choice. Fitted cluster poses are applied in a private
session through the existing recorded Make Cluster and Move/Rotate operations,
then independently replayed before replacing the active document. The original
pinned import remains F1; replay uses explicit poses, not a rerun of the solver.
Unsupported fits retain the unrelaxed import and a visible skipped explanation.
Manual Relax Origami on a native recipe uses the same recorded operations, with
one atomic publication/undo and a current-source check after fitting.

November3 Sweep feedback: preview expiry preserves the preceding rebuild error
and its failing-feature attribution, appending reopen instructions instead of
erasing the error row. Expiry still disables Apply; Cancel releases the editor.
The reported `workspace/test.nadoc` source replays successfully. The user's
`(8,38,36)` endpoint reproduces a matched-end continuation-window refusal;
see [the routing follow-up](project_autoscaffold_single_strand.md).
These changes are in the integration worktree.
Validation: 10,016 frontend tests pass (1 skipped), the browser refusal/expiry/
Cancel check passes, and all 23 smoke checks pass; both browser scratch roots
were removed. `main.js` LOC delta 0.

November3 document provenance: meaningful metadata/loadout operations use a
separate journal; autosaves do not add feature rows. Ordinary newly recorded
loadouts have independent source/branch and portable revision verification.
Legacy missing history and protected simulation branches remain fail-closed.
See [the contract](../docs/document_operation_provenance.md) and
[user scope](feedback_document_operation_provenance.md). The filter now toggles
fine routing and document ops. November 6 adds explicit annotation/view-volume
checkpoints and their default-off filter; ordinary presentation autosaves remain outside history.

November2 scrubber representation fix: design-change notifications stop all
simulation panels. Idle CanDo/SNUPI controllers now leave the shared renderer
untouched; only a controller that prepared or hid the scene may restore it.
This prevents Full/Cylinder geometry reappearing over atomistic/surface views
after a seek. Pending compact loads retain cancellation/restore ownership.
Regression coverage: `frontend/e2e/feature_seek_representation.spec.js` and
the CanDo/SNUPI display unit tests.

**User scope decision, October25,2026:** clusters own geometry among grouping
constructs; Staple Groups organize strands (names/colors/selection). Retire the
experimental PartGroup / Groups and Placements migration and arbitrary named-group
Move selected members/compiler/geometry rollout from active requirements. Do not
revive historical “original full exit” clauses for it. Existing cluster and
individual-nucleotide Move/Rotate correctness, atomicity and qualification remain.
Experimental authoring controls are removed; referenced internals remain retirement debt.
Both organization gates stay off. October26: FH-23 closed and transform gates ON;
atomic cluster Apply and authoritative pose recovery are qualified. See the
[transform plan](../docs/audits/feature_history_20261014/transform_history_editor_plan.md#completion-audit-and-corrective-measures--october-27-2026) for the October27 audit, corrective measures and completed nominal-preview follow-up (`be9fe4aa`); no Move/Rotate performance task remains.

Make Cluster now records v3 placement-preserving intent; native geometry/axes,
recorded cluster lifecycle, dependency refusals and recovery are qualified under
FH-18. Posed/dependent dissolution remains an explicit refusal. See the
[current handoff](../docs/audits/feature_history_20261014/session_handoff.md)
for closure evidence and the next task; aggregate regression debt remains FH-27.

October28: FH-25 ordinary connection lifecycle and history-editor gates are ON.
Unequal direct Duplex registers now follow relocation/restoration without changing
molecular geometry; shared-host same-length sequence assignment preserves topology.
FH-26 core dependency repair and bounded native DNA candidate comparison are also
qualified; exact input receipts, prefix rebinding, Cancel and single Apply remain
mandatory. See the connection/repair plans and handoff for remaining core work.
FH-28 retained ordinary creation/recovery/publication is also qualified, including
autosave/disk restoration, post-restore editing and bounded repeated sessions.
Aggregate FH-27 regression acceptance remains open.

November1: FH-30, FH-34 and FH-35 close: ordinary NP application/pending alternatives,
scadnano source import and DNA-PDB conversion are qualified. The ordinary NP gate
is ON; both imports retain original bytes and explicit loss/identity contracts.
The follow-on campaign closes FH-33: bounded ordinary protein import and original-source
library placement are qualified, and the import gate is ON. See the
[protein contract](../docs/audits/feature_history_20261014/protein_free_import_contract.md#fh-33-source-and-placement-qualification--november-1-2026).
The next continuation closes FH-31/32/36 and enables their asset gates: ordinary
controls and historical edits use the existing worker, exact native ownership and
pinned sources. Generated recipes now compose native commands through final connections.
App/replay/undo/reopen and repeated bounded capture/publication evidence live in the
[current handoff](../docs/audits/feature_history_20261014/session_handoff.md); safe capture refusals remain disclosed.
Molecular candidates remain isolated pending separate review; aggregate FH-27 remains open.

The [current handoff](../docs/audits/feature_history_20261014/session_handoff.md)
owns progress counts, gate state, qualification evidence and the single next task.
Its current state supersedes the older S53/S54 queue, C8-open claims,
all-gates-off statements, and 38-milestone accounting in historical material.
The latest continuation request authorizes work; do not infer a recurring reviewer timer.

Follow the [operating contract](../docs/audits/feature_history_20261014/operating_contract.md)
with later user decisions recorded in the handoff taking precedence. Preserve native
replay, exact Cancel, single Apply/undo, independent cold proof, and scientific
geometry authorization. Old-file compatibility is excluded from current work.

Use the [fixed milestone ledger](../docs/audits/feature_history_20261014/remaining_standard_part_checkpoints.md)
for exit criteria. Historical implementation evidence below is not current sequencing
or new validation, and its gate/count claims must be read against the handoff.

## Retained implementation evidence

Current completion and residual work are recorded only in the handoff above.
The linked historical detail retains U/S checkpoints, including former gate-OFF,
PartGroup, sealed-host and old-file repair requirements. Those are not an active
queue. ISSUE-100, ISSUE-125 and ISSUE-135 are reconciled against ordinary-tool
acceptance and the user-selected locality scope. ISSUE-126 now rejects duplicate
occupancy in native execution and ordinary publication, including repairs and
undo/redo; partial repair of duplicate nucleotide slots is refused. The October30
user correction makes spatial collisions of repositioned overhangs advisory and
requires automatic fitting to preserve covalent root length; manual edits may stretch it.
ISSUE-143 remains a distinct unequal-direct connection defect.

- [Current delivery status (2026-10-17) — continued detail](details/project_feature_log_overhaul/01-current-delivery-status-2026-10-17.md)

<a id="working-boundaries-and-next-step"></a>
- [Working boundaries and next step](details/project_feature_log_overhaul/01-current-delivery-status-2026-10-17.md#working-boundaries-and-next-step)

- [Architecture review](../docs/audits/feature_history_20261014/architecture_review.md)
- [Fixed milestone ledger](../docs/audits/feature_history_20261014/remaining_standard_part_checkpoints.md)
- [Organization/placement migration](../docs/audits/feature_history_20261014/group_placement_migration_plan.md)
- [Implementation ledger](../docs/audits/feature_history_20261014/implementation.md)
- [Historical implementation, recovery semantics and prior validation](project_feature_log_overhaul_archive.md)

The archive retains the earlier Fine Routing, delete/revert, snapshot seek,
identity lifetime and generated-feature notes. Read the relevant section before
changing those mechanisms; the current ledger supersedes old completion claims.


November 3 live UI: Repair/filter and cadnano adapters now also exist in the served
/home/joshua/NADOC checkout. Filters persist per document and sync across windows.
Both editors use feature_log_panel and the shared native history transports.
