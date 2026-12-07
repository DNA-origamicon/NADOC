## Isolated HC2 ring repair — December 6, 2026

Expanded HC Join/Corner A/B grant covers this diagnostic. HC2 file SHA256
2641c2fc2afff15f7273100b9ecfc57be2ae44d2b9ec07f42507a0f6d1015740:
replay all104 actual commands, Join before scaffold before staples/manual edits.
Deterministic multistart of unchanged ComponentClosure objective clears both
ring hits on trial2 (zero-indexed;800 iterations). Only65 native Corner-owned
movable atoms change, max displacement.639234nm; all other atoms fixed exactly,
topology/chemistry/bonds unchanged. Max changed-component bond.160002nm.
No new atomic contacts: existing118 accepted baseline contacts remain118.
Raw Clash-toggle markers remain2. Two independent reconstructions produce
identical baseline and candidate coordinates (0nm delta; declared1e-9 tolerance).
No ordinary crossover geometry or detector thresholds changed; no production
promotion. This establishes a local repair, not general library qualification.
Full phase/angle panel runs separately; ordinary-Corner controls and reuse as a
canonical starting conformation remain necessary. Evidence/figure:
docs/performance/hc_join_full_panel.md and
.development-artifacts/hc-join-full-panel-20261206-v3/hc2-piercing/.

## HC2 after sequence assignment — December 6, 2026

Interpretation correction: the118 ordinary-crossover contact pairs reproduce
exactly in a fully routed, unjoined HC baseline (all284 staple crossovers match).
They are accepted native simulation geometry, not a new molecular defect or
grounds to change ordinary placement. Absolute-zero contact gating is overbroad
here; retain the separate Corner ring-piercing investigation. See
feedback_join_validation_preserve_baseline.md and
docs/performance/hc2_routed_baseline_comparison.md.

Current HC2 (11d3b9d…73e) native replay verifies all104 commands. Join and
Autoscaffold are0contacts/0piercings; Full Autostaple is84/2 and final manual
routing118/2. Contacts are ordinary reciprocal staple phosphate linkers, not
Corner inserts. Both piercing hits are one interpenetration at Helix27bp79→
Helix10bp59 (third modeled insert sugar vs destination cytosine). Sequence
assignment invalidates24/28 donor chemistry matches;4still-matching components
restore260 atoms then roll back because the whole model fails. Prior unsequenced
HC preservation qualification must not be generalized to post-sequence models.
No molecular changes were made. See docs/performance/hc2_routing_diagnosis.md.

## Corner status and HC Join angle attribution — December 6, 2026

Pending status is a compact “Calculating corners” spinner inside the canvas
upper-right. The 20° library angle target is not an established NAMD failure
criterion and must not become an editing warning. Native angle-only results now
finish as `complete` / `native-structural-v1`, without a popup or Retry, only when
all local/whole structural checks explicitly pass. Export/simulation admission
accepts this scope; engine preparation retains its checks. Strict library
publication/handoff is unchanged; no alternate model is cached or atoms moved.
The original HC1/HC2 Join-only inputs each have 20 ordinary crossover angle
deviations (180° phosphate angles), all Corner/Join angles pass, and
contacts/piercings/bond lengths pass. The newer HC2 includes Autoscaffold and
Autostaple and reports 108 contacts / 2 piercings; it remains a structural issue
(ISSUE-338), not an angle-only advisory. Bind claims to the exact input hash.
Diagnostics retain their measurements and original strict verdict. Retry changes
no parameters and repair targets piercings, so it cannot fix this condition;
offer Retry only for worker/timeout failures. Historical claims of inevitable
NAMD division by zero for linear angles are too strong: its force code guards
small sine values. These files have not been physically relaxed in this review.
See docs/performance/join_corner_status.md and ISSUE-337.

## HC Autoscaffold preservation display — December 6, 2026

New HC End to side Seamed/Seamless commands carrying join_corner_preservation1
use the separately approved native preservation provider. Persistent display and
Corner runtime keys include the preservation source. Pending Full already shows
the preserved landmarks; background validation may cache the same native model
under hc-autoscaffold-guarded-v1 but must not run compact-library replacement or
repair on it. Ordinary Corner jobs keep their current pipeline. See
project_autoscaffold_single_strand.md and docs/performance/join_honeycomb_routing_preserved.md.
Provider/cache dependency paths are resolved before hashing: relative Uvicorn
app-dir imports and canonical spawned-worker imports must yield identical keys.

## Complete selection clusters and encompassing groups — December 4, 2026

Corner v4 recognizes exact-base clusters covering every occupied base of their
selected helices (including insertion copies). This fixes the full 1×3 layers
created by Make Cluster from a 2×3 beam; partial or superseded base selections
remain refused. The native Corner output remaps the selected exact membership
onto retained incoming/outgoing material and retains identity encompassing groups,
including the default Cluster 1, with outgoing helix membership added. Other layers
remain unchanged. Overlapping partial groups and posed encompassing groups still
require an explicit remapping contract and refuse; no placement fitting is changed.
Versions 1–3 retain their original grouping/replay semantics. v4 is recognized by
history editing, independent replay and native seam/scaffold consumers.

Validation: `test_corner_selection_groups.py` (5), `test_corner_command.py` (11),
Corner parameter/tool frontend tests (17), and `corner_selection_groups.spec.js`
(real preview/Apply; keyed native geometry equality for the untouched layer).
The app was visually inspected after framing the result from its geometry bounds.
The exact saved `Join Tests/T-shape1.nadoc` independently verifies; both Cluster 2
and Cluster 3 pass preflight at 48 bp / 90°. Source file was read only.
Main.js change for this task: zero lines.

## Adaptive stress admission — December 4, 2026

User authorized replacing the fixed sweep memory thresholds. Resume command:
`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 ./scripts/corner_stress_resource_guard.sh uv run python -m scripts.run_corner_stress_campaign --root .development-artifacts/corner-cross-section-stress-v3 --workers 16 --adaptive-memory`.

Up to 16 concurrent cases; 22 GiB admission budget, 4 GiB host reserve,
24 GiB emergency scope limit, no memory.high throttle, 512 MiB scope swap.
Reserve 0.75/1/1.5 GiB per active 6/12/24-helix case including children.
Pause new starts under host/scope memory full PSI avg10 >= 1%; active work drains
normally. Live scheduling evidence: `memory-admission.json`, `memory-active.json`.
These reservations are estimates; actual pressure and observed usage also gate
admission. Ordinary validation scope remains unchanged. Eight-worker results
are retained; execution-revision-adaptive-memory archives the source transition.
Scientific geometry, audits, fallback and acceptance gates remain unchanged.
Full report remains pending; mixed-concurrency timings are not unloaded latency.


## Historical fixed-budget comparison — superseded by adaptive admission

User explicitly authorized comparing8/14/16workers and using a run-specific16GiB
budget. The ordinary validation_guard.sh stays at8GiB. Dedicated
`scripts/corner_stress_resource_guard.sh` shares the validation lock and now has
MemoryHigh=MemoryMax=16GiB,512MiBswap. This authorization is for this stress run.

Same32case native Apply benchmark:8workers completed in378.42s, sampled peak
10.69GiB,29passes/3geometry failures/no execution errors. First14worker attempt
was killed by systemd-oomd at14GiBsoft pressure. Retrying with16GiBsoft/hard,
14and16workers exceeded the15GiBearly-stop margin (15.06/15.02GiB) before any
case completed; no valid throughput comparison is claimed for those aborted
configurations. Winner8is the only completed configuration within that margin.
Evidence: `.development-artifacts/corner-stress-worker-comparison-v1/winner.json`
and `corner-stress-worker-comparison-v2/`. Aborted disposable caches cleaned;
original results and failed benchmark evidence retained.

Full sweep resumed at8workers in `.development-artifacts/corner-cross-section-stress-v3/`.
Preserved1,193existing results and adopted28new sealed benchmark cases. No fitting,
geometry, detector or library changes. Scheduling/source revisions and timing
concurrency changes recorded in manifest.json/execution-revision-workers/.
Resume command: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
scripts/corner_stress_resource_guard.sh uv run python -m
scripts.run_corner_stress_campaign --workers 8`.
Check progress.json/execution.json/campaign-complete.json for current status;
the full sweep and conditional azimuth stage are not yet complete.



## Cross-section stress and runtime model cache blocker — December 4, 2026

A real Corner Apply pilot on6/24helix HC/square bundles at30/90/150° exposed
6/12runtime failures:24helix models passed geometry checks but their atom JSON
exceeded the96MiB disposable model-cache budget. `corner_model_codec.py` now
stores lossless atom columns with dictionary ownership strings; budget unchanged.
Representative276,160atom payload118,206,333 ->30,742,632bytes. Runtime provider
version includes the codec; legacy cache payload decoding remains supported.
No molecular geometry, topology, detector threshold or installed library changed.
16codec/background/handoff tests and2stress-grid/report tests pass. Pilot after
fix12/12passes; numeric fallback can still take tens ofseconds for24helices.

Full3,975case primary sweep is RUNNING under the8GiBvalidation guard,4isolated
workers: `.development-artifacts/corner-cross-section-stress-v3/`. Check
`progress.json`, `execution.json`, and `campaign-complete.json` before claiming
completion. Command: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
scripts/validation_guard.sh uv run python -m scripts.run_corner_stress_campaign`.
Native Corner route,288bp bundle length,6/12/24helices for each lattice,
21HC/32square plane BPphases,30..150°by5°,azimuth0. Experimental complete1HBlibrary
selected only via per-process env override and wire-compatible manifest adapter.
Apply/validated elapsed times exclude browser/network. Saved inputs independently
replay native feature histories; audits and all fallback evidence retained.

Runner checkpoints and automatically writes report.html/report.csv/report.json.
Only if every primary case passes, it runs a second full matrix with one seeded
random azimuth per condition. No azimuth pass is claimed yet. Pilot/raw metrics:
`docs/performance/raw/corner-cache-codec-2026-12-04.json`. Full report is incomplete
until campaign-complete.json exists. Do not confuse the completed1HBcanonical
coverage with arbitrary cross-section validation.

## Complete isolated 1HB canonical coverage — December 4, 2026

The whole-intersection campaign now has 73,250/73,250 validated diagnostic
conditions: HC21×21 and square32×32 incoming/outgoing phases,25angles30–150°
in5°steps, both native polarities, canonical azimuth0. Original sweep72,600;
neighbor interpolation plus local refitting40; recorded clearance repairs610.
None of322raw neighbor midpoint seeds passed without local refitting.

`experiments/corner_1hb_clearance_inputs.py` fixes the diagnostic constructor's
clearance mismatch: all atoms across32retained duplex stations participate,
except actual movable terminal phosphate atoms.597of610repairs passed with
this construction;13needed one additional inserted T on each reciprocal join.
599changed retained tips and591changed insert counts relative to their original
failed inputs. Native recorded construction and independent history replay are
preserved; intersections/angles unchanged and32bpduplex remains on each arm.
All623numerical repair attempts independently reproduced with zero coordinate
difference.10focused tests passed, including regression checks at120°and150°.

Repair runner: `scripts/repair_corner_1hb_clearance.py`; sealed inputs/attempts:
`.development-artifacts/corner-1hb-clearance-repairs-v1/`. Combined diagnostic
shards: `.development-artifacts/corner-1hb-complete-library-v1/`, generated by
`scripts/export_corner_1hb_repaired_library.py` with provenance to all3sources.
The constructor/repair path is isolated; runtime preview/provider remains
unchanged. Complete discrete canonical coverage does not establish arbitrary
azimuth, fractional interpolation or arbitrary cross-section clash clearance.

---


## Validated preview handoff + compact background solver — December 3, 2026

Supersedes the preview-only limitation below. Completed preview atoms/geometry are
published to the existing content/version-bound disposable cache. Apply reads that
exact candidate key, retains its source/revision/session/policy checks and native
Corner history, and returns `reused_validated_geometry`. No coordinate overrides
are saved in the part. Background completion now uses the compact library, all
recorded Corner angle shards, isolated + whole-model gates, bounded local repair,
and native fallback when needed. Cache schema retains its existing bounded disk
format; new provider/version hashes invalidate old qualified results once.
Validated entries cannot be demoted by stale worker status/errors.

Two samples/case: HC6 uncached background 3.38–3.52 -> 2.21–2.29 s; HC14
10.18–10.19 -> 3.55 s. Square4/16 already hit the old table and regress from
1.52–1.54/4.34–4.50 to 1.95–1.96/5.41–5.42 s with the additional audits.
Validated Apply routes: HC6 28–134 ms; square16 162–172 ms, no new worker.
Fresh-process cached display reads 45–77 ms; atom decoding 106–538 ms. Cache
publication adds 0.10–0.58 s to completed previews. Browser Apply still takes
1.66–2.15 s (transport/editor synchronization/polling), so it remains a target.
Browser saved-file reload/rebuild pass in square4 and HC6 isolated flows.

Metrics/reproduction: `scripts/benchmark_corner_runtime.py`,
`docs/performance/operations.md`, `raw/corner-runtime-handoff-2026-12-03.json`.
`main.js` delta this change: zero. 18 multi-solution-class refinement stays deferred.


## Compact library preview integration — December 3, 2026

Corner preview now sends the native recorded shape first, then an exact compact
library placement from a cancellable isolated worker. Portable 50-shard provider:
`backend/library/corner_tables/representatives-v1` (~104 MiB), override with
`NADOC_CORNER_PREVIEW_LIBRARY`. Match ordered endpoint/fit atom identities and
proper rigid endpoint residual <=1e-6 nm; no interpolation or sequence substitution.
Endpoint-only atom query produces the same seam projection as the full model.
Full-model and isolated-seam clash/piercing plus bond/angle audits follow. Bounded
local fallback tries stored alternatives before fitting movable seam atoms against
fixed surroundings. Cancel/edit reaps workers, stale frames are ignored, Apply
remains available; no preview coordinates enter saved topology or production cache.
The unchanged-coordinate validation result updates status without a third scene
rebuild. `main.js` delta for this integration: 0 LOC.

Measured 90° HC6/14 and square4/16, two serial runs: library preparation 0.28–0.73 s,
first library update including startup/transport 0.99–1.46 s after native readiness,
fully checked completion 2.03–5.61 s. All eight pass. Additional HC35° bp87 passes;
square16 115° bp119 needs alternative stored templates for seams 6 and 14, then
passes all checks without numerical refitting. Removed repeated baseline audit
on this fallback path. A forced missing-provider test remains unresolved after
bounded fitting and publishes no solved frame. Worker startup and whole-model
construction/auditing dominate; small browser scene builds were 9–24 ms.

See `docs/performance/operations.md` and raw `corner-library-preview-2026-12-03.json`.
Further fitting of the 18 multi-solution classes remains deferred; runtime local
fallback does not modify the library. Apply still uses the existing native solver.
name: project_corner_primitive
description: Native Corner and Bevel tools, replayable routing/truncation, approved Corner seam geometry, Full preview, validation and limits.
metadata: 
  node_type: memory
  type: project
  originSessionId: 2716c75a-b4c8-4c6c-9b45-def883afa1b3
---

# Corner tool — November 23, 2026

## Fixed-configuration representative consolidation — December 3, 2026

Full continuity sweep finished 4,453 case evaluations/replays: refits 2,287/2,348
accepted; interpolation 294/2,105 (62 direct, 232 projected). Recipe package grows
274,940 bytes; final package-replay receipt is missing despite all candidate lines
in its replay log. Do not certify/promote it. Exact original library is retained.

New `scripts/consolidate_corner_library.py` + `consolidate_corner_case.py` search
for shared same-endpoint/chemistry representatives from originals and refits.
Joint substitutions across all recorded alias contexts, unchanged whole-model
and isolated-template gates, exact outside coordinates/bonds, fresh-process
replay. Try one representative, then bounded (500) assignments with 2 through n−1
representatives. Defaults to two workers; four whole-context workers caused memory
pressure in the initial interrupted trial. Configuration-isolated resume and hashes.

Pilot v3: HC35° bp87 24→18, bp96 23→17; square115° bp119 30→16, bp107 33→19.
110→70 (36.4%); 68 endpoint classes have one representative, one has two. All12
recorded contexts pass and replay. Eighteen refit candidates were considered but
none selected: these reductions come from consolidating existing conformations.
Global table retains untested entries: 34,506→34,466; package saves111,283 bytes.
Square bp119 labels5/21 and13/29 require two retained shapes under this tested
assignment; not proof of a global minimum across all possible joint refits.

Full sweep completed December 3: all1,230 redundant configurations independently
replayed;34,506→22,736 conformers;144,782,536→110,543,106 bytes (34,239,430 saved).
All3,512 changed recorded whole-model contexts pass. Independent package audit
preserves46,650 aliases and22,718 endpoint/chemistry classes. Native original-auditor
spot checks pass8 configurations/23 contexts.22,700 classes retain one representative,
18 retain two; only10 selected replacements are prior refits. No minimum proof.
Evidence: `.development-artifacts/corner-representative-full-20261203/`.
Exact diagnostic incremental contact/piercing audit and per-case metadata partitions
are frozen in `acceleration-v6/`; receipts preserve previous adapter versions.

### Deferred: joint refinement of 18 remaining classes

User explicitly deferred this work. All18 are square lattice; singleton trials
encountered clashes in18 classes and piercing in12, without bond/angle failures.
None had refitted candidates in this consolidation pass. Potential future work:
optimize one shared conformation jointly against all recorded contexts, starting
from both retained solutions and constrained intermediate seeds. Jointly refine
interacting classes where necessary; retain endpoints, topology, duplex support,
unchanged geometry outside selection, all existing validation gates and replay.
Two retained representatives are a bounded-search result, not proof that two are
necessary. Do not start another refitting sweep merely to support visualization.

### Experimental Help phase viewer

Bundle-context follow-up: defaultHC6HB and square2×3 window of the recorded4×4
model; no standalone2×3 validation claim. `export_corner_bundle_context.py`
extracts savedC1′ arm coordinates, checks contacts with seam endpoint positions,
and records source/output hashes.50 additional packets support full/8/16/32bp
arms and fractional bp scrubbing. The camera stays fixed during scrub/play;
topology-incompatible seam/arm transitions switch to saved coordinates. Original
visible labels retained; no new molecular candidate or refitting sweep.
Validation:6 frontend tests,2 context-extraction tests and real-menu browser
check pass; HC6HB90° and square2×3-window115° visually inspected. Test scratch
and Playwright output removed and independently checked absent. Follow-up
main.js delta0. Receipt: `bundle-context-ui-verification.json` in full-run root.


Help → Experimental → Corner solutions · bp transitions. Read-only isolated
Three.js viewer of verified representative endpoints/inserts in original donor
world coordinates. Four cross-sections,25 angles (30–150°), available bend directions,
21/32 bp cases, pair selection, playback/step/scrub, previous ghost and C1′ motion.
Only identical ordered seam atom topology at adjacent bp positions is morphed;
changed topology is displayed as saved geometry. Animation is an unsolved visual
aid, never a validated interpolation trajectory or production geometry. Terminal
and insert correspondence denotes seam roles rather than persistent nucleotides.

Export: `.venv/bin/python -m scripts.export_corner_phase_viewer --root
.development-artifacts/corner-representative-full-20261203`.100 hash-checked gzip
packets and catalog under `viewer/`. Backend accepts only catalog-listed packets;
`NADOC_CORNER_PHASE_VIEWER` can locate a copied packet directory on other machines.
Missing local evidence produces an explicit unavailable state. No source designs
or application document state are modified by the viewer.
Validation:4 frontend unit tests,1 backend API test and real-menu Playwright
flow pass; screenshot visually inspected. Scoped Ruff/JS syntax/diff checks pass.
Required smoke:26 passed,2 skipped,1 assembly add-instance HTTP400 (existing
ISSUE-303 observation); no full-smoke pass claim. Actual linked-workspace cleanup
verified via `help-test-cleanup.json`. main.js wiring delta+5 lines.

## Continuity workflow — December 2, 2026

Implemented `scripts/run_corner_continuity.py` (init/run/status, four bounded
workers, interrupt/resume, immutable code/input receipts and independent replay),
`qualify_corner_continuity.py` (all-alias gates and portable SLERP recipes), and
`report_corner_continuity.py` (saved A/B images and per-junction deltas).
Initial panel: 24/24 independent neighbor-seeded refits pass; median donor distance
1.188→0.146 nm. Withheld reconstruction: 5/24 direct, 2/24 projected, 17 retained.
All five direct successes are smooth angle intervals with one recorded alias
apiece; no new-context generalization claim. Package/replay qualifies five omitted
conformers but recipe/decoder overhead increases total bytes by 26,300. Keep the
existing exact library. No production change, no fractional-interval certification.
Directional refits are alternatives, not simultaneous replacements; next-stage
selection prevents reciprocal replacement and freezes donors for resume.
Evidence: `.development-artifacts/corner-continuity-workflow-20261202/`.
Full queue supports 4,453 trials (2,348 directional refits, 2,105 holdouts); it has
not been executed. See `docs/performance/corner_template_campaign.md` and raw
`corner-continuity-workflow-2026-12-02.json` for commands, results and limits.

## Transition re-evaluation ranking — December 2, 2026

Read-only rankings now separate observed total fit RMSD from positive excess
over fixed-endpoint RMSD, independently for1 bp and5° steps.22,488 compatible
transitions;28,452 topology boundaries excluded from ordinary interpolation.
Within each lattice/step family, excess>=95th percentile or total>=99th percentile
flags1,174 review candidates;350 cohort changes get a separate provenance flag.
Excess is a heuristic, not a physical decomposition or minimum required movement.
Strongest bp excess: HC14 100° bp91→92, viewer labels5/19, fit1.214 nm vs endpoints
0.078 nm. Strongest angle excess: square4×4 bp127 65→70°, labels10/26, fit1.202 nm
vs endpoints0.179 nm. No geometry or library changes. Future compression needs
piecewise topology-compatible branches, constrained interpolation and withheld
whole-target checks; no155/160° qualification. Rankings/CSV/review:
`.development-artifacts/corner-transition-ranking-20261202/review.html`;
portable metrics: `docs/performance/raw/corner-transition-ranking-2026-12-02.json`.

