## Join construction order — 2026-12-05 user correction

Separate fresh extrusions automatically make separate, renamable clusters.
Use native `headless_build.rename_cluster` for automation; UI name-only patches
record source `rename` and display Rename Cluster instead of Move/Rotate.
End to side owns the complete stem placement; do not add a preparatory Move.
Run Autoscaffold **after** Join and require one strand covering every helix.
`corner_scaffold_policy.native_corner_links` now recognizes authored Join bridge
seeds, including zero-insert seams. Recorded Autoscaffold selections preserve
old replay behavior. Preserve every seam, staple path and posed cluster.

Rebuilt active-workspace T-shape3: six features, 4×4 beams, depth 1, attachment
bp 48 (bp 47 on the unrouted beams fails native ring checks), one scaffold,
32 preserved seam records. Final native checks have zero clashes/piercings;
publication and reopened replay passed. Evidence/recipe:
`.development-artifacts/join-t-shape3-20261205/`. Regression:
`tests/test_join_after_extrusion.py`; default seamed and seamless workflows.

## Current Join colors — 2026-12-04 user revision

Removed the red/blue scaffold-polarity display and its Visualization/menu option.
Join temporarily shows selected clusters as cylinders without changing their
normal colors. The instant miter preview samples the current cylinder palette;
short 5′→3′ scaffold arrows use the standard axis gray. Unknown/mixed scaffold
coverage still has no arrow. Molecular polarity matching is unchanged.
`helix_polarity.js` now only resolves recorded traversal for arrow direction.
The earlier polarity-color sections below are historical and superseded.

`Join Tests/T-shape3.nadoc` under `default_workspace()` is the requested centered depth-1 4×4
example. Resolve user workspace destinations through `default_workspace()`
before creating isolated authoring sessions; the checkout `workspace/` is not
the active library when `.nadoc-workspace` or `NADOC_WORKSPACE` selects storage.
The example has six independently replayed native commands, saved cylinders and an
overview camera. All intentional seam records are accounted for in its
exact-design bond review; see `docs/cluster_join.md`.

## Current End to side invariant — 2026-12-04 correction

Live joins use algorithm v3. Version-2 arbitrary polarity-compatible slice choices
were structurally wrong: they could delete outer host arms or cross retained
cylinders. Only nested outer-to-inner pairs are currently supported, preserving
all three outer cross-sections; a fixed selection yields at most one solution.
No solution is preferable to deleting arms. Preserve v1/v2 history replay, but
reject old algorithms in live End to side routes. Native kept intervals protect
four bp planes at each outer end. Both provisional and checked previews retain
continuous miter envelopes, with short 5′→3′ arrows at both side ends and the free
stem end. See `join_t_envelope.py` and ISSUE-321. Earlier v2 notes below are history.

---
name: Cluster Joint System — current state and known issues
description: ClusterJoint revolute axis feature: what's built, hull prism rendering fixed (2026-04-24), hull tracking rebake (2026-05-05), rotation tool bugs outstanding
type: project
originSessionId: 96a8235a-e27a-4ded-baaf-0d9bf2a43d2f
---

## Polarity display (2026-12-04)

User revised the convention to **colors only, no arrows**, matching initial
cell canvasing: FORWARD blue #29b6f6, REVERSE red #ef5350. Cylinder polarity is
available in Visualization → Coloring for Full, Beads and Cylinders.
Unknown/mixed coverage stays gray. Scaffold domains
are authoritative, with recorded Helix.direction as fallback when no scaffold
routing exists. No inference from grid position or world orientation.

`helix_polarity.js` owns the store-free lookup and native axis coloring. Native and
shared assembly paths reuse it; straight/curved and mixed cylinder colors use
the same lookup. Join temporarily overrides selected helix columns to cylinders
and restores the latest authored/view overrides and global coloring on reset,
cancel or Apply. Neither the design nor its saved overrides are mutated.
Hull raycast proxies remain invisible during cluster selection; faces appear
only after the cluster pick. Checked Join previews use the same native display.

Browser verification exercised all four picks, two polarity colors, no override
mutation, checked preview, Apply, saved history replay and Coloring-tab toggles.
Human review of appearance and complex assembly/visibility combinations remains
in manual_validation_debt.md. No authored test files were retained.

