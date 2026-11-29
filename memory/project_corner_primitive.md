---
name: project_corner_primitive
description: Native Corner and Bevel tools, replayable routing/truncation, approved Corner seam geometry, Full preview, validation and limits.
metadata: 
  node_type: memory
  type: project
  originSessionId: 2716c75a-b4c8-4c6c-9b45-def883afa1b3
---

# Corner tool — November 23, 2026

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
changes five of six. Side/polarity permutations and endpoint-retreat searches
remain untested. Do not treat equal insert lengths as a reusable HC placement.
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
