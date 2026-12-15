---
name: deformation-cluster-scope
description: LIVE REFERENCE — desktop bend/twist uses mixed cluster, strand, and domain targets frozen into target_ranges; legacy operations retain affected_helix_ids scope.
metadata: 
  node_type: memory
  type: project
  originSessionId: a3036cf2-209c-483d-9711-c9abdac2f237
---

# Bend/twist cluster scoping — LIVE REFERENCE

## Bend and Twist around a Corner (2026-12-15)

Select the full cluster before Phase-Aware Miter. The two planes can enclose
only part of its length. An overlapping deformation preserves the total angle
and leaves the calibrated junction rigid. The deformation needs some length
outside that junction. Fixed-endpoint Bend and partial cross-sections remain
unsupported as Phase-Aware Miter inputs.

After either Corner method, Make Cluster can select bases away from the seam,
including bases on the same helices. Both the launcher and preview check the
actual selection against inclusive intervals from `corner_deformation_scope.py`.
The response field `corner_spans_bp` is display-only. Moving the two planes
does not release a selected junction. The isolated preview replays Corner and
preserves its fitted placements. See `tests/test_corner_deformation_scope.py`
and `frontend/e2e/corner_deformation.spec.js`.

## Add Loops/Skips history preflight (2026-12-08)

Both editor menu handlers use `ui/loop_skip_history.js` before geometry work or
an API request. It scans backward through the active feature suffix (including
routing children and seek/suppression state) for `apply-loop-skips`, allowing
known metadata/sequence-only steps. Geometry, routing, manual marks and unknown
operations invalidate the prior check. No molecular data or snapshots are read.
The informational popup names the one-based feature number. Timing and app
validation are pending the HC3 validation lock; see MV-LOOP-SKIP-PREFLIGHT-20261208.

## Overhang location overlay (2026-12-06)

Location arrows now transport their lattice direction into each nucleotide's
local helix frame, preserving perpendicularity through bending and the
straight/deformed display interpolation. Paired straight/display normals retain
frame roll; responses without straight geometry use tangent transport. Focused
overlay and scene-sync tests pass. The isolated viewer check could not start:
Playwright timed out waiting for its web server; the launcher verified scratch
cleanup. Molecular geometry and authoring operations are unchanged.

## Routed-part preview and recorded metadata (2026-11-30)

Native preview strand DTOs carry `loops: []`; the JavaScript closed schema admits
that empty inventory and legacy packets without it. Nonempty unpaired strand
loops remain explicitly unsupported by the complete preview projection. This
repairs ordinary and polymer-routed Bend opening without changing placement.
Bounded `part_capture_inputs.visit_inputs` also retains and resource-charges
`document_history`: recorded renames must participate in Apply's independent
proof. Dropping it falsely rejected valid saved parts for metadata mismatch.
See ISSUE-294 and the count-one circle transport/renderer regression in
`tests/test_polymer_deformation_preview.py`.

## Generated native Bend recording (2026-11-30)

`generated_overlay_entries.entry_for` now records generated `deformation`
commands as the same typed `DeformationLogEntry` used by the editor, preserving
its authored operation and target references through scoped composition. It
rejects a result differing from the native command rather than falling back to
a snapshot. `tests/test_generated_deformation_recording.py` checks scoped and
unscoped construction and independent process replay (2 passed). This changes
recording only; deformation geometry and phase constants are unchanged.

## Square-lattice twist realization (2026-11-12)

New Add Loops/Skips commands record `algorithm: signed-square-twist-v2`.
The UI's RH-positive twist is converted to the low-level calculator's LH-positive
convention explicitly; degrees/nm uses the full plane span. Square register skips
and deformation marks are combined algebraically on each affected helix, within
operation boundaries and contiguous duplex runs. Opposite-handed intervals stay
separate. Collisions preserve signed counts; safe-site shortage fails instead of
silently discarding the requested correction. Untwisted square placement retains
the existing 48 bp seed. `core/square_twist_correction.py` owns composition.
Unversioned Add Loops/Skips history replays with `legacy-v1`; new requests use v2.
Existing saved parts are not migrated. The native CanDo solver's prestress is
based on per-helix net counts, so it cannot independently validate local placement
or distinguish separated cancelling pairs with identical per-helix net counts.