## Native placement and connected cylinder follow-up (2026-12-04)

Placement now emits the posed native preview component, using the same private
owner as the checked join. It hides the original live display and keeps selected
clusters blue/red. `corner_cylinder_geometry.js` makes welded miter rings;
`corner_cylinders.js` renders only reciprocal Corner seam pairs whose terminal
axes meet. The depth-1 square T has eight elbows matching eight planned cuts;
short connections stay distinct. Guides, part cylinders and shared assembly
cylinder detail use the surface. All poses and routing remain native-owned.
App checks cover held placement, Apply/replay and applied Cylinders, with 73
focused frontend checks, native API coverage and 29 smoke passes. Human review
of extreme angles and complex assembly/deformation cases remains pending.

## End to side Join (2026-12-04)

The depth-controlled Corner-style T menu entry is now **End to side**. It owns
staged Hull Prism cluster → side → cluster → end picking, matching dropdowns,
attachment bp/Center, quarter-turn rotation, and native Corner full preview.
`join_end_side.py` composes a recorded rigid cluster pose before the existing
T depth/routing engine. Saved `corner_t` histories remain unchanged; new
`end_to_side` histories include face/bp/roll choices. The native seam provider
admits these features through the same canonical library path. Python
`backend.api.headless_join.EndToSide` and `/cluster-join/faces`, `/placement`,
`/preview`, `/apply` provide matching actions with revision/token guards.
See `docs/cluster_join.md` for supported rectangular SQ faces and limits.

## Live crossover endpoints (2026-11-05)

Move/Rotate arc updates retain displayed endpoint positions separately from the
straight/deformed layout interpolation. Previously, deformation display off
discarded the moving endpoint entirely; intermediate deformation fractions
attenuated its motion. Both ends of an affected arc now read live bead positions,
including its unselected end, and visibility repaint retains the preview.
Geometry rebuild, deformation interpolation and simulation updates release these
overrides. Regression: `unfold_view.move_preview.test.js` covers translation,
rotation, fixed endpoints and geometry restoration at deformation fractions
0, 0.4 and 1.

## Feature-log delete clears joint indicators (2026-05-14)

`delete_feature` in `backend/api/crud.py` now inverts joint deltas when a `routing-cluster` log entry is deleted: it decodes the entry's `pre_state_gz_b64` / `post_state_gz_b64`, computes joints created/deleted/updated by that cluster, and applies the inverse to `temp.cluster_joints` before `_seek_feature_log` runs. Without this, joint icons stayed in the 3D view because `_seek_feature_log` doesn't rebuild `cluster_joints` from log entries (joints mutate only via routing-cluster minor ops, and `_topology_substitute` deliberately does not include `cluster_joints`). Evicted routing-clusters (no pre/post payload) can't recover the delta and joints persist — manual joint-delete is the workaround. Tests: `test_delete_routing_cluster_removes_joints_it_placed`, `test_delete_routing_cluster_preserves_unrelated_joints` in `tests/test_joints.py`.

## Hull tracking after cluster commits (2026-05-05)

Previously: Plan B's commit/edit/undo paths kept `currentHelixAxes` stale, so `jointRenderer.rebuildHulls()` (when triggered) placed the hull at the pre-move position. Fixed via new helper `_rebakeHelixAxesForClusterDelta(helixIds, oldCt, newCt)` in `main.js` — applies the OLD→NEW cluster transform delta to `ax.start`, `ax.end`, `ax.samples`, `ax.segments[*]`, and `ax.ovhgAxes[*]` IN PLACE (preserves outer object reference so subscribers don't fire spuriously). Wired into:
- `_confirmTranslateRotateTool` standard commit (snapshots oldCt before commit)
- `_confirmTranslateRotateTool` cluster_op edit branch
- `_applyClusterUndoRedoDeltas` (undo / redo / seek)

Sub-cluster (`domain_ids`) moves skip the rebake because the helix isn't rigidly transformed — only some domains move. The live-drag callback in `clusterGizmo` already skips `jointRenderer.applyClusterTransform` for sub-cluster moves, so this is consistent.

