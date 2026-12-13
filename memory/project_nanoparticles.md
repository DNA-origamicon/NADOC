---
name: project-nanoparticles
description: Display-layer nanoparticle authoring and automation.
---

# Nanoparticles

**December 12 priority 1 incremental attachment rendering completed:** one stable
controller registry now owns disjoint helix inventories. Structural relocation,
native poses, deformation and selection use the same current owners; retired
entries reject writes. Cylinder picking resolves mesh-local IDs. Shared boundary
arcs and extra-base endpoint frames refresh without replacing retained buffers;
raycast bounds follow pose/scale changes. No idle consolidation rebuild remains.
The entire affected corona is preserved: first/second cases replace 280/410 of
16,394 nucleotides, retaining 16,114/15,984 entries and their buffers/matrices.

Final frozen code: 196 tests across 23 focused frontend files pass; six fresh
isolated native app samples pass pose/geometry parity, physical next input/cancel,
straight/deformed views, picking/selection, save/reload and independent 15-command
replay. A final consecutive prepared/immediate pair also passes with three
controllers, existing bindings, undo/redo/revert and 16-command replay. Complete
native-frame/next-presentation medians: 1691.7 → 1385.8 ms (18.1%) and
2091.9 → 1752.9 ms (16.2%). Scene update: 259.5 → 51.1 / 248.1 → 52.4 ms;
no delayed rebuild after 3.5 seconds idle. Second cold load regresses
4099.2 → 4963.6 ms. Draw-to-presentation gaps increase by 89.3/101.5 ms, already
included in complete attachment time. Picker/save/reload medians improve, but
three software-rendered samples and a recorded baseline do not establish
causation or no regressions.
Attachment remains over one second. Full rebuilds remain for unsupported
topology/preview/simulation ownership changes, not these committed attachments.
Original workspace design unchanged; `main.js` delta: 0. Owned app roots and
temporary captures cleaned; changes uncommitted. Evidence and reproduction:
`.development-artifacts/np-incremental-render-20261212/summary.json`.

**December 12 four methods implemented and verified in app:** cheap feasible
starts now precede ranked algebraic search while retaining its full bounded
fallback and native root/collision checks. Fresh canonical display records can
feed preparation only for the exact document/session/revision/source; lossless
column transfer stays inside the existing private input bound and falls back to
native rebuilding. Captures are consumed once and replaced before new emission.
Sparse atomistic bridge loops skip strands outside the existing emission scope.
Only isolated attachment workers control cyclic GC; cleanup is counted before
readiness/completion, including failure paths. Parent GC policy is unchanged.

Three fresh-server/browser runs per case before and after, using the same native
14-command Plasmonic prefix (published/audited, no snapshot shortcut). Real
selection through native-complete frame/presentation medians: first 2240.30 →
1691.70 ms (24.5% faster), second 2584.70 → 2091.90 ms (19.1%). Picker preparation
1360.0 → 1429.5 / 1302.0 → 1254.8 ms; summed preparation + attachment medians
3600.3 → 3149.0 / 3996.5 → 3372.9 ms. Source load 5212.3 → 5581.9 /
4075.2 → 4099.2 ms; save 23.5 → 22.8 / 22.9 → 19.2 ms; same-session reload
3760.3 → 4416.8 / 3803.3 → 3856.3 ms. Software llvmpipe rendering, three repeats,
variable cold load times: neither subsecond attachment nor no surrounding
regressions is established. ISSUE-352 remains open, especially first-case reload.

All native/display parity, immediate rendered-pose checks, next input/cancel,
save/reload, independent 15-command replay and visible/offscreen/restored/empty
controls pass. Both final screenshots inspected. 145 unique focused backend
checks pass, including original 19-command Plasmonic history replay; original
file SHA 2e821a5e… unchanged. Exact pre-change NP engine 61fa92c1… and affected
duplex/biotin/CPD source manifests are authenticated archives; saved pins are
never rewritten. CPD archive integrity only, no physical experiment. Scoped lint
and diff checks pass; whole-repository lint retains nine existing errors.
`main.js` delta: 0. All owned app roots cleaned. Evidence, individual repeats,
limits, source hashes and reproduction scripts:
`.development-artifacts/np-four-implementation/summary.json`.

**Earlier December 12 four-method latency exploration — before implementation:** isolated
source overlays tested cheap-first placement (A), reuse of already-required native
display geometry with measured transfer (B), strand-scoped sparse atomistic root
work (C), and worker-local cyclic-GC control with final collection counted inside
attachment time (G). Same native-replayed 14-command benchmark input, one warmup
plus five measured repeats per case. A/B/C individual attachment reductions were
17.0%/7.7%, 16.3%/4.2%, and 5.7%/−0.4% (one-/two-tether cases); G saved
11.3%/9.7% against its fresh control. All four together: 1442.41 → 908.21 ms
and 1743.42 → 1249.03 ms (37.0%/28.4%). Including real native response
preparation: 994.71/1351.15 ms, maxima 1066.53/1415.11 ms. Combined measured
leading display and following response medians improved, but standalone B showed
leading-stage regressions; no general no-regression or subsecond guarantee.
Browser, commit/journal, startup and unrelated processes were not measured.
144 commands across the final two rounds succeeded; unchanged input geometry,+B/C/G output-coordinate parity, and scoped/full output parity checked. A chooses
a different valid first-case pose; second-case coordinates match baseline.
B needs revision-bound capture/invalidation/worker wiring; G needs production
exception/cancellation cleanup and peak-memory validation. Additional native Full
projection batching (D) was screened but had mixed/noisy gains. No prototype was
promoted, no source part changed, disposable overlays removed. ISSUE-352 stays
open. Evidence/scripts: `.development-artifacts/np-four-methods/summary.json`,
`final-results.json`, `gc-results.json`, `run_final.py`, `run_gc.py`.

**December 12 matched benchmark — algebraic starts regress latency:** rebuilt
the original 14-command Plasmonic benchmark prefix through native history and
compared archived engine 405c79c3… against current code in isolated interpreters.
One warmup then three measured Attach commands per case/engine; all succeeded.
Median preparation + native evaluation: first 1061.08 → 1232.10 ms (+16.1%),
second 1328.22 → 1624.28 ms (+22.3%). Placement alone: 211.97 → 390.64 ms
and 419.68 → 643.41 ms. Second still accepts the old contact-twist solution,
after 26 rather than 18 constraint queries: all eight new starts add checks
without replacing its previous search. These are backend timings, excluding
browser/render/IPC/import and prefix replay, not end-to-end app measurements.
No production code was changed by this benchmark; source bytes unchanged.
Script/raw repeats: `.development-artifacts/np-algebraic-start/benchmark_compare.py`
and `benchmark-comparison.json`. ISSUE-352 records the performance regression.

**December 12 obstacle-aware algebraic starts:** new attachment/automatic-placement
commands rank algebraic starts before the current-pose search. Single links use
native graft radius plus rigid overhang reach and root-band-projected obstacle
normals. Multiple links align the graft layout to reachable endpoints by proper
SVD rotation, resolve outward radial orientation, and use exact two-sphere
intersection for two links. DNA capsules, protein spheres and other NP spheres
all guide the coarse ranking, including multi-link cases. This selects the best
of a finite geometric family, not a global optimum or proof of feasibility.
Full native closure, root-bond, corona and exclusion checks remain authoritative;
coarse overlap cannot veto a fine-clear pose. Fixed-center mode stays rotation-only.
The bounded fallback retains current-pose and deterministic orientation attempts.
Engine 405c79c3… is archived (74 files) so historical commands retain their
original placement ordering. New helper: `nanoparticle_algebraic_start.py`.
Evidence: `.development-artifacts/np-algebraic-start/`. `main.js` delta: 0.
Validation: 34 geometry/solver tests, six native/replay/archive checks and one
isolated app save/reload/visual-control flow passed; screenshot inspected and
scratch cleanup verified. The exact original NP12 → OH111 command remains
unresolved (35.98 s), with source SHA 2e821a5e… unchanged. Full lint reports nine
existing errors in unrelated files, none in this change.

**December 12 manual-movement fix (ISSUE-350):** preview now reads native
root/link/graft endpoints and simultaneously preserves rigid distances and
coincident graft joints, including both native/export root bonds. Contact-off
does not disable attachments. Apply remeasures the native result (3e-6 nm
tolerance); legacy single-link/preconstrained moves also validate. The old
c0fbbd96… engine's 73-file authenticated archive preserves existing history.
The prior NP12 F20 inputs are rejected from a native replay of F19; the current
19-command Plasmonic history verifies with unchanged file bytes. No authored
source geometry was repaired or replaced. Native 1/2/4-link tests and both real
preview/Cancel/Apply flows pass. Evidence: `.development-artifacts/np-manual-constraints/`.
Automatic bounded-search misses remain separate. `main.js` delta: 0.

**Earlier December 12 NP12 / OH111 assessment:** existing Plasmonic F20 moves NP12
9.010857 nm and rotates it 62.646445° while retaining its first attachment
(saved label OH2). F21 successfully adds OH111, moving another 2.821910 nm /
22.011933°. Read-only recorded snapshots show unchanged graft definitions,
OH111 and other nanoparticle poses across F20. However native reads show the
existing tether radius increases 3.614206 → 3.842668 nm, and its exported
root bond stretches 0.203557 → 0.580244 nm (fast native: 0.172729 → 0.583791).
F21 preserves those changed values. Manual tether movement applies explicit
transforms without root reconstruction/fitting; the successful retry therefore
solves different constraints. Do not recommend movement as a safe workaround.
Two-link analytic proposals
depend on initial orientation; bounded fallback can miss placements reachable
after a manual move. The failed candidate trace was not saved, so no exact
rejecting obstacle is established. The manual-movement defect is now resolved
under ISSUE-350; automatic search coverage remains a separate limitation.
Only picker wording changed: “Couldn’t find a collision-free attachment.”
Numerical engine sources/pins and the user’s successful
part remain untouched. Fourteen focused tests and actual menu/picker error
display passed with all browser mutations intercepted; 29 isolated smoke checks
passed and scratch cleanup was verified. Evidence under
`.development-artifacts/np12-attachment-review/`; `main.js` delta: 0.

**December 12 right-click identification:** part nanoparticle menus now start
with `Nanoparticle N`, using the one-based index in the complete saved particle
list (including hidden particles). Hover exposes the persistent UUID. This is
a display ordinal, not a stored name: deletion can renumber later particles.
No model/schema, geometry, attachment identity or construction-history changes.
Focused subsystem tests and real right-clicks on Plasmonic particles 2, 3 and 5
passed; source bytes were unchanged. Seven unit tests and all 29 isolated smoke
checks passed, with scratch cleanup verified. `main.js` delta: 0.

**Current integration authorization:** the user accepted the stage22 result and
authorized commit, pull, conflict resolution and push. This records permission,
not completion of those steps; the one-second target remains unmet.

**December 12 algebraic sphere-contact correction — native and app qualified:**
User explicitly narrowed the next implementation to the algebraic contact
correction. Two-link proposals with clear fixed duplexes can now rotate the NP
about the line through its world graft points. The nearest contact exclusion
angle is solved trigonometrically; both grafts remain fixed. Recheck every defined
collision class after each proposal, at most four corrections, with the existing
general fallback retained. Native emitted geometry and original saved engine pins
remain authoritative. This does not add free-corona versus static collision coverage.

Stage22 focused checks: 35 pure tests and 6 native tests passed, including changing
contacts, degenerate/unreachable cases, fixed-center exclusion, other-class rejection,
real Plasmonic root/geometry equivalence, existing 2/4-anchor replay and the real
second attachment's independent replay. The second native command uses one contact
correction, 18 global gap queries and no generic collision polish/derivatives.
In one paired warmed numerical-only probe, disabling/enabling only this shortcut
gave 433.38/85.21 ms (74/18 global queries; 126/0 contact derivatives). This is not
app latency or a percentile guarantee.

Stage22 D3D12 app runs through the ordinary selection controller and UI attachment
handler passed: first 1609.9 ms, second 1819.6 ms to native final-frame checkpoint.
The timed overhang selection used those application paths; only the following
next-input probe used physical pointer input. Browser-observed prepared readiness was
1086.4/970.1 ms. First worker/browser wall-clock drift was 2041.5 ms, making its
exact cross-clock worker-ready estimate unusable; browser monotonic completion
is unaffected. Both pass 16394 native records, NP poses, physical next input,
visible/offscreen/restored/empty controls and independent 15-command replay.
First also passes Undo/Redo, Revert/Undo and 16392 native sequence-label positions.
Second preserves its original link and uses one contact correction, no generic
polish; app numerical iterator 136.2 ms, worker evaluation 987.7 ms. The target
remains unmet. Inactive-overlay and duplicate-footprint edits were included in the
combined stage22 app run; their isolated timing benefit was not measured. Test-only
host GC attribution adds observer overhead, so the whole app delta versus stage20
is not isolated correction benefit. Final isolated smoke
passed 29/29, including console/render, Close Session and assembly exit. All three
owned launcher roots are absent; three reviewed PNGs (1048307 bytes) were removed
after dependency/open-handle checks. Compact timing/replay/cleanup evidence and the
4914-byte timing script are retained under `.development-artifacts/np-one-second/22-*`.
All 73 numerical manifest files remained frozen throughout validation. Source SHA
unchanged, no source design or historical pins changed, main.js delta0. No commit or
push had occurred at this validation checkpoint; see the later authorization above.

**December 12 NP attachment minimum-path target — not yet met:**
User explicitly requested a new goal: at most1s picker/worker preparation and
at most1s from the real overhang click to complete native feature resolution,
correct NP/conjugate display and acceptance of the next input. Work is focused
on this feature. Do not treat the older paused architecture goal below as current.
The goal itself did not authorize commit/push or an authored derivative; the later
explicit integration authorization is recorded above.

Previous qualified unprofiled hardware samples (stage20, RTX2080SUPER/D3D12):
first attachment complete1683.7ms; existing NP to second-nearest OH2820.0ms.
Exact worker-prepared messages occurred952.4/1049.95ms after picker opening;
browser-observed readiness was1175.6/1114.1ms. Cross-clock resolution/drift
estimates are1.15/1.05ms, not bounds on unseen system-clock adjustments.
Both pass the full16394-record native display
oracle, rendered NP/strand poses, existing-link preservation, independent15-command
replay and physical next-picker input. First also passes actual Undo/Redo,
last-feature Revert/Undo and16392 native sequence-label positions. Source SHA remains
c0d31366225ada056190e68a0f892520c04ba0dc4c9a26573777a4497144f20e.
These are single samples, not a worst-case/percentile guarantee. Immediate OH
selection and consecutive authored operations remain to qualify. The v2 stopwatch
ends after the complete native CPU draw and next browser presentation opportunity;
it is not a GPU fence and is not directly comparable to the older extra-frame clock.

The production path now reuses the exact prepared source/worker/native geometry
and obstacle index, scopes command-local source validation and root measurements,
transfers a revision-owned native update, waits for actual completion without
polling sleeps, and preserves the original history prefix and atomic Undo commit.
Root/link/collision/native-emission checks still run; no history rows are repinned.
Full DNA controller rebuild remains necessary until partial ownership is corrected.
Stage14 profiling isolates751.8ms of an840ms final draw in GPU program first use.
Stage15 batched capsule queries passed54pure+6native tests and reduced the second
headless evaluation1200→1128ms; app timing was pending at that checkpoint and the
change was included in the later combined app runs. Stage16 eliminates duplicate
palette graph work and reuses the controller's map;101focused frontend tests pass.
Stage17 identified deletion/recompilation of the identical crossover line shader;
retaining its material cut the final draw to118.7/67.0ms in stage20. Endpoint-only
native root emission, combined completion+atomic publication, fresh-normal mode
initialization, hidden sequence work and exact incremental straight maps passed
focused tests and native app checks. Stage20 client sync remains411.7/425.5ms,
including213.6/211.9ms full DNA controller rebuilds. Worker evaluation681.8/1612.7ms;
host commit102.0/378.9ms. Second local-update preparation338.1ms is unassigned
variable cost; the203.3ms snapshot occurred before job start, not inside it.
Stage22 host observations include thread/caller/clock/GC attribution; no GC policy
is changed. Evidence is under `.development-artifacts/np-one-second/`;
stage20-summary retains this earlier checkpoint and stage22-summary supersedes it
as the current qualified report. Stage20's synchronous post-stop audit cost161.6ms
in the first case before the physical next-input probe; do not call this production
latency. Stage22 final smoke passed 29/29. Immediate/consecutive app cases remain
unqualified. main.js delta0.

**December 12 focused NP attachment — first-feasible placement qualified:**
User narrowed work to the first two NP priorities; do not resume generic
incremental architecture automatically. New operations stop at the first valid
sphere/capsule pose. Single-link proposals are lazy; two-link proposals use
exact tether-sphere intersection circles clipped by root-direction bands.
Unresolved circle poses seed bounded collision polishing, with one extra repair
if exact closure reopens overlap. Analytic closure/root Jacobians and a spatial
capsule index replace repeated full molecular searches. No upper anchor-count
admission limit in the new solver; eight-link pure cases pass. Native emitted
geometry checks remain, and saved numerical rows retain original engine pins.