## Owned creation/history integration (2026-10-16, gated)

The new private creation path shares the history editor's fixed native prefix,
lease, display and publication lifecycle. Named `part_group`/placement/strand/domain
selectors retain their typed meaning and separate numerical placement context. S17
end menus now preserve explicit selection through the same resolver as the toolbar,
refuse stale selections, and retain native placement scope only with no selection.
End clicks supply plane hints; both Bend menu surfaces and S19 Twist menu surfaces pass tiny-fixture browser
creation/Cancel/Apply/undo/reopen. Sidebar markup and contextual reveal are restored.
See [S17 evidence](../docs/audits/feature_history_20261014/bend_end_menu_repair_20261017.md). Explicit null-target placement choices may change during preview; typed
selection Change/Clear cancels and reprepares. No canonical temporary operation,
seek or delete occurs. Complete first evaluation precedes Apply; Apply freshly
proves the source and appends one reproducible feature with one undo. Reset retires
held preparation immediately. Gates remain false; desktop and latency acceptance
are open. See [current delivery](project_feature_log_overhaul.md) and
[evidence](../docs/audits/feature_history_20261014/validation_deformation_creation.json).

> **Status (audited 2026-07-30, `/audit-plan`): SHIPPED and in production.** Every anchor probed;
> the feature is live end-to-end (model → 4 routes → picker UI). This is **not** an unfinished
> plan — it is the reference for how scoping actually works. **No rank.**
>
> The 2026-05-14…05-27 work log (five backend geometry fixes + the edit-flow history) moved to
> **[project_deformation_cluster_scope_archive.md](project_deformation_cluster_scope_archive.md)**
> — its root-cause explanations are still correct; all its line anchors are dead. Don't read it in
> a routine loop.
>
> Architecture map: [.claude/rules/deformation.md](../.claude/rules/deformation.md) (auto-loads).
> Symptom→diagnosis: `.claude/runbooks/RUNBOOK_DEFORMATION.md` §7.

## Desktop arbitrary selections (2026-10-06)

The desktop launcher now uses canonical mixed cluster/strand/domain selection in
one persistent panel: Current selection → Pick planes → parameters. Clear selection
restores the draft and returns to an empty armed panel; Change selection resets
planes. Cluster creation is no longer a prerequisite. VR also accepts the exact canonical set, using its selection-volume filters and a Change selection / Use selection panel flow.

New operations persist `targets` (selection labels/intent) and `target_ranges`
(frozen helix, direction, inclusive bp membership, plus original domain ownership).
An explicit empty target list is invalid. `None` retains the legacy behavior below.
`backend/core/deformation_scope.py` partitions nucleotide/atom evaluation by the
ordered operations affecting each site, reusing existing frame mathematics.
Per-domain axis segments carry separate sample tracks when paired strands diverge.
Parameter editing and feature replay preserve frozen membership, including when
original domain indices subsequently change. Preview requests and cleanup are
serialized so Cancel/Apply cannot leave an in-flight preview behind.

Tests: `tests/test_deformation_selection.py`, `deformation_targets.test.js`,
`deformation_preview_session.test.js`, `deformation_tool_launcher.test.js`, and
`frontend/e2e/deformation_selection.spec.js`.

## Autoscaffold terminal growth (2026-11-14)

New Autoscaffold commands record `inherit_scaffold_end_deformations: 1`.
Routing-created terminal scaffold runs inherit the deformation membership of
their pre-routing scaffold root, per helix and direction. Original selected
ranges, Bend/Twist parameters and existing nucleotide positions stay unchanged;
interior gaps and unrelated selections do not expand. The routing result adds
explicit ranges to the current deformation state; the earlier Bend row retains
its original input scope. Snapshot seeking restores routing-owned scope additions,
and independent native replay derives them again from the command inputs.
Unversioned routing recipes retain frozen-range behavior for reproducibility.
This does not change deformation mathematics or periodic-strand materialization.
Regression: `tests/test_routing_deformation_scope.py`; the Feature Log browser
recipe checks consecutive scaffold positions plus Autostaple/scrub/reopen parity.

## Legacy cluster operations

**There are two independent scoping mechanisms, and the geometry math reads neither `cluster_ids`
nor the cluster picker.**

