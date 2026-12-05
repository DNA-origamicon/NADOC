# Join clusters

For the native headset workflow, see [VR Join clusters](vr_join.md).

Open **Tools → Join…** or the **join** button in the desktop tool row while
editing a part. Join uses the shared draggable tool popup and the native 3D view.

1. Hover near a cluster. Diamonds mark available side attachments;
   spheres mark end attachments. Click the point that should stay fixed.
2. Hover over a different cluster and click its moving attachment. Join previews
   a rigid transform of that entire cluster, shown in translucent cyan. Amber
   and green arrows show the two directed scaffold connections.
3. Adjust **Gap**, **Roll**, and **Tilt** and inspect the proposed placement.
   **Apply join** becomes available only after the current proposal passes its
   routing and placement checks. Applying creates one undoable history entry.

The first cluster stays fixed. The second cluster moves and rotates to face the
first attachment. Gap accepts 0.3–10 nm, roll ±180°, and tilt ±60°.

**End-to-end · Corner-style** is the default in the Join panel. It connects the
whole selected face with a unique, polarity-compatible helix correspondence,
then fuses both scaffold termini and compatible complementary terminal staples.
Unequal, ambiguous or incompletely open faces are refused instead of partially
connected. Existing interior routes and nicks remain intact. Closed strand cycles
are refused rather than repaired by inserting an unrequested nick.

**Unpaired bases per seam** defaults to **0–8 nt** for this method. Zero permits a
direct connection when native backbone screening allows it. For each bounded
terminal choice, the shortest native insert is evaluated using Corner's seam
candidate evaluator and contour envelope, without the flexible bridge slack rule.
Longer inserts remain candidates when the shortest ones clash. The search ranks
total inserted nucleotides first, total absolute terminal edits
second, and endpoint separation third. It checks up to 256 combined candidates;
exhaustion is reported explicitly. This is not a complete steric/energy optimizer.

Connections are explicit inline seam records, as in Corner, with no synthetic
connector helices. Scaffold and staple inserts can differ in length. Ordinary
native insert placement is retained: Corner's separate approved molecular fitting
provider is not reassigned to Join, and identical atom placement is not claimed.

**Maximum trim** and **Maximum extension** independently bound each duplex end
(default 8 bp, range 0–32). Zero prevents that adjustment direction. Available
native helix stations limit extensions. Complementary scaffold/staple termini
must coincide; both terminal domains change together and retain at least two
bases. Protected junctions, loop/skips, flexible marks, hidden bases and annotated
overhangs constrain edits. The requested rigid pose is preserved.

Recorded Bevel faces supply their current normal and occupied boundary. The
selected Bevel parameters are copied into Join's history inputs. Picking one
attachment selects its whole face for Corner-style joining. Free movement also
requires one unambiguous complete face pair. This workflow targets joining before
autoscaffold routing; an autoscaffold-specific eligibility policy is deferred.

**Flexible bridges** supports end-to-side and other partial attachments, retaining
its minimum 3 nt and slack rule. **Paired flexible ends** preserves the earlier
four-bridge terminal-adjustment method and saved-history replay. Historical API
requests with no method retain the flexible behavior; the panel explicitly sends
the selected method and its bounds. Neither legacy method is whole-face routing.

The preview lists each helix by its visible label, old/new terminal bp and signed
length change. Green terminal overlays indicate extension, pink trimming, and
purple bridges identify staples. Apply records the method, bounds, selections and
bridge identities in one replayable Join feature. Affected sequences are cleared;
unchanged strands retain their sequence and topology. Terminal and connector
nucleotides are accounted separately, including every removed terminal nucleotide.