Final actual-pointer app results on unchanged Plasmonic: first attachment
7900.4ms (previous7445.8ms; no improvement); already-attached NP to second-nearest
OH9313.1ms (previous15091.3ms;38.3% lower). These are single runs, not percentiles.
Warmup20500/19307ms excluded, no predicted target solved. First geometry math
50.6ms, preparation1020.8ms, emission/checking776.4ms; second math1398.0ms,
preparation1513.5ms, emission/checking735.2ms. Second commit1025.3ms and client
post-refresh tail2709.4ms remain. One-second completion NOT achieved.

Both app runs verified all16394 native display records, NP/strand rendered poses,
visible/offscreen/restored/empty controls and independent15-command replay after
the stopwatch. Native second attachment preserves the original link. Final
focused group33passed62.93s; capsule distance32passed; spatial index12passed;
archive/history contracts also passed earlier. Ruff/diff checks clean. Initial
second-case attempt exceeded60s; corrected with circle starts and bounded repair,
not weakened tolerances. Final engine eb8ac28df8b91562ee2ed3087950d914c6cfd8e3c912b76bb539bd4fe4f0b9b4.
Source SHA c0d31366225ada056190e68a0f892520c04ba0dc4c9a26573777a4497144f20e unchanged.

Evidence: incremental-editing/12-summary.json,12-final-implementation.json,
12-tests.json and append-only benchmarks.jsonl. Reviewed screenshots and owned
scratch pruned per12-cleanup.json. No authored derivative delivered, no commit/push,
main.js delta0. Broader persistent goal remains paused. Next bottlenecks are native
geometry/index preparation, whole-model application/commit and browser refresh;
limit subsequent work to the scope the user chooses. Bounded proposals can miss
valid poses. Inherited free-corona/static exclusions and moving-coating semantics
remain incomplete; virtual capsule acceptance plus final native point checks is
not a certificate of every final capsule envelope or atomistic validity.

**December 11 incremental architecture — archived NP engine dispatch qualified:**
Stage11 installs the exact 63-file source archive under backend/engine_archives,
with archive/member hashes verified before isolated interpreter execution. Only
registered host-owned implementations dispatch; documents cannot supply code.
Native runtime pin and source schema roundtrip checks remain mandatory. Native
publication/occupancy/loop guards still run. Current unchanged pin takes ordinary
path; tests force changed-current dispatch and replay all 14 saved Plasmonic rows.
18 tests passed22.85s, including native jobs, exact authoring-result comparison,
tampering/runtime refusal and timeout cleanup. Linux watchdog uses stable process
start ticks (WSL wallclock-derived process timestamps caused an initial false death).
Archived path has subprocess/full JSON costs and is not a performance shortcut.
Future incompatible schemas fail explicitly; unpinned host helpers remain current.

Actual app current-pin regression7445.8ms, warmup14015ms, baselineGET2381.668ms;
16394-record display oracle and independent15-command replay passed, source hash
unchanged, no gates skipped/deferred. No one-second claim or speedup inferred.
Report11-archived-engine-app.json/log and append-only benchmark ledger retained;
reviewedPNG removed, owned root absent. GoalACTIVE. Next numerical optimization
can retain original saved pins through real archived execution. Generic scoped
validation, persistent renderer and idle/manual audit integration remain pending.

**December 11 incremental architecture — multi-anchor worker profile (no solver changes):**
Stage10 actualsecond-nearest alreadyattachedNP with VARIANT_PROFILE=1 passed
full16394recordoracle+15commandreplay, sourceunchanged. Profileinflated completion
20823.9ms (NOT comparable directly to unprofiled15091ms). Warmup12711ms. New
Playwright timing instrumentation works: baseline seedGET2461.188ms beforeselection.
Worker16.081s: distal_poses11.784s;15SLSQP minimizations11.776s;6497molecular gap
calls9.505s;PoseClearances6498calls8.686s. Numerical differentiation7.317s inclusive.
fitting_geometry13calls1.492s;historyassessment0.246s;resume deep copy0.208s;
resultencoding0.390s;fitting_source4calls0.306s. Do NOT sum inclusive numbers.
Main multi-anchor bottleneck is iterative solver/clearance, not historyvalidation.
Single-anchor algebraic path is not used for2+anchors; parallel distal transport
is also currently limited by caller to1anchor (often algebraic succeeds first).

Numerical changes require truthful engine-version handling: saved source fitting
rows and current contract both pin implementation9e0cfc968b14755491f8eecfd0bf294aeff8c87e55802c7e8d9a61eec4051938,
runtimea2f107c2592b6419ecdd41ceb2dd6ff2496d5f677150bd6965a838eac8ad1864.
Changing any pinned source would invalidate saved history. Do not re-pin saved
features, waive mismatches, or call a numerical change a schema-only equivalence.
Existing part_numerical_schema_compatibility is ONLY reviewed nonnumerical schema
transitions; no NP engine runtime dispatcher found. For reference, captured exact
63pinnedsource/datafiles(1,687,651rawbytes) into local evidence ZIP
incremental-editing/10-engine-source-9e0cfc968b14.zip (480641bytes), verified every
filedigest and manifesthash. This is code evidence ONLY, not an installed legacy
engine or executable dispatch. No authored structure created/delivered.

Next: replay-compatible engine execution/version architecture before numerical
optimizations; then explore exact/batched clearance or multi-anchor algebraic fit.
Generic incrementalvalidation and persistent renderer still needed for scaling.
Profiletop70 retained in10-second-anchor-profile-summary.json; rawprof191296bytes
and reviewedPNGpruned, ownedrootverifiedabsent. Logs/manifestupdated; goalACTIVE.

**December 11 incremental architecture — native geometry delta transport LIVE:**
PreparedDisplay now carries a version1 geometry_delta with exact base/target
DisplayResult keys, changed helices, scoped compact posed geometry/axes and straight
geometry/axes. After native commit, adopt_transition retains it only on the exact
live candidate/revision; it never recreates a closed session. Session revision
advance/rollback retires it. GET /design?include_geometry=true&compact_geometry=true
accepts optional geometry_base_key; exact matching current transition returns a
complete design/validation response with changed geometry, otherwise full geometry.
Full embedded responses expose geometry_key. No authoring or validation gate skipped.

Frontend geometry_baseline.js keeps one private structuredClone of compact native
geometry, owner/document/loadout/revision scoped; no mutable scene arrays are used
as evidence. It validates delta scope/keys/version and reconstructs a complete owned
projection; absent straight baseline or invalid delta triggers full GET fallback.
Existing refreshCommitted doc/revision/loadout/job guards still run before remember
or adoption. Full scene rebuild remains: this is wire incrementality, not persistent
rendering. Cloning/merging all geometry stillO(model), deliberately isolates concurrent
refreshes and animation. Client prepareNanoparticleAttachment seeds native baseline
with a full private GET during picker warmup concurrently with worker preparation;
late/failed preparation safely uses full refresh. Future initial-load baseline delivery
should replace this extra preselection GET. Baseline context retains scalar IDs only.

Tests26backend+46frontend pass; finalowner/frontend checks8+19 and closed-document/
mixed-wire8+3 pass. Native app09 unattached:7953.4ms completion,13582ms warmup,
delta23helices,GET164.2ms(server98.1),5,057,106decoded/885,928compressed bytes.
Second-anchor case09-second:15091.3ms completion,12932ms warmup,delta23helices,
GET148.3ms(server96.4),5,177,740decoded/905,621compressed. Existing binding retained;
new target second nearest. Both full16394-record oracle +15-command independent
replay pass. Second-anchor commit begins10769.9ms, lasts1355.1ms: multi-anchor
execution is a major outstanding bottleneck. Unattached precommit3093ms,commit1189ms,
then~3.4s after geometryHTTP completes. Wire is materially smaller, end-to-end not
improved vs preceding single runs. No experimental performance bypasses enabled.

Detailed baseline setup HTTP timing missing because browser startup resource buffer
filled; overall warmup measured. E2E instrumentation now uses retained Playwright
request timings for next run (not yet exercised). Native source unchanged; both
screenshots reviewed/pruned, roots absent, logs/stages updated. Goal ACTIVE.
Next: trusted command writes/incremental execution and persistent scene updates.
All-command integration, background/manual full audits, scaling and reliable<1s
remain incomplete. No commit/push. Current e2e source flag partial-selection only
retains hidden-bead experiment; renderer ownership corrections are production.

**December 11 incremental architecture — partial render ownership prerequisites:**
DisplayGeometry now indexes native/bound/derived sites by helix and supports
replaceHelices, removing stale pose bindings and derived keys while retaining
unrelated live vectors. Rejects undeclared helix payloads and simulation-active
partial replacement before mutation. Structural overlays use it, including fluoro
bindings. structural_entry_ownership builds active backbone/slab/cone entries and
routes selection color/scale/false-color writes to their actual controller; retired
entries have no writer. Cross-helix cones check both endpoints. Hidden suppression
now includes all changed IDs, including __np__ carriers, across hide/show.
Matrix-only patch previously silently excluded synthetic IDs; it now declines
mixed/synthetic changes. A second edit while an overlay exists also declines that
path and rebuilds rather than writing the hidden base controller. Structural
overlay still uses delayed consolidation: persistent chunk renderer NOT done.

37 frontend tests passed3.00s, including real store subscriber with stubbed GPU
allocation for replacement vs retained entries, native pose lookup, hidden NP
carrier suppression and second-edit full fallback. CPU synthetic frame benchmark:
100k records,10 changed, indexedpatch median0.0115ms vsfull187ms; excludes geometry
generation, transport, mesh construction and GPUdraw. Actual native app08 full
refresh7861.9ms, warmup13686ms; full16394-record oracle and15-command replay pass.
This app run is a regression, NOT partial NP transport qualification or proof of a
speedup. Sourceunchanged; screenshotreviewed/pruned; ownedrootabsent; logsmanifest
updated. Removed obsolete renderer source replacements from e2e partial-selection
flag (ownership nowproduction); its separate hidden-bead experiment remains.

Goal ACTIVE. Next: canonical revision-owned geometry patch transport and persistent
mesh chunks with complete presentation/picking coverage. In-place matrix patches
still need canonical native frame refresh qualification; nativePoseBatch partial
receipt remains test-only. Do not claim current partial overlay is scalable or
fully qualified across simulations/representations/cluster gestures. No commit/push.

**December 11 incremental architecture — native occupancy publication:**
Common mutable `publish_replacement` now stages `part_occupancy_state` evidence,
validates total conflicts, and adopts only after successful native publication.
Removed duplicate earlier occupancy check in set_design; the publication-boundary
gate remains mandatory. Skip coverage unchanged. Cold candidate builds an index;
subsequent replacements call OccupancyIndex.prepare_complete: exact all-strand
projection comparison establishes changed/deleted strands, only changed lanes
are swept. This is still O(model) comparison; direct command-owned prepare patches
remain the final target. No caller-provided partial scope is trusted here.
Revision changes/rollback retire session evidence; Undo/Redo and other edit paths
keep full native checks. Failed/rejected publication never adopts a patch. Cache
adoption failure cannot undo an already successful publication. Duplicate-ID
projection refusal retains native gate instead of silently coalescing IDs.

71 collision/skip/job/transaction/ledger regressions passed6.20s; subsequent6
focused tests passed4.54s including genuinely recorded native NP attachment reuse
and rejected duplicate occupancy with unchanged source/index. Corrected one old
import fixture to detach before same-ID load (shared-owner join preserves live data).
Synthetic scaling stage07: 100k strand projection transaction237ms vsfull609ms;
known local-delta path remains~0.02ms fromstage02. App07 actualpointer8339.6ms,
warmup12026ms; commit1393.8ms,GET474.1ms. No observed end-to-end gain vsprior8026.3ms;
single cold-index attachment does not exercise reuse benefit. Geometry16394records
and independent15-command replay pass; sourceunchanged. Reports/log/manifest saved;
screenshot reviewed/pruned and ownedroot verifiedabsent. Goal ACTIVE, notcomplete.
Next: command-owned writes and revision-owned response/render deltas; current
projectionbridge does not justify dropping other full checks or claiming O(changes).

**December 11 incremental architecture — scoped display generation bridge:**
Native NP attach append now stages affected geometry before publication and saves
an exact derived display cache only after successful native commit. New modules
`attachment_geometry_dependencies.py` and `attachment_display_transition.py`.
Footprint includes old/new domains, child cluster and domain/base memberships,
bound overhang/duplex hosts and every surface strand of affected NP owners.
Unsupported/global providers or absent exact baseline retain native full generation.
Pose and straight caches match full native geometry, including inverse attachment.
Only host-admitted NP attach append attempts preparation; immutable models excluded.
Cache failures cannot reject a valid edit or turn successful publication into failure.
Provider identity includes the new adapter. This is a migration bridge: whole-model
comparison/keys/packet merge remain O(model), and its dependency contract is a whole
source barrier, NOT scoped validation evidence. Full validators and full browser
transport/render remain. No experimental UI speedups promoted.

43 focused tests passed (11.36s), including jobs/capture/geometry. Five existing
capture failures were stale test setup: same-ID load joins the current live owner.
Tests now explicitly detach for replacement and verify join vs real reopen behavior.
Native actual pointer benchmark `06-scoped-cache-app.json`: 8026.3ms completion,
12828ms warmup separately; commit1314.4ms(server1309.1), GET499.4ms(server388.2).
23 changed helices,10040 generated records total across straight+posed. Compared
16394 displayed records to full native oracle; rendered poses and independent
15-command history replay passed after timing. Source SHA unchanged c0d31366...e20e.
Single run vs previous9274.7ms; not a reliable percentile or subsecond result.
Log/manifest updated, screenshot reviewed/pruned, owned root verified absent.
Persistent architecture goal ACTIVE and far from complete. Next: trusted command
write contracts, local validation adoption, canonical revision-owned geometry
patches and persistent partial scene. Current bridge shifts work into commit;
avoid presenting its cache hit as constant-time editing. No commit/push.

**December 9 incremental architecture — production refresh wire improvements:**
GET /design?include_geometry=true now directly encodes JSON-ready data through
existing ORJSONResponse rather than a second recursive FastAPI conversion. Optional
compact_geometry=true selects existing compact_deformed format; default unchanged
for external clients. part_repair_endpoints.refreshCommitted requests compact,
decodes privately with geometry_codec before adoption; retains design/loadout/job/
revision guards, rejects missing geometry or malformed native placement and drops
compact transport arrays from returned result after decoding. No other experimental
speedups promoted. Full validators/providers, full-document transfer and fullscene
rebuild remain; these wire changes are preparatory, not final incremental execution.
Tests: 46 frontend (refresh, asset transaction, codec/native placement), 2 backend
HTTP wire tests. Actual browser real mouse/full frame/native geometry and independent
15-command replay pass with source unchanged. Step04 direct full JSON:9285.1ms,
GET2547.2ms(server2395.9),24,459,617decoded bytes. Step05 compact:9274.7ms,
GET2171.8ms(server2080.3),15,196,750decoded bytes. Warmup15.45/17.22s separately.
Single runs; no meaningful end-to-end improvement from compact in this sample.
Baseline beforewire10830.6ms. All logs in incremental-editing/benchmarks.jsonl;
raw reports04-direct-wire-app and05-compact-app. Screenshots reviewed and pruned,
ownedroots verifiedabsent. No authored parts delivered; main.jsdelta0.
Benchmark now optional NADOC_ATTACHMENT_VERIFY_DISPLAY=1 independently compares
native records for coordinates, native slab frames, ownership, ends, base/chemical
metadata (normalizing explicit codec defaults), enabled in step05:16,394 records.
Next: trusted command-produced affected entity manifest and scoped geometry endpoint
with canonical baseline ownership. Existing crud partial path discards '__' helices,
so cannot pass NP carriers through it blindly. Current repair transport requires a
complete geometry response; any new partial protocol must verify exact baseline
and preserve stale/job/source guards. Prior experimental partial-scene fixes are
still test-only; do not promote partial refresh without their correctness work.

**December 9 incremental architecture — native evidence ownership integrated:**
`part_validation_state.py` manages lazy session-owned ValidationLedger. state
_DesignSession gains disposable validation_ledger; _bump_revision accepts optional
trusted validation_changes and advances existing ledger (unknown default is a
barrier). No ledger allocated until a check requests it. Replacement and feature
recording rollback explicitly retire it; revision mismatch lazily recreates it.
accept() verifies the exact live document handle plus ledger/revision, preventing
reopened handles adopting detached results. Same-part shared owner proxies forward
the field; document handle checks still apply. No full validators removed yet.
82 focused tests passed (5.15s), covering native publication, rollback, Undo/Redo,
reopening, stale owner and explicit local changes. Existing first-feature test
retained detached session after load_design(None); reproduced failure with prior
revision behavior in memory, corrected test to acquire active owner.
New benchmark script benchmark_part_validation_state logs boundary overhead:
no evidence0.000584ms, unknown0.002239ms, local0.001636ms median. Actual browser
baseline with ONLY complete-draw-gate,presented-frame,trace-http: 10830.6ms from
mouse selection through handler/resolvedF15/finalframe; warmup15356ms separately.
No speculative or geometry/response/render speedups. Native replay15commands and
visible-pose audits passed; no progress dialog; source unchanged. Commit starts
3761.8ms afterselection, HTTP123ms/server117.7; designGET HTTP3315.5/server3163.5ms.
Remaining postrefresh/client/render work substantial; do not attribute entire10.8s
to fitting or new ledger. Read 03-native-app.json/log under incremental-editing;
benchmark JSONL contains compact summary. Screenshot reviewed visibleDNA/NP/F15,
removed after lsof check; owned scratch root absent. main.js delta0. Goal ACTIVE.
Next: native NP fitting dependencies currently barrier=True and global part
resource; _source scans all grafts, identity_index and full snapshots remain.
Need trusted affected-strand/occupancy manifests from native execution before
using scoped validators; do not infer completeness from existing history refs.

