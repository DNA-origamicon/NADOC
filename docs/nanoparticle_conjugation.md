# Gold nanoparticles and thiol conjugation

NADOC currently supports spherical gold nanoparticles (AuNPs). Gold nanorods and
quantum dots appear in the Nanoparticle menu as future entry points but are not
yet authoring tools.

## Authoring and persistence

Choose **Tools → Nanoparticle → Gold nanosphere**, enter a diameter in nanometres,
and place the particle in the 3D workspace. A gold nanosphere:

- is saved in the `.nadoc` design and survives save/open and browser reload;
- remains selected until empty space is clicked or Escape is pressed;
- uses the protein-style move/rotate gizmo and remains selected while orbiting;
- has a metallic gold Photo Mode material; and
- has right-click actions for attachment to overhangs, diameter editing,
  conjugation, and deletion.

Create, resize/move, and delete are snapshot-bearing Feature Log operations and
can therefore be edited, reverted, or deleted through the normal history tools.

## Full coverage through 100 nm

The recorded gold workflow supports the manager's 100% coverage estimate through
100 nm diameter: up to 3,142 strands for direct thiol. The public 10,000-strand
manual-count cap is shared by corona creation and attachment. Attachment retains
a separate 2,000,000-base whole-design resource guard and its existing four-anchor
solver scope; coverage does not imply that all surface strands are attached.

Large-corona previews show 128 labelled representative strands. The count applied
to the design is exact. Attachment runs as a cancellable background job and can
take tens of seconds at full coverage. Corona creation and attachment are still
separate feature operations; a fitting failure leaves the created corona present.

## Thiolated ssDNA handles

Open **Conjugate Manager** from the particle context menu. The manager can be
orbited independently and previews the Full representation's helical ssDNA
geometry. It supports direct thiol, alkyl-thiol, PEG-thiol, and PEG-thiol
backfill schemes. The coverage control provides low-copy 1, 2, and 3 handle
targets plus percentage-density targets derived from the selected scheme and
particle diameter. A value above the estimated maximum may also be entered
manually.

For an overhang without a sequence, select its row and click **Generate**.
The generator uses the overhang's actual nucleotide length and keeps it selected.
Choose **Create ssDNA handle**, set the desired count (including one), then
**Apply**. Apply assigns the reverse complement to the overhang, creates the
corona and attaches its first handle through the normal recorded commands.
These are separate undoable operations. Attachment failures keep the manager
open with an error. Typing a sequence or deselecting the row instead creates a
standalone handle without an overhang connection.

Creating the corona makes every previewed handle a first-class NADOC strand.
Handles on one particle share a color and group, and receive stable names such as
`NP-1:S1`. Unbound handles rigidly follow particle translation, rotation, and
diameter changes.

The gold core intentionally has no atomistic gold lattice. Full representation
shows the surface connector. Atomistic export supplies the sulfur and
scheme-dependent spacer atoms and bonds that mediate attachment to the standard
DNA backbone. The supplied NAMD topology/parameter additions describe those
attachment residues; users should still validate force-field compatibility and
simulation conditions for their intended gold-interface model.

## Connecting handles to origami overhangs

Right-click an uncoated gold nanoparticle and choose **Attach to overhang**.
The next overhang selection reuses a free complementary thiol handle, selects
an antiparallel connection variant, fits the particle/duplex poses, and commits
one undoable attachment feature. Escape cancels picking; prior selection filters
are restored after picking or cancellation. Create a compatible handle in
Conjugate Manager first if none exists. Existing applied attachments remain
constraints. Infeasible or occupied targets do not change the design.

The shared command is `POST /api/design/nanoparticles/{id}/attach-overhang`.
It requires `overhang_id`, `expected_design_id`, and `expected_revision`; optional
`strand_id` selects a specific handle and `fixed_center` locks particle translation.
Generate Design creates and sequences overhangs before calling this command's
shared builder with fixed centers. The Conjugate Manager's selected-overhang Apply
also uses this builder after creating the requested corona.