The paired flexible method retains its earlier 256-candidate per-pair search and
64 connection-set retry limit. No method guarantees a mechanical angle or changes
helix phase constants. See the [source audit](magicdna_interchange.md#joincorner-source-audit--november-27-2026).

Validation covers square-lattice Bevel start/end faces, previously routed ends,
fixed/free pose behavior, trim-only and locked bounds, nucleotide accounting,
undo/redo and independent replay. Honeycomb/curved end-to-end qualification and
MagicDNA curved export remain separate work.

Focused validation for this extension: 9 recorded square-bundle cases cover
both trim directions, precursors and previously routed scaffolds, point-picking
and free movement, bounds rejection, staple preservation, undo/redo and replay
after serialization. Six contour/schema checks and 24 frontend checks pass.
An isolated app workflow passes preview and Apply and checks that the ghost
stops at occupied material; its preview was visually inspected. Test parts,
revision stores, screenshots and isolated viewer credentials were removed and
absence verified. No MATLAB run, simulation, curved-export round trip or
honeycomb-specific beveled Join verification was performed in this extension.

**Escape** first drops the second pick, then resets the first pick, then closes
the tool. **Reset picks** starts another selection; **Refresh sites** reloads
the available attachments. Orbiting over empty space remains available. Changing
the native design or switching documents retires the preview. Routine autosave
metadata updates preserve the picks and refresh their preview. An uncertain
network outcome requires **Refresh design** before another attempt.

## Scaffold construction

Join opens the selected directed edges `a → b` and `c → d` and splices their
paths using `a → d` and `c → b`. The moving scaffold's adjacent, same-helix nick
is closed; the fixed scaffold's termini remain. The result is one linear
scaffold instead of two. The two bridges contain explicit, counted ssDNA bases
and native flexible-segment marks, which are included in simulation exports.
They are not merely drawn connections.

Existing nucleotide occupancy, staples, and routing away from the splice are
preserved. Existing flexible-segment references are remapped to the merged
strand. The merged scaffold sequence and custom-source length are cleared
because the old sequence cannot describe the new route. Assign a scaffold of
the exact new length, reassess staple complementarity, and run readiness checks
before treating the design as ready to fold.

This directed splice follows the same useful construction principle as
MagicDNA's end-to-side DSCC operation; it operates on NADOC's native open
scaffolds and history. See the [original MagicDNA implementation](https://github.com/cmhuang2011/MagicDNA/blob/fd09b660b542e03a6d3f87dc2f5ff871219c8eab/class/hyperbundle.m#L6146)
and [publication](https://doi.org/10.1038/s41563-021-00978-5).
The separate [Help preview gallery](t_junction_previews.md) illustrates related
constructions without editing a part.

## Checks and current limits

The preview checks native domain order, occupancy, junction records, exact
nucleotide accounting, scaffold merging, and occupied backbone clearance.
It rejects rigid DNA separations below 0.65 nm and hard overlaps below 0.30 nm
between new connector beads and nonbonded DNA, including the other connector.
Directly bonded neighbors are excluded from the connector overlap check.
Apply recomputes the result atomically against the document, revision, and
preview token. Rejected or stale requests do not move a cluster or alter routing.
Undo, redo, history navigation, reverting/deleting Join, and save/reload restore
the pose and scaffold together.

Join currently requires disjoint whole-helix clusters. For immediate routed joins, the moving cluster needs
one scaffold with a closable adjacent nick and no existing external routing
connections or kinematic joint. Joined structures can stay fixed while further
independent clusters are attached. Hierarchical, domain-only, overlapping,
imported-residue, reference, individually posed nucleotide, and overhang-driven
clusters are excluded; moving overhang-bearing clusters are also rejected.
The popup reports eligibility or a specific reason when a proposed pair fails.

Clearance checks reject obvious backbone collisions; they do not predict
folding yield or molecular relaxation. A single pair of flexible bridges does
not constrain a mechanically rigid angle. Simulation and additional structural
constraints may be needed for the intended shape.

## Focused verification

Backend coverage is in `tests/test_cluster_join_core.py`,
`tests/test_cluster_join_api.py`, and `tests/test_cluster_join_history.py`.
It includes real routed bundles, both attachment directions, repeated joins,
bent geometry, loops/skips, fine routing edits, stale requests, native export
accounting, and history restoration. Frontend controller coverage is in
`frontend/src/scene/cluster_join_tool.test.js`. The isolated browser workflow in
`frontend/e2e/cluster_join.spec.js` uses actual hover/click selection, preview,
Apply, undo, redo, and both tool entry points.

## Free movement and multiple connections

The **Selection** box has independently clearable **Fixed** and **Moving**
fields. In point-picking mode, clearing either field keeps the other selection
and invalidates its old preview. Click a field to replace that selection.

Choose **Free movement**, then click a cluster body. A cyan preview
and translate gizmo appear. Use **Translate** / **Rotate**, or **Tab** while the
canvas is focused, to change gizmo modes. The authored design stays unchanged
until **Apply join**. Cancel, closing the tool, changing documents, or clearing
the moving selection discards the temporary pose.

Leave Fixed empty to search nearby eligible clusters, or click its field and
choose a particular fixed cluster. **Connection reach** sets the maximum
attachment-center separation (0.3–10 nm). While dragging, dashed gray lines
provide immediate proximity feedback. Colored, directed bridges and the
connection count appear when the current pose passes backend routing and
clearance checks. Gray hints are not promises of valid connections.

**Apply join** preserves the exact previewed position and rotation and commits
all colored connections as one undoable edit. There is no alignment snap and no
fixed connection-count limit. Each attachment pair creates two native ssDNA
bridges. Undo/redo restores the whole pose and route together.

The search examines every usable side edge and exposed end attachment within
reach across eligible fixed clusters. An integer optimizer selects the maximum
number of connections that can coexist, preferring shorter connections among
maximum sets. It enforces nucleotide attachment capacity, connector clearance,
and (for already routed clusters) complete linear scaffold paths. Conflicting
alternatives are excluded; compatible joins are not thinned to a sparse sample
or restricted to one fixed scaffold.

### Unrouted clusters

Scaffold precursors do not need a completed route before Join. Preview checks
all proposed nicks and ligations against the existing scaffold strands. **Apply
join** immediately creates every previewed connection as real ssDNA connector
domains and scaffold ligations, preserving the exact pose. The connectors render
as native DNA and are included in simulation exports; no later routing command
is needed to make the joins.

All original nucleotides, staples, and unaffected strands are preserved. If a
connection set closes a cycle, an ordinary native backbone edge receives a nick
so every scaffold remains linear. Several scaffold paths may remain: Join makes
the selected inter-cluster connections without completing unrelated internal
routing. Changed scaffold sequences are cleared. The pose, nicks, connectors,
and ligations form one undoable edit and survive save/reload.

After joining, select either rigid cluster in **Move/Rotate** and choose
**Constrained (tethers)**. All Join-created flexible ssDNA bridges participate
in the free-until-taut motion constraint, including connectors that belong to
neither rigid cluster. Unmarked rigid connections still block this option.

After Join, **Tools → Routing → Autoscaffold** completes the internal scaffold
routing. Both Seamed and Seamless routing preserve the actual Join ligations,
connector nucleotides, cluster poses, staples, and assigned nucleotide sequences.
Each connected joined component becomes one linear scaffold. Constrained movement
remains available because flexible marks follow their nucleotides into the new
route. Autoscaffold is a separate undoable operation.

The joined-component router protects bonds rather than freezing entire scaffold
strands. It uses lattice-valid crossovers, reciprocal interior seams in Seamed
mode, and end turns with at least three bases of ssDNA clearance from staples.
If no complete route is found within the bounded search, the original design is
retained; a fragmented partial result is not reported as successful. Whole-helix
clusters are supported; domain-level cluster membership requires a separate
membership remapping workflow.

Legacy saved join constraints remain readable and can still be realized by an
explicit Auto scaffold operation.

The distance-ranking and non-reuse behavior is informed
by MagicDNA's `SortDist` assembly workflow in
[`class/hyperbundle.m`](https://github.com/cmhuang2011/MagicDNA/blob/0c574bad121c260c04589fc050db63ab90250a36/class/hyperbundle.m#L7645).

Run `uv run pytest tests/test_cluster_join_free.py tests/test_cluster_join_constraints.py tests/test_join_scaffold_router.py` for multi-connection routing,
export, exact-pose and undo/redo checks. Run
`cd frontend && npx playwright test --config playwright.join.config.js` for the
isolated point-picking, free-movement gizmo and T-junction browser workflows.

To check a local saved design without changing it, set
`NADOC_JOIN_VERIFY_DESIGN=/absolute/path/T-junction.nadoc` when running
`tests/test_join_scaffold_router.py` or the Playwright `cluster_join_document.spec.js`
tests. Both workflows open temporary copies; no user design is committed.

## Generate Design

In **Generate design**, choose **Branched (experimental)**, then **Join branches
(particle-directed)** under **Branch geometry**. The generator searches planar
layouts with a solid stem and continuous bundles, curved where needed so their
terminal helical axes point toward their nanoparticles. For four particles, two bundles
each serve one particle pair and attach to the middle stem with one Join apiece.
This retains two opposed T-like junctions, as in the opposed-split Connectivity
previews, with only two Joins. For three particles, one nanoparticle terminates
the stem and one continuous bundle serves the other pair through a single Join.
Straight crossbars remain eligible when their axes already point toward both
particles; curvature is introduced when the particle arrangement requires it.
Branch directions follow the particle arrangement automatically, so this mode
has no rotation control. Each bundle is routed independently and connected with
native pose-preserving Join. The search favors larger continuous bundles and
short ssDNA bridges; several bridge pairs can restrain a junction more than a
single pair.

**Branch scaffold** selects 7249 or 8064 bases; **Automatic** compares both.
Cross-sections and short bundle end extensions use the entire chosen scaffold.
The routed total includes curvature insertions/deletions and every Join bridge
base. The calculation reports the number of Joins, total bridge bases and longest
bridge, alongside scaffold utilization.
Each Join is recorded as its own feature history step. Particle centers remain
fixed; routing, scaffold accounting and attachment fitting must pass before
construction is committed. Generation uses these first-pass checks without
running automatic CanDo analysis or ranking candidates by simulated flexibility.
Optional simulation jobs remain available to assess the resulting design.

This option supports honeycomb and square lattices. It is a bounded planar
layout search, not an arbitrary spatial branch optimizer. Join's flexible ssDNA
connections do not guarantee rigid branch angles. Existing curved and straight
lattice branch modes remain available.

Follow-on seamless autoscaffold currently attempts to rewrite these inline seams.
The existing routing-integrity guard rejects that operation atomically and retains
the joined design. A successful Join → seamless-autoscaffold workflow requires
seam-preserving router integration; this change does not provide it. Tests cover
that rejection and document preservation, not successful downstream autorouting.

### Local integration qualification — December 2, 2026

The point-picked Corner-style Bevel Join preview/Apply workflow passes in the
integrated app. The browser test now scopes the seam Method selector to its own
fieldset. Free-movement Corner-style history remains experimental: ISSUE-302
tracks an overlap between free-pose and opposed-cluster Corner discriminators
in replay and molecular-provider selection. Passing geometric proposals alone
do not qualify saved free-movement history. The default point-picked workflow
and existing native providers were not changed during this integration.

### Corner-style T — December 4, 2026

Tools → Join → **Method: Corner-style T** selects two existing part clusters:
Fixed is the crossbar, Moving is the stem. **Corner depth** pairs the bottom
crossbar layers with successive outer stem layers on both sides. For two 4×4
beams, depth 1 creates eight duplex corners and short connections for the eight
inner stem duplexes; depth 2 creates sixteen duplex corners. The geometric
maximum is `min(crossbar layers, floor(stem layers / 2))`; available routing and
geometry may restrict it further.

This first method requires rectangular square-lattice beams, perpendicular
straight axes and matching aligned rows across the common face width. It does
not rotate skewed parts into alignment. It preserves lateral placement and
slides the stem along its axis to supply miter material. Native rigid-atom
support determines retained tips. The operation may trim terminal material,
nick and reroute both scaffold and staples locally. Continuous upper crossbar
layers remain present. Native lattice crossovers within one square period
(32 bp) of the junction connect residual components; ordinary lattice bonds
are never replaced with forced ligations. A backbone-and-duplex connectivity
check rejects disconnected leftover arms, including separate arms sharing a
helix record. Scaffold path count is reported; this method does not promise a
single scaffold or assign a new sequence.

Opposed corners and inner-layer connections use the existing native inline
seam provider. Preview checks complete final atoms for join clashes, ring
piercing and seam bond lengths, trying short-connection registers within ±4 bp
when necessary. Failure leaves the document unchanged. The accepted register,
depth, cluster selections and stable construction identity are recorded in the
single undoable `cluster-join` feature with `method='corner_t'`, version 1.
Reopening and independent replay reproduce trimming, connections, local nicks,
reinforcement crossovers and the stem transform. Existing `corner` and
`end_to_end` methods retain their schemas. Reassign sequences after joining.

Current exclusions include overhang/loop-bearing affected strands, individual
nucleotide poses, overlapping or hierarchical clusters, and strands attached
to material outside the two selected beams. The moving stem must not already
have a Join or kinematic attachment. An infeasible register, missing
local crossover or failed geometry check is an explicit rejection, never a
partial join. Mechanical rigidity has not been experimentally assessed.

Validation entry points: `just test-focused tests/test_cluster_join_t.py`;
`just test-frontend frontend/src/ui/cluster_join_panel.test.js frontend/src/scene/cluster_join_tool.test.js`;
`just validate-safe uv run python -m scripts.run_join_t_e2e` for the isolated
native app workflow. The browser runner cleans its workspace and caches on
failure and retains only review screenshots under `.development-artifacts/`.

December 4 validation: 8 new backend checks (native depth 1/2, full atoms,
API candidate selection, Apply, serialized reopening, replay and undo), 34
existing Join regressions, 30 frontend checks, the actual T Join browser flow,
and all 29 smoke checks passed. Review PNGs are in
`.development-artifacts/corner-t-join-20261204/`; temporary workspaces and test
servers were removed. Changed Python files pass Ruff. Repository-wide lint
reports six errors outside this change. `main.js` LOC delta for this feature: 0.

### End to side — explicit face selection (December 4)

Tools → Join → **End to side** replaces the Corner-style T menu entry. Pick the
side cluster, one lateral Hull Prism face, a different cluster, and one end cap.
The numbered selection rows can restart any stage; Escape steps back. The
selection dropdown is a keyboard alternative to the same viewport actions.

The moving end is oriented against the chosen side and centered across its
width. Attachment bp defaults to the midpoint of the side beam's occupied
interval; **Center** restores that bp. Rotation selects 0°, 90°, 180°, or 270°
about the moving beam axis. Corner depth and the maximum unpaired seam length
control the existing native corner routing. A quick rigid-placement ghost is
followed by the actual native Corner preview, including canonical seam placement.
Apply remains disabled until that exact selection passes the atom checks.
Changing any setting retires the checked preview. Local scaffold and staple
nicking/rerouting remains permitted; sequences must be reassigned afterward.

This first face picker requires complete square-lattice rectangles with at least
two rows and two columns, straight duplexes, and planar ends sharing an occupied
bp span. Common face widths must match after rotation. Honeycomb, irregular
faces, and unsupported routing fail with an explanation. A position too close
to a beam end can lack material for the two opposed corners. A geometric pose
is not a guarantee of a polarity-compatible, clash-free route.

Existing `corner_t` feature rows replay unchanged. New rows use `end_to_side`
and retain explicit side/end selection, attachment bp, quarter turns, corner
depth, accepted short-connection offset, and stable connector identities. Pose,
trimming, nicking, seams and reinforcement replay together in one undoable feature.

Headless HTTP actions share the UI routes:

- `GET /api/design/cluster-join/faces`: revision-pinned cluster eligibility,
  six face IDs/normals/centers, and occupied bp limits.
- `POST /api/design/cluster-join/placement`: read-only rigid-placement preview.
- `POST /api/design/cluster-join/preview`: checked routing and native display data.
- `POST /api/design/cluster-join/apply`: checked-token mutation and feature history.

The last three accept `method: "end_to_side"`, `fixed_cluster_id`,
`moving_cluster_id`, `side_face` (`row-`, `row+`, `column-`, `column+`),
`end_face` (`start`, `end`), `attachment_bp` (integer or midpoint default),
`quarter_turns` (0–3), `corner_depth`, `max_bridge_nt`, `expected_design_id`,
and `expected_revision`. Apply additionally requires the preview token.
UI face labels are Side 1 (row−), Side 2 (column+), Side 3 (row+), Side 4 (column−).

Python can drive the same stages in the intended document context:

```python
from backend.api.headless_join import EndToSide

join = EndToSide()
join.select_side_cluster(side_id).select_side("row-")
join.select_end_cluster(end_id).select_end("end")
join.set_attachment_bp(48).rotate(0).set_corner_depth(2).set_seam_limit(8)
pose = join.placement()
report = join.preview()
if report["valid"]:
    response = join.apply()
```

`center()`, `reset()`, and `refresh()` mirror the controls. Every selection/parameter change
invalidates the helper's token; changing the underlying document requires a
fresh session/catalog. Authoring through this API does not waive publication
and independent history replay requirements.


End to side validation: 46 focused backend tests passed, including all face/end/
quarter-turn placements, native atom checks, headless parity, JSON reopening,
independent replay and legacy Join contracts. All 34 focused frontend tests
passed, including delayed geometry, mode restoration, raycasts and stale previews.
The full native app workflow exercised depth 1/2, rotation and attachment bp;
subsequent focused app reruns verified fixed-footer visibility, cluster selection
mode, all four real hull clicks, Apply and replay on the final controls.
`--layout-only` selects that shorter app regression. One interrupted run and
one cold-cache fixture-readiness failure were not counted as passes; their
cleanup and follow-ups are recorded in ISSUE-310 through ISSUE-312.
`main.js` change for this request: +1 thin wiring line. Changed Python passes
Ruff; repository lint retains six unrelated existing errors.

Final December 4 checks: all 29 smoke tests passed. A separate SIGTERM fault
check verified that the Join browser runner removes its owned server/browser
processes and temporary workspace after interruption. No test parts were retained.

Hull selection follow-up: cluster-pick stages keep their raycast proxies invisible,
including on hover. Side/end face overlays appear only after selecting that
cluster. The native app workflow and focused selector/controller tests passed;
`join-side-cluster.png` and `join-side-face.png` retain the before/after views.
Follow-up verification: 29 focused frontend tests, the live native Join flow,
and all 29 smoke tests passed. Test workspace cleanup was verified. This
follow-up adds no main.js lines. Polarity rendering awaits the requested
convention clarification.

### Historical scaffold polarity display (December 4, 2026)

Superseded by **Default display colors** below.

Selected End to side clusters temporarily use cylinders colored blue (#29b6f6)
for recorded scaffold FORWARD and red (#ef5350) for REVERSE, matching the initial
lattice canvas. Per the revised user preference there are no polarity arrows.
Missing or mixed direction is gray. Clearing, cancelling or applying
restores the current normal appearance; no authored representation override is
written by selection. The checked native preview uses the same display.

Visualization → Coloring → **Cylinder polarity** enables this convention for
helix-level elements in Full, Beads and Cylinders, including mixed cylinder
regions. Nucleotide elements retain strand coloring. Part and assembly rendering
share the polarity lookup and recolor their existing geometry; no extra arrow
geometry or render callbacks are added. Pure atom/surface/hull views
do not expose this helix-only option.

The isolated app exercise passed four canvas picks, preview/Apply, independent
history replay, temporary-style cleanup, and sidebar polarity/strand toggles.
Review PNGs are local under `.development-artifacts/corner-t-join-20261204/`.
An earlier run was invalidated by a development reload and is not counted as a
pass. Test workspace, caches and authored fixture files were removed.

Final color-only revision: 47 focused tests and the complete isolated End to side
browser exercise passed, with lattice-blue/red cylinder colors and no polarity
arrow objects. The preceding integration smoke run passed all 29 checks. Lint
still reports the same six unrelated backend/test errors. The fixture now waits
for New Part's initial workspace upload before installing its native source;
this avoids racing the document's initial save. All temporary roots were removed.
`main.js` net change for the polarity feature: −8 lines.

### Placed model and connected corner cylinders (December 4, 2026)

The End to side placement endpoint now includes a native preview component of
its posed candidate. This uses the existing private preview owner: both selected
clusters retain blue/red polarity cylinders, and the original display root is
hidden until the preview clears. The checked join replaces the placement preview
without exposing the original end cluster. No live geometry, topology or saved
appearance is changed by this display operation.

`corner_cylinder_geometry.js` builds shared-ring miter surfaces at the designed
angle. Corner guides use this continuous surface instead of independent rods.
`corner_cylinders.js` adds native cylinder sleeves at paired, explicit Corner seam
records whose terminal axes meet. It does not turn an ordinary crossover, lone
strand bridge, periodic seam or skew short connection into a rigid elbow. The
native cylinders continue to own the arms; their end caps sit inside the joined
surface. Polarity/custom colors, native axis poses and visibility remain renderer
inputs. Shared assemblies draw the surfaces in the cylinder detail bucket and
reuse the same geometry and coloring logic.

The 4×4, depth-1 T example produces eight connected elbows, matching its eight
corner cuts; the remaining short connections remain distinct. Review screenshots
are local development evidence, not published structures. Appearance at extreme
angles and complex deformed assemblies remains subject to human review.

Verification: the native placement/preview/Apply/reopen API test passed; 73 focused
frontend tests passed; the app exercise verified the held placement stage, all
eight elbows, Apply/replay, and the applied Cylinders view. All 29 smoke tests
passed. A final shared strand-color ownership regression check also passed.
`just lint` remains at its six unrelated existing errors. Test roots and owned
servers were removed. `main.js` delta for this follow-up: 0 lines.

### Immediate End to side miter layout

The face catalog includes native occupied axis endpoints and the square lattice
frame. End to side uses these cached inputs to draw a provisional cylinder layout
synchronously, without a placement request for each setting. Paired host arms and
stem helices form single welded miter paths; their original straight cylinders
are omitted. Other layers retain cylinders, with inner stem tips stopping below
the continuous host layer. Short strand connections appear in the checked native
result. Blue/red follows recorded scaffold direction.

Changes to bp, quarter-turn or depth replace this private display in the same
call, retain the hidden original root, and invalidate Apply. Debounced native
validation still supplies the exact cuts, seams and Apply token. Invalid inputs
retain the last display with an error and cannot apply it. Reset/cancel restores
the original. The face catalog is available through the existing headless API;
placement, checked preview and Apply remain native server operations. No native
geometry or authoring history is changed by the provisional display.

Validation for the immediate layout: 39 focused frontend tests, two backend
placement/preview/apply/reopen tests, the real Join browser flow with held native
response and independent replay, and all 29 smoke tests passed. The measured
4×4 combined setting update took 2.5 ms. Six pre-existing unrelated lint errors
remain. Scratch roots and owned servers were removed. This change adds no lines
to `main.js` (delta 0).

During the two cluster-selection stages, End to side uses the selection manager's
ordinary exact-hit/nearest-bead magnet and yellow whole-cluster preview glow.
Only eligible visible clusters participate; the selected side cluster is excluded
when choosing the end cluster. Hover and click use the same resolver. Switching
to a face stage clears that glow and enables the selected cluster's hull faces.
Leaving the canvas, resetting or closing the tool clears the temporary highlight.
No canonical selection is committed by this tool-owned hover.

Cluster snap validation: 45 focused frontend tests, the full Join browser
flow with both cluster hover/commit checks, and all 29 smoke tests passed.
`main.js` delta for this follow-up: 0 lines.

### Directed corner arrangements (algorithm version 2)

New End to side joins enumerate side/end slice assignments rather than forcing
both branches onto the same lowest side layers and outermost end slices. Depth
counts paired layers on each branch. Each branch advances monotonically inward;
left and right branches use disjoint end slices. The matcher reads actual scaffold
domains and checks reciprocal directed scaffold/staple roles using the same
endpoint rule as native seam construction. Mixed/incomplete scaffold directions
are not inferred from grid parity or display color.

`POST /design/cluster-join/arrangements` returns deterministic IDs and explicit
`host_layer`, `stem_layer`, `side` rows, plus a short-connection host layer. The
catalog is a polarity prefilter, not proof of geometric feasibility. Search is
bounded and exposes `truncated`; the UI reports when its list is not exhaustive.
The selected arrangement gets native miter, short-connection, routing, clash and
ring-piercing checks. Apply accepts only the matching checked token. Other
arrangements remain labelled polarity compatible until selected and checked;
failed selections are labelled not feasible for those bp/seam settings.

The graphical selector immediately redraws the chosen miter paths. Catalogs are
cached by document revision, selected clusters/faces, rotation and depth; bp and
seam edits reuse the topology catalog but invalidate the native check. Exact
geometry remains server-owned. Face/depth/rotation changes clear the arrangement
selection. The request/feature log records `algorithm_version: 2` and the selected
`arrangement_id`; version 1 retains its original layer plan for replay.

Headless parity: `EndToSide.arrangements()` lists choices,
`select_arrangement(id)` selects one and invalidates any checked token. Existing
`preview()`/`apply()` run the same routes as the UI. Automatic/default selection
uses the first deterministic compatible arrangement; UI/headless selections are
explicit before checking. No new authored structure files are published here.

Validation: 37 focused frontend tests and 13 targeted backend cases passed,
including v1/unversioned replay compatibility, explicit v2 arrangement replay,
non-default native checking, headless selection and stale-token rejection. The
real browser flow passed with arrangement switching, held native validation,
Apply and independent replay; the updated selector and applied model were
visually inspected. All 29 smoke tests passed. Display update on the 4×4 fixture
measured 2.1 ms; a non-default native validation took about 59 seconds. Six
unrelated pre-existing lint errors remain. `main.js` delta: 0 lines.

### Outer cross-section contract (algorithm version 3)

**Version 3 supersedes version 2 for live End to side joins.** The former
polarity-only catalog could select different host slices on the two sides,
remove an entire outer arm, or route unused stems through retained host arms.
Those are invalid arrangements, not candidates to offer for later checking.

The current straight-arm construction permits only nested pairs: both arms of
every participating side slice must be retained, the participating side layers
must start at the selected face without gaps, and end slices must be consumed
from both outer edges inward. Consequently a fixed face/end/rotation/depth has
at most one arrangement. If polarity excludes it, there is no solution under
this construction. More arrangements require a different, explicitly supported
routing construction; no arms are silently deleted to manufacture alternatives.

The catalog also rejects attachments too close to either side end. Native v3
construction checks that four bp planes remain on every helix at both side ends
and the free end of the moving cluster before routing. The existing atomistic
clash/routing checks remain mandatory. Historical v1/v2 features replay using
their recorded algorithms; live v1/v2 End to side preview/apply requests are
rejected with instructions to use v3.

Both provisional and checked Join previews use continuous miter envelopes from
the same constrained layout, rather than swapping back to overlapping native
cylinder pieces. Short 5′→3′ arrows sit outside both side ends and the free end
of the end cluster, using actual scaffold direction and the posed helix axis.
They are owned by the preview and disappear on cancel/apply. The native molecular
preview remains available in the API response; Apply uses the checked native
candidate, not the display mesh.

Version-3 validation: 40 focused frontend tests, 12 backend cases, the actual
Join/Apply/replay browser flow, and all 29 smoke tests passed. Display tests
cover preserved endpoints, forbidden assignments, miter-solid penetration and
arrow direction/absence for unknown scaffold ownership. Both native corner
depths replay. The 4×4 browser fixture retains all 48 outer helix endpoints and
48 short direction arrows, including after validation; preview updates measured
5–5.5 ms. Screenshots were inspected. Six unrelated lint errors remain.
`main.js` delta for this correction: 0 lines.

### Default display colors (December 4, 2026, supersedes polarity coloring)

Join no longer overrides selected clusters or preview cylinders with lattice
blue/red. Selection temporarily borrows cylinders while preserving their normal
colors and saved representation overrides. The miter preview uses the current
renderer cylinder palette; short scaffold 5′→3′ arrows use the standard axis
color. Unknown/mixed scaffold traversal receives no arrow. The global Cylinder
polarity menu/sidebar option is removed from parts and assemblies. Legacy mode
values fall back to strand coloring. Lattice canvasing itself is unchanged.

Focused verification: 77 frontend checks cover temporary representation restore,
normal preview/arrow colors, coloring fallback and shared assembly repainting.
The real End to side browser workflow passed selection, 48 outer endpoints and
arrows, instant updates (~5.3 ms), native validation, Apply and independent replay.
`main.js` LOC delta for this revision: 0.

### Recommended End to side construction order (December 5, 2026)

1. Extrude each beam separately. Each fresh extrusion automatically owns its
   cluster; no Make Cluster step is needed. Use **Clustering → Rename cluster**
   to name the beams. Renaming records **Rename Cluster**, without moving them.
2. Choose **End to side**, then the side cluster/face and end cluster/end.
   Join positions and rotates the end cluster. A separate Move/Rotate is
   unnecessary. Select corner depth, attachment bp, and quarter-turn rotation.
3. Check and apply the join, then run **Autoscaffold**. Both seamed and seamless
   routing use the authored Join seams as fixed directed connections and must
   cover the connected structure with one scaffold. Staple paths, seam records,
   and cluster poses are preserved; ordinary free-end scaffold turns may extend
   terminal scaffold caps.

Headless parity uses `headless_build.create_bundle`, `extrude_segment`, and
`rename_cluster`, followed by `headless_join.EndToSide` selection/preview/apply
and `headless_build.auto_scaffold`. Join seams now participate in the existing
Corner-aware router. Saved Autoscaffold commands retain their explicit connection
selection, so older histories with an empty selection do not silently change.

The rebuilt **T-shape3** is saved in
`default_workspace()/Join Tests/T-shape3.nadoc`, shown in **This computer →
Join Tests**. On this installation `.nadoc-workspace` selects Archive runtime
storage; the checkout's `workspace/` is not the active welcome library.

The example contains two 4×4 square beams, initially 96 bp (Crossbar) and 64 bp
(Stem), joined at bp 48 with depth 1. Its six features are Extrude, Rename
Cluster, Extrude, Rename Cluster, End to side, and seamless Autoscaffold.
One scaffold visits all 32 helices. Saved cylinders use normal colors and an
overview camera. This replaces the earlier seven-step example that moved the
stem separately and routed before joining.

All 32 seam records survive Autoscaffold: 16 corner and 16 short connections.
The intentional forced junction fraction is 130/177 (73.45%); all 4,988 backbone
edges are measured and below the 1.2 nm display envelope. Final native checks
report zero clashes/piercings and a maximum seam bond of 0.17378 nm. Publication
and saved/reopened independent replay passed through `agent_structure_guard`.
Exact-design review, census and reproducible native recipe are under
`.development-artifacts/join-t-shape3-20261205/`. This is a tool example for
manual review, not a physically relaxed construct.

Verification for this revision: 23 distinct focused backend cases and 24
frontend cases pass. A disposable guard-published copy opens through the normal
editor path with six history rows, one scaffold and the two cluster names;
renaming through Clustering creates the correct history row with no console
errors. All 29 UI smoke checks pass; isolated scratch and owned processes
were removed. The active welcome library lists the rebuilt file. Six pre-existing
unrelated lint findings remain. `main.js` LOC delta: 0.