**December 9 incremental architecture continuation — occupancy component:**
Added `backend/core/incremental_occupancy.py`, isolated from production gates until
native transaction integration. It indexes immutable strand occupancy intervals by
helix/direction, prepares candidate changed-strand patches without altering live
state, exposes candidate conflicts, and commits only with matching owner/revision.
Returns dependency writes for changed strands and both old/new occupancy lanes.
Uses interval sweeps preserving native slot semantics including self overlap,
reference exclusion, reversed domains and negative coordinates. No new model
structures authored. Tests: native full-sweep equivalence for 150 deterministic
randomized mutations; only changed lane visited among 1000; rejected/stale/cross-
owner commits; 11 focused tests passed in 4.69 s (including validation ledger).
Benchmark `scripts/benchmark_incremental_occupancy.py` logs to incremental-editing
benchmarks.jsonl. Final staged code SHA starts96a787b9. 100/10000/100000 strands,
one independent lane updated: medians0.0368/0.0406/0.0221ms; native full sweep
0.742/63.36/810.93ms; native warm cache0.099/14.80/297.48ms. Initialization at100k
1177ms. Pure synthetic projections, not in-app timings. Dense lanes still scale
with domains per lane: finer interval indexing remains work. Native occupancy
acceptance rejects all remaining conflicts, including pre-existing conflicts;
do not accidentally introduce a grandfathering exception during integration.
Next: integrate complete command-produced changed-strand scopes and owner-atomic
index updates with successful native publication, including rollback and Undo.
state._bump_revision spans mutable and StrictPartRevision hosts; replacement and
feature_recording can roll back AFTER revision bump, so a naive ledger.advance
hook there is unsafe. Their transaction finalization must own evidence adoption.
NP fitting _source still scans all graft owners and application identity indexes;
full authoring diffs and recovery snapshots remain further O(model) chokepoints.
Persistent goal ACTIVE; main.js unchanged; no commit/push or browser run this stage.

**December 9 — NEW ACTIVE GOAL: full incremental editing architecture approved.**
User requests implementation entirely with per-step benchmark logs. Persistent goal
covers command dependency/change contracts, incremental local validation, geometry,
transport/render/picking, reusable idle background audits and explicit whole-part
validation, all applicable part edit paths and scaling/Undo/Revert/persistence.
No commit/push requested. Stage manifest and append-only benchmark journal:
`.development-artifacts/incremental-editing/{stages.json,benchmarks.jsonl}`.
Stage 01 foundation added `backend/core/incremental_validation.py`: revision-owned,
thread-safe per-resource version evidence store, unknown/global epoch invalidation,
exact read/rule identity, stale async-result refusal, tombstones and bounded evidence
cache with recompute on eviction. Reuses existing part_dependencies.Resource.
NOT wired into production validation yet, so no edit speedup claimed. Six focused
tests passed. Pure-resource benchmark at 100/10,000/100,000 resources (8 reads,
1 write, 2,000 samples each): medians 0.0128/0.0216/0.0129 ms; setup scales with
resources and is logged separately. Reproduce with validation_guard.sh and
`python -m scripts.benchmark_incremental_validation --log PATH.jsonl`.
Next: capture native command read/write and spatial membership dependencies at
transaction boundary, owner-scoped ledger integration, scoped validator equivalence.
Existing geometry_impact scans whole authoring state; it is not constant local work.
Existing history DependencyIndex is complementary, not a substitute for validation
and display input dependencies. No molecular fixture generated in this stage.

**December 9 — user approved removing normal attachment cancellation dialog:**
`attachNanoparticleToOverhang` now passes `progress:false` to asset transactions.
Normal evaluation/commit/refresh proceeds without creating a progress dialog;
source/revision guards, save ownership and error propagation remain. An exceptional
uncertain-publication failure creates a background Refresh result prompt so its
existing transaction can recover without duplicate commit. Other asset tools keep
their current progress UI. Focused API/transaction/picker tests: 28 passed. Browser no-dialog check passed
with native progress UI (no skip-progress-dialog transform): observer saw zero
dialogs, geometry audits and independent 15-command replay passed, source unchanged.
With other experimental optimizations enabled the run took 1027.2 ms, underscoring
that previous subsecond results are not a reliable latency guarantee. Owned test
root removed, screenshot reviewed and deleted; compact no-dialog.json retained.
User favors incremental validation/geometry/rendering and background or explicit
full-part validation. Broader architectural implementation is still proposal work;
no other experimental optimization promoted by this change. Desired scaling:
work proportional to affected dependency closure, not total model/history size;
constant time cannot hold for truly global edits or unbounded local density.

**December 9 — subsecond attachment experiment achieved, NOT production promoted:**
Actual hardware-rendered browser mouse selection through native handler completion,
resolved feature row and final presented frame: `no-reselect.json` 978.3 ms,
`no-reselect-repeat.json` 927.3 ms (unattached NP to nearest free complementary OH);
`attached-one.json` 900.3 ms (already-attached NP to second-nearest OH, preserving
its original attachment). Evidence under `.development-artifacts/np-attachment-one-second/`.
All three passed strict <1000 ms acceptance, full native/straight geometry oracle
(16,394 records), actual bead/slab pose audit and all 12 NP sphere poses. Independent
15-command history replay passed AFTER timing, not included in the reported interval.
Source SHA256 c0d31366225ada056190e68a0f892520c04ba0dc4c9a26573777a4497144f20e
unchanged. No deliverable part authored; isolated native command copies cleaned.

This is a warm predicted-target/static-scene result, not general subsecond work.
Warmup 10.2–10.5 s plus native candidate preparation 12.6–17.3 s before click,
plus display/scene/response staging. Two-target preparation for already-attached
NP timed out before selection; nearest-free-only preparation passed. No arbitrary
target, immediate click, animation/VR or repeated editing qualification claimed.
Production architecture approval explicitly required by user; no goal prototype
promoted. Best flags are preserved in each JSON report. Architectural proposal:
revision-bound prepared native jobs/responses and scene patches, incremental
consumers/GPU buffer updates, reduced whole-document allocations and independent
candidate readiness. Preserve native commit/proof/source/loadout guards and
fallback. Undo/Revert, save/reopen, stale/cancel and toggles require qualification
before promotion. Longer-term all-work-under-one-second remains unsolved.

Measurement correction: Playwright previously parsed the entire response through
CDP during stopwatch. It now inspects response bodies only after final timing;
older timings include observer interference. Server-Timing plus gc callbacks
confirmed a 296 ms generation-2 Python collection inside one GET. Preselection
collection (automatic GC stays enabled) removes that pause in successful runs.
Browser forced GC did not improve timings (1042 ms); not in successful config.

New test-only prepared-response cache uses full sorted model SHA256 (no excluded
fields), DisplayResult provider identity, source/document/loadout/revision guards.
Preselection browser fetch/parse holds private response; committed GET returns
reference only after matching. Native refresh receipt and commit checks remain.
Invisible feature highlights/sequence geometry deferred until requested; interim
frames/callbacks deferred; no automatic NP reselection, progress dialog or delayed
whole-scene consolidation. All these differences must be explicit in approval.
No history validation disabled; native candidate evaluation moved before pick.
Focused cache/geometry suite now 10 passed (19.47 s), including metadata, provider
and revision invalidation for prepared JSON and client references. Screenshots
reviewed: visible NP/DNA and resolved F15; raw captures pruned after review.

Earlier staged-scene notes below describe intermediate results, superseded by the
corrected observer and final combination above.

**December 9 — staged native scene prototype and HTTP attribution, goal ACTIVE:**
Added test-only `frontend/e2e/attachment_scene_preparation.js` transform, imported
only by attachment Vite config. `prepare-scene` stages real buildHelixObjects
controllers in private THREE.Scene holders for the two already native-evaluated
candidates; never alters live scene/state before commit. Reuse requires exact
geometry, entire projected design except serialized feature bodies (ordered IDs
retained), colors, loops, axes AND strict previous source-object identity. Initial
exact full-history-body key missed; diagnostic `scene-miss.json` proved ONLY
feature_log bodies differed. Helix factory/helpers do not read those bodies;
native jobs retain full history and commit/proof unchanged. All other inputs
remain exact. Getter only returns staged renderer payload while server source
identity/revision/document match. No authored history-free candidate is written.

`prepared-scene.json`2092.1ms fell back; `scene-miss.json`1826.8ms diagnosed miss.
`scene-reuse.json`2171.2ms confirmed1hit/0miss and all audits/replay. Initial
staging10.6s was redundant full history+straight projection and Playwright payload
transfer. Compact renderer projection omits unconsumed history bodies/straight
positions and fetches directly in browser (same test headers/proxy):
`scene-compact.json`2077.3ms, scene staging239ms, exact reuse1hit/0miss; native
15-command replay and displayed/straight/full rendered audits pass. This staging
architecture is NOT promoted and has no demonstrated end-to-end improvement yet.

Strengthened rendered audit: every visible NP sphere actual matrixWorld vs native
pose and radius, in addition to every16,394 bead/slab. All12NPs match (largest
matrix component error3.33e-16, radii exact). Applied to scene-miss onward.
`profile-commit` optional wrapper records compact cProfile rows via test endpoint;
`commit-profile.json`2064.8ms. cProfile totals are not safely additive; no assertion
that they explain wall time. `trace-http` optional middleware adds Server-Timing;
benchmark now records requestStart/responseStart/end, encoded/decoded bytes.
`http-phases.json`2041.5ms: commit113.8ms server, designGET446.4ms server,
decoded8,107,785bytes/encoded1,568,775. The extra delay sometimes appears in commit
and sometimes GET; browser network phase now proves this run's delay was server-side.
`no-gzip` optional test removes only GZipMiddleware: `no-gzip.json`1926.8ms,
commit99.9ms server, designGET370.8ms server, full8,107,782bytes transferred.
Compression contributes but does not explain most of the read cost. Full native
15-command proof and all NP/strand/straight geometry audits pass. Normal baseline
without staging remains faster (~1.7s); no sub1s claim. Keep compression for normal
baseline unless explicitly comparing; uncompressed local timing is not WAN advice.

Next concrete action: profile wrapped GET /api/design response construction
(include_geometry) separately with wall-time and cProfile, especially fresh
validate_design/_design_response/DisplayResult key/serialization. Consider cached
complete prepared response bound to exact full candidate content+source/revision,
or per-entity design/straight-geometry deltas; do not confuse display-provider
identity with complete metadata equality. These are proposals, not implemented
production architecture. Native proof/commit remain mandatory; any moved validation
must be explicitly reported. Still need <1s repeats, attached second-nearest case,
Undo/Revert, controls, saved/reopened independent audit and stale-cache qualification.

Six focused tests passed10.52s, including prepared-scene payload exclusion and
source-object/revision rejection. Node syntax and diff whitespace checks pass.
All isolated runs cleaned their owned roots. Source SHA remains c0d31366…144f20e;
no source structures or production architecture changed. Latest screenshot viewed
with F15/NPs/carriers visible; not visual-toggle qualification. Own completed
screenshots pruned after summary/reference check; compact evidence retained.

**December 9 — browser adoption profile; goal ACTIVE, no sub1s result:**
Moved optional CDP CPU start after preparation. `labels-profile.json`1812.8ms;
capture still includes setup/pointer dispatch (~2.82s captured vs1.81s stopwatch).
Adoption475.5ms/subscribers433.3, renderer/frame337, shader diagnostic query156.
New optional `NADOC_ATTACHMENT_TIMELINE=1` collects compact inclusive totals and
45 longest events using CDP; discards raw trace in memory. `browser-timeline.json`
1784.4ms: UpdateLayoutTree161.6, Layout13.8, Paint19.3, MinorGC55.2 ms; nested
and background totals MUST NOT be summed as wall time. No independent history
rerun for these profiling runs; native commit plus complete geometry audits pass.

Test `render-final-only` gates intermediate 3D draws until binding/feature/NP
selection/progress complete, still requires matching complete final frame:
`final-frame.json`1643.8ms. Native replay all15commands and all geometry audits
pass. Small gain only; normal intermediate frames retained in later comparisons.
`idle-overlays` Vite experiment avoids viewport reads for zero annotations and
defers invisible sequence-letter meshes until enabled, rebuilding on show:
`idle-overlays.json`1696.8ms, full geometry and native replay pass. No clear gain;
toggle/show qualification still outstanding, do not promote it.

Found Three Material.clone omits onBeforeCompile/customProgramCacheKey. Optional
`retain-shader-callbacks` preserves both on private cloned material owners used
for compileAsync prewarm. `shader-callbacks.json`1695.5ms, same full geometry,
rendered-pose and 15-command native replay success. Source unchanged. Latest
screenshot reviewed (F15 + NP/carriers visible); not visual-toggle qualification.
No production modifications, commits or source design writes. All five isolated
browser runs exited and reported their owned roots absent. node --check passed.
Next focus: repeated scene subscriber/adoption work (~475ms), possibly stage
exact native candidate partial scene/compiled resources before click with strict
identity invalidation, or incremental per-entity consumer updates. This is an
architectural experiment/proposal only; user approval before production promotion.
Still need repeated <1s, already-attached second-nearest case, Undo/Revert,
view/sequence controls, native NP mesh pose audit, stale cache and saved/reopened
independent guard audit. Prefer ordinary UI; minor bypasses have little benefit.
Compact evidence in browser-adoption-comparison-summary.json and
labels-profile-summary.json; completed captures pruned per cleanup policy.

**December 9 — label canvas cache reaches 1707.4 ms; goal still ACTIVE:**
Test-only Vite `cache-label-canvases` reuses immutable number-label canvases;
each sprite still owns a fresh texture/material and ordinary disposal. Exact
same label drawing/style; avoids repeated canvas rasterization on model refresh.
`labels-only.json`: 1707.4 ms with normal progress/cancellation UI and selection.
`labels-no-modal.json`: 1651.3 ms with progress dialog/interactive cancellation
explicitly omitted (normal job commit/resolution still required). Both pass
16,394-record displayed+straight oracles, actual instanced bead/slab pose audit,
and independent native replay of all15commands. Source unchanged. These are
single-run comparisons, not statistical acceptance; keep ordinary dialog next.
Normal warmup10.5–11.6s plus candidate/display preparation~17.7s still precedes
click. No sub1s result and no production promotion. Test shader-error-log query
bypass `no-shader-log-rerun.json`2316.6ms did not help; normal diagnostics next.
Initial `no-shader-log` attempt invalidated by Vite config editing/reload during
run; no timing acceptance. Never edit watched benchmark sources during a run.

Current preferred variants: fast-json,local-geometry,delta-response,
retain-programs,reuse-straight,render-on-change,speculate-targets,prepare-display,
complete-draw-gate,presented-frame,cull-zero-alpha,retain-partial-scene,
partial-native-receipt,partial-selection,cache-label-canvases. Remaining skips:
unchanged scene draws, invisible material draws, delayed whole-scene consolidation.
Two-candidate solving/display shifted before click, not eliminated. No skipped
native commit/proof claimed. Next: repeat/profile this configuration, move CDP
profiler start after speculative preparation, investigate remaining adoption and
shader presentation costs; then broaden to already-attached NP/second-nearest OH,
Undo/Revert, view controls, stale-cache cases, save/reopen audit. Architectural
approval required before production promotion. Exact current goal stays active.
All browser runs serialized; owned temporary roots report cleanup absent.
Latest screenshot reviewed: new F15 visible, NP/handles visible, no error popup;
not a substitute for interactive view/Undo qualification. Completed screenshots
and partial-profile raw CPU capture pruned after summary and no active refs.
Compact evidence: render-audit-comparison-summary.json, partial-profile-summary.json,
render-audit-cleanup.json under .development-artifacts/np-attachment-one-second/.

**December 9 — rendered-pose audit and prepared display, goal ACTIVE:**
Test-only `prepare-display` builds each speculative candidate's native displayed
and straight projections before the click. Exact native display-provider key is
rechecked after ordinary guarded commit; fresh metadata validation remains.
Five focused experiment tests passed including invalidation. Preparation adds
~17 s after ordinary ~14–16 s warmup. Selected candidate only is committed.
`prepared-display.json` 2035.1 ms; `no-autoselect.json` 2459.7 ms (no benefit).