1. **Create/edit time — `resolve_cluster_scope`** intersects the crossing helices with the union
   of the named clusters' `helix_ids` and **freezes the result into `op.affected_helix_ids`**.
   Unknown cluster ids are dropped silently — a stale id narrows the scope, possibly to nothing.
2. **Render time — `_arm_filter_cluster`** picks, per helix, *the first non-default cluster that
   contains that helix*. It never looks at `op.cluster_ids`.

Consequences, all real:

- `affected_helix_ids` is the **actual** enforcement. `cluster_ids` is metadata (used by
  create/edit, copy/paste, dependency cascade, and the debug echo). **If the two drift, geometry
  silently follows `affected_helix_ids`.** A saved op keeps its stored list on load — it is never
  recomputed, so an op saved before a scope-affecting fix stays wrong until re-applied.
- A helix in **two** non-default clusters gets `non_default[0]` — arbitrary list order. This is the
  mechanical root of the known "two clusters sharing a helix conflict" limitation (below).
  **Note (2026-08-01):** overlapping clusters are common enough in real designs
  (`workspace/VoltronCoreScad.nadoc` has a scaffold cluster and a geometry cluster each claiming
  all 59 helices) that the new per-cluster **display** fields had to pick explicit rules rather
  than inherit an arbitrary one — colour resolves *explicit beats unstyled, then last-listed*;
  opacity takes the **minimum** across every cluster covering a nucleotide, matching the sidebar
  visibility toggle, which already unions. **Colour additionally ranks a USER-created cluster
  above an auto one** (`auto_created`, 2026-08-02) — auto clusters blanket every helix, so an
  imported design's Scaffold/Geometry clusters were winning colour over the user's own. Those
  rules are display-only and change nothing here; the geometry conflict below is untouched.
- **PATCH cannot change scope** (`UpdateDeformationBody` is `params` only). Changing the picker
  mid-session deletes and re-creates the preview op.

## Code locations (probed 2026-07-30)

