---
name: mature-selection-model
description: "Shipped architecture contract for canonical NADOC design selection, validation, regression gates, and the explicit assembly boundary."
metadata:
  node_type: memory
  type: project
  status: shipped
  authority: canonical
  review_after: 2026-11-12
  created: 2026-08-12
---

# Mature selection model

## Add loops/skips history selection (2026-12-08)

Feature-row selection resolves exact new/changed marks from the recorded
before/after states through a read-only part endpoint. The private
`feature-loop-skip` presentation references do not enter canonical molecular
selection. 3D and cadnano reveal highlighted glyphs even with normal mark display
off; removed marks remain historical annotations only and cannot edit topology.
Selection clear restores the display preference, and stale async responses are
discarded. Historical marks require a surviving helix to display. See
`docs/performance/feature_selection.md`; focused tests/app verification remain
blocked by the HC3 validation lock (MV-LOOP-SKIP-HIGHLIGHT-20261208).

The design-selection migration is complete. This file is the concise contract future
sessions must read before changing selection state, picking, highlighting, Properties,
Delete behavior, Move/Rotate targets, filters, or cross-window selection sync.

Detailed phase notes and historical evidence are preserved in
[project_selection_model_archive.md](project_selection_model_archive.md). Consult that
archive only when investigating a past decision. The live entry-path matrix is
[selection_behavior_matrix.md](selection_behavior_matrix.md).

## Dimensions and modifier drill (2026-12-06)

Dimensions expose a 75–250% text-size slider, remembered as a browser display
preference. Text scale expands label bounds and lane spacing together. Plain
left-clicks on viewport labels/rails/guides and keyboard/click selection of list
buttons share one transient measurement ID and yellow highlight. Viewport picks
reveal Properties and expand Dimensions without creating assembly gizmos. When
another column will not fit, the explicit `replaceIfFull` reveal option reuses
the nearest existing right-sidebar column. Ordinary sidebar opening is unchanged.
`dimension_picking.js` owns hit testing and capture-phase click handling; middle
pan, modified clicks and drags are not treated as dimension selection. Hidden
dimensions do not participate in picking. Selection survives record refresh by
ID and clears when the selected record disappears; molecular selection remains
separate. Controls and pointer listeners are removed on disposal. Sizing/linked-selection
validation: 38 focused unit tests, three browser workflows and all 29 smoke
checks passed; owned scratch roots were removed. main.js LOC delta: 0.


Dimension visuals use `dimension_layout.js` to stack screen-space rails and
fixed-pixel labels in descending true-distance order. Guide lines retain the
original base anchors; layout offsets never change saved measurement endpoints.
Camera-control changes, a cached scene-before-render camera check, canvas resize,
visibility and record edits relayout the
visible set. Sidebar records also sort largest first. Pure lane regressions and
the selection-dimension browser exercise cover spacing after camera zoom.
Validation: 15 focused unit tests, both part/assembly browser regressions and
29 smoke checks passed; owned browser scratch roots were removed. This layout
change adds zero lines to main.js.
Panning fix: rails/labels are translation-equivariant (never viewport-clamped),
leaders end at the original world anchors, and offset rails use model depth.
`before_scene_render.js` shares the existing strand-motion hook so geometry
updates precede Three.js GPU uploads; per-object onBeforeRender is too late.
The browser regression uses actual middle-button dragging and checks original
anchors and centered labels at every intermediate pose. Panning-fix validation:
20 focused unit tests, both browser regressions and 29 smoke checks passed;
owned browser scratch roots were verified removed.



D opens Dimensions and immediately records the closest and farthest base pairs
between exactly two selected DNA elements. Two individual Base/End refs produce
one dimension. The command resolves each element independently against live
renderer matrices (including placement transforms), uses exact bounding-tree
extrema, and persists ordinary dimension records with the existing visibility,
delete and reload behavior. Unsupported selections without DNA bases do not
produce invented endpoints. Assembly parts and overhangs resolve through their
separate selection state; mesh-free shared sources use nucleotide coordinates.

After default strand→base drilling, Ctrl/Cmd/Shift picks and hover use Base
granularity for the held modifier gesture, including after toggling its last base
off. Releasing modifiers, blur, document reset or explicitly changing the fixed
level resets that transient policy. Exclusive overhang/extension filters retain
precedence. No selection refs or fixed filter levels are rewritten to implement
this latch. `modifier_base_drill.js` owns it; `selection_dimensions.js` resolves
elements and extrema. Shared assembly measurements use source-local entry positions
plus the live instance transform (shared mesh matrices can be placeholders).
Flexible/linker keys recover membership from canonical geometry while retaining
their live arc positions. Main composition root change for this feature: zero lines.