Added actual instanced bead/slab matrix audit, not merely state-array comparison.
Disabling native 750 ms whole-scene consolidation alone revealed old base poses
resurrected by deform/selection updates (up to 24 nm). Test-only fixes:
`partial-native-receipt` propagates native batch receipt after structural overlay;
`partial-selection` binds composite entries, respects hidden base nucleotides,
and dispatches overlay bead scaling to the owning overlay controller. Missing
owner dispatch hid 170 beads. Failed reports retained; never accepted as correct.
`partial-owner.json`: 2186.1 ms, all 16,394 beads/slabs match native poses,
maximum positional error 6.54e-6 nm, slab angle 0.000298 rad. Both full display
and straight geometry oracles match. Independent native replay verifies all 15
commands and structural references (not scientific/physical integrity).
`no-silhouette.json`: 2256.5 ms, same audits and replay pass; no benefit, do not
enable silhouette bypass by default. Source SHA remains c0d31366…144f20e.

`partial-profile.json`: 2066.5 ms, rendered/full geometry audits pass. CPU profile
includes pre-click preparation; restricting to final ~2.1 s shows shader error-log
query361 ms, design adoption537 ms (subscribers486), render/frame498, modal show54
and close42 ms. Profiling endpoint includes small observer overhead; approximate
window attribution only. Test-only `skip-shader-diagnostics` comparison underway;
`cache-label-canvases` and `skip-progress-dialog` isolated variants prepared.
All changes confined to benchmark/hooks; production architecture unpromoted.
Still need <1 s, repeated/broader targets, Undo/Revert, save/reopen guarded audit,
visual controls/animation and stale/early-pick fallbacks before any promotion.

**December 9 — speculative native candidates: best 2075.8 ms, goal ACTIVE:**
`ExactReadReuse`/`reuse-admission` added test-only with complete model JSON plus
object identity/arguments as cache key, bounded two entries. Four focused tests
passed including in-place mutation, new-object and argument invalidation. Actual
worker 3 hits/1 miss, but end-to-end 4947.1 ms (no demonstrated benefit), so do
not enable it in next comparison by default. Test-only render inventory reveals
1656 draw calls, 3.36 million triangles, designDisplay 1063 meshes/66321 instances,
an unnamed group 924 meshes (likely domain-end rings/hit planes), 12 NP spheres.

New `tests/attachment_latency_speculation.py` installed only for
`speculate-targets`: after ordinary warmup, test endpoint receives ONLY NP ID,
selects two nearest compatible free ordinary overhangs, invokes ORIGINAL native
attachment route sequentially, polls ordinary evaluation jobs ready, retains at
most two native receipts (host MAX_RESULTS=2). No commit until actual mouse pick.
Actual attachment route returns matching retained job only when full request and
document match and normal inspect says ready/not stale/not busy; otherwise uses
original route. Native commit guards unchanged. No fabricated candidate/log.
`speculative.json`: actual mouse 2075.8 ms, precommit203.6, commit105.3,
refresh343.4; BOTH targets ready, selected retained job used. Additional candidate
prep14857.5 ms AFTER ordinary warmup15319 ms; this is shifted work, not overall
speedup. Both 16,394-record geometry oracles passed. Production untouched.

`cull-zero-alpha` test wrapper temporarily suppresses materials only when opacity
zero, transparent, no depth/stencil writes, built-in (not ShaderMaterial), normal
blending; restores visibility after every render so picking is preserved.
`zero-alpha.json` 2162.8 ms,5556 material draw submissions omitted; no demonstrated
end-to-end benefit. Domain ends use transparent opacity0 non-depth-writing ring
and hit meshes, rebuilt wholesale each design/axes change; number sprites alone
take ~104 ms in profile (total domain-end rebuild141 ms).

Found previous render-on-change only suppressed base scene, not separate
silhouette passes. `complete-draw-gate` test-only Vite injection gates _renderFn
after callbacks, includes highlights; normal render callbacks still run. Exposes
test-only complete-frame call. `complete-gate.json` 2463.1 ms (49 skipped frames,
refresh605.6ms). No clear end-to-end benefit demonstrated yet.

`presented-frame` strengthens render completion evidence while removing an
unnecessary extra forced draw: runtime calls test hook AFTER complete _renderFn;
captures geometry/design/selection object identities. Acceptance waits for a
matching complete rendered state, native binding, resolved feature row, closed
progress, restored NP selection, and next frame presentation. Current rendered
state must match all three references. `presented.json` 2149.7 ms, both full
geometry oracles passed; no <1 s claim. Test source changes all isolated, syntax
and diff checks pass; global native placement gate clear.

Remaining frontend costs from hardware profile: store adoption675ms;
structural overlay146ms (host-axis change correctly rejects matrix patch),
domain ends141ms, deform lerp104ms, NP rebuild86ms; complete scene+silhouette
passes costly. NativePoseBatch receipt currently set ONLY after whole renderer
rebuild, not successful partial overlay, so deform subscriber re-applies native
poses redundantly (do not skip until actual rendered carrier oracle exists).
Potential next experiments: prepare validated candidate display projections
before selection (extra work must be reported); reuse label textures/ends;
qualify local native-pose receipt; explicitly disable automatic post-attachment
NP selection/highlight as an accounted UI bypass. No such last bypass exists yet;
normal endpoint still requires restored NP selection. Goal remains active.

**December 9 — next goal continuation: real mouse click 3961.2 ms, still ACTIVE:**
`reuse-straight` now warms a second GeometryReuse on the source without cluster
transforms/deformations. Refresh constructs full straight positions and axes
from unchanged native records plus rebuilt changed carriers. Both displayed and
straight projections independently compare all 16,394 records to full geometry
endpoints after the timed operation. Software run `straight.json`: 5482.4 ms,
extra display prep 1236 ms, shader prep 1596.9 ms, ordinary warmup 14651 ms.

Hardware rendering breakthrough (no driver/system edits): host is WSL, exposes
`/dev/dxg` only in escalated environment, Mesa has d3d12_dri.so. Set per process
`GALLIUM_DRIVER=d3d12 MESA_D3D12_DEFAULT_ADAPTER_NAME=NVIDIA
LD_LIBRARY_PATH=/usr/lib/wsl/lib`; existing Chromium --use-angle=gl now reports
ANGLE (Microsoft Corporation, D3D12 (NVIDIA GeForce RTX 2080 SUPER), OpenGL 4.6).
Disposable browser probe succeeded and closed. `hardware.json`: 5251.7 ms;
both geometry oracles passed. Hardware shader warmup only 368.5 ms (display
1242 ms, ordinary warmup 11886 ms). Keep software/hardware series separate.

`hardware-profile.json/.cpuprofile` 5346.8 ms confirms renderer rejects matrix
patch due changed host axis but SUCCEEDS structural overlay: 1 ordinary helix,
280 native records. Prior assumption of whole-scene rebuild was wrong for this
source. Test-only Vite wrapper records markOperationTiming calls regardless of
active timing trace. Browser self time: getParameters 717 ms, getProgramInfoLog
394 ms, getProgram 217 ms, annotation viewport 188 ms, program key 168 ms;
main thread actively renders throughout worker wait (idle only 59 ms).

Test-only `render-on-change` keeps animation callbacks running but suppresses
renderer.render on the static test scene when store/camera haven't changed.
Forces complete final render, lets following frame present, restores normal
renderer before returning. This is a qualified STATIC experiment, not a general
animation-ready implementation. Report skipped draw counts explicitly. First
run `on-change.json` 4341.6 ms, 155 skipped draws. Removed a redundant final
draw, then added `NADOC_ATTACHMENT_POINTER=1`: target is preflighted against real
bead raycast and actual canvas visibility, actual page.mouse.click is used,
clock starts at captured pointerdown (including actual pick). `pointer.json`
passed: 3961.2 ms, 149 redundant draws suppressed, precommit 1899.8 ms, commit
95.9 ms, refresh 564.9 ms, remaining ~1397 ms. No native validation/proof skipped.
Source unchanged, all launcher roots absent, latest global gate check still to
be run at final cleanup. Architectural changes remain confined to tests, no
promotion/commit. Need repeated <1 s, multiple NP/overhang cases, replay/undo,
rendered carrier comparisons and visual controls; goal nowhere near complete.

Next useful work: inspect actual per-frame draw calls/object groups (rather than
assume full rebuild); reduce exact duplicate source admission and atomic root
construction in worker. Another explicitly disclosed architecture to explore is
speculative native evaluation of several likely targets before selection,
retaining normal jobs/feature recording/commit checks. Do not peek at the test's
chosen target or fabricate ready results; evaluate a genuine bounded target set
and report total preparation and misses. Current job host retains MAX_RESULTS=2
and only one active slot, so native candidates must run sequentially or ownership
architecture must be separately redesigned. No such prototype exists yet.

**December 9 — one-second goal continuation, still ACTIVE:**
New test-only response variants in `tests/attachment_latency_experiments.py`:
`fast-response` bypasses redundant FastAPI conversion using ORJSONResponse;
`delta-response` explicitly warms source display geometry before selection,
reconstructs all changed native carriers (including synthetic NP helices), sends
revision-bound partial geometry with complete metadata and full straight geometry.
Test-only Vite config `frontend/e2e/attachment_latency_vite.js` accepts the delta
only at the captured base revision, retaining other receipt/session guards.
Server checks document, design, revision and loadout; unsupported cases use full
response. No production transport relaxed. Last added document/loadout guard
needs inclusion in next in-app run (preceding successful runs predate this guard).

Single continuous-rendering samples: fast-json/local-geometry/fast-response
7344.4 ms; delta-response 6685.3 ms (display prep 532 ms, refresh 1265.7 ms);
delta-response plus `retain-programs` 5953.4 ms (worker precommit 2118.8 ms,
commit 360.4 ms, refresh 971.6 ms, post-refresh ~2501 ms). `retain-programs`
clones scene materials and compiles them before selection, retaining shader
program owners through the ordinary rebuild. Extra shader prep 1410.1 ms,
display prep 551 ms, ordinary worker prep 16142 ms, all excluded but reported.
Scene clone is never displayed/authored and dies with owned browser context.
Do not describe this as all work under one second or as repeatable acceptance.

Both delta and shader-retention runs matched ALL 16,394 displayed nucleotide
records to the subsequent independent full geometry endpoint exactly. Delta PNG
visually inspected: model and F15 visible; still need offscreen/restored controls,
rendered-carrier equality (state equality alone insufficient), Revert/Undo and
saved/reopened independent replay before promotion. Renderer partial patch
filters synthetic carriers and structural overlay rejects organizational designs;
do not loosen those guards casually, since it could leave stale carrier meshes.

Profile artifact `delta-profile-worker.prof`: 2.657 s profiled worker, attachment
1.684 s, distal 1.287 s, problem construction 0.475 s, root bonds 0.475 s,
atomistic builds 0.459 s, analytic capsule proposals 0.387 s, four source
admissions 0.327 s, source history proof 0.249 s. Browser delta profile still
spends ~1.596 s in getProgramInfoLog; operation timing list empty for this flow.
CDP capture enabled by NADOC_ATTACHMENT_CLIENT_PROFILE=1; variant worker profile
by NADOC_ATTACHMENT_VARIANT_PROFILE=1. Full runtime remains >1 second.
Artifacts `fast-response`, `delta`, `delta-profile`, `programs` JSON/log/profile
under existing goal directory. Failed first delta test was only route order
(static mount intercepted test warmup); fixed and rerun. Every launcher reports
owned root absent. Source SHA unchanged. No normal proof/validation skipped.
Next: reduce full straight reconstruction, retain native GPU resources rather
than rebuild, avoid repeated source/atomistic preparation with exact invalidation;
then repeated in-app samples and full acceptance controls. Production architecture
still requires user approval; goal is not complete.

**December 9 — ACTIVE persistent one-second attachment goal:**
User explicitly requested a persistent goal (created with goal tool), authorized
isolated experiments/bypasses, and requires approval BEFORE production
architectural changes/full promotion. Acceptance interval is overhang selection
through completed attachment and resolved feature log, not API return alone.
Document every omitted/deferred process; long-term intent is all processes <1 s.
No production architecture was changed in this phase. Original Plasmonic hash
remains `c0d31366225ada056190e68a0f892520c04ba0dc4c9a26573777a4497144f20e`.

New isolated benchmark: `frontend/playwright.attachment-latency.config.js` and
`frontend/e2e/nanoparticle_attachment_latency.spec.js`, run with existing isolated
history launcher/validation guard. Uses real NP context-menu pointer gesture,
asserts selected NP identity, warms before target, then ordinary selection
controller + UI attachment handler. End checks committed new feature row with
params/no failure badge, binding, operation dialog closed, NP selection restored,
and following animation frame. Continuous rendering stays ON. Report renderer:
llvmpipe with GL flags; default browser uses SwiftShader. NVML sees RTX2080SUPER,
but tested browser GL paths use software. No hardware-renderer acceptance claim.
Right-click from along pattern axis selected an obscuring NP; side camera and
identity assertion fixed benchmark. Failed runs retained, no source mutations.

Observation hooks: `tests/attachment_latency_profile.py`, enabled only by
`NADOC_ATTACHMENT_PROFILE=1` in test factory; `NADOC_NP_AUDIT_DIR` existing
absolute artifact dir, `NADOC_NP_AUDIT_PROFILE=1`. Worker profile: 4.06 s with
profiler, attachment 2.88 s, prepared source proof 0.235 s, result JSON 0.392 s.
Nine fitting-geometry calls, two full reconstructions, ZERO iterative searches.
Server cProfile can include other async work; HTTP request timings are firmer.

Unapproved test-only prototypes: `tests/attachment_latency_experiments.py`,
`NADOC_ATTACHMENT_VARIANT=fast-json,local-geometry`; worker evidence destination
`NADOC_ATTACHMENT_EXPERIMENT_REPORT` is required. Fast JSON uses C-backed
json.dumps retaining nonfinite refusal/wire bytes/result caps, at higher peak
allocation than streaming (not production-approved). GeometryReuse warms native
source geometry before target; diffs helices/strands/overhangs/NP owners and
cluster transforms (all affected carrier group helices!), reuses untouched
records, and rebuilds changed helices via native pipeline. Falls back on unknown
authoring changes/extensions/bridges/joints/atomistic references; ignores only
identity path/timestamps for geometry. `NADOC_ATTACHMENT_VERIFY_REUSE=1` runs an
independent full reconstruction for every reused result and checks exact keyed
records. Plasmonic oracle: 2 reused, 2 verified, no fallback. Small fixture
forward/reverse geometry and JSON semantics: 2 focused tests passed.

Unprofiled continuous-rendering single samples (ms): baseline total 8778.9,
precommit 3073.2, commit 98.9, refresh 2637.9, after-refresh 2966.8; fast-json
8906.0 total (no demonstrated end-to-end benefit); fast-json+local-geometry
8499.0 total, precommit 2588.3, commit 360.0, refresh 2619.8, after-refresh
2929.2. Warmup 14.9–16.6 s excluded/reported. NOT <1 s; no goal completion.
Timing mode omits the extra experimental oracle, not normal proof/validation.
Evidence and failures: `.development-artifacts/np-attachment-one-second/` with
`summary.json`, raw requests, logs and profiles. All printed launcher roots absent.
Review PNGs cleaned; future acceptance still needs full visual controls and
post-operation independent replay, repeated samples and broader attachment cases.

Next: isolate post-commit full reconstruction/transport and frontend full rebuild.
Potential architecture: revision-bound geometry delta including ALL NP carriers,
overhang and conjugate dependencies, atomic metadata+geometry adoption, existing
partial renderer. Current repair transport explicitly rejects partial geometry;
do not remove this in production. Explore via test-only server/Vite injection,
retain exact base/revision/session checks and full reconstruction oracle. Existing
backend partial response drops `__` carriers, so do not reuse it unchanged.
Geometry equality and Revert/Undo must pass before proposing promotion.

**December 9 — upstream reconstruction integration and rebenchmark:**
User approved stashing only `crud.py` and `client.js` for synchronization.
Fast-forwarded to `2e2bdab9`; both local patches reapplied without conflicts.
Upstream defers optional display reconstruction and removes GET-design history
preparation; attachment proof and atomic full geometry refresh remain intact.
Exact recovered Plasmonic source stayed SHA-256 `c0d31366225ada056190e68a0f892520c04ba0dc4c9a26573777a4497144f20e`.
Two fresh isolated browser measurements: warmup 9.40/9.37 s; attachment API
through state adoption 5.87/6.04 s; including one explicit frame 6.00/6.20 s.
Continuous software rendering was paused; live-app background work was observed.
Evaluation until commit: 2.62/2.84 s; commit 81/84 ms; combined design/geometry
refresh 2.26/2.23 s; final checks/adoption ~0.9 s. Not a one-second result.
Both new attachments passed authoritative pose comparison. Exact source Revert,
Undo and all displayed poses passed; loaded/reverted/undone screenshots inspected
then cleaned. 23 frontend and 4 backend focused tests passed. Small patterned
comparison timed out twice before attachment waiting for Linear Pattern spacing
controls; no comparable small-fixture timing, unresolved setup failure retained.
Evidence: `.development-artifacts/np-attachment-upstream-20261209/summary.json`
and raw logs/requests. Both launcher roots removed. Added opt-in full-part
benchmark to `linear_pattern_selections.spec.js`; local work remains uncommitted.