Automatic attachment and nanoparticle relaxation preserve the actual covalent
overhang-root bond. The rigid fit pivots about its stationary atom and solves the
axial roll to preserve both native viewer and export linker geometries. A fit that
cannot reach the graft while preserving the root is refused without changing the
design. Manual rigid transforms retain their existing molecular geometry semantics.

Select a nanoparticle and use Move/Rotate to move its free conjugate strands with
it. With applied overhang attachments (up to four), the same coupled tether solver
used by cluster Move/Rotate treats each overhang/handle duplex as a rigid follower.
Flexibility is at the host-root and nanoparticle conjugation connections; host DNA
stays fixed. Numeric inputs and dragging use the same constrained preview. Apply
records the NP and all follower transforms in one feature; Reset and Cancel restore
the exact starting poses. The collision checkbox retains tether constraints when
off; when on it uses the existing duplex-contact checks, not gold-core or atomistic
sterics. These manual moves do not replace automatic root-preserving fitting.

Clearance is advisory. The fit prefers greater separation among root-preserving
poses, and reports DNA/protein/gold overlaps for the user to resolve before
simulation. DNA/protein checks use the existing 0.5 nm landmark separation; only
the overhang's own host strand receives the 2 nm root-contact exemption. Hidden
objects remain included in diagnostics. No collision threshold or atom template
is changed. Coated particles retain their separate attachment chemistry.

Open the right-sidebar **Overhang Connections** card and choose
**Nanoparticle ↔ Overhang**. Select a nanoparticle ssDNA handle and a target
overhang, then choose one of the two direct connection icons. The compact picker
renders above the sidebar tabs; a warning marks any forbidden geometry.

The handle's **root** is the terminus carrying the thiol. Its **free end** is the
opposite terminus. NADOC permits a connection only when the selected attachment
ends produce antiparallel, reverse-complementary DNA. For example, a root-to-root
connection between two 5′ roots is forbidden. This rule is enforced in both the
UI and backend, so an automation client cannot create or apply invalid topology.

**Connect** (or **Add version**) records a candidate. **Apply** materializes the
selected version as one measurable duplex, and **Relax** solves all applied
anchors collectively. Multiple versions can coexist and be applied or unapplied;
only the active compatible materialization is present in the design. During
movement and relaxation, each handle–overhang duplex acts as a rigid linker,
while the overhang crossover and handle-to-particle attachment behave as joints.
The solver closes the graft joints and reorients duplexes while preserving the
native covalent root lengths. It reports remaining overlaps for the user to
resolve. Attached duplexes and unattached particle handles follow the solved pose.

## Automation and regression testing

Backend routes are rooted at `/api/design/nanoparticles`. They cover sphere CRUD,
coverage estimation, conjugation CRUD/validation, connection-version CRUD, and
collective relaxation. Browser automation should use the stable facade at
`window.__nadocTest.nanoparticles`; conjugation and connection helpers are under
`window.__nadocTest.nanoparticles.conjugation`.

The main regression ground is `workspace/NP_test.nadoc`. A Playwright test must
copy it to `workspace/playwright_tests/` using an `__e2e__` prefix and must never
modify the original. Every test that can persist data must identify a
failure-safe cleanup mechanism before execution. Spec teardown, global teardown,
and the cleanup reporter remove disposable designs, screenshots, traces, reports,
and `.last-run.json`; the relevant paths must be queried after every run to prove
that no generated artifact remains.

Focused coverage lives in:

- `tests/test_nanoparticles.py` and `tests/test_nanoparticle_kinematics.py`;
- `frontend/src/ui/overhang_connections_panel.nanoparticle.test.js`;
- `frontend/src/ui/nanoparticle_conjugate_logic.test.js`; and
- `frontend/e2e/nanoparticle*.spec.js`.

### Automatic attachment placement

Attach to Overhang and applying a saved numerical connection now seek the first
valid rigid placement, rather than optimizing maximum distance and clearance.
Conjugate Manager Apply creates the conjugate strands; attachment is a separate
action. All existing applied links participate in a new attachment solve.