Focused tests cover canonical gestures, exact extrema, transformed parts,
mesh-free assembly sources and persistence. The isolated browser regression
`selection_dimensions.spec.js` passes D/extrema, real default drill and Ctrl
addition, single-pair D recording, assembly extrema/persistence and independent
assembly history proof, with no console errors. Local sandbox
networking prevented server readiness; the same test passed outside the sandbox
and its temporary roots were removed. Dimensions now record versioned
`dimensions-change` upserts/deletes in both hosts; D batches its two records into
one undo step. Save/reopen, retry idempotence and snapshot-free replay pass in
`test_dimensions_persistence.py`. The client retains the returned authoring log.

## Move/Rotate explicit Clear action (2026-11-21)

The popup's Clear selection action cancels/restores its pending cluster preview,
clears canonical selection, and rearms cluster picking with disabled numeric fields.
It must release the independent gizmo/activeClusterId as well as selection refs.
Ordinary selection changes still do not activate or close Move/Rotate. The shared
controller remains the sole writer of canonical refs; the tool owns its session.


## Camera gesture compatibility (2026-11-12)

Shared desktop mouse bindings support Ctrl + right-drag (also Cmd + right-drag)
for pan in Turntable, Trackball and Multiscale. Plain right-drag rotates and
middle-drag pans; left gestures retain selection ownership. OrbitControls maps
modified rotation to pan internally; Trackball needs the explicit pan mapping.
Real-controller unit tests cover translation without rotation and subsequent
plain rotation. App verification remains MV-65 while NAMD blocks smoke.

## Spreadsheet range selection (2026-11-14)

The 3D editor spreadsheet uses canonical selection-controller intents: plain row
click replaces, Shift-click selects an inclusive range in current displayed sort
order, Ctrl/Cmd-click toggles, and Ctrl/Cmd+Shift-click adds a range. The clicked
endpoint becomes primary; repeated Shift clicks retain the original row anchor.
Sorting uses stable row IDs, removed anchors fall back to a single pick, and
switching documents/contexts resets the anchor. Inputs/buttons keep editing
behavior. Spreadsheet-originated selection updates row highlights without
scrolling back to the first selected row; 3D-originated changes still reveal it.
`spreadsheet_row_selection.js` owns this behavior without another selection store.
Browser regression verifies actual row clicks and annotation capture of the subset.
Validation: 10,535 frontend tests and the app workflow passed; lint passed. Smoke
retains two ISSUE-180 failures (22 passed/two skipped). Test artifacts removed;
compact results: `.development-artifacts/spreadsheet-multiselect/validation.json`.

## Atomistic click geometry (2026-11-14)

The shared design atomistic renderer now tests the displayed spheres and bond
cylinders: VDW uses spheres, Ball & Stick uses both, and Stick uses cylinders
only. Hidden Stick atom instances remain available for lasso/glow bookkeeping,
but are no longer click proxies. Bond hits resolve to the endpoint on the hit
half of the live cylinder, preserving existing nucleotide/strand selection.
The picker checks ancestor visibility, instance alpha and clipping planes, and
refreshes cached bounds after live instance-matrix changes. Global and region
override selection already route through this renderer; hidden Full geometry
remains excluded by their existing selection-manager paths. This change does
not alter the separate shared-assembly instance bounding-box picker.

## Representation-aware selection highlighting (2026-11-14)

Committed non-surface atomistic selection outlines live atom/bond silhouettes;
selection never replaces their strand, CPK, base or simulation-scalar colors.
`selection_highlight.js` matches canonical references; `SilhouetteHighlight`
reads current instance/world matrices each rendered frame, including same-size
MD updates and representation rebuilds. Its scene registry supports concurrent
annotation and atomistic providers. The atom outline paints outside the selected
surface, preserving the surface color itself.

The coarse glow compositor filters every pool against representation/visibility;
whole-design visibility also controls already-created coarse glow meshes.
For atomistic selections, presentation selection is a local ping/export target
without a second painted halo:
its atomistic positions come from live selected instances, not native CG beads.
Prepared viewers retain their presentation halo. Cluster/group corners use actual
rendered instances, with atomistic surface tint disabled. Stick never highlights
its detached private sphere proxies. Explicit bond/crossover refs select covalent
cylinders (physical endpoint atoms in VDW), preserving insert-copy/extra-base IDs.