## Continuity/similarity analysis — December 2, 2026

Built 2,060 fixed-endpoint-aligned distance tracks across bp phase and5° angle
steps, using the native/repaired final small/large donor placements. Matrices
separate endpoint RMSD from flexible-atom RMSD; mismatched ordered atom/insert
topology is masked. Of25,500 adjacent-bp comparisons,14,163 change topology;
of25,440 adjacent-angle comparisons,14,289 change topology. Different topology
is not proof of a physical bifurcation. No155/160° data exist in this corpus.

12,875 comparable three-point windows ranked for excursions beyond endpoint
movement. Five existing same-endpoint alternatives reduce mean bp-neighbor fit
RMSD by52–63%: HC30° phase8 labels4/18; HC35° phase18 labels11/25 and phase14
labels2/8; square55° phase10 labels7/23; square50° phase19 labels15/31. All five
substitutions independently pass isolated/whole-model clash, piercing and
chemical gates, preserving all outside atoms/bonds; exact fresh-process replay.
All2060 matrices structurally checked;80 independent scipy alignment samples
agree within1.23e-15 nm. Existing libraries unchanged. Similarity candidates
are not proof of lower energy or approval to replace production solutions.
Evidence: `.development-artifacts/corner-similarity-20261202/review.html`;
portable metrics: `docs/performance/raw/corner-continuity-2026-12-02.json`.

## Compact library qualification — December 2, 2026

Isolated full-library normalization/deduplication: 46,650 placements → 34,506
conformations across 22,718 endpoint classes. Numeric NPZ bytes 226,183,302 →
142,639,766 (36.94% less); raw coordinate bytes 210,342,720 → 135,327,840.
All original anchor/fit coordinates round-trip under proper rigid transforms
within 6.62e-14 nm. Fresh process reopens original source tables and independently
regenerates exact and capped-three tables. Capped-three saves only three more
conformations, so exact retains all alternatives (11,817 singleton classes,
10,017 with2, 882 with3, one with4, one with5). Both reciprocal strands stay coupled.

52 before/exact/capped-three cases independently replay: 12 known contexts all
pass lookup-only; 40 leave-one-cross-section-out cases give14 lookup-only passes
and26 explicit misses in every variant (188/400 interfaces matched). No repair
trials needed for complete hits; incomplete hits not silently filled by native
fitting. Held-out targets excluded from donor training, including mixed entries
and conservatively tainted repaired donors. Five angles30/60/90/120/150,
first/last phases, both HC6↔14 and square4↔16 directions. No new cross-section
families or all1325 whole-model revalidation claimed. Selected exact preserves
sample outcomes; all fully constructed models pass unchanged defect gates.
Evidence/library/loader: `.development-artifacts/corner-compact-20261202/`;
portable before/after results: `docs/performance/raw/corner-library-compaction-2026-12-02.json`.
No production provider/table changed. Compaction does not fix missing endpoint classes.

## Remaining campaign gaps resolved — December 2, 2026

All remaining 85 cases now pass and replay exactly: 14 HC extraction errors,
67 HC large-input rejections and 4 square residual geometry failures. The 81 HC
cases reuse the recorded longer donors (378/350 bp), retaining at least 86 bp
on either side after clearance; angles/cut positions/phases remain unchanged.
Unchanged frozen fitter and original budget suffice for HC (70 cases repaired,
92 small + 212 large trials). Square inputs remain unchanged; expanded search
uses 24 starts, 6 rounds, maxiter1600 (10 small + 20 large + 8 mixed trials).
All small/large/mixed final checks pass with zero clashes/piercings. Four workers,
one numerical thread each; square and HC runs serialized, both exit0. Exact
fresh-process replay and completion hashes independently verified. Final
combined coverage is 1325/1325 across explicit donor/runtime cohorts: original
1226, prior support14, current85. This is not universal transfer or production
promotion; arbitrary azimuths, sequences and cross-sections remain unqualified.
Evidence: `.development-artifacts/corner-remaining-85-20261202/` with executable
preparation/runner/collector and combined-coverage.json/.csv. Portable metrics:
`docs/performance/raw/corner-coverage-resolution-2026-12-02.json`.

## Duplex-support follow-up — December 2, 2026

Resolved all 14 HC preparation errors in a separate diagnostic cohort. Native
recorded strand-end-resize adds 84 bp below and 126 bp above the original span:
378 bp small / 350 bp large donors, with original histories preserved. Same
corner angles, positions and phases; original axis/phase agreement within 1e-12.
Saved histories independently replay. Minimum retained duplex on either cleared
side: 115 bp. All 14 pass small/large/mixed coverage and exact replay with zero
final clashes/piercings. Ten cases needed local repair (15 small / 31 large
trials). Unchanged frozen fitter/checks, 2 workers / 1 numeric thread.
Original campaign remains unchanged; the other 85 gaps were subsequently
resolved in the separate cohort documented above. Evidence and executable recipe:
`.development-artifacts/corner-duplex-support-14-20261202/resolution.json`.
Coordinator completed normally; wrapper returned 143 after final summary;
all completion hashes and exact replay receipts independently checked.
Diagnostic qualification only; no production-table promotion.

## Other-PC Join integration — December 2, 2026

Fast-forwarded master63c9dc2a→ba9bdda4; preserved local fitter/campaign changes and
merged client/test fixtures. Imported whole-face Corner-style Join with0–8nt seam
bounds, bounded trim/extend, Bevel faces and replay tests.57 backend/31 frontend
tests pass, including local compiled-fitter compatibility; isolated point-picked
Corner-style Join app preview/Apply pass after fixing test selector ambiguity
(ISSUE-301). Temporary browser artifacts removed. No compiled/template provider
promotion from the experimental campaign.
Free-move classification gap remains ISSUE-302: method=corner + fixed_cluster_id
also matches free records, causing incorrect replay dispatch/provider admission.
Do not infer free-move history/Full-geometry qualification from point-picked tests.
Whole-face seams also lack seam-preserving downstream autoscaffold integration.
Local native-piercing and mixed-template issues renumbered299/300 to avoid the
other PC's already-published295/296. Evidence and pre-pull local backup under
`.development-artifacts/git-corner-join-integration-20261202/`.

## Parallel campaign continuation — December 1, 2026

`scripts/run_corner_campaign_parallel.py` coordinates four independent cases
under one campaign lock and the existing8GiB validation scope. Prepared frozen
`run-sweep.sh` uses4 workers/1 numerical thread each, retries failed cases and
archives unfinished evaluated states from a different numerical configuration.
Numerical thread changes DO alter fit trajectories:3/4 historical exact replays
failed with one thread. Fresh evaluation + same-configuration replay qualified
all4 cases;117.77s batch vs340.76s historical serial totals (~2.89×). Four focused
coordination/cancellation tests pass. Original-thread parallel replay reproduced
all4 historical fits, but oversubscription cost172.25s for replay alone.
New case `execution-context.json` is sealed into completion and points to a source-
archived orchestration receipt; old completed cases stay unchanged. Use per-case
recorded thread environment for future replay. Details in
`docs/performance/corner_template_campaign.md`. Serial sweep was interrupted to
qualify this change; the updated launcher is ready for the user to resume.

## Unattended template campaign — November 30, 2026

CLI `scripts.run_corner_template_campaign` (`init/run/status/replay`), case worker
`scripts.corner_template_case`, and `experiments.corner_campaign_{io,repair}` now
implement serial, bounded, checkpointed enumeration/repair with exact fresh-process
replay before catalog admission. Defaults:30–150° every5°,21HC/32square phases,
direction0°, existing small/large families, both reciprocal seams (1325 cases).
Native failures and mixed failures both receive compatible selection then joint
local refitting; failed trials and unchanged surroundings are recorded. Known
plane-intersection rejections are per-input results (HC platform150° cut98 is one),
not automatic fitting success or permission to shift/extend the source. Other
usable donors continue. No production tables or geometry gates changed.
Commands and limits: `docs/performance/corner_template_campaign.md`.
Validation:9 focused tests; four final smoke cases replayed exactly (both60°
cases pass, both150° cases have explicit gaps under reduced budgets). Full1325-case
manifest initialized at `.development-artifacts/corner-template-campaign-5deg/`;
full sweep not launched. Final evidence `.development-artifacts/corner-campaign-final-smoke/`.


## One-case repair pilot — November 30, 2026

Square 4×4, 60°, direction0°, cut114: stored-donor replacement and independent
paired-strand joint refitting each remove all6 clashes/2 piercings on trial1.
Only H2–H18 and H10–H26 move (220 allowed atoms);14/16 paired templates and
all other coordinates remain exact. Same large-donor variant serves both sites.
All isolated and whole-model screens pass; native/baseline/trials and verdicts
independently replay exactly. Focused selection test:1 pass. Joint refit3.094s,
both groups hit800 iterations (not optimizer convergence); stored application
0.215ms. Timings exclude validation/search/copy/rendering. One case only;
ISSUE-300 remains open. No production promotion. Diagnostic process, views and
per-site deltas: `.development-artifacts/corner-repair-pilot-20261130/`.
Master metrics: `docs/performance/operations.md`.

## 15° angle expansion — November 30, 2026

Complete and independently replayed. Same expanded session A/B
grant, direction0°, angles45/60/75/90°, all21HC and32square phases:212 cases,
424 native models and156 mixed candidates. Both reciprocal seams are isolated
as full templates; all native/mixed models also receive full-geometry clash and
piercing checks with exact atom/bond/ring and strand/template membership records.
Four focused audit/parity tests pass.

Small/large/mixed passing counts by angle:
HC:20/17/17,21/17/17,17/10/10,11/5/5 (each out of21).
Square:32/31/19,32/29/20,32/30/23,29/18/13 (each out of32).
There are32 mixing-induced failures despite clean native donors AND every
isolated template passing:111 severe contacts and32 piercing events, including
inter-template and template-to-rest interactions. Whole-target checks are
mandatory.73 native models fail,70 with ring piercings (categories overlap).
No repairs, production table updates, geometry locks or source edits.

Full-model native/lookup median timings are about2.2–3.4s /0.65–1.27s; validation
and rendering excluded, one sample per phase, unequal admission subsets, not a
paired speedup or interactive-frame benchmark. Scope remains the existing donor
chemistry, HC6HB/platform14HB and square2×2/4×4; arbitrary directions/designs
are unqualified. Evidence `.development-artifacts/corner-angle-library-20261130/`;
master coverage/timing table `docs/performance/operations.md`. All212 cases
replay exact coordinates/verdicts. Eight diagnostic tables retain3328 screened
placements (1100HC,2228square), with donor grouping and helix polarity; extraction
and reopening replay exactly. All2398 selected placement transforms reproduce
copied coordinates exactly.25 review figures/241 links load without browser errors;
chemical-defect details replay too. All6638 local-template audits cross-check
against580 full models; the focused serial-remapping control passes. Native failures extend ISSUE-299; mixing
failures are ISSUE-300. These counts are placements, not unique endpoint classes.
The new angles qualify tested phase cases/composition, not new exhaustive +period
transfers (the latter remain the60° pilot). Runner:
`scripts.run_corner_angle_campaign_fast`; table export:
`scripts.export_corner_angle_tables`. Both support independent `--replay`.

## Complete phase library pilot — November 30, 2026

User explicitly expanded the A/B grant to HC6HB/platform and square donor families,
21/32 cut phases, stored angles/directions and isolated transfer/repair. Completed
pilot:60° angle, bend direction0°, native HC6HB cuts84–104 and square2×2 cuts100–131.
All21+32 native whole-bundle screens pass without repair. Both reciprocal strand
seams and both helix polarities are included. Independent and coherent lookup
transfers by+21/+32bp all pass with minimizers disabled. Numeric diagnostic tables
contain126 HC and128 square paired placements (not production tables).

Pooling all phases still matches6/14 platform pairs and8/16 square4×4 pairs at
every phase. At HCcut84 and squarecut100, adding a clean larger donor supplies
eight missing endpoint classes each; old/new mixed placements and coherent donor
placements both pass. Mixed geometry differs from native by up to0.376/0.490nm,
fixed atoms exact. This does not qualify every larger-bundle phase or all designs.

Explicit helix-polarity census:3 distinct configurations per plane-phase/polarity
in6HB,2 in square2×2. Actual tip-phase/polarity/chemistry keys also have3 HC and1
square ambiguities when the plane moves without changing trimmed tip indices.
Periodic indexing is valid; reusable templates still require endpoint geometry
and insert topology. All53 phase cases,53 pooled cases and2 extensions independently
replay exactly. Seven focused endpoint tests pass; seven review figures load with
zero browser errors. No physics qualification or production promotion.
Evidence/review: `.development-artifacts/corner-phase-library-20261130/review.html`;
tables, source archive,159 recorded inputs and per-junction metrics accompany it.
Master coverage index: `docs/performance/operations.md`. The earlier square/HC
production and archived-table inventories below remain unchanged.

## Fused warm callbacks — November 30, 2026

`corner_closure_math.objective_local/objective_finish` fuse existing arithmetic;
single-entry native argument containers are prepared lazily on the first
objective call. No changes to rotations, seeds, stopping rules or objective
reference coordinates. `scripts.benchmark_corner_fusion` compares the original
split callback against current production on recorded/replayed 6HB candidates.
24 balanced warm pairs (plane bp84–87) saved median13.3ms/1.15% per pair;
posed-display medians1147.9→1135.5ms. Exact display hashes in every pair.
This modest result does not achieve interactive solved previews.
14 math/trajectory/full-model checks passed, plus4 cache/dependency and2
placement-isolation checks. All4 historical frozen atom comparisons still fail
with both callbacks (existing ISSUE-292); fixtures were not changed.
Master metrics/raw evidence: `docs/performance/operations.md`.
The user subsequently granted “A/B testing authorized for corner plane movement
testing.” Direct donor84→85/86/87 tests of isolated aligned initial guesses failed:
fresh/warm ring piercings0/1,0/2,1/2; no useful speedup (909/906,1120/1156,
1076/1082ms whole-model medians). First-pass compatible transfers11/12,10/12,
10/12; incompatible atom/connectivity signatures fall back. Objective reference,
tolerances and second pass unchanged. New piercings in all three cases; native
+3bp has its own piercing (ISSUE-299). Only9/24 native component solves report
convergence per case; warm9/24,7/24,8/24. Do not promote this method.
Independent process exactly regenerated all coordinates/diagnostics, native
baseline and input feature histories; fixed atoms exact. Evidence/review:
`.development-artifacts/corner-plane-warm-start-20261130-v2/review.html`.
Experimental code lives in `experiments/corner_warm_start.py`; production does
not import it. Full recipes, source archive and numeric deltas accompany review.

## Compiled-code preparation measurements — November 30, 2026

Production Corner already uses Numba machine code. Read-only profiling of the
saved HC platform part `a60-d0-bp70.nadoc` found first-use compilation dominating
posed display: 13.7 s within 18.2 s profiled. Three unprofiled fresh-process pairs
using private empty/prepared code caches measured median 12.598 s versus 2.905 s,
with exact display hashes and unchanged source files. These are code-readiness
measurements, not warm solver or full Apply/preview latency.
`scripts.prepare_corner_kernels.py` exercises the existing production path before
interaction; use the same runtime/cache location as the backend. It writes no
structures, changes no molecular equations and does not promote experimental
providers. `scripts.benchmark_corner_compilation.py` reproduces the isolated
cache comparison with failure-safe temporary cleanup. Master table/evidence:
`docs/performance/operations.md`. Desktop packaging/startup integration unchanged.

## Full square-wheel first draft — November 30, 2026

Local part: `workspace/Torsion/Wheels/Square wheel - p8064 first draft.nadoc`.
A fresh native construction combines four 160-bp/90° rim arcs (mean radius
34.021 nm), four straight 2×3 spokes, and a perpendicular 24-helix shaft.
Original visible shaft labels 0, 4, 22, 28, 31, 27, 9 and 3 were removed after
label ordering was frozen. Eight Corner Join attachments preserve the mirrored
shaft gaps and rear staple-only connections. One scaffold has **7,363 physical
nt = 7,254 rail bases + 109 junction inserts**; all rail bases are complemented.
The sole scaffold nick is on H12 between bp7/8, away from the socket plane.
There are 193 staples (6–96 nt; two under12, ten under18), no unknown rail bases.

Final native atom screen: zero junction/cross-component clashes below0.08 nm,
zero ring piercings, maximum seam bond0.182294143 nm. The74 remaining close
contacts are within components. All14,573 backbone bonds have geometry; none
exceeds the1.2 nm O5 envelope. The136 explicit component seams map to48rim/spoke,
40shaft/spoke and48rim continuations. Raw forced-interhelix fraction64.4372%
(including inserted seam edges) is retained and explained by an exact-design
corner-motif review, not suppressed. Guard publication independently replayed
all1,104 native operations. Saved-file front/oblique app views passed a rendered
pixel check (off-screen negative0; positive65,220/56,244 colorful pixels), with
no page errors and verified session cleanup. Independent saved/reopened replay also passed all 1,104 operations, with no
pending crossovers or topology errors. Final saved-file audit/evidence:
`.development-artifacts/square-wheel-full-20261130/`.

This is an unrelaxed routing draft, not a torque-tested winner.701p8064 bases
remain unallocated; explicit native sequence/junction edits map its prefix
through inserts because generic scaffold assignment/counting omits them (see
`project_strand_sequence_edit.md`). Two shaft face groups use exchanged rails;
same-direction neighboring rails cannot use ordinary antiparallel crossovers,
so their global continuity through spokes/rim is not proof of uniform shaft
stiffness. Sequence-budget completion, short staples, rear bridge length and
shaft coupling remain review/optimization work. No simulation was launched.

## Experimental Corner Join — November 29, 2026

Join now has a Method dropdown: Standard or Experimental Corner Join. The latter
is a versioned `cluster-join` method for an already routed perpendicular interface,
with fixed/moving whole-cluster selectors and a 0–1 nm outward shift (default 0.2).
It derives miter half-spaces from native posed axes and rigid-residue support,
retains existing directed staple attachments, restores an unambiguously paired
opened scaffold seam, trims duplex ends, and chooses the shortest 1–8-base insert
passing the native bridge screen. M13mp18/complementary sequences are reassigned.
Version 1 requires top-level clusters and low-bp moving tips. Unsupported or
ambiguous interfaces fail before mutation; this is not a general arbitrary-angle
join planner. The recorded feature replays the same native routing algorithm.

Only seam IDs owned by a recorded Corner Join enter the existing approved Corner
atom pipeline. Preview checks final atoms before enabling Apply; ordinary Join
and explicit physical-coordinate overrides keep their existing paths. The narrow
socket retains H8/H9 staple attachments to H3 at bp48/47, eight realized bracketing
interlayer crossover edges, and one scaffold: 38 insert bases, zero join contacts
below 0.08 nm, zero ring piercings, maximum seam covalent bond 0.17521 nm. There
remain 35 intrabundle contacts. Matched 200 pN·nm screens subsequently measured
21° late-hold T departure in positive loading and44° in reverse: improved but
not within the exploratory30° criterion in both directions. Evidence:
`.development-artifacts/t-joint-corner-torque-20261129/REPORT.txt`.

At the user’s request, all session T designs and their provenance now live in
local-only `workspace/Torsion/T-Shapes/`; the five beam references and provenance
are in `workspace/Torsion/Basic Beams/`. Library moves remapped managed job sources.
Preserve the user’s later scaffold/staple nick edits when iterating. Native
Nick/Ligate can clear strand sequences; restore the prior per-site bases through
recorded sequence operations before simulation. Refinement evidence is
`.development-artifacts/torsion-refinement-20261129/`. Latest end-clamp evidence is
`.development-artifacts/torsion-end-clamps-20261129/RESULTS.txt`: seven paired
positions per horizontal helix end (168 anchors),13 completed screens. Prefer
matched-checkpoint comparisons: fresh end-only MC/MD introduced pre-load
mispairing. With identical old checkpoints and only anchors changed, crossbar
pairing stays~99%, but reverse200pN nm local corner deviations are36–52°.
No validated stable-T winner; shorter-H3 has good pairing but directional
hysteresis. Distinguish geometric corner opening from full3D pose departure.

Validation also exposed pre-existing frozen Corner atom mismatches (ISSUE-292),
reproduced with the unchanged Git selector. Do not refresh those goldens without
the separate geometry review required by CLAUDE.md.

## Opposed shaft socket correction — November 30, 2026

The user corrected the stepped prototype: H10/H16 must have local gaps, with
H32/H33 at their lower ends and H36/H37 at their upper ends; middle H34/H35
attach by staples to intact H11/H17. The user explicitly authorized redesigning
spoke scaffold/staple rail assignments for valid 5′–3′ connectivity.

`workspace/Torsion/Wheels/Square wheel - opposed shaft socket.nadoc` implements
this as a fresh native construction: one scaffold, 116 staples, 145 replayable
commands. H10/H16 retain bp -8..37 and 57..98 (gap 38..56); H11/H17 retain
-3..103. H36/H37 use exchanged rail assignments. An added ordinary scaffold
switch at bp63/64 couples the upper gap segment into the shaft scaffold.
H34/H35 retain their scaffold return cap at bp95. Their staple attachments use
H11 bp48 (3 inserts) and H17 bp42 (4 inserts), selected from a bounded nick-site
screen. Four outer corners have both scaffold and staple seams, 2–3 inserts each.
Total 27 inserts across 10 seams. Zero join clashes or ring piercings; maximum
seam chemical bond 0.160001 nm. 130 other native close contacts remain. All8078
backbone edges were measured, none above1.2nm O5 envelope; forced interhelix
edges37/372 (9.946%). Guard publication and saved/reopened replay passed.
This supersedes the single-sided stepped socket. The earlier circular layout remains
unrouted; the separate full-wheel draft is described above.

