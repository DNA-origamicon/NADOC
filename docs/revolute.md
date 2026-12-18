# Revolute

Tools → Revolute creates ring or partial-arc geometry. Step 1 uses the same
lattice picker, plane selection and camera workflow as Extrude. Step 2 contains
radius (nm) and degrees (360 by default). Previous retains the selections.
The read-only preview shows the realized radius after integral-rise rounding
and a contour-feasibility estimate. Assembly launch opens the source part editor.

## Separate authoring operations

Revolute does **not** route the scaffold or staples or apply loops/skips. Its
strand selector creates the same unconnected precursors as Extrude. The ordinary
workflow records independently undoable/replayable operations:

1. **Revolute** — cross-section, radius, angle and plane.
2. **Autoscaffold (seamed)** — existing matched-end scaffold routing. For a
   full 360° Revolute, validate a shared lattice-periodic cap span. An independent
   ring can adjust its curvature. A joined ring retains its fitted radius. No staples or loop/skips are added.
3. **Full Autostaple** — unchanged interior staple routing and sequence behavior.
   For full rings, the standard Yes/No popup asks whether to add staples joining
   the Revolute seam. No runs only Autostaple; dismissing the popup cancels.
4. **Route for Polymerization** — unchanged creation of complementary connector
   staples and dedicated periodic seams. This is a separate existing operation,
   not hidden inside either Revolute or Autoscaffold. Choosing Yes above runs
   this as its own feature row with `revolute_only: true`, restricting connectors
   to full-Revolute helices. The standalone menu command remains available;
   partial arcs remain open unless the user explicitly requests polymerization.
5. **Add Loops/Skips** — unchanged realization of the recorded Bend, including
   the existing square-lattice correction and crossover/end-site protection.
6. **Assign Scaffold Sequence / Assign Staple Sequences** — existing sequencing
   operations after nucleotide counts change. Full Autostaple assigns sequences
   before loops/skips; those sequences must subsequently be refreshed.

Periodic seams remain part-owned strands; repetition belongs to assemblies.
They are never converted into strand extensions.

## Full-ring scaffold spans

Seamed Autoscaffold already tries matched ends before its ordinary fallback.
Full Revolute checks require each scoped helix's scaffold span (including the
closing step) to be the same multiple of 21 bp for HC or 32 bp for SQ. If that
cannot be achieved, routing fails atomically instead of claiming circular closure.
Seamless Autoscaffold remains unavailable for full rings. Partial arcs retain
their usual routing behavior.

### Joined rings

Use **Seamed** for a complete ring attached through Join or Brace. Choose an
integral lattice repeat when building the ring. For example, 928 bp is 29
square-lattice repeats at a radius of 49.33 nm. The scaffold continues on each
rim helix across the cut from its 3′ end to the 5′ start of the next domain,
in the same direction. These steps belong to the part's scaffold. They create
neither forced ligations nor polymerization staples. The operation leaves the
fitted Bend, Join and Brace geometry in place. If the fitted turn is incompatible
with the lattice repeat, routing stops without moving the attachments.

Seamed commands on parts containing a full ring and other helices record
`connection_routing: 5`. Routing follows the occupied backbone intervals,
matches free ends and combines closed paths through reciprocal seams.
The expanded path must cover the input material and preserve the authored
connections. The solver may use multiple seam pairs on a track. An unattached
cluster routes separately. Earlier versions keep their original routing policy.

### Independent rings

Autoscaffold records `revolute_periodic: 1` along with its native inputs. Its
updated Bend has curvature `360 / repeat_span_bp`, with a window covering the
routed caps. The original Revolute row still records the requested geometry;
undoing Autoscaffold restores that geometry. Before mutation, a read-only run
calculates the exact radius adjustment. The standard Cancel/Proceed popup shows
both radii in nm. Cancel makes no change; Proceed repeats the same routing seed
against the confirmed design revision. A changed revision requires a new preview.
No confirmation is needed when the radius is already compatible. Both the 3D
and cadnano editors share this workflow. Routing does not shorten the original staple precursors
to search for a closer radius: staple changes belong to their own operation.

No strand polarity, crossover algorithm, molecular-placement kernel or locked
helical-phase constant changes. Old scaffold histories without the version flag
retain their original deformation behavior. The former combined
`existing-periodic-v1` Revolute builder is retained solely for replay of histories
already recorded during development; new creation/preview requests using it are
rejected with instructions to run separate operations. Existing documents are
not rewritten or given fabricated history rows.

## Geometry and verification

Radius is the cross-section centerline radius. Partial arcs include both endpoints;
a full revolution reserves one base step between the final and first sites.
A geometric ring alone does not certify molecular closure or folding.

`backend/core/revolute_routing.py` retains read-only contour, seam-frame,
crossover-gap and shared bond-review diagnostics. Endpoint frames advance by one
straight rise step, so a small tangent residual is expected for a curved seam;
axial phase is measured separately after tangent transport. Square contour
residuals include the existing periodic twist compensation. Bond-review triggers
remain review requirements, not automatic rejection.

Focused coverage: `tests/test_revolute.py`, `tests/test_revolute_routing.py`,
`frontend/src/ui/revolute_panel.test.js`,
`frontend/src/ui/autoscaffold_picker.test.js`, and
`frontend/e2e/revolute.spec.js`. Contracts include separate history rows,
scaffold-only effects, HC/SQ in all planes, partial arcs, undo/redo, history seek,
independent replay and guarded save/reopen audit. Useful browser evidence is
local under `.development-artifacts/revolute-*.png`.


## Editing after routing

Use the pencil on the Revolute feature row, even when later scaffold, staple,
loop/skip and sequence operations exist. Editing opens the ordinary Revolute popup at step 2 with the saved radius and
degrees in its live preview. Previous returns to the same lattice cross-section
picker, retaining the saved selection, plane and strand choice. The picker and
preview use an isolated pre-feature context; opening, adjusting and cancelling
do not seek or mutate the current routed design. Save replaces the
original inputs and replays subsequent native operations in order; it retains
separate feature identities and supports Undo/Redo. Cancel changes nothing.
The edit is pinned to the selected part, feature and revision. Routed designs
use the existing bounded CAD capture profile shared with Bend/Twist/Sweep,
rather than the legacy small-audit capture allowance. Invalid parameters
or incompatible downstream operations reject the complete edit without publishing
partial results. In particular, changing a full ring to an open arc cannot replay
its full-ring-only seam operation; remove that operation first if an open arc is
intended. Recorded sequence assignments run again against rebuilt strands.

Editing does not certify molecular geometry: the existing bond-review publication
gate still applies (see ISSUE-306). Legacy combined-routing Revolutes do not expose
this editor. The native Revolute creation limits also apply to edited inputs.

## Expanded View

The Expanded View toggle spreads Revolute centerlines radially about their shared
revolution center. Each feature uses its own center; partial arcs use the circle
center rather than the arc's centroid. Rotated circles are supported. Spacing
between stacked circular layers also expands, while bead, atom and helix tube
thickness stay unchanged. Straight helices retain ordinary lateral expansion.

This is a reversible display operation. It does not change radius parameters,
molecular coordinates, routing, sequence or the feature log. Revolutes whose
axes no longer form concentric circles after subsequent deformations fall back
to ordinary expansion. Focused coverage lives in
`frontend/src/scene/revolute_expansion.test.js`; the browser regression in
`frontend/e2e/revolute.spec.js` checks a routed ring and restoration on collapse.