| Thing | Where |
|---|---|
| `DeformationOp.cluster_ids: List[str]` | `backend/core/models.py:1129` (class `:1120`). Empty = unscoped |
| `ClusterRigidTransform.color` / `.opacity` (display-only, 2026-08-01) | `backend/core/models.py` — `color: Optional[str]` "#rrggbb", None = auto palette; `opacity: float = 1.0`. PATCH whitelist in `routes_clusters.py::PatchClusterBody` (`color: ""` clears). Consumed by `frontend/src/scene/helix_renderer/palette.js::buildClusterColorLookup` and `scene/cluster_entries.js::clusterAlphaKeys` → `helix_renderer.setClusterAlphas`. Rides `model_copy` through `cluster_copy.py`, so paste keeps them. Tests: `tests/test_cluster_style.py` |
| `resolve_cluster_scope(design, cluster_ids, helix_ids) -> dict` | `backend/core/deformation.py:2683` |
| — called from | `routes_deformation.py:111` (POST) · `core/feature_log_edit.py:162` (edit) · **`routes_loop_skip.py:269`** |
| `helices_crossing_planes` (overlap test, not full-span) | `deformation.py:2646`; callers `feature_log_edit.py:159`, `routes_deformation.py:105`, `routes_loop_skip.py:266` |
| `_ops_affecting_helix` (per-helix short-circuit) | `deformation.py:585`; 5 callers `:1453,:1568,:1663,:1755,:2416` |
| `_arm_filter_cluster` (prefers first non-default) | `deformation.py:603`; 5 callers `:1464,:1578,:1685,:1751,:2443` |
| `_frame_at_bp` (arm anchor = `min(h.bp_start ...)`) | `deformation.py:460`, anchor at `:487` |
| `_precompute_arm_frames(… arm_min_bp …)` | `deformation.py:1363`; `arm_min_bp` computed `:2467`, passed `:1491`,`:1704` |
| `_bundle_centroid_and_tangent` (projects to `arm_min_bp_start`) | `deformation.py:189`, 8 call sites. **Name collision** with an unrelated one at `loop_skip_calculator.py:148` |
| `deformed_helix_axes` / `deformed_nucleotide_positions` | `deformation.py:2332` / same module |
| Routes (all mount `/api`) | `routes_deformation.py` — POST `:90`, PATCH `:148`, DELETE `:177`, GET debug `:203` |
| `AddDeformationBody.cluster_ids` | `routes_deformation.py:46`, field `:53`. `UpdateDeformationBody` `:58` = **params only** |
| Feature-log edit (rebuild from LOG) | **`backend/core/feature_log_edit.py:109` `edit_deformation_entry`** — `op_snapshot` `:147/:167/:178`, 409 `:147-151`, `rebuilt_ops` `:182`, `copy_with(...)` `:187`. `crud.py:9876` is a 10-line shell |
| Other `op.cluster_ids` readers | `cluster_copy.py:293-318`/`:503` (scope + id remap on paste) · `feature_dependencies.py:217` (cascade; returns `None` if a cluster id is missing) · `headless_build.py:501/529` (`cluster_ids=()`) |
| `addDeformation(type, planeA, planeB, params, helixIds, preview, clusterIds = [])` | `frontend/src/api/client.js:1324`; `updateDeformation` `:1366` |
| Session scope | `deformation_editor.js` — `_sessionClusterIds` `:560`, `setDeformSessionClusterIds` `:567` (async, delete+recreate), `_defaultClusterIds` `:550` (exported as `getDeformDefaultClusterIds` `:585`), `_effectiveClusterIds` `:576` (also scopes plane picking, `:595`) |
| Picker | `ui/bend_twist_popup.js` — All `:100` / None `:104`, gate `:383-387`, default via `:192` |
| Picker markup | `frontend/index.html:6774-6786` — `#def-cluster-section`, `-all-btn`, `-none-btn`, `-list`, `-empty-msg` |
| Plane picking (nearest helix, longest-helix default) | `deformation_editor.js:710` `_pickBpFromPoint`, `:469` `_defaultBpForPlaneB` |
| Tests | `tests/test_deformation_clusters.py` (**10**) · `tests/test_deformation_params_core.py` (**9**, core-level `resolve_cluster_scope`) · `test_geometry.py:455/:471` · `test_feature_log_snapshot.py:689` |
| Fixtures the history rests on | `tests/fixtures/teeth.nadoc`, `workspace/Ultimate Polymer Hinge 191016.nadoc` (the hinge's bp_starts are cited in live code, `deformation.py:2464-2466`) |

## Corrections to what this file used to say

- **"Old `.nadoc` files with singular `cluster_id` fail to load — hard break" is FALSE.**
  `models.py` declares no `model_config`, so pydantic v2's default `extra='ignore'` applies: the
  legacy field is **silently dropped** and the file loads. The op survives as *unscoped* with its
  persisted `affected_helix_ids` intact. The real risk is quiet scope-metadata loss, not a load
  failure. (`RUNBOOK_DEFORMATION.md:146` inherited the wrong claim — corrected 07-30.)
- **`_resolve_cluster_scope` in `crud.py` is gone** — it is `resolve_cluster_scope` in
  `deformation.py`, and it has **four** callers, not one (see table).
- **The edit-in-place PATCH flow described in the archive was replaced.** `_onEditFeature`
  (`main.js:1441`) now **peels** the op off with a transient `deleteDeformation(op.id, preview=true)`
  (`:1513`), records `origOpId` (`:1505`), and re-enters through the *new-op preview* path with
  `startDeformToolForEdit(..., opId=null, op.params)` (`:1523`) so the popup can show a
  before/after solid-vs-ghost. `skipInitialPreview` is now hardcoded `false` (`:1427`). It still
  does **not** seek (✔ as documented) and still calls `_watchDeformState()` itself (`:1530`).
- **Test coverage doubled** — 10 cases in `test_deformation_clusters.py` (this file said five),
  plus the 9-test `test_deformation_params_core.py` that didn't exist when this was written.
- **Loop-skip is an undocumented second consumer** of `helices_crossing_planes` +
  `resolve_cluster_scope` (`routes_loop_skip.py:266-269`). Any change to the resolver's contract
  has a blast radius this file never described.

## Known limitations of legacy whole-helix scope

- A legacy operation with only `affected_helix_ids` affects all bases on
  the specified helices. Typed `target_ranges` support separate base and domain
  selections on a shared helix. A strand crossing a selection boundary can be
  strained because unselected nucleotides retain their positions.
- Un-affected helices are kept still by *side-stepping* an identity-preservation weakness in the
  frame math (the `_ops_affecting_helix` short-circuit), not by fixing it — see the archive.

## Open defects on the shipped code

1. **The in-place-PATCH edit branch is orphaned.** `_editOpId`/`_editOrigParams`/`_editDirty`/
   `_editCommitted` (`deformation_editor.js:60-63`), set only in `startToolForEdit:163-166`, and
   the revert-on-exit guard `:510-516` are fully written but **unreachable** — the only UI caller
   now passes `opId=null` (`main.js:1523`). `markEditCommitted` (`:117`) is still called
   (`main.js:1383`) but only feeds the unreachable guard. Decide: delete the branch, or restore a
   caller. Do not "simplify" it away without checking headless/script callers first.
2. **`_arm_filter_cluster` picks arbitrarily when a helix is in ≥2 non-default clusters** —
   `non_default[0]` is list order, not the op's scope. Making it consult `op.cluster_ids` is the
   obvious narrowing, and is a prerequisite for any Phase 2 work.

## How to apply

- **Always set `cluster_ids` explicitly** when scoping a bend/twist, even with a single cluster —
  the "use the only cluster" fallback fires only when no scope is supplied.
- Changing scope mid-edit requires **delete + recreate**, never PATCH.
- New tests: follow `tests/test_deformation_clusters.py` (bundle design, two disjoint clusters,
  assert both `op.cluster_ids` **and** `op.affected_helix_ids` after POST — asserting only the
  former proves nothing, per the two-mechanism split above).

Related: [[cluster-copy-paste]] (id remap on paste) · [[cluster-joints]] · [[cluster-reconcile]]

Menu entry update (2026-10-03): Bend and Twist first request a fresh cluster pick
in a floating popup, then restore Default selection and start plane selection
scoped to that cluster. The shared picker clears canonical selection after capturing
the target, removing cluster tint/corners before the preview; tool scope is retained
independently. Circular Pattern similarly retains its captured target. Cancel/Escape, document replacement and tool switching
clean up the pending pick. Existing blunt-end and history-edit entry points are unchanged.
Shared picker: ui/tool_cluster_selection.js; menu lifecycle: ui/deformation_tool_launcher.js.

Desktop popup appearance is shared in `ui/tool_popup.css`: translucent backdrop
blur with opaque fallback/reduced-transparency support, neutral rounded rim,
and tokenized NADOC controls. Extrude/Bend/Twist markup retains only inline layout
and visibility styles; button styling uses shared `btn` classes.

Desktop tool sections (2026-10-04): `ui/tool_sections.css` supplies the bordered
fieldset/legend layout shared by Linear/Circular Pattern, Extrude, Bend/Twist,
Move/Rotate, and pattern feature editing. Cluster/selection lists have bounded
scrolling. Extrude groups Source, Length, Direction, Strands, and Info; Bend/Twist
groups Clusters, Planes, tool parameters, and Info. Move/Rotate groups Selection,
Reference, Translation, Rotation (or joint rotation), and Info. Existing control
IDs and event handlers stay intact. Regression app exercise:
`frontend/e2e/floating_design_tools.spec.js`; its review screenshots use the
Playwright output directory and the cleanup reporter removes them on all outcomes.

## Move/Rotate viewport popup (2026-11-21)

Move/Rotate now uses the same draggable `ui/tool_popup.js` host as Extrude and
Sweep, for both parts and assemblies. Its controls remain the original DOM nodes;
existing visibility changes also drive the popup, including history editing and
attachment controllers. Header close invokes Cancel through the current owner.
The Properties tab no longer owns the panel or opens when Move/Rotate activates.
Section grouping and numeric, pivot, frame, snap, Reset/Apply behavior are retained.

## Desktop live plane preview (2026-11-12)

The owned editor passes evaluated candidate helix axes to its private plane controls.
Both planes follow the preview center and tangent; switching preview off restores
the fixed-prefix axes. Teardown drops candidate axes. The source design, canonical
store geometry and replay prefix retain their ownership. Regression coverage is in
`deformation_history_adapter.test.js`; the two-cluster Bend guide exercises the
Tools menu route and checks plane B movement/rotation and affected helix membership.