**December 9 — Plasmonic recovery and attachment history integrity:**
User reported Revert leaving conjugates behind, then Undo triggering integrity.
The saved 12-feature reverted topology replayed correctly; occupancy-only partial
responses omitted moved free `__np__` carriers. NP history replacements now send
complete authoritative records. A separate design-only GET could publish bound
metadata over reverted geometry and trip the canonical handle-joint check;
`getDesign` now applies NP metadata/geometry atomically, without mutation broadcasts.
Strict endpoint/placement guards remain intact.

Recovered `workspace/Plasmonic_strain_gauge.nadoc` from original 14-feature revision
`b7334754…` using native numerical Repair, complete independent replay, destination
revision reconciliation and `agent_structure_guard.publish`. Both attachments and
all 14 construction features restored; earlier revisions retained. Saved SHA256
`c0d31366225ada056190e68a0f892520c04ba0dc4c9a26573777a4497144f20e`.
Bond audit measured 16,047 bonds with none above 1.2 nm. Analytic direction/distance
loops were vectorized and unreachable clearance-defining obstacles culled using a
Lipschitz bound; this addresses the large-file replay bottleneck, not a 1 s guarantee.

Browser: patterned conjugate attachment/save/reopen/replay/Revert/Undo passed;
exact recovered Plasmonic copy passed load/Revert/Undo/refresh with all native
bead/base/slab positions and quaternions compared to fresh backend geometry.
Full-file software rendering used explicit frames after continuous-render runs
timed out; screenshots inspected and scratch cleanup verified. Focused placement,
history, codec, NP endpoint and VR serialization tests pass. Original incident
`20261209T171051-cb0cb138293b` explicitly reviewed and acknowledged; global review
gate clear. Evidence and detailed scope/limits:
`.development-artifacts/np-attachment-audit/placement-review.json`,
`plasmonic-recovery.json`, `plasmonic-explicit-frames.log` and screenshots there.
Reload/reopen required for the user's already-latched browser. No commit/push.

**December 9 — cylinder placement enabled for user verification (uncommitted):**
User explicitly requested in-app implementation of the demonstrated cylinder/sphere
approach before committing. The kernel now lives in
`backend/core/nanoparticle_capsule_placement.py`, covered by numerical engine pins.
`place_distal` first tries analytic single-anchor poses with nonnegative static
capsule/sphere gaps, native pose constraints, and exact tether closure. It retains
emitted-geometry/root checks and lazily falls back to the existing solver only
when fast proposals fail; fixed-center and multi-anchor placement retain their
existing solver. Capsule construction reuses prepared geometry and reduced SVD
(no quadratic-size unused singular-vector matrix). Experimental imports are a
compatibility shim. Backend validation: 8 placement/replay, 6 algebra/capsule,
5 worker/proof tests passed. Real browser patterned-NP independent attachments,
save/reopen, numerical replay and visible screenshot inspection passed. Visible
completion 2765/2209 ms; the one-second target remains unmet. Evidence:
`.development-artifacts/np-attachment-audit/capsule-app.log`, `capsule-app.png`,
and the offscreen control. Browser scratch cleanup verified; no commit/push.

**December 9 — isolated cylinder/trigonometric proposal experiment:**
`experiments/nanoparticle_capsule_placement.py` encloses static strand/overhang
point clouds in finite capsules, generates obstacle-normal/end directions,
projects directions onto an analytically derived native root-bond feasibility
band, and closes the single tether at exact maximum extension. No iterative
optimizer runs in this proposal path. Multiple-obstacle ranking is a finite
candidate heuristic, not a proven global optimum. Production does not import it.
`experiments/benchmark_nanoparticle_capsules.py` observes ordinary native Attach
to Overhang execution on `source(2)` and compares numerical proposals only;
it never materializes or publishes alternative candidate molecules. Two fixtures
gave 45 proposals each, 25/32 passing native pose constraints, and 48/48 preferred
NP-roll cases had a valid proposal (not a molecular helical-phase sweep).
Final run: proposal 13.8/12.8 ms, all native checks 25.5/27.4 ms, additional
capsule construction 101/193 ms; serial iterative reference 2987/2361 ms.
Best candidate native clearance trails reference by 0.0053/0.1067 nm.
Six focused algebra/enclosure tests pass. Evidence:
`.development-artifacts/np-attachment-audit/capsule-experiment.json`.
Not yet emitted-geometry, multi-anchor, browser completion, atom/bond comparison,
or production-promotion evidence. Existing production placement remains unchanged.

**December 9 — prepared attachment execution:** selecting Attach to Overhang now
captures the exact source and starts its independent proof before target selection.
The disposable worker can resume that actually executed prefix, while retaining
complete source-state comparison, command coverage, session/revision and engine
checks. Spawned helpers share prepared numerical inputs and split all independent
single-anchor starts in deterministic seed order; general/multi-anchor search
remains serial. The parent owns helper cleanup through claim, cancellation and
shutdown. Exact operation-local bridge caching preserves native minimizer results.
Whole-root endpoint caching was tested and discarded because it did not reliably
reduce runtime. Browser publication coalesces its own invalidation refresh, reads
combined design/geometry, and checks final revision/job state concurrently.
The warmed native linear-pattern browser fixture improved from 6.33/7.32 s to
3.38/2.50 s for two independent attachments, with save/reopen and numerical replay
passing. These timings start after preparation is ready; the one-second goal is
not achieved. Evidence: `.development-artifacts/np-attachment-audit/`.

**December 5 — smooth assembly acceleration:** native phase/prefactor reuse plus
completion-based bounded tiles and MeshPy 2026.1.1 Delaunay preparation reduced
the Fine ten-mer sampling/connectivity benchmark from 646.4 s (profiled) to 91.6 s
(unprofiled); this excludes browser/transfer/archive time. All sampled values and
≤1 nm base spacing remain. Optional mesher acceptance requires unchanged vertices,
all nodes and full hull volume. Smooth jobs retain connectivity sidecars and apply
exact vertex-maximum cutoff culling; glow avoids unused point-cloud buffers.
POSIX jobs own a process group, including meshing children, for complete cancellation.
Resource observations cap combined sampling/meshing tasks at 4; environment
`NADOC_EM_MAP_WORKERS` can lower this. Archive files are staged and renamed in
ordinal order after out-of-order completion. See `docs/em_analysis.md` for setup.

**December 5 — tiled large assembly maps:** the sidebar now uses `/em-analysis/maps`
jobs with real stage progress, cancellation, disk-backed float64 tile archives and
one-tile-at-a-time display decoding. Clear/Cancel sit below Calculate and above
progress; diagnostics are collapsed in Details. All particles remain in one full
coupled solve. For large systems, exact MiePy interaction blocks are stored on disk
and consumed by bounded matvecs with independently checked linear residuals; the
1% multipole probe requirement remains. Snapshot admission is 1024 particles,
100 µm/axis, 16,384 tiles (not unlimited). Fine keeps ≤1 nm base spacing. Shared face
samples close adaptive smooth hulls; one combined smooth volume avoids a screen
render target per tile. Legacy single-volume solve/trajectory limits remain.

**December 5 — EM assembly sampling density:** Preview/Standard/Fine enforce
4/2/1 nm maximum base spacing. Uniform grids use independent axis counts;
adaptive seeds tile the full volume at physical spacing before surface/gap
refinement. Surface budgets scale with particle count and equal scores are
balanced across particles. Field hotspots use local particle-region thresholds
and balanced candidates. The later tiled snapshot workflow removes the global
588,245-sample limit from the sidebar; legacy single-volume clients retain it. See `em_sampling_policy.py` and
`tests/test_em_sampling.py`; sampling is separate from multipole convergence.

**December 5 — inherited assembly display:** both assembly renderers now mount
`scene/assembly_nanoparticles.js` for every source occurrence. Core/material,
coating and native connector primitives are shared with part display. Assembly
transform, representation, visibility, source-refresh disposal and source bounds
include the particles. This fixes missing cores despite particles already being
present in the pinned source revision and available to EM capture. It is a display
adapter, not an assembly-owned particle mutation or a geometry reconstruction.

**December 5 — assembly EM:** the EM rail is always available in assembly mode,
including empty/loading assemblies. The shared capture retains every repeated
AuNP in its live world pose (hidden particles included); incomplete captures fail
explicitly. Initial full-wave admission was 1–64 spheres (superseded by the tiled
map workflow above), retaining metal-gap,
shell-overlap, 500 nm volume and 1% probe-convergence checks. A conservative
4 GiB interaction-matrix budget refuses excessive orders without a field result.
Large trajectory batches serialize dense solves. See `docs/em_analysis.md` and
`tests/test_em_assembly_limits.py` for bounded scaling checks; this is not an
unbounded-polymer solver or physical validation of an origami optical model.

**December 3 — molecular optical response foundation:** isolated read-only
`em_optical_parameters.py`, `em_molecular.py`, and `em_dipoles.py` provide a
vacuum TDDFT transition-to-tensor converter, explicit site/frame parameter mapping,
and a bounded retarded anisotropic dipole reference solve. No DNA parameter set,
gold Green adapter, trajectory importer, UI integration or force calculation is
claimed. The Python solver accepts environment-scattered Green blocks including
self reaction; the CLI supports homogeneous hosts only and rejects gold/shell
inputs. Complete optical inputs accompany results; no molecular documents are
authored. Analytical checks and the remaining scientific milestones/schema are in
`tests/test_em_molecular.py` and [EM analysis](../docs/em_analysis.md).

**December 2 — ISSUE-298 test-oracle correction:** historical NP application
commands without `placement_engine` must be compared with the native route's
`fit=False` mode. The default route now includes approved distal fitting; comparing
those different operations caused five false parity failures. All 47 application
tests pass with exact authored-state equality. The old distal review fixture now
starts at the production full-extension pose; its four tests check the distance
bound, clearances, preserved roots and independent recorded-process replay rather
than expecting the obsolete initial collision and >2 nm improvement. Production
geometry and engine fingerprints are unchanged. Mobile-gold origami health and
physical linker calibration remain separate unresolved scientific gates.

**November 25 — remove EM direction arrows:** Polarization/propagation arrows
are no longer rendered in standalone or simulation fields, crossfades, or
Appearance exports. Numeric direction vectors remain in results. Optical inputs,
field values and glow/illumination are unchanged.

**November 25 — Appearance EM export:** Scene-scoped export preparation joins
field-cache reads to PNG/GIF/WebM capture independently of RAF. Missing/unready
fields or mismatched trajectory ranges fail explicitly. Tiled capture scales
point size and restores it. Shared persisted lighting selects plain, soft glow
(default), or glow plus eight volume-weighted illustrative lights per field;
crossfades scale both endpoint light intensities. No per-sample Three.js lights
or shadow maps, no topology/history writes, no changes to numerical EM results.
See docs/em_analysis.md.

**November 25 — smooth EM playback:** User authorized visual transitions between
calculated fields. EM enables the existing smooth player with 500 ms per saved
frame; ordinary timing and the previous checkbox preference return on detach.
The molecular interpolation fraction drives an opacity crossfade of two prepared
clouds, retaining unequal adaptive grids without pairing cells by index. UI labels
visual interpolation; archives retain only solved frames. Endpoint preparation
joins the player clock, holds on misses, and protects the active/required field
working set from cache eviction. Pose checks use the actual cubic molecular
coordinates; pause/scrub returns to exact saved frames. Validation: 246 focused
frontend tests and the real-EM browser flow pass (1.4 minutes). Two initial app
runs missed subframes because molecular frame updates re-enabled dense DNA in
software WebGL; the test now hides that mesh consistently, retaining NP motion
and EM rendering. Full-scene GPU appearance remains MV-EM-SMOOTH. Main.js task
delta: zero. Smoke: 26 passed, two skipped; assembly setup timed out at its
part-save request (scene_harness.js:355), before the exit assertion. Test artifacts
were cleaned; the pre-existing user EM archive was preserved.

**November 24 — complete EM scope and playback delivery:** Confirmation now counts
all selected trajectory slots, including sparse pages; Continue visits missing
pages and stores only optical inputs before submission, retaining scope/stride
and source indices. Normal playback preserves downloads rather than cancelling
on every frame. The response endpoint directly serializes NumPy arrays with
orjson in a thread; compact float64 field arrays + byte masks reduce cache cost.
On a saved 76,915-sample field, app-default response preparation fell from median
794 ms to 23 ms (35×); the same 128 MiB allowance holds ~21 versus six fields.
Isolated software-WebGL cached field display ~2.1 ms; cold parsing/preparation
still costs tens of milliseconds. This is not an end-to-end FPS guarantee.
194 frontend tests, six API tests and the real-EM app flow pass. Smoke: 26 passed,
two skipped, one existing assembly setup timeout; test artifacts cleaned. Evidence:
`.development-artifacts/em-playback-20261124/report.md`. Main.js task delta: 0.

**November 24 — standard EM confirmation:** Trajectory analysis uses shared
`createModal`/`createButton` primitives with centered overlay, paragraph body,
Cancel and primary Continue in the standard footer, Escape/backdrop/close
cancellation, and lifecycle disposal. Removed bespoke native-dialog CSS.
The browser check verifies centered bounds and primary-button styling. Smoke:
26 passed, two skipped, one existing assembly-candidate setup timeout. Test
workspace, EM cache and browser artifacts were cleaned; user caches preserved. Loader
reuse fixes are documented in project_oxdna_relaxation.md. Main.js task delta: 0.

**November 24 — EM cache starvation fix:** The first look-ahead implementation
awaited an entire stale 32-frame window under the progress-poll busy flag. A
scrubbed uncached field could wait behind unrelated downloads. EM now requests
the selected frame every render tick through a separate demand lane, cancels
obsolete demand on seek, invalidates the old look-ahead sequence, coalesces
requests and protects the current field from eviction. Progress polling runs
independently. Status distinguishes buffering, unfinished/unsubmitted frames and
pose mismatch. Keep strict particle matching: never hide loading by displaying
the wrong frame's field. Fifteen focused frontend tests pass. The real-backend
browser regression deliberately stalls frame zero, seeks to frame one before
releasing it, then verifies cached scrubbing and cleanup; it passes. The first
browser attempt reached all new assertions but timed out on its final toggle;
the focused rerun omits the already-covered dot-size interaction and passes
within the unchanged timeout. Smoke: 26 passed, two skipped, one assembly setup
timeout (this run at instance creation, before the exit assertion; not a claim
that the earlier optional-popup issue explains this timeout). Test-owned EM
scratch, browser reports and workspace fixtures were cleaned. Existing user EM
archives were preserved. `main.js` task LOC delta: 0.

**November 24 — EM playback controls and buffering:** The gear now uses the shared
SVG icon and NADOC button classes; both buttons have requested hover tooltips.
A yellow strip under each trajectory scrubber marks processed frame positions,
with percentage in status/tooltip and accessible progress values. Sequential
look-ahead caches up to 32 fields within a conservative 128 MiB allowance (at
least one volume), prepares display arrays, and switches cached fields every
render tick. Render objects/buffers are reused; no HTTP request for a cached
frame. Smooth interpolation is temporarily disabled during trajectory EM and
restored on cancellation/invalidation, keeping calculated fields aligned with
saved particle positions. Uncached jumps can still buffer; no hardware-independent
FPS guarantee. Task `main.js` LOC delta: 0. 66 focused frontend tests pass,
including frame cache, render buffers, settings, synchronization and trajectory
player regressions. The real-backend two-frame browser flow passes including
progress, cache-only scrubbing, button tooltips and restored playback controls.
Smoke: 26 passed, two skipped; the existing assembly-exit setup timeout remains
(ISSUE-264; this run timed out in scene_harness assembly candidate setup).
Its scratch archive and browser artifacts were cleaned; a pre-existing unrelated
EM archive was left untouched. See docs/em_analysis.md.

**November 24 — simulation EM integration:** Shared persisted optical/display settings
now drive the Tools menu popup and oxDNA/NAMD visualization checkbox + gear.
Loaded trajectories expose EM Analysis with Cancel/Continue for all loaded frames,
using the resource-aware CPU/GPU archive scheduler. Results follow original saved
frame indices; overlays clear at unmatched/interpolated positions. NAMD implicit
fixed spheres retain fixed centers, explicitly explained in confirmation. Optical
changes invalidate trajectory results; display changes redraw without recomputing.
The ephemeral trajectory API shares the snapshot lock, deletes process groups and
scratch on cancellation, expires idle caches, and cleans up on server shutdown.
No molecular authoring or simulation-job modifications. See docs/em_analysis.md.
Representation changes exposed ISSUE-266: Animation cache pruning cancelled
foreground trajectory loads. Foreground download leases now survive that pruning
while explicit cancellation remains effective. `main.js` task LOC delta: +1 wiring line.
Validation: 195 focused frontend tests and five trajectory API lifecycle tests
pass, including native CPU results, cancellation and graceful-shutdown cleanup.
Tools/settings/card controls and a two-frame trajectory pass isolated app checks.
Smoke: 26 passed, two skipped; existing assembly-exit setup timeout ISSUE-264
remains. Test workspace artifacts, EM scratch and browser reports were removed.

