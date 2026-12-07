# Join clusters

For the native headset workflow, see [VR Join clusters](vr_join.md).

**Current End to side placement (December 5, 2026):** new UI and headless actions
use algorithm 5 for square lattices and algorithm 6 for honeycomb, with 60°, 75°, 90°, 105° and 120° beam angles. It uses canonical
construction offsets, bounded construction alternatives and native atomic fitting.
See [the completed oblique panel](#oblique-solve-and-apply-panel--december-5-2026).
Honeycomb uses [half-layer depths and 30° rolls](#honeycomb-half-layer-depths--december-5-2026).
For downstream routing, see the [approved preservation validation](performance/join_honeycomb_routing_preserved.md):
all 41 applied HC cases pass Seamed routing with one covering scaffold, zero screened
clashes/piercings and independently replayed history. All eight earlier piercing
failures recover. New commands preserve solved Corner atoms only at matching rigid
anchors and pass whole-model checks before commit; historical commands retain their
original geometry. Route from Latest; requests from a historical cursor are refused.
All 41 Seamless inputs remain infeasible under the existing retained-bond, end-only
routing rules and extension bounds. The [A/B comparison](performance/join_honeycomb_routing_ab.md)
records the demonstrated method and subsequent explicit approval.
Saved algorithms 1–5 retain their original replay behavior. New construction
does not launch the unsuccessful exact atomic-template lookup worker.
Identical checked previews are reused within the same source revision and
document; all source/settings/provider changes invalidate reuse. Earlier lookup
benchmarks below describe the prior implementation.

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
interval; **Center** restores that bp. Square rotation selects 0°, 90°, 180°, or 270°
about the moving beam axis; honeycomb offers 30° steps. Corner depth and the maximum unpaired seam length
control the existing native corner routing. A quick rigid-placement ghost is
followed by the actual native Corner preview, including canonical seam placement.
Apply remains disabled until that exact selection passes the atom checks.
Changing any setting retires the checked preview. Local scaffold and staple
nicking/rerouting remains permitted; sequences must be reassigned afterward.

The square face picker requires complete rectangles with at least two rows and
two columns. Honeycomb uses a supporting prism fitted to native lattice positions,
including nonrectangular cross-sections. Both require straight duplexes and planar
ends sharing an occupied bp span. Paired helix positions across the face width
must match after rotation. Unsupported geometry/routing fails with an explanation. A position too close
to a beam end can lack material for the two opposed corners. A geometric pose
is not a guarantee of a polarity-compatible, clash-free route.

Existing `corner_t` feature rows replay unchanged. New rows use `end_to_side`
and retain explicit side/end selection, attachment bp, quarter turns, corner
depth, accepted short-connection offset, and stable connector identities. Pose,
trimming, nicking, seams and reinforcement replay together in one undoable feature.

Headless HTTP actions share the UI routes:

- `GET /api/design/cluster-join/faces`: revision-pinned cluster eligibility,
  face IDs/normals/centers, lattice-specific depth/rotation steps, and occupied bp limits.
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

The face catalog includes native occupied axis endpoints and the lattice
frame. End to side uses these cached inputs to draw a provisional cylinder layout
synchronously, without a placement request for each setting. Paired host arms and
stem helices form single welded miter paths; their original straight cylinders
are omitted. Other layers retain cylinders, with inner stem tips stopping below
the continuous host layer. Short strand connections appear in the checked native
result. Blue marks the side cluster and red marks the moving end; these are role
colors, not scaffold-direction colors. Arrows indicate scaffold direction.

Changes to bp, quarter-turn or depth replace this private display in the same
call, retain the hidden original root, and invalidate Apply. Debounced native
validation still supplies the exact cuts, seams and Apply token. Invalid inputs
clear the obsolete display, report an error, and cannot apply it. Reset/cancel restores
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

### Solved Full preview and Corner lookup (December 5, 2026)

End to side keeps the immediate mitered-cylinder layout while checking a new
setting. Once native routing and geometry checks pass, it replaces that layout
with Full DNA: backbone beads, bases, directed connections, and inserted seam
bases. The original clusters remain hidden; cancelling restores their saved
appearance. A failed or stale display cannot enable Apply.

Preview uses the same exact-match compact canonical provider as Corner, loading
the 90° shard for recorded face-aligned Join commands. Endpoint atom identities
and the complete assembled-model audit still gate qualified table results.
Missing entries, unavailable providers, or failed assembled checks fall back to
the existing native Join solver and its unchanged acceptance checks. The result
reports `corner_library` coverage and `native_preview.placement_source`;
`validation_scope` distinguishes Corner's whole-model certificate from the
existing native Join checks. Diagnostic 1HB campaigns are not promoted by this
change, and Join does not run their topology-repair operations.

Preview executes and independently replays the native command. Apply verifies
the unchanged source, inputs, and native-result/provider fingerprint, then records
that exact prepared result through ordinary feature recording and returns its
checked display coordinates. This avoids duplicate construction and fitting;
display coordinates are not stored in the authored feature. The
document/token/revision-bound prepared cache holds at most four entries and
96 MiB for five minutes; eviction uses the ordinary geometry path. Only one
Join lookup worker is admitted at a time. Headless preview/apply exposes the
same data, including `prepared_geometry` and `join.reused_preview_geometry`.

The 4×4 bp48/depth1 fixture currently matches 0/16 seam pairs in the runtime
table, so its solved preview uses the native fallback. A focused headless
measurement of that recorded/replayed workflow took 15.76 s to check the preview
and 24 ms to Apply. The earlier display-only handoff still spent 9.55 s repeating
native construction on Apply. These are local software timings, not a claim of
canonical coverage or physical validation. Miter updates remain about 5–11 ms.
The final real-browser check passes Full inventory, hidden-source visibility,
exact Apply geometry equality, native replay and teardown. Its click-to-decoded
response measurement is 5.73 s, including browser/transport overhead; the 24 ms
figure above is specifically the headless backend command.

### Compact guidance, solve progress and depth bounds (December 5, 2026)

Explanations now appear as hover tooltips on the relevant controls; the information
button also exposes current status and solution details. The progress area shows
face loading, arrangement discovery, routing/geometry checking, readiness and
Apply. Work of unknown duration uses an indeterminate bar rather than an estimated
percentage. The solved Full view still replaces the provisional view only after
validation.

Provisional cylinders use Extrude's uniform translucent material (`#58a6ff`,
opacity 0.28, double-sided, no depth writes), ignoring strand/helix palettes.
The depth input and request scheduling use the selected faces and quarter-turn:
maximum depth is bounded by half the end's participating layers and the available
side layers. A continuous side layer is reserved when remaining end layers need
short connections. Four participating end layers allow at most two corners deep;
six allow at most three when enough side layers exist. Impossible depths are
blocked before arrangement/solve requests; native routing retains its own guards.

Benchmark evidence is under `.development-artifacts/join-tooltip-depth/`. The
actual saved T-shape3 currently has the four pre-Join authoring steps. The benchmark
replays that prefix, selects the first compatible arrangement at bp48, previews,
applies, and independently verifies the resulting history in isolated memory.
The source file is never changed. One sequential headless run measured:

| Depth | Selection → solved preview | Apply | Total |
|---|---:|---:|---:|
| 1 | 16.358 s | 0.024 s | 16.382 s |
| 2 | 14.687 s | 0.033 s | 14.720 s |

These measurements exclude post-Join Autoscaffold. Browser measurements use the
same two-extrusion 4×4 workflow and include render/transport overhead; deliberate
review/screenshot pauses between preview and Apply are excluded. The maintained
browser runner accepts `NADOC_T_JOIN_DEPTH=1` or `2` with `--layout-only` and logs
`JOIN_BENCHMARK` alongside Full geometry, native replay and cleanup assertions.

Local Chromium results for the equivalent 4×4 fixture:

| Depth | Arrangement accepted → Full ready | Apply → tool/render complete | Active total |
|---|---:|---:|---:|
| 1 | 21.532 s | 5.765 s | 27.297 s |
| 2 | 20.628 s | 5.945 s | 26.573 s |

These are single observations, not a claim that deeper joins are inherently
faster. Both paths passed exact preview/Apply geometry equality and independent
history replay. The runtime canonical table matched 0/16 seam pairs in both cases,
so these timings include native fitting. `main.js` LOC delta for this revision: 0.

### Connectivity traversal and lookup coverage — December 5, 2026

The T reinforcement graph used `adjacency[key] - membership.keys()` at every
visited nucleotide. The dictionary-view subtraction repeatedly materialized the
visited set. Testing only adjacent nodes preserves the same component partition
and deterministic root numbering, without changing crossover selection or native
history replay. On actual T-shape3, bp48, first accepted arrangement, the combined
reinforcement time across proposal and replay fell from 8.329s to 0.503s at depth1
and from 7.022s to 0.252s at depth2. Total headless selection-through-Apply fell
from 16.441s/14.744s to 8.504s/7.681s. These are single local runs; Autoscaffold
and browser rendering are excluded. Independent replay remains enabled.

Lookup investigation checked the runtime square90 shard (526 variants) and,
read-only, the larger diagnostic 1HB square90 archive (2,047 variants). Neither
supplies an exact solution for the 16 endpoint pairs at either depth. Direct
matching first fails endpoint role/direction identities. Enumerating side-order
and direction-label permutations for diagnosis still gives zero exact matches.
The smallest maximum-anchor residual, even before requiring matching flexible
atom layouts, is 0.021412nm/0.161036nm for the runtime table and
0.020001nm/0.042472nm for the larger archive, versus 0.000001nm admission.
Some pairs also lack the corresponding insert-atom layout.

The Join placement centers independent beams and applies its material setback;
the canonical sweep aligns specified duplex bp stations before trimming. Join
also uses a 0.1nm miter clearance margin, whereas the basic 1HB intersection
sweep uses zero-plane support. A 90° angle alone therefore does not establish
identical endpoint phase, separation, or connector length. The archive inspection
transformed labels only for numeric comparisons; it did not move atoms, alter
routes, publish candidates, or enable the diagnostic archive in production.

Existing tables cannot resolve these exact joins by a lookup-key fix alone.
Additional qualified Join endpoint classes, or a separately reviewed change to
the placement rules, are needed for lookup-only coverage. Native fitting remains
the fallback; tolerance and whole-model validation are unchanged. Reproduction
scripts, per-pair diagnostics and timings are under
`.development-artifacts/join-traversal-optimization/`.

### Canonical solved-offset construction — December 5, 2026

New End to side commands use algorithm 4. Each paired corner is queried at its
continuous local helix/plane intersections **before** choosing retained duplex
tips. The packaged `join-offsets-v1` table contains all 2,048 square 90° solved
constructions from the completed 1HB library: retained-tip offsets, reciprocal
insert lengths, fixed endpoint anchors and original qualification receipts.
`scripts/package_join_corner_offsets.py SOURCE DESTINATION` reproduces the
package and verifies both source shard digests. No fitted molecular coordinates
are installed by this package.

At fractional intersections, the incoming reference station is taken outward
with floor and the outgoing reference with ceil in the oriented arm coordinates.
The continuous positions remain in the report; these are discrete construction
candidates, not interpolated or exact-phase solutions. Candidates use the
library's offsets and insert counts unchanged. Fixed endpoint clouds are ranked
by proper rigid alignment; retained material, native rigid-atom plane clearance
and the existing connector contour bound reject inadmissible candidates. Join
never moves a rejected candidate's tip independently. No matching candidate
fails explicitly. All assembled clash, piercing, bond, routing and outer-section
checks still run before Apply. Non-corner short connections retain their existing
construction method.

Each reported cut includes `canonical_offsets` with template ID, table digest,
continuous intersections, reference stations, offsets, insert counts and endpoint
residual. `exact_endpoint_match` describes anchor agreement only; it does not
certify whole-model geometry. The command records `corner_library_sha256`, and
replay rejects a different table. Versions 1–3 retain their prior construction;
missing legacy versions still replay as 1. UI and headless End to side default to 4.

T-shape3 native runs passed both depths and independent replay: 8.488 s at depth 1
and 7.095 s at depth 2 from selected arrangement through Apply (single local runs,
no browser or Autoscaffold). Solved offsets do not yet make these fractional,
bundle-context joins lookup-only atomic models: native Full fitting and final
validation remain active. Evidence: `.development-artifacts/join-library-offsets/`.

Final verification for algorithm 4: 19 focused backend tests, 31 Join controller
tests, both depth browser workflows and 29 smoke checks pass. Both screenshots
were visually inspected. Browser totals were 18.770s/17.032s including rendered
completion and Apply, excluding review pauses. Temporary workspaces/processes
were removed; the saved T-shape3 part was not modified.

### Rebenchmark after solved offsets — December 5, 2026

T-shape3, algorithm 4, attachment bp 48, first acceptable arrangement, without
Autoscaffold: three sequential native solves per depth, each followed by an
independent feature replay outside the timed interval. First solves were
8.473 s / 7.442 s (depths 1 / 2); the two repeated-solve medians in the same
process were 5.169 s / 5.209 s. Cache state matters: replay also warms caches.
All six native results passed validation and independent replay.

Fresh browser workflows took 17.774 s / 16.740 s from arrangement selection
through visible Apply completion, excluding review pauses. Solution times were
11.698 s / 11.425 s; Apply took 6.076 s / 5.315 s. Both workflows passed,
including preview/applied coordinate equality and independent replay. Browser
and native timings are separate runs, not interchangeable stage measurements.

The next three targets by observed cost are:

1. Browser Apply completion: 5.3–6.1 s, despite response transfer ending within
   0.87–0.92 s of request start. Renderer task time was 5.6–6.1 s. Depth-2 CPU
   sampling predominantly reports native `(program)` work, with only 0.16 s
   reported script time; this does **not** identify a specific JavaScript
   function or prove that scene rebuilding alone explains the delay.
2. Native atomic geometry and validation: 4.001 s / 2.885 s on first solves;
   Full preview construction adds 0.967 s / 0.964 s. Four atomic-model builds
   occur across proposal, independent replay, validation and Full projection.
   Investigate reusable immutable geometry while preserving independent replay
   and final assembled-model checks.
3. Native construction plus recorded-candidate replay: 1.906 s / 1.964 s.
   The two proposal passes each build posed atomic geometry. Their nested costs
   must not be added again to the geometry-stage totals above.

The next separate cost is exact fitted-geometry lookup: 1.382 s / 1.367 s,
still 0/16 matches. Worker-reported library loading and sparse endpoint building
account for about 0.4 s; the remaining worker/transport/import overhead needs
attention. Solved-offset selection itself totals only 0.218 s / 0.414 s, nested
inside construction. Reinforcement, including replay, is 0.404 s / 0.257 s.

Depth 1 has 16 directed short bridges (eight reciprocal pairs). Their first-run
closure costs 0.889 s, including 0.756 s of numerical minimization. A matching
pre-solved non-corner library could avoid some of that fitting (~9% of the native
first-run total), but must retain endpoint/context compatibility and final
validation. Repeated runs already spend only about 0.038 s there, with no actual
minimizer calls. Depth 2 has no short bridges and would not benefit. Prioritize
the larger costs before a broad non-corner sweep.

Reproducible wall/CPU instrumentation, raw logs and summaries are retained under
`.development-artifacts/join-current-profile/`. Opt-in browser Apply profiling
uses `NADOC_T_JOIN_PROFILE=1`; production behavior is unchanged.

### Native placement, checked reuse and Apply — December 5, 2026

Following the authorized canonical-seeding comparison, native fitting remains the
production placement. No candidate molecular coordinates or relaxed thresholds
were promoted. The canonical offset library remains part of construction.

The strict library audit's 76.4° bridge-angle deviation comes from 23 ordinary
interhelix crossover bridges in each depth, not from Corner seams. The native
`_interpolate_backbone_bridge` places O3′, P and O5′ at quarter points between
C3′ and C5′, yielding 180° angles for straight bridges. For example, depth 1's
`h_XY_6_0:32 → h_XY_6_1:32` has four equal 0.185074 nm segments and three 180°
angles. The seam-only maxima are 0.797765° (depth 1, 132 chains) and 0.000390°
(depth 2, 130 chains), with no seam failing the existing 20° angle envelope.
The whole-model audit remains failed; this diagnosis does not silently waive
ordinary bridge angles or alter their established placement. Detailed atom
identities and coordinates are in `join-three-priorities/angles-depth*.json`.

Join validation now retains the exact native model's compact Corner landmarks,
so Full preview does not build that model again. Posed nucleotide models and
physical references cannot populate the unposed projection cache. Only derived
landmarks are retained, not the large mutable atom model. Existing whole-model
clash, piercing and seam-bond checks still run before retention.

The bounded prepared-result cache also serves repeated identical preview
requests. Its token hashes the complete source and request; document, revision,
expiry, provider identity and the independent commit certificate must match.
Native construction/replay and validation are still required on a cache miss.
Cached JSON is decoded independently for each caller. Apply continues to record
the real native command and use exactly the checked geometry.

Browser tracing found repeated GPU pixel-readback waits. During Apply, desktop
scene drawing now holds the last completed frame until the mutation and editor
refresh finish; callbacks and controls continue, errors release the hold, and XR
frames are never deferred. This is a scoped rendering batch, not a lower-detail
representation or a changed molecular preview. Main.js receives only wiring,
with zero line-count growth for this change.

Fresh browser measurements (same timing harness, excluding review pauses):
depth 1 fell from 17.256 s to 13.833 s overall and from 5.584 s to 4.440 s for
the automated Apply interval; depth 2 completed in 12.565 s overall with a
3.988 s automated Apply interval. The new input timestamp shows that the latter
includes 2.432 s before Playwright delivers the click: actual click-to-completion
was 1.556 s. Do not describe the old automated interval as pure application CPU
time. Both depths passed preview/applied coordinate equality and independent
feature replay; their rendered preview and final T were inspected.

Evidence and reproducible scripts: `.development-artifacts/join-three-priorities/`.

Native selection-through-Apply (no browser or Autoscaffold): first solves are
5.856 s / 5.046 s for depths 1 / 2, versus 8.473 s / 7.442 s before these changes.
Later fresh solves in the same process are 3.692 s / 3.727 s; repeated identical
checked preview requests are 0.029–0.156 s and return identical JSON geometry.
Atom builds per fresh solve dropped from four to three; the first Full projection
stage dropped from about 0.96 s to 0.07–0.08 s. All four benchmark results passed
independent feature replay outside the timed interval. An initial benchmark
assertion compared Python tuples against decoded JSON lists; the retained retry
compares their exact JSON contract rather than requiring identical containers.

Validation: 17 focused backend tests, 42 frontend tests and both post-change
browser depth workflows pass. No production molecular placement changed, no
source T-shape3 file was written, and temporary browser/native workspaces and
owned browser processes were removed. Focused Python lint and changed-file
whitespace checks pass. Broader regression suites were not run for this scope.

### Oblique-angle capability panel — December 5, 2026

User requested oblique beam intersections, not axial quarter-turns. Tested 60
native cases from the unchanged T-shape3 pre-Join feature prefix: angles
60°, 75°, 90°, 105°, 120°; attachment offsets −16, −8, 0, +1, +8, +16 bp from
the UI center at bp 47; depths 1 and 2. This UI center is the integer station
chosen by the tool, not the geometric midpoint at 47.5 bp.

End to side always realigns the beam axes to 90°. Therefore its ordinary flow
was used for the 12 right-angle controls; the 48 oblique capability probes used
recorded native Move operations followed by the pose-preserving Corner-style T
Join route, algorithm 4. Stem rotations were about the selected end-face center;
measured angles agreed within 1e-6°. The angle is measured from the positive
crossbar axis to the stem axis pointing inward from its joining end. No molecular
placement or Join constraints were changed to obtain results.

All 48 oblique probes were rejected by the perpendicular/face-aligned guard,
before geometry construction/validation. Rejection wall times were 0.109–0.209 s
at 60°, 0.110–0.111 s at 75°, 0.109–0.111 s at 105°, and 0.109–0.110 s at 120°.
Clash and piercing counts for these cases are **not evaluated**, not zero.

| Offset from UI center (bp) | Attachment bp | Depth 1 time (s) | Depth 2 time (s) |
|---:|---:|---:|---:|
| −16 | 31 | 6.332 | 5.154 |
| −8 | 39 | 5.466 | 5.610 |
| 0 | 47 | 5.891 | 5.848 — rejected |
| +1 | 48 | 5.390 | 5.066 |
| +8 | 55 | 5.798 | 5.569 |
| +16 | 63 | 5.636 | 5.399 |

The eleven accepted controls all had zero Join clashes, zero other contacts and
zero ring piercings under the existing native checks (0.08 nm contact threshold).
Maximum seam covalent bond lengths ranged from 0.160005 to 0.181377 nm, below
the existing 0.2 nm limit. All accepted controls succeeded at short-offset zero.
Depth 2 at bp 47 failed all nine short-offset attempts with
`No canonical corner offsets fit the local Join intersection and retained material.`
Its clash/piercing checks were not reached. No unexpected exceptions occurred.

Timings are single sequential headless runs, including arrangement search,
preview and Apply when accepted; unsupported cases measure rejection only.
Model/fit/projection/prepared caches were cleared per case; imported code and
compiled numerical kernels could remain warm. Source posing and independent
replay are outside timing. No Autoscaffold, browser or simulation was included;
the separate whole-model chemical-angle audit was not rerun. All 60 native
histories independently replayed. No authored test designs were published, the
original T-shape3 file is unchanged, and the temporary workspace was removed.

Full per-case times, all attempted short offsets, native feature logs and errors:
`.development-artifacts/join-oblique-panel/results.json` and `results.csv`.
The manifest, pinned source copy, runner and cleanup receipt are in that folder.

### Failure diagnosis and complete position sweep — December 5, 2026

Construction rejection now carries a machine-readable stage and reason. An
unsupported intersection angle is explicitly an implementation limit, not proof
of geometric impossibility. Exhausted canonical offsets identify the helix pair,
continuous intersections, retained spans, table digest and first failing gate
for every candidate group, with representative offsets/counts. Atomistic checks
that were not reached are reported as unevaluated.

Preview no longer retries short-link offsets when the angle or canonical corner
selection failed independently of those offsets. Full-depth proposals with no
short bridges also stop after their first geometry verdict. On six reproduced
T-shape3 depth-2 geometry failures this removes eight identical rebuilds, reducing
35–37 s rejections to 5.0–6.0 s. When a later attempt fails during construction,
the report retains the short offset and candidate associated with the actual
geometry check, instead of attaching an earlier verdict to the last attempted
offset. These changes do not alter successful placement or detector thresholds.

At bp 47, depth 2, the first failed pair is `h_XY_0_2` / `h_XY_9_1`.
Of 78 offset/count/layout groups, 52 fail stem-plane support and 26 fail native
connector contour. The signed rigid-atom/VDW plane excess is only 0.002664 nm
for one candidate, whose nearest retained atoms on the two helices are actually
0.614447 nm apart. A second equivalent pair is `h_XY_0_0` / `h_XY_9_3`.
This establishes that plane excess alone is not an actual pair-contact verdict;
it does not establish full assembled clearance or seam validity.

The session-authorized A/B probes compare the existing plane admission with
the unchanged 0.08 nm rigid-contact threshold. They preserve every posed atom,
strand and bond and emit numerical retained-interval/insert-count proposals.
No proposed cuts or connections are applied and no candidate molecular geometry
is promoted. A passing construction probe is not a solved Join: fitted connector
atoms, short-link closure, routing and whole-join piercing remain separate gates.

Oblique probing corrects three 90° assumptions in isolation: layer coordinates
use each beam's transverse frame, pair centers use actual line intersections,
and bisector normals are normalized for the actual angle. At 60° the old layer
projection reads a 2.25 nm spacing as 1.948557 nm; at 75° it reads 2.173333 nm,
both outside its 0.05 nm tolerance. Simply removing the perpendicular guard
would therefore remain incorrect. The canonical archive contains the needed
60°/120° and 75°/105° shards, but the installed Join construction package contains
only the square 90° shard. Native End to side placement also forces 90°.

Evidence, scoped authorization and reproducible runners are retained under
`.development-artifacts/join-all-positions/`. The current-method sweep covers
all integer attachment positions 0–95, angles 60°, 75°, 90°, 105°, 120°, and
depths 1–2 (960 cases), using the same faces and no axial roll. This finite map
does not claim coverage of every continuous angle or sub-bp position.

All 960 cases completed and their resulting native histories independently
replayed. There are 104 accepted Joins, 68 protected-end rejections, five
canonical-offset gaps, 15 final geometry failures and 768 unsupported oblique
cases. No unexpected exceptions remain in the completed matrix. All 104
accepted Joins have zero reported Join clashes, other contacts and ring piercings;
their maximum seam bond is at most 0.190439 nm.

| Current method outcome | Positions / count | Wall time (s) |
|---|---|---:|
| 90°, depth 1, accepted | bp 17–43 and 45–78; 61 cases | 5.460–30.256; median 10.731 |
| 90°, depth 2, accepted | 43 positions; see CSV | 5.176–5.897; median 5.567 |
| Protected crossbar ends, either depth | bp 0–16 and 79–95; 68 cases | 0.256–0.516 |
| Canonical candidates exhausted, depth 2 | bp 25, 36, 47, 57, 68 | 0.622–0.758 |
| Final geometry failure, depth 1 | bp 44; all nine short offsets rejected | 44.218 |
| Final geometry failure, depth 2 | bp 19, 20, 24, 29, 30, 33, 40, 51, 52, 56, 61, 62, 65, 72 | 5.039–6.045 |
| Unsupported 60°/75°/105°/120° | every bp 0–95 at both depths; 768 cases | 0.014–0.134 |

Forty-one successful depth-1 cases require short-offset retries. The CSV contains
the actual measured offset, clash/piercing counts or blank unevaluated fields,
exact reason, preview/Apply timing and implementation revision for every case.
Detailed failed attempts remain in `results.json`. The full map is rendered in
`coverage.png` / `coverage.pdf`; the machine-readable report is `coverage.csv`.

Timing retains the prior headless scope: arrangement selection through checked
preview and Apply when accepted, with model/fit/projection/prepared caches cleared
per case. Native posing and independent replay are outside the interval; compiled
runtime may be warm. The sweep was checkpointed to remove full-depth duplicate
retries: 65 unaffected measured cases were retained, and affected geometry
failures were rerun. The interruption surfaced through Numba as one caught
SystemError; that trial was retained as interrupted evidence and rerun, not
classified as a molecular failure. Both owned scratch roots were removed and
the source file remains byte-identical. No Autoscaffold, simulation, browser
timing or repeated whole-model chemical-angle audit is included.

The corrected A/B construction pilot independently regenerates exactly at all
56 cases: bp 46–49 at 90° and bp 31, 39, 47, 48, 55, 63 at each oblique angle,
both depths. All 48 oblique cases have canonical corner-count/offset candidates
and pass whole retained-rigid cross-beam contact and protected-end checks in the
isolated angle-aware planner. Seven of eight 90° controls pass the existing
plane admission; bp 47/depth 2 passes the contact fallback, with a minimum whole
retained-rigid cross-beam distance of 0.819492 nm. Every posed atom and all source
topology remain unchanged during these selection probes. No full-Join routing,
fitted connector or piercing success is inferred from them.

An initial oblique diagnostic selected supplementary angle shards backwards.
The library key is the turn from the incoming arm to the outgoing arm, rather
than the angle to the inward stem direction. That trial is retained and marked
superseded in `probe-v1-supplement-error/`; the corrected selector derives the
turn from the same oriented vectors whose sum defines the bisector. All 56
corrected numerical proposals reproduced exactly, and their native Move/Rotate
histories separately replayed. The actual native atoms and limiting plane atom
for bp 47 are shown in `bp47-clearance.png`; it compares admission criteria on
unchanged coordinates, not two completed Join structures.

The next geometry experiment must carry these admitted recipes through a
truthful native authoring path, connector fitting, routing and whole-Join
validation. Test the bp-47 fallback first, then the 48 oblique pilot cases and
the complete phase/position matrix. A production oblique method also needs
angle-preserving placement, matching preview and recorded/replayable angle and
library selection. The current 768 native oblique rejections remain explicitly
unsupported implementation results, not physical impossibility verdicts.

All 15 final native geometry failures were separately rebuilt through their
actual recorded Join command. Their clash and piercing counts reproduced, and
the failed candidates' complete native feature logs independently replayed.
The 45 piercings comprise 33 interactions with the corner's own endpoint,
eight with another retained base on the same arm, and four with a neighboring
helix. All involve corner inserts; none involve reinforcement crossovers.
The ten measured clashes comprise nine own-endpoint interactions and one
same-arm-neighbor interaction. Exact atom/bond/ring identities and native
connection mappings are in `defect-audit.json` and `defect-summary.json`.

This distinguishes the remaining placement failures from routing and from the
five pre-construction offset gaps. A targeted, fixed-topology A/B fallback for
these 15 failures should compare native closure against canonical seeding or
piercing-aware repair, keeping endpoints and all outside atoms fixed and requiring
full-design checks. It is proposed in `next-tests.json`, not implemented or
promoted by this diagnostic sweep. Sixteen focused backend tests pass; final
source, implementation-hash and scratch-cleanup checks are in `validation.json`.


## Oblique solve and Apply panel — December 5, 2026

New End to side requests use algorithm 5. **Beam angle** offers 60°, 75°, 90°,
105° and 120° in the desktop panel, with the same setting available through
`EndToSide.set_intersection_angle(degrees)`. The angle is between the crossbar's
positive helix axis and the stem axis pointing away from its selected joining
end. The 90° value retains the familiar T orientation. Both selected end caps
and all existing quarter-turn controls use the same rigid-frame calculation.
Intermediate, noncoplanar and honeycomb cases remain outside this implementation.

The constructor uses each beam's transverse frame, actual line intersections,
and normalized angle bisectors. The opposite arms use supplementary canonical
turn angles. The portable `join-offsets-v2` package contains 10,240 source cases
across five angle shards, with digest-bound offsets, insert counts and endpoint
anchors. These are construction recipes; final connector atoms still come from
the existing native fitter. Molecular phase constants and validation thresholds
are unchanged.

Search first tries ranked canonical constructions, changing only corners that
participate in detected conflicts. When those cut alternatives are exhausted
and every remaining fault identifies a corner seam, it tries longer inserts on
only those directed seams before moving successful short connections. A failed
length branch restores its original cuts, counts and station; mixed or
unattributed faults retain the broader short-link station search. If these
fail, it returns to the best evaluated canonical construction and increases only
failed directed connections' insert counts within `max_bridge_nt`. If every
library count fails the contour screen, it can use native minimum counts at the
same admissible canonical cuts. These changes are ordinary recorded Join
parameters (`corner_candidate_indices`, `seam_insert_counts` and the short-link
station), not unrecorded geometry overrides. There is a 64-attempt bound.

Ordinary reinforcement crossovers are considered in distance order. Version 5
allows a second square-lattice repeat (64 bp maximum distance) if the first
32 bp cannot connect the structure. This resolves 120°/depth 2 at bp 16 and 17:
the nearest otherwise admissible crossover is 33 bp away. Already connected
constructions stop before examining farther sites. Existing crossover placement,
three-bp corner clearance and the whole-model validation gates remain mandatory.

The immediate preview uses the angle-correct translucent extrusion cylinders.
After routing and atom checks, it displays the actual solved native model.
Apply reuses that checked model and records the same construction choices.
A source, revision or setting change invalidates the checked result.

```python
from backend.api.headless_join import EndToSide

join = (EndToSide()
        .select_side_cluster(crossbar_id).select_side('row-')
        .select_end_cluster(stem_id).select_end('end')
        .set_corner_depth(2).set_attachment_bp(48)
        .set_intersection_angle(75))
report = join.preview()
if report['valid']:
    result = join.apply()
```

The completed T-shape3 grid covers every integer attachment bp 0–95 at all five
angles and depths 1 and 2, using Crossbar `row-`, Stem `end`, and zero axial roll.
**628 cases solve and Apply; 332 are rejected before atom fitting.** Every accepted
case has zero Join clashes, other contacts and ring piercings. The largest seam
bond is 0.197882 nm, below the existing 0.2 nm limit. Each retained crossbar arm
and the stem's nonjoining end keep four complete bp on every helix. The 20 prior
90° geometry/construction failures are resolved.

| Beam angle | Solved bp, either depth | Depth 1 median / range (s) | Depth 2 median / range (s) |
|---|---|---:|---:|
| 60° | 19–79 | 16.159 / 5.794–61.789 | 10.742 / 5.557–35.238 |
| 75° | 17–80 | 11.629 / 5.649–39.567 | 11.010 / 5.934–27.001 |
| 90° | 16–79 | 12.141 / 5.948–40.389 | 7.019 / 5.860–16.213 |
| 105° | 15–78 | 12.371 / 5.964–62.570 | 6.776 / 5.866–12.455 |
| 120° | 16–76 | 7.792 / 5.837–54.674 | 7.267 / 5.690–36.825 |

The 332 rejected cases comprise 228 whose corner plane lies outside occupied
material and 104 with no canonical cut that fits the material while preserving
four outer bp. These are specific limits of this finite native construction,
not proofs against other beam lengths or construction methods. The per-position
CSV includes the measured intersection, helix display label and occupied interval,
or the exact canonical rejection gate. There are no remaining routing or geometry
rejections in this panel.

Times cover checked native preview search plus Apply, with model/fit/projection/
prepared caches cleared per case. Independent history replay is separate. Most
measurements used four, then six concurrent processes, each with one numerical
thread; the final two routing cases used one process. Worker count is recorded
per case. These mixed-concurrency measurements are not single-user latency claims.
Across accepted cases the median is 10.814 s; cached headless Apply alone is
0.023–0.523 s (median 0.059 s).

Real browser flows at 60°/depth 2 and 120°/depth 1 exercised mouse cluster/face
selection, the angle control, immediate miter display, solved Full preview, Apply
and reopened history replay. The immediate ghost updates took 4.7/5.2 ms; solved
preview took 15.528/10.422 s; the actual Apply click through visible completion
took 1.688/1.549 s. Temporary parts, hidden revisions, bridge files, caches and
owned server roots were removed. This is representative UI coverage, not a
browser timing run for all 960 cases.

Evidence is local under `.development-artifacts/join-oblique-solve/`: immutable
source and implementation archives, complete native feature logs, each attempted
request, final measured results, rejection diagnostics, saved-state replay proofs,
browser screenshots and cleanup records. The source T-shape3 file is unchanged.
No new part or assembly candidate is delivered by this benchmark.

This acceptance screen does not certify simulation readiness or resolve the
previously identified ordinary-crossover chemical-angle audit. It also does not
claim every continuous beam angle, sub-bp attachment, roll or face combination.


Post-Join Autoscaffold is separately qualified in representative integration
cases, not across the full960-row Join panel. An additional105°/bp15/depth1 test
exposed a seamed-router defect: a candidate end turn at bp98 or101 became an
unpaired interior crossover when the same helix extended to bp103. New native
Autoscaffold commands record routing version7 and constrain an end turn and any
farther occupied site to be mutually exclusive. Versions0–6 retain their replay
behavior. Both seamed and seamless modes now produce one scaffold through all32
helices in that case, preserve every Join connection and independently replay.
The reciprocal-pair and per-track seam checks remain unchanged (ISSUE-331).


Final validation:62 focused backend cases and46 frontend tests pass, plus29
app smoke checks. All628 accepted saved native post-states independently replay
with the final Join implementation. All332 rejection measurements regenerate
exactly. A third actual UI flow at105°/bp15/depth1 passes selection, Full preview,
Apply, default seamed Autoscaffold and replay: one scaffold covers all32 helices.
That edge-case preview takes78.389s, the ghost updates in5.8ms, and the actual
Apply click through visible completion takes1.341s. The initial UI test's60s
assertion wait was replaced with waiting for the actual solver response within
the existing180s whole-test limit; no test timing limit was raised. A test-only
strand-type assertion was also corrected. Final screenshots were inspected and
all owned test roots/parts/project histories/bridge files were removed.

Changed files pass lint and whitespace checks. Whole-repository lint reports six
errors outside this task's changed files. Smoke logs reproduce the already-open
ISSUE-311 SQLite display-cache contention, with successful native fallback and
all smoke gates passing. Composition-root main.js line delta for this task:0.
The concise audit is `.development-artifacts/join-oblique-solve/validation.json`.

## Sharp miter colors and first construction optimization — 2026-12-05

Provisional End to side cylinders use cluster roles: blue (`#58a6ff`) for the fixed side and red (`#ef5350`) for the moving end. Each arm has a solid material, meeting on the shared miter ring; no vertex-color interpolation. The same translucent Extrude preview style and ordinary scaffold arrows remain. Solved Full geometry and saved appearance are unchanged.

Each preview request now retains one exact uncut native atom model and canonical corner rankings for identical cutting inputs. The complete source JSON and unrounded planner coordinates bind reuse. Candidate choices, routing, native replay, molecular fitting and whole-design validation still execute. Receipts are detached; cancellation/exception exit releases the cache. The model retention allowance is 256 MiB and rankings are capped at 128 corners.

Paired serial native solve + Apply measurements on the actual T-shape3 recipe follow, using the existing shared working-tree Corner runtime (including its local fused-objective optimization). Those unrelated Corner edits are not included in the Join commits. Numerical fit, projection and prepared-result caches were cleared before each case. These are headless timings, excluding browser rendering; the first case includes numerical-runtime initialization. No before/after suites overlapped.

| Beam angle | Attachment bp | Depth | Before (s) | After (s) | Reduction | Attempts |
|---|---:|---:|---:|---:|---:|---:|
| 60° | 48 | 1 | 10.696 | 8.707 | 18.6% | 2 |
| 60° | 48 | 2 | 9.753 | 7.417 | 24.0% | 2 |
| 75° | 48 | 1 | 5.952 | 5.387 | 9.5% | 1 |
| 75° | 48 | 2 | 5.809 | 4.604 | 20.7% | 1 |
| 90° | 48 | 1 | 6.058 | 5.263 | 13.1% | 1 |
| 90° | 48 | 2 | 5.420 | 4.666 | 13.9% | 1 |
| 105° | 48 | 1 | 10.667 | 8.743 | 18.0% | 2 |
| 105° | 48 | 2 | 5.993 | 4.793 | 20.0% | 1 |
| 120° | 48 | 1 | 6.648 | 5.903 | 11.2% | 1 |
| 120° | 48 | 2 | 5.529 | 4.576 | 17.2% | 1 |
| 105° | 15 | 1 | 61.379 | 44.656 | 27.2% | 13 |
| 120° | 16 | 2 | 37.911 | 23.878 | 37.0% | 8 |

The two-second goal is **not met**. The first pass reduces these samples by 9–37% (median 18.3%). All 34 attempted models retain bit-identical ordered coordinates and bonds, identical cuts/requests/verdicts, and the same final native parameters. All 12 saved applied states independently replay. This rerun samples five angles, both depths and two difficult edges; it does not replace the earlier 960-case coverage with a new exhaustive timing sweep.

The remaining main cost is native atom construction and seam fitting. At 90°/bp48/depth2, geometry validation consumes 2.85 of 4.67 seconds; at 105°/bp15/depth1, it consumes 34.32 of 44.66 seconds. Routing, native replay and full checks remain in place. Next work should separate initial insert construction, two-pass seam fitting and environment-query costs before choosing another exact optimization.

Portable timing summary: `docs/performance/raw/join-first-optimization-2026-12-05.json`. Local reproducible inputs, native histories, per-attempt hashes, profiler data and UI evidence: `.development-artifacts/join-optimization/`. `main.js` line delta: 0.


## Canonical-guided corner count search — 2026-12-05

Once the ranked canonical cut alternatives are exhausted, a failure confined to
identified corner seams now tries longer inserts at those seams before moving
already successful short connections. The existing canonical offsets/counts
remain the seed. Only failing directed seams change, within the existing user
length bound. A rejected or exhausted branch, or a new non-corner/unattributed
fault, restores the prior cuts, counts and station and resumes the broader
search. Failed speculative branches cannot replace its terminal fallback seed.
The overall 64-attempt limit remains explicit; exhaustion is not proof of
geometric impossibility. Actual accepted parameters remain native algorithm-5
Join history, so no new replay algorithm or molecular placement override is needed.

Measured benefit is concentrated in **105° / bp15 / depth1**:
**44.66 → 20.56 seconds**, or
**54.0% less time**, with **13 → 6 attempts**.
It reaches the same 3+6-nt directed corner solution and skips seven unrelated
short-station retries. This does not add a new presolved 6-nt atomic template;
native fitting and whole-model acceptance checks still run.

The serial paired panel covers all 24 historically over-30-second cases and ten
midpoint controls. Only 1 of 34 changes candidate count; the other
33 follow the same candidates. For the 24 slow cases, total measured
solve+Apply time falls 3.8%
(664.10 → 638.68s), while
the median changes 24.85 → 24.05s.
Control medians are 5.99 → 6.00s.
Small differences on unchanged searches are timing variation, not established
algorithmic speedups. The remaining slow cases mostly retry short connections
or additional canonical cuts. The two-second target is still unmet.

| Beam angle | Attachment bp | Depth | Before (s) | After (s) | Attempts before → after |
|---|---:|---:|---:|---:|---:|
| 60° | 22 | 1 | 43.63 | 42.90 | 13 → 13 |
| 60° | 29 | 1 | 25.35 | 25.35 | 7 → 7 |
| 60° | 31 | 1 | 22.78 | 22.77 | 6 → 6 |
| 60° | 43 | 1 | 23.97 | 23.83 | 6 → 6 |
| 60° | 48 | 1 | 8.65 | 8.41 | 2 → 2 |
| 60° | 48 | 2 | 8.35 | 8.27 | 2 → 2 |
| 60° | 54 | 1 | 25.49 | 25.49 | 8 → 8 |
| 60° | 55 | 1 | 20.88 | 20.85 | 6 → 6 |
| 60° | 55 | 2 | 21.25 | 21.22 | 7 → 7 |
| 60° | 56 | 1 | 19.91 | 19.90 | 6 → 6 |
| 60° | 61 | 1 | 21.65 | 21.70 | 6 → 6 |
| 60° | 62 | 1 | 26.33 | 26.17 | 7 → 7 |
| 60° | 63 | 1 | 26.46 | 26.44 | 7 → 7 |
| 60° | 74 | 1 | 21.69 | 21.79 | 6 → 6 |
| 60° | 75 | 1 | 23.82 | 23.80 | 6 → 6 |
| 75° | 35 | 1 | 22.57 | 22.75 | 6 → 6 |
| 75° | 48 | 1 | 5.99 | 5.94 | 1 → 1 |
| 75° | 48 | 2 | 5.84 | 5.93 | 1 → 1 |
| 75° | 67 | 1 | 26.27 | 26.16 | 7 → 7 |
| 90° | 22 | 1 | 27.22 | 27.25 | 7 → 7 |
| 90° | 34 | 1 | 23.55 | 23.52 | 6 → 6 |
| 90° | 48 | 1 | 5.92 | 5.99 | 1 → 1 |
| 90° | 48 | 2 | 5.61 | 5.81 | 1 → 1 |
| 105° | 15 | 1 | 44.66 | 20.56 | 13 → 6 |
| 105° | 35 | 1 | 43.19 | 43.40 | 12 → 12 |
| 105° | 45 | 1 | 30.81 | 30.71 | 8 → 8 |
| 105° | 48 | 1 | 9.65 | 9.81 | 2 → 2 |
| 105° | 48 | 2 | 6.00 | 6.00 | 1 → 1 |
| 105° | 78 | 1 | 40.72 | 40.63 | 11 → 11 |
| 120° | 16 | 2 | 24.35 | 24.27 | 8 → 8 |
| 120° | 31 | 1 | 34.40 | 34.10 | 9 → 9 |
| 120° | 48 | 1 | 6.16 | 6.25 | 1 → 1 |
| 120° | 48 | 2 | 5.71 | 5.87 | 1 → 1 |
| 120° | 53 | 1 | 23.15 | 23.15 | 6 → 6 |

All 68 native Apply runs pass clash/piercing checks and serialization/reload plus
independent feature-history replay. All 34 final native parameter sets and atom/
bond arrays are identical between methods; all 190 candidate
models evaluated by both methods are bit-identical. Other-contact counts are zero.
The 35 focused tests pass, including rollback/fallback ownership and four native
Apply/replay/Autoscaffold cases. The actual 105°/bp15/depth1 app flow passes with a
visible solved Full preview, Apply and a single scaffold across 32 helices.
That app run takes 27.980s to show its solved preview and 1.536s from Apply click
to completion; automation before the click is excluded from that second figure.
UI timings are distinct from the headless table above.

Measurements use the same shared working-tree Corner runtime as both sides of
the comparison, including pre-existing local fitter optimizations. Each case
clears numerical-fit, projection, dependency and prepared-result caches. A/B order
alternates by case. Each case/strategy uses a fresh subprocess, with native source
prefix replay before timing. One worker runs under the validation resource guard; suites
and browser checks do not overlap. This is a focused 34-case rerun, not a fresh
960-case sweep or a claim about clean-clone performance. The molecular fitter,
canonical package, phase constants and acceptance thresholds are unchanged.
No user design was edited or published. Browser scratch roots and temporary
screenshots were cleaned after inspection. Broader regression debt is unchanged.

Portable results: `docs/performance/raw/join-guided-search-2026-12-05.json`.
Source snapshot, immutable input, full native histories, per-attempt hashes,
commands and cleanup records: `.development-artifacts/join-guided-search/`.
`main.js` LOC delta: 0.

### Honeycomb half-layer depths — December 5, 2026

Honeycomb End to side counts **each plane of helix centers as 0.5 depth**.
Thus the partial staggered layer illustrated as B is 0.5; the complete layer A
is 1. Depths proceed 0.5, 1, 1.5, 2… . The standard 4×4 honeycomb fixture has
eight planes in this orientation: depths 0.5/1/1.5/2 create 4/8/12/16 duplex
corners respectively, preserving both side arms and the far end of the moving
beam. Unjoined helices connect to the shallowest continuous side helix at their
own width coordinate, rather than assuming all helices occupy one flat row.

The picker uses the native honeycomb supporting prism, with lateral face normals
at 30° intervals. The end roll control offers 0° through 330° in 30° steps.
The selected face and rotated cross-section determine the actual planes, paired
width positions and depth bound. Rotating the whole design by 30° preserves the
construction. A relative 30° roll changes the pairing and is not automatically
valid: unequal width positions and directed scaffold/staple mismatches are
reported before native fitting. The rule does not swap scaffold and staple roles,
reassign a retained outer helix, or introduce an out-of-plane corner to make a
rejected pairing appear valid. These are limits of the current coplanar opposed
corner construction, not proofs of physical impossibility for a general join.

The immutable `join-honeycomb-v1` package binds all 4,410 existing HC canonical
seeds (882 for each supported beam angle) to their source receipts and digests.
It supplies cut offsets, linker count seeds and ranking anchors. Accepted joins
still use native molecular fitting and unchanged clash/piercing/bond gates.
Reinforcement uses actual HC lattice crossover sites and the 21 bp period, with
a local search of up to two periods. Ordinary crossovers are not replaced by
forced ligations. Full preview, native Apply, undo and independent replay share
the accepted algorithm-6 parameters.

Headless actions use the same selection and request paths:

```python
from backend.api.headless_join import EndToSide
join = EndToSide()  # selects algorithm 6 from the active HC document
join.select_side_cluster(side_id).select_side('hc-0')
join.select_end_cluster(end_id).select_end('end')
join.set_attachment_bp(48).set_corner_depth(0.5).set_rotation_deg(180)
choices = join.arrangements()
join.select_arrangement(choices['arrangements'][0]['id'])
report = join.preview()
if report['valid']:
    join.apply()
```

Direct HTTP requests use `algorithm_version: 6`, the catalog's `side_face`,
`corner_depth` in 0.5 steps, and `rotation_deg` in 30° steps. An explicit
`rotation_deg` takes precedence over legacy `quarter_turns`; headless and UI
controls clear the other representation when changing it. `rotate(1)` retains
its historical 90° meaning. Square requests remain whole-depth/90° operations.

Native 4×4 midpoint checks at 90° passed solve, Apply and saved-model independent
replay at all four depths, with zero detected join clashes or ring piercings.
Standard F6 **Seamed** routing after depth 0.5 produces one scaffold covering all
32 helices and independently replays. The optional **Seamless** route is rejected
for this fixture by the existing route solver; no partial route is applied.
The orientation probes cover 12 side faces × 12 end rolls for both rectangular
4×4 and six-helix hexagonal cross-sections at depth 0.5. Only 2 and 18 combinations,
respectively, pass the current geometry/polarity prefilter; these counts are not
full molecular solves. None of the odd-30° relative configurations in those two
finite probes passes both width and directed-rail checks.

The nine native midpoint samples below all solved, applied and independently
replayed with **0 clashes / 0 ring piercings**. Timings include arrangement
checking, native preview and headless Apply; source construction and replay are
excluded. These are exploratory serial samples, not a paired optimization
comparison or browser latency measurement. The two-second target remains unmet.

| Beam angle | Depth | Whole-design rotation | Solve + Apply |
|---:|---:|---:|---:|
| 90° | 0.5 | 0° | 22.77 s |
| 90° | 1 | 0° | 11.74 s |
| 90° | 1.5 | 0° | 8.76 s |
| 90° | 2 | 0° | 4.78 s |
| 60° | 0.5 | 0° | 23.33 s |
| 75° | 1 | 0° | 8.80 s |
| 105° | 1.5 | 0° | 14.27 s |
| 120° | 2 | 0° | 5.74 s |
| 90° | 1 | 30° | 12.54 s |

[Portable sample results](performance/raw/join-honeycomb-2026-12-05.json) retain
geometry metrics, attempt counts, fixture construction, exact scope and evidence
hashes. The finite panel does not qualify every honeycomb angle/position/depth.
60 focused backend and 68 frontend tests passed. The actual app exercised magnetic
cluster selection, honeycomb hull faces, 0.5/1 depth previews, the depth-2 limit,
30° width rejection, Full solved representation, Apply and independent replay.
The final camera was framed from runtime geometry into the unoccluded viewport;
no construction or acceptance settings were changed for observation. Useful
miter/Full screenshots and failure-safe cleanup records remain under
`.development-artifacts/join-honeycomb/browser-90-d0.5-framed-v3/`.

The initial grouped backend run was interrupted by SIGTERM and was rerun in two
focused groups (17 and 43 tests), both passing. A visual rerun was interrupted by
a development-server reload after a tooltip edit; the final unchanged-source run
passed. All owned browser roots, workspace parts, revision stores and bridge
files were removed, including after the interrupted run.

The subsequent [46-case honeycomb screen](performance/join_honeycomb_panel.md)
adds oblique angles, off-center stations, alternate faces, relative rolls and
initial-placement controls. It found 25 accepted Apply/replays, 20 early
rejections and one retained-helix clash failure at 120°/bp32/depth0.5. Accepted
times span 2.70–36.16 s. The report distinguishes non-corner clearance, connector
retry cost and global-coordinate sensitivity, with per-case timings and exact
rejection reasons. No production solver changes were made for this screen.

The [beam-length control](performance/join_honeycomb_length.md) clarifies that
14 of those early rejections came from insufficient Crossbar length. With
222/127 bp beams and phase-preserving padding, 13 now solve/Apply/replay in
10.11–33.17 s; one reaches geometry validation and retains two non-corner clashes
(120°/former bp80→143/depth0.5, 72.23 s). The six width/directed-strand rejections
persist. Attachment offsets from the center are preserved; the former terminal
stations become interior stations. No solver or threshold changes were required
to remove the material rejections.