The earlier color-based fix and passing tests missed the duplicate presentation
halo and incorrectly accepted white selected atoms. ISSUE-201's follow-up checks
use the real 2hb_2xT / P3 Alpine / Display MD / S1 case, and color-preservation plus
live-transform regressions. See the fix log for final validation.

## Current model

```js
selection: {
  context: 'design',
  level: 'default',
  items: [{ kind: 'strand', id: 's1' }],
  primary: { kind: 'strand', id: 's1' },
}
```

- `frontend/src/scene/selection_ref.js` owns stable, serializable identity.
- `frontend/src/scene/selection_model.js` owns pure ordering, cardinality, toggle,
  reload, and reconciliation policy.
- `frontend/src/scene/selection_controller.js` is the sole production writer of the
  canonical store field.
- `frontend/src/scene/selection_manager.js` resolves gestures to controller intents and
  projects canonical refs onto live renderer geometry.
- Typed selectors feed Properties, Delete, transforms, menus, panels, automation, and
  cross-window sync.

Stable design kinds are `cluster`, `strand`, `domain`, `base`, `end`, `bond`,
`crossover`, `overhang`, `extension`, `protein`, and `nanoparticle`. Forced ligation is a crossover
subtype.

## Binding invariants

1. One canonical design-selection field; no writable compatibility projections.
2. Single selection means `items.length === 1`; there is no separate single slot.
3. `primary` is the most recently explicitly selected surviving ref.
4. `selection.level` is interaction policy, never a second identity representation.
5. Pickers resolve stable refs or explicit misses/fallbacks; they do not write state or
   paint renderers.
6. Only the controller/reducer mutates canonical selection.
7. Highlights are derived from canonical state plus live geometry and can rebuild
   without changing logical selection.
8. Hover, measurement anchors, lasso UI, and active transform sessions are transient
   tool state, not ordinary selection.
9. Consumers use typed selectors rather than decoding raw state shapes.
10. Replace, toggle, extend, clear, reload, and reconciliation are atomic transitions.
11. Refs contain stable IDs/keys, never mesh entries or Three.js objects.
12. Design reconciliation deterministically prunes stale refs while retaining survivor
    order and primary when possible.
13. Sidebar, keyboard, programmatic, fixed-level, and pointer paths for one entity must
    converge on the same endpoint.
14. The default strand-to-base drill and explicit Base mode share the exact base-key
    endpoint.
15. Architecture tests must reject legacy fields and any second direct writer.

## Ratified product decisions

- End is its own base-keyed ref kind.
- Forced ligations are crossover subtypes.
- Primary is the most recently explicitly selected survivor.
- Desktop re-clicking the sole item clears it at fixed levels. VR fixed-level
  trigger picks accumulate (including repeated picks); empty-space trigger clicks
  clear the set. Default drill remains hierarchical and may restart at strand.
- Overhang selection contains only an overhang ref; backing domain and strand are
  derived relations.
- Selection level resets to `default` across every reload and context change. It is not
  restored across files, workspaces, designs, or assemblies.
- Alt-click measurement anchors remain separate from canonical End selection.

## Design/assembly boundary

Assembly selection is intentionally a separate bounded subsystem. Its instance/group
hierarchy, group-dive navigation, instance-scoped cluster/joint targets, ordered
two-overhang workflow, and transform sessions do not fit the design ref vocabulary
without mixing selection and tool state.

- Entering assembly calls `selectionController.reload('assembly')`, producing an empty
  context sentinel and resetting level to `default`.
- The design controller is inert in assembly context, so hidden design gestures,
  reconciliation, and cross-window messages cannot repopulate design refs.
- Leaving assembly calls `selectionController.reload('design')`, again empty/default.
- Assembly retains `activeInstanceId`, `multiSelectedInstanceIds`, `activeGroupId`,
  `groupDiveStack`, and `assemblyOverhangSelection` in its own store slice. Private
  assembly cluster/joint targets remain pointer/transform-session state.
- Design refs never acquire assembly kinds, and assembly consumers never decode design
  refs.

This boundary does not declare assembly's split single/multi storage mature. A future
assembly modernization should create a dedicated `AssemblySelectionRef` vocabulary and
assembly controller, reuse pure reducer primitives where semantics match, and migrate
PartInstance/PartGroup first. Do not extend the design ref union with ambiguous assembly
IDs or reuse the design controller blindly.

## Completed phase ledger