**November 24 — attachment selection and save reconciliation:** Attach to
overhang excludes the selected particle's surface strands/auxiliary endpoints
and occupied targets at both picking and canonical selection boundaries. A
mismatch offers Yes/No to replace the target sequence with the free conjugate's
reverse complement. Yes calls the ordinary `overhang-sequence` edit (including
dependent strand reassignment) before fitting; No writes nothing, and a failed
sequence save prevents attachment. Consent is invalidated by document changes.

The earlier Plasmonic repair was mistakenly published using an isolated revision
store while the workspace still held its original branch head. This caused real
`branch_diverged` save rejection, not a queue failure. The verified repair is now
committed as a child of the workspace head, retaining the old revision and
identical authored state. Receipt: `.development-artifacts/np-history/workspace-reconciliation.json`.
Agent publication now refuses mismatched existing destination branch heads;
reconcile through the real workspace revision store before publishing a repair.
Validation: 19 focused frontend tests and the publication regression pass.
The isolated app workflow passes real right-click arming, surface/occupied-target
exclusion, No/Yes consent, owning-strand sequence propagation, recorded sequence
and attachment features, independent numerical replay, undo/redo and repeat save.
All history-test scratch roots were verified removed. `main.js` delta: 0 lines.
Smoke: 28 passed; assembly-exit setup timed out waiting for an absent optional
popup in the existing scene harness (ISSUE-264). Smoke scratch cleanup verified.


**November 24 — conjugate history and OH3 Apply:** the new Plasmonic_test
failure was `authoring_state_mismatch: staple_groups`, not a particle-count or
fitting failure. The first NP group was emptied by an unrecorded sidebar write
after F20. `/design/staple-groups` now records `staple-groups-set`; replay validates
strand references and preserves group identities/names/colors/membership.
Client synchronization retains canonical memberships, and the extracted group
persistence subscriber ignores server refresh/history changes and cancels stale
pending writes. Asset job errors now expose mismatch fields and worker codes.
`workspace/Plasmonic_test.nadoc` was rebuilt through its 23 commands plus an
explicit current group-restoration operation, with all authored fields unchanged.
Supported numerical-contract repair binds the updated schema implementation;
independent publication audit and all saved seeks pass. OH3 Apply succeeds in
isolation; it was not added to the user's saved part. Evidence and the exact file
receipt are under `.development-artifacts/np-history/new-publication.json`.
The old `Plasmonic_two_NPs_attached.nadoc` was not changed.

Cold numerical seeks now replay the requested prefix in a bounded isolated
worker, retaining engine validation and failure attribution. Suppression can be
requested while displaying an earlier stage; its private job reconstructs the
complete history and Apply returns to the end. Existing dependency and reference
checks remain. Three successive attached particles pass append proof, independent
replay, revert, suppression/unsuppression and every history position.
Browser checks passed cold navigation/suppression and second-particle Conjugate
Manager Apply after group edits, including undo/redo. Both isolated workspace
roots were verified removed. Focused frontend validation: 33 tests pass.

**EM analysis (2026-11-24):** Tools → Nanoparticles → EM Analysis computes
a read-only 520 nm full-wave multiparticle Mie field-intensity volume from current
gold sphere poses. Isolated MiePy worker; cloud/slices, probe convergence, cancellation,
stale-result invalidation and input-bearing JSON export. Solver dropdown retains
optimized and MiePy reference exterior evaluation of the same full multipole physics.
Optional concentric dielectric DNA shells assume full optical coverage independently
of explicit conjugate count. UI defaults to an editable ssDNA WLC size proxy (20 nt,
0.59 nm/nt, persistence length 2.5 nm); specified thickness and original bare mode
remain available. Index defaults to adjustable 1.7. These are modeling assumptions,
not a universal nt-to-optical-thickness calibration. Overlapping/touching shells
reject explicitly; no clipping or molecular changes. Core-shell coefficients,
transparent-shell limit and dielectric interface continuity pass independent tests.
Origami body/substrates remain excluded; loaded trajectories now support per-frame optical analysis.
See [EM analysis](../docs/em_analysis.md) for literature and model limits.
ISSUE-265: default shells overlap in Plasmonic_test (4.55 nm gap versus 13.65 nm
combined shells). EM now preserves API rejection details through `onError` and
offers explicit bare-mode recalculation; never auto-clip or silently remove DNA.

**Adaptive EM sampling (November 24):** UI defaults to field-driven refinement on a bounded surface/gap
octree seed; uniform remains selectable and is the backward-compatible API
default. Refines near all metal/coating boundaries, masks metal, stores actual
local sample centers and cell sizes. Slices select intersected cells; values are
center samples, not planar solutions or cell averages. Budget/achieved sizes are
reported. Archive v2 preserves adaptive geometry and reads v1 uniform archives.
Close metal gaps (≤10 nm) receive four center samples per selected base cell,
using extra bounded allocation rather than competing with surface refinement.
Field refinement uses neighbor log-intensity variation and localized brightness,
up to three passes and one base budget of additional leaves. Each new sample is
a direct Maxwell evaluation; limits/unresolved candidates are reported. Geometry-only
adaptive sampling remains selectable. This is a heuristic, not certified field error.
The 1–12 px dot-size slider redraws cloud/slices without solving or changing data.
See EM analysis documentation for weighting and trajectory layout limits.

**EM throughput (November 24):** pinned MiePy 1.1.0 now uses the exterior VSH
evaluator in `backend/physics/em_field_evaluator.py`, reusing radial functions
per degree and angular functions across electric/magnetic and ±m terms. The
coupled solve, full coefficients, probe convergence and masks are unchanged;
unqualified MiePy versions retain their own evaluator. Independent complex-vector
oracles (including synthetic coefficients and poles), analytic limit, streaming
failure/order checks and cancellation tests pass (12 focused analysis tests).
Five full-map comparisons retain identical exported intensities/masks/orders.
Warm Plasmonic 33³ solve: 10.13 → 1.05 s; dense close-gap 49³: 33.81 → 3.29 s;
four asymmetric spheres 33³: 34.64 → 3.26 s. Timing/provenance receipts and baseline
profile are under `.development-artifacts/em-performance/`; reproduce with
`scripts/benchmark_em_analysis.py` in the isolated EM environment.
CLI `--stream` handles one optical snapshot/result per JSON line with warm imports,
fresh convergence each frame, bounded per-frame storage and fail-fast errors.
`python -m backend.physics.em_volume_archive DESTINATION` now accepts JSONL
`{frame_index,time_ps?,input}` envelopes and writes lossless unrounded float64
volumes, bit-packed masks and full per-frame optical metadata to independently
compressed NPZ files with an atomic checksummed manifest. Completed frames remain
readable after later failure; no overwrite, automatic resume or trajectory import.
Seven archive tests plus the real solver CLI test verify precision, random access,
mask padding, corruption detection and failed batches. A 300-entry storage test
cycling two solved snapshots gave 147.3→26.9 MB at 33³ and 480.9→114.5 MB at 49³;
this was not a 300-frame MD analysis. Receipt: `em-performance/volumes.json` under
the development artifacts directory. Python field-thread test (49³, order 10):
one thread ~3.11 s, two ~2.76 s, four ~16.68 s, identical vectors. Keep production
single-threaded. Research in docs/em_analysis.md covers MiePy's reported ~12× GPU
coupled-solver gain at ~1,000 particles (not volume evaluation), CELES, SMUTHI,
BIM-Sim and CPU parallelism. Future acceleration should target spatial field
evaluation or bounded independent-frame processes; GPU gains not measured locally.
Three displaced snapshots: 3.89 s streamed vs 5.31 s in fresh optimized processes.
Trajectory extraction, fixed world-grid/illumination and movie export remain
future work: the current pair-aligned frame rotates illumination with the pair.
App verification passes both polarizations, slice display, overlay teardown and
unchanged source-file hash on the existing Plasmonic part. Both browser scratch
roots were verified removed. `main.js` delta: 0 lines.

## Gür 2016 benchmark selected; sequence/topology audit (2026-11-22)

**Importer repair authorized and implemented, November 22/23.** New imports use
v3's complete existing native HC frame and active-span helix lengths. No locked
constants, crossover indices or source routes were changed; v1/v2 remain pinned
for historical replay. `workspace/Gur_2016_cadnano_v3_review.nadoc` was created
through the real recorded Import caDNAno route and publication guard. Its saved,
reopened feature log independently replays without recovery snapshots. All 167
source paths match; there are 24 native overhangs and no terminal extensions.
All 350 ordinary crossovers, including all 342 core junctions, have native Full
O5′ endpoint separations below 1.2 nm (core maximum 1.085322 nm). The 16 genuine
nonstandard helper/overhang-root forced ligations remain stretched; this repair
does not validate those roots or establish a simulation-ready benchmark.
Source sequences are still unassigned. Evidence and qualification script:
`.development-artifacts/gur-hc-import-v3-20261123/`.

Native canonical straight HC export/import now restores exact origins/extents
and sequences using bounded explicit NADOC metadata alongside standard caDNAno
vstrands; no atom/reference snapshot. Strict roundtrip tests compare every atom,
bond and displayed base/backbone position without alignment. See
`REFERENCE_CADNANO.md` for scope and metadata constraints.

Existing native `workspace/6hb_e_test.nadoc` roundtrip independently compared
4,924 Full nucleotide sites, 100,880 generated atoms, 113,056 bonds, 234 ordinary
crossovers and 75 assigned sequences: zero coordinate/length differences, no
alignment, original −21 bp origin restored. Source file unchanged. The live
backend advertises importer 3; the actual Import menu was exercised with the
original Gür source and confirmed version 3, no browser errors. Full viewer
canvas was captured and visually inspected; isolated browser/server storage was
removed and its absence verified. See `native_roundtrip_audit.json`,
`live_backend_contract.json`, and `browser_review.json` in the v3 evidence folder.

The mandatory >20% bond-review gate now checks both all backbone edges and
interhelix junctions. Imports retain a review warning; agent publication requires
a clean report or documented exact-design review alongside process replay. See
[the workflow](../docs/design_bond_review.md).

**Historical v2 baseline below; superseded for geometry review by the v3 file.**
User requested an unchanged importer baseline after confirming the prior delivery
was manually reconstructed, not imported. `workspace/Gur_2016_cadnano_import_review.nadoc`
uses the real recorded Import caDNAno route, one import feature, and the exact
423708-byte NanoBase source embedded (SHA25638d57791…); publication guard and
saved/reopened independent replay pass without recovery snapshots. No phase edits,
sequence assignment, connection replacement or relaxation were applied. All167
complete source paths match. It contains9helices,167strands,350crossovers,
16forced ligations at helper/overhang roots,24native overhangs and0extensions.
All342core connections are ordinary crossovers. Sequences remain unassigned
because the deposited caDNAno source supplies routing only.

The historical v2 direct import did NOT fix geometry:285/342core junctions and24/24overhang roots
exceed the existing1.2nm displayed O5′ endpoint diagnostic. The prior Helix1bp90
→Helix0bp90 pair appears as Helix3bp90→Helix1bp90 in direct-import viewer labels:
1.531nm in the reconstruction versus3.298nm in direct import. The reconstruction
overrode phases/axes, then geometry normalized its phases back to native while
retaining reflected XY. Direct import's trimmed axes instead trigger stored-pose
retention, so imported phases and34.3°/bp twist survive. Neither is accepted as a
simulation seed. Read saved-file comparisonJSON/PNG and publication receipt in
`.development-artifacts/gur-direct-import-review-20261123/`.
Saved import opened in the actual app on an isolated backend; Full-view bp90
screenshot visually inspected, Import feature present, no browser errors.
Temporary workspace/profile/session artifacts were removed and verified absent.
Recorded-import capacity checks:134focused tests plus1OpenAPI bound check pass;
this qualifies import/replay transport, not molecular geometry.

Root cause subsequently established against caDNAno/oxView source and NADOC
history: independently checking caDNAno2's actual crossover tables accepts all
332staple+10scaffold core edges at the existing indices (no loops/skips).
The importer retains a legacy reflected-axis/angular convention while native
HC was changed in April and its twist made exactly720/21° in August. Its padded
`length_bp=1302` versus trimmed axis makes the June pose guard bypass native
normalization (35.404nm core Z-extent discrepancy). VoltronCoreArm is SQUARE,
has active-span metadata and consistent native axes;1206/1206ordinary junctions
are below1.2nm. It is not a control for this failing HC import branch.
Numerical arrays only, without creating/changing a Design: applying existing
native HC axes+phases+exacttwist to the same342source edges removes all>1.2nm
core endpoint gaps. Axes-only or angular-only changes fail; retaining rounded
34.3° twist leaves29gaps>1.2nm. Do not fit new phase constants or shift routing.
That investigation did not change production geometry. Root-cause evidence and pinned upstream
source downloads: `.development-artifacts/gur-import-root-cause-20261123/`.

The earlier workspace file/live document retain the rejected six-helix model.
At initial triage it had342forced ligations,24extensions,zero crossovers,
zero overhangs and865feature entries; a later manual operation converted the
bp90junction to an ordinary crossover (341forced ligations,1crossover).
They do not match the909-command publication receipt.
Subsequent app revisions retain the old topology; stale-session overwrite is a
possible mechanism, not a conclusively traced write. The new direct-import
review authorization does not promote the withdrawn reconstruction or authorize
production geometry changes.
At initial triage all342 forced-junction display endpoint separations exceeded the documented
1.2nm diagnostic threshold (median2.49nm,max3.89nm; O5′ display endpoints, not
chemical O3′–P bond lengths). Prior scatter plots omitted bonds;172 validator
passes were167 sequence-length rows plus5 structural checks. Replay and125
software tests did not establish geometric validity. The attempted corrected
recipe bypassed Extrude's rejection using strand editing and auto-tagging;
that is a triage finding, not an approved reconstruction workflow.
User reports a14bp shift would align junctions with allowed sites. Stored/live
lookup currently accepts342/342 at original indices and0/342 after either±14bp;
the later complete-frame diagnosis resolved the visual discrepancy without an
index shift. Refer to helices only by visible labels: the v3 direct-import
example is Helix 3 ↔ Helix 1 at bp 90, with a 0.809561 nm endpoint separation.

User selected Gür et al., ACS Nano 10, 5374–5382, DOI10.1021/acsnano.6b01537,
replacing Hartl as the immediate experimental histogram benchmark. NanoBase292
`6HB_fng_Final.json` is downloaded and read-only audited. All142 core staples
and24 binding staples uniquely match SI sequences exactly at scaffold consensus
offset0; reciprocal pointers are valid. All24 unpaired A15 tails are terminal3′.
Source scaffold has7182nt; SI consensus has7223nt. User clarified that matching
sequences establish compatibility with multiple scaffold lengths and deliberately
unused loops; reproduce the deposited routed body without restoring the remainder.
A7249/7560/8064 scaffold would leave67/378/882nt unrouted, respectively (length
accounting only; no claim of independently verified7560 insert sequence).
Historical attempted correction (acceptance withdrawn): the builder published
`workspace/Gur_2016_6HB_A15_review.nadoc` after explicitly deleting the old file.
The old design had342 forced ligations and24 extensions; it must not be reused.
The attempted replacement used the deposited lattice cells and bp indices, native bundle
phases/twist,342 ordinary crossovers (332 staple,10 scaffold),24 native A15
3′ overhangs, zero forced ligations and zero extensions. Six core tracks plus
three source helper tracks retain all167 exact ordered paths and166 SI sequences.

Importer v2 now preserves original honeycomb `grid_pos` rather than reflected,
normalized display coordinates. Axis geometry, bp_start and locked phase constants
are unchanged. Version1 remains explicit for replay of existing import histories;
new recorded uploads select version2. All342 core junctions match the original
lattice tables; that alone does not resolve the user's14bp observation or prove
geometry. The raw importer still represents16
noncanonical source helper-root transitions as forced ligations (not core DX
crossovers); ordinary overhang detection identifies all24 handles. Do not confuse
those source ssDNA attachments with the former228 misclassified core junctions.

The withdrawn reconstruction used bundle, strand drawing/editing, crossover placement,
precursor deletion/overhang detection, and overhang sequence commands. Some source
helper-root sites are outside the Extrude tool's phase gate. The recipe routed
them through strand editing instead; do not repeat this bypass as a correction.
Temporary helper scaffold precursors were explicitly removed;
that native operation detects the exposed overhang domains. A15 sequences are
also set on each native OverhangSpec, not just the owning staple string.
Complete source-path/sequence and semantic-count assertions precede publication.
Rebuild and evidence: `.development-artifacts/gur-topology-audit-20261122/`
`build_corrected_review.py`, `publication_receipt.json`, and
`corrected_review_geometry.png`. The old `build_review.py` is disabled.
Read-only historical diagnosis remains in
`.development-artifacts/gur-import-diagnosis-20261122/diagnosis.json`.
This is an unrelaxed topology review, not a validated simulation seed.
Experimental target: SI S2 centre distance42.27±5.44nm; SI S3 diameter17.4±1.55nm.
Histogram is from the DTPA-dithiol/T19 condition, not C6 monothiol. Thesis chapter3
provides chemistry and12mM MgCl2+300mM NaCl assembly conditions. Raw coordinates
not located; projected deposited-microscopy histograms are the initial target.
Do not call this an experimental C6 parameter validation.

