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
