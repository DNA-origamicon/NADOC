---
name: project_corner_primitive
description: Native Corner and Bevel tools, replayable routing/truncation, approved Corner seam geometry, Full preview, validation and limits.
metadata: 
  node_type: memory
  type: project
  originSessionId: 2716c75a-b4c8-4c6c-9b45-def883afa1b3
---

# Corner tool — November 23, 2026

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