## Earlier Hartl AC benchmark and explicit C6 export (2026-11-22)

User selected Hartl 2018 AC block with A15/C6–T19 and A9/C6–T8, requested C6
development and graphs against published data. The decision, numerical targets,
uncertainty definitions and predeclared comparison protocol are in
`docs/validation/hartl_ac_gold_2026-11-22.md`; exact SI Table S1/S2 transcription
is `experiments/mobile_gold/hartl_ac_reference.json`.

`backend/physics/oxdna_gold_linkers.C6Thiol` is an explicit per-conjugation
simulation assignment for `alkyl_thiol`, using the existing reciprocal native
harmonic interaction. Provisional l0=1.0 nm and k=3 are hypotheses, not fitted
chemistry. `append_mobile_gold(..., c6_linkers={id: C6Thiol()})` preserves the
profile and authored spacer in the manifest; generic alkyl still refuses without
assignment, and C3 defaults are unchanged. No atomistic geometry, native kernel,
normal UI chemistry inference, or locked phases changed.

Numerical C6 qualification passes under
`.development-artifacts/hartl-ac-c6-20261122/c6/`: six reciprocal force/torque
checks and five seeds × two timesteps, 160 independent pair histories per dt.
The initial four-seed angular stationarity gate was inconclusive (0.062514 >
0.060); one bounded extra seed 6509 passes unchanged criteria (0.05012 < 0.060).
Original failure and post-hoc nominal-CI limitation remain in the report/JSON.
22 focused software tests pass; 16 native receipts and unchanged engine/source
hashes verified. The numerical figure is `c6_gold_equilibrium_2026-11-22.svg`;
chemical parameters remain provisional. The AC origami simulations have NOT run. User supplied
`C:\\Users\\joshu\\Downloads\\nl8b00412_si_001.pdf`, accessible read-only through
WSL; it matches the public SI hash and has no embedded editable design.
User now requests NanoBase search then reconstruction from publication images.
All 112 current public NanoBase records inspected; no matching block. Entry292
is a different gold 6HB (actual file has six occupied and four empty helices).
Source-constrained reconstruction is selected; no further request for an editable
file is pending. Stein tables provide165 unique precursor sequences; all18 Hartl
protrusion prefixes map to precursor sequences. Exact routing/A/C assignments
remain unverified. IMPORTANT user explicitly chose literal S14 sequences over
nominal A9 prose: S14rows16–17 append A8. Preserve body truncation differences;
do not globally shorten T19 tails to construct T8. Audit and source correspondence
JSONs are in the campaign's `nanobase/` directory. No substitute
block has been authored. The published-data plot labels MD as pending; do not
report experimental agreement from the single-graft numerical test.

## Mobile-gold numerical qualification (2026-11-22)

The earlier review tasks 1–2 qualified numerical behavior; the subsequent
Gür selection above now supplies the target for task 3. Current installed CUDA gold/coating-capable build
passes scalar-energy finite-difference forces/torques, total reciprocity,
arbitrary orientations, periodic wrapping, DNA/core and core/core contact,
NVE timestep comparison and restart checks. Bare 10 nm gold + one T graft
equilibrium passes Boltzmann radial/angular distributions, mean kinetic
temperatures, stationarity and timestep equivalence at dt=.002/.001 using
128 independent pair histories per timestep. The original 96-pair campaign
had one inconclusive angular stationarity gate; a bounded fourth seed at both
timesteps closed it without parameter or tolerance changes. Coarse DNA rotation
is 0.945±0.040 of target, within the predeclared 15% bound, not an exact-thermostat
claim. Five focused analysis tests pass. No production physics changed.

`experiments/mobile_gold/qualification_*.py` supplies reusable native-operation
fixtures, guarded publication/saved replay, run receipts and independent oracles.
Evidence lives under `.development-artifacts/gold-qualification-20261122/`;
[report](../docs/validation/oxdna_mobile_gold_2026-11-22.md) includes exact scope,
thresholds, initial/follow-up outcomes and reproduction. Linker chemistry,
corona/transport and origami health remain unqualified; `parameters_qualified`
stays false. Legacy direct-written toy fixtures are not the new authoring path.

## Opened-file metadata and second-particle fitting (2026-11-22)

Actual browser reproduction on the user's Plasmonic copy found
`authoring_state_mismatch: metadata`: evaluation capture discarded
`document_history`, including the recorded filename/name changes made by Open
File. Source replay therefore used the initial recipe name and rejected fitting
before positioning the second NP. `part_capture_inputs` now retains and charges
document operations as replay inputs, with the same isolation and resource
limits; feature recovery snapshots remain excluded. Regression coverage checks
renamed replay, tamper refusal, isolation and byte accounting (49 focused tests).
The isolated Playwright exercise used real controls: open the saved part,
right-click NP2 → Conjugate Manager → OH3 → Create ssDNA handle → Apply, then
right-click NP2 → Attach to overhang → pick OH4 in the canvas, File → Save, and
reopen the file. All four connections survived; NP2 closure residuals were below
5e-9 nm. Evidence and publication receipt: `.development-artifacts/np-second-ui/`.

The independent audit also exposed a copied-document save bug: an embedded
base revision still belonged to the original project UUID. Revision
materialization now drops that foreign storage pointer and seeds the new
project's revision lineage while retaining the complete construction/document
journals. All 25 project-revision tests pass, including copied portable receipts.
The audit reuses independently replayed identical document inputs across
loadout checks within one bounded worker, but still checks every receipt and
independently verifies each branch. Its cache/tampering regression passes.
The completed part was saved and reopened again using actual File controls
after this storage fix; all four applied connections remained present.
Publication passed in 136.68 s: 27 commands, 3 document operations, 1 loadout,
physical references checked, no recovery snapshots used. Delivered
`workspace/Plasmonic_two_NPs_attached.nadoc`; original Plasmonic input hashes
unchanged. Temporary screenshot, candidate copy, isolated browser workspace and
bridge credentials removed; compact logs, receipt and cleanup inventory retained.

## Multiple gold particles in native fitting (2026-11-22)

Removed `_source`'s obsolete document-wide one-particle/one-graft restriction in
`part_np_fitting_commands`. Admit source-free uncoated gold through the existing
application work gate; validate every owner and anchor restoration, but pin and
fit only the selected particle's layer/anchors. Four anchors are allowed per
particle; the 128-version/reference/geometry limits remain global. Other particles
and their coronas already participate in the shared placement collision checks.
Duplicate graft ownership, foreign selected handles, shared targets and unowned
duplexes stay rejected. Numerical kernels are unchanged; historical engine pins
remain strict (older fits require explicit regeneration/recreation).
Native two-host/two-particle regression covers first fit with a second bare NP,
second fit with the first already attached, exact preservation of the first NP's
pose/graft/connection/duplex/emitted DNA, clearance and full independent replay.
Seven existing fitting contract checks also pass. main.js LOC delta: 0.

## Workspace save after fitting / browser recovery (2026-11-22)

An `empty loadout snapshot payload` 500 in `materialize_loadouts` is a document
storage failure, not a fitting failure. Ordinary `_design_response` previously
sent only loadout ID/name/size; browser recovery could reinstall that stub without
its embedded snapshot or revision cursor. Responses now retain branch metadata
and revision identifiers while omitting large compressed snapshots. Shared
`design_loadout_storage` restores missing bodies from exact local revisions, or
from an unsaved live editable branch. Workspace Save resolves original-project
pointers before Save As changes identity; only session-observed heads may advance.
Unknown competing heads still conflict; unrecoverable inactive branches produce
an actionable 422 instead of fabricating content or overwriting the file.
Validated with 7 new recovery/save API tests, 24 project-revision tests and 19
identity/autosave API tests. No fitting or molecular changes; main.js LOC delta 0.

## Distal placement performance (2026-11-22)

Follow-up: exact single-tether extension reduces optimization to three rotation
coordinates, with the general search retained when full extension is obstructed.
All general multistart seeds get a 100-iteration first pass; only if none is
feasible do all starts get the original longer recovery budget. Closure/contact
acceptance is unchanged; this is still a sampled local optimum, and selection can
change. Plasmonic complete append measured 7.77/24.14 seconds (first/second), versus
18.98/45.91 before this follow-up. Independent serialized/reopened native replay
verified in 22.00 seconds. Single-root distance is exactly its 14.3623357 nm bound;
two-root distance is 14.29555 nm (previous search 14.33283 nm), reflecting a
different first-attachment orientation/local optimum, not relaxed closure.
Evidence: `.development-artifacts/np-performance/bounded-wall.log`.
Follow-up validation: 20 focused backend checks passed (6 optimizer, 7 native
placement/replay, 7 fitting contract). Placement suite: 192.66 s versus 500.83 s.
Browser manager Apply/reapply passed in 1.4 min; rendered Full-view inspected and
all test parts, revision stores, credentials and reports verified cleaned. Original
Plasmonic source hash unchanged. main.js LOC delta remains 0.

The `Regenerating from saved inputs` label spans native prefix proof plus the new
fit. Profiling the Plasmonic F1–F19 construction and two saved attachment selections
found no recursive fitting: the second append fits the first attachment once for
proof and the second once for authoring. The optimizer dominated (111 of 132
profiled seconds), with 85,118 clearance evaluations and many 500-iteration starts.

The shared solver now memoizes exact pose-only constraints locally (128 entries),
avoiding repeated Jacobian/base-point and distance-bound-variable evaluations.
After reaching the geometric distance upper bound, remaining starts seek bundle
clearance directly within the same distal band. Convergence is 1e-8; all geometric
acceptance checks retain their previous thresholds. No prefix proof is skipped,
no cross-document fit cache is introduced, and historical engine pins remain strict.
Unprofiled complete append timings on the user's 20 nm/63-handle inputs improved
from 42/83 seconds (first/second) to 20/45 seconds. This supersedes the earlier
minute-scale performance observation below for this fixture, not for all densities.
The original workspace file is read-only; benchmarks reconstruct native inputs and
record new fitting features in memory. Evidence is in
`.development-artifacts/np-performance/`; no structure snapshot is published there.
Validation: 17 focused backend checks passed (3 optimizer work-reuse regressions,
7 placement/independent-replay checks, 7 fitting-command/provenance checks). The
real Conjugate Manager Apply plus saved-version reapply browser flow passed in
1.9 minutes; its Full-view screenshot was inspected. Test parts, revision stores,
bridge credentials and browser reports were verified removed. main.js LOC delta: 0.
The final confirmatory Plasmonic run measured 18.98/45.91 seconds; serializing and
reopening the in-memory result followed by independent native replay verified the
complete process in 44.59 seconds. The saved source SHA-256 remained unchanged.

## Generated handles for unsequenced overhangs (2026-12-05)

Generate retains an unsequenced selected overhang and uses its actual domain
length instead of the standalone 16 nt default. Apply composes public recorded
`overhang-sequence`, `nanoparticle-conjugate` and `nanoparticle-attach-overhang`
commands. The target receives the reverse complement before corona creation;
failures remain visible in the manager. Manual sequence edits and row deselection
still mean standalone handles. Pending generator responses cannot restore a
selection that changed while awaiting generation. Binding orchestration lives in
`frontend/src/ui/nanoparticle_conjugate_binding.js`; main.js delta is zero.
The source `workspace/NP_poly_test.nadoc` was inspected only, not repaired.

## Conjugate-manager overhang selection (2026-11-21)

Choosing or switching an overhang preserves the coverage slider and exact strand
count. Clicking the selected row again deselects it, retaining its sequence as a
standalone handle. Selection changes invalidate handle readiness; Create ssDNA
handle must be used again before Apply. Deselecting must not create an overhang
connection. Browser regression: `gold_conjugate_selection.spec.js`.

## Full gold corona coverage (2026-11-21)

The user's requested full-coverage range is through 100 nm (3,142 direct-thiol
strands at the existing central density). Recorded thiol creation, connection
application and fitting now share the existing public 10,000-handle envelope;
the whole-design application / generated-corona nucleotide ceiling is 2,000,000.
`core/nanoparticle_limits.py` owns the gold-specific reference and worker budgets.
Explicit fitting jobs use bounded larger capture and transport; generic proof,
coating and operation-input budgets are unchanged. Existing ownership checks,
four-anchor solver scope, 128 connection versions and unsupported geometry
families remain enforced. Large coronas display 128 explicitly labelled
representative strands in the manager preview; Apply retains the exact count.

Free non-grid helices return unchanged before document-wide phase-ownership
scans. This preserves geometry while avoiding quadratic corona work during
root-bond validation. Regression coverage in `test_gold_coverage_limits.py`
constructs/reopens/replays full coronas and fits 3,142 twelve-base handles in a
real worker, then independently replays its returned recipe. No saved user part
is migrated. Manager corona creation and attachment remain separate transactions.

## Move/Rotate Apply lifecycle (2026-11-21)

Gold/quantum-dot and protein Apply use the shared tool confirmation path. A
successful commit (or unchanged pose) detaches the attachment gizmo, deactivates
Move/Rotate, and closes the popup. Commit failures leave the session open for retry;
repeat Apply clicks during an attachment save cannot submit another commit.
The panel's Cancel/Reset still delegate to the attachment preview controller.

Move/Rotate routes an owner plus its automatically selected conjugate strands
through `attachment_move_selection.js` before the nucleotide tool can claim the
strands. Activation must allow a selected nanoparticle or protein even when
the part has `group_organization`; the Placement-only guard applies to DNA/group
selection. The nanoparticle subsystem uses the shared Apply lifecycle, with no
second direct commit listener. Its live free-corona snapshot must survive the
bound-duplex capture (`append=true`), and surface connectors follow the same
particle delta. Numeric fields receive the actual constrained transform.
Bound Move/Rotate now adapts the NP and 1–4 rigid duplex followers to the same
`tether_network_solver.js` used by compliant cluster motion. Each duplex has a
host-root tether from the existing duplex-tether endpoint and a separate tether
from its conjugated backbone to the gold surface (scheme spacer contour). Host
DNA stays fixed. The collision checkbox controls existing duplex-contact checks;
this is not a gold-core or atomistic collision solver. Reset restores the exact
baseline, including initial strain, without running it through projection.

The frontend records every follower's explicit world Move/Rotate gesture alongside
the NP gesture. Native `nanoparticle-bound-move` applies those existing rigid
transforms atomically, rejects missing/duplicate/unowned followers, and preserves
the original one-anchor command path for histories without `duplex_moves`.
This reuses manual cluster-motion semantics; it does not change automatic fitting,
root atom construction, contour definitions, or the isolated distal-fit candidate.
HTTP Attach now captures the revision after acquiring its save hold, avoiding a
stale body revision when an autosave completes during the preceding NP move.
Manual `gizmo_move` also transports free thiol handles' azimuthal orientation,
using the same helix-frame transport as biotin handles. Updating only radial axes
introduced an extra axial spin (0.132 nm preview/Apply mismatch in the two-anchor
browser fixture). Pose-only automatic fitting retains its existing policy.
No phase constants or atom templates changed; main.js LOC delta is zero.
Validation: 164 focused frontend checks, native two/four-follower rigidity and
independent replay checks, arbitrary-corona-rotation replay, and two browser
flows (free/single + two attachments) passed. Browser Apply agrees with preview
within 1e-4 nm; Reset/Cancel restore the starting display. Checks used Full view;
atomistic live-preview parity and pointer feel were not separately qualified.
All prefixed browser parts, revision stores and report artifacts were cleaned.

## Topic navigation and current boundaries

Reorganized October 17, 2026. Read the retained contracts here, then only the
matching detail below. Dated results and old handoffs are not new verification
or authorization; current user instructions and `CLAUDE.md` take precedence.

**Attachment authoring (2026-10-09):** `ui/nanoparticle_attach.js` owns right-click
Attach to overhang → one-shot overhang selection, Escape, filter restoration and
error handling. `api/nanoparticle_attachment.py` is the shared atomic builder for
the new endpoint, Conjugate Manager binding and standard generated designs.
Reuses thiol handles, existing antiparallel duplex application and closed-loop
kinematics; generator locks centers and shares the rigid circle/roll fitter.
Occupied targets and unreachable fits reject before commit. Per the October 30
user correction, automatic fitting preserves covalent root length in both viewer
and export atom geometry; DNA/protein/other-core collisions are advisory and never
justify stretching a root. Manual movement remains free to stretch bonds. Scope: uncoated gold;
existing coated-particle chemistry remains separate. See docs/nanoparticle_conjugation.md.
The endpoint checks the submitted revision before fitting, then compares design
content inside the feature transaction: an intervening autosave may advance the
active loadout's persistence cursors, but a real design edit rejects the fit.

**Status (2026-09-12): Gold nanospheres and quantum-dot catalog/import are implemented; gold nanorods remain a menu placeholder.**

Gold nanospheres are persisted as `Design.nanoparticles` display records with diameter (nm),
visibility, and a rigid pose. Creation, resize/move, and deletion use the
`nanoparticle-{create,patch,delete}` snapshot feature-log operations, so undo, timeline revert,
save, and reload use the standard design-state contract. The core itself never enters DNA
topology; thiol surface strands do, through the ownership records described below.