The placement collision model uses a sphere for the NP and conservative finite
capsules around strand landmarks. Nearby envelopes are subdivided to avoid
rejecting valid joints merely because a long cylinder is too broad. Excluded
volume covers the NP versus stationary strands/proteins/other particles, and the
moving duplexes versus their stationary obstacles, free corona, NP and each other.
Only the selected covalent host gets the existing near-root contact exemption.
These volumes describe authoring geometry, not an atomistic energy calculation.

A single link first tries analytic rigid placements. Two links first use the
intersection circle of their tether spheres, clipped by root-direction bands.
If a two-link proposal has clear duplexes but its NP sphere intersects a static
capsule, a contact correction rotates the NP about the line through its two
world graft points. Both grafts remain fixed. The NP center follows a circle;
its distance from the current capsule contact gives an algebraic angle at the
exclusion boundary, with a small interior clearance margin. The contact can
change during rotation, so every proposal is checked against all collision
classes, with at most four corrections before fallback. This shortcut does not
apply to fixed-center placement or other link counts.
Nearby strand capsules are queried through a spatial index. When these exact
proposals still overlap obstacles, the least-penetrating starts seed a bounded
rigid solve with analytic closure and root-direction Jacobians. Other link
counts use that general solve directly. Collision polishing uses the prepared
capsules; if exact closure reopens a collision, one additional bounded correction
is permitted. Both closure and clearance must pass before acceptance. There is no
maximum-distance or clearance refinement after a valid pose is found. Exhausting
the bounded solve reports that no placement was found, not that none exists.

Root bond lengths, rigid duplex geometry, ownership, sequence and fixed-center
constraints remain enforced. The native emitted geometry is checked before
publication, and failed operations leave the source unchanged. Existing saved
numerical features keep their original engine pins and execute through the
registered exact-source archive; the new algorithm applies to new operations.
No history is silently repinned to a different placement algorithm.

The collision scope does not establish free-corona clearance against every
stationary strand or protein. Automatic free-corona phase handling can also
differ from rigid virtual transport, so the final native emitted-point checks
remain necessary. Protein coatings retain the existing stationary-obstacle
assumption; moving-coating semantics are not qualified by these benchmarks.

The current target is one second for worker preparation after selecting Attach
to Overhang, followed by one second from overhang selection to complete feature
resolution and a drawn, responsive scene. Prepared work is bound to the exact
document, revision and NP; stale preparation cannot authorize a changed source.
The ordinary recorded command, root/link checks, native geometry verification
and atomic Undo commit remain in use. Attachment sends a native geometry update
and waits for completion directly instead of sleeping between status polls.

December 12 stage22 hardware samples on unchanged Plasmonic measured 1.610 s and
1.820 s from overhang selection through the ordinary selection controller and UI
attachment handler to completion, for first attachment and adding a second link
respectively. The timed selection was invoked through those application paths;
only the following next-input probe used physical pointer input.
Browser-observed prepared readiness was 1086 ms and 970 ms.
The first sample's worker/browser wall-clock correlation drifted substantially;
its exact worker-ready estimate is unusable. The browser completion stopwatch
uses its monotonic clock and is unaffected. Both cases passed the full native
display comparison, independent 15-command
replay and a physical next-picker input. First attachment also passed native
Undo/Redo, last-feature Revert/Undo and sequence-label positions. The stopwatch
includes the complete native CPU draw and next browser
presentation opportunity; it is not a GPU completion fence. These are single
samples, not percentile guarantees. Immediate overhang selection and consecutive
authored operations remain to qualify. The one-second click target is still unmet;
evidence is under `.development-artifacts/np-one-second/22-summary.json`.
The synchronous post-stop
display audit delays the test's next physical input; its time is reported separately.
Stage22 supersedes the stage20 qualification checkpoint, and final isolated smoke
passed 29/29, including console/render, Close Session and assembly exit checks.
The user accepted this result and authorized commit, pull, conflict resolution and
push; this note records that authorization, not completion of those steps.