**Don't break:** `_rebakeHelixAxesForClusterDelta` MUST mutate in place. The hull-rebuild subscriber gates on `n.currentHelixAxes !== p.currentHelixAxes`; the explicit `jointRenderer.rebuildHulls()` call in the same code paths is what triggers the rebuild. Replacing the mutation with clone-and-replace will cascade rebuilds across unrelated subscribers.

## Multi-cluster group move/rotate (2026-07-10)

Selecting >1 movable cluster (Ctrl/Shift-click → `store.multiSelectedClusterIds`) then
opening Move/Rotate (`t` / Tools menu — NOT a pre-targeted Rotate button) drives them all
as **one rigid body**. `_activateTranslateRotateTool` (translate_rotate_tool.js) detects
`multiSelectedClusterIds.length > 1` (and only when `targetClusterId` is null) and calls
the new `clusterGizmo.attachGroup(ids, …)` instead of `attach(one, …)`.

**Additive selection keeps the gizmo alive and re-centers it (2026-07-10 follow-up).**
Click cluster 1 → single gizmo; Ctrl+click / lasso cluster 2 → the gizmo STAYS and
re-centers on the combined centroid. Two pieces make this work:
- `_promoteSelectionToMulti` (selection_manager.js) now nulls `selectedObject` AND seeds
  `multiSelectedClusterIds` in ONE `setState`. Previously the null landed first (empty
  pool), and the tool bridge read it as a deselection and closed the gizmo.
- `decideSelectionAction` returns `none` (not `close`) on a bare deselection when
  `multiSelectedCount >= 1`, and a new `handleMultiClusterSelectionChange` subscriber
  (wired in main.js next to `handleSelectionChange`) follows `multiSelectedClusterIds`
  while the tool is active: >=2 → `_showClusterGroup`, exactly 1 → `_showClusterSingle`
  (only when leaving a group), 0 → left to the selectedObject bridge. `_showClusterGroup`/
  `_showClusterSingle` are shared by activation and the subscriber. In-progress moves
  survive re-attach because `attachGroup` reads `_withPendingTransform` for the baseline.

How it works (cluster_gizmo.js):
- One dummy at the **combined centroid** G = mean of each member's visual centroid
  (`pivot + translation`; rotation about the pivot leaves the centroid fixed). Dummy starts
  at identity rotation, so the panel's number boxes read the GROUP delta (0 at open).
- Live paint: the same `(startDummyPos, dummyPos, incrQuat)` rigid delta is fed to
  `onLiveTransform` once **per member** (each with its own `helix_ids`/`domain_ids`), so
  mixed full/sub-domain clusters both paint correctly. captureBase appends across members.
- Commit: `_recordGroupTransforms` composes the group delta onto each member's **attach-time
  baseline** and queues an absolute per-member transform. The standard confirm path already
  loops `commitPendingTransforms` → per-cluster `commitClusterPositions` + axis rebake, so no
  group-specific commit path was needed. `_pendingTransforms` was already a Map.
- Pure, unit-tested math: `combinedGroupCentroid(members)` and
  `composeGroupMemberTransform(baseline, G, dummyQuat, dummyPos)` → for baseline (P,T0,Q0):
  `R' = Rd·Q0`, `T' = Rd·(P + T0 − G) + dummyPos − P`, pivot kept at P (backend form
  `R·(p−P)+P+T`). Tests in cluster_gizmo.test.js verify every member reproduces the shared
  rigid delta, and identity delta is a no-op.
- Group mode is **free translate/rotate only**: joints / ssDNA constraints disabled
  (`getActiveJoint`/`isJointConstraintActive` return null/false when `_isGroup()`), pivot +
  cluster dropdowns disabled. Two main.js subscribers (activeClusterId panel-repopulate,
  strand-click retarget) early-out on `clusterGizmo.isGroupActive()` so they don't clobber
  the group panel or break the group by retargeting to one member.

NOT verified in the running app yet (frontend suite green: 2553 tests). Needs a real
multi-cluster design (e.g. `workspace/2x4_Hinge_autoscaff_test1.nadoc`, 2 clusters) to
confirm the live drag + commit visually.

## What's been built (2026-04-03)