The frontend `nanoparticle_subsystem.js` owns metallic-gold sphere meshes, picking, canonical
`{kind: "nanoparticle", id}` selection, the shared protein-style transform gizmo behavior, and the
right-click Edit diameter / Conjugate Manager / Delete menu. REST endpoints live in
`routes_nanoparticles.py`; `window.__nadocTest.nanoparticles` is the stable Playwright facade.

**Thiol conjugation (2026-09-02).** `Design.nanoparticle_conjugations` owns a
versioned thiol surface specification and maps every surface site to a real
`Design.strands` strand on a `__np__...` virtual helix. The four initial presets
are direct thiol, alkyl-thiol, PEG-thiol, and PEG-thiol backfill. Coverage uses a
nonlinear 1/2/3/5/10/25%/50%/75%/100% control and reports both a central estimate
and literature-based range. Applying/replacing/removing a corona is one snapshot
feature operation. Unbound owned helices translate/rotate and resize with the
particle. A surface strand can be converted in-place (same strand ID) to an
ordinary `OH_BINDER` on a compatible overhang.

The gold core intentionally remains non-atomistic. Full representation draws the
surface-to-DNA connector; atomistic modes add S plus scheme-dependent C/O linker
atoms and explicit linker/surface bond segments. Automation lives at
`window.__nadocTest.nanoparticles.conjugation`; backend CRUD/estimate/validate/bind
routes are in `routes_nanoparticles.py`.

**Handle connections (2026-09-03).** The right-sidebar Overhang Connections card
has an NP-handle ↔ overhang mode with a compact two-option direct-connection
picker. The thiolated terminus is the handle root. UI and API independently
reject any attachment choice that would produce parallel rather than
reverse-complementary strand directionality. Applied versions materialize a
native measurable Duplex; collective N-anchor relaxation reorients rigid
handle/overhang duplexes before translating the particle and carries every owned
surface handle with the solved pose. Public workflow and automation documentation
lives in `docs/nanoparticle_conjugation.md`.

Playwright validation copies `workspace/NP_test.nadoc` to a prefixed file under
`workspace/playwright_tests/` and never mutates the original. Spec teardown,
global teardown, and the exit-time artifact cleanup reporter jointly remove the
fixture, screenshots, traces, reports, and `.last-run.json` on success or failure.

- [Nanoparticles — continued detail](details/project_nanoparticles/01-nanoparticles.md)

<a id="gold-quenching-research-and-display-2026-09-12"></a>
- [Gold quenching research and display (2026-09-12)](details/project_nanoparticles/01-nanoparticles.md#gold-quenching-research-and-display-2026-09-12)

<a id="gold-creation-optical-popup-2026-09-12"></a>
- [Gold creation optical popup (2026-09-12)](details/project_nanoparticles/01-nanoparticles.md#gold-creation-optical-popup-2026-09-12)

<a id="streptavidin-coatings-2026-09-12"></a>
- [Streptavidin coatings (2026-09-12)](details/project_nanoparticles/01-nanoparticles.md#streptavidin-coatings-2026-09-12)

<a id="fixed-core-oxdna-minimal-build-2026-09-13"></a>
- [Fixed-core oxDNA minimal build (2026-09-13)](details/project_nanoparticles/01-nanoparticles.md#fixed-core-oxdna-minimal-build-2026-09-13)

<a id="explicit-dna-occupancy-2026-09-14"></a>
- [Explicit DNA occupancy (2026-09-14)](details/project_nanoparticles/01-nanoparticles.md#explicit-dna-occupancy-2026-09-14)

<a id="biotin-visualization-2026-09-14"></a>
- [Biotin visualization (2026-09-14)](details/project_nanoparticles/01-nanoparticles.md#biotin-visualization-2026-09-14)

<a id="atomistic-loading-audit-2026-09-14"></a>
- [Atomistic loading audit (2026-09-14)](details/project_nanoparticles/02-atomistic-loading-audit-2026-09-14.md#atomistic-loading-audit-2026-09-14)

<a id="biotin-terminal-extensions-and-alpine-validation-2026-09-16"></a>
- [Biotin terminal extensions and Alpine validation (2026-09-16)](details/project_nanoparticles/02-atomistic-loading-audit-2026-09-14.md#biotin-terminal-extensions-and-alpine-validation-2026-09-16)

## November 21 — maximum-distance attachment proposal, not promoted

User requests automatic Attach to Overhang to maximize distance from covalent
anchors while avoiding DNA. `experiments/nanoparticle_distal_review.py` composes
native Move/Rotate and fixed-center Attach to Overhang operations in an isolated
review. No production fit source changed. Prepared Help → geometry Review case
`gold-distal` shows a 20 nm/32-strand single-anchor example, 12.919404 → 15.073183 nm
root-to-center distance; core clearance −7.935603 → +0.718485 nm, duplex clearance
+0.039799 nm in Candidate. Viewer/export root lengths remain equal within 1e-7 nm.
Serialized branch histories independently replay through the native long-command
executor. The review renders exact atom defects and gold cores in four panels.
128 maximum-distance directions are sampled; shorter-distance fallback and
multi-anchor objective are not implemented. Promotion still requires explicit
approval of demonstrated geometry per feedback_geometry_change_authorization.md.

## November 21 — multi-anchor distance candidate

The user accepted the single-anchor direction and requested multiple attachments.
`experiments/nanoparticle_distal_solver.py` adds a max-min rigid pose search for
1–4 links, hard closure/core exclusion and optional molecular clearance constraints.
`nanoparticle_distal_clearance.py` evaluates native rigid swings/export-root rolls,
host DNA, free corona and mutual duplex contacts without authoring a molecular
state. `nanoparticle_multi_distal_review.py` authors each accepted result through
native Move/Rotate, Apply Connection v2, and collective Relax, then independently
replays the serialized history. This supersedes the earlier single-anchor-only
candidate boundary; ordinary production placement remains unchanged.

The `gold-multi-distal` Help geometry Review case shows four attachments on a
20 nm gold/128-handle particle. Nearest-anchor distance 16.973822 → 17.167133 nm;
all four closures below 1e-6 nm, minimum duplex clearance 0.324386 nm, gold-core
clearance 0.627596 nm; viewer/export root lengths preserved to 1e-7 nm. Zero
inter-strand atom clashes and piercings on both sides; internal thiol-linker atom
flags 45 → 47 remain explicit. This sampled nonconvex optimizer has no global
optimality certificate. Four anchors is the unchanged ordinary native command
limit. No attachment may be exchanged or discarded to improve the objective.

Validation: nine numerical solver tests, four native multi-anchor/replay tests,
12 review UI tests and the four-anchor browser flow passed. Full and atomistic
attachment-focus views were visually inspected; browser artifacts were cleaned.
The candidate retains a valid existing native fit if the search cannot improve
it. Two/three-anchor example searches take roughly 1–1.5 minutes; interactive
performance and larger/full-coverage multi-anchor cases are not qualified here.


## November 21 — distal placement production integration

User explicitly requested promotion into Apply Connection and every NP connection
route after reviewing the earlier distal behavior. `nanoparticle_distal_placement`
is the shared production entry point; its core numerical solver prioritizes
minimum root distance then bundle surface gap, with rigid links and collision
constraints. Ordinary attachment, recorded saved-version application and legacy
application wrappers share it; generated fixed-center fitting retains its explicit
center constraint. Native topology materialization remains separate so historical
commands and generated intermediate construction do not silently gain a fit.
New saved-version applications carry `placement_engine`; old commands without it
retain topology-only semantics. Numerical historical engine hashes are not rewritten.
Earlier isolated review sections above describe historical evidence, not current
Apply behavior. Focused production and browser validation is tracked in the current
change; no user document is migrated or rewritten by the implementation.

Validation for production integration: 19 focused backend tests pass (single,
two/four-anchor native authoring plus independent replay; fixed-center, infeasible
and obstacle checks; numerical contract checks; saved-version Apply/Unapply/Apply
replay). The real Conjugate Manager and saved-version reapply browser flow passes
with no console errors. Its original 32-handle, long-scaffold run took roughly 3.6
minutes for the complete flow (1.9 minutes after the performance change above);
interactive latency at maximum density is not
qualified. A Full-view screenshot was visually inspected. Reapplication now
refreshes restored free carriers at the current NP pose before capturing local
joints; a regression asserts the local graft radius survives reapplication.
main.js LOC delta: 0. User workspace designs are not migrated by this change.

The native fixed-center generator is also validated through actual generation,
history scrubbing, parameter edits, independent worker replay, revert and undo.
Its single-root selection now uses the same transverse-position preference as
multiple roots; the previous axial-only choice could pull a corner duplex through
its host. Existing reach margins and collision thresholds remain unchanged.
Feasible fixed-center poses skip redundant optimization because the two sphere
center objectives cannot change. Generator integration checks both fixed centers
and emitted core clearance. No geometry locks or visual goldens were regenerated.

November 22, 2026: numerical-prefix feature Revert now dispatches a bounded
evaluation job (`part_history_revert.py`) and publishes one undoable change.
Previously synchronous replay failed with "requires an explicit bounded
evaluation job". Retained commands are replayed, including partial routing groups;
snapshots are not used as proof. Old engine mismatches retain feature attribution.
The agent publication guard also runs independent numerical replay in a bounded
subprocess, preserving command ownership and physical-reference checks. For long
numerical histories the allowance is 180 seconds plus 60 seconds per recorded
NP fit/application, capped at 1,800 seconds. This budgets serial replay without
skipping commands, weakening checks, or accepting a timed-out audit.
Focused history navigation (16), numerical revert (4), evaluation jobs (10),
publication guard (20), audit worker (4), and frontend transport (16) tests pass.
`workspace/Plasmonic_test_reverted_F24.nadoc` was produced through supported
numerical-contract repair and native Revert, then published through the guard:
all 23 retained commands and its loadout replay independently, both NP poses
remain exact, and the first particle's two attachments remain. Original file
unchanged. Evidence is in `.development-artifacts/revert-f24/`.
Extended browser replay exposed a separate saved-version lifecycle limitation:
after Unapply/Apply, the host-authored `placement_engine` runtime fingerprint can
differ from the isolated replay worker (`runtime_mismatch` at the Apply row).
Do not suppress that guard or claim this sequence independently replays. The
repaired Plasmonic history contains no such row and passed the full audit.
The targeted browser flow passed: manager Apply, later-feature Revert while
retaining fitting, undo, redo, then saved-version Unapply/Apply (1.8 minutes
total, zero console errors). Test parts, revision stores, reports, screenshots
and bridge credentials were verified cleaned. Original and repaired file hashes
match their independent publication receipt. main.js LOC delta remains zero.

2026-11-23 user priority: overhang/NP attachment must become effectively instant;
a practical initial configuration is sufficient for simulation relaxation. Do
not spend minutes optimizing distal distance/clearance to machine precision.
Profile preparation, rigid solve, postchecks and replay separately. Root lengths
must still be preserved. See `docs/nanoparticle_conjugation.md` attachment latency
section and `.development-artifacts/attachment-speed-20261123/`. Exact-output
optimizations (scoped root stamping, scoped anchor geometry, indexed linker atoms)
reduce the first Gür particle's three commands to 5.16/8.52/8.39 s, versus retained
18.57/29.07/38.94 s; final pose bitwise identical, six viewer/export root endpoint
comparisons exact. Focused checks: 18 passed, then 33 passed after scoped anchor
changes (overlapping coverage). Candidate first-feasible kernel 0.003/0.228/1.123 s
is isolated in that artifact directory, not promoted; these are separate inputs
from the production trajectory, not a sequential candidate/native replay proof.
End-to-end instant target remains unmet. No new Gür review part was published.

### 200 ms follow-up — November 23, 2026

User requires every operation <=200 ms, not merely the solver or an asynchronous
acknowledgement. Still unmet. Exact-output improvements now select only needed
nucleotide positions/sequence context for sparse root emission, skip irrelevant
scaffold bows, scope pairing occupancy to requested helices, and reuse already-
checked geometry/root readings within the exact same attachment invocation.
No cross-edit/global geometry cache. Production pose selection is unchanged.
Final recorded Gür first-site timings: 3.509/6.074/6.132 s; solver accounts for
2.339/4.723/4.235 s, leaving 1.170/1.351/1.897 s outside the solver. Prior run
3.696/5.958/5.308 s illustrates timing variation. Six root endpoint comparisons
and scoped anchors equal full output exactly; final NP pose equals original
bit-for-bit. 16 sparse-position, 19 root/geometry and 18 attachment/replay tests
pass (53 distinct focused tests; some root tests were rerun).

Primary research: Box2D Solver2D local contact anchors/warm starts/bounded steps,
Müller et al. 2020 rigid XPBD, Aristidou's FABRIK. Links, derivation and caveats
are in docs/nanoparticle_conjugation.md. Isolated naive block projection failed
2/3 anchors. Better numerical prototype uses analytic export-root feasibility
cones + rigid-pose derivatives + native virtual-cloud collision polish, stopping
at first feasible pose. On separately captured production inputs, 20 repeats per
case: medians 4.9/10.5/87.8 ms; maxima 6.2/11.6/91.1 ms. These are SOLVER ONLY,
not sequential candidate attachments; no actual emitted candidate or approved
production geometry change. 6000 cone-oracle comparisons and 16 Jacobian checks
pass. Contact ties require a selected-contact derivative, not central differences
across the nonsmooth nearest-contact boundary.

Evidence/scripts: .development-artifacts/attachment-200ms-20261123/.
Next: prepare local rigid-body/collision data with correct invalidation and
incremental emission; then sequential native candidate qualification/A-B review.
Do not claim 200 ms is met, promote candidate poses from these timings alone,
weaken root/postchecks, or launch another full eight-particle build yet. Budget
exhaustion means unresolved, not proven impossible. No review part published by
this optimization pass; original feature-history and stale-active-loadout
publication requirements still apply.

**GPU EM trajectories (November 24):** optional `em_gpu.py` float64/complex128 CUDA
exterior VSH evaluator; CPU coupled solve/probes, shell interiors, near poles,
adaptive decisions and archives retained. MiePy 1.1.0 required; explicit unavailable
GPU fails, no silent CPU fallback. Archive CLI `--compute-backend gpu` reuses one
context/kernel across independent JSONL snapshots; records backend/device in each
frame. No MD importer, UI GPU switch, multi-GPU scheduler or chunk/resume added.
CPU paths remain default. CuPy/CUDA optional dependencies and run commands are in
`docs/em_analysis.md`. Initial matched 3-frame/case measurements on RTX 2080 SUPER:
Standard close bare 3.58→1.29 s/frame, separated 1.71→1.06, Fine close 10.76→3.85,
Standard 0.5 nm coated 5.81→2.99. Full solve + compressed writes; not rendering.
Independent VSH vector oracle agrees at ~4e-14; adaptive symmetry ties can change
selected cells, so matching peak values do not imply identical adaptive meshes.
Receipt `.development-artifacts/em-performance/gpu-trajectory.json` and reusable
`scripts/benchmark_em_gpu.py`; source part unchanged and temporary volumes removed.
GPU delivery checks: 39 focused tests passed (analysis, field adaptation, optional
real GPU oracle/CLI, shells, archives); Ruff and diff whitespace checks passed.
No frontend edits; main.js LOC delta 0. Benchmark scratch and probe script removed.

**Resource-aware EM scheduling (November 24):** archive CLI now defaults to `auto`;
`em_trajectory.py` runs bounded independent CPU frames in spawn processes (one
numerical thread each via threadpoolctl), or one persistent GPU process. Up to
four CPU workers, reduced by affinity/topology, host load/memory and active
simulation detection; oxDNA caps concurrency at two and blocks GPU calibration.
Automatic selection compares one CPU pilot with an eligible GPU pilot, requiring
15% GPU advantage over estimated parallel CPU throughput. Startup is included;
this first-frame heuristic does not guarantee later-frame optimality. Busy or
unknown GPU telemetry and unavailable CUDA select CPU; explicit GPU rejects busy
resources unless `--allow-busy-gpu` is requested. Rechecks between bounded batches
can reduce concurrency/switch auto GPU to CPU; they do not preempt running frames.
Single coordinator preserves ordered frame IDs/times and completed prefix on
failure, with decisions/resources in manifest and concrete backend per volume.
CLI `--workers 1..4` is a ceiling, not an override of resource guards. Install
threadpoolctl==3.6.0 in the isolated EM engine (CPU installations need no CUDA).
Local observation while oxDNA PID 301435 runs: two CPU workers, GPU ineligible;
compact receipt `.development-artifacts/em-performance/resource-plan.json`.
No oxDNA job settings/processes or molecular documents modified; no frontend edit.
Validation: 34 focused tests passed, two optional real-GPU tests skipped to avoid
contention with oxDNA. Real CPU CLI/pool exercised; GPU policy/fallback tested
with controlled telemetry/executors. Unchanged CUDA evaluator retains prior native
qualification. Rejected/occupied GPU worker is shut down to release its context
and VRAM; final scheduler tests rerun after this cleanup addition. main.js LOC Δ0.