The second attachment used 17 analytic proposals and one algebraic contact
correction, with 18 global clearance queries and no general collision polishing.
A paired warmed numerical-only probe of the same input, changing only whether
the contact shortcut is available, measured 433 ms without it and 85 ms with it;
global queries fell from 74 to 18 and contact derivative evaluations from 126 to
zero. The app's numerical iterator measured 136 ms. Full native emission and
other worker stages remain outside these numerical-only figures. The previous
stage20 app samples were 1.684 s and 2.820 s; stage22 also includes previously
pending inactive-overlay and duplicate-footprint changes, so that whole app
difference is not an isolated measurement of the algebraic correction. The overlay
changes' isolated timing benefit was not measured.
Earlier results in
`incremental-editing/12-summary.json` used an extra-frame completion observer
and are not directly comparable with this stopwatch.

The following timings describe earlier distal-optimization implementations, not
measurements of the new first-feasible path:

On the 20 nm, 63-handle `Plasmonic_test.nadoc` inputs, complete backend append
evaluations fell from about 42 to 8 seconds for the first attachment and 83 to
24 seconds for the second (previous optimization: 19/46 seconds), including replay
of the first attachment. Independent replay verified the resulting history in
22 seconds. These are
local wall-clock measurements, not a universal deadline; maximum-density and
incompatible layouts remain unqualified for sub-minute interaction.

### Earlier isolated review evidence

The following artifacts document the earlier candidate and are not refreshed
production-output goldens. Their recorded Current/Candidate labels refer to the
implementation at the time the evidence was generated.

### Proposed maximum-distance attachment (isolated review)

**Help → geometry Review → Gold attachment — maximum anchor distance** compares
current automatic placement with a native-operation candidate on a 20 nm gold
particle carrying 32 strands and a single 12-base overhang. Both branches retain
the shared Create Bundle, Extrude, sequence assignment, Add Gold Nanoparticle and
Conjugate DNA history. Current runs Attach to Overhang normally; Candidate uses
Move/Rotate to place the free particle on the maximum-distance sphere, then
Attach to Overhang with its center fixed. Each saved branch is independently
replayed before the read-only evidence is written.

The candidate searches 128 sphere directions and accepts only a closed graft,
unchanged viewer/export covalent root lengths, and nonnegative existing core and
duplex landmark clearances. This example reaches the single-link upper bound:
12.919404 → 15.073183 nm root-to-center distance, with core clearance improving
from −7.935603 to +0.718485 nm. Exact atom defects are displayed separately; this
is not a simulation qualification. Multiple anchors and a shorter-distance
fallback when every sampled maximum-distance pose is blocked remain outside this
candidate. Production integration is described above.

The retained evidence predates production integration. Its generator scripts
would now call the updated fitter; do not regenerate these historical comparisons
as a substitute for production regression checks.

### Multiple-anchor distance candidate

The isolated search now supports **two through four fixed overhang/handle pairs**,
matching the current ordinary fitting contract. It maximizes the minimum
root-to-gold-center distance, with simultaneous rigid-link closure and core
exclusion constraints. A second constrained stage includes each duplex against
its host DNA and free corona, duplex–duplex contacts, core contacts, and the
export-root roll constraint. The exact native commands then rebuild and check
every candidate; measured acceptance requires every closure below 0.02 nm,
nonnegative core/duplex landmark clearance, and viewer/export root-length changes
below 1e-7 nm. No connection can be discarded or exchanged to improve the score.

**Help → geometry Review → Gold attachment — four anchors** shows the comparison.
Current uses Apply Connection for the four selected pairs and existing collective
Relax. Candidate starts from the same authored helices, overhangs, sequences and
corona, records Move/Rotate for the jointly selected free-particle pose, and then
uses the same Apply Connection and Relax tools. Both saved histories independently
replay. The fixture uses a 20 nm gold sphere, 128 handles, four 20-base overhangs
and four independently authored host duplexes.

Nearest-anchor distance improves from **16.973822 to 17.167133 nm**. Every root
bond is preserved; maximum closure error is below 0.000001 nm and minimum duplex
clearance is 0.324386 nm. Both atomistic comparisons have zero inter-strand clashes
and zero ring piercings; native thiol-linker intramolecular atom flags remain
visible (45 → 47). These are landmark-constrained geometric placements, not
simulation qualification. The nonconvex search returns its best verified sampled
pose, not a certificate of a global maximum. No production fitting source is
changed by this review.