Corner Join version3 adds an explicit `preserve_scaffold_caps` checkbox. It
preserves a moving scaffold cap only when the native strand traversal and an
ordinary crossover record establish that cap; the associated staple-only seam
uses the existing approved Corner geometry provider. Version1/2 behavior remains
available; unversioned historical commands still replay version1. New requests
default to3. No atom provider or phase constants changed. Preview now measures
zero-insert O3′–P seams too; these have no insertion atom IDs and were previously
omitted from the maximum seam-bond metric. The direct middle links (2.01/3.73nm)
were rejected before publication, despite the old report's apparent pass.

Autocrossover staple coverage now excludes scaffold rails. This fixes scaffold
fragmentation when a user exchanges scaffold/staple assignments from lattice
parity. Reassigned staple rails still need explicit native routing; this change
does not claim generalized automatic routing of both rail conventions.
Evidence: `.development-artifacts/square-wheel-opposed-20261130/`.
Live app file-open and cap-preservation Preview/Apply/Undo/Redo passed.18 focused
backend and25 frontend checks passed. All4084 scaffold rail bases are paired.
Staple-length optimization remains:20 strands below12 duplex bases, range3..81;
a native Auto Merge trial made no improvement and was not published.

## Stepped perpendicular shaft socket — November 30, 2026

Corner Join version 2 accepts either terminal end of the moving helices and
requires one scaffold through the selected interface, allowing unrelated scaffold
components elsewhere. Saved commands lacking `algorithm_version` replay version 1;
new requests now default to 3 (see the cap-preservation extension above). The atom provider and locked phase constants are unchanged.

The user retained 2x3 spokes and authorized an asymmetric stepped shaft socket.
Local prototype: `workspace/Torsion/Wheels/Square wheel - stepped shaft socket prototype.nadoc`.
It uses a 32-helix square-lattice shaft (6x6 minus four corners), six spoke helices,
three successive socket depths, one scaffold, 108 staples, and 12 paired corner
seams containing 34 inserted bases total. Preparing the tips required opening
ordinary staple crossovers and ligating nearby rail nicks before miter trimming.
One ordinary paired scaffold switch was removed and return caps rerouted to keep
one scaffold. All edits are recorded user-facing commands (211 feature rows).
At 0.4 nm outward shift: zero join clashes, zero ring piercings, maximum seam
chemical bond 0.167440 nm; 101 other native contacts remain. All 7451 realized
backbone edges were measured, none above the 1.2 nm O5 envelope; forced edges are
46/330 interhelix (13.94%). Guard publication and saved/reopened replay passed.
This is a single-face socket prototype, not a completed wheel or torque result.
Four-face routing and interaction of neighboring shaft pockets remain unverified.
The separate rounded-shaft wheel layout has 20 commands and is still unrouted.
Evidence: `.development-artifacts/square-wheel-integration-20261129/`.
Live app file-open and version-2 Preview/Apply/Undo/Redo passed; temporary sessions
were removed and the saved source was unchanged by the edit check. Focused scope
tests (2) and existing Corner Join tests (4) passed; no broader-suite claim.

## Radial 18HB transfer probe — November 28, 2026

Native 168-bp radial cross-section matches the established 18hb fixture's three
six-helix rings. Tested corners45/60/90, directions0/30, cuts84/70 against unchanged
HC tables (new radial sources excluded from lookup inputs). At cut84 coverage is
10/18 (direction0) and12/18 (30) at every sampled angle. At cut70 the expanded
platform table matches18/18 and all6 whole-model screens pass with minimizers
disabled; no complete18HB donor exists, so the selector reports its independent-
pair fallback honestly. This demonstrates actual transfer beyond a donor width.

At60°, coherent six-helix groups (visible labels0–5,6–11,12–17): cut84/d0 none;
cut84/d30 labels6–11; cut70/d0 labels12–17; cut70/d30 allthree. Best disjoint
adjacent2HB matches per ring, considering both alternating partitions, respectively
2/2/1,1/3/1,2/2/3,3/3/3. Exact anchors/chemical topology do not mean identical
native fitted coordinates. All14 cut84 missing seams reject both unchanged seeds
and0–8bp paired retreats (1,134 combinations) at0.05nm/5° tolerance. No seed
convergence speed claim. 6HB-only table has zero cut70 matches; platform donors
supply them. No new table or production provider was installed.

Native90°/direction0 has ring piercing at both cuts; native90°/direction30/cut70
also has contact/piercing. Existing lookup passes both90° cut70 cases. Median
cut70 native build8.15s vs lookup2.58s plus3.86s screen; warm process, cold geometry
caches, not cold UI. Shared `Corner Studies/HC Radial 18HB/` holds two native60°
cut84 parts with complete saved/reopened audits and two replayed public journals.
Local evidence/CSV/coverage plot: `.development-artifacts/hc-radial-18/`.
Three focused radial authoring/coherence tests pass; input table hashes are unchanged.

## HC lookup and platform transfer — November 28, 2026

Shared `Corner Studies/HC Lookup/` contains 42 independently replayed public
Review Corner Placement donors: 20 native 168-bp 6HB cases (45–90° every5°, cut84,
directions0/30), 20 cases derived from the actual 140-bp `Honeycomb_platform.nadoc`
(cut70, same angles/directions), and 60°/direction90°/cut70 probes for both.
The platform is three edge-sharing 6HB units, 14 helices; its native bundle-create
history and original file are preserved. Numeric tables contain126 isolated6HB
placements/104 endpoint buckets and420 expanded placements/324 buckets.
The original120-entry probe inputs are archived byte-for-byte in table-initial-6hb.
Source catalogs preserve process/coordinate hashes and have zero oxDNA receipts.

Endpoint classes per angle: 6HB direction0→6, direction30→4; platform direction0→14,
direction30→8. Both direction90 probes have4. At cut84 the6HB-only table covers
6/14 platform pairs in direction0 and8/14 in direction30 at every angle; cut70
has no matches for either family. All other30° direction probes at angle60 miss
the original0/30 table under the current chemical/direction-preserving matcher.
Geometric60° symmetry does not establish atomic phase equivalence. A bounded
0–8bp inward search evaluated1,134 endpoint combinations across14 missing pairs
at60°/cut84 and found no exact or exploratory0.05nm/5° seed matches.

All20 initial6HB lookup assemblies pass. Expanded independent-pair lookup passes
17/20 platform cases;65/70/75° direction30 produce ring piercing (75° also contact).
Even the clean6HB60°/direction90 donor fails when its equivalent local fits are
mixed. `experiments/honeycomb_context_lookup.py` adds isolated coherent selection:
one complete donor, bijective seam mapping, one common proper rigid transform.
All20 platform cases and both90° probes then pass with minimizers disabled.
This is exact complete-layout reuse, not unrestricted interchangeable6HB motifs.
An18-helix four-unit holdout at60°/cut70 matches14/18 in direction0,0/18 in30,
and18/18 in90 but the latter assembled placement has contacts/piercing.

Five native platform donors required recorded repairs:80°/30° (2 piercings),
85°/0° (2),85°/30° (1),90°/0° (1),90°/30° (2). Fifteen deterministic trials remove
all8; final donor screens and independent replay pass. Repaired coordinates
remain isolated; no atomistic override or private feature is attached to a part.
No HC table/selector was enabled in the production display/export provider.

Warm-process/cold-geometry-cache model medians:6HB0°2.65→0.66s,6HB30°2.33→0.62s;
platform0°6.68→1.93s and30°6.78→1.84s with coherent selection. Platform screening
adds~3.1s. These exclude startup/file/UI; the<5s cold goal remains unmet.
Detailed positive/negative results, CSV, timing/repair plots and reproduction
runners stay in `.development-artifacts/hc-corner-lookup/`; shared README.txt
documents scope and provenance. No physical simulation qualification is claimed.

Publication: 21 native 6HB and 16 native platform parts have complete saved/reopened
process audits; five defective native platform sources remain withheld. All42
public review journals retain the repaired candidates separately. Generation
metadata uses the real document-metadata command. Platform native Save As includes
loadout snapshot identity migration and portable revision evidence; the unchanged
route logic was extracted into `backend/api/part_save_identity.py` for reuse.
Study publication fixes gzip timestamps so inspection/publish bytes are repeatable;
a regression test separates the two clocks. Focused coverage:3 source/publication,
3 coherent-selection,7 loadout-save and19 identity-API tests pass (32 total).
No cold UI or physical simulation verification; changes remain local/uncommitted.

## Shared library and HC 6HB series — November 28, 2026

Corner implementation synchronized in commit `650367fc`. Shared artifacts now live
under `workspace/Shared Designs/Corner Studies/`: eight original square native
parts, ten native HC 6HB parts (45–90° every 5°, 168 bp, cut84, direction0), and
128 archived files covering all 113 prior fast-fit/lookup review journals and
three compiled lookup versions. Historical candidate/provider hashes remain
unchanged; archived reviews are not fresh provider or physical certifications.
The runtime square table remains separately packaged in `backend/library/`.

All ten HC native models pass contact, ring, covalent-bond and bridge-angle
screens. Full backbone review is complete with zero edges above 1.2 nm; every
forced record maps to one of twelve intentional Corner seams. Guarded publication
and independent reopened replay pass. Six direction-preserving endpoint motifs
per angle have no exact within-angle matches (closest residual 0.132–0.438 nm).
Every 5° interval changes at least two motif tip/insert combinations; 60→65°
changes five of six. Side/polarity permutations remain untested; bounded endpoint
retreats are covered in the HC lookup follow-up above. Do not treat equal insert
lengths as a reusable HC placement.
Native fit timing is 2.27–3.32 s in a sequential warm study, not cold UI latency.
See the shared HC README and analysis.json. No HC source was added to runtime
lookup; no simulation was run. `scripts/study_honeycomb_corner_series.py` records
native construction and pauses for actual evidence inspection before publication.

Original square full-document receipts became stale after saving. Preserve them
in `review/`; fresh exact-file reviews are in `review-current/`. All square
construction replays and native geometry screens pass. `publication-audit.json`
records clean-commit guard checks for all 18 shared parts. Development audit
scratch/evidence remains local under `.development-artifacts/corner-sync-20261128`.

## Background Corner completion — November 28, 2026

Apply now commits native topology/history and provisional base-level display
before molecular lookup/fitting and screening finish. One bounded low-priority
worker reports through a nonmodal spinner; exact-compatible table results arrive
before full screening, misses use native fitting, and unresolved checks remain
visible with Retry. Content/provider/table keys, frontend revision checks and
active-preview deferral prevent stale geometry from replacing edits. The local
cache persists checked models/display without changing part histories; native
geometry exports and new native simulation inputs wait for a checked design.
No oxDNA qualification is claimed. The straight/unfolded illustration is not the
posed-model screening target.

The actual 2x3 browser flow passed at 80° (lookup) and 82° (native search), including
a metadata edit during background work. Latest Apply-to-popup-close times were
5.14/5.05 s from the actual Apply click; checked-result-visible times were
20.92/43.10 s. **The five-second
cold goal is not met.** 44 focused backend and 63 frontend tests passed, including
replay, undo/redo, cache/model identity and stale/active-preview handling. All 29
UI smoke checks pass. ISSUE-278 (null geometry while searching) was fixed and the
off-table app case rerun successfully. All owned scratch roots were removed. See
[completion contract and measurements](../docs/corner_background_completion.md).

## Persistent display reuse — November 28, 2026