Full ClusterJoint system across backend + frontend — revolute joint axes defined by clicking a face on a surface approximation of the cluster.

### Backend (complete, 18 tests passing)
- `ClusterJoint` model in `backend/core/models.py` — `id`, `cluster_id`, `name`, `joint_type`, `local_axis_origin`, `local_axis_direction`, `surface_detail`. **Storage refactor 2026-05-04:** axis is now stored once in the cluster's LOCAL frame; world-space is derived lazily on every API response by `crud._inject_joint_world_axes` (injects `axis_origin` / `axis_direction` for frontend compat). This is drift-free under repeated cluster transforms — there is no longer any "rebase" math at PATCH time. Legacy world-space joints loaded from `.nadoc` files are auto-migrated by `Design._migrate_world_space_joints` model_validator(mode='before') using `_world_to_local_joint`. Helpers: `_world_to_local_joint`, `_local_to_world_joint` in `backend/core/models.py`.
- `Design.cluster_joints: List[ClusterJoint]` with `to_dict` / `from_dict` round-trip
- POST/PATCH/DELETE routes in `backend/api/routes_cluster_joints.py` (extracted from crud.py in Refactor #29, 2026-06-16; the pure builders `_build_add_joint` / `_build_update_joint` / `_build_delete_joint` + the `AddJointBody`/`PatchJointBody` models moved with them) — undo-stack integrated AND logged in `feature_log` as MinorOpSubtypes `joint-place` / `joint-update` / `joint-delete` under a Fine Routing cluster. Endpoints route through `design_state.mutate_with_minor_log`; the replay dispatcher `_replay_minor_op` **stays in crud.py** and imports the three builders **function-locally** from `routes_cluster_joints` (top-level would be circular — that module imports `_design_response` back from crud.py). `joint_id` is generated at the endpoint and stored in params so mid-cluster slider seek replays produce a deterministic joint id. The endpoint converts the user's world-space click to the cluster's local frame BEFORE calling `mutate_with_minor_log` so the params dict is invariant under any intervening cluster transforms during seek replay.
- API client helpers in `frontend/src/api/client.js`

### Frontend scene files
- **`frontend/src/scene/joint_renderer.js`** — the main file for this feature:

  #### Surface geometry (define mode)
  - `_bundleGeometry()` — fits a prism to cluster helix axes; lattice-aware exterior panels when `latticeType` passed
  - `_computeExteriorPanels()` — UV inter-helix refAngle derivation, canonical bins, boundary-layer filtering, ±1.5nm panel half-width
  - `_convexHull2D` / `_expandHullCorners` — convex hull of helix UV positions for cap corners (avoids spike artefacts)
  - `_buildPanelSurface` — rectangular panel faces + convex-hull caps
  - `_buildPrismGeometry` — regular N-gon fallback prism
  - Three independent surface meshes shown in define mode:
    - `_surfaceMesh` — exterior lattice panels (blue `0x4488ff`), default **off**
    - `_surfaceMesh2` — regular polygon (orange `0xff8844`), default **off**
    - `_hullMesh` / `_hullWire` — convex hull prism (green `0x44ff88`), default **on**
  - `_hitMesh` removed; `_hullMesh` is always in scene as gap-fill fallback
  - `_surfaceGrid` — periodic bp grid rings (always built, always visible; matches hull shape)
  - `_surfaceHover` — per-bp hover rings (vertex-coloured, fading on pointermove)

  #### Raycast priority in define mode
  When hull surface on → only `_hullMesh` is hit-tested (exclusive).
  When hull off → exterior panels / polygon first, then `_hullMesh` as gap fallback.

  #### Joint indicators (persistent, always visible)
  - Ghost preview arrow + checkerboard sprite on hover
  - Placed joint: white shaft + cone + checkerboard sprite + white rotation ring
  - All arrow/ring parts: `renderOrder 9999`, `depthTest: false`, `transparent: true` — renders over everything
  - White rotation ring: 1 nm above surface along axis (`position.y = -PREV_HALF_LEN + 1`)
  - `pickJoint(e)` — shaft/cone pick; `pickJointRing(e)` — ring-only pick

  #### Repr mode
  - `_hullReprMeshes: Map<clusterId, THREE.Group>` — persistent hull repr (one group per cluster)
  - Each group: `MeshPhongMaterial` (shininess 60, specular #88ccff, polygonOffset) + `EdgesGeometry` black lines
  - `setHullRepr(on)` — builds/clears all cluster hull meshes; called by `main.js` repr system
  - `rebuild(design)` and `dispose()` both clean up `_hullReprMeshes`

  #### Cluster panel toggles (in define mode joint section)
  - Hull surface ✅ (default on, green accent)
  - Exterior panels ☐ (default off, blue accent)
  - Regular polygon ☐ (default off, orange accent)
  - Solid fill ✅
  - Debug overlay ☐ — live overlay showing source, normal, azimuth, matched panel data

  #### Public API
  `enterDefineMode`, `exitDefineMode`, `setExteriorPanels`, `setHullSurface`, `setRegularPolygon`,
  `setShowFill`, `setDebugOverlay`, `setHullRepr`, `rebuild`, `highlightJoint`, `clearHighlight`,
  `pickJoint`, `pickJointRing`, `captureClusterBase`, `applyClusterTransform`,
  `setVisible`, `isVisible`, `dispose`, `getPanels`

- **`frontend/src/scene/cluster_gizmo.js`** additions:
  - `setConstraint(type, joint)` — switches mode to rotate when joint selected
  - `_showLine` / `_hideLine` — axis-translation drag handle
  - `beginConstrainedRotation(joint, e)` — starts ring drag from pointerdown on indicator ring
  - Orange rotation ring: `renderOrder 9999`, `transparent: true`, 1 nm above surface
    (`_ringMesh.position.copy(_axisOrigin).addScaledVector(_axisDir, 1)`)

- **`frontend/src/ui/cluster_panel.js`** additions:
  - Pivot dropdown, `setPivotOptions`, `setSelectedPivot`
  - Joint section surface toggles (hull, exterior panels, regular polygon, solid fill, debug overlay)

### main.js wiring
- `_onToolPickPointerDown`: checks `pickJointRing` first; calls `beginConstrainedRotation` if hit
- `_onToolCanvasClick`: checks `pickJoint`; updates dropdown + constraint
- Hull Prism added to `_ALL_REPRS` as `repr: 'hull-prism'` / `id: 'menu-view-hull-prism'`
- `_setRepresentation('hull-prism')` → `_setCGVisible(false)` + `jointRenderer.setHullRepr(true)`
- All other reprs call `jointRenderer.setHullRepr(false)` on activation

### index.html
- `<button id="menu-view-hull-prism">Hull Prism</button>` added to Representation submenu

---

## Hull prism rendering fixes (2026-04-24, kinematics-cleanup branch)

Four bugs caused hulls to overlap / occlude geometry:

### Root cause: connector rows inflated the hull cross-section
`_computeExteriorPanels` used ALL `cluster.helix_ids`, including ssDNA connector helices (no dsDNA backbone) and overhang-only rows. For Nanosynth_Final, bottom/top rows had zero dsDNA positions, so their UV projections expanded the panel layout beyond the actual rigid body.

**Fix**: `_bundleGeometry` now tracks `dsHelixIds` — the set of helix IDs that contributed ≥1 dsDNA backbone point (both FORWARD and REVERSE strands present, no overhang). Only these are passed to `_computeExteriorPanels`:
```js
const panelHelixIds = dsHelixIds.size >= 3 ? [...dsHelixIds] : cluster.helix_ids
```
Result: Nanosynth_Final cluster 1 Y range changed from −1.12–7.88 to 0.75–6.00 (gap, not overlap, between clusters).

### Material: transparent depth occlusion
`_hullMeshPhong` used `side: THREE.FrontSide` with default `depthWrite: true`, causing translucent hulls to write to the depth buffer and occlude geometry behind them.

**Fix**: `side: THREE.DoubleSide, depthWrite: false` on `MeshPhongMaterial`. Edge line materials also set `depthWrite: false`.

### Short-helix axis-endpoint fallback
When backbone positions are unavailable, the fallback used all `cluster.helix_ids` axis endpoints — including very short connector helices (<2 nm) that skew the centroid.

**Fix**: Fallback filters helices with `lengthSq < 4.0` (i.e. <2 nm). Uses long axes if any exist; falls back to all axes only if none pass.

### currentGeometry not passed to _bundleGeometry
`_buildHullForCluster` was called with `null` for `backbonePositions`, so the backbone-point path was never used.

**Fix**: `_buildHullForCluster` now reads `store.getState().currentGeometry` and passes it.

---

## Known issues — MUST REVIEW NEXT SESSION

**Why:** rotation tools were left with bugs at session end. User confirmed "there are still many bugs."

### Priority items to investigate:
1. **Ring drag doesn't feel right** — `beginConstrainedRotation` bypasses the proximity check; may start drag even when click was far from the ring. Gizmo ring radius (bounding sphere) may differ from indicator ring radius visually.

2. **Default mode on joint select** — `setConstraint('joint', ...)` switches translate→rotate, but if already in rotate it stays. Selecting centroid does NOT reset the line handle.

3. **Line handle (axis translation)** — not yet tested in practice. The `_closestTOnAxis` formula may have bugs; `_linePerpTrans` accumulation from pivot may drift.

4. **`beginConstrainedRotation` when cluster not yet active** — if no pivot set, `_dummy = null` guard fires but cluster panel pivot dropdown won't be populated.

5. **Two overlapping rings** — indicator ring (small, ~1.18 nm) + gizmo ring (large, bounding sphere) both visible in rotate mode. May look cluttered.

6. **`exitDefineMode` cleanup in `_resetForNewDesign`** — confirm listener cleanup path is reached when File > New fires before tool deactivation.

7. **Hover ring fade performance** — `_updateHoverGrid` iterates all bp rings on every `pointermove`. Not yet profiled for long clusters.

## Corner-style T Join — December 4, 2026

New distinct `corner_t` request/feature method, separate from legacy end-face
`corner` and existing-seam experimental refinement. User explicitly authorizes
local scaffold/staple nicking and rerouting. Rectangular square-lattice faces,
perpendicular axes, common-row alignment; depth pairs outer stem layers with
bottom crossbar layers moving inward. Stem slides axially; native atom support
sets miters. Short reciprocal connections and native local lattice crossovers
complete residual connectivity. Full per-base backbone plus duplex-component
check, final native atom gate, bounded ±4 bp short-register search, atomic
preview/apply, stored accepted register and deterministic native replay.
Core modules `cluster_join_t`, `join_t_plan`, `join_t_routing`,
`join_t_connectivity`; UI in existing Join panel/controller. No molecular
placement formulas, phase constants or library qualification rules changed.
See `docs/cluster_join.md` for exact scope and exclusions.

End to side immediate display follow-up (2026-12-04): `end_side_preview.js`
uses `face_catalog.display_frame` native axes and frame to draw complete miter
paths synchronously on bp/depth/quarter-turn edits. No interactive placement API
roundtrip; native routing check still gates Apply. Keep the original root hidden
between edits; restore only on reset/cancel. This supersedes the previous slow
native-placement stage for interactive rendering. Inner short seams are shown
by the checked result, not invented as rigid elbows in the provisional display.

Cluster-stage snap follow-up (2026-12-04): Join calls selectionManager's
`previewToolCluster` adapter, backed by the ordinary exact/nearest bead resolver
and yellow preview glow. Hover and click share the resolution and eligible-ID
filter; exclude the fixed cluster during end selection. Face stages retain the
hull raycaster. Clear tool hover on stage changes, leave, reset and deactivate.

Directed arrangement matcher (2026-12-04): EndSide algorithm v2 uses
`join_t_matcher.py` for explicit side/end slice assignments. Version 1 stays
unchanged for replay. Shared `corner_rails` drives both polarity filtering and
native seam endpoints; equal display colors alone are not the predicate.
`/cluster-join/arrangements` + headless `arrangements/select_arrangement` share
native planning. UI `join_arrangements.js` caches catalogs separately from exact
bp/seam validation; selected ID is in the feature parameters/token. Alternatives
are only polarity compatible until selected and checked. The native validator
may reject crossings, inadequate short links, material or routing changes.
