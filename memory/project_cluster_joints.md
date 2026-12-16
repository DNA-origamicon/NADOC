## Phase-Aware Join azimuth — 2026-12-16

`azimuth_deg` is a signed right-handed turn from the selected face about
the forward crossbar axis through the registered pivot. Face, roll and
depth still determine the directed pairs. Nonzero azimuth uses Corner's
bend basis and resolves each pair's closest stations and signed lateral
gap before the paired phase lookup. Keep the two cylinder centers distinct
during closure. Versions 13–20 replay one transfer per pair. Zero omits
the parameter and retains versions 5–12 with shared layer fits.

Settled skew previews retain clean original fits. After closure failure or
unresolved seam contacts, balance the signed gaps in one common lateral
frame and probe nearby offsets. Each trial starts from the same directed
pairs. Shifted results use versions 21–28 and replay `lateral_offset_nm`
along the rotated lateral axis, separately from the original discrete
`lateral_shift`. The contact screen projects actual tail atoms onto both
bundle axes so it includes neighboring duplexes past their own tails.
See `tests/test_phase_join_lateral.py` and the local verification records
under `.development-artifacts/join-fallback-20261216/final/`.
See [azimuth geometry](../docs/phase_join_residual.md#azimuth-around-the-crossbar)
and `tests/test_phase_join_azimuth.py`. Specific successful examples do
not establish closure for arbitrary footprints or angles.

## Brace limits — 2026-12-15

Use `phaseAngleRange` for each H attachment with the painted section as the
stem. The end-specific `rotations` checks supply the resolved depth, stock
length and square return partners indexed by painted-cell order. The
catalog's `brace_min_bp` and `brace_max_bp` include the 24 bp margins.
Keep face picking on the original full interval. Preview and edit failures
identify `invalid_locations` by zero-based selection order, including A
offsets. Shared length failures on H should not mark the attachment fields.

## Brace attachment depth — 2026-12-15

Brace records each requested `sites[i].corner_depth` separately from the
resolved `solution.ends[i].corner_depth`. A blank input keeps Auto at that
end. The face catalog supplies the step, one layer on square lattices
and half a layer on honeycomb. H uses absolute bp stations and A uses
offsets from the fixed apex. Shallow fits may route residual staple links
that trigger bond review. Keep the review gate independent of feature replay.
See [Brace](../docs/figures/brace/README.md), `tests/test_brace.py` and the
square and honeycomb history cases in `frontend/e2e/brace.spec.js`.

## Crossbar identity — 2026-12-14

Phase-Aware Joins from version 5 onward keep both fixed ports
(`phase_miter` and `phase_miter_right`) on the original crossbar helix.
Resolve each connection by pair and bp. Do not join the two
scaffold spans across the gap. Keep the original helix list order for
automatic labels. Versions 1–4 still replay the historical arm IDs.
caDNAno shows the two historical segments on one row with one slice label.

## Continuous Phase-Aware Join — 2026-12-14

The part editor accepts two independent unassigned, unrouted square or honeycomb footprints
with a continuous beam angle, nominally 5°–175°. The beam pivots on the
selected side face. Solve the two complementary turns independently.
Angle, projected stem span and inset set both axial setbacks. At zero azimuth, oblique
features use replay version 7 on the first pass. Version 8 records repeat-aligned returns. Square joins may choose
these early to shorten 16-base inserts. Flanks turning at least 165°
revisit contacting or missing bridges. Through-staple retries retain
closure and a strict subset of earlier insert contacts. Honeycomb uses
occupied half-layers, projected widths and a 21 bp repeat. A receiving
through cut owns the ±6° nonbridging oxygen turn around P–O5′. Grazing
core contacts can trigger a different registration within the repeat.
Keep the resolved stem offset for replay. Before fitting, bound candidate
intervals with finite cylinders and screen retained opposite-arm duplexes.
Reject obstructed cuts or registrations. Other contacts remain advisory.
During angle motion the editor requests independent paired-tail lookups and
displays temporary cylinders and backbones. Release or 180 ms idle starts
length-first refinement and the Full preview. Only that response supplies
Apply choices. Both strand fits replay from one transfer per lane.
Keep the original 90° path for versions 1/2. Match reflected flank occupancy and
directed ports before fitting. Stem roll can be Auto or an explicit quarter
turn. Retain the resolved roll and lateral registration through preview,
Apply and replay. Same-end contacts disable Apply and replace the pivot
label with a red viewport warning. See [residual routing](../docs/phase_join_residual.md)
and `tests/test_phase_join_sections.py` for the geometry and coverage limits.

## Full HC angle/phase campaign — 2026-12-06 (running)

User grant: “A/B testing authorized for this expanded HC Join/Corner panel”.
1,050 combinations: angle30..150 by5, bp105..125, depth.5/1, HC2 fourteen-helix
cross-section, facehc-6/roll0; Crossbar224bp/Stem189bp preserve HC phase and avoid
short material. Every applied case uses Join -> Seamed Autoscaffold -> Full
Autostaple, exact Clash-toggle/ring reports at each stage and independent native
history replay. Separate replay observes skipped staple sites; never instrument
timed routing. Canonical1HB data already cover every angle; isolated provider
expands Join's five-angle guard, unchanged fitting/thresholds. Existing five
seed shards byte-identical. Native controls:210 supported plus840 explicit
unsupported-angle records; unsupported is not geometrically impossible.

Frozen runtime/inputs/results:
.development-artifacts/hc-join-full-panel-20261206-v3. Initially four workers;
user subsequently requested maximum useful concurrency. Active execution is
acceleration-v2: ceiling32, staged ramp, at least1,152MiB reserved per worker,
4GiB host reserve,22GiB admission/24GiB emergency scope, shared validation lock.
Initial ramp reached16 workers but triggered14 native atomistic-memory admission
rejections. Those complete attempts are archived in acceleration-v1/resource-retries;
v2 reruns them and waits for the unchanged native allocation guard instead of
failing on contention. Solver, thresholds and geometry remain frozen. All1,446
pre-acceleration results byte-identical; mixed concurrency/waits explicitly recorded.
Seven scheduler checks passed. Current watcher/receipts live in acceleration-v2,
not the superseded root or v1 watcher. Qualification requeued in launch-process-v4.json.
V2 startup verified16/16 routed, including all14 resource retries;16 active workers,
about14 CPU cores sampled,19.46GiB host RAM used/11.05GiB available, no OOM/limit hits.
V2 first timed checkpoint acknowledged token63c4e7802353484d9927dad345ba1c57:
sealed721/1050 expanded decisions,704routed/16Join rejects/1old routing timeout.
All83completed v2 cases routed;16workers active. Post-staple244cases/707ring hits,
none afterJoin/SC; rawtoggle4432poststaple markers need queued reference audit.
Qualification waiter1405636 confirmed onflock; no heavy follow-up overlap.
Checkpoint docs/performance/raw/hc-join-full-panel-checkpoint-acceleration-v2-10pct.*.
V2 25%-time wake acknowledged same token; sealed851/1050,834routed/16Join rejects/
1old timeout. All213v2cases routed,16active/max17,zero memory PSI;~6.9cases/min.
Post-staple299cases/879ring hits;noneafterJoin/SC.115/120/125all42routed.
Read-only rejection detail:5geometry rejects have ONLY short-connector conflict
links (30°bp112/116/117/122,35°bp111;all depth.5),1–4rings,zero native atom
contacts,maxbond.164–.192nm.11other30°.5cases fail all9short offsets;nativecatch
conflatescoverage/polarity/contour, so diagnostic exception tracing remains needed.
Search stops after9–11trials on configured offset/insert exhaustion, not64cap;
no impossibility proved. Exact saved evidence acceleration-v2/rejection-detail-25pct.json.
Keep short-connector diagnosis pending alongside queued Corner/canonical fitting.
V2 50%-time wake acknowledged:expanded1050/1050finished,1033routed/16short-Join
rejects/1old80°timeout;1034appliedhistoriesverified.388poststaplecases/1242rings,
zeroafterJoin/SC.36/210nativecontrolsfinished;allroutedandstagecounts matchexpanded.
Mainnowrunningnativecontrols,17active/max18. Completephasefigure inperformancefigures.
Worst22rings at140°/.5/bp117 added to queuedqualification (22unique contexts).
Frozenqualifier_v3 changes ONLYplan;nonselectionASTidenticalv2. Newwaiter1463529,
qualification/context-v1/launch-process-v5.json;originalrecipe/adapterretained.
Currentmainwatcher remainsacceleration-v2,token63c4e7802353484d9927dad345ba1c57.
Main terminalcomplete acknowledged:2100records;1033expanded+210native routed,
16Joinrejected/1oldroutingtimeout/840nativeunsupported. All210controlstagecounts
match expanded. Accelerated622cases85.55min,peak18workers. Publication ofrequested
native120°depth1bp111example queuedaheadqualification; orchestration in
.development-artifacts/hc120-piercing-example/run_and_resume.py automatically
requeues qualifier aslaunch-process-v6.json afterpublication. Keep original22case
repairqualification and11shortconnector exceptiondiagnoses pending.
Requestedexample published .nadoc-workspace/Join Tests/T-shape_HC_120deg_pierce.nadoc;
7commands independently verified and saved/reopened, welcome/library lists it.
Known1poststaplepierce retained;exact28Cornerseam bondreview explains20.3358%forced
junction fraction;0edges>1.2nm. Evidence .development-artifacts/hc120-piercing-example.
Qualification HC2verified:baseline2rings,canonical0,multistart0;118contacts/2rawmarkers
unchanged;independent coordinate deltas0. Qualification nowresumesv4 via
launch-process-v7.json,verifiedHC2retained,currentHC1;22cases. No productionpromotion.
Qualification10%wake token e05c707c5736437b896e3f7d0d4d3a26 acknowledged:4/22
verified comparisons,HC2canonical/native2→0;HC1afterbothrouters0;80°bp108d1serial
retry STILLtimesout38.089s,notfullyrouted;30°bp123d.5native multistart5→0.
Canonical30case hasNO donor:target8insertbases,30shardlengths1–3,150lengths1–5.
HC2referenceaudit ONLYstraightCornerrefitdisabled:rawmarkers2→0 withposedcoords
unchanged;straight2.924nm becomes.601nm forH24/H16bp90–91. Productionunchanged.
All4independentregenerationdeltas0;qualifiedpartialroutingmustnotcountassuccess.
Do not overlap heavy follow-up tests. Expected milestone timers10/25/50/75/100%
and terminal events use codex queue to originating thread. Wake delivery was
verified and acknowledged (wake-test-ack.json); no periodic model polling.
Full run initially estimated13h. Solo30/90/120/150 pilots all applied/routed;
120/150 develop ring hits after Autostaple. Raw Clash markers sometimes name
same-helix adjacent bases: audit straight reference before interpreting defects.
Four early30°/.5 rejections hit short-connector insert bounds; another has4rings.
These observations are not whole-grid conclusions. Report:
docs/performance/hc_join_full_panel.md. General Corner qualification/promotion
remain pending; source documents and production providers unchanged.

First timed checkpoint:195/1050 expanded decisions,179 routed/replayed,16 Join
rejections (all depth.5). All routed cases have0rings after Join and F6;
81/179 develop245Corner-associated hits after Full Autostaple.11 failures report
short-connector incompatibility within8inserts/±4bp; trace nested caught errors
before claiming exact contour/polarity cause.5 reach failing geometry.947/1368
post-staple raw Clash markers are adjacent same-direction bp on one helix.
HC2's two markers are H24/H16 bp90–91 reverse; no local deformations/nt poses,
but the straight reference re-runs Corner projection. Audit before detector edits.
Draft experiments/hc_canonical_seam_seeds.py aligns canonical sugar frames only
as initial guesses, retaining target chemistry; syntax-only, not yet qualified.
Frozen next-study plan in campaign qualification/next-study.json. Snapshot CSV
and JSON linked in docs/performance/hc_join_full_panel.md.

Second timed checkpoint:474/1050 expanded decisions,457 routed,16 Join rejects,
one native F6 time limit at80°/depth1/bp108. Join remained applied; failed F6
retained input, subsequent staple attempt leaves21scaffolds. Not infeasibility.
171/457 fully routed cases have494 post-staple ring hits; none after Join/F6.
Every42-case angle40..75 applies/routes. CSV and phase map in same report.
Serialized follow-up is queued behind main validation lock at campaign
qualification/context-v1 (launch-process-v2.json). It retries routing failures,
audits HC2 reference fitting, compares canonical starts/native multistart on
HC1/HC2 and worst per-depth cases at30/35/60/90/120/150°, plus6 ordinary-Corner
controls at30/90/150° planes84/90 with both routing commands afterward.
Frozen new modules hc_canonical_seam_seeds.py/hc_corner_context_repair.py and
qualify_hc_corner_context_v2.py; recipe pins extension hashes. Clear source and
donor caches before independent reconstruction. Syntax-checked only so far;
first runtime qualification failure stops admission and wakes this session.

## HC Join Autoscaffold preservation — 2026-12-06

User explicitly approved guarded corner preservation after the 38-case A/B review
(reply call_1ada32bb4cdb4fc688af3a60007e15d3 item0). Implemented native version
join_corner_preservation1 with join_geometry_validation1 for new Seamed/Seamless
HC End to side routing. Copy only Corner-owned movable atoms, unchanged link/atom
identity, matching rigid anchors <=1e-9nm; whole-model clashes/piercings and bonds
on restored atoms <=0.2nm must pass. No physical-reference donors; old commands
remain unchanged. Actual upstream commands regenerate donors after reopen; no
atomistic-reference or recovery-snapshot construction shortcut. Full/partial
geometry and caches follow the version. Historical-cursor routing is atomically
refused until Latest because the existing recorder leaves it unverified.

All41 distinct applied HC inputs now pass Seamed: one covering scaffold, unchanged
Join bonds/staples/poses,0clashes/0piercings,independent native replay. All8 original
piercing failures recover. Seamless41/41 remains proven infeasible under retained
bonds/end-only turns/current one-period bounds, not general HC impossibility.
Median Seamed command9.540s,max18.422s,including final acceptance; not a2s result.
The38-case matrix plus3 earlier samples, exact A/B-oracle regression, unsafe-donor
and anchor guards are in docs/performance/join_honeycomb_routing_preserved.md.
The legacy seed fitter still amplifies roundoff; sorting was rejected by the A/B
review. Ordinary crossover long bonds are unchanged; no chemical-equilibration
claim. Arbitrary phase-pair/sequence/cross-section and later edits remain finite-
panel limitations. Original comparison: join_honeycomb_routing_ab.md.

## Honeycomb manual-testing handoff — 2026-12-05

User accepted the current HC scope for manual exploration. It is already wired
into the ordinary Tools → Join → End to side UI and headless API; no experimental
placement changes were promoted. Fresh isolated actual-app check passed magnetic
cluster/hull picks, 0.5/1 depth preview counts, depth2 bound, 30° width rejection,
180° accepted rotation, sharp miter preview, solved Full preview, Apply and native
history replay. Both preview screenshots visually checked; all owned app parts,
revision stores, processes and scratch removed. Compact evidence:
.development-artifacts/join-honeycomb-manual-handoff.log and its receipt folder.
Existing width, directed-strand and atomic geometry gates stay active. Known HC
failures and latency remain as documented below; user manual review is pending.

## Honeycomb length-control correction — 2026-12-05

The original panel's 14 material rejections were finite crossbar-length limits,
not angle/center-relative-position incompatibilities. Reproduced all 14: the
first failing corner intersection lies outside the 96 bp Crossbar, never Stem.
Retried all 20 early rejections with Crossbar222/Stem127 bp, adding 63 bp margin
per Crossbar end and shifting attachment +63 bp. Original center-relative offsets
and HC phase are preserved; former terminal stations are now interior stations.

All 14 material barriers disappear: 13 solve/Apply/replay with zero detected
clashes/contacts/piercings, 10.11–33.17 s (median18.28). The 120°/former bp80→143/
depth0.5 case now exposes a separate geometry failure: nine offsets, 72.23 s,
at least two clashes on the same non-corner helices each trial; best has zero
piercings. Depth2 there passes. No atom-pair inspection in this follow-up.
The other six still reject: five width, one directed scaffold/staple mismatch.
F6 was not rerun. Backend source/gates unchanged. All 34 native control/retry
histories retained, scratch cleaned; no parts published. Details/reproducer:
docs/performance/join_honeycomb_length.md. Issue333 includes the new failure.

Native summary figure in docs/performance/figures/join_honeycomb_rejections.png
shows measured widths, hexagonal directed rails and the actual rejected model.
Four width failures have unequal row counts; roll0 has equal counts but 1.9486 nm
offset. Hex Side2/roll30 left arm swaps roles (e.g. H0 scaffold→H6 staple), right
arm matches. New atomic inspection of the long 120°/bp143/.5 offset-zero model:
H26 bp110 FWD OP1↔H1 bp143 REV O5′ = .0702 nm; H26 O5′↔H1 OP1 = .0762 nm.
All 14 source/posed/candidate histories replay. No failed Apply or publication.

## Honeycomb angle/orientation/position screen — 2026-12-05

46 native cases: 25 Apply/replays pass, 14 reject insufficient corner material,
5 reject width, 1 rejects directed-strand matching, 1 fails geometry. Accepted
Join results have zero detected clashes/contacts/piercings; five selected Seamed
F6 checks produce one scaffold covering all helices and independently replay.
F6 was not followed by a second atomic screen. Solve+Apply 2.70–36.16 s, median
10.24 s; single serial observations, not a paired optimization study.

120°/bp32/depth0.5 retains two native phosphate clashes (0.0719 nm) through all
nine short-offset trials; best candidate has no ring piercings. The conflicting
helices are outside the corner pairs. Non-corner stem caps account for their
selected host plane but miss shallower neighboring HC helices. Depth2 passes.
120°/bp64/depth0.5 takes eight short-offset trials and 36.16 s. A global 30°
rotation changes the midpoint .5 search from five/+2 bp to six/−3 bp trials,
despite identical canonical cuts/counts. Both final results pass; investigate
coordinate-frame sensitivity separately from canonical selection.

No production geometry changes or A/B geometry tests in this screen. Native
histories and read-only atom inspection are retained locally; no part published.
Full scope, timing table, reproducer and next tests:
docs/performance/join_honeycomb_panel.md. Issues 333–334 remain open.

## Honeycomb half-depth End to side — 2026-12-05

User-defined HC depth advances by 0.5: B is one flat helix-center plane (0.5),
A is two staggered planes (1). The native 4×4 fixture supports depths .5/1/1.5/2,
with 4/8/12/16 duplex corners and preserved outer cross-sections. Short connectors
choose the shallowest continuous side helix at the matching width position.

New HC UI/headless requests use algorithm 6 and immutable HC canonical seeds
(4,410 cases across 60/75/90/105/120°). Square remains algorithm 5; legacy replay
is unchanged. Native molecular fitting and gates are unchanged. Reinforcement
uses HC 21 bp crossover rules. The face picker uses native HC supporting-prism
facets at 30° intervals; explicit rotation_deg advances in 30° steps. Legacy
rotate(1)/quarter_turns=1 remains 90°. Depth bounds use rotated center planes.

30° world rotation still solves; exact search behavior can differ (see above).
Relative odd-30° configurations
in the rectangular 4×4 and six-helix hexagon probes fail width matching or actual
directed scaffold/staple compatibility. Return specific early rejection; do not
swap strand roles, drop outer helices or claim universal geometric impossibility.
A general noncoplanar/reassigned-rail method is not implemented.

All four 90° depths solve, Apply and independently replay with no detected join
clashes/piercings. Standard Seamed F6 after .5 yields one scaffold over all 32
helices and replays. Optional Seamless F6 is rejected on this fixture. Scoped
verification: 60 backend and 68 frontend tests; real app half-depth/rotation/hull
selection, miter, Full, Apply/replay and cleanup pass. Camera framing was adjusted
only for unobstructed visual inspection. No new user-workspace part delivered.
Further timing/angle samples and exact scope: docs/cluster_join.md; local evidence:
.development-artifacts/join-honeycomb/. Prior square work was committed/pushed as
origin/master b83f6addd73f6f6a8e2a6af86c3fa20e984d8979 before this HC extension.

## Canonical-guided corner count priority — 2026-12-05

After canonical cut alternatives are exhausted, pure corner faults try longer
inserts on failing directed seams before moving successful short connections.
Failed probes restore the canonical state and resume the station search; mixed
or unattributed faults retain the broader path. Native fitting, gates, user
length bound and 64-attempt cap remain. Accepted algorithm-5 parameters replay.

Serial paired 34-case panel (all 24 historical >30s plus 10 midpoint controls):
105°/bp15/d1 improves 44.66→20.56s,
13→6 attempts, same final model. The other 33 searches are unchanged. All 68
Applies/replays pass; all 34 final models/parameters and all 190
shared candidate models are bit-identical. Benefit is localized; two seconds
remains unmet. Remaining latency is primarily short-link retries/native fitting.
35 focused tests and actual 105° edge preview/Apply/Autoscaffold pass; owned
artifacts cleaned. See docs/cluster_join.md and its portable raw timing JSON.

## Miter colors and first latency reduction — 2026-12-05

Provisional End to side uses blue side / red end cluster roles, with solid arm
materials meeting on shared miter rings. These are not polarity colors. Full
solved representation and saved appearance remain ordinary. Arrows are unchanged.
Request-scoped exact input/model and corner-rank reuse removes repeated cutting
work while retaining native command comparison, fitting and full validation.
Twelve serial T-shape3 comparisons: 9–37% faster; all34 attempted atom/bond arrays
bit-identical, all12 final recipes replay. Midpoints4.58–8.74s; difficult105°/
bp15/d1 61.38→44.66s and120°/bp16/d2 37.91→23.88s. Two-second target remains open;
most remaining time is native seam fitting. These are headless solve+Apply times,
not browser interaction latency. Full table and limits: docs/cluster_join.md.

## Current End to side oblique construction — 2026-12-05

New UI/headless actions use algorithm 5 and expose Beam angle 60/75/90/105/120°.
Angle is between the host positive axis and the stem pointing away from its
joining end. Saved request-model default 4 remains for legacy replay. Independent
transverse frames, true intersections and normalized bisectors replace the old
perpendicular assumptions. Immutable join-offsets-v2 packages all five canonical
angle shards; native fitting and detector thresholds are unchanged.

Bounded search retries conflicting canonical cuts. After those alternatives
are exhausted, corner-only faults try local directed seam counts before moving
successful short connections; a failed count branch restores its prior state
and resumes the short-station search. Mixed/unattributed faults retain the
broader search. Its terminal fallback increases failed directed seam counts
within max_bridge_nt. If the ordinary
canonical count pool is empty, native contour counts may use the same canonical
cuts. Actual choices/counts are native recorded Join parameters, reused by Apply.
No donor atom override or unsupported diagnostic authoring operation is used.
Reinforcement tries native lattice sites within 32 bp first, then up to 64 bp;
this resolves two end-adjacent 120° routes whose nearest legal site is 33 bp away.

Completed T-shape3 panel: all960 cases (angles above × bp0–95 × depths1/2),
628 solve+Apply, zero accepted clashes/other contacts/piercings. Solved intervals
at either depth:60°19–79,75°17–80,90°16–79,105°15–78,120°16–76.
332 rejections:228 plane intersections outside material;104 canonical cuts
cannot retain four outer bp. These are construction limits, not universal
physical impossibility. All20 earlier90° geometry/construction failures resolved.
Mixed-concurrency solve+Apply median10.814s, range5.557–62.570s; per-case worker
count/timing and saved native histories retained. Real browser flows60°d2 and
120°d1 pass with solved Full preview and native Apply; owned artifacts cleaned.

Post-Join105°/bp15/depth1 exposed a separate Autoscaffold end-turn defect.
New native routing version7 prevents a selected end turn becoming interior when
its helix extends farther. Seamed and seamless routes now produce one scaffold
on all32 helices and replay; old routing versions are unchanged. Join matrix
success does not imply all960 cases were Autoscaffold-tested. The previous
ordinary-crossover chemical-angle audit remains open.

Evidence: `.development-artifacts/join-oblique-solve/`; current finite panel,
method details and validation scope: `docs/cluster_join.md`. No source T-shape3
edit or new authored part is delivered. Historical checkpoints follow.

## Historical v4 rejection diagnostics and scoped oblique probes — 2026-12-05

Angle/canonical-offset construction failures now have typed failure reports and
do not retry unrelated short-link offsets. A geometry-failed full-depth Join with
no short bridges also stops after one evaluation; depth-2 failures fall from
35–37s to 5–6s. Keep the last actually evaluated candidate/offset together when
later construction attempts fail. Placement, canonical ranking and detector
thresholds are unchanged. Regression: `tests/test_join_failures.py`.

At this v4 checkpoint, oblique axes were unsupported and End to side
always aligned to 90°. Do not interpret this as geometric impossibility. The
current planner's transverse projections, intersection centers and sqrt(2)
bisector normalization all assume 90°; the installed offset package is a90 only.
An explicitly authorized diagnostic proposal study uses true intersections,
local transverse frames and the canonical angle shards, without changing any
posed atom or source topology. Selection probes are not fully routed Joins.
Scope/grant, complete integer-position sweep and evidence:
`.development-artifacts/join-all-positions/`; see `docs/cluster_join.md`.

Completed finite grid: all bp 0–95 × angles60/75/90/105/120 × depths1/2.
104 accepted native Joins; 68 protected-end rejections; five depth-2 offset gaps
(25,36,47,57,68); 15 actual geometry failures; 768 unsupported oblique cases.
Depth1 passes bp17–78 except44 (5.460–30.256s, median10.731s); depth2 has43
passes (5.176–5.897s). All accepted cases have zero native clashes/piercings.
41 depth1 successes need short-offset retries. All960 histories replayed; all15
geometry failures independently rebuilt with matching defect counts. Their45
piercings are corner-insert interactions:33 own-endpoint,8 same-arm neighbor,
4 neighboring helix;10 clashes are9 own-endpoint and1 same-arm neighbor.
Ordinary reinforcement crossovers are not the source of these piercings.

56 corrected numeric A/B probes independently reproduce exactly. All48 oblique
pilot recipes pass retained-rigid contact/end checks; bp47/depth2 also passes
contact fallback (minimum whole retained cross-beam distance0.819492nm). These
are candidate interval/count masks, not full fitted/routed joins. Initial probe
swapped supplementary angle shards; retained as superseded evidence. The donor
key uses incoming→outgoing turn, matching the normalized bisector vectors.
Next proposed tests: full native recipe construction/validation, plus targeted
fixed-topology corner-closure fallback for the15 actual failures. Existing
production geometry is unchanged; no simulation or Autoscaffold was run.

## End to side native placement and reuse — 2026-12-05

This earlier v4 checkpoint is superseded by algorithm 5 above. Keep canonical
solved offsets/insertion lengths, but use native atomic fitting. Authorized A/B
nearest-template seeding was slower; no candidate geometry was promoted.
The former 0/16 exact atomic lookup worker is no longer launched for End to side.
Validation retains its native Corner projection for Full display, and identical
checked requests reuse the bounded document/revision/source/settings/provider
bound result. Commit certificates, whole-model checks and native history remain.
Desktop Apply batches scene draws until refresh completes; callbacks continue,
failure releases the hold, and XR drawing is unaffected.

The reported 76.4° library angle failure is 23 ordinary interpolated crossover
bridges per T-shape3 depth, not Corner seams. Seam max deviations are <0.80° at
depth 1 and <0.001° at depth 2. Do not waive the whole-model failure or change
ordinary bridge placement based on this diagnosis. Full evidence and timing
scope are in `docs/cluster_join.md` and `.development-artifacts/join-three-priorities/`.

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