| Phase | Result |
|---|---|
| 0 Characterization | Behavior matrix, writer/reader inventory, parity pins. |
| 1 Ref + reducer | Stable refs, reducer contract, all seven product decisions. |
| 2 Controller + compatibility | Atomic controller and temporary one-way projection. |
| 3 Base/strand/domain | Canonical first vertical slice and drill/Base parity. |
| 4 Overhang/extension | Canonical identity plus related target selectors. |
| 5 Cluster/transform | Cluster-only refs; member strands became derived relations. |
| 6 Remaining kinds | End, crossover subtype, protein, and bond refs. |
| 7 Derived visuals | One live-geometry highlight projector. |
| 8 Legacy removal | Seven fields, projection, fallbacks, readers, and writers deleted. |
| 9 Assembly decision | Explicit context boundary and controller isolation ratified. |

## Required validation

For every changed kind or consumer, cover the applicable matrix dimensions:

- Entry: 3D, fixed level, default drill, sidebar, programmatic.
- Cardinality: none, one, multiple, primary.
- Mutation: replace, toggle, extend, clear, stale-ref prune.
- Representation: Full/Beads, Cylinders, Surface, atomistic/overlay where supported.
- Lifecycle: geometry rebuild, design replace, undo/redo, deletion.
- Consumers: Properties, highlight, Delete/menu, Move/Rotate or relevant tool.
- Miss/fallback: empty space, hidden mesh, unsupported granularity.

Run at minimum:

```bash
cd frontend
npm test
npm run build
npx playwright test \
  e2e/base_select.spec.js e2e/drill_v2_select.spec.js \
  e2e/forced_ligation_key.spec.js e2e/cluster_selection_model.spec.js \
  e2e/overhang_selection_model.spec.js --reporter=list
```

For an assembly-boundary change also run:

```bash
cd frontend
npx playwright test e2e/assembly_select.spec.js --reporter=list
```

Always run `git diff --check`. The architecture characterization test is mandatory: it
scans production for forbidden compatibility fields, rejects a second canonical writer,
requires the manager controller, and pins the assembly boundary.

## Completion evidence (2026-08-12)

- 307 frontend unit-test files / 5,524 tests passed on the rebased tree.
- Production build passed.
- 14/14 representative design-selection WebGL gestures passed.
- 3/3 assembly-selection boundary gestures passed.
- Spreadsheet-to-Properties display-ID browser exercise passed; the shared formatter's
  unit coverage includes strand numbering, helix/type clustering, range compression,
  and synthetic extension/crossover labels.
- Repository smoke gate passed (23/23).
- `git diff --check` passed.
- Memory lint still reports two unrelated pre-existing missing-index entries
  (`project_crossover_catenation.md`, `project_nucleotide_transform.md`); this plan and
  its archive are discoverable.

## End-resize previews (2026-10-06)

Desktop end-resize dragging uses the displayed helix's sampled axis, not its
endpoint chord. `scene/end_resize_axis.js` maps the backend's seven-bp samples
and shorter final interval to base-pair coordinates; extension beyond available
samples follows the terminal tangent. Each selected end retains its own path,
backbone anchor, and topological outward sign. Arrows turn with the local tangent;
trim/extension ghosts trace the path. Cadnano keeps its straight track.
Geometry and topology are unchanged until the existing resize commit.
Regression coverage: `end_resize_axis.test.js`, `end_extrude_arrows.test.js`,
and the real-pointer Bend/Twist browser test `e2e/end_resize_axis.spec.js`.

## Cluster tint and soft halo membership (2026-11-14)

Cluster selection has two visual layers: `selection_manager` / `selection_tint`
paints base meshes, while `presentation_selection` draws soft green halo points.
The latter resolves through `annotation_targets`; both its linear and indexed
matchers now use `clusterMemberFilter` for exact bases, loop copies, mixed domains,
and exclusions claimed by other clusters. Never expand a base cluster's supporting
`helix_ids` into ownership. Regression coverage checks the actual halo point buffer
as well as tint masks after sidebar selection.

## Future-session protocol

Rectangle selection of sphere impostors uses the shader's camera-facing radius
and per-instance fade scale, not the underlying unit quad's geometry bounds.
The latter over-selected distant bases in crossing rectangles and rejected
visible beads in window rectangles. Coverage lives in `rectangle_selection.test.js`
and the real rectangle/Ctrl-click cluster workflow in `base_cluster_assignment.spec.js`.

1. Read this head and inspect the current matrix; avoid the archive unless historical
   rationale is needed.
2. Preserve unrelated shared-worktree changes.
3. Add or update matrix coverage before introducing a new kind, representation, or
   command consumer.
4. Keep mutations intent-only and visuals derived.
5. Run focused tests during work, then the full unit/build/WebGL gates above.
6. Update this head only for current invariants, decisions, evidence, or next actions;
   move detailed history to the archive.