An already-valid native fit is retained if sampled candidates cannot improve its
nearest-anchor distance. The review’s **Focus attachments** control frames all
four root/joint pairs; yellow circles mark roots and colored lines mark links.

Reverting a feature whose retained history includes numerical fitting runs as a
cancellable, bounded evaluation job. It independently replays the retained
commands before publishing one undoable change; saved snapshots do not replace
that replay. Older fitting-engine references still require the explicit numerical
repair operation before replay.

Fitting jobs retain recorded document operations, including names assigned when
opening or saving a copy. These are replay inputs; omitting them can reject an
otherwise valid attachment with a metadata mismatch. To add another attachment
to an existing corona, use the particle’s **Attach to overhang** action and pick
the next overhang.

### Attachment latency (November 23, 2026)

Automatic attachment should find a usable, root-preserving configuration promptly;
maximizing distance and clearance to numerical precision is not the user's target
for a simulation starting structure. Measure the complete Attach to Overhang
operation separately from its rigid-body kernel and independent history replay.
A failed bounded search means no placement was found within its budget, not a
proof that the connection is impossible. Never silently return stretched roots.

The Gür first-site profile found 14 atomistic rebuilds in one attachment. Root
queries now stamp only the relevant staple strand while retaining full design
context. Scaffold, extra-base, extension and physical-reference cases retain the
established full path. Anchor readers use scoped geometry; collision checks still
see the whole structure. Thiol-linker assembly indexes atoms by strand instead
of rescanning every atom for every carrier. These optimizations leave the
production placement objective and its acceptance checks unchanged.

For the first Gür particle's three sequential attachments, measured command
latencies fell from 18.57 / 29.07 / 38.94 seconds in the retained build to
5.16 / 8.52 / 8.39 seconds. The final particle pose is bitwise identical to that
build; all six viewer/export root endpoint comparisons match full atom emission
exactly. These are single-run workstation measurements, not a latency guarantee
or a full eight-particle benchmark. Evidence and scripts are under
`.development-artifacts/attachment-speed-20261123/`.

The isolated bounded first-feasible experiment took approximately 0.003 / 0.228 /
1.123 seconds for the corresponding one-, two- and three-anchor numerical inputs.
These exclude geometry preparation, molecular postchecks and replay. Each input
comes from the current production trajectory: this does **not** establish that
three sequential candidate placements succeed. It is not the production fitter
and cannot yet be used as a simulation-qualified or published authoring result.
The end-to-end effectively-instant target remains unmet. The next work is a
prepared rigid-body/obstacle context with incremental updates, followed by a
complete sequential candidate check; do not launch another minutes-long full
array rebuild to benchmark a small solver change.

#### 200 ms operation budget: follow-up investigation

The user's target is **200 ms for the complete operation**, including dependency
preparation, rigid fitting, emitted-geometry validation and feature recording.
A quick HTTP acknowledgement or a sub-200-ms solver alone does not satisfy it.
Measure cold/warm latency separately and report maximum as well as median/p95.
No universal worst-case latency or feasibility guarantee has been established.

Relevant primary sources and their application here:

- [Box2D Solver2D (Catto, 2024)](https://box2d.org/posts/2024/02/solver2d/)
  describes warm starting, small iteration budgets, and storing contact anchors
  in body-local coordinates so substeps need not recreate contacts. NADOC should
  prepare immutable local rigid clouds and collision structures once, updating
  only affected bodies with explicit invalidation after topology/geometry edits.
- [Detailed Rigid Body Simulation with Extended Position Based Dynamics
  (Müller et al., 2020)](https://doi.org/10.1111/cgf.14105) solves rigid-body
  constraints at the position level with updated constraint directions. This
  motivates local rigid corrections, but does not authorize softening NADOC's
  covalent root constraints.
- [FABRIK, author project and publications](https://andreasaristidou.com/FABRIK)
  uses point-on-line updates for inverse kinematics, with extensions to multiple
  effectors and closed loops. Independent tether solves cannot enforce the
  shared rigid sphere and all molecular exclusions; any use needs a coupled
  rigid-body projection and final native checks.

An isolated block-projection experiment failed the two/three-anchor cases; it
was not promoted. The more successful candidate reduces export-root feasibility
analytically. Let `j` be the original root-to-joint vector, `m`/`f` the moving/
fixed export-bond endpoint vectors relative to the viewer pivot, and `L=|j|`.
For a target unit joint direction `n`, define `alpha=(m·j)/(|m|L)` and
`k=(|m|²+|f|²-bond_length²)/(2|m||f|)`. Existence of an axial roll preserving the
export bond is equivalent, for nondegenerate vectors and fixed link length, to:

```
k*alpha - sqrt((1-k²)*(1-alpha²)) <= n·(f/|f|)
    <= k*alpha + sqrt((1-k²)*(1-alpha²))
```

These cheap bounds plus analytic rigid-pose derivatives avoid molecular cloud
queries during the initial solve. Full native virtual-cloud collision checks
and a short constrained polish follow. The experiment stops at the first
feasible candidate instead of ranking every start. It remains isolated: its
changed pose-selection policy has not passed sequential emitted-geometry/A-B
qualification and is not the production fitter.

On the three separately captured Gür production inputs, 20 repeats per input
had solver median/p95/max times of **4.9/5.8/6.2**, **10.5/11.5/11.6**, and
**87.8/90.7/91.1 ms**, respectively. Maximum link error was below `8e-12 nm`;
virtual-cloud constraints passed within floating-point roundoff. These values
exclude preparation, real pose emission, root postchecks and feature recording.
They are not sequential candidate attachments or an eight-particle benchmark.
6000 random-direction tests matched the existing axial-roll feasibility oracle;
16 derivative checks had maximum discrepancy `1.22e-9`. Nearest-contact distance
is nonsmooth at contact ties; derivative checks freeze the selected nearest
contact there instead of comparing against a central difference across contacts.

Production changes retain the existing placement policy: sparse atom generation
now avoids unrelated bp/sequence work, helix-scoped pairing queries avoid whole-
design occupancy walks, and an invocation-local result reuses already-emitted
geometry/root readings for the exact checked design. The cache is never persisted
or reused after another edit. All existing closure/root/collision checks remain.
16 sparse-position tests, 19 root/geometry tests and 18 attachment/replay tests
passed. Broad-suite and live-app performance qualification are not claimed.

Evidence, numerical fixtures, rejected experiments, timings and the exact-output
Gür regression are under `.development-artifacts/attachment-200ms-20261123/`.
The operation budget remains **unmet**. Required next qualification is a prepared
collision/rigid-body context with explicit invalidation, then three sequential
candidate attachments checked against actual emitted native geometry. A bounded
search that runs out of budget must report unresolved placement; it must not
claim impossibility, bypass root checks, or continue an unbounded hidden search.

The final instrumented complete-command run measured **3.509/6.074/6.132 s**,
with **2.339/4.723/4.235 s** inside the current production solver. Work outside
that solver therefore still costs **1.170/1.351/1.897 s**: simply substituting
the fast candidate cannot meet 200 ms. An immediately preceding uninstrumented
run was 3.696/5.958/5.308 s; these are workstation observations, not stable timing
bounds. Six viewer/export endpoint pairs and scoped/full anchor readings matched
exactly; the final NP pose remained bitwise equal to the retained original build.

## Part nanoparticles in assemblies

Assembly occurrences display nanoparticles from their source part, including
pinned file revisions. The core retains its source-local pose and follows the
occurrence's translation and rotation. Gold and quantum-dot materials, native
surface connectors, streptavidin coatings and biotin markers reuse the part-view
renderers. Native conjugate DNA continues through the normal assembly DNA renderer.
Particle cores remain visible across DNA representations; instance/group hiding
also hides their particles. Source-hidden particles remain hidden. Selection and
camera bounds include the visible particles.

This is inherited part content: edit particle properties and connections in the
source part, then update the assembly's source revision through the normal part
update workflow. Displaying an existing assembly does not rewrite its sources or
feature history. The EM sidebar reads the same source particles and occurrence
transforms.