Full geometry GETs and full embedded mutation responses now automatically retain
exact display payloads in a bounded local SQLite cache. Matching reopens survive
server restarts without reconstructing Corner geometry. The cache includes posed
and straight output, keys design inputs/request options/provider source, and
never stores validation verdicts or changes `.nadoc` history. New geometry,
provider changes and first opens on another computer still calculate normally;
partial updates retain their existing path. Eleven focused backend tests and the
isolated browser reopen check pass (48.53 s first open, 10.70 s cached in
software-rendered Chromium; identical geometry/axes). This is not yet instant. See the
[persistence contract](../docs/corner_cold_load_performance.md#persistent-display-reuse--november-28-2026).

## Cold opening investigation — November 27, 2026

Opening `corner_test.nadoc` spends its time generating both posed and straight
Corner projections, not parsing the file. Exact compiled closure arithmetic,
expanding local environment/candidate lists, batched finite-difference seed
evaluations and indexed seam components reduce unprofiled combined generation
from 43.94 s to 20.6–22.3 s serially on the measured source. Bounded two-process
posed/straight projection in the file-load route lowers fresh-process generation
to 13.40 s (14.23 s including imports/setup), with vectorized clash cell indexing.
Warm requests spawn no workers; worker transport limits fall back to local
geometry. The follow-up worker/clash/approved-atom selection passes 12 tests.
The subsequent compiled atom-stamping, candidate-only bond exclusion, solver
bookkeeping and cost-only seed pass measures 13.21 s (14.24 s with imports/setup)
from isolated staged source: no material further end-to-end gain is established.
30 focused tests pass both in the worktree and without unrelated workspace edits.
Both complete display outputs
compare exactly with the captured original provider. 21 focused tests pass,
including approved atoms, exact numerical contracts and dependency/cache reuse.
The five-second cold target remains unmet; first-ever machine-code compilation
adds latency. Truncating to 100 iterations changed sampled posed atoms by up to
0.120 nm and was not adopted. MagicDNA's oxDNA-calibrated vertex model is a
potential separate model; retrieved supplementary Data S1 contains sequences,
not a relaxed atomistic seam library. No placement constants, authoring history,
saved designs or physical simulation paths were changed. See the
[cold-load evidence and reproduction](../docs/corner_cold_load_performance.md).

## Corner-style Join — November 28, 2026

The default Join panel method now matches complete open end faces, preserves
interior routing and fuses compatible terminal staples. Inline seam topology uses
Corner's native candidate evaluator with 0–8 nt defaults; bounded terminal edits
rank total inserts before edit magnitude. The existing molecular providers and
Corner-only ownership remain unchanged. Saved paired-flexible history retains its
old method. The intended workflow is pre-autoscaffold; dedicated post-autoscaffold
guards remain deferred. Unequal/ambiguous faces, missing paired termini and closed
strand cycles are refused. See `docs/cluster_join.md` for limits.

## Bevel tool — November 27, 2026

User scope: remove material beyond a plane, leaving mismatched/open scaffold and
staple ends. Autoscaffold repairs are a separate session; eventual MagicDNA-style
connections between bevel-ended bundles now have an initial flexible Join path
(November 27): occupied cut termini, current bevel normals, per-bridge nucleotide
bounds, preserved staples and explicit face inputs for independent Join replay.
The user authorized bounded terminal changes on November 28. The separate
end-to-end method now trims/extends paired open scaffold/staple termini, preserves
the requested pose and locally splices all four directed flexible bridges.
Default trim/extension bounds are 8 bp each (0–32); missing complementary
termini and protected topology are refused. It uses existing molecular providers,
not Corner seam identities or MagicDNA zero-nt staple fusion.
Validation: 21 terminal-method tests and 18 existing Join constraint/free-mode
regressions pass; 25 focused frontend checks pass. The new method passed the
isolated app preview/Apply flow and its terminal overlays were visually inspected.
Backend checks include serialized/reopened independent replay and undo/redo.
Temporary browser workspaces, revisions, credentials and reports were removed.
No physical simulation or curved MagicDNA export qualification was performed. See `docs/cluster_join.md` and the source
audit in `docs/magicdna_interchange.md`. Corner molecular placement is unchanged.

Tools → Bevel reuses Corner's cluster picker, popup, bp/nm and angle/direction
fields. The plane uses Bend's face-drag convention: a camera-facing drag plane
and nearest sampled helix-axis station. Tab outside form controls toggles native
rotation rings. Inputs and Full preview update during both gestures. The popup
uses the shared adjacent-sidebar layout on narrow canvases to leave the plane
accessible; ordinary Tab navigation inside fields is preserved.

Creation reuses already-loaded native Full geometry in private preview buffers
and requests only current axis stations/material frames. Immediate parameter
updates do not wait for server calculation or rebuild meshes: complete residues
and bonds are masked locally, including seam inserts whose endpoints are removed. If native
geometry is unavailable, it is projected once. History editing independently
replays and projects the feature's input once; the live preview shows that stage,
with an explicit note that later features replay on Apply. Apply still uses the
real server recorder/replay with source/revision checks. The UI no longer performs
speculative Bevel preparation: the user requires the first Apply itself to be fast.
The optional prepared API remains cancellable and source-bound for other callers.

Apply latency investigation (November 27): the plane classification was cheap;
serial Full + straight geometry rebuilt the entire atom model and optimized Corner
seams. An instrumented baseline measured 0.71 s recording and 55.06 s projection.
The earlier background-preparation workaround was rejected and removed.

Current implementation records exact optimizer-query bounds, including rejected
trials, and ordered environment-coordinate fingerprints. This permits exact fit
reuse after distant deletions. A stricter whole-projection certificate requires
unchanged placement/Corner connections, contiguous strand slices, identical retained
sequence, no deletion within any queried neighbourhood, and preservation of capped
clash traversal prefixes. Unsupported or nearby cuts use the canonical calculation.
No optimizer equation, tolerance, placement constant, or approved golden changes.

Bounded, content-keyed projection and serialized display caches survive history
navigation and Save As identity changes; source/revision publication checks remain
separate. Certified deletions reuse retained native frames and recompute strand,
occupancy and terminal metadata. Returned records are isolated. Full projection
releases temporary atom models after extracting landmarks/certificates, while
ordinary atomistic consumers retain their existing cache policy. This removes
large cyclic-GC scans from subsequent Bevel edits. Edit previews request Full only,
without an unused straight-view payload.

Validation (November 27): fresh canonical Full/straight equality, approved atom
regressions, independent process verification, source immutability and cache
ownership/invalidation checks pass. Direct compact-array trimming avoids expanding
and re-transposing Full records; edit source uses the same ordinary compact format.

**ISSUE-273 remains open: the strict subsecond target is not consistently met.**
The last unprofiled complete app run on `corner_test.nadoc` measured Apply 982 ms,
undo 760 ms, redo 394 ms, editor opening 1170 ms, edit commit 1469 ms, delete 785 ms,
undo-delete 503 ms, revert 516 ms and undo-revert 588 ms. Live Full preview updates
were 3–9 ms. Straight/curved app flows passed; the Corner app flow passed independent
replay but failed the unchanged 1000 ms latency assertion. A diagnostic profiled run
located 544 ms in upstream Corner replay when opening the editor; Apply's backend
was 390 ms and edit's backend 622 ms. Profiling instrumentation was removed.

These are click/API through scene synchronization measurements; continuous software
raster is paused as in the Bend harness. Initial design loading is separate and no
Bevel candidate is prepared in the background. Unsupported seam-changing cuts,
restoring previously absent material and empty projection caches retain canonical
fallbacks; universal cold subsecond performance is not established. No fit tolerance,
geometry golden, history proof requirement or timing threshold was weakened.

Focused regression coverage: 50 backend checks across Bevel commands/live cuts,
projection equivalence, dependency/fit caches, atom-cache retention, worker
cancellation, preflight selection and Corner command-version replay; 16 frontend
checks across Bevel tool/API and deformation display synchronization passed.
`just lint` passes. `just lint-memory` retains an unrelated missing index entry for
`project_oxdna_occupancy_clouds.md`; oversized Corner chronology was moved to the
linked archive without discarding it. Current `just smoke`: 28 passed, one assembly-exit fixture timed out at 60 s while
loading/framing its assembly, before exit (the documented ISSUE-266 pattern).
No timeout was raised; the isolated workspace, reports, browser profile and
revision stores were removed and absence verified. All Bevel browser scratch
roots were likewise removed; `corner_test.nadoc` SHA-256 remains
`c8f531df79bf5086f9b3ee23deda4e7b78b015868186445947116f8586a06815`.

New commands record `_proof_version: 2`. Every occupied duplex station is
classified by its signed distance from the plane. Entire Corner wedges can be
retained or removed; curved paths may retain several intervals, splitting the
strand at every removed interval. 0° is perpendicular, tilt stays below 90°,
and direction is local azimuth. End/Start select the forward/reverse plane side.
The frame follows occupied material rather than extrapolated empty Corner axes.
Version 1 retains its original single-crossing replay semantics; the recorder
preserves the command's actual version rather than stamping the generic version.

Retained sequences, polarity, construction axes, deformation parameters and
native placements are preserved. Cut crossover/ligation records are removed;
no junctions, turnarounds or autoscaffold changes are added. Attached references,
organized parts and scoped membership needing remapping remain explicit refusals.
Direct assembly invocation still requires source-part topology ownership.
Autoscaffold and MagicDNA export compatibility have not been qualified.

`corner_test.nadoc` validation uses an isolated imported copy with a recorded
metadata rename; the original bytes are unchanged. Backend checks cut both arms,
verify retained native coordinates and independently replay the recorded process.
The live app checks Full updates at several stations, real face drags across the
corner from 60 to 140 bp and along its arm from 140 to 153 bp, Tab/ring rotation,
Apply and independent verification. Cached update samples were 2.9–5.1 ms,
excluding rasterization. Like the existing Bend
latency harness, the large-design test pauses continuous software WebGL rendering
and explicitly renders inspected views; these timings are not an FPS claim.
Straight/curved workflows also cover history edit and undo/redo. Scratch roots
are removed by the isolated launcher's failure-safe cleanup. `main.js` task LOC
Δ is 0 (existing factory wiring gains camera/canvas/controls arguments).
Focused validation passed 80 backend checks, 27 frontend checks, and all three
straight, curved, and actual corner-design app workflows.
Lint and diff checks passed. Smoke passed 28 checks and repeated the pre-existing
assembly-exit fixture timeout in `scene_harness.js:434` before teardown; its
isolated scratch root was removed and verified absent.

## Geometry explicitly approved — November 23, 2026

The user approved the demonstrated candidate: **"Geometry approved. It looks
good enough for simulations but we'll need to validate that once implemented."**
This supersedes every pending molecular-approval note below. Proceed with scoped
production integration; do not ask for that approval again. It is not proof of
simulation stability or authorization for a physical production campaign.
Keep the frozen comparison as an independent regression fixture. The assembly
shared-source versus selected-instance ownership question is still unanswered.

## Calculation profiling and exact optimizations — November 23, 2026

Routing plus native recording takes about 0.15–0.30 s for the 168 bp 6HB and
flat square benchmark. Full and undeformed molecular projections dominate.
A serial 6HB cProfile run (both projections, 28.8 s including profiler overhead)
attributes 13.2 s to seam closure, 4.8 s to initial bridge fitting, and 5.7 s to
recursive cache memory accounting. Those instrumented numbers are hotspot
evidence, not interactive latency predictions.

Corner now accelerates the seed bridge's scalar cost while retaining the native
finite-difference solver, initial guess, stopping criteria and atom scatter.
The seed uses NumPy bond powers and Python angle powers; preserving these types
retains its exact cost. Closure reuses invariant offsets/branch membership and
compiles its existing cross-product arithmetic without fastmath. Memory charging
short-circuits exact built-in scalar leaves while retaining identical charges,
array/object handling, subclass traversal and cache limits.

Paired backend measurements, including both worker projections:

| Case / cache condition | Before | After |
| --- | ---: | ---: |
| 6HB, cold geometry caches | 13.30 s | 10.13 s |
| 6HB, identical inputs | 5.99 s | 5.25 s |
| 6HB, direction changed by 15° | 11.23 s | 9.99 s |
| 1×8 square, cold geometry caches | 14.33 s | 11.26 s |
| 1×8 square, identical inputs | 7.68 s | 6.32 s |
| 1×8 square, direction changed by 15° | 15.19 s | 12.27 s |

These are single paired runs on the development machine with the numerical
compiler's disk cache already populated; they exclude HTTP and browser rendering.
Reproduce with `just validate-safe uv run python -m scripts.benchmark_corner`.
It builds through native recorded commands in disposable in-memory sessions and
checks that preview does not mutate the source; it writes only timing JSON.
The frozen geometry fixture and all solver limits remain unchanged. ISSUE-264's
1–2 s target remains open; molecular fitting is still the dominant remaining cost.

Validation: 36 focused backend checks pass, including exact scalar costs and seed
solver output, the four frozen atom cases, ordinary/physical isolation, memory
charges, worker cancellation, prepared Apply and native replay. Lint passes for
backend/tests and the benchmark; `main.js` LOC delta is zero. Both 6HB and flat
square app workflows pass through preview, Apply, undo/redo and history edit;
both applied axis displays were inspected. The combined run's square case hit
the unchanged 240 s overall limit during its last preview; the isolated rerun
passes in 3.9 minutes without code or timeout changes. Cold server previews in
these software-rendered app runs remain 15.85 s (6HB) and 18.93–19.17 s (square),
so the isolated backend improvement must not be presented as an equivalent
end-to-end browser speedup. Parameter-to-ready times were 15.74 / 20.54 s in the
combined run. All test parts, revision stores, reports, sessions, scratch and
isolated credentials were verified absent after both runs. No broader suite or
physical simulation was run for this pure calculation optimization.

## Preview publication and cropped axis correction — November 23, 2026

Apply now consumes the exact native candidate evaluated for Full preview. The
server retains its real recorded/replayed history, validation and both geometry
projections under a single-use token bound to the document/session, source object,
revision, feature selection, inputs and host policy. Publication uses the normal
undoable replacement transaction; no fitting, routing or command replay is repeated.
The cache is limited to four entries / 96 MiB serialized total and expires tokens
after 15 minutes. Direct API authoring without a preview still uses native commands.

Full and undeformed-view projections run independently in two bounded disposable
workers so preparing the complete handoff does not serialize their numerical fits.
Both are reaped on cancellation. Their output matches the unchanged serial native
providers. This is software performance work, not a molecular geometry change.
The existing editor save hold drains pending acknowledgements before source capture
and defers autosave during the interaction; publication source guards remain strict.

Curved axis tubes now honor even a single occupied domain. Corner's retained full
indexed paths remain available for frame evaluation, while the visible axis stops
at the actual domain boundaries. No helix path, base position or topology is changed.
Issues 268–270 track these corrections. Nine selected backend tests and 59 frontend
checks pass, including exact equality with the canonical response, ownership
refusals, replay and both worker cancellations. App workflows pass for 6HB and
flat 1×8 square creation/edit, plus native save/reopen/delete/revert/undo and
independent recipe verification. Both applied axis displays were inspected.
An initial Chromium response-body capture failure was corrected by collecting
stream bodies immediately; the square rerun passes the unchanged time limits.

Measured Apply response headers arrived in 0.38–0.82 s. Complete scene refresh
still takes 4.3–5.1 s in the software-rendered browser; edits take 2.8–5.3 s. This
is not an instantaneous UI promise. Before the subsequent calculation optimization,
Full preview prepared both projections in about 16–22 s in these app cases;
the original 1–2 s target remains open (ISSUE-264).
The frozen molecular fixture retains SHA-256
`e5af0d648a6b0ab28a0397f84ac3bf2a9181481b6e3c1a5f88cb82dbaeccb5d2`.
No production physical simulation ran. `main.js` LOC delta is zero.
Lint passes. Smoke remains 26 passed / 2 skipped / 1 known assembly-fixture timeout
at `scene_harness.js:434` (ISSUE-266, previously reproduced on untouched upstream).
All isolated test artifacts and the verified legacy-fixture revision cache were
removed; no user-workspace files were modified by these checks.

## Approved provider integrated and checked

The native atom builder defers only recorded Corner seam inserts until the final
wedge frames, then runs the approved two-pass closure. Ordinary junctions and
explicit physical coordinate overrides retain their providers. Four frozen cases
match all atoms (1e-8 nm), bonds and residue metadata; mixed Corner/non-Corner
inserts preserve unrelated atoms bit for bit. The frozen fixture is unchanged.

Full beads, base slabs and endpoint O5′ sites come from those atoms. Compact and
partial updates carry fitted inserts; saved poses apply once. oxDNA conversion
uses the unchanged duplex ring's rigid particle frame; inserted oxDNA residues
retain the existing physical seed interpolation. No production simulation or
physical stability validation has run.

Exact bridge/clearance arithmetic, ordered clash queries, reused fit setup and a
bounded exact-coordinate cache reduce calculation cost without changing the
approved oracle. Bounded disposable workers perform detached display projection;
source-bound native commands still own authoring. Cancellation reaps that worker
and shared memory. Progress counts actual completed fits; ETA starts after
observed fitting work. Identity encoding avoids GZip buffering. Library watchers
subscribe only to mutation events, avoiding unused read-event traffic.

Tests cover exact arithmetic, frozen atoms, source/physical override isolation,
worker cancellation and independent local-provider equivalence. The 6HB live
workflow now passes preview, numeric arrows, Apply/rendered seam positions,
undo/redo and history edit. The dedicated persistence app test passes delete,
revert, undo after each, native save/reopen, and independent recipe verification.
All four representative live workflows pass (6HB, flat square, nicked 6HB and
sequence-assigned continuous-scaffold 6HB; 13.2 min). Flat 1×8 square Full preview was
visually inspected in that run. Cold server previews measured 14.09 s (6HB) and
17.51 s (square); parameter changes took 21.8/25.6 s including browser actions.
The requested 1–2 s Full-preview target remains unmet (ISSUE-264). Cylinder
preview passes the two-second check. No timeout or geometry oracle was relaxed.

Corner edits part topology. Assembly invocation explains how to open the source
part from the library; direct instance authoring awaits an explicit shared-source
versus independent-part ownership policy. It does not mutate a hidden part. Explicitly organized parts and selected
attachments/other references still require placement-membership/remapping
support; unsupported inputs are refused before authoring.

Final integration uses an isolated `codex/corner-tool` worktree atop
origin/master to preserve unrelated dirty work. Upstream extension-slab behavior
is retained. Integration also exposed recursive extension-slab projection inside Corner
atom construction (ISSUE-265). The bounded native-authoring regression reproduced
it; endpoint-only internal queries now omit extension display slabs. All 174 selected backend checks pass, including reopened replay and shared
placement boundaries. Two preview assertions needed only JSON list/tuple
normalization; exact coordinate equality remains enforced. All 114 frontend
checks pass. Lint passes. The frozen review SHA-256 remains
`e5af0d648a6b0ab28a0397f84ac3bf2a9181481b6e3c1a5f88cb82dbaeccb5d2`.

Corner issue IDs were shifted from local 258–262 to 260–264 because
258/259 were independently used upstream. Integration branch: `codex/corner-tool`; target: `origin/master`. See Git for
the delivered commit identity; the dirty shared main worktree is preserved.

### Final validation and remaining scope

- 174 focused backend checks and 114 frontend checks pass. Exact frozen atoms,
  non-Corner isolation, physical-coordinate overrides, fitted Full landmarks,
  worker cancellation and replay are covered. `just lint` passes.
- All four representative browser workflows pass in the working tree. The
  integrated tree's 6HB and persistence/replay workflows also pass (3.7 min),
  with actual rendered inserts checked and the final Full preview inspected.
  Latest integrated 6HB: 14.36 s cold server preview; 14.94 s input-to-ready
  measured in the page (22.35 s including automation actions). Main.js LOC Δ: +3.
- `just smoke`: 26 passed, 2 skipped, one assembly fixture timeout. A focused
  single-worker retry and untouched upstream `afbc311c` reproduce the same
  timeout before the exit action (ISSUE-266). This is not a green smoke verdict.
- No temporary test parts, revisions, sessions, bridge credentials or reports
  remain. The smoke fixture's two newly-created legacy revision snapshots were
  identified and removed only from the isolated workspace (ISSUE-267). The
  shared main workspace retains its 1,322 pre-existing snapshots.
- Full preview is functional but still exceeds the requested 1–2 seconds.
  Organized-part placement ownership, direct assembly instance edits and
  selected attachment/reference remapping remain unsupported. This does not
  establish physical simulation stability; no production simulation was run.

## Historical continuation: edit progress and diagnostic scope

ISSUE-263 is fixed: history-preview percentages now cover four observed phases
(source proof, selected seam rebuild, suffix replay/validation, Full projection),
with fractional seam progress and approximate ETA. Only completed Full projection
reports 100%. Two focused history/stream checks pass. The 1×8 square app workflow
also passes, now asserting streamed monotonic percentages/ETA and actual numeric
arrows. Preview ready 2.160 s / paint 2.624 s; run 2.0 min. Its screenshot was
already removed by teardown before inspection; do not claim a new square visual
inspection. Previous square visual checks remain recorded below. Cleanup verified
no Corner parts/session artifacts, reports or 5175 credentials; 1,322 existing
revision snapshots remain. No active tests.

`experiments/corner_seam_scope.py` prevents the isolated candidate's global
insert deferral from operating on non-Corner inserts. It checks native Corner
command output namespaces before atom construction. This is not a replay proof
or a production adapter. The new test uses real Corner → Join → inserted bases,
reopens and independently replays the source, and verifies rejection before any
atom construction. Scope plus optimizer tests: 2 passed. Existing candidate
coordinates and frozen A/B evidence are unchanged; production is still untouched.

Assembly inspection confirms Corner changes source topology, so ownership must
be explicit. An async question is pending: update the shared source and all its
instances, or create an independent source for only the selected instance? The
existing part-editor save-back writes shared source content, while source-open
also renames metadata without a native feature. Do not reuse those paths as a
provenance-complete Corner adapter without resolving their recording semantics.
The assembly ownership question remains unanswered; molecular approval was later
explicitly granted as recorded above.

## Git delivery and numeric-control follow-up

The user explicitly requested **commit and push when finished**. Do not commit
the unfinished feature or include unrelated dirty work. Current branch is
`master`, tracking `origin/master`, locally reported 12 commits behind at
inspection; remote is `https://github.com/DNA-origamicon/NADOC.git`. Resolve
synchronization safely at delivery without rewriting history. This request
does not by itself authorize unrelated changes.

ISSUE-262: number spinners were snapping off-grid inputs to a step multiple
(83 bp → 84 HC / 88 square), rather than adding 7/8 bp. Corner now anchors native
steps to each valid input, including linked nm and arbitrary angles. The lower
angle limit follows the same step origin. Regression failed for both lattices
before the fix; 13 popup/parameter/controller tests pass. The 6HB app test passes
actual arrow keys, Full preview, Apply, undo/redo, edit, delete and revert in
2.4 min. Preview ready in 1.945 s / paint 2.301 s; screenshot inspected. Cleanup
verified no test parts, session files, captures, reports or 5175 credentials;
1,322 pre-existing revision snapshots remain. An initial command setup failure
ran Playwright from the wrong directory; its sole 45-byte report was removed.
Use `just validate-safe env -C frontend node node_modules/playwright/cli.js test
e2e/corner.spec.js --grep=Corner.6HB:`. No active test processes remain.
Main composition-root delta remains +3 wiring lines.

## Current continuation: isolated review ready; geometry approval pending

`?geometryReview=corner` opens the prepared comparison in NADOC. The first
focused browser attempt timed out switching to the large square Ball and Stick
model; the review now defaults to Full-style atom landmarks. The following run
passed all4cases, representation switching, seam focus, source immutability,
and disposal in1.7min. 6HB atom/junction/Full and square/HC2/SQ2 Full images were
visually inspected. Test parts, revisions, reports and5175credentials were
verified absent afterward. The review explicitly reports the unchanged0.08nm
severe-overlap threshold (1–2/1–3 exclusions), rather than implying van der
Waals clearance. Its threshold-label unit checks and four-case app rerun passed.
The user was asked asynchronously to authorize the demonstrated Corner seam
provider. **No answer or approval yet; do not promote production geometry.**

Exact-plane **authored nicks** are now supported. Each side must have unique
occupancy and a genuine existing strand terminus; no arbitrary strand joining
is introduced. Each nick end follows its own wedge tip through clipping or
extension. Ordinary crossovers at the plane and unpaired gaps still reject.
Existing accepted v1/v2 routes remain unchanged.27focused checks passed across
routing, topology, and native command replay, including both polarities and
JSON-reopened Nick→Make Cluster→Corner recipes. The nicked6HB app exercise passed together with the review threshold-label
check (2tests,2.5min). Native preview ready1.713s/paint2.064s; Apply,undo/redo
and history edit passed. Its screenshot was inspected and all test parts,
revision stores,captures,reports and5175credentials were verified cleaned.

The global `group_organization` host rollout remains disabled independently of
Corner (`part_group_organization_gate.py`); do not enable that unrelated rollout
to remove a Corner admission error. Broader routed-source/assembly support and
molecular promotion remain outstanding; this is not a finished feature.

## Current command version: v3 sequence ownership

New commands now use `_proof_version:3`. The insert-count policy remains v2's
0.68nm screen, but newly extended duplex tips receive N instead of duplicating
assigned sequence from the opposite side of the cut. Retained bases keep their
original sequence. v1/v2 retain their recorded sequence behavior; v1/v2/v3
counts and JSON-reopened process replay are tested. History editing and frontend
native-feature recognition accept all3versions. This is topology/sequence
ownership only; no production atomistic placement changed. The frozen A/B
artifact still faithfully describes its v2 native source; its unassigned source
and seam counts are unaffected by this v3 sequence-only change.

A native continuous-scaffold test exposed an original endpoint claimed by both
wedges when their miter extensions overlap. Routing plans now carry the original
split station; endpoint remapping retains an original endpoint only on its
original side. This fixes a previously rejected input; it does not move ordinary
crossovers.29routing/topology/native-command checks passed before the sequence
fix. Afterward23command/history/preview/topology checks passed, including the
sequenced continuous scaffold, both nick polarities, v1/v2/v3 replay and unchanged
crossover identities/stations.9frontend history/parameter/review checks passed.
The routed, sequence-assigned6HB app check passed in1.4min: preview ready
1.687s/paint2.040s, Apply,undo/redo and history edit. Its screenshot was inspected.
All test parts/revisions/reports/5175credentials were verified cleaned, with1322
pre-existing snapshots unchanged. Main.js remains+3thin wiring lines. ISSUE-260
records the ownership fix; ISSUE-261 tracks the unapproved atomistic provider.

## Earlier v2 ssDNA contour screen (retained in v3)

Corner v2 selects the shortest
native insert candidate whose Full backbone steps are ≤ the existing
`SSDNA_CONTOUR_PER_NT_NM` (0.68nm). v1 retains the earlier 1.2nm ordinary
crossover screen. No molecular placement changed. Native recording now preserves
Corner's validated explicit version instead of stamping every snapshot as v1;
edit admission and frontend native-feature recognition accept both versions.
Source v1/v2 counts survive JSON reopen and independent replay. The 6HB 84bp,
90°/15° case uses [2,3,3,3,2,3,1,5,3,3,3,4] in v2 versus the v1 list
[1,2,1,2,1,1,1,2,1,1,1,2]. These are unpaired seam bases, not terminal extensions.
Focused Corner command/history/preview/Sweep checks: **13 passed**; shared
recording transaction and recipe-edit checks: **70 passed**. Frontend version
and feature-history checks: **5 passed**. The in-app v2 run **passed both cases**
in3.2min:6HB ready1.996s/paint2.321s; SQ ready2.372s/paint2.783s. Both cover
pick→Drill, Full, Apply, undo/redo and history edit;6HB also deletes/reverts.
The v2 6HB screenshot was inspected; square's v2 screenshot was cleaned before
inspection (the square v1 geometry was visually inspected previously). All
parts, revision stores, reports and5175credentials were verified cleaned.

The isolated 6HB component search with the entire native duplex atom environment
completed. All 12 seams have a local candidate with 1–3 bases satisfying ≤0.20nm
flexible covalent bonds, zero local clashes/piercings and zero external atom
contacts <0.08nm. Every count chosen by the v2 Full contour screen is among
those clear local options. This does NOT test exact external ring piercing or
interactions between insert seams. Evidence:
`joint-closure-6hb-context-2026-11-23.json` (source was still v1; counts are explicit
component alternatives, not a changed Design).

`experiments/corner_seam_context.py` now builds an isolated **same-topology**
candidate from the actual native v2 source. It preserves atom count/order,
identity, bonds, sequences and recorded insert counts, and optimizes each seam
against all other current atoms in two passes. No output enters normal display,
export or simulation. `corner_tool_audit.py --close` invokes it and now also
reports all junction flexible covalent edges, not just O3′–P between residues.
The whole-model run completed on both bundles:
- HC:39,780 atoms,760 displaced;47 seam covalent edges; worst candidate seam
  and flexible junction bond0.191827nm; **0 piercings,0 heavy-atom clashes**.
- SQ:52,900 atoms,1,020 displaced;63 seam edges; worst candidate seam/flexible
  bond0.191994nm; **0 piercings,0 clashes**.
Source atoms/identity/order/bonds and Design bytes were preserved. Evidence is
`whole-closure-v2-comparison-2026-11-23.json`. Production placement unchanged.
The full **53-case phase sweep is complete**: all21HC+32SQ native2HB
station classes independently replayed. Candidate results are0nonfinite atoms,
0heavy-atom clashes and0ring piercings across all53; worst flexible junction
bond0.192629nm. Current native placement has nonfinite atoms in16cases; their
geometry checks explicitly remain incomplete. Evidence:
`whole-closure-v2-phase-sweep-2026-11-23.json` (`complete:true`). These are
90°/15° cases, not arbitrary-angle or arbitrary-source coverage.

`experiments/corner_placement_review.py` prepared four same-topology A/B cases:
6HB,flat1×8SQ,2HBHC84bp,and2HBSQ85bp. Each source was JSON-reopened and
independently replayed. The read-only gzip bundle contains actual native
commands, readable F1Extrude/F2MakeCluster/F3Corner construction, an explicitly
separate diagnostic evaluation program, exact atom/bond/defect data, all
junction deltas, and the53phase summary. Candidate coordinates are not put into
an authored Design, atomistic reference, export or simulation.

`experiments/corner_review_projection.py` provides a diagnostic-only Full-style
projection of the actual atom models (O5′ beads, base centroids/slab axes and
actual O3′–P connectivity). Its coordinate/rigid-axis checks passed in the
candidate test. `corner_review_full_layer.js` and `corner_placement_review.js`
render these privately, with shared cameras and seam focus. The shared viewer
only selects this projection for its explicit diagnostic schema. Four cases
are registered in Help→geometry Review (`?geometryReview=corner`). Nine focused
frontend checks passed, including the unchanged Gold review. The four-case app check passed; see the current continuation above for the
subsequent threshold-label rerun and the pending explicit molecular approval.

## Current continuation: native tip cuts and complete Full bond coverage

Native Corner preflight now trims integer duplex endpoints using the actual
rigid sugar/base van der Waals support on each side of the miter. Flexible
O3′/P/OP1/OP2/O5′ atoms are excluded from that rigid envelope. This changes the
new Corner's recorded topology, not production molecular placement. Batch
support matches independently built native atoms, including ATGC sequence,
loop copies, skips, twist, pose, and XZ frames. Cuts retreat past ambiguous
multi-copy/deleted seam stations. No phase or placement constants changed.

Both the cylinder guide and rigid support now restrict their domain to authored
occupied station spans. Ghost extensions of previously cut axes cannot create
extra plane crossings or reject another Corner. A pure curved-prefix regression
and native repeated-Corner replay cover this. Cancellation is checked before
preflight and between tip-support helices; oversized indexed paths fail before
the atom-template work. Focused verification: **36 passed** (plan, preflight,
command, Sweep XY/XZ/YZ, tip support).

Shared bond review now measures native Full insert coordinates, retaining the
recorded half order, strand-walker index and saved residue poses. Both Corner
fixtures have complete Full backbone coverage with no long seam edges; the
intentional forced-junction >20% review trigger is retained. Photoproduct
inserts explicitly remain unmeasured by this adapter. **21 tests passed** across
insert position/order/pose, legacy bond review and native Corner preview. This
is not an atomistic bond-closure certificate.

Post-trimming isolated final-frame molecular comparison:
- 6HB: 39,400 atoms; 380 displaced candidate atoms; worst seam bond 4.8647→0.6805nm;
  ring piercings 8→5; candidate heavy-atom clashes 8.
- 1×8SQ: 52,420 atoms; 545 displaced; worst seam bond 12.7790→0.6608nm;
  ring piercings 15→6; candidate clashes 12.
Evidence is `.development-artifacts/corner-tool-audit/trimmed-final-frame-comparison-2026-11-23.json`.
The previous untrimmed results below are historical, not the current topology.

Count exploration 1–8 shows that post-closure native terminal gamma rotation
can stretch a previously closed bond. Native two-base rigid poses also occur
after initial bridge interpolation. Re-closing flexible bridges after all poses
does not solve all local defects; it additionally changes terminal gamma and
is NOT promoted. `seam-reclosure-comparison-2026-11-23.json` records before/after
gamma and final reclosure, all flexible covalent lengths, exact local clashes
and piercings. These are copied component alternatives, not authored parts;
source recipes and original Design bytes remain intact.

`experiments/corner_seam_closure.py` is a new isolated joint rigid-insert /
flexible-phosphate optimizer with analytical gradients. It preserves rigid
duplex atoms and insert ring shape; terminal gamma is explicitly not fixed.
It can screen a fixed native duplex atom environment; other seams and exact
external ring piercings still need a complete-model check. It is not imported
by production. Its analytical gradient (including environmental repulsion),
rigid insert distances, fixed duplex atoms and source immutability test passed.
An initial 2HB HC local-only run found clean candidates with ≤0.20nm flexible
covalent bonds for all four seams (minimum counts 1,3,1,2); recorded counts were
1,2,1,1. Thus correcting placement alone is insufficient for two of those seams.
Many fits hit the 400-iteration bound despite passing local distance/contact
checks; no convergence or global-validity claim is made. Evidence:
`joint-closure-2hb-hc-2026-11-23.json`. A 6HB 1–8-base run with the native duplex
environment is currently running. No geometry approval requested.

Latest browser verification after native tip trimming and occupancy clipping:
6HB passed creation, native pick→Drill, Full, edit, undo/redo, **delete and revert**.
Input→ready 1.983s, paint2.336s, final-read→ready38ms. Square passed creation,
Full, Apply and undo/redo but initially left Apply disabled during history edit
(30s assertion timeout). A focused square rerun passed the full flow including
history edit: ready2.103s, paint2.507s, final-read→ready48ms. The intermittent
failure remains unexplained; the assertion now includes popup status to diagnose
any recurrence. Both latest preview screenshots were visually inspected before
cleanup. Teardown removed all test parts/project stores; workspace/report/5175
credential inventories were empty after both runs. No test browser remains.

## Latest completed checks and next molecular work

Both untraced browser cases **passed**: native File→New, cluster pick→Drill,
6HB/1×8 SQ Full preview, visible cutting plane, Apply, undo/redo, and native
history edit retaining feature identity/count. Total3.8min. Both screenshots
were inspected at a diagonal camera showing the actual corner; all prefixed
workspace artifacts/project stores, report dirs and5175bridge artifacts were
verified absent after teardown. The subsequent progress-coalescing change also
passed `tests/test_corner_preview_stream.py` (actual streamed guide/progress/Full,
source immutability, cancellation/released worker slots). No browser process
remains active. Coalescing still needs new in-app latency evidence. No structure
has been published or delivered; the goal is still active and incomplete.

The isolated final-frame comparison ran successfully, preserving original
Design bytes, atom count/identity/order and complete bond connectivity. Evidence:
`.development-artifacts/corner-tool-audit/final-frame-comparison-2026-11-23.json`.
It includes the actual ordered recorded commands, independent replay result,
and the explicit diagnostic evaluation program. Production placement unchanged.

- 6HB:300atoms move; worst insert-associated covalent bond3.9056→0.5314nm;
  ringpiercings14→13; heavy-atom clashes50→48.
- 1×8SQ:400atoms move; worst seam bond11.9601→0.5433nm;
  ringpiercings20→21; clashes45→63.
- Only inserted atoms and the ordinary endpoint O3′/P/OP1/OP2/O5′ atoms move;
  duplex rigid rings/bases remain unchanged. This comparison is **NOT acceptable
  for promotion** and no approval has been requested.
- Remaining piercings include ordinary glycosidic/base bonds into nearby rigid
  rings (e.g. native report A89→A92 inHC, B105→B108 inSQ). This implicates the
  untrimmed duplex tips meeting at centerline-only miter cuts, in addition to the
  demonstrated source-frame insert-registration bug. Do not infer a fix from
  aggregate counts; inspect exact atoms/rings in A/B evidence.
- Candidate seam O3′–P bonds still0.53nm: the current shortest-insert selection
  using only Full maximum backbone spacing≤1.2nm is insufficient. A physically
  constrained local endpoint/insert-length search is needed before approval.

Potential next implementation (analysis only, NOT implemented): derive endpoint
cutbacks from actual native rigid-residue support relative to the miter plane,
so the two retained duplex wedges do not overlap, then evaluate short ssDNA
counts against native chemical seam closure and ring/clash diagnostics. Prefer
actual canonical atom support over guessed radius/phase constants. Changes to
new Corner topology must remain within the real recorded/replayed command;
any molecular placement correction stays isolated pending required A/B review
and explicit authorization. The final-frame candidate alone is inadequate.

Shared Full bond review is also incomplete for inserts: `_position_lookup` in
`backend/core/design_bond_review.py` only consumes regular `_geometry_for_design`
records, so all24HC/32SQ seam-chain edges lack positions. Its topology counts
correctly classify all12HC/16SQ forced seam records and preserve the review
trigger. Native Full insert positions already exist in the authoritative
`crossover_extra_base_full_projections` used by Corner projection/renderer;
a future read-only report adapter can measure them without altering placement.
Do not waive the incomplete report, silently invent positions, or bypass the
publication guard. No shared bond-report code has been changed this turn.

## Latest continuation: transported planes and molecular defect found

Corner's guide now derives its material frame directly from nominal canonical
sites and their actual deformed/posed counterparts. This applies all owner
poses and constructs a right-handed frame for XZ as well as XY/YZ. Native
indexed paths can already transport these rotation operators over their stored
station range; no shared Sweep or molecular placement code changed. The
XY-only Corner restriction was removed. Focused command/preflight/Sweep checks:
**13 passed**, including independent replay and every Full nucleotide/base site
for recorded Sweeps in all three construction planes. Existing loop/skip copies
are preserved. Indexed-path extrapolation outside the stored station range is
not covered (shared Sweep helper's returned tangent still assumes Z, but the
Corner's stored range contains every source station).

The transparent cutting plane and outline now remain visible in guide and Full
previews. A second, diagonal camera view was inspected for both 6HB and 1×8 SQ;
it visibly shows the two joined wedges and the cutting plane. The earlier
traced app rerun passed 6HB and timed out after 180 s during square history edit,
after square creation/undo/redo passed. Both test parts/project stores and all
reports/bridge credentials were verified cleaned. The next run disables
continuous trace screenshots (assertions/failure screenshots remain) and is
still active; collect its result. Its 6HB passed in 1.4 min, input→ready2584ms,
paint3114ms, last-read→ready46ms; square preview3155ms/paint3797ms,
last-read→ready89ms. Native scene construction is thus a small part of latency.
`corner_preview_stream.py` now coalesces actual progress to at most20Hz while
always emitting stage changes and100%; this change is not in that active server
and still needs focused stream verification and new latency evidence.

**Molecular acceptance failed.** Read-only `experiments/corner_tool_audit.py`
built real recorded 6HB and flat SQ Corners, independently replayed them, and
built their actual native atomistic models. Evidence:
`.development-artifacts/corner-tool-audit/2026-11-23.json` (not a structure).
6HB40560atoms: max insert-associated covalent bond3.9056nm,14ringpiercings
(7withinsertidentities). SQ54080atoms: max11.9601nm,20piercings(4withinserts).
Shared Full bond review reports forced-seam fractions requiring review and
incomplete geometry; preview's own explicit inserted-bead screen was not enough.
Do not publish or call molecular geometry complete. Normal atomistic builder
still constructs inserts in undeformed coordinates and subsequently transforms
them using only their source helix, leaving the opposite wedge misregistered.
No production molecular placement or phase constants have been changed.

`experiments/corner_seam_candidate.py` is a new **unrun**, isolated diagnostic
provider `corner-final-frame-seams-diagnostic-v1`: build the same native duplex
atoms with inserts/gamma deferred in a standalone process, transport duplex
atoms, then call the existing native insert/bridge builder at final endpoints,
apply existing gamma/clearance, and thread sequences. It produces only a derived
AtomisticModel for comparison, no changed Design/export seed. The original
recorded commands and ordered candidate evaluation program are retained in the
comparison report, not fabricated feature rows. `corner_tool_audit --compare`
now checks topology/atom identity and source immutability and records per-atom
displacement, shared clashes, piercing identities and covalent distances. Run
it after the active browser workflow ends. It is NOT approved for production;
full A/B visual evidence, representative2HB/phase sweep and explicit molecular
placement authorization remain required before promotion. Preparing that
comparison is authorized; no permission question has been sent yet.

## Active-goal continuation: history editing, pose retention and Sweep support

Native Corner history editing now uses a source/revision/feature-bound PATCH
route and a detached full-recipe preview. `corner_history.py` independently
proves the original recipe, binds the selected Corner prefix, rebuilds the edit
and its later suffix, and projects the resulting native Full geometry. It
preserves stable feature/operation IDs; a later Corner remains intact. The
feature-log panel now exposes the shared Corner popup for edits, including an
earlier Corner with later features and evicted recovery data. Popup commit
controls are disabled while applying, and document-reset cleanup is forced.
Native labels show Corner and updated parameters while preserving custom names.
Main.js Corner LOC delta is **+3** (import, factory, history-edit callback).

The real 6HB app flow passed creation, undo/redo and editing the history row with
the same feature ID/count. Its browser-local input-to-ready was 2688 ms and
double-animation-frame paint was 3296 ms; Playwright action timing was 7159 ms.
The latter includes dispatch overhead and is not computation time. Cleanup was
verified. Performance remains above the requested 1–2 s and incomplete.

A new regression caught a placement bug: resetting the owner cluster pose moved
shorter uncut members. Corner now retains that cluster's pose and converts only
the derived cut paths from world coordinates into its local frame. Other
members/children retain their existing transforms. Whole-cut members relinquish
other placement memberships as before. Every cut and uncut Full site agrees
with its intended rigid transform, and independent replay passes.

Genuine native Sweep sources now retain loop/skip marks and all per-copy
geometry. Material frames are sampled at nominal stations on a temporary helix
component without marks; the saved authored helices still carry the original
marks. Miter endpoints retreat into their wedge past non-ordinary stations so
seam endpoint identities are unambiguous. The native recorded Sweep → Corner
integration compares every Full nucleotide/base position and independently
replays. Its initial missing-root failure came from the test's legacy scratch
initializer; the test now starts with the public Create Design command. No
production history gate was weakened. Non-XY construction remains unsupported:
XZ source frame admission failed orthonormality; indexed Sweep tangent currently
assumes a Z construction frame. This still needs a justified implementation.

Latest focused backend run: **15 passed** (command, history, preflight, preview,
stream and genuine Sweep integration); frontend follow-up: **12 passed** (tool,
history, labels, transport). Ruff and diff whitespace checks pass for the changed
Corner files. Preview no longer calculates/sends an unused source projection;
its work total is seam candidates + recording + final projection. Cylinder
segments now use two InstancedMeshes instead of one draw call per segment.
A serial app rerun for 6HB and flat 1×8 SQ is in progress; do not claim its final
result until the active process is collected. The current 6HB retest measured
2541 ms ready / 3116 ms paint. Screenshot was visually inspected in Playwright's
output before its cleanup; the chosen camera foreshortens the outgoing arm.

`experiments/corner_tool_audit.py` is a new read-only native-command molecular
audit (not yet run): independent process, shared Full bond report, actual
atomistic seam covalent distances and ring-piercing report for both sections.
It writes only diagnostic JSON under .development-artifacts, no structure or
geometry overrides. Atomistic placement still needs investigation before any
acceptance/publication; existing extra-base atoms follow the source helix's
frame, which may disagree with final-endpoint Full inserts across a Corner.

## Active-goal continuation: menu and live preview now wired

Corner now appears immediately below Twist/Bend. `ui/corner_tool.js` owns
one-shot cluster picking (shared selection helper restores Drill/default),
debounced source-bound preview requests, stale-response rejection, cooperative
cancellation, Apply, and document-change teardown. Main.js adds only one import
and one factory call: **LOC +2**. Fields/buttons use `corner_popup.js` and the
shared Bend/Twist styles.

`POST /api/design/corner/preview` captures a source/revision-bound copy and
streams NDJSON: cylinder guide, measured work progress with estimated remaining
time, then native Full candidate. `corner_preview_stream.py` bounds active
workers (2) and queued events (8), closes workers on disconnect, and never
installs the candidate. `api/corner.js` consumes split stream records and uses
the normal source-bound authoring response for Apply. `scene/corner_preview.js`
uses the real native Full renderer and native crossover/forced-ligation insert
renderer; private meshes/palette are disposed on replacement. Inserted seams
exclude duplicate endpoint-to-endpoint connection lines by endpoint identity.
The initial cylinder guide currently overlays the unchanged live scene; a
plane mesh/isolated selected-cylinder presentation still needs visual review.

Validation this continuation: 11 focused frontend tests pass (parameters,
popup, launcher stale/cancel/commit behavior and NDJSON transport). The backend
stream integration passes, including actual guide→progress→Full data,
disconnect worker-release, source immutability and stale revision rejection.
The real `e2e/corner.spec.js` passes: File→New native recorded 6HB, real bead
raycast cluster selection, Drill restoration, field update, complete Full
preview, Apply, Corner feature, scaffold/staple seam counts, undo/redo and zero
console errors. Its first attempt failed because API-only setup left the welcome
menu locked; the spec now uses File→New. Both successful runs and the failure
had verified teardown (no remaining prefixed parts/project stores, test reports
or isolated browser bridge credentials).

**Performance remains incomplete:** the real 6HB parameter-edit→Full-ready
measurement was **5895 ms**, above the requested 1–2 s. Backend-only checks are
subsecond; profile transport, native mesh construction and browser frame cost
before claiming interactive speed. Flat 1×8 SQ app exercise also remains.
Feature history has native backend edit/delete/replay, but the feature-log UI
does NOT yet expose Corner editing: `feature_log_panel.js`'s snapshot whitelist
omits it. Implement a source-bound history preview/edit adapter instead of
applying a second Corner to an already-cornered source. Assembly-host behavior,
broader routed-source support, complete molecular review and saved/reopened
guarded publication remain outstanding.

Required `just smoke`: 25 passed, 2 skipped, 2 timeouts (assembly setup and New
Part dialog Cancel). Focused one-worker rerun passed Cancel; assembly setup
again timed out at `scene_harness.js:434` in `assemblyInstanceCandidates`, before
the exit action. A disposable response-interception baseline removed only the
two Corner bootstrap lines from served main.js and reproduced the identical
60-second assembly setup timeout. No source file was changed for that baseline;
its diagnostic spec was removed afterward. This isolates the unresolved smoke
timeout from Corner bootstrap but does not turn smoke green. All browser runs
had verified artifact teardown. Corner-related backend Ruff check passes after
removing one unused import. Do not repeat the broad smoke suite without new
changes/evidence; investigate the specific assembly setup failure if relevant.

## Active-goal continuation: native command and isolated Full evaluation

`routes_corner.py` now exposes the real source/revision-bound POST
`/api/design/corner` transaction. `part_corner_commands.py` owns strict versioned
inputs/dependencies; `corner_build.py` derives paths, topology and inserts with
stable output IDs. Corner is registered in SnapshotOpKind and native proof
dispatch. `part_edit_identity.py` preserves its operation ID/version on edits.
The native recorder and proof executor preserve Corner's explicit placement
membership instead of generic cluster inheritance, which otherwise discarded
the outgoing wedge and could restore superseded poses. Corner guide selection
now scopes to occupied material at the requested station for successive corners.

Four integration tests in `tests/test_corner_command.py` pass: 6HB and 1×8 SQ
geometry and independent replay, undo/redo/stale revision; edit/delete on a
bent+twisted source; two successive corners in different local directions.
No structure has been published. Saved/reopened publication audit, physical
junction review, genuine Sweep-source integration, and rigid-pose command
integration still need verification.

`corner_preview.py` evaluates through the **real feature recorder** on a detached
session under a copied ContextVar context. It preserves the source history and
adds a native Corner entry without installing the candidate or leaking request
revision/entry stamps. Progress counts source projection, tested seam lengths,
recording and final projection; ETA is an elapsed-work estimate, not a promise.
`corner_preview_projection.py` uses ordinary native Full geometry and explicitly
includes every inserted seam's sequence, bead positions and backbone distances.
The older deformation comparison DTO rejects inserted bases; do not weaken it
or omit inserts to reuse its renderer. The new Corner display adapter must use
`buildHelixObjects` plus `buildCrossoverConnections` (which handles native forced
ligation inserts) and native connection lines. The frontend adapter, streamed
preview route, cancellation lifecycle and menu/launcher wiring were added above.
Two preview integration tests pass for both cross sections, including independent
candidate replay, inserted-site inventory, unchanged live state/revision and
cooperative cancellation. Each full test including replay takes ~0.5 seconds;
this is not yet an in-app preview latency measurement.

Current build still selects the shortest existing native insert with maximum
Full backbone separation ≤1.2 nm. This is a distance screen, **not** steric,
ring-piercing or atomistic acceptance. Ordinary crossings are preserved, and
within-wedge rerouting unsupported by current planner is explicitly rejected.
Remaining limitations include organized parts, selected attachments/other
references, loop/skips, non-XY construction, independent residue poses, and
the indexed path station bound. These remain development work, not accepted
reductions of the user's requested scope. Main.js LOC delta remains 0.
Latest focused `test-smart` run: 75 passed across Corner command/preview,
feature-recording transactions and protected edit identities. No app exercise
or new saved part has been produced in this continuation.

## Active-goal continuation: native seam components

Latest continuation added `backend/core/corner_wedge_paths.py`:
`corner_bundle_paths` derives **two shared indexed Sweep paths**, one per wedge,
from the source's actual transported canonical sites. It does not create a
Design. `corner_wedge_paths` is its per-helix frame extraction helper. The paths
retain existing bends/twists, current rigid poses and raw lattice phase; the
outgoing path alone receives the requested corner rotation. Shared station
frames/spines are checked across helices, rejecting incompatible independently
posed cross sections rather than silently fitting them. Indexed path positions
are world-space, so the owning Corner executor must replace superseded
deformation scope and rebase selected cluster poses without changing outsiders.

`tests/test_corner_wedge_paths.py`: 4 parameterized integration tests pass via
`just test-smart`, checking every helix in an 8-helix source for straight, bent,
twisted and combined source operations plus a recorded rigid pose. Independent
native Full projection agrees before rotation and with the exact rigidly rotated
source after rotation to 1e-10 nm; input source remains unchanged. No candidate
Design, native Corner command, or UI integration was introduced in this step.
Current extraction limits: XY construction axes, 2–2048 ordinary stations, no
loop/skips or independently posed residues. These are explicit incomplete areas,
not a new definition of the final tool's scope. Add a genuine recorded Sweep
source test too; mathematical/native-path compatibility alone is not that test.

The next concrete implementation is a `corner` snapshot command using these
paths, `materialize_corner_topology`, existing seam candidate evaluation, and
deterministic operation/output IDs. Register it in SnapshotOpKind and native
proof dispatch/dependencies; expose/record it through a real Corner route before
generating candidate Designs. Preserve ordinary crossover identity via the
endpoint map and preserve all unrelated references/state. Then inspect Full
and atomistic seam placement: existing `_build_extra_base_atoms` constructs
inserts before `apply_deformations_to_atoms`, which uses the source helix frame
for extra-base atoms. Do not assume its resulting corner insert coordinates
equal the already-tested final-endpoint candidate placements. Any repair to
production placement needs the existing isolated A/B review gate.

The thread now has an active goal to finish the entire tool. Keep it active until
all UI, topology, geometry, history, replay and app requirements pass; a helper
or focused test pass is not completion.

Component foundation (now used by the registered command above; UI still unwired):
- `backend/core/corner_topology.py` materializes a route plan into native Strand
  and ForcedLigation components, not a Design. Both scaffold and staple seam
  directions come from actual 5′→3′ traversal. It preserves retained sequences,
  metadata/custom-scaffold source length, stable output identities and endpoint/
  domain remapping receipts. Bridge sequences must be supplied explicitly.
  A changed within-wedge connection is refused rather than converted from an
  ordinary crossover to a forced ligation.
- Current repository feedback now explicitly permits intentional corner seams
  represented as forced ligations (D003 clarification in
  `feedback_structure_requires_process.md` and `docs/design_bond_review.md`).
  Use that existing native representation; do not invent a duplicate junction
  collection. This is not a blanket geometry approval or review exemption.
- `backend/core/corner_junction_geometry.py` transports canonical sites through
  a proper rigid rotation and projects endpoints through the existing native
  Full authority. It evaluates explicit insert sequences using the existing
  `crossover_extra_base_full_projections`, unchanged. Results include every
  native insert position and consecutive backbone distance, **not an acceptance
  verdict**. Phase/clash/piercing validation and final bridge selection remain.
- `backend/api/corner_junction_evaluation.py` joins preflight with the shared
  `native_full_arrays_for_helix` authority (including its correct phase roll),
  applies saved nucleotide poses to endpoints, rotates only outgoing endpoints,
  and enumerates 1–8 inserted-base candidates per seam. Actual completed/total
  callbacks and cooperative cancellation are tested. No Design is changed.
- Zero-angle preflight now returns an identity route, with no duplicated duplex
  bases or artificial junctions.

Verification this continuation: topology/routing tests 14 passed; native geometry
and updated preflight tests 13 passed, through `just test-smart` with explicit
new-source coverage rationale. The recorded-source 6HB test evaluates 12 seams ×
8 candidates in ~0.10 s including source creation, but this is **not** a complete
Full-preview performance benchmark. No browser flow or Corner publication yet.
`main.js` LOC delta remains zero.

Next required work: validated phase/steric bridge choice; native topology-changing
Corner executor that transports the complete wedge geometry while remapping
existing connections/references; real feature recording and independent replay;
source-bound preview/apply lifecycle; menu/selection/scene integration and app
verification. Existing routes still reject a nick exactly at the split and
changed within-wedge connections: these need the requested local routing solver,
not a forced-ligation bypass. Existing atomistic insert construction happens
before generic deformation application; verify final insert placement agrees
with candidate endpoints rather than assuming that a suffix residue pose moves
its connected insert atoms correctly.

## Agreed behavior and earlier work

The user confirmed: angle is the axis deflection (0° straight, 90° right angle);
direction rotates around the local axis. Preserve routing outside the junction,
reroute both scaffold and staples locally, and allow local nucleotide counts to
change. Position controls step 8 bp for square and 7 bp for honeycomb, with linked
nm fields; angle and direction step 15°. Required: a Tools menu entry below
Twist/Bend, shared popup styling, cluster picking then Drill, immediate cylinder
guide followed by calculated Full preview with actual progress, and a native
Corner feature supporting the complete history lifecycle. Reference designs:
NanoBase 270, 242 (MagicDNA Hilbert), and Chau 274/275/277/278. Wireframes,
including the 2011 hinged tetrahedron, are explicitly excluded.

The user explicitly approved introducing short **unpaired scaffold and staple
segments** where needed at the junction. This is resolved; do not ask again.
These must be authored nucleotides in the strand paths, not display-only
FlexibleSegmentMark annotations or terminal-extension substitutes.

`backend/core/corner_plan.py` now implements the read-only cylinder-guide miter
calculation. It accepts explicit current world-space axis paths/bp stations and
a right-handed material frame, computes the bisector plane, intersects both
wedge faces, and rotates the outgoing path suffix. It retains sampled bends and
sweeps, follows the supplied twisted frame, and rejects absent/multiple/tangent
intersections and insufficient arm material rather than clipping. It does not
create any Design, edit topology, calculate molecular bridges, or record a
feature. No API/UI adapter is wired to it yet. `just test-focused
tests/test_corner_plan.py`: 19 passed (analytic straight-miter, posed-frame,
curved-path, direction, bounds and invalid-intersection oracles).

Further read-only implementation:
- `backend/api/corner_guide.py` adapts current native axis samples and the
  transported material frame to the miter planner.
- `backend/core/corner_routing.py` plans both strand types in actual 5′→3′
  traversal, retaining unchanged external domain transitions and explicitly
  listing every changed connection. It rejects duplicate occupancy, overhang
  reinterpretation, and a nick/crossover/unpaired region exactly at the split
  (endpoint matching is not yet implemented). It returns plans, never Designs.
- `backend/api/part_corner_commands.py` currently contains only typed inputs
  and read-only preflight, **not a registered/native authoring command**.
  It quantizes duplex cut endpoints but does not resolve phase or build bridges.
- Focused checks: `tests/test_corner_routing.py` (7 passed),
  `tests/test_corner_preflight.py` (3 passed). Preflight tests use recorded
  Extrude / Make Cluster / Twist operations on 6HB and 1×8 SQ sources. They
  verify both strand types, unchanged source state, and the twisted local frame.

No topology-changing builder, molecular junction evaluator, native Corner
record/replay registration, API endpoint, menu wiring, or complete app workflow
has been added. Do not describe these plans as routed molecular structures.
The standard extra-base atomistic path and saved residue transforms cannot be
assumed to regenerate bridges from final rotated endpoints; inspect/validate
that ordering before using them. Do not substitute a sharp deformation, pasted
geometry, or ordinary-crossover-to-forced-ligation conversion to finish the tool.

The independent parameter and popup components also exist:
`frontend/src/ui/corner_parameters.js` and `corner_popup.js`. They reuse
`createToolPopup` and shared Bend/Twist styles. They are **not menu-wired** and
have no molecular evaluator, selection controller, live geometry, authoring
command, or feature-history integration. Progress accepts real caller-supplied
percentages; it does not simulate calculation progress. Apply starts disabled.
39 focused Corner/Bend/Twist tests pass. A disposable Chromium component harness
verified HC ArrowUp, linked parameters, Cancel, and disposal; the actual Corner
workflow has not been exercised in NADOC because it is not yet implemented.
`main.js` LOC delta is zero.

The old builder below is not the requested operation: it creates new square
sheets at 90° and joins only scaffold seams with forced ligations. Do not wire it
to Corner or claim it provides local rerouting on existing deformed clusters.
No Corner structure has been generated or published in this work. The remaining
native routed junction path must be implemented and independently replayed before
publication; otherwise report `AGENT_PROCESS_REQUIRED`.

# Historical headless mitred-corner primitive (July 8, 2026)

`backend/api/headless_corner_build.py` — a design-automation primitive
(`/automate-feature` family) that builds a 90° corner from two planar SQUARE
sheets, folded at a mitred seam, entirely headless. Mirrors
`headless_hinge_build.py`; composes existing `headless_build` wrappers only (NO new
route, god-file LOC Δ = 0).

## Entry point
`build_corner(*, n_helices=6, base_length_bp=56, lattice=SQUARE, target_angle_deg=90,
optimize=True, window_bp=2, col_offset=None) -> Design` (returns a standalone copy).

Recipe (the clean version of what the reference `.nadoc` was hand-built as):
`create_bundle` two 1×N sheets (A cols 0..N-1, B cols offset..offset+N-1; each sheet =
its own cluster) → `resize_strand_end` trims each helix's FAR end into a ~45° staircase
miter (BOTH scaffold + staple by the same negative delta; far end = 3p if helix FORWARD
else 5p) → `transform_cluster(log=True)` folds sheet B 180° about the miter diagonal →
`force_ligate` the N cross-seam scaffold links. Result carries a full replayable feature
log (bundle-create → resize → **cluster_op** → forced-ligation).

`col_offset` MUST be ODD (each B helix gets OPPOSITE scaffold parity to its A mate — SQ
parity `(row+col)%2==0`→FORWARD — giving one free 3′ + one free 5′ per seam so every
forced ligation is legal). Default `_default_col_offset` = smallest odd ≥ n+3 (n=6 → 9,
matching the reference cols 0–5 ↔ 9–14).

## The two-constraint principle (the core)
A mitred helix length must satisfy TWO constraints; naive uniform stagger honours only #1:
1. **AXIAL (miter):** far end lands on the 45° plane. Ideal stagger = spacing/rise =
   2.25/0.334 ≈ **6.74 bp/helix** — non-integer, so integer stepping is never exact.
   `_ideal_lengths` = `base − round(i·6.74)`.
2. **ROTATIONAL (phase):** a forced ligation bonds the 3′ bead of one helix to the 5′ bead
   of its partner, each ~1 nm off-axis at azimuth `phase_offset + bp·33.75°`. ±1 bp swings
   the terminal bead 33.75° — from pointing away (bond ~1.3 nm, overstretched) to facing
   its partner (~0.3–0.5 nm). A_i and B_i must FACE each other → joint per-seam-pair search.

**Two optimizer stages (both default-on):**

**Stage 1 — LENGTHS (`optimize=True`):** per seam, search integer `(len_Ai, len_Bi)` in
`ideal ± window_bp` and pick the pair minimising the posed FL backbone stretch —
**user-chosen lexicographic objective (2026-07-08): min total stretch, tiebreak smaller
axial residual; ±2bp window is the hard axial bound.** Result (n=6): total posed FL
stretch **1.87 nm** (max 0.69) vs uniform baseline **5.51 nm** vs reference **3.43 nm**.

**Stage 2 — FOLD POSE (`optimize_fold=True`, user request 2026-07-08):** the clash lever.
Stage 1's tight tooth-mating PACKS the cross-sheet backbones, so the residual clashes are a
property of the FOLD, not the lengths (a pure translation trades clashes 1:1 for bond length
— it just slides the tradeoff). A small extra ROTATION of sheet B (a few °) about the fold
pivot + a small shift swings B's bulk off A while the seam beads stay mated → genuinely
lowers clashes. Co-optimizer = **stage A lengths → stage B fold (grid search min
`clash + 4·Σbond` s.t. every bond < `max_stretch_nm`=1.0 and angle within `angle_tol_deg`=5)
→ stage C re-optimize lengths under the tweaked fold.** Result (n=6): **genuine clashes
24→11, FL total 2.82 nm (max 0.72), angle 93°** — beats the hand-tuned reference on BOTH
axes (11 clashes / 3.43 nm / 0.94 max). `optimize_fold=False` keeps the tight-bonds-only
1.87 nm / 24-clash result.

The fold perturbation `(Rextra, off)` folds into ONE `transform_cluster` pose via
`_compose_fold` (rotation `Rextra·R0`, same pivot, translation `tr0+off`) — still a single
logged `cluster_op`. Fast (~5.5 s): the grid is analytic (path-B) AND pre-filters to B beads
within reach of A (only cross-sheet A–B pairs can clash under a rigid B pose; an A-bead
KD-tree is built once, transformed near-B beads queried against it, straight-close pairs
pre-excluded). `build_corner` args: `optimize`, `optimize_fold`, `window_bp`,
`max_stretch_nm`, `angle_tol_deg`.

## Optimizer is path-B FAST (do NOT rebuild per candidate)
Straight backbone beads are **trim-invariant** — a bead at bp k does NOT move when the
helix is trimmed past k (verified, max move 0). So build the straight sheets ONCE
(`create_len = base + window` to cover the window), then per coordinate-descent pass
capture the fold transform from ONE real build and search all candidate lengths
ANALYTICALLY: `R@(bead − pivot) + pivot + trans` on the recorded straight beads reproduces
the geometry kernel's posed positions EXACTLY (diff 0). Re-fix the fold each pass →
converges in ~2 passes / ~5 builds / **1.3 s** (vs 451 builds / 59 s naive per-candidate).

## Validated with the clash detector (`backend/core/clash.py`)
Oracle `tests/automation_harness.py::assert_corner_folded` (7 clauses, all 3 layers): corner
angle ~90° (posed mean axes via `deformed_helix_axes`); N forced ligations; every posed FL
stretch < 1 nm; total ≤ uniform baseline (optimizer helped); genuine steric clashes ≤
baseline; a `cluster_op` log entry for the folded cluster; round-trip stable + all FL
records persist. Tests `tests/test_headless_corner_build.py` (13).

**KEY calibration insight (banked):** a GOOD forced ligation (~0.3 nm) is itself a sub-0.65
nm "clash" to `clash_report` — FL partners are ~20 nm apart STRAIGHT, so the detector's
straight-vs-posed exclusion does NOT drop them. Raw `clash_report.count` is therefore
ANTI-correlated with ligation quality. The corner metric MUST exclude the seam FL bonds:
`steric_clash_count(design)` = `clash_report` count minus the FL-partner pairs. This is what
the task's "ideally 0 after seam design" means. (Optimized has 1 MORE raw clash than uniform
but FEWER genuine ones: 24 vs 26.)

## Reproduction / calibration notes
- The reference `tests/fixtures/corner_miter_test.nadoc` (= `workspace/corner_miter_test.nadoc`)
  is the human-tuned target the clash detector was calibrated against (15 raw / 11 genuine
  clashes, 3.43 nm bonds). Its FOLD was hand-tuned in the gizmo (pivot z 12.58 vs the
  deterministic far-end-centroid 12.02). The DETERMINISTIC base fold (lengths-only) packs
  tighter (24 genuine clashes) BUT reproduces the task's stated uniform baseline 5.31 nm
  exactly. The **stage-2 fold optimizer** recovers a better fold pose programmatically →
  11 genuine clashes at 2.82 nm bonds, beating the hand-tuned reference on BOTH axes without
  any manual gizmo work.
- The reference feature-log is messy trial-and-error; the clean recipe is create→trim→fold→
  ligate. `create_bundle(ligate_adjacent=True)` does NOT merge adjacent scaffolds (24 strands);
  the 6 seam ligations merge them (→18).
- Seam ligation: the FORWARD helix's scaffold 3′ → the REVERSE helix's scaffold 5′, both at
  their trimmed far bp (= len−1).
- `target_angle_deg` only 90 supported (the 2.25/0.334 stagger geometry); a general angle would
  need a different miter stagger + fold rotation.

Related: [[project_clash_detector]] (the metric), [[project_headless_build]] (the wrappers it
composes: create_bundle / resize_strand_end / transform_cluster / force_ligate),
[[project_hinge_autoscaffold]], [[REFERENCE_SQUARE_LATTICE]].

## Small routing refinement round (2026-11-29)

All session beam/T designs moved through Library into local-only
`workspace/Torsion/{Basic Beams,T-Shapes}/`; shared catalog entries removed.
User edits move the scaffold nick off H6 bp47 and move adjacent staple nicks
H11 47→39 and H10 48→56. Preserve these in future copies. Nick/Ligate left
some sequences undefined; test copies restore exact earlier per-site identities
through native sequence-edit commands, preserving the untouched user original.

Five guarded copies (baseline plus four changes) have complete native replay and
three upstream loadouts. `corner-root-balanced` is REJECTED: H6R24 and H11F23
nicks cut ordinary H6–H8 and H11–H9 crossover bonds. Do not confuse successful
construction replay with scientifically suitable routing. `corner-staggered-short`
uses H6R20/H11F19 instead and preserves all85 ordinary connections plus12 seams.

At reverse200pN nm, late-hold T RMS: user edits45.9°, two root shifts50.3°,
four shifts48.5° (rejected), two shifts+shorter H3 seams42.4°, staggered+shorter
seams41.3°. Staggered recovery52.3° and root pairing~86% make it worse overall;
prefer `corner-short-middle` as a follow-up, not a validated winner. Its recovery
is36.8°, positive hold25.7°. User repairs reduce measured shaft bending51→9°
relative to the prior Corner Join; compliance remains concentrated at the root.
These are single trajectories with different fresh relaxation states. Do not
increase cap or claim a robust gain; none holds reverse torque within30°.

Read `.development-artifacts/torsion-refinement-20261129/REPORT.txt`,
`selection-final.json`, per-direction analysis and routing crossover audit before
further iteration. Reverse hotspots include H11 bp3–4 and the H0–H6 seam; the
staggered variant develops persistent H8bp8/H10bp2 pairing separation.

## Detailed implementation chronology

The [Corner archive](project_corner_primitive_archive.md) preserves command-v3
sequence ownership, tip-cut and Full bond coverage details, historical review
stages, and the original optimizer design. Earlier pending-approval statements
there are superseded by the approval recorded above.

Follow-on seamless autoscaffold currently attempts to rewrite these inline seams.
The existing routing-integrity guard rejects that operation atomically and retains
the joined design. A successful Join → seamless-autoscaffold workflow requires
seam-preserving router integration; this change does not provide it. Tests cover
that rejection and document preservation, not successful downstream autorouting.

Corner-style Join validation: 7 focused whole-face/default/short-insert checks,
21 paired-end regression checks, 14 constraint regressions and 6 bridge-option
checks pass (48 backend total); 25 frontend checks pass. The isolated app default
method/preview/Apply/history flow passes with native preview and applied-seam
screenshots inspected. Tests include reopened independent replay, undo/redo, free
pose equivalence, and safe downstream autorouting rejection. Evidence is local in
`.development-artifacts/join-corner-20261128/`; temporary parts, project stores,
workspace and test credentials were cleaned. No physical simulation, honeycomb
qualification or curved export qualification. Task `main.js` LOC delta: 0.


## Faster fitting review — November 28, 2026

Production placement remains unchanged. `experiments/corner_fast_fit.py` supplies
an isolated terminal-frame nonplanar seed, analytic bridge gradients and an
explicit local early-stop screen. The unguarded profile introduced ring piercings
and is rejected. `screened-closure-v1` independently vetoes whole-model contacts,
piercings, nonfinite atoms and flexible-backbone bonds outside 0.10–0.20 nm;
a veto retains exact Current geometry. This is not NAMD qualification.

All 53 native 2HB posed phase cases independently replay (21 HC, 32 SQ; 90°,
15° direction): zero final severe contacts/piercings, maximum checked bond
0.199524 nm, 10 exact fallbacks. Sixteen native commands fail constructing their
straight display; these failures are explicitly retained. The five-second
cold-operation goal is unmet. Latest 6HB posed build: Current 3.079 s, screened
candidate 2.131 s (baseline-first, excludes cold startup/straight/transport/render).
HC73 fallback is slower: 2.048 s versus 1.324 s Current.

Help → geometry Review exposes the public read-only Review Corner Placement
command and prepared 6HB, 2HB fallback and rejected 2HB examples. Saved journals
preserve native source history and record the actual versioned review command,
source/provider/output hashes; independent replay is required. No diagnostic
feature is inserted into a part, and candidate coordinates cannot reach part
save/export/simulation. Prepared evidence is local under
`.development-artifacts/corner-fast-fit/` and refused after provider changes.
See `docs/corner_cold_load_performance.md`, CORNER-FAST-FIT-20261128 and
MV-CORNER-FAST-FIT-20261128. Promotion requires demonstrated human authorization.
Task main.js LOC delta: 0.

Validation completed: 13 focused backend tests, 11 frontend tests, the isolated
Corner review app flow and all 29 smoke checks pass. The three prepared examples
were visually inspected; the browser verifies four panels, focusing,
representation switching and unchanged open-part state. `just lint` and focused
candidate/script Ruff checks pass. Both isolated browser scratch roots were
verified absent after cleanup. Task main.js LOC delta: 0. Broad regression and
physical simulation qualification are not claimed.

## Endpoint-template search prototype — November 28, 2026

`experiments/corner_endpoint_templates.py` now searches paired integer tip retreats
before matching fixed endpoint atom clouds and sugar-frame phase. It is read-only:
no changed topology, applied candidate geometry or UI option. Bounds default to
8 bp (maximum 32), protect domain occupancy/connections/loop-skips, and exclude
extension into the removed wedge. Experimental seed thresholds are 0.05 nm / 5°;
exact matching uses 1e-6 nm. A 16 bp search of both native square study files found
12/12 held-out hinge pairs and 4/16 depth pairs match existing hinge templates,
with no additional matches after retreat—even against the pooled catalog excluding
self. Seven focused tests pass. A richer phase catalog and a recorded public
Corner endpoint-edit path remain necessary before applying adjusted endpoints.
See `docs/corner_cold_load_performance.md` and the hash-bound local results under
`.development-artifacts/corner-endpoint-templates/`. Production placement is unchanged.

## Square angle catalog — November 28, 2026

Eight guarded native square 2×8 parts now cover 45/60/75/90° in depth and
along-hinge orientations at bp100, starting length 203 bp. Six new parts retain
Extrude/Cluster/Corner, saved/reopened independent replay and exact-design bond
review; no molecular provider change. Parts and portable receipts live under
`workspace/Shared Designs/Corner Studies/`.

Read-only complete-link comparison of 128 duplex pairs gives 64 exact endpoint
classes, 75 strict fitted-similarity classes and 54 exploratory families. Every
hinge case repeats four endpoint classes across four 2×2 units; each class also
matches one depth pair at that angle. No exact/strict group crosses angles;
seven broader families span adjacent angles. Identical endpoints do not ensure
identical completed fits: the 60° hinge case reaches 0.392 nm flexible-atom RMSD
between repeats (0.978 nm max atom). Native iteration caps remain common.
These are seed candidates, not globally optimal or approved replacement atoms.
Prioritize shared-start refinement within exact endpoint/topology classes before
neighbor-angle transfer. Details, thresholds, native geometry review and
reproduction are in `docs/corner_cold_load_performance.md`, with numeric evidence
under `.development-artifacts/corner-angle-clusters/`. Nine focused tests pass;
production lookup substitution, altered endpoints and interpolation remain absent.

### Five-degree follow-up — November 28, 2026

Numeric-only native scan completed all 20 square cases at 45–90° in 5° steps,
bp100/203 bp, both orientations. No additional parts published. Depth tip/insert
choices change in 11–15 of 16 pairs at every step, starting 45–50°. Hinge's first
broad transition is 55–60° (12/16), then 65–70° (8), 75–80° (8), 80–85° (12).
Smaller changes already occur 45–50° and 50–55° (4 each); 60–65° preserves tip
and insert choices but still has native fit variability. Major hinge median
fitted RMSDs are 0.235–0.352 nm versus 0.036–0.066 nm median same-angle repeat
variation. Interpolation must respect phase/tip/insert topology branches; these
transition brackets are specific to bp100 and not universal critical angles.

85° depth has two native ring-piercing flags, reproduced independently and
inspected at atom level; diagnostic only, not an accepted seed. Other cases had
no ring flags; all finite, no contacts below 0.08 nm. Evidence and plots:
`.development-artifacts/corner-angle-5deg/`; details and visible labels in
`docs/corner_cold_load_performance.md`. Nine focused tests and Ruff pass. The
scan and recheck removed their temporary native workspaces; production geometry,
existing parts and simulation paths were not changed.

### Exact lookup qualification — November 28, 2026

Isolated lookup now contains 180 endpoint/topology classes from 20 fully recorded,
saved/reopened and independently replayed public review donors (square 45–90°,
5° increments; 2×8 depth and 2×1). Reuse unit is one cut duplex and its two
reciprocal seams, with proper-rigid endpoint residual ≤1e-6 nm. No optimizer on
hits. Known 85° depth donor's two ring piercings repaired in five deterministic
multistart trials; final donor has no severe contacts or rings, bonds/angles pass.
No new parts published and no production molecular/display provider changed.

118 qualification cases: 73 valid hits, 43 misses, two invalid hits. Main ten-angle
cross-section campaign: 59/60 valid; wider campaign: 11/18 valid, six misses.
85° 4×4 and 4×8 acquire severe contacts despite exact endpoints and no ring flags;
whole-model screening is mandatory. Odd-width 2×3/3×3 all miss at sampled angles;
phase sweep only bp100/32 matches; all tested nonzero directions miss. Honeycomb
and sequence variants remain unqualified. Native display also failed in seven
phase and three direction cases, independently recorded in results.

Reference fresh-process medians: 2HB 2.63 s wall, 16HB 10.61 s wall, excluding
authoring/UI. Faster equivalent assembly reduces warm 16HB build to ~3 s but
screening adds ~5.5 s; 32HB build ~6.7 s plus ~10.7 s screen. General <5 s goal
is unmet. Public A/B reviews expose repaired 85° donor and rejected 4×4 contact
transfer; geometry promotion still requires the demonstrated-candidate gate.
Evidence: `.development-artifacts/corner-lookup/`; full methodology and failures
in `docs/corner_cold_load_performance.md`. Do not treat the table as universal or
NAMD-qualified, or omit context checks merely because local endpoints match.

### Apply progress / validation-source catalog — November 28, 2026

Corner Apply is available during valid preview preparation. It freezes inputs,
follows the live work stream, and commits exactly once after the matching prepared
result completes. Popup progress continues through commit and visualization;
document reset discards pending application and failures restore editable fields.
Native projection preparation reports observed exact cached placements versus
uncached geometry/search as needed. This does NOT enable experimental lookup
geometry in production. Commit stage percentages describe phases, not time.

`backend/library/corner_lookup_sources.py` provides multi-table provenance and
validation sidecars; `scripts.catalog_corner_lookup` creates/verifies
`.development-artifacts/corner-lookup/sources.json` without rewriting numeric
archives or replay journals. All 180 entries currently have NO oxDNA receipt.
Receipts bind exact endpoint/chemistry/coordinate hashes, protocol/conditions/
criteria and immutable evidence. oxDNA requires topology, configuration, input,
trajectory, report and mapping artifacts; atomistic conversion must be recorded
for oxDNA-relaxed sources. CG entries cannot supply atomistic lookup, and failed
or incomplete evidence prevents a passing-engine filter. The isolated
`experiments.corner_lookup_catalog.load_libraries` is the optional consumer.
Catalog verification is evidence identity, not scientific protocol approval,
production geometry authorization, or a waiver of full assembled screening.
No simulations, physical-to-topological updates or geometry-provider changes.
Apply progress uses preparation 0–80% and commit/display 80–100%; the final app
check verifies monotonic progress and exactly one recorded Corner. Fourteen
distinct backend tests, 20 frontend tests and 29 smoke checks pass. Popup inspected
during uncached search; isolated browser artifacts cleaned and absence verified.
The real catalog loader admits 180 unvalidated candidates, zero oxDNA libraries.

Additional 2×3 / 3×6 holdouts (November 28): benchmark `--subunits`, all ten
45–90° angles, cut bp100, direction 0°, 203 bp. All 20 source histories replayed.
2×3 matches only 2/6 duplex pairs at every angle (visible labels 1↔7, 4↔10).
3×6 matches 18/18 throughout; nine complete screens pass, but 85° has a severe
contact despite no ring piercing and passing bonds/angles (native baseline clean).
Native runs separately show ring piercing at 3×6 50°/60° and 2×3 80°.
Evidence: `.development-artifacts/corner-lookup/subunits-2x3-3x6.{json,csv,log}`.
3×6 median reference lookup 5.18 s, accelerated 3.28 s, screen 6.26 s; warm JIT,
cold geometry caches. Accelerated/reference atoms/bonds identical in all ten.
No production/provider/table changes; scratch removed and absence verified.

Odd-depth lookup extension (November 28 follow-up): versioned
`.development-artifacts/corner-lookup/table-subunits/` plus `sources-subunits.json`
contains 276 placements / 220 endpoint buckets; original 180 entries retained.
Ten 2×3 donors (45–90°, step5) and two 3×6 donors (50°/60°) all have public
repair-piercing reviews and independent saved/reopened replay. Repairs reduce
2×3 80° piercings 2→0 (2 trials), 3×6 50° 4→0 (4 trials), 60° 1→0 (2 trials).
All final donors pass contact/bond/angle screens; nine 2×3 donors need no repair.
Initial qualification: 2×3 all ten angles now 6/6 matches, but55° mixed old-center
and new-outer selection has a contact/piercing (complete donor clean); 3×3 at50/60/80
9/9 clean; 2×5 those angles only6/10 (outer four classes still missing).
Preferring new 3×6 alternatives passes on both2×6 and3×6 at50/60. Preferring
new2×3 donors at80 also passes on2×3 and3×3, including the repaired pair.
Initial22 cases:18 complete passes,1 invalid,3 incomplete. Full atoms/bonds equal accelerated
lookup in every complete case. `scripts.qualify_corner_subunit_extension`
reproduces compilation/catalog/qualification; `scripts.prepare_corner_lookup_donors
--subunits` prepares donors. No production geometry or default original-table
change; no oxDNA receipts. Prior85°3×6 contact remains unresolved.

Final recommended extension: `table-subunits-preferred/` and
`sources-subunits-preferred.json`, same276 placements with2×3 donors preferred.
This fixes55° mixing; fresh qualification with archive-only loading passes all
ten2×3 angles plus3×3 at50/55/60/80 (14/14). Initial nondefault archive benchmarks
loaded180 redundant original donors (456 entries); all selected placements came
from compiled276. Explicit-table benchmark loading now suppresses those donors.
Historical negative results remain intact. Original180 placement subjects and
original table/catalog remain unchanged; extended archives preserve all donors.
Reproduce final pass with `scripts.qualify_corner_subunit_extension --preferred`.

### Corner selection score — November 28, 2026

Corner popup now has an upper-right Score button with a hover explanation and
keyboard/click disclosure for coverage, routing constraints, motif consistency,
and geometry validation. Numeric score is exact seam-pair lookup coverage for
the prepared preview: green 100%, yellow 50–99%, red below 50%; unknown is neutral.
Coverage is explicitly not a geometry certificate. The assessment uses the same
packaged square table as the background worker; experimental HC catalogs remain
excluded. Motif consistency requires a common donor, distinct placements and a
common rigid transform; otherwise no coherent assembly is claimed.

Read-only scoring runs after the stream's ready event, in a disposable spawned
process with bounded input/output and a 30-second deadline. Existing two-preview
admission bounds also bound score processes. Parameter/source changes and close
cancel advice and clear stale results. Apply uses its prepared token immediately,
including when clicked before ready, and cancels optional scoring. Geometry stays
explicitly pending (spinner; starts after Apply); the existing validation toast
owns subsequent checks. No topology/geometry policy or source catalog promotion.

Focused coverage: 22 frontend tests; native isolated scoring plus cancellation
and timeout cleanup; streamed readiness precedes score. Running-app browser check
exercises native 2×2 source selection, real score (0/4 at its default plane),
keyboard disclosure, hover text, geometry spinner and invalid-input reset. All
browser artifacts/processes are owned and removed by the history e2e launcher.

### Reviewed HC sources enabled for Score — November 28, 2026

User reviewed the HC designs and explicitly authorized their use for the Score.
`corner_score_sources.score_source` admits the shared expanded HC platform archive
(420 placements, including the 126 6HB placements) for endpoint scoring. It checks
its source catalog, coordinate subjects and recorded construction journal hashes.
Historical provider hashes remain intact; current endpoint/chemical-identity
matching still determines hits. This is scoring admission, not production placement
promotion or physical-validation certification. Six focused backend tests pass,
including 100% coverage on a 6HB and the actual platform-derived native source.
The Score routing detail now explicitly says Autoscaffold/Autostaple are not
assessed by the endpoint coverage score.

Routing audit follow-up (same user request): `scripts.audit_corner_routing`
ran public Autoscaffold (seamed and seamless), each followed by Full Autostaple,
on 58 saved parts plus 157 archived native source designs. Seven exact normalized
duplicates are aliased; 208 independent sources were routed, including the unbent
platform control. Successful routes preserve occupied sites and corner seam records,
and their native feature logs independently replay. All original file hashes remain
unchanged. Full Autostaple is still attempted on the original if Autoscaffold fails.

All 57 saved corner parts retain multiple scaffolds after seamed routing: 31 6HB
parts retain six, 16 platform parts retain fourteen, two radial parts retain eighteen,
and eight square 2×8 parts retain sixteen. Seamless routing rejects all 57. All
57 Autostaple operations complete but protect every staple and place zero new
crossovers. This is not full automatic routing acceptance. The unbent platform
control routes normally. Among the 150 unique archived sources, seamed routing
rejects 2×3 square 50/65/70-degree donors; the others retain multiple scaffolds.
Cause: seamed routing protects whole scaffold strands containing forced ligations;
Full Autostaple locks whole staple strands touching them; seamless routing refuses
changes to their protected bonds. Do not clear these bonds to bypass the checks.
Evidence is `.development-artifacts/corner-routing-audit/`; the accompanying matrix
script recreates historical parameter-only benchmarks through native commands.

Completed parameter-only sweep: 229 native reconstructions (141 square, 88 HC,
including twelve radial 18HB cases). Seamed routing retains multiple scaffolds in
225 and rejects four: square 2×2 90°/direction180 at bp100, and 2×3 50/65/70°,
direction0 at bp100. Seamless rejects 226 and retains multiple scaffolds in three.
Five 3×6 cases (70–90°, step5, direction0, bp100) reach the explicit 90-second
seamless-routing audit deadline; this is a bounded timeout, not proof of impossibility.
All 229 Autostaple cases complete with every staple protected. All 458 successful
post-operation histories replay, and every rejected mutation preserves its input.
`routing-results.csv` and `report.txt` distinguish command completion, protected
staples, multiple scaffolds, errors and timings. No routed part was published.

HC running-app verification passed: native 6HB shows green 100%, 6/6 exact matches, common donor/transform, expandable details, pending geometry spinner and invalid-input score reset. Browser scratch root and owned processes were removed by the launcher; absence rechecked.

## Corner-aware Autoscaffold — 2026-11-28

User requested a tested implementation and native review part. Public seamed and
seamless commands now record corner_routing=1 and the native Corner connection
selection; legacy histories default to 0. The Join graph solver can preserve
these bridges as fixed edges while rerouting the remaining scaffold. Candidate
crossovers stay within a lattice frame/cluster and more than three bp from each
Corner endpoint; no end extension is offered through a Corner tip. Ordinary
Join behavior remains available. Native Corner selections include zero-insert
bridges and are resolved from the feature process, not arbitrary forced IDs.
Replay uses the recorded selection because intermediate replay models omit logs.
Corner crossover IDs use the existing deterministic routing identity scope.

Tests: tests/test_corner_scaffold_router.py (8 passing) covers HC 6HB 60deg in
bend directions 0/30 in both routing modes, native replay, repeated routing,
occupied-site/bridge preservation, clearance, legacy behavior and atomic failure;
also square 2x3 80deg and 3x6 60deg seamed coverage/replay. Join focused tests had
7 passes and 2 pre-existing skips; a changed failure-message assertion was fixed
and the remaining test passed separately. No broad catalog sweep was repeated.

Review file: Shared Designs/Corner Studies/Scaffold Routing/HC 6HB - 60deg -
scaffold routed.nadoc. Native Bundle → Make Cluster → Corner → Auto-scaffold.
One scaffold, six unchanged staple precursors, 18 ordinary crossovers, 12 original
Corner bridges. Seamed command ~0.42s excluding geometry response; this is not a
universal cold-start/UI timing guarantee. Guard publication and saved/reopened
independent replay verified four commands and physical references, no recovery
snapshots. Bond review measured all 2160 backbone edges, none above 1.2nm; forced
junction fraction is intentional and documented in local exact-design receipt.
Development evidence and reproducible publisher: .development-artifacts/corner-
scaffold/review/ and scripts/review_corner_scaffold.py. Autostaple remains separate.
App verification passed: isolated corner_scaffold.spec.js opened the published
part, sought F3, ran seamed Autoscaffold from the actual menu, returned one
scaffold and preserved all 12 bridges without page errors. Full view and feature
log captured in review/app-routing.png. Test duration ~1.2min includes startup,
import, history reconstruction, display and software rendering, not just routing.
Both browser attempts' scratch roots were removed by the launcher. Initial test
assumed a saved file populated the undo stack; corrected to use native feature
history seeking instead. Main.js unchanged by this task (LOC delta 0).
Follow-up from inspecting the app screenshot: the strict lookup guard previously
raised "Unexpected solve" when routed scaffold end turns required the ordinary
native minimizer. Lookup now emits LookupNeedsNativeFit; the background worker
falls back to its existing native fitting path. No placement algorithm changed.
A real-worker regression passes and the app was rerun to terminal validation.
The resulting HC review part passes routing/replay but its separate molecular
screen reports severe contacts and backbone bond lengths 0.1357–0.3220nm, no ring
piercing, angles pass. Both original saved part and app reroute have this verdict.
Native background evaluation ~10.5s warm, ~42.1s in isolated app; do not claim
under-five-second whole-geometry completion. This is distinct from the complete
1.2nm Full O5' endpoint bond review. README explicitly discloses the limitation;
no geometry promotion/repair was added to conceal it. Evidence: background-screen.json.
Final isolated app flow passed (~1.9min), root /tmp/__e2e__history-hq0a6uz9 cleaned.

## User simplification of routed HC review — 2026-11-29

User edited the shared 6HB60 scaffold review with 20 native Fine Routing steps:
removed eight ordinary crossovers and relocated retained crossovers. Read-only
comparison against its saved F4 post-state found 18→10 crossovers, one scaffold,
all original pre-Autoscaffold sites retained, all 12 forced bridges unchanged and
realized; same clusters, helices and staples. Corrected route has 1173 scaffold
sites vs1151 (22 more), 188 added vs166 relative to the Corner input. Native
junction/occupancy/validator/seamed invariants pass. No new molecular validation.

Not a cluster restriction: all edited crossovers are permitted candidate edges
in the same arm frames; corrected path satisfies every initial MILP constraint
and is already one connected path. Existing cost512 vs corrected476. A read-only
full graph/cycle-cut reproduction returned 18 crossovers in0.51s, gap43.75% under
the50% tolerance. Tightening gap alone or heavily weighting crossovers with gap0
spent5s/134–138 solves enumerating disconnected8-crossover solutions. These are
NOT successful routes. Need stronger connectivity formulation (prefer contracted
backbone/continuation paths + flow constraints or constructive connected seed),
lexicographic crossover-count-first objective, end-extension secondary, and
seam-location tie-breaks; bounded redundancy cleanup. User's10-crossover route
is a regression target, not proven universal/global minimum. Evidence under
.development-artifacts/corner-scaffold/comparison/. Production code and edited
user part were not changed in this assessment. The prior publication hash and
README counts describe the pre-user-edit version; do not overwrite their file.

## Paired-seam Corner Autoscaffold v2 — 2026-11-29

User clarified the reviewed seamed 6HB minimum: ten ordinary crossovers,
three on each end and four forming two neighboring interior seam pairs.
This is a regression target, never a fixed production count. User requires
interior pairs, not a preference. Public seamed/seamless operations now record
corner_routing=2; version 0/1 histories retain their previous algorithms.

V2 uses crossover-count-first optimization, then extension reduction with the
count fixed. Compact flow connects mandatory helix anchors; explicit cycle cuts
and complete original-site traversal still reject detached cycles. Interior
candidate constraints enforce reciprocal adjacent pairs even across staple gaps;
end turns exclude reciprocal exterior pairs. A final orphan-pair guard and
nick/crossover exclusion protect output. Deterministic search-node limits avoid
accepting wall-clock-dependent incumbents during independent replay. Secondary
search can retain its already connected primary solution; warnings distinguish
unproven minimum/refinement limits. No molecular placement algorithms changed.

Focused ten routing checks passed: HC directions 0/30 seamed/seamless, SQ2x3/3x6,
legacy behavior, atomic failure, corrected user file replay/count/3+3+4 split,
and orphan-pair rejection. 6HB regression including route and replay ~4.3s;
3x6 including route and replay ~41.8s: the universal five-second goal remains
unmet. No command in this task rewrote the corrected file. Its hash changed
during the browser run (40e548... → 1d699a...); current file still has the original
five history entries including user Fine Routing, ten crossovers, and no v2
operation. Treat it as live user-owned data, not an immutable fixture.

App menu test passed (1.8min), one scaffold/ten ordinary crossovers/twelve
unchanged bridges. Menu request 6.961s; background screen 41.05s, issues:
severe contact/backbone range, no ring piercing (same class of unresolved
geometry as v1). Screenshot app-routing-v2.png under local review evidence.
Disposable /tmp/__e2e__history-b7umqcst verified removed; no shared output published.
Legacy Join focused tests: eight passed, two existing skips. Scoped Ruff passed.
Latest isolated native regression measured 1.926s for 6HB routing with display
responses suppressed; this differs from the 6.961s observed browser request.
Final added bounded-extension fallback/replay regression passed; final SQ2x3 and
SQ3x6 rerun passed (3x6 route+replay41.30s). Eleven distinct Corner routing checks
and eight Join checks passed; two existing Join skips. Background unit test was
not repeated; real background execution was exercised by the app test.

## Seamed crossover floor — 2026-11-29

User's Square 2x8 /75deg/direction0/bp100 loadouts expose v2 minimizing away the
seam: Main has18 ordinary crossovers, only2 interior. Scaffold correction has30,
14 interior (seven neighboring reciprocal pairs). User requires at least n-2
interior crossovers, where n counts continuous helices across corner bridges,
not the split arm segments: n16 despite32 helix records. HC6HB still requires4.

Public routing now records corner_routing=3. v0/v1/v2 replay behavior retained.
Count directed helix continuations joined by mandatory scaffold bonds; enforce
max(2,n-2) in the seamed solve and final/idempotence guards, retaining reciprocal
neighbor pairing. Forced corner bridges do not themselves count toward the floor.
Native non-corner seamed router already selects alternating interior pairs along
its Hamiltonian path, giving n-2 for supported even cross-sections.

V3 pair validation resolves manual crossover storage order through actual strand
junction traversal (the user's manual pairs often store half A/B in the same
order for both crossings). Historical v2 metadata-order guard remains versioned.
Full mandatory-segment flow replaces sparse anchors in v3 to reject disconnected
interior loops during optimization; outer-end lower bound follows mandatory
terminal count. Fixed-edge ordering uses helix document order, not random IDs.
Optional extension refinement retains the connected primary route if it finds
only disconnected alternatives; large graphs skip refinement to avoid losing a
valid route to secondary search timeouts. Bounded counts may exceed the minimum.

Final backend checks:12 passed, background unit excluded; includes corrected
loadout independent replay, new route replay and repeat-route idempotence,
HC directions0/30 both modes, SQ2x3/3x6, failure atomicity, orphan rejection and
bounded-refinement retention. Final Main reroute:34 ordinary crossovers,18
interior,5.293s with display suppressed. HC6HB regression remains10 total/4
interior (0.279s routing). SQ3x6 route+replay28.02s; universal5s goal unmet.
Scoped Ruff and JS syntax checks pass. No shared structure was authored/published.
Square app menu check passed from pre-routing Corner stage: one scaffold,
32 ordinary crossovers,16 interior across8 distinct helix pairs,32 unchanged
corner bridges. Request16.171s including display; screenshot reviewed at local
review/app-square-routing-v3.png. Background validation completion was not awaited
in this test (no new physical-validation claim). Disposable root
/tmp/__e2e__history-j86gda0c independently verified absent. main.js LOC delta0.

### Teeth routing compatibility check — 2026-11-29

Current version3 routing was compared with version0 on the clean teeth fixture
and both `workspace/Scaffold routing/teeth_seamed_route{1,2}.nadoc` references.
Topology is identical between versions for each input: corner policy has no
effect on these noncorner designs. Clean teeth routes to one scaffold, full
coverage, proper buried nick,62 crossovers (24 seam),32bp minimum open gap,
9bp worst gap intrusion; routing command measured0.032–0.163s excluding display.
References each have one scaffold,62 manual crossovers,21bp minimum gap and13bp
worst intrusion. Generated pairing choices differ from both references; this
proves equivalent coverage/crossover budget/gap quality, not exact path recovery.

New regression exposed a pre-existing limitation: rerouting either manually
routed reference reduces minimum gap to10bp (required15bp). All62 crossovers
are marked manual; reset does not normalize these manual caps, so the router
extends already extended faces. Both old and current command versions exhibit
it. Two strict expected-failure cases retain this unresolved issue in
`tests/test_section_router.py`; do not claim full manual-reference reroute support.
No production behavior or user structures changed in this verification pass.
Focused results: section19passed/2xfail; Join8passed/2optional-local-design skips;
idempotence12passed; seamed8passed/2missing-Hinge3 skips. Total47passed,4skipped,
2known failures. Scoped Ruff passes. No new app run (test-only changes), main.js
LOC delta0.

### Prefer one interior seam per continuous helix — 2026-11-29

User clarified the limit is two interior crossovers per individual continuous
helix, NOT two per neighboring helix pair. Count both arms across native Corner
bonds together. Keep the n−2 overall minimum, reciprocal adjacent seam pairs,
all original scaffold sites and authored bonds. Current public routing records
version4; versions0–3 retain their previous algorithms for independent replay.
The preferred graph caps incident interior edges at two per continuous track.
Proven infeasibility permits relaxation with an explicit warning. A deterministic
node-limit with no incumbent falls back to the previous complete paired-seam
router, warning that a preferred route may still exist. Wall-clock failure is
not accepted as a replayable fallback decision. Validated fallback results are
marked version4 for idempotence. Final preferred outputs also check actual
interior crossover incidence, beyond the candidate-graph constraints.

`workspace/18hb_corner_test.nadoc`: saved route42 ordinary crossovers/24 interior;
version4 reroute34/16, at most2 interior per continuous helix, one scaffold,
complete original coverage, unchanged36 authored scaffold/staple corner bonds.
Public command, independent process replay and reroute idempotence pass. Latest
backend routing5.585s (display suppressed); universal5s target remains unmet.
No authored output file published or source file overwritten.

Focused final checks:16 corner tests pass (background geometry test excluded),
19 section/teeth tests pass plus2 previously known manual-reference reroute
expected failures;8 Join tests pass plus2 optional-local-design skips. SQ2x3
passes preferred routing; SQ3x6 and SQ2x8 retain complete routing through the
bounded fallback, so their two-per-helix preference is not achieved. These
larger searches add latency (route+replay tests45.49s and43.32s respectively).
Fallback tests distinguish proven infeasibility, deterministic work exhaustion,
and wall-clock failure. Scoped Ruff/JS syntax pass. main.js LOC delta0.
App check also passed: imported the saved18HB into a disposable document and
reran seamed Autoscaffold through the actual menu. Response15.552s including
display,34 crossovers/16 paired interior/8 seam pairs/one scaffold/36 unchanged
corner bonds, at most2 interior per continuous helix. Viewed full-representation
screenshot `.development-artifacts/corner-scaffold/review/app-radial-routing-v4.png`;
feature log includes the new operation. Background native geometry fitting was
still pending, so this is not a completed physical-validation claim. Launcher
cleanup and independent `test ! -e` verified `/tmp/__e2e__history-4y3nsiof` absent.

### Publish 18HB before/after loadouts and retry incomplete preferences — 2026-11-29

The user's saved v4 fallback was incorrectly accepted by the idempotence shortcut
although it exceeded two interior crossovers per continuous helix. Public routing
now records version5, which retries those over-limit results; versions0–4 retain
historical replay behavior. Routes already satisfying the preference remain
idempotent. No geometry algorithm changes; this task's main.js LOC delta0.

Published `workspace/18hb_corner_test.nadoc` with the active loadout
`After - one seam per helix` using real Create Loadout and Autoscaffold commands.
Main remains unchanged at revision
`887dfe000b15abc001eb4dab46aed1386147ae9fdac5976b536ab772d04652c8`.
Before42 total/24 interior crossovers, maximum8 interior per continuous helix;
after34 total/16 interior, maximum2, one complete scaffold with all36 native
corner junction records preserved. Guarded publication and independent reopened
replay both pass, checking both loadouts, four construction commands and two
document operations without recovery snapshots.

Exact native geometry review measured all7268 backbone bonds: none above1.2nm,
maximum1.085322nm. All36 forced records map to the recorded90-degree corner;
103 inserted residues explain139 physical forced edges and80.35% forced fraction
among interhelix bonds. Reviewed native overview and seam close-up; no unexplained
junctions or missing geometry. This is not a simulation-relaxation certificate.
Evidence: `.development-artifacts/corner-scaffold/18hb-loadout-review/`
(publication.json, receipt.json, bond-report.json, junction-census.json,
native-view.png). First guarded attempt refused an external file-byte change;
verified Main authoring unchanged, reread the latest file, reviewed the rebuilt
candidate and successfully retried with its current expected hash.
Final focused regression: radial18HB and over-limit shortcut tests both pass
(31.13s total; routing6.316s). Scoped Ruff passes. The radial regression now
explicitly uses Main so the published after-loadout cannot mask the before case.

### Prefer central corner seam locations — 2026-11-29

The user's `Seam location adjust` loadout in `workspace/18hb_corner_test.nadoc`
moves five end-adjacent seam pairs into the middle of their respective arms.
The ordinary seamed router already centered interval seams, but the native
Corner graph router optimized counts without a location preference.

Public commands now record routing version6; versions0–5 retain historical
replay. `scaffold_seam_centering.py` refines the selected complete graph using
only existing admitted reciprocal candidate pairs. It targets the midpoint of
shared contiguous scaffold occupancy (not helix display extents), bounded by
other junctions and gaps. The sequence-start nick blocks movement across it but
does not shift the midpoint target. Every accepted move preserves the exact
occupied nucleotide set, one open path, existing end turns, corner bonds,
helix pairings and seam incidence/count. Also applies after bounded v3 fallback;
no extra integer solve or molecular placement algorithm change. main.js delta0.

From Main, v6 reproduces seven of eight user-adjusted seam pairs exactly.
Visible14/15 uses29/30 instead of39/40: shared occupancy[-9,73] has midpoint32,
so29.5 is closer than39.5. Other pairs:0/17 and1/2 at32/33;3/4 and5/6 at39/40;
26/27 at137/138;28/29 at144/145;30/31 at148/149. Still34 total/16 interior,
maximum2 interior per continuous helix. Final focused radial route5.854s;
this does not establish the universal five-second target.
Final validation:3 centering unit tests and15 focused corner integration tests
pass, covering HC0/30 seamed/seamless,18HB, SQ2x3/SQ3x6, v4/v6 fallback reasons,
legacy routing and atomic failure. Scoped Ruff passes. Native molecular overview
and interval comparison visually inspected at
`.development-artifacts/corner-scaffold/seam-centering/comparison.png`.
`comparison.json` records both Main and the user's exact edited-loadout reroute.
The edited-loadout public command and independent feature replay pass:34 total,
16 interior, one scaffold, full coverage, unchanged corner bonds, no validation
errors. A full Autoscaffold reroute may select different helix pairings/end turns
from an already-routed input (the edited-loadout probe added104 end-extension
sites); only the subsequent centering pass guarantees those selections remain
unchanged. The seven-of-eight exact-location comparison above is from Main.
No new part/loadout published; source file hash unchanged throughout review.

### Corner checkpoint validation — 2026-11-29

Checked the staged tree in an isolated index export, excluding unrelated local
nanoparticle/Join/history changes. Found three ignored HC numeric-clouds.npz
archives missing from staging; explicitly included these portable lookup inputs.
Final isolated checks:6 score,3 seam-centering,4 HC native route/replay and7
loadout-save tests pass (20 total). The local18HB review file remains ignored
workspace content; shared Corner Studies sources, catalogs and review artifacts
are included in the checkpoint. Hinge flexible-marker failure remains open.

## Renderer-branch integration — November 30, 2026

Combined routing version6 inputs with this workstation's recorded flexible
connection choices and deterministic crossover IDs. Save As's extracted helper
retains each loadout's recorded metadata while updating only document identity.
Corner/Bevel reuse excludes strand-owned loops; loop-display atom builds do not
reuse the ordinary persisted Corner model. Existing loop geometry and placement
formulas remain unchanged. Focused HC route/replay, legacy routing, failure
atomicity, Join routing, loop response and Save As regressions pass. No new
placement candidate or shared design was authored by the integration.

## p8064 wheel routing applicability — November 30, 2026

User requested applying the merged router and comparing every join. The exact
saved full-wheel draft (SHA-256 `130d2b81969cd9a8709a7fcfbb0df546d86111f7a7d0c93d8eb5e2f6ac57ab77`)
was inspected in a scratch document through the public seamed Autoscaffold route.
Its 1,104 feature rows consume 2,115 scanner entries including routing-cluster
parents/children. Removed the recognition helper's unrelated hard-coded 2,000
scan cutoff; it now budgets the actual existing history, as Corner seam lookup
already does. No routing algorithm or molecular-placement change.

The wheel has Experimental Corner Join records, but no Corner-tool connections
eligible for the v6 optimization. Ordinary routing protects its manually anchored
single scaffold and reports no routable regions. All 136 forced seam records,
218 ordinary crossovers, domains, sequences and geometry inputs remain identical.
Only the scratch feature log and scaffold routing_seed (null to empty list)
change. No candidate was published, source overwritten, geometry rebuilt or
simulation launched. Adapting optimized routing to these Corner Join/continuation
constructions remains separate work; do not clear forced bonds to force admission.
Per-seam before/after report and reproducible native-command script:
`.development-artifacts/wheel-routing-review-20261130/`. Two history-scan tests
and five existing native/legacy Corner routing/replay checks passed.

## Per-helix coverage pilot — December 3, 2026

Isolated80°/direction0/BP96 square extension closes `corner_sq_testing` six
misses:12/18→18/18 with five added conformations. Canonical paired-strand endpoint
clouds retain ordered chemistry; phase metadata never substitutes for exact
geometry. Transfers to2×6 and4×6 pass isolated/whole clash, piercing and strict
bond/angle checks without fitting;3×8 retains six misses and must fall back.
Backend target24.06s withrepair→4.70s build+audit; independent replay exact.
Reusable `experiments/corner_per_helix_package.py`; stage-resumable pilot command
`python -m scripts.run_corner_per_helix --root NEW_ROOT`. See
`docs/performance/corner_per_helix_consolidation.md`. Default runtime package
unchanged; extension remains diagnostic pending geometry promotion.
Finalization must disable persisted full-model reuse and account for every seam:
an initial cached target bypass was detected by zero lookup events; superseded
attempts retained, corrected finalization independently verifies all18 pairs.

## Angle qualification — December 3, 2026

Completed square30–150° by5°, direction0/BP phase0 (plane160,320bp material).
17 angles qualify,76 added conformations, target3×6 + transfers2×6/4×6 +
controls2×2/4×4 pass; all donor/placement replays exact. Eight bounded donor
solves fail and remain excluded:40,85,90,110,120,125,135,145°. No regressions.
All qualified3×8 cases retain six outer misses (18/24); every residual clash or
piercing touches an uncovered join; covered joins pass isolated checks. This
is missing two-sided endpoint coverage, not exhaustive per-helix phase pairs.
User explicitly wants to review before normal-preview promotion; nothing enabled.
See `docs/performance/corner_per_helix_angles.md` and local all-angles evidence.
`python -m scripts.run_corner_per_helix_angle_workers --root NEW_ROOT --workers 4`
now prepares, runs, resumes and generates review output without agent intervention.

## 1HB canonical library coverage index — December 3, 2026

Superseded indexing decision: the initial census below used retained duplex tips.
The user subsequently selected **whole-base local plane intersections** as the
canonical sampling grid, with an interpolated continuum between solved samples
and fallback where interpolation fails validation. Clearance/tip offsets and
insert counts are outputs of each solved sample. Preserve fractional positions
when evaluating interpolation; never round a live query to a whole-base sample
and call it exact. Name is **1HB canonical library** (not 1bp).
Experimental `experiments/corner_1hb_library.py` and
`scripts/build_corner_1hb_library.py` enumerate both native helix polarities,
HC21×21 and square32×32 tip phases, angles30–150° by5°:73,250 keys.
Recorded Corner output identities establish arm order independently of stored
pair ordering or strand traversal. Locked phase constants remain unchanged.

Initial runtime-seeded index `.development-artifacts/corner-1hb-canonical-v2/`:
22,736 conformers,10,622 seeded keys,62,628 missing. HC5,291/22,050;
square5,331/51,200. Every retained runtime conformer has a source identity;
source endpoint coordinates and chemistry match, numeric runtime files copied
unchanged. Consolidated fit coordinates can differ from original source aliases;
per-entry `source_fit_delta_nm` records that, rather than misidentifying it as a
new solve. Six focused key/ownership tests pass. No production integration.

This is a **retained-tip coverage baseline, not a comprehensive solved library**;
its counts must not be reported as coverage of the new intersection grid. A phase key
selects exact-geometry variants; it cannot fix tip separation/insert chemistry.
Existing explicit azimuth coverage remains0°, with implicit rigid-equivalent
reuse. Do not generate unspecified endpoint poses or claim that all integer-key
slots are realizable native contexts.

User also requests investigating bounded spatial envelopes to suppress neighbor
clashes. Treat envelope feasibility as unmeasured. Candidate envelope constraints
must account for atom radii and both reciprocal strands, preserve fixed endpoints
and existing bond/angle/ring gates, and be checked throughout interpolation.
Nonoverlapping envelopes can exclude inter-template clashes only with a consistent
spacing-aware allocation; independently chosen overlapping tubes cannot certify
that result. Cross-section validation remains required, including piercing.
Changing inserted-base count or atom correspondence is a branch transition, not
an interval eligible for ordinary coordinate/rigid-pose interpolation.

### 1HB compact-envelope benchmark — December 3, 2026

`experiments/corner_envelope.py` adds an isolated analytic atom-sphere box penalty
to the native geometric fitter, without production changes. Four pre-existing
single-helix HC/SQ cases, both reciprocal strands, angles60/80 and polarities
represented. `scripts/benchmark_corner_envelope.py` compares ordinary-refit
control, direct target and25/50/75% progressive contraction toward fixed-atom box.
200 and2,000 iteration ceilings each replay exactly. At2,000, staged volume falls
18.0–30.8%, adding1.51–1.82s; direct adds0.56–0.60s and differs by<=0.025nm³.
200-iteration direct already gives18.1–31.0% reduction for0.28–0.29s extra.
Most fits hit the iteration ceiling; neither convergence nor global optimality.
Soft final HC60° target exceeded by0.0036nm; actual resulting volume is reported.
All accepted candidates pass existing geometry gates, fixed atoms exact, two
unit tests plus actual-problem gradient finite differences pass. No neighboring
bundle/interpolation validation or runtime promotion. First objective init costs
0.42–0.48s/process. Evidence `.development-artifacts/corner-envelope-benchmark-2000/`,
raw metrics and reproduction in `docs/performance/operations.md`.

### Whole-intersection 1HB campaign running — December 3, 2026

User authorizes full BP-pair×angle sweep with piercing checked during direct
compact fits. Active root `.development-artifacts/corner-1hb-intersection-v2/`;
controller script `scripts/run_corner_1hb_campaign.py`, two numerical workers,
checkpointed SQLite queue,73,250 conditions:HC21² + square32²,25 angles30–150° by5,
both native polarities, canonical azimuth0. This is the **intersection** grid,
not the superseded retained-tip census. No runtime promotion.

`experiments/corner_1hb_inputs.py` constructs independent incoming/outgoing arms
using actual native Extrude, Make Cluster, Move/Rotate, terminal resizing,
explicit directed ligation and extra-base edit commands. No fake Corner feature.
Axes intersect at the requested whole BP addresses; actual final frames/angle
are independently checked. Native rigid-atom miter clearance sets the retained
tips;32bp duplex is kept on each arm after clearance. Both native helix
polarities stay paired with their complementary strand; phase constants locked.
Shortest native contour-screened1..8 inserted T bases are recorded. Explicit
reciprocal ligations are intentional corner seams, not substitutes for ordinary
lattice crossovers. Saved/reopened histories independently replay before solving.

`experiments/corner_1hb_solver.py`: direct200iteration compact fits, whole-model
and isolated-seam piercing/contact/bond/angle gates every50iterations and final.
Keep best passing checkpoint, never a low-cost pierced result. Up to3 deterministic
starts with400iteration geometry repair. Source topology/sequence/fixed atoms
remain exact. Every condition independently reopens/replays its source, repeats
all numerical trials and compares coordinates within1e-8nm before sealing.
Canonical anchor/fit arrays retain actual ordered chemistry. Source code archive,
input recipes, per-trial arrays and exact defect identities retained locally.

v2 pilot8/8 solved/replayed with0nm discrepancy;13 pierced intermediate
checkpoints rejected (HC30° and square30°). Four condition/construction/admission
tests plus three export-gate tests pass. Original v1 pilot is superseded by v2
(execution safeguards and explicit canonical arrays added); do not resume v1
against current sources. Initial off-diagonal construction check was exploratory,
not library admission; v2 pilot supplies complete recipes and replay evidence.

Full sweep launched in-session, log `.development-artifacts/corner-1hb-intersection-v2-run.log`.
Use `uv run python -m scripts.run_corner_1hb_campaign --status` for live counts;
repeat `uv run python -m scripts.run_corner_1hb_campaign` after interruption to
resume. `execution.json` identifies the controller PID; SIGINT drains active
cases. One controller per root. Stops new work below4GiB free space or if a
worker detects changed implementation. Worker processes recycle every32cases.
On completion, `scripts/export_corner_1hb_campaign.py` atomically exports sealed,
passing/replayed entries to the campaign's `library/`, recording unresolved/error
counts explicitly. Export rechecks isolated/whole piercing even if a positive
aggregate flag is present. No automatic production installation. Interpolation,
arbitrary azimuths, whole-bundle transfer and alternative connector topology
coverage remain separate qualification work.

### 1HB sweep acceleration and eight-worker resume — December 3, 2026

Supersedes two-worker execution note above. Paused after114 solved checkpoints
for cache isolation and throughput work, then resumed with8workers:
`uv run python -m scripts.run_corner_1hb_campaign --workers 8`.
Log `.development-artifacts/corner-1hb-intersection-v2-fast-run.log`;
`--status` remains the authoritative read-only queue count. Source/manifest
revisions are preserved under `execution-revision-1/` and `acceleration-v1/`;
initial full implementation archive remains unchanged. Do not discard those
revision records or try to resume v1 with current code.

Same32 inputs, two complete regenerations each: original2workers20.64s;
original8workers8.04s; optimized2workers11.11s; optimized8workers5.10s(4.05× overall).
Worker peak RSS sum2.26GiB at8workers, within existing8GiB validation scope.
Source authoring excluded from replay benchmark; do not treat throughput as a
full-sweep ETA. Every candidate array and non-timing audit verdict matches its
original qualification, including rejected pierced states. Nine focused tests
(condition/native construction/copy isolation/export gate/existing clash oracle)
pass. Ordinary preview/production unchanged.

Optimizations: copy selected candidate atoms only, retain read-only fixed atoms;
use existing native-order accelerated clash query inside isolated strict audit;
per-worker disposable display cache with multiprocessing finalizer avoids shared
SQLite contention. Full piercing checks every50iterations and at completion,
fixed-atom/topology invariance, independent source/numeric replay all retained.
The temporary cache-isolation comparison initially compared JSON lists against
Python tuples; normalized comparison and every saved coordinate then matched
exactly. No scientific mismatch was found.

Higher-throughput execution also exposed starvation of read-only queue status
queries behind frequent SQLite checkpoint writes. The controller was drained
safely, then queue journaling changed to WAL with a single-snapshot status read.
`execution-revision-3/` preserves before/after controller sources and prior
manifest; numerical code and accepted entries are unchanged. Live status now
works concurrently with eight workers. Latest active log:
`.development-artifacts/corner-1hb-intersection-v2-fast-run-wal.log`.
At the last in-session check537 conditions were solved/replayed, no unresolved
or errors yet; use live status rather than treating this count as final.

## End to side Full preview handoff — December 5, 2026

Join now tries the runtime-qualified compact Corner provider with exact endpoint
matching and no diagnostic repair. Recognize recorded End to side/Corner T
commands as 90° shard consumers. Validated native preview replaces provisional
miter cylinders with Full DNA. Preview executes/replays the native command;
Apply checks source/inputs and the prepared native-result/provider fingerprint,
then records that result through ordinary feature recording and reuses the
checked display packet. The prepared cache is bounded and document/revision/
provider-owned; derived coordinates are not authored geometry/history.

The fresh 4×4 Crossbar/Stem fixture at bp48 depth1 matches **0/16** runtime seam
pairs. Native fitting/checks are retained, with explicit fallback metadata;
this integration does not establish new library coverage or promote the
experimental complete 1HB corpus. Same-document updates remain immediate in
the provisional miter view. Headless replay, visible Full inventory, exact Apply
geometry reuse and browser cleanup pass. See `docs/cluster_join.md` and
`.development-artifacts/join-full-preview-20261205/` for evidence.

Join guidance now lives in hover tooltips, with coarse indeterminate solve-stage
progress. Provisional miter cylinders use the uniform Extrude ghost material.
Depth admission uses oriented face-frame layer counts (4→2, 6→3), reserving a
continuous side layer if short connections remain. T-shape3 benchmarks: actual
native-prefix headless totals16.382s/14.720s at depths1/2; equivalent browser
active totals27.297s/26.573s including Apply/render, excluding review pauses.
Both replay; no source part changed. See `docs/cluster_join.md` and local
`.development-artifacts/join-tooltip-depth/` evidence.

T Join connectivity traversal optimized December5: replace per-node subtraction
of the complete visited dict-key view with neighbor membership checks. Actual
T-shape3 reinforcement including replay0.503s/0.252s (depth1/2); total headless
8.504s/7.681s. Runtime square90 (526 variants) and read-only diagnostic full1HB
square90 (2,047 variants) both remain0/16 exact pairs, even after diagnostic
side/direction-label permutations. Closest anchor residuals exceed1e-6nm;
layout/insert counts also differ. No lookup tolerance, authored pose, routing,
phase constants or molecular placements changed. See docs/cluster_join.md and
`.development-artifacts/join-traversal-optimization/` for reproduction evidence.

## End to side uses canonical solved offsets — December 5, 2026

User clarified that Join should replace its independent corner trimming pass
with the library's solved offsets (not preserve every duplex base). Algorithm 4
now selects corner cuts/insert lengths from immutable packaged square 90°
`join-offsets-v1` (2,048 constructions from completed 1HB source). Continuous
local intersections are retained; fractional queries use outward adjacent
reference stations and are explicitly candidate selections, not exact phase
matches. Library offsets/counts are never independently adjusted. Native plane
clearance/contour checks reject candidates and whole-join validation remains.
Non-corner short connections unchanged. No fitted archive atom poses installed.
Feature params bind table SHA256; old 1–3 construction/replay retained. UI/headless
End to side default 4. T-shape3 depth 1/2 native preview+Apply8.488s/7.095s with
independent replay; Full still uses native fitting for non-exact endpoints.
See docs/cluster_join.md and `.development-artifacts/join-library-offsets/`.
