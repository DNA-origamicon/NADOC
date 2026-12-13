# Issues & bugs ledger — "fix next issue" loop

## ISSUE-352 — [ ] Algebraic start ranking increases attachment benchmark latency (December 12, 2026)

**Implementation follow-up:** all four selected methods are now integrated:
cheap-first candidate ordering, exact-source native display reuse with bounded
lossless worker transfer, strand-scoped sparse atomistic bridges and worker-local
GC control with cleanup inside the measured operation. Native constraint and
revision/publication checks remain; earlier numerical engines are archived.
Three final in-app repeats/case improve selection-to-completed-frame medians
2240.3 → 1691.7 ms and 2584.7 → 2091.9 ms (24.5%/19.1%). Preparation medians
1360 → 1429.5 ms and 1302 → 1254.8 ms. First-case reload regresses 3760.3 →
4416.8 ms; second 3803.3 → 3856.3 ms. Subsecond and no-regression targets remain
unmet, so this issue stays open. Software llvmpipe browser, same native-replayed
14-command Plasmonic input; no broad hardware/per-design guarantee. 145 focused
backend tests and all attachment/render/input/save/reload/replay/visual-control
app checks pass. The original 19-command file independently replays and remains
byte-identical. All isolated app roots cleaned. Raw before/intermediate/final
repeats and full surrounding-cost results:
`.development-artifacts/np-four-implementation/summary.json`.

Earlier measurements before this implementation:

Matched original 14-command input, archived pre-change engine 405c79c3… versus
current code, one warmup + three measured repetitions. Both cases succeed under
both engines. Median backend preparation + evaluation increases first 1061.08 →
1232.10 ms (+16.1%) and second 1328.22 → 1624.28 ms (+22.3%). Placement alone
increases 211.97 → 390.64 ms and 419.68 → 643.41 ms. Second accepts the same
contact-twist solution after eight additional unsuccessful algebraic-start checks
(26 versus 18 constraint queries). Ranking work and speculative checks need to
be reduced without relaxing native attachment/exclusion constraints. No fix or
rollback performed during the requested benchmark. Source part unchanged.
Evidence: `.development-artifacts/np-algebraic-start/benchmark-comparison.json`.
These measurements exclude browser, rendering, IPC, imports and history replay.

Follow-up exploration (prototypes only): cheap-first search, existing display
geometry reuse, strand-scoped sparse root work and worker-local GC control are
compatible in the two benchmark cases. Combined median preparation/evaluation
1442.41 → 908.21 ms and 1743.42 → 1249.03 ms (37.0%/28.4%); actual native
response preparation raises these to 994.71/1351.15 ms, with measured maxima
1066.53/1415.11 ms. All 144 native commands in the final two rounds succeeded.
The combination's measured preceding/following medians did not regress, but
standalone reuse increased preceding display timings and broader lifecycle/app
costs are unmeasured. Therefore neither subsecond completion for each attachment
nor no regressions elsewhere is established. No production fix applied; issue
remains open. Source part unchanged; temporary source overlays cleaned up.
Evidence: `.development-artifacts/np-four-methods/summary.json` and its linked
raw results/scripts. Single-method results and caveats are in project memory.

## ISSUE-351 — [x] Attachment checks should begin with obstacle-aware algebraic poses (December 12, 2026)

New numerical commands rank a finite family of algebraic starting poses using
particle/graft size, native overhang reach and coarse DNA/protein/NP excluded
volumes. One-link radial extension and two-link sphere intersections retain exact
closure; multi-link rigid alignment supplies additional numerical seeds. Full
native collision/root validation still decides acceptance; coarse overlap is
only a ranking signal. Current-pose and deterministic fallback attempts remain.
Historical engine 405c79c3… is authenticated and archived before changing ordering.

Geometry/solver regressions, native 1/2/4-link attachment and independent replay,
and a real app attachment/save/reload with visible/offscreen/restored/empty
controls passed. The saved NP12 → OH111 case remains unresolved under the full
constraints; the new initialization is not a claim of global feasibility or a
fix for that particular case. No user part was modified. Evidence is local under
`.development-artifacts/np-algebraic-start/`; `main.js` delta: 0.

## ISSUE-350 — [x] NP12 manual move changes existing tether constraints (December 12, 2026)

**Fix:** NP Move/Rotate now reads native root/link/graft constraints. Preview
projects rigid distances and coincident graft joints simultaneously, including
both fast and exported covalent root conventions. Collision-off mode still
enforces these attachment constraints. Apply remeasures emitted geometry and
rejects root/radius changes or graft separation above 3e-6 nm; the legacy
single-link/preconstrained entry point also checks them. Old engine c0fbbd96…
is archived with all 73 hashed source/data files, preserving historical replay.
The user's original F20 inputs are rejected from the independently rebuilt F19
state; all 19 current Plasmonic commands replay and its file remains unchanged.
Native 1/2/4-link tests and real single/multiple-link preview/Cancel/Apply checks
pass. Evidence: `.development-artifacts/np-manual-constraints/`.
This fixes manual movement, not bounded automatic attachment search coverage.

Earlier assessment: user reports Plasmonic NP12 → OH111 exhausted bounded placement before a
manual move, then succeeded after it. Existing recorded F20 moved NP12
9.0108566 nm and rotated it 62.646445°, retaining its first connection record
(saved overhang label OH2). OH111, conjugation/graft definitions and other
particle poses did not change. F21 then attached OH111 and adjusted NP12
another 2.821910 nm / 22.011933°. Read-only snapshot measurements are in
`.development-artifacts/np12-attachment-review/measurements.json`.

Native read-only measurements of those same saved states show the fixed root
and local graft unchanged, but the existing root-to-graft radius changes from
3.614205985 to 3.842667764 nm. The native root bond changes from 0.172729056
to 0.583791032 nm; the export path independently gives 0.203557453 to
0.580244402 nm. F21 preserves the longer radius and root bond. The manual
`move_tethered_nanoparticle` path applies the provided NP/duplex transforms
without root reconstruction or fitting; subsequent automatic fitting measures
and preserves the already changed lengths. Thus success after F20 does not
demonstrate feasibility under F19's original constraints.

Additionally, two-link analytic orientations are relative to the initial rotation;
fallback uses at most eight starts, with bounded collision polishing. Thus
the move changes search coverage, even with unchanged graft definitions.
The failed attempt's candidate/rejection trace is not recorded: this is a
constraint-change/search-coverage assessment, not a reproduced identification of the exact
rejecting obstacle. The initial assessment changed no geometry/solver code and published no candidate.
The picker now translates the verbose bounded-solve error to a concise
explanation, while preserving unrelated errors and numerical engine pins.
Do not suggest manual movement as a safe workaround for this tether issue.
All 14 picker tests and 29 isolated smoke checks passed; app wording verified
with writes intercepted. Smoke scratch cleanup passed; `main.js` delta: 0.

## ISSUE-349 — [ ] oxDNA creation conflates preparation, allocation and execution (2026-12-09 audit)

**December 9 live submission follow-up:** Alpine and Delta engines were updated
(see engine-maintenance evidence). GPU submission now specifies one node/one
task and preserves the saved MIG resource type. The user authorized bounded
2 GiB browser/focused-test coexistence with HC3. All 21 lifecycle tests passed.
The real app submitted Nvidia v10 job `b6b3f6e1c9c3`; Alpine receipt `37361462`
was independently confirmed PENDING/ah200 and then RUNNING on `c3gpu-e5-u13`,
with `gpu:h200_3g.71gb:1`, one node, one task, four cores and 16 GB RAM.
Prior missing-engine/no-nodes blockers are resolved. Broader workflow debt below
is historical or separately outstanding. Evidence:
`.development-artifacts/nvidia-v10-alpine-submit-20261209/`.

**Submission interruption follow-up:** User job `b6b3f6e1c9c3` displayed the
generic interruption message. The durable Alpine operation log at
2026-12-09 16:14:50 America/Denver records the real prerequisite failure:
`install/physics-corrections = v3` exited 1 before sbatch. The installer writes
v3, so the remote marker check and installer agree; the remote installation
requires updating, not a fabricated marker or weakened check.

Fixed the save-before-worker-registration window, canonicalized workspace keys,
and made orphan detection reload the manifest under the registration lock before
writing. Stale polls now preserve newer receipts and specific worker errors.
Remote engine checks run before uploading inputs. The physics error identifies
the cluster and required v3 update without directing users to a local-only panel.
Added deterministic window, stale receipt/error, workspace alias, and early
engine-failure tests. Ruff/diff checks pass; focused tests again timed out on the
HC3 validation lock. No live job/source modified, resubmission or engine build
performed. The engine update remains necessary before this job can submit.

**Implementation added; behavioral verification pending:** Create job now sends
`autostart:false` for every UI target; API default also prepares only, preserving
explicit automation opt-in. Remote primary controls say Submit to RunPod/Alpine/
Delta. Truthy failed preparation responses are rejected in the panel and wizard;
errors remain visible and retry is enabled. Production creation no longer checks
execution concurrency or stops live display; remote submission avoids local GPU
concurrency prompts.

RunPod catalog retains per-datacenter stock, scoped to the selected volume and
container CUDA versions. Submission rechecks the saved volume/GPU and price.
Capacity remains distinct from GPU compatibility; unavailable hardware can be
saved for later, but cannot be rented without current capacity. Pre-allocation
failures return to queued with an actionable error; legacy no-host failures are
editable without rewriting existing jobs. Allocation/uncertain-submission/stage
receipts keep executed inputs frozen. RunPod Stop now cancels its remote task.
Explicit availability Recheck bypasses the stock cache. Cluster polling only
recovers interrupted submissions carrying the submission marker; it no longer
mistakes in-progress job creation for an orphaned remote submission. Uncertain
provider outcomes block a duplicate Submit and display that uncertainty.

Focused Ruff and JavaScript syntax/diff checks passed. Focused Vitest remained
blocked by HC3's shared validation lock and was cancelled before execution;
backend behavioral and browser/smoke verification remain pending. Added focused
workflow, provider-catalog, failed-preparation retry, remote allocation lifecycle,
and create-then-submit browser regressions. `main.js` task LOC delta: 0. No
existing design/job records changed and no provider resources rented.

Read-only audit of Nvidia V10 job `fa86ee2221b1`: package prepared with 22,058
nucleotides / 329 strands; all three stages pending, no pod receipt. Recorded error:
`RunPod execution failed: RunPod has no host available for the requested specifications`.
Requested RTX 4090, volume `77pnhye88p`, quoted $0.89/hour, $15 cap. Saved V10 and
job `design.json` are identical parsed objects (60 feature entries, final feature
index 59: Assign staple sequences). Six current V10 documents report complete
scaffold and staple sequences via GET /design/readiness. This supersedes the
December 8 undefined-base observation for current sessions; it does not establish
physical convergence or explain the historical source changes.

Confirmed process defects:
- `oxdna_planning.runpod_preview` uses global Secure Cloud stock; the selected
  volume is looked up separately. Allocation pins that volume. An in-stock badge
  therefore does not establish capacity for the requested GPU/volume combination.
  Picker eligibility and readiness also do not require the selected row's
  `available` value; capacity is not architecture incompatibility.
- `_launchRelax` autostarts remote jobs on Create job, whereas local jobs wait
  for Run. It reports submitted as soon as asynchronous RunPod allocation starts.
- `_runpod` marks every exception failed, including pre-allocation capacity
  failure. Both UI/backend settings editability require queued status, locking
  GPU/volume edits before any stage has run. Resume dispatches back to RunPod
  correctly, but repeats the recorded allocation. Copy is the current edit route.
- Preparation exceptions return a failed job record with HTTP success. The panel
  treats any job_id as success and the wizard closes on a truthy result, so even
  preparation failure can be announced as ready/submitted. This is a separate
  confirmed code path, not the cause recorded for this Nvidia attempt.
- Wizard validation checks protocol fields, not undefined-base/complementarity
  prerequisites; those are checked only during POST /oxdna/jobs. No early exact
  source/readiness summary guides correction before submission.

Prioritize recoverable allocation state + editable hardware before execution,
truthful creation/preparation/submission outcomes, and source/sequence preflight.
Preserve supported GPU choices; do not convert transient capacity into an engine
ban or geometry findings into job admission gates. No source designs, job records,
provider resources or simulation runs changed in this audit. Focused frontend
suite was blocked waiting for the unrelated HC3 validation lock; browser and
live allocation behavior not exercised.

### ISSUE-348 generality evidence — December 9, 2026

Fourteen final cold starts across seven existing designs passed the five-second
display/selection target (16–202 helices, about 14k–30k domain bases, up to 436
feature entries). Extension slabs complete silently from the unchanged native
provider; source and history preserved. Local RTX 3080 Ti evidence, not an
arbitrary-hardware guarantee. See `docs/performance/part_open.md`.

## ISSUE-348 — [x] Nvidia v10 cold opening blocks on native reconstruction (2026-12-09)

Original real browser load: 66.40 s, including 64.93 s in geometry. Opening now
uses the existing base-level display and lossless binary transport while native
seam rebuilding/checking continues silently. Three final fresh starts: 2.92–2.99 s
visible-ready, 3.43–3.48 s through actual selection. Eventual native pose equality,
unchanged input/history, visual negative controls and focused regressions checked.
This does not claim atomistic validation completes in five seconds. See
[measurements and retained failures](docs/performance/part_open.md).

## ISSUE-337 — [x] Dimensions could remain parked when the right sidebar was full (2026-12-06)

D opened the Dimensions card's body but the sidebar manager could reject a new
Properties column for lack of space, leaving the card in hidden parking. The new
dimension-selection workflow exposed this. Dimensions now explicitly requests
`replaceIfFull` when revealing Properties; the stack reuses its nearest existing
right column without changing ordinary tab-opening behavior. Selection does not
create assembly endpoint gizmos. Focused sidebar tests and real viewport clicks
verify reveal from collapsed/hidden state alongside linked highlights and sizing.


## ISSUE-336 — [x] Dimension guides drift during middle-button panning (2026-12-06)

Viewport clamps pinned labels/rails while the model moved. Near-plane guide
vertices also updated in an object callback after Three.js geometry upload,
amplifying any frame delay into visible relative motion. Layout now translates
with projected anchors without clamps; leaders retain their true world positions
and rails use model depth. A shared scene-before-render hook updates geometry
before upload, using the actual render camera. Strand motion retains its existing
hook behavior and cleanup. Regression coverage checks pan translation, subscriber
lifecycle, and real middle-button dragging through five intermediate poses.


## ISSUE-335 — [x] Saved dimensions were absent from authoring history (2026-12-06)

Dimensions are authoring state in both document contracts, but the PATCH route
previously updated display metadata without a recorded command. Adding a
measurement therefore made independent replay disagree with saved state.
The shared measurement route now records versioned per-record upserts/deletes,
preserves geometry, supports undo/redo and ignores identical retries. Part and
assembly replay use the actual command inputs; clients retain the returned log.
D records its nearest/farthest pair in one operation. Seven persistence tests
include save/reopen and snapshot-free proof; the two browser regressions pass,
including assembly independent replay. No molecular files were changed.


## December 6, 2026 — Collapsible assembly part entries and independent appearance

Part entries now collapse to a single name/action line with consistent typography,
bordered SVG buttons and per-instance expansion preferences. Expanded controls
expose independent representation and coloring alongside connectors. The full
nine native representations include both surface modes; the three simulation
input representations are visibly restricted to the part editor, as before.
Color preferences travel through compact/native persistence and history display
overlays without becoming molecular authoring commands. Opening an assembly now
retains saved representations. Shared rendering partitions incompatible display
buffers and preserves instance lookup when a copy leaves/rejoins its source group.
Color changes preserve connector expansion, mate drafts and selected-part context.
The row/display UI is extracted from assembly_panel.js; main.js LOC delta: 0.

Validation: 83 focused frontend tests, 13 native history-verification tests, the
saved/reopened display-preference proof/seek test, and the isolated browser
export/reimport and single-copy scene-lookup exercise passed. The smoke
run passed 28 checks before its unchanged six-minute cap; its one unrun check
passed separately. Scratch roots were removed; lint retains the five unrelated
existing findings. The pre-existing
`test_editing_instance_history_command_replays_later_assembly_operations` fails
because assembly_input_schema rejects editing assembly-instance-history-change
inputs (followed by a double-release in its synchronous test fixture).

## December 6, 2026 — Reuse smooth EM geometry for palette edits — FIXED

The tiled assembly display was clearing and fetching every tile even when only
the color transfer changed. Smooth glow now retains scalar cells, mesh identity,
GPU attributes and materials, updating only the 256-entry palette texture and
color-bound uniforms. The existing palette-version cache key requests a fresh
GPU integration. Palette/bound edits during loading use the same pending load
and its final mesh receives the latest settings. Visibility-cutoff and
scene-illumination changes retain the full preparation path.

Validation: 18 focused display, volume and legend tests passed. The assembly
browser workflow verified retained mesh identity, no tile requests on palette
change, and a subsequent GPU integration. Both console-error and teardown smoke
gates passed; both owned browser roots were verified removed. main.js task LOC
delta: 0.

## December 6, 2026 — EM legend commits bounds on drag release — FIXED

The EM legend previously published color settings on every pointer movement,
rebuilding the smooth field repeatedly. It now previews handles, readouts and
the ramp locally and commits the field color bounds once on pointer release.
Pointer cancellation, focus loss and disposal discard unfinished drags.
Numeric bounds still commit on change; palette choices commit on click.
The shared scale retains live recoloring by default for other visualizations.

Validation: 23 focused frontend tests passed, including both bounds and canceled
drags. The real assembly browser workflow passed with smooth-field dragging and
palette selection. Console-error and teardown smoke gates passed; both isolated
browser roots were verified removed. No molecular documents changed; main.js
task LOC delta: 0.

## December 5, 2026 — Fine assembly smooth-glow calculation speed — FIXED

The ten-mer optical snapshot benchmark improved from 646.4 s to 91.6 s for Fine
field-adaptive sampling plus smooth connectivity (162 tiles, ~5.66 million
samples, bare 30 nm spheres at 520 nm). Baseline profiling was enabled; browser,
transfer and archive costs are excluded. No molecular document or optical model
was changed, and the ≤1 nm base-spacing floor remains. Native angular/prefactor
reuse, bounded completion-based tile scheduling, and pinned MeshPy/TetGen
connectivity remove the main costs. Mesh acceptance requires exact original
vertices, complete node coverage and hull volume; Qhull remains the fallback.
Smooth connectivity is retained per tile, exact cutoff culling reduces response
work, and glow skips unused point-cloud buffers. All subprocesses are retired on
Cancel; final archive ordinals remain stable despite completion order.

All 72 focused tests, both assembly browser flows, and both smoke gates passed.
The dense Fine headless browser flow required an extended interaction allowance;
its software-GL display/interaction time is not part of the 7.1× numerical claim.
Independent field error was ≤4.1e-14 across qualified orders/polarizations. See
`docs/em_analysis.md` and the compact local benchmark evidence for scope/settings.

## December 5, 2026 — Assembly EM maps exceed the global sample budget — FIXED

Snapshot maps now use cancellable disk-backed jobs and bounded spatial tiles.
Fine retains ≤1 nm base spacing across the full assembly rather than spending a
fixed global sample allowance. The particles remain in one coupled full-wave
solution; larger interaction matrices are constructed/read in blocks with an
independently checked linear residual and the existing 1% field-probe check.
The sidebar shows real stage/sample/tile progress beneath Clear field and Cancel;
verbose results are inside a collapsed Details disclosure. Download preserves
lossless float64 tile data. Smooth rendering shares boundary samples and a single
combined display volume. Source molecular documents are untouched.

Validation covers >10 million Fine-grid evaluations with an analytic field oracle,
a real 100-particle/4.2 µm coupled Preview map, native bare/coated solver parity,
real job cancellation/download/cleanup, and the reopened 20-particle assembly in
uniform and Fine adaptive browser workflows. The 100-particle Fine full-wave map
was not run as a production simulation. Display memory still scales with visible
samples/cells; the job has finite particle, tile and scratch-space limits.


## December 5, 2026 — Sparse EM sampling on repeated assemblies — FIXED

The old quality setting spread one fixed cubic sample count over the entire
assembly; its adaptive octree also inherited the aspect ratio of that global box.
Quality now guarantees maximum base spacing of 4/2/1 nm for Preview/Standard/Fine.
Adaptive seeds tile physical space, surface budgets scale with particle count,
and equal-priority surface work is balanced across particles. Field hotspots use
local particle-region thresholds and balanced refinement candidates. Oversized
density requests fail explicitly instead of silently coarsening the field.

## December 5, 2026 — Source-part nanoparticles missing in assemblies — FIXED

The saved `NP_poly_test_10mer` session retained a gold nanoparticle and its
conjugation in the pinned `NP_poly_test.nadoc` revision, but neither assembly
renderer created the particle display tree. Both paths now render inherited
particles with the occurrence transform, visibility and representation lifecycle.
Source-local particle bounds also contribute to selection/camera framing. Source
and assembly documents are not rewritten by this display correction.

## ISSUE-333 — [ ] Honeycomb End to side misses neighboring retained helices when capping non-corner stems (2026-12-05)

The subsequent [length control](docs/performance/join_honeycomb_length.md)
removes all 14 original material rejections with a 222 bp Crossbar and 127 bp
Stem. Thirteen now Apply/replay; 120°/former bp80→143/depth0.5 exposes another
non-corner clearance failure. All local intersections are inside the longer
beams, but nine offsets retain at least two clashes on the same non-corner
helices. Best candidate has zero piercings; rejection takes 72.23 s. Depth2
passes. No new atom-pair inspection or production fix in this follow-up.

Subsequent native summary-figure inspection reproduced the padded benchmark
verdict and independently replayed its offset-zero candidate. The contacts are
Stem Helix26 bp110 OP1 ↔ Crossbar Helix1 bp143 O5′ (0.0702 nm) and Stem Helix26
bp110 O5′ ↔ Crossbar Helix1 bp143 OP1 (0.0762 nm), using actual viewer labels.
[Native model and contact figure](docs/performance/figures/join_honeycomb_rejections.png).

The native 4×4 HC screen at 120°/bp32/depth0.5 exhausts nine short-offset
trials in 40.42 s. All retain two 0.0719 nm phosphate clashes between Stem
cells (10,0)/(10,2), bp47 OP2, and Crossbar cells (0,1)/(0,3), bp32 OP1.
These helices lie outside all four corner pairs. Short connectors target deeper
Crossbar cells (1,0)/(1,2); their selected target planes do not account for the
shallower retained neighbors. Changing connector offsets leaves the clashing
atoms unchanged. The best rejected candidate has zero ring piercings; Apply
correctly remains blocked. Depth2 at the same angle/station passes. No placement
or threshold changes made. Native reproducer, atom inspection and scope:
[honeycomb panel](docs/performance/join_honeycomb_panel.md).

## ISSUE-334 — [ ] Join non-corner fitting/search depends on global scene orientation (2026-12-05)

The native HC 90°/bp48/depth0.5 case accepts short offset +2 after five trials;
rotating both source clusters together by 30° accepts −3 after six. Canonical
template IDs, cut offsets and insert counts are identical. Both final results
pass Join gates and independent replay, but rejected-trial clash/piercing counts
differ. A changed initial stem pose that Join subsequently replaces also changes
intermediate checks. Investigate fitter initialization/local-frame covariance;
do not relax detector gates to hide this. No production fix attempted. Evidence
and exact controls: [honeycomb panel](docs/performance/join_honeycomb_panel.md).

## December 5, 2026 — Generated NP handle loses blank overhang target — FIXED

`NP_poly_test.nadoc` had an unsequenced 10 nt OH1 and an unbound 16 nt NP-1:S1.
Conjugate Manager's Generate action cleared the selected overhang and retained
its standalone length default, so Apply created a corona without attachment.
Generation now uses the selected target's domain length and retains an empty
sequence target. Apply records its complementary sequence, then creates and
attaches the handle using native commands. Errors keep the manager open.
The source file was inspected read-only and remains unchanged.

## December 5, 2026 — Deferred standalone part updates and close-tab application — FIXED

Standalone autosave previously rebuilt its assembly on every save. Part tabs now
retain complete native drafts in IndexedDB, scoped to parent document, assembly
identity and occurrence. The canvas-top **Update all parts** control applies
pending drafts, while closing an editor applies its latest completed autosave.
Reloads do not count as closes. Native source replacement checks the original
source and assembly identity, records the update, and retains conflicting drafts.
Multiple updated occurrences refresh together; other editors cannot silently
replace a pending draft. See `docs/assembly_edit_context.md` for recovery scope.


## December 5, 2026 — Restore separate-tab part editing — FIXED

The assembly pencil again opens **Edit in separate tab**. The right-click menu
keeps **Edit in assembly context** and places **Edit in separate tab** immediately
below it; part-list rows now expose that same menu. Standalone boot uses an
isolated document, preserves native source history, and retains the existing
selected-occurrence save-back behavior. Browser checks cover both entry points,
part geometry, history, saving, parent assembly continuity and context mode.


## December 5, 2026 — BigO context Save & Return — revised target met

The revised ten-second target is met for the benchmarked 30-mer strand-name edit:
**7.39 s** from Save & Return through rendered assembly readiness (save request
4.22 s), versus the pre-optimization run stopped after more than four minutes.
Unchanged return: 4.67 s; unchanged after the edit: 4.48 s. Native batch source
replacement preserves all prior history and one undo boundary. Compact return
transport and revision-checked geometry reuse remove redundant work. The 137 MB
input has 134 MB of feature JSON, so these input sizes do not isolate instance
count. These are individual cylinder-display trials, not a guarantee for every
geometry edit or machine. See `docs/assembly_edit_context.md` for evidence and
scope. ISSUE-23's deferred named-state/playback work remains open.


**December 5, 2026 — full-ledger audit complete.** All 375 numbered dossiers
(including the original ten), 48 other second-level sections and 17 third-level
sections have been reviewed. Numeric IDs repeat: use title/date. Audit notes
supersede stale status/queue prose while preserving the original evidence.
Completion means each item is resolved within its stated scope, updated, or
categorized for review; it does **not** mean all defects are fixed or the full
suite is green. New checks, source inspection and historical receipts are labeled
separately. Detailed validation and nested coverage are in `issues_fix_log.md`.

**Review queue — representative outstanding work; each dossier retains its full scope:**

| Category | Entries / remaining decision | Next action |
|---|---|---|
| Actionable software | Partial SQLite ISSUE-311 | Use each recorded repro/ownership boundary; retain failure evidence before a bounded correction. Close Session ISSUE-105 and ordinary video callback ISSUE-285 are resolved with browser acceptance. |
| Follow-up after stage 1 | ISSUE-23 assembly configuration playback | Edit in assembly context implemented; named part states and internal-state playback remain open. Completed whole-instance playback fixes retained. |
| Reproduction / app acceptance | ISSUE-22 roll-return; MV-59 native Live stalls; cadnano MV-55/56; remaining VR physical checks | Run the exact requested workflow on the current build; unit success alone does not close user acceptance. |
| Performance | ISSUE-80 assembly cold load/Full; video preparation ISSUE-297; native preview 200 ms target; EM field-free parity | Measure representative workloads and quality, including cold cost, against unchanged targets. |
| Molecular / scientific review | ISSUE-163 polymer simulation semantics; ISSUE-164 long extensions; mrDNA zero-step; Corner reference/clash and rod overlap failures | Preserve deferred scope and constants; review concrete native evidence before changing or promoting geometry. |
| Explicit user deferral / publication | ISSUE-304 local Join example; unreplayed loadout/provenance issues | Respect the recorded deferral and guard refusal; no replacement receipt, flattened part or invented history. |
| Partial capability | WebM partial endpoints ISSUE-279; D014 raster routing ISSUE-265; unsupported legacy history ISSUE-82; non-native EM reflections | Implement and qualify the missing capability separately from the already-fixed subset. |
| Missing evidence / infrastructure | Historical absent captures; Windows/WSL upload intermittency; VR transport timeouts; smoke setup failures | Retrieve receipts or reproduce with ownership/timing diagnostics; do not relabel historical claims as current verification. |

The audit changed optional-mount handling, SQLite failure cleanup, and isolation
of the VR build/tour test subprocess mocks. The follow-up fixed ordinary MP4/WebM
export and verified both downloads in the running app. No production
simulation, paid cloud job, molecular structure publication or geometry-policy
change was performed.


## Save & Return blocked by Library progress — December 5 (FIXED)

A 2m07s Working popup identified GET /library/files. Library metadata/disk scans
now remain local background progress; a held-request browser regression proves
Save & Return can finish before the scan responds. Shared-source updates avoid
repeated response encoding and nested transaction copies while preserving recorded
commands, atomic rollback and one undo boundary. Bounded return timings: 0.35 s
for resized geometry and 1.46 s for an edited four-instance source; see fix log.

## Existing instance-history input-edit regression — December 5 (OPEN)

`test_editing_instance_history_command_replays_later_assembly_operations` fails
because `assembly_input_schema.command_schema` rejects the part-owned
`assembly-instance-history-change` operation; the synchronous evaluation-job test
adapter then releases its work slot twice. Reproduced with the pre-optimization
recorded-command implementation as well as the current code. Nine sibling tests
passed. Reconcile that test's editor contract and failure cleanup separately;
this does not invalidate the independently passing context-save/replay tests.

## Expired assembly-context startup URL — December 5 (FIXED; validation in fix log)

A browser-restored `edit-context=1` URL repeatedly opened the expired-session
recovery panel after the server lost its in-memory session. Startup now replaces
that URL with the original document's normal Welcome entry, retaining an optional
Open draft action. No draft is discarded or published. Explicit draft recovery
still opens the recovery card; non-expiration failures remain visible.

## Assembly-context Full-detail latency — December 5 follow-up to ISSUE-80 (OPEN)

The in-place context handoff meets the two-second entry target on the tested
rotated small part and four cylinder instances of a 20-helix × 210-bp source
(0.52–0.84 s). A Full-detail variant submitted 6.7 million triangles/frame in
headless software rendering and took 16.1 s through the banner observation;
profiling attributed most delay before the backend response was consumed.
This is retained performance evidence, not a universal speed acceptance.
Production Full-detail GPU timing and rendering/response contention remain to
qualify. Context entry itself no longer navigates, resets or rebuilds the assembly.
See `docs/assembly_edit_context.md` and the dated fix-log entry.

## ISSUE-304 — Local Join example withheld; upstream rewrite owns replacement (2026-12-05, DEFERRED)

**Goal audit 2026-12-05 — USER-DEFERRED / PUBLICATION BLOCKED.** The retained
beveled-example-audit.log still contains the exact design/report hash mismatch. The upstream
rewrite is already integrated, but that does not validate this local example. Preserve the
explicit instruction not to repair/publish it. Review action: decide whether the obsolete
example should remain deferred or be retired; any replacement must use the upstream
authoring path and a matching guarded review receipt.

Before publishing the untracked `Shared Designs/Join Examples/Beveled end-to-end.nadoc`,
the mandatory agent structure guard rejected its supplied bond-review receipt:
`DESIGN_BOND_REVIEW_REQUIRED: Review design_sha256 does not match the current design/report`.
No publication, geometry changes, replacement receipt or history bypass performed.
Example and review artifacts remain local for Corner development on the other
computer. Fetch/pull on December 5 found origin/master already at 8c7db0b8; the
then-current Corner commits were already integrated. A later fetch received
`f3b52945` and `92f84138`; their Join rewrite is now integrated unchanged. Evidence:
`.development-artifacts/remaining-session-work-20261205/beveled-example-audit.log`.
User clarification: Join is being completely rewritten on the other computer;
that implementation will supersede this machine's Join work. Do not repair or
publish this local example as part of the remaining-session cleanup.

## ISSUE-303 — [x] Welcome activity lost Delta identity (2026-12-04)

**Goal audit 2026-12-05 — CLOSED / CURRENT SOFTWARE CHECK.** backend/api/routes_jobs.py
resolves top-level and nested remote.settings.cluster_name and emits it in activity rows;
job_activity.js selects the Delta label from either saved form. The current
job_activity.test.js Delta badge/tooltip regression passed in the 61-test file (combined
focused run: 209 passed, 6.31 s). The native skip-acceleration statement below is retained
historical evidence, not a newly observed scheduler/job state.

The activity summary omitted cluster_name, resolved GPUs only against Alpine, and
hardcoded oxDNA as local. Preserve top-level/nested saved cluster identity and
actual execution target; display Delta GPU/scheduler badges for part and assembly
rows. Regression coverage includes API, rendering and completion clearing.
Read-only native evidence also confirms skip acceleration on Delta Slurm 25000605:
four plateau bridges bypassed 13 relaxation chunks; completed 0:0 in 34m14s.

## ISSUE-302 — [x] Delta parity and destination progress (2026-12-04)

**Goal audit 2026-12-05 — CLOSED SOFTWARE SCOPE / NATIVE QUALIFICATION REVIEW.**
docs/delta_integration.md explicitly distinguishes intercepted part/assembly launch tests
from compute-node execution. It still records unqualified SNUPI/mrDNA remote Python/ARBD
environments and an oxDNA installation build pending at the time of that report. Those are
unresolved qualification items, not evidence of current live job state. Keep the software
closure scoped to destination persistence and shared lifecycle; review installed
environments and native engine results before claiming full execution parity. No remote job
was started or polled in this audit.

Extend shared cluster execution to oxDNA, SNUPI and mrDNA, including assemblies.
Persist the actual destination through submission, reconciliation and results;
show Delta in progress and card details. Native NAMD is verified; other engines
have UI/API and lifecycle coverage with native qualification explicitly pending.
See `docs/delta_integration.md`.

## ISSUE-301 — [x] Delta wizard selection did not select a remote execution target (2026-12-04)

**Goal audit 2026-12-05 — CLOSED SOFTWARE SCOPE / HISTORICAL NAMD ACCEPTANCE.**
docs/delta_integration.md records native NAMD launch, cancellation, frame retrieval and
verified downloads with disposable-job cleanup. It separately excludes custom-build
acceptance and native qualification of the other engines. Current activity code retains the
Delta identity. Retain this closure for selecting the runnable target; use the December 4
ISSUE-302 entry for remaining engine qualification, and do not treat the recorded Slurm
state as current.

Delta discovery previously left the wizard's runnable target local. Carry the saved
Delta cluster/account/partition through the shared Slurm lifecycle, isolate sessions,
and synchronize the Clusters card. Also fix orphan preparation progress, show GPU
time limits, and include minimization in Display MD Refresh. Live Delta NAMD,
cancellation, frame retrieval and verified downloads demonstrated; see
`docs/delta_integration.md` for evidence and remaining live qualification scope.


## ISSUE-300 — [x] oxDNA launch tests waited a fixed microtask count (2026-12-05)

**Goal audit 2026-12-05 — CLOSED / CURRENT REGRESSION PASS.** oxdna_jobs_panel.test.js now
waits for the named startOxdnaJob call and final enabled control, and releases the slow-
start deferred request in finally. All 148 panel tests passed in the current guarded focused
run (209 total with job_activity.test.js, 6.31 s). This verifies test synchronization and
isolation; no simulation was launched or production launch contract changed.

Reproduced five failures / 143 passes before the fix. The launch contract saves
settings before calling start; fixed microtask flushes asserted too early. The
slow-start test then failed before releasing its deferred request, contaminating
the following resume assertion. Tests now wait for the named start request and
final enabled control, and release the deferred request in finally. All 148 panel
tests pass. No production launch behavior or simulation settings changed.


## ISSUE-299 — Sweep edit leaves scaffold sequence target stale (2026-12-04, FIXED)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / RETAIN RECORDED ACCEPTANCE.**
backend/api/part_sequence_edit_binding.py binds a missing explicit sequence selector only
when independently observed directed-helix footprint ownership has a unique matching and
touching scaffold. Split/ambiguous ownership leaves the selector unchanged for normal
refusal. Current source agrees with the recorded replay/Undo and isolated new-loadout
browser acceptance below. No molecular regression or app rerun was performed in this audit;
review a new reproducer against these ownership conditions rather than silently migrating
saved files.

G-clef loadout editing fails at F5 Assign scaffold sequence after changing a
Sweep point: native scaffold routing changes its nick-derived strand identity,
but the downstream explicit sequence selector retains the old ID. Reproduced
with native Sweep → Auto Scaffold → Full Sequence. Edit-time binding now uses
independently replayed source selections and unique directed-helix ownership;
it persists the new selector in the rebuilt feature. Missing or ambiguous
ownership still refuses atomically. Source files/loadouts are not migrated.
Focused coverage includes independent replay and undo/redo, split ownership
refusal, and new-loadout UI Apply/save/reopen.
Validation: two focused regression tests, eight recipe-edit tests, and the
isolated new-loadout browser test pass; scratch cleanup verified.

## ISSUE-302 — Free Corner-style Join is confused with opposed-cluster Corner (2026-12-02, OPEN, experimental)

**Goal audit 2026-12-05 — PARTIALLY RESOLVED / MOLECULAR QUALIFICATION.** Current
backend/api/part_join_command.py and backend/core/corner_seam_placement.py both exclude
mode=free from legacy Corner dispatch. The schema-only
test_cluster_join_t.py::test_free_corner_replay_is_not_legacy_refinement passes (1 test,
4.29 s). The December 4 follow-up is correct and supersedes the original classifier
diagnosis below. Keep the issue open only for saved free-operation replay/provider and
molecular qualification; the distinct corner_t workflow cannot certify it. Next: qualify the
exact free-mode command through saved replay and existing placement checks; any placement
change needs demonstrated authorization.

A `FreeClusterJoinRequest(method='corner', mode='free')` also contains
`fixed_cluster_id`. `part_join_command.is_cluster_corner` therefore returns true
and selects the older `propose_corner_join` replay path instead of the recorded
free-pose builder. `corner_seam_placement.corner_insert_links` uses the same
insufficient method/field discriminator and can assign the older Corner fitting
provider to the new free-style operation. Imported point-picked Join passes;
that does not qualify free-movement replay or molecular placement. Preserve the
separation described in `docs/cluster_join.md`; correcting provider admission
needs focused replay and geometry validation. No geometry change made here.
Schema-only reproduction (no design generated):
`.development-artifacts/git-corner-join-integration-20261202/free-join-classifier.json`.

## ISSUE-301 — [x] Beveled Join browser test selects two Method controls (2026-12-02)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED TEST SELECTOR.**
frontend/e2e/cluster_join_bevel.spec.js scopes the exact Method label to the Joining method
group, matching the recorded cause and correction. Retain its existing isolated
preview/Apply acceptance; no browser or geometry replay was rerun here. This duplicate
numeric ID is distinct from the December 4 Delta wizard issue.

The imported browser test used an unscoped exact `Method` label, matching both
the existing workflow selector and new seam-method selector. Scope it to the
`Joining method` group. Isolated Corner-style preview/Apply now passes; preview
visually checked, test designs/revision stores/screenshots/credentials cleaned.

## ISSUE-298 — Stale NP application and distal-review test expectations (2026-12-02, FIXED)

**Goal audit 2026-12-05 — CLOSED TEST-ORACLE SCOPE / SCIENTIFIC REVIEW SEPARATE.** Current
test_part_np_application_commands.py passes fit=False for the historical topology-only
oracle. test_nanoparticle_distal_review.py now checks the production distal bound,
nonnegative core/duplex clearance, unchanged roots and saved-command replay. This matches
the recorded 47+4 test correction, not a new production placement fix. No tests or
structures were regenerated here; retain the explicit mobile-gold origami-health
qualification requirement.

After integrating the outstanding nanoparticle application/distal work, five
`tests/test_part_np_application_commands.py` cases and
`test_nanoparticle_distal_review.py::test_review_search_preserves_roots_and_replays_saved_commands`
fail. The replayed design differs from the existing native helper result in
nanoparticle, helix and duplex records (explicit 5p end-to-root and 3p
root-to-root application, apply-pending lifecycle, conflict-selector switch and
unequal-length handles). Present before the master merge, so not a merge artifact.
The initial diagnosis incorrectly assumed a production molecular-placement fix
was necessary. The five application tests supply historical commands without
`placement_engine`, but their oracle called the route helper with its new default
distal fit enabled. Compare with `fit=False` to retain the documented historical
topology-only contract; full authored-state equality now passes.

The review fixture now uses the previously approved production distal fitter,
so it already reaches full extension without the formerly expected collision.
Its test now checks the bound before/after the recorded review rotation, clearances,
unchanged root lengths, source immutability and independent saved-process replay.
No production placement, engine fingerprint, tolerance or golden changed.
Focused validation: 47 application tests and four distal-review tests pass.
The initial failures were present before the master merge; the user had accepted
pushing them with this issue tracked. Scientific mobile-gold qualification is a
separate concern; these test corrections do not clear its origami health gate.

## ISSUE-278 — [x] Cloud video scene differs between benchmark worker startups (2026-11-30)

**Audit 2026-12-05 — DUPLICATE — resolved under ISSUE-284.** This is the same 241-versus-7
mesh incident as ISSUE-284, Cloud video benchmark scene reproducibility (November 30), whose
December 1 root-cause follow-up supersedes the unresolved text below. `design_renderer.js`
retains requested axis visibility and reapplies it after controller rebuilds; its focused
regression passes. Existing isolated-worker evidence records seven meshes and matching
frames. Historical mismatched GPU rankings remain invalid; this is one duplicate closure,
not another independently fixed defect. Historical intake below is retained; superseded
status statements do not override this audit.

- **Observed:** identical frozen Plasmonic animation input produced 241 native
  meshes on the first thread-profile worker and 7 on all five restarts. Decoded
  videos visibly differ in DNA representation. Cameras/resolution/sample budget
  agree. This is a rendering/export reproducibility defect, not molecular authoring.
- **Evidence:** `.development-artifacts/video-runpod-profile/profile-results.tar.gz`,
  `frame-stages.json`, `image-comparison.json`; full native/frame logs retained.
  The transfer experiment also varies by startup; do not assume only cold boots.
- **Status:** unresolved. Startup/document/representation settling is a candidate,
  not a proven cause. No arbitrary delay or geometry alteration added as a fix.
- **Containment:** exclude differing mesh-count runs from matched throughput claims;
  do not use these campaigns to recalibrate GPU rankings. Resolve with explicit
  document/representation completion and a scene-content fingerprint before further
  cross-GPU ranking or compression speedup claims. Retain matched frame images.

## ISSUE-294 — Routed Bend previews reject empty loops and lose rename history (2026-11-30, FIXED)

**Goal audit 2026-12-05 — CLOSED SOFTWARE SCOPE / EVIDENCE RETRIEVAL.**
part_dna_comparison_model.js accepts only an empty optional loops inventory; the
corresponding deformation_preview_display suite passed 65 tests. part_capture_inputs.py
explicitly charges and isolates document_history, matching the rename-proof correction.
Populated unpaired loops still require their own complete projection and are not cleared by
this closure. The cited .development-artifacts path is absent from this checkout; historical
app/native claims were not independently re-inspected.

The full circular rim's Bend editor closed with “incomplete or unsupported display
fields”: native strand DTOs now include `loops: []`, while the closed JavaScript
schema rejected that field. Admit the empty inventory, retain compatibility with
older packets, and explicitly refuse populated unpaired loops until their complete
projection is supported. No geometry or routing formulas changed.

A second live Apply attempt returned `recipe_not_reproducible` / metadata mismatch.
Bounded capture excluded document_history, losing the recorded document rename.
Capture/admission now charge and isolate that journal as a proof input while still
excluding recovery snapshots. Rename authority is replayed, not inferred or waived.
Regressions cover rename/edit source isolation, budgets, actual Python→JavaScript
count-one circle creation/edit/display, and unsupported-loop refusal. Evidence:
`.development-artifacts/polymer-bend-20261130/`.


## ISSUE-293 — Smoke run has four failures outside the Corner Join flow (2026-11-29, OPEN)

**Goal audit 2026-12-05 — MULTIPLE SMOKE FAILURES / SEPARATE REPRODUCERS.** Treat this as an
observation bundle: title/startup, New Part request, assembly setup and Close Session
visibility have different triggers. Current smoke.spec.js waits for actual creation requests
and sequenceActivity.pending==0 before its held geometry read, while assembly setup still
scans candidate raycasts. Next: reproduce each named check in isolated storage with proven
cleanup, then link results to ISSUE-180 and ISSUE-268 as applicable. A passing Corner Join
flow does not clear these four failures; no smoke rerun here.

Required `just smoke` during Corner Join integration: 23 passed, 2 skipped, four
failures. Initial page title, Honeycomb creation and assembly-exit setup timed out;
Close Session expected a visible operation-progress indicator but it stayed hidden.
These failures are not yet root-caused or established as regressions. The dedicated
Corner Join browser flow passes dropdown → preview → apply → undo/redo → save →
Library reopen with zero console errors. No smoke assertions or timeouts changed.
Test parts, temporary project stores, and Playwright output were cleaned up.
Details: `.development-artifacts/t-joint-corner-method-20261129/implementation-validation.json`.


## ISSUE-292 — Existing Corner atom goldens differ from the current fitter (2026-11-29, OPEN)

**Goal audit 2026-12-05 — EVIDENCE RECOVERY / SCIENTIFIC BASELINE REVIEW.** The current
test_corner_seam_placement.py retains exact atom metadata/connectivity and 1e-8 coordinate
comparison against approved fixtures. The cited prechange-golden-check.json is absent from
this checkout; its historical numerical deltas have not been independently revalidated here.
Next: recover the retained comparison or reproduce the existing native check, then establish
the authorized fitter/baseline lineage before any update. A mismatch must not be closed by
replacing goldens to match current output.

Four frozen Corner atom comparisons (hc2, sq2, six, square) differ by up to
0.42624, 0.10560, 0.40773 and 0.45339 nm respectively. The pre-change selector
loaded directly from Git produces exactly the same coordinate counts and maximum
deltas. Experimental Corner Join changes only selector eligibility, not fitting.
No goldens or molecular constants were changed. The new T-joint independently
matches its previously reviewed native result. Evidence:
`.development-artifacts/t-joint-corner-method-20261129/prechange-golden-check.json`.

## ISSUE-291 — Generated fine routing discards a command's proof version (2026-11-29, FIXED)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED VERSION PRESERVATION.**
generated_commands.fine_routing currently constructs params as {"_proof_version": 1,
**params}, preserving an explicitly supplied version and defaulting only absent versions.
That is the exact reported defect. Retain the recorded independent 170-command fixture
replay as historical acceptance; no fixture was rebuilt or republished in this audit.

Reconstructing the routed T socket failed at the user's positional v2 end resize:
`fine_routing` overwrote its declared version with v1. Preserve an explicit native
version and default only unversioned inputs to v1. The portable 170-command Corner
Join fixture includes this resize and independently replays after composition.


## ISSUE-290 — Flexible mark replay changes connector orientation across processes (2026-11-29, FIXED)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / EVIDENCE RETRIEVAL.**
routes_flexible_segments.py records capture_flexible_choices; part_annotation_commands.py
applies the recorded choices. part_flexible_choices.py also preserves resolvable choices
during refresh. This matches the process-order defect, but no saved structure was reopened,
regenerated or independently audited here. Retrieve the recorded separate-process receipts
before relying on those particular rebuilt parts. The cited .development-artifacts path is
absent from this checkout; historical app/native claims were not independently re-inspected.

A freshly reopened shortened T-joint failed the mandatory process audit on
`flexible_connections` despite same-process replay passing. Mark/unmark commands
re-derived set-ordered components without recording native anchor/list choices;
load/import also discarded valid cached choices. The public route now captures
reference-only choices and replay applies the existing join choice resolver.
Load refresh retains resolvable saved choices while repairing stale legacy caches.
No topology or molecular geometry algorithm changed. Regression tests reverse
native traversal and cover mark, delete, clear and load refresh. Three rebuilt
T-joint parts pass separate-process publication audits with different hash seeds.
Evidence: `.development-artifacts/t-joint-balanced-20261129/`. Superseded screen
inputs remain local, excluded from the verified optimization comparison.


## ISSUE-289 — Publication detector proposes probability plots as routing (2026-11-29, OPEN)

**Goal audit 2026-12-05 — ACTIONABLE EVIDENCE CLASSIFICATION / RESEARCH.** Current
article_reconstruction.py is explicitly read-only screening and image_evaluation.py reports
vector-routing-evidence-v1; detection is not topology validation. Next: recover the exact
source-hashed probability-plot pages and add negative classification cases alongside real
routing positives, then assess DOI full-text acquisition separately. Preserve
can_reconstruct=false without reviewed strand/sequence evidence. No paper was retrieved or
detector candidate promoted in this audit.

Read-only DOI/PDF recovery audit for Chhabra2020: article-reconstruction/analyze
returns three tentative routing candidates on PDF pages50–52 (FiguresS5–S7).
These are angular probability plots, visually verified, with no staple lists;
can_reconstruct remains false. No structures generated. Evidence and source hash:
`.development-artifacts/published-mechanics-20261129/`. Candidate filtering needs
plot-aware rejection; DOI-only screening also lacks full-text retrieval for these
arXiv-accessible papers. Research task only; no product changes made.

## ISSUE-288 — Driven force arrows missing outside trajectory playback (2026-11-28, FIXED)

**Goal audit 2026-12-05 — CLOSED / CURRENT FOCUSED CHECK.** torque_setup_forces.js
explicitly derives direction previews from the first nonzero valid protocol command and
current backbone entries; empty/invalid inputs yield no vectors. torque_force_arrows.js
prioritizes recorded frame vectors. Their two suites passed 6 tests; this is display
behavior, not a native force or physical-motion certificate. The cited .development-
artifacts path is absent from this checkout; historical app/native claims were not
independently re-inspected.

Torque card publishes its displayed pose and axis visibility to the shared arrow
renderer. Without recorded frame forces, resolve explicit driven sites against
current backbone geometry and show radius-weighted tangent directions for the
active protocol's first nonzero command (rotation uses restoring-force sign).
Setup vectors are labeled direction previews, not native pN samples or predicted
motion. Zero/invalid/inactive protocols and empty driven sets draw no arrows.
Recorded trajectory vectors retain priority, including zero-force frames.
Axis, protocol, driven selection and geometry changes refresh the preview.
Validation:24 focused frontend tests; live168bp job before trajectory loading
shows12 cyan arrows and hides/restores them with the Torque card/axis. No page
errors, source unchanged, isolated session removed. Evidence:
`.development-artifacts/torque-setup-arrows-20261128/`. Initial browser check used
an immediate assertion before the asynchronous details toggle; corrected to wait
for the actual visibility change. Main.js delta0. No simulation changes.

## ISSUE-287 — Absolute job paths hide welcome-screen activity (2026-11-28, FIXED)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED PATH CONTRACT.** routes_jobs.py
normalizes resolved in-workspace paths relative to the resolved workspace, preserving the
symlink-aware contract described below. Current activity rendering tests passed (61 tests),
but that frontend result is not a rerun of the six backend path cases or the live welcome-
screen acceptance. Retain those recorded checks and their limited scope; do not infer
current simulation/job state from the old output progression.

Managed API-created jobs can store absolute source paths, including a symlinked
workspace's physical path. Welcome rows match relative paths, so the live336bp
oxDNA job was omitted from its row despite a correct running state. Normalize
in-workspace absolute sources in the shared activity endpoint; preserve external
paths and distinct folders. No manifests, simulation settings or processes changed.
Validation:6 focused backend tests cover collection, symlink/relative/external
paths and legacy assembly recovery. Live welcome check confirmed Local spinner,
three refresh responses and changing ETA; completed168bp and queued504bp remain
unmarked. Native output advanced into stage4. Screenshot/report and exact session
cleanup: `.development-artifacts/welcome-jobs-20261128/`. Main.js delta0.

## ISSUE-286 — Protocol annotations intercept trajectory thumb dragging (2026-11-28, FIXED)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / EVIDENCE RETRIEVAL.**
trajectory_temperature_marker.css makes the full-height track marker pointer-transparent and
places the interactive hover cap above it; tooltips are also pointer-transparent. The
current CSS matches the reported interception fix. Browser thumb dragging was not rerun;
retrieve or repeat the bounded tooltip-open gesture check if current app acceptance is
required. The cited .development-artifacts path is absent from this checkout; historical
app/native claims were not independently re-inspected.

Temperature/torque ticks owned an8px hit box across the range input. Their visual
track ticks now ignore pointer events; separate hover caps sit above the thumb
travel area. Keyboard focus and top-layer, pointer-transparent tooltips remain.
Shared marker rendering covers oxDNA/MD and animation range scrubbers.
Validation:75 focused frontend tests;2 Playwright cases drag the thumb while a
temperature/torque tooltip is open. Live completed168bp job: old-style negative
control intercepted the track; corrected control dragged frame20→47. Screenshots,
no-page-error assertion and exact disposable-session cleanup at
`.development-artifacts/scrubber-markers-20261128/`. No simulation settings changed.

## ISSUE-285 — Saved relaxation base anchors collapse across helices (2026-11-28, FIXED)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / EVIDENCE RETRIEVAL.** efield_math.js
normalizes saved snake_case descriptors, while anchor_glow.js resolves both field-name
forms. The current oxDNA anchor setup suite passed 44 tests. That result does not
independently reproduce the three real 252-anchor specimens; retrieve their read-only app
report for the full specimen-specific claim. The cited .development-artifacts path is absent
from this checkout; historical app/native claims were not independently re-inspected.

Relaxation manifests accept backend snake_case references. The anchor card keyed
these with undefined helixId, collapsing a252-base grip into42rows and losing
its complete highlight. Canonicalize aliases before deduplication and selection
conversion; preserve source descriptors. No completed scientific inputs changed.
Validation:162 focused tests; all three Castro6HB specimens show252anchors in
the running app. Read-only browser sessions cleaned; evidence in
`.development-artifacts/6hb-castro-20261128/app-review.json`.

## ISSUE-284 — Trajectory frame counts before loading (2026-11-28, FIXED)

**Goal audit 2026-12-05 — CLOSED / CURRENT FOCUSED CHECK.** oxdna_frame_count.js sums per-
stage ceilings, aborts previous metadata requests and rejects stale completions. Its two
focused tests passed; the larger oxDNA panel suite passed 148 tests in the previous audit
batch. Retain the distinction between metadata estimates and actual coordinate loading; no
real-job metadata traffic was inspected today. The cited .development-artifacts path is
absent from this checkout; historical app/native claims were not independently re-inspected.

Selecting View trajectory requests only the existing metadata endpoint at stride1.
Display total available and the sampled count beside Frame interval; input events
update the estimate immediately without loading coordinates. Sum per-stage ceiling
counts to match real sampling (including the lineage seed), rather than rounding
the whole chain. Job/scope changes abort stale requests; invalid values do not show
a misleading sampled count. LAMMPS mode retains its existing behavior.

Validation:152 focused frontend checks; running-app latest168bp job shows2000
available/200 to load at interval10, chain2301/231. Browser request audit confirms
metadata-only traffic and no trajectory/atomistic frame load. Screenshot and exact
session cleanup in `.development-artifacts/frame-count-20261128/`. Main.js unchanged.


## ISSUE-283 — Inline Maintain torque and protocol-only load controls (2026-11-28, FIXED)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / EVIDENCE RETRIEVAL.** oxdna_torsion.js
retains legacyTarget only as compatibility metadata, constructs equivalent protocol segments
and preserves read-only legacy configurations. Editable settings select the tangential law,
and mode editability is separate from protocol activation. The protocol-only UI and unsaved-
popup behavior retain their recorded acceptance; no native loading or real-job edit was
performed here. The cited .development-artifacts path is absent from this checkout;
historical app/native claims were not independently re-inspected.

The generic grid label placed Maintain torque below its checkbox; use the same
inline flex layout as Apply torque. Remove the standalone load/rotation number
from the Torque card. The backend target field remains compatibility metadata.
Editable legacy single-value jobs are represented by an equivalent active hold
(torque) or zero-to-target ramp (rotation), preserving duration and value.
Completed settings are not migrated; their editor labels the equivalent profile
as a historical single-value load, not an executed saved protocol.

Run requires a valid active protocol in the selected mode's units. Mode changes
retain the old draft inactive until a new matching protocol is saved; the editor
opens the requested mode with its own units. Incomplete drafts can still be saved
on queued jobs, but cannot silently run the retired scalar fallback.

Same-job settings autosave refreshes preserve unsaved protocol-popup edits;
switching jobs or changing editability still closes the popup.

Validation: 165 focused frontend checks pass (Torque and jobs panel).
No main.js change, molecular changes, or simulation runs. App evidence and exact
copy/session cleanup: `.development-artifacts/torque-protocol-only-20261128/`.


## ISSUE-282 — Tangential-only loading and per-frame driven force arrows (2026-11-28, FIXED)

**Goal audit 2026-12-05 — RETAIN SCOPED CLOSURE / SCIENTIFIC RECEIPT REVIEW.**
oxdna_balanced_torque.py selects the separate tangential-drive-v2 binary and requires its
matching metadata schema when force_law is tangential. This source evidence does not
reproduce the 36 CUDA comparisons or certify the installed binary/library receipt. Retrieve
those native results before asserting current engine qualification. The recorded force law
deliberately does not cancel net resultant/transverse moment; no physics change is
authorized by this audit. The cited .development-artifacts path is absent from this
checkout; historical app/native claims were not independently re-inspected.

New/edited Torque configurations use a versioned native tangential force law.
Maintain torque normalizes the axial moment; disabling it preserves initial
magnitude weights but still follows each current tangent. Rotation ramp projects
its restoring force onto the tangent. Net resultant and transverse moments are
not cancelled. Completed legacy fixtures retain their recorded physics.

Moved explanatory card text into hover titles. Added two instanced cyan meshes
for per-nucleotide force arrows: origins follow displayed backbone sites,
directions/magnitudes are reconstructed from the original fixture and protocol
phase, including resumed attempts. Lengths compare magnitudes within each frame;
zero forces have no arrow. Smooth playback interpolates saved vectors. Synthetic
force records are excluded from molecular updates. Trajectory cache version bumped.
New engine installed separately as tangential-drive-v2, with binary/library receipt;
old v1/current engines untouched. Main.js: two thin wiring lines this task.

Validation: 73 backend and 188 frontend tests pass; 36 production CUDA-kernel
comparisons agree within 1.6e-6 native force units. CPU probe verifies force
lookup with copied positions. Running-app copy controls persist the new law;
viewport arrows follow completed display and trajectory frames. Final new-setup
check matches all 12 arrow origins to nucleotide sites and measures normalized
radial/axial force components below 2e-16. Axis-facing screenshot makes tangency
visible; force meshes render over the molecular geometry to prevent occlusion.

Evidence: `.development-artifacts/tangential-drive-20261128/`. No authored
structures or user simulations modified; browser copies/sessions cleaned up.


## ISSUE-281 — Copied loading protocol locks torque control mode (2026-11-28, FIXED)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / EVIDENCE RETRIEVAL.** oxdna_torsion.js
sets mode.disabled from editability rather than protocol enablement, matching the reported
copied-job control fix. Keep unit/channel preservation and inactive-draft semantics separate
from changing force laws. The later November 28 ISSUE-283 is the broader protocol-only UI
change; neither closes the smoke debt. Retrieve or repeat copy/autosave/readback acceptance
if needed. The cited .development-artifacts path is absent from this checkout; historical
app/native claims were not independently re-inspected.

An enabled loading protocol disabled Control mode even on an editable queued
copy. Permit mode changes, retaining the old protocol as inactive with its
original channel/units and values. Do not silently reinterpret torque as angle.
The single-value target remains disabled while a protocol actively controls it.
Apply Torque and Maintain torque were already editable after selection finishes;
verified both through actual Copy-job menu, autosave and backend readback.

Validation:162 focused frontend tests. Running app: copied the completed extreme
ramp, toggled Maintain torque off/on, changed to rotation, verified the500pNnm
ramp survives inactive, toggled Apply Torque off/on with persisted settings.
No page errors, disposable job/session deleted. Evidence:
`.development-artifacts/torque-copy-edit-20261128/app.json`. No force law changed.
No main.js changes this task. Prior broad smoke debt ISSUE-278 remains open.


## ISSUE-280 — Repeated precompute traceback for unmapped MD packages (2026-11-28, FIXED)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / EVIDENCE RETRIEVAL.**
trajectory_precompute.py validates unavailable markers against cache version, coverage and
source inventory and writes state=unavailable with a reason; changed inputs invalidate the
marker. This remains an unavailable result, not successful analysis or a fabricated mapping.
Current source supports the correction; the reported affected-job observations are
historical, and no job was prepared or scheduled here. The cited .development-artifacts path
is absent from this checkout; historical app/native claims were not independently re-
inspected.

Completed PEG qualification job 94d4b96fd8d7 has no DNA segment-to-chain
mapping. Background RMSF entered the strict playback mapper, failed with
`no package residue mapping`, and was eligible again every60 seconds. Add
explicit prerequisite diagnosis before RMSF, persist `analysis_cache/unavailable.json`
with reason/version/coverage/source inventory, and suppress unchanged scheduling
and direct preparation. Changed source inputs invalidate the diagnosis; valid
manifest mapping resumes work. This is unavailable, never a successful result;
unexpected/corrupt-job errors retain their existing failure path. No fabricated
mapping or changes to raw simulations. Existing queued workers also check it.

Validation:37 focused tests (cache/precompute/deletion/priority), targeted Ruff.
Actual affected job: two prepare calls return without traceback; schedule remains
empty; persisted reason inspected. Metadata receipt:
`.development-artifacts/precompute-mapping-20261128/verification.json`.
Long oxDNA c5c4985f1d2e remained running/error-free through backend reload.
No UI or main.js changes; no browser check required for this worker-only change.


## ISSUE-279 — Empty driven glow and relaxed-frame torque editing (2026-11-28, FIXED)

**Goal audit 2026-12-05 — CLOSED DISPLAY SCOPE / GESTURE REVIEW.** torque_drive_glow.js
explicitly treats empty selections as no visual overlay; torque_display_axis.js supports
inverse pose transport to canonical settings. No change to the simulation meaning of an
empty driven set follows. The original entry explicitly lacks a new end-to-end gizmo drag
check; retain that limitation and use a bounded copied-job drag/readback workflow if further
acceptance is needed. The cited .development-artifacts path is absent from this checkout;
historical app/native claims were not independently re-inspected.

Empty explicit driven selections no longer expand to an all-particle cyan overlay.
Force semantics are unchanged: an empty drive still means all unanchored particles
in the existing simulation setup. Axis controls/gizmo now use the displayed
checkpoint frame and inverse-map edits to canonical job settings. Center on
Selection uses transported helical centerlines from the exported reference, not
native O5′ positions mistaken for particle centers. Fixture image selection uses
a reference particle in its recorded gauge frame; arbitrary offset axes are not
independently minimum-imaged (which caused an 82.792 nm discrepancy).

Validation: 189 focused frontend tests, 16 backend tests, targeted Ruff pass.
Running app: disposable managed job copy; clear driven glow, center a selected
domain in unaligned relaxed display, numerical editing, visible arrow/gizmo and
saved canonical settings verified. No console errors. Copy/session deleted;
user job 3bd0825c7f39 settings/seed/queued status unchanged. Alignment-on/off API
fixture/editor position agreement <1e-12 nm. Real gizmo dragging remains covered
by existing gesture behavior plus callback roundtrip unit tests, not a new
end-to-end drag check. Evidence: `.development-artifacts/torque-edit-frame-20261128/`.
main.js: one dependency-wiring line changed, LOC delta 0. Broad smoke was not
repeated; prior ISSUE-278 remains open.


## ISSUE-278 — Smoke assembly setup timeout and local-workspace teardown gap (2026-11-28, OPEN)

**Goal audit 2026-12-05 — SMOKE SETUP PLUS CLEANUP / TWO OPEN SCOPES.** The raycast timeout
matches ISSUE-268, but this entry also contains an independent cleanup defect. Current
global-teardown.js honors explicit NADOC_WORKSPACE yet otherwise defaults to checkout
workspace, so that fallback alone does not prove agreement with the backend .nadoc-workspace
resolver. Next: bind each launcher/server/teardown to the same resolved scratch root,
inventory prefixed files and revision stores, and verify failure cleanup. Do not close the
cleanup gap merely by fixing candidate scanning or deleting unexplained existing files.

`just smoke` after ISSUE-277: 26 passed, 2 skipped; assembly-exit spec timed out
at 60 s inside `loadAssemblyWithParts` → `assemblyInstanceCandidates`, before the
exit gesture. No torque code appears in the failure stack. Root cause remains
unresolved; do not count this as a green smoke gate. The isolated server also
logged failures precomputing existing MD jobs with missing/mismatched residue maps.
Teardown defaults to checkout `workspace/` while the server's default workspace
can resolve `.nadoc-workspace`; this left five new prefixed test files in local
storage. Exact before/after inventory cleanup removed only this run's artifacts
and its provably owned project stores, preserving earlier test files and the
read-only legacy fixture. Evidence: `.development-artifacts/torque-display-20261128/report.json`.


## ISSUE-277 — Torque display frame, protocol labels and Library relocation (2026-11-28, FIXED)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / MULTI-PART ACCEPTANCE REVIEW.**
torque_display_axis.js carries the displayed pose separately from canonical job storage and
supports inverse mapping. This verifies the display-frame mechanism, not all three recorded
symptoms. Retrieve the protocol-label and Library Move absolute/symlink-path acceptance
alongside the pose evidence; neither current force-arrow tests nor the welcome-path fix
alone proves relocation correctness. No source job or Library path was changed. The cited
.development-artifacts path is absent from this checkout; historical app/native claims were
not independently re-inspected.

The torque arrow retained its authored pose while molecular display applied unwrapping and rigid alignment; trajectory boundaries showed only thermostat setpoints even for loading protocols. Library Move also missed historical absolute design-source paths. Fix carries the fixed native fixture axis through the exact displayed-frame rigid transform, annotates stage boundaries from recorded stage protocols (temperature remains context), and resolves absolute/symlink aliases during job-source relocation. No topology, fixture or simulation load is changed by display fixes. Focused and app verification recorded in `.development-artifacts/torque-display-20261128/`.


## ISSUE-276 — Editing continuation forces resets anchor stiffness (2026-11-28, FIXED)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED FALLBACK.** routes_oxdna.py uses merged
production_anchor_stiff, then recorded anchor_stiff, before DEFAULT_ANCHOR_STIFF when
regenerating continuation settings. This matches the compatibility defect rather than
changing the physical default. The reported queued-fixture regeneration is historical; do
not infer that any current job was edited, regenerated or qualified by this audit. The cited
.development-artifacts path is absent from this checkout; historical app/native claims were
not independently re-inspected.

- **Observed:** enabling Maintain torque on the prepared 6HB jobs changed the native clamp stiffness from 20 to 1000, while the new `production_anchor_stiff` alias still recorded 20. Neither production job had started.
- **Cause:** continuation regeneration defaulted to 1000 when the older manifest had `anchor_stiff` but lacked the newer alias.
- **Fix:** use the recorded `anchor_stiff` before falling back to the default. Regenerate both queued fixtures with 20 before execution.
- **Validation:** regression captures the actual validated request passed to continuation preparation. Native fixture and manifest readback accompany the actual-app checkbox/save/reselect check under `.development-artifacts/6hb-mechanics-20261128/`.

## ISSUE-275 — Torque trajectory periodic images tear covalent strands (2026-11-27, FIXED)

**Goal audit 2026-12-05 — CLOSED RECONSTRUCTION SCOPE / SCIENTIFIC EVIDENCE REVIEW.**
oxdna_interface.py validates covalent images before rigid fitting and retries covalent
components when WC-assisted images tear chains; trajectory_cache.py records the
corresponding reconstruction invalidation. This supports the display fix without certifying
pairing, equilibrium or torque coupling. The 600-frame/topology/FENE measurements require
the original audit receipts; no raw trajectory or molecular model was altered or sampled
here. The cited .development-artifacts path is absent from this checkout; historical
app/native claims were not independently re-inspected.

- **Observed:** Tangential paired wheel / Torque 3 (`b88ff63099af`) draws box-spanning backbone lines. Frame 581 has 174 false jumps, up to 85.17 nm, in an 84.22 nm box.
- **Cause:** the display unwrap traversal includes designed WC edges after partners separate; a winding contact cycle assigns inconsistent images along a real covalent chain.
- **Fix:** shared unwrapping validates every represented backbone edge against its raw minimum-image displacement before rigid alignment. On mismatch it retries covalent components, retaining explicit gold grafts. It caches only the topology plan, preserves insertion/collapsed keys and does not shorten physical strain. Derived analysis cache version 3 invalidates prior reconstructed positions.
- **Evidence:** all 600 saved frames audited, 50 torn before and zero after. All 13,598 audited bonds exactly match saved `topology.top`; maximum raw backbone-site separation 0.82565 nm, below the 0.85725 nm FENE upper limit. This does not certify base-pair retention, equilibrium or torque coupling. Source design and raw job files are unchanged.
- **App:** exact saved frame 581 and completed-job oxDNA display verified visibly; no page errors, temporary session removed and source hash unchanged. Before/after images and compact audit are retained under the evidence path.
- **Validation:** 93 focused checks cover the guard, cached/uncached and aligned/unaligned paths, loop copies, extra points/grafts, trajectory/atomistic/surface consumers, strain maps and persistent cache lifecycle. Evidence: `.development-artifacts/torsion-wrapping-20261127/`.

## ISSUE-274 — Trajectory completion remains labelled “100% transferring” (2026-11-27, FIXED)

**Goal audit 2026-12-05 — CLOSED / CURRENT PANEL COVERAGE.** oxdna_jobs_panel.js computes
the final summary, awaits trajPlayer.prepare(), checks request currency and then publishes
readiness. Its 148-test suite passed in the preceding audit batch. Current source therefore
matches the late-transfer overwrite correction; real this-job/chain/cancel/retry app
acceptance remains the historical evidence below. The cited .development-artifacts path is
absent from this checkout; historical app/native claims were not independently re-inspected.

- **Observed:** the real job-chain loader completed, but the sidebar retained a transfer-progress message instead of the loaded-frame summary.
- **Cause:** the summary was written before playback preparation; its additional page transfers overwrote it while `_trajBusy` was still true.
- **Fix:** publish the final summary after playback preparation, guarded by the current explicit-load request. Cancel clears preparation/progress and stale completions cannot replace a newer load.
- **Validation:** the panel regression emits a late transfer event during preparation and checks the final summary; actual this-job and chain loads, cancellation and retry passed in the app. Screenshots and requests: `.development-artifacts/trajectory-options-20261127/`.

## ISSUE-273 — oxDNA relaxation step counter treats stage progress as step progress (2026-11-27, OPEN)

**Goal audit 2026-12-05 — ACTIONABLE SOFTWARE / STATUS CONTRACT.** Current oxdna_runner.py
still returns overall=(done+stage_frac)/n, while simulate_jobs.js falls back to
total*progress_fraction without an explicit step count. The source-level mismatch remains.
Next: a synthetic unequal-stage status regression should require actual completed steps or
explicitly stage-labelled progress, then trace the API/job normalization contract before
fixing it. No simulation is necessary for that regression. Do not change native stage
lengths or reinterpret the stage-weighted fraction globally.

- **Observed:** native relaxation `5ceae2c5af9d` displays 443,577 / 3,501,000 steps while still in its 1,000-step MC stage. Evidence: `.development-artifacts/tangential-wheel-20261127/tangential-paired-oblique.png` and `campaign.log`.
- **Reproduce:** select a running oxDNA relaxation with strongly unequal MC, MD and equilibration stage lengths in the unified Jobs card.
- **Cause:** `backend/core/oxdna_runner.py` reports `(done_stages + stage_fraction) / stage_count`; the fallback in `frontend/src/ui/simulate_jobs.js` multiplies that fraction by total scheduled steps when no explicit step count is supplied.
- **Expected:** display actual phase/whole-job completed steps or label stage progress without inventing a step count. Preserve distinct stage progress and step-weighted progress.
- **Scope:** status display only; the native simulation input, stage steps and execution are unaffected. Logged during the tangential-wheel evaluation; not fixed in the Torque Metrics popup change.

## ISSUE-272 — Flexible strands remain magenta under strain maps (2026-11-27, FIXED)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED DISPLAY CONTRACT.** flexible_arcs.js
uses flexible_scalar_colors.js, whose exact/copy-key lookup colors bead instances and
interpolated tube rings, retaining native colors when values are missing and clearing vertex
colors when inactive. This matches the stated scalar-only scope. The entry supplies no
concrete artifact path for its five app flows; locate their report before treating the
reported zero-mismatch measurements as independently reviewed. No renderer test or app rerun
was made for this entry.

- **Observed:** marked flexible segments have backend strain values but their separate renderer ignores the scalar map.
- **Fix:** flexible bead/slab instances consume exact particle colors, and tubes interpolate colors along nucleotide intervals. Scalar repaint uses the existing simulation subscription, survives geometry and cluster-display refreshes, and clears back to native colors. Missing values and dsDNA-only exclusions remain native.
- **Scope:** scalar display only; no geometry, topology or source design changes.
- **Validation:** 43 focused renderer tests and five real-job app flows passed. Exact flexible bead/slab colors match their measured map values with zero mismatches; screenshots reviewed. Original hashes unchanged; temporary workspaces/captures removed.


## ISSUE-271 — oxDNA strain maps lose insertion particles and reject valid torsion frames (2026-11-27, FIXED)

**Goal audit 2026-12-05 — RETAIN SCOPED CLOSURE / ANALYSIS QUALIFICATION REVIEW.**
oxdna_health.py documents raw minimum-image scalar measurements, covalent reconstruction
retries and n_rejected/rejected_fraction reporting; oxdna_strain_geometry.py builds the
fallback from backbone adjacency. This supports the reconstruction distinction but does not
independently reproduce insertion-key correctness or the claimed 6e-13 real-data agreement.
Locate the five-job report and raw-topology comparison before relying on numerical
qualification; no analysis was rerun and no scientific tolerances changed.

- **Observed:** Rim reinforced returned “no frames yet” despite a saved torsion trajectory.
- **Cause:** the strain kernel collapsed insertion copies and measured phantom bonds across them. Separately, the WC-assisted periodic display tree tore real backbone bonds in two Hub and spokes frames whose raw periodic bonds were valid.
- **Fix:** retain exact insertion keys; measure scalar strain from raw minimum-image sites; retry torn display frames using covalent-chain unwrapping. Report all-rejected frames explicitly. Signed sampled peaks expose deformation that signed time means can cancel.
- **Scope:** analysis/display only; source topology, saved structures and simulation inputs are unchanged.
- **Validation:** 35 backend tests, 317 frontend tests, and five real-job browser flows passed. All ten rendered maps use 60 accepted samples. Independent raw-topology recomputation agrees within 6e-13; two Hub and spokes frames are recovered without discarding them.


## ISSUE-269 — Autoscaffold replay changes joined-cluster identities and tether order (2026-11-27, FIXED)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / PROCESS RECEIPT REVIEW.**
join_scaffold_router.py uses routing_identity.crossover; routes_scaffold_routing.py captures
flexible_choices and part_auto_commands.py reapplies them during replay. Current source
matches both identity/order fixes. The ledger records eight tests and four reopened layouts
but no concrete portable receipt path here; locate those before certifying the particular
layouts. This audit creates no structures and does not upgrade old histories.

- **Observed** — A wheel built with Sweep, Join Clusters and Autoscaffold replayed the same scaffold paths but failed publication verification on crossover IDs and flexible-connection ordering.
- **Cause** — The joined-component router allocated crossover IDs outside the recorded routing namespace. It also rederived flexible connections with a process-dependent traversal order.
- **Resolution** — The router uses the existing routing identity constructor. Autoscaffold records the native anchor selections and list order, then restores those choices after rederiving the connections on replay. Previously saved documents retain their histories.
- **Validation** — The native API regression reverses the derived connector list during replay and compares the resulting crossover and flexible-connection records. Eight focused tests passed and two optional local-design tests were skipped. Four wheel layouts independently replayed after reopening.
## ISSUE-279 — [x] Assembly atomistic colors diverge from parts (2026-11-27)

**Audit 2026-12-05 — RESOLVED.** The formerly isolated changes are present in this checkout.
Current atom-color and shared-renderer color tests pass (nine cases), including linear color
conversion, ownership and live repaint. See the matching titled entry in `issues_fix_log.md`
for prior running-app CPK/strand/base/cluster and Stick evidence. This closes coloring only,
not general assembly parity. Historical intake below is retained; superseded status
statements do not override this audit.

- Shared atoms uploaded sRGB channel fractions as linear colors, ignored explicit
  cluster colors and per-nucleotide cluster ownership, and disallowed base mode.
  Bond colors were averaged once during construction and never repainted; Stick
  therefore ignored color switches. Legacy instance renderers inherited module
  color state from other renderers and did not receive assembly color changes.
- Fixed in the isolated assembly-editors worktree: source-local adapter reuses
  part maps/resolver, converts through Three.Color, retains bond endpoint ownership
  for repaint, enables base mode, and isolates legacy renderer color state.
  Bond color uses the first endpoint, matching the existing part renderer.
- No molecular coordinates, connectivity, source definitions or histories change.
  Focused renderer tests and isolated app evidence are recorded in the fix log.


## ISSUE-278 — [x] Assembly input editors omit recorded controls and pattern integration (2026-11-27)

**Audit 2026-12-05 — RESOLVED.** The typed form/editor implementation and request-schema
inventory are present in this checkout. Current form/editor tests pass (11 cases); backend
schema checks are included in the audit validation below. Existing
browser/pattern/source-preservation evidence is in
`docs/audits/assembly_feature_inputs_20261127.md` and the matching fix-log entry. Scale
qualification, unsupported command families and source-part ownership work remain separate.
Historical intake below is retained; superseded status statements do not override this
audit.

- Review: scalar-only forms hid nullable inputs, booleans, references, vectors,
  nested endpoints and transforms; master patterns lacked this branch's native
  command/evaluation integration. Ownership clarification excludes part edits.
- Correction in isolated assembly-editors worktree: request-derived typed forms,
  historical target selectors, omission/null preservation, loading cancellation,
  stale-response rejection and shared private regeneration/commit. Patterns retain
  stable seed identities and source histories. Full field inventory and test
  evidence: `docs/audits/assembly_feature_inputs_20261127.md`.
- During development, the input GET re-entered the non-reentrant state lock;
  corrected to `copy_for_persist` and covered by a non-mutating endpoint test.
  An existing save import was absent from the committed base; its already-existing
  shared-worktree module is included unchanged and identified in the audit.
- Scale qualification and legacy embedded-part ownership cleanup are separate;
  no blanket full-product parity claim. One capture-budget timing failure passed
  alone without changing its limit.


## ISSUE-277 — [x] Assembly autosave silently replaces recorded source revisions (2026-11-27)

**Audit 2026-12-05 — RESOLVED.** The source-preserving save and
`test_autosave_preserves_source_history_revision_and_ready_candidate` are present in the
current checkout. The audit runs that regression with the evaluation-job file. Prior
save/reopen/proof and app evaluation/commit/undo evidence is recorded in the matching
fix-log entry. This does not close ISSUE-274 assembly-wide provenance. Historical intake
below is retained; superseded status statements do not override this audit.

- **Observed:** running-app evaluation was correctly cancelled as source_changed;
  request tracing identified POST /assembly/save during worker execution.
- **Cause:** save converted every inline part into a new unpinned external file,
  replaced live sources without an assembly feature, and advanced the revision.
  This broke reproducibility/portability and made a background save an authoring edit.
- **Fixed:** save captures and writes the .nass with its existing source revisions
  and histories intact. It creates no implicit .nadoc side files and does not
  mutate live source state, revision or undo. Response remains a path acknowledgement.
- **Evidence:** focused save/reopen/independent-proof/candidate-commit regression,
  source-version tests, and running-app evaluation/commit/undo with autosave pass.
  All three browser scratch roots were removed and independently checked absent.


## ISSUE-276 — [x] Assembly smoke helper waits for absent optional popup (2026-11-27)

**Audit 2026-12-05 — RESOLVED.** Current
`frontend/e2e/helpers/scene_harness.js::_overlayRects` uses `evaluateAll` over existing
nodes and filters visible rectangles; it no longer waits on an absent popup. The matching
fix-log entry records the focused assembly-exit pass in 14.5 seconds and verified cleanup.
No browser rerun in this audit. Later thin-rod candidate-scanning timeouts are a distinct
open defect and remain open. Historical intake below is retained; superseded status
statements do not override this audit.

- **Evidence:** assembly-exit smoke timed out in `scene_harness._overlayRects`
  waiting for `.tool-popup:visible`, even though both parts were loaded. The
  locator's `boundingBox()` auto-wait consumed the entire 60-second test budget.
- **Correction:** inspect existing overlay nodes in one DOM evaluation and retain
  only visible rectangles. An absent popup is an ordinary empty result. No test
  timeout, production behavior or validation guard was relaxed. The smoke config
  accepts an explicit `NADOC_SMOKE_GREP` for a focused failed-check rerun.
- **Verification:** the other 28 smoke checks passed; the corrected assembly-exit
  check passed in a focused rerun in 14.5 seconds. Both roots were cleaned.

## ISSUE-275 — [x] Delayed kinematic writes overwrite assembly history edits (2026-11-27)

**Audit 2026-12-05 — RESOLVED.** Revision-authoritative playback is present, with current
response-authority tests passing. Backend command-replay coverage includes delayed playback
after gear editing and current silent/atomic playback; both are included in the audit run.
Prior running-app animation/history/undo evidence is in the matching fix-log entry. Other
silent routes and general assembly provenance are not certified. Historical intake below is
retained; superseded status statements do not override this audit.

- **Observed in app:** changing a gear ratio from 2 to 3 left its follower at
  -0.8 radians and reverse-drove the original 0.4-radian driver to 0.2667.
  A queued silent follower patch was applied using the newly edited ratio.
- **Fix:** ticker persistence carries the revision of the accepted assembly
  response that produced its values; optimistic/unmarked copies cannot publish.
  Revision-bound silent joint patches evaluate privately and atomically publish
  only against that unchanged source. Stale playback returns the current state
  without changing history, poses or revision. Ordinary playback stays silent.
- **Evidence:** backend stale/current playback and existing gear regressions,
  frontend response-authority/ticker tests, and the real running-app history test
  with animation enabled pass. Earlier gear edit, history labels and undo/redo are
  covered by `frontend/e2e/assembly_history_contract.spec.js`. Owned scratch was
  removed and verified absent. This does not qualify other legacy silent routes
  or solve the remaining assembly document provenance work in ISSUE-274.

## ISSUE-274 — Assembly history lacks complete command contracts (2026-11-27)

**Goal audit 2026-12-05 — PARTIAL / COMMAND-COVERAGE AND SCALE REVIEW.**
assembly_command_replay.py maintains a finite COMMANDS registry, versioned inputs and
explicit AGENT_PROCESS_REQUIRED rejection for unsupported definitions. replay_edited
preserves surviving output identities while downstream missing selections still refuse.
Existing entry documents substantial progress but not complete ordinary earlier-
feature/selected-instance parity. Next: inventory missing command families and
child/prefix/input controls, qualify each through independent replay and actual editor
workflows, and retain larger-assembly resource review. User-deferred dedicated
repair/verification UI is not a completion gate.

- **Cause:** assembly replay used live-document intermediate states and a small
  legacy dispatcher. Mate/gear creation recorded summaries rather than complete
  input requests; group duplication omitted generated identity maps. Gear patch
  and resolve changed persisted state without feature rows. Earlier editing was
  restricted to four latest-row operations.
- **Partial correction:** isolated history evaluation and atomic revision/source
  checked publication; versioned request contracts and stable identities for joint
  and mate creation, gear lifecycle and group create/patch/ungroup/duplicate/delete.
  Gear patch/resolve now use actual feature recording. Versioned earlier edits
  regenerate their downstream operations, retain feature identities and refuse
  missing references atomically. Legacy summaries are not retroactively certified.
- **Evidence:** `tests/test_assembly_command_replay.py` serializes/reopens records
  and re-executes inputs without reading recovery snapshots; it compares the full
  normalized assembly and checks failures, references and undo. Transaction and
  existing assembly operation tests cover the host boundary.
- **Further progress:** explicit new-assembly roots, pinned source revisions,
  independent replay/reference assessment, cancellable verification/evaluation
  jobs, explicit commit, and shared desktop Suppress/Unsuppress/Move dialogs.
  Save preserves recorded source revisions (ISSUE-277). Assembly dependency
  inspection now shares the typed graph and desktop dialog with parts; broad
  state-dependent operations remain explicitly conservative barriers.
  Instance overhang extrusion/patch use native part recording and complete
  assembly replay contracts; earlier supported input edits regenerate downstream
  work through the shared cancellable evaluation/commit flow.
  Historical-prefix suppression independently qualifies both the displayed
  prefix and full recipe, returns to the tail and preserves undo to the prefix.
- **Selected-instance progress:** native editing, suppression, reorder, deletion and
  dependency inspection now share the part evaluator and assembly publication host.
  Recorded changes preserve source versions and replay downstream work. Focused
  staged-code tests and the selected-part app edit/deletion/undo workflow pass.
- **Still open:** ordinary earlier-feature editing and complete downstream replay,
  remaining command families and legacy source admission/update,
  and remaining selected-instance child/prefix/input controls. Resource
  limits and larger assemblies still require scale review. This is not a complete
  assembly provenance/publication certificate.
- **Priority correction (2026-11-27):** dedicated verification UI and repair
  workflows (drafts/reference selection/comparison/repair-specific commit) are
  deferred by the user and are not completion gates for this parity goal. Focus
  on editing and downstream replay, including selected-instance histories.
  Independent verification and internal test coverage remain critical.

## ISSUE-273 — Bevel repeats atomistic/display work on Apply and navigation (2026-11-27)

**Goal audit 2026-12-05 — OPEN / MEASURED PERFORMANCE GAP.**
memory/project_corner_primitive.md still records editor opening at 1170 ms and edit commit
at 1469 ms against the unchanged 1000 ms app assertion, despite Apply at 982 ms and faster
warm previews. Later warm cached update timings exclude rasterization and do not establish
universal cold subsecond behavior. Next: profile the remaining upstream replay/capture work
and rerun the full unchanged click-to-scene matrix with independent replay and canonical
geometry checks; do not relax the threshold or substitute warm previews.

- **Cause:** a plane deletion invalidated whole atom models and both Full/straight
  projections. Subsequent geometry allocation also repeatedly triggered costly GC.
- **Partial fix; latency gate still failing:** exact optimizer/environment dependency certificates,
  bounded geometry caches and certified retained-frame slicing; release temporary
  atom models used only for Full projection. Direct Apply replaces speculative
  preparation. Read-only edit replay avoids recovery snapshot encoding, Corner
  replay stops at the shortest passing insert, and display batches interpolate once.
- **Gate:** first Apply, editor open/commit, undo, redo, delete and revert must each
  pass the unchanged 1000 ms app assertion. Independent replay and fresh canonical
  geometry comparisons must also pass. Unsupported cuts retain the exact fallback.
- **Evidence:** `memory/project_corner_primitive.md` records measured scope/results.

## ISSUE-272 — Bevel cannot traverse Corner wedges and popup covers its plane (2026-11-27)

**Goal audit 2026-12-05 — RESOLVED SCOPE / PERFORMANCE SEPARATE.** The November 27 section
of memory/project_corner_primitive.md records version-2 occupied-material behavior, retained
coordinates, replay and actual face-drag/rotation acceptance. Its ownership/reference
refusals remain explicit. Retain this functional closure; the distinct November 27 ISSUE-273
latency gate remains open. No new molecular provider qualification or structure replay was
performed.

- **Cause:** v1 required every selected helix to cross the plane once, including
  the separate occupied wedges created by Corner. Its Full preview rebuilt after
  every change. On a narrow canvas, the popup's bounds also covered the plane.
- **Fix:** version 2 classifies actual occupied stations by plane side, including
  entirely retained/removed wedges and disjoint retained intervals. Native Full
  preview buffers are reused locally. Bend-style face dragging, Tab rotation and
  the existing adjacent-sidebar popup layout keep the plane interactive.
- **Compatibility:** v1 replay stays unchanged. The recorder now preserves Bevel's
  version, just as Corner's recorder does. No native molecular provider changed.
- **Evidence:** `corner_test.nadoc` retained-coordinate and independent replay
  checks pass; real app face drag, rotation, Apply and verification pass. The
  original file is unchanged. See `memory/project_corner_primitive.md` for timing
  scope and remaining ownership/reference limits.


## ISSUE-271 — Corner plane intersections double-count nearly on-plane samples (2026-11-27)

**Goal audit 2026-12-05 — OPEN / MOLECULAR QUALIFICATION REQUIRED.**
corner_plan._intersection still adds a sign-changing root and then a near-zero sample
independently. For the recorded [-1, 1e-14, 1] distances, the first interval crosses and the
next appends the same station within tolerance. Bevel has its own corrected helper; that
does not fix Corner. Keep the original next action: qualify an equivalent correction against
Corner guides and frozen geometry before integration. No algorithm or tolerance was changed.

- **Status:** open for Corner; Bevel uses a separate corrected intersection routine.
- **Evidence:** while reusing Corner's `_intersection` for Bevel, a perpendicular
  cut on a recorded bent 2HB returned “Each helix must cross … exactly once.”
  A sample with a tiny positive signed distance is counted both as the endpoint
  of a sign-changing edge and as an on-plane sample in the next interval.
- **Minimal case:** stations `[0, 1, 2]`, signed distances `[-1, 1e-14, 1]`.
- **Scope:** `backend/core/corner_plan.py::_intersection` remains unchanged;
  the existing Corner molecular provider and approved geometry are preserved.
  Bevel's `intersect_bevel_plane` treats near-zero samples once and still rejects
  genuinely multiple crossings. `tests/test_bevel_plan.py` covers both residual
  signs, exact zero, interpolation and true multiple crossings.
- **Follow-up:** qualify the equivalent correction against Corner's guide and
  frozen molecular geometry before integrating it into Corner.


## EM-CONTROLS-20261127 — [x] Contextual analysis controls and rendering warning

**Goal audit 2026-12-05 — CONTROLS FIX RECONFIRMED. EM warning, settings, legend and volume suites passed 19 tests (2.79 s), including Continue/Clear/disable/cancel control coverage. The retained solver/settings/export wavelength contract remains distinct from the UI check; no solve or rendered field was produced. Reopen with the selected wavelength and persisted/exported settings if those diverge.**

The calculation action was buried, wavelength was fixed at 520 nm, and unused DNA
inputs and inline explanations crowded the panel. Enabling Appearance with tracing
and an EM overlay also had no opportunity to avoid the added rendering cost.
Resolved with top calculation/wavelength controls, conditional fields, label
hover explanations, and Continue/Clear field/Disable path tracing/Cancel choices.
Wavelength is carried through the solver, persisted settings and field export.
No molecular structures were authored or modified.

## EM-NATIVE-CHUNKS-20261126 — [x] Slow EM tracing and delayed viewport refinement

**Goal audit 2026-12-05 — PARTIAL PERFORMANCE QUALIFICATION. The fix log explicitly retains unachieved field-free parity and per-render overhead, despite progressive disjoint sample delivery and the measured dense improvement. Do not interpret the checkbox as meeting publication convergence or interactive frame targets. Next review is the specified field-free/dense comparison and publication-resolution convergence; native timings below are historical, not rerun.**

Native preview now accumulates disjoint sample chunks and displays each result.
EM shader branching and shadow visibility filtering reduce unnecessary work while
preserving volume tracking for reflections starting inside cells. Dense Plasmonic
32-sample retained tracing measured ~35 s versus ~52 s before this change.
Field-free speed parity and publication-resolution convergence are not established;
see MV-EM-CHUNKS-20261126 and the fix log for evidence.

## EM-VOLUME-REFLECTIONS-20261126 — [x] Smooth EM missing from gold reflections

**Goal audit 2026-12-05 — NATIVE REFLECTION FIX RETAINED; OTHER BACKENDS / PUBLICATION REVIEW OPEN. Current EM documentation confirms original-cell native reflection integration while explicitly excluding WebGL/WebGPU/raster smooth reflections, refraction, absorption and scattering. Historical bare-sphere timing/appearance is not full-DNA publication acceptance. MV-EM-GLOW remains review scope; no native renderer or software installation was changed.**

Native OptiX now traces emission through the original adaptive tetrahedra for
specular/glossy reflected rays. Camera glow stays in the existing compositor;
cutoff, palette, source intensities and endpoint weights are shared. No resampling
or document changes. Compact procedural instances on Blender 3.4+ avoid one
Blender object per cell; NADOC's local renderer is now verified portable 4.5.9 LTS.
The bare-sphere Plasmonic test retains all 363348 cells and shows red/orange gold
reflections. Preparation is ~1.5 s, versus ~131 s for expanded 3.3 objects; dense
32-sample tracing still takes ~49 s at 192² on the tested RTX 2080 SUPER.
Raster/WebGL/WebGPU smooth-volume reflections remain unsupported. Publication
resolution/full-DNA visual review remains in MV-EM-GLOW-20261126.

## EM-VOLUME-PRECISION-20261126 — [x] Unstable near-coplanar volume cells

**Goal audit 2026-12-05 — NUMERICAL DISPLAY FIX CONFIRMED BY SOURCE AND FOCUSED CHECKS. Current volume preparation rejects roundoff-sized determinants using relative double-precision scale; volume/tetrahedron tests passed in the 19-test run. The user-confirmed rectangle fix and measured peak/pixel preservation are historical evidence. No source scientific intensity, threshold or molecular constant was changed in this audit.**

User reported a white curved rectangle that disappears with Clear field.
Bare-sphere Plasmonic data exposed 191 retained cells with float32 barycentric
errors above 0.1 (worst 2.47e11), caused by inverting roundoff-sized determinants.
Reject numerical zero volume using a relative double-precision tolerance before
inversion; bound shader interpolation to the original vertex intensity range
and reject invalid intervals. No extra smoothing or scientific-data changes.
Afterward there are zero unstable cells (worst error 0.000626); close-up peak
radiance remains 1.46484375, and raster/compositor pixels match exactly.
The user subsequently confirmed the white rectangle is fixed. See issues_fix_log.md for validation.


## EM-DIRECT-VOLUME-20261126 — [x] Direct adaptive camera-volume integration

**Goal audit 2026-12-05 — CAMERA-VOLUME FIX RETAINED; LATER NATIVE REFLECTION SUPPORT RECONCILED. Current EM docs distinguish camera integration from later native reflected-volume support, superseding this entry’s broad early reflection-exclusion wording only for Native OptiX. Display volume tests passed; publication appearance and non-native reflection/refraction/scattering remain open limits. No convergence or real-scene browser run was performed.**

Smooth glow now integrates rays through original adaptive tetrahedra instead of
32 contour shells. Analytic interval/cutoff/depth clipping preserves narrow cells;
eight-point quadrature samples the shared palette. Additive enhancement-weighted
emission eliminates field absorption of foreground hotspots. Uniform fields use
all original nodes. Camera-volume composition works with raster and all three
trace backends; optional normalized eight-light illumination enters tracing.
Volume reflections/refraction/scattering remain outside this first implementation.
Stationary views cache integrated radiance, with camera/content/palette invalidation
and export-resource cleanup. The cache fixes the initial software-WebGL UI timeout
from reintegrating dense fields every frame. Crossfade weights reuse cached images.
Validation: 86 focused frontend tests and five synthetic app checks pass (raster,
WebGL, Native OptiX, WebGPU, plus depth/orthographic/inside/crossfade/cache/normal-pass
checks). The complete bare-sphere Plasmonic app flow also passes (1.9 min),
including palette changes and sidebar controls; source file hash is unchanged.
Publication appearance remains MV-EM-GLOW-20261126.


## EM-SIDEBAR-LEGEND-20261126 — [x] Persistent color controls and docked EM analysis

**Goal audit 2026-12-05 — SIDEBAR/LEGEND FIX RECONFIRMED; LAYERING REVIEW RETAINED. Legend/settings checks passed within 19 tests. Closing/collapsing remains distinct from explicitly clearing a field, and color transfer is a display contract. The recorded outer-glow layering remedies and publication review are not closed by these unit checks; the assembly smoke timeout remains its separate audited issue.**

EM analysis now mounts into the shared right sidebar stack. Independent close
and global collapse preserve the field; Clear field is explicit. A viewport-
owned logarithmic legend reuses flex-map controls, persists color bounds/palette,
and applies one color transfer to points, slices, contours and trajectory frames.
Smooth recoloring retains geometry. Simulation-settings opens hide standalone
actions; the EM rail restores them. Reviewed Plasmonic outer glow edges and
recorded two unimplemented layering remedies in docs/em_analysis.md.
Validation: 77 focused frontend tests; real Plasmonic workflow, sidebar lifecycle,
and raster/WebGL/Native OptiX/WebGPU Plasma-palette app checks pass (6 total).
Lint passes. Smoke: 26 pass / 2 optional skips / existing assembly fixture timeout
at scene_harness.js:434 (ASSEMBLY-SMOKE-FRAMING-20261126). Main.js LOC delta 0;
only an existing sidebar dependency is passed. Full dossier: issues_fix_log.md.

## PHOTO-EM-PEAK-20261126 — [x] Adaptive glow suppressed sampled hotspots

**Goal audit 2026-12-05 — ORIGINAL-SAMPLE DISPLAY FIX RETAINED; COST/APP EVIDENCE HISTORICAL. Current smooth display uses adaptive tetrahedral contour connectivity and the four tetrahedron tests passed. The recorded source peak/cell/triangle counts are not new measurements. Later direct-volume integration supersedes contours for camera glow; preserve original samples and distinguish display topology from scientific archives. Performance and publication appearance still require their own evidence.**

The 33³ display grid used cell-volume-weighted tent averaging, suppressing tiny
refined peaks visible in the point cloud. Replaced adaptive resampling with
Delaunay connectivity over every original sample and piecewise-linear tetrahedral
contours. The backend verifies that every point is represented in nondegenerate
cells; display topology is added to solve/frame responses, never scientific
archives. Uniform 49³ grids also retain all source nodes. Shared emissive meshes,
cutoff 3× and intensity-weighted optical depth remain in every renderer.
Bare-sphere Plasmonic reproduction with default parallel polarization: 76,996
samples, peak 119.438668× retained, 453,639 tetrahedra, 32 contour layers and
2,208,211 rendered triangles. On this workstation: 5.53 s connectivity and 4.26 s
contour preparation. This favors fidelity over the old coarse-grid cost.
Task main.js delta: 0. See PHOTO-EM-PEAK-20261126 in issues_fix_log.md.

## PHOTO-EM-VEIL-20261126 — [x] Weak contours obscured hotspots

**Goal audit 2026-12-05 — CONTOUR TRANSFER FIX RETAINED; ILLUSTRATIVE OPTICS ONLY. Current contour implementation documents telescoping optical-depth differences rather than equal per-shell opacity. Later camera-volume rendering is a separate evolution of the display path. The recorded subdivision/transmittance results remain historical; this is not calibrated physical emission and no source field values were edited.**

User observed weak foreground layers hiding hotspots in smooth EM raster and
path tracing. All 32 contours previously used opacity .025, irrespective of
intensity. Replaced equal opacity with differences of a fixed enhancement-to-
optical-depth transfer, split across entry and exit surfaces. Background at 1×
is transparent and 1–3× bands transmit >95%; stronger bands carry more opacity
and thus more emitted color. Unit checks cover the optical-path transmittance
and invariance to contour subdivision. Default cutoff raised to 3; stored
explicit choices retained. This remains an illustrative display transfer, not
maximum-intensity projection or calibrated volume emission.


## ASSEMBLY-SMOKE-FRAMING-20261126 — [ ] Assembly fixture setup exceeds smoke timeout

**Goal audit 2026-12-05 — DUPLICATE SYMPTOM / LINK TO ISSUE-268.** This is the same reported
assemblyInstanceCandidates setup phase as ISSUE-268 (Nov 27); retain the earlier
measurements as corroborating observations, not another independent rendering defect.
Current helper still grid-scans thin rods. Track the investigation with ISSUE-268;
acceptance must reach the actual exit assertion and verify cleanup, without raising the
60-second limit. No fresh runtime reproduction or resolved status is claimed.

Observed during smooth EM validation: `just smoke` passed 26 tests, skipped two
opt-in cases, and timed out in `assembly_exit_cleanup.spec.js` before its exit
action. A one-worker isolated retry also exceeded the unchanged 60 s limit at
`helpers/scene_harness.js:434` (`assemblyInstanceCandidates`, called by
`_enterAssemblyAndFrame`). The fixture had entered assembly mode; candidate
raycast sampling did not finish in the available setup time. Root cause remains
unestablished; no timing limit or assembly behavior was changed. This fixture
does not enable EM. The four EM renderer flows and real-design console-error /
session-close smoke checks passed. Standard teardown removed test parts, project
revision stores, bridge credentials and reports on both runs. Investigate the
candidate-search/setup cost separately; the full smoke gate is not green.


## PHOTO-EM-WORLD-20261126 — [x] Stale native environment pixels

**Goal audit 2026-12-05 — NATIVE IMAGE INVALIDATION FIX CONFIRMED BY SOURCE. Current OptiX worker calls image.update() immediately after generated environment pixel writes. Historical black-world/power/radius controls support the correction; no native lighting benchmark was run here. Keep the zero-power residual check explicit rather than subtracting a stale baseline.**

During the EM illumination power check, changing the retained native world's
1×1 float map from .05 to zero left ~.0524 mean receiver radiance. Cycles did
not see the replacement generated image pixels after foreach_set alone.
Calling image.update() after the pixel write makes the zero-power, black-world
control black. The native EM regression checks that control alongside radius
and power changes, without hiding the residual through background subtraction.
No molecular data changes; source-only fix in backend/rendering/optix_worker.py.


## PHOTO-NATIVE-UPLOAD-RETRY-20261126 — Confirmed screenshot settings; recover connection timeouts

**Goal audit 2026-12-05 — UPLOAD RECOVERY FIX RETAINED; UNDERLYING NETWORK CAUSE OPEN. Current upload backend retains SHA256/offset receipts and rejects mismatched duplicates, supporting safe retry after lost acknowledgement. The historical Windows/WSL injected-failure run remains distinct from current diagnosis. Loopback intermittency and final-quality frame-rate goals are not resolved by retry; next network investigation needs browser/backend timestamps and transfer offsets. No render, upload or worker was launched.**

Reproduced `Failed to fetch` on an OptiX upload as Chrome
`ERR_CONNECTION_TIMED_OUT`, before rendering. The shown settings are supported:
Glossy ball-and-stick, native OptiX preview, 8 samples, denoising, WebGPU export,
exposure 1.15, contrast 1.00 and saturation 1.10. The interactive checkbox applies
only to WebGL; export selection does not control the preview renderer.

Upload pieces now retry transient network failures with bounded backoff (four
attempts maximum). The backend records a SHA256 receipt for the latest committed
piece, verifies identical duplicate bytes after a lost acknowledgement, and rolls
back interrupted appends to their preceding offset. Completed chunks remain for
retry; explicit cancellation/DELETE and lease expiry still release the worker and
scratch. Rendering requests themselves are never automatically replayed.

Validation: 26 frontend and 11 backend tests plus lint pass. Actual Plasmonic,
Windows Chrome / RTX 2080 SUPER, all 14,743,332 triangles, 1615×1185 and all eight
samples completed in 163.0 s cold. The final retained-scene eight-sample request
took 3.96 s including delivery. This run injected one pre-upload connection
failure and one lost post-commit acknowledgement; both recovered. Background
poll connection timeouts also occurred, without a rendering failure. The exact
cause of the underlying Windows/WSL loopback connection intermittency is not
established. Evidence and screenshot: `.development-artifacts/trace-settings-20261126/`.
No claim of final-quality 15 FPS. Part autosaves blocked before load, source hash
unchanged; owned scratch/profile/reports cleaned, live bridge preserved.
Main.js task LOC delta 0; broader regression debt unchanged.

## PHOTO-BALLSTICK-UPLOAD-20261126 — Native preview exceeded browser string/storage limits

**Goal audit 2026-12-05 — BOUNDED UPLOAD FIX RECONFIRMED. Thirteen native-upload tests passed within 26 focused checks (2.89 s), including ordered pieces, subarray/base64 fidelity and refusal before rendering incomplete geometry. Current large-scene transport uses raw byte bodies; a small-data Blob helper still exists and is not the large-upload path. Historical full Plasmonic timings remain cold/diagnostic evidence, not final-quality FPS. No scene detail was dropped or large upload run.**

- Plasmonic ball-and-stick expands to 14,743,332 traced triangles and roughly
  1 GB of base64 JSON. Eager binary-string packing plus whole-scene
  `JSON.stringify` exceeded browser string capacity. A giant/chained Blob also
  failed in real Chrome with `ERR_BLOB_REFERENCED_BLOB_BROKEN`; small Blob
  transfers still accumulated that storage failure. Final transport uses raw
  byte buffers, not Blob bodies, for large scenes.
- `path_trace_native_upload.js` retains typed-array views, encodes bounded
  base64 fragments, measures exact UTF-8 size before upload, and sends roughly
  8 MiB pieces sequentially. Small control/camera requests retain single-body
  compatibility. The backend validates frame identity, offsets, completeness
  and current RAM/scratch capacity before consuming the assembled temporary
  JSON. Cancellation/disconnect removes owned partial data. No atoms, bonds or
  geometry detail are dropped; no fixed total scene-size cap was added.
- Verified actual Plasmonic in Windows Chrome / RTX 2080 SUPER, 672×914, two
  diagnostic samples: native completed in 157.0 s (retained-scene next request
  636 ms), WebGL in 105.2 s. Cold preparation remains expensive; these are not
  final-quality FPS measurements. Source autosaves intercepted, original part
  hash unchanged. Evidence: `.development-artifacts/trace-ballstick-20261126/`.
- Validation: 30 frontend and 11 backend tests; native preview cancellation,
  camera/lighting reuse and export handoff; ordinary EM export; two 183,912,195-
  byte exports with changed EM palettes through chunk transport; lint all pass.
  Owned reports, worker scratch and test artifacts cleaned; live bridge kept.
  Main.js task LOC delta 0. Broader regression debt is unchanged.

## PHOTO-TRACE-STARTUP-20261126 — Frozen startup status and redundant native work

**Goal audit 2026-12-05 — STARTUP LIFECYCLE FIX RECONFIRMED; TIMING LIMITS RETAINED. Async compile and scheduling tests passed within the 26-test run. The historical reduction is modest and does not meet the final-image target; later dense EM disjoint-chunk refinement supersedes the simple early 1-then-target description for that workload. No native cold-start benchmark was rerun; assembly smoke debt remains separate.**

- Actual Plasmonic stationary-scene fingerprint stayed stable. WebGL blocked the
  browser for 36.5 s compiling its first tracing shader, after 4.7 s geometry
  preparation. Async compilation now keeps raster/status updates alive and
  names the compile stage. Native preparation/sample/readback stages reach UI.
- Native refinement now renders 1 then target, rather than restarting at every
  doubling. Driver-managed CUDA/OptiX caches persist across sessions. Ordinary
  camera-pinned light changes retain native geometry/environment; paired light
  and rotation updates are applied explicitly instead of silently ignored.
- Actual 672×914 Plasmonic diagnostics: WebGL cold completion 42.1 s before /
  40.6 s after (two samples); native 64 samples 18.3 / 16.2 s on successive
  sessions, final retained-scene request 789 / 763 ms. These are diagnostic
  timings, not equivalent-quality comparisons or 200 ms/15 finished-FPS claims.
  Evidence: `.development-artifacts/trace-startup-20261126/`. Part autosaves
  intercepted before load; source SHA256 unchanged. No molecular authoring.

- Validation: 37 frontend tests and 11 backend tests pass; native GPU browser
  regression covers cancelled startup, metrics open at 64 samples, pinned-light
  updates, an intentionally delayed frame with further camera movement, and
  export handoff. WebGL/EM/WebGPU/export regression passes. Lint passes.
  Smoke: 26 passed, 2 skipped, the known ISSUE-179 assembly fixture timed out
  before its exit assertion. Test workspace/report/native scratch cleanup
  verified; live bridge preserved. Main.js task LOC delta: 0.

## PHOTO-OPTIX-SESSION-20261126 — Startup cancellation could orphan the native worker

**Goal audit 2026-12-05 — SESSION OWNERSHIP FIX RECONFIRMED. All four native-session tests passed; current owner retains startup acknowledgement through cancellation, owns pagehide/heartbeat release and awaits deletion. This addresses the documented gap without claiming an orphan was observed in the original diagnosis. Genuine concurrent ownership remains protected. No worker allocation, kill or live lease inspection occurred.**

- Cancelling an abortable startup fetch after server allocation could discard
  the returned session ID, leaving no ID to DELETE. Page exit and Vite module
  replacement also lacked explicit session release. A subsequent attempt could
  receive 409 until the idle lease expired. No surviving worker was found when
  diagnosing the reported error; this reproducible lifecycle gap was repaired.
- A dedicated frontend session owner now consumes the startup acknowledgement
  despite caller cancellation, awaits release, and owns pagehide/HMR cleanup
  and the heartbeat. Frame requests remain abortable. Genuine contention with
  another live tab/export remains protected and reports an actionable message.
- Admission reaps expired/dead workers before rejecting another request.
  Unclaimed startup acknowledgements expire after 10 seconds; acknowledged idle
  sessions retain the 120-second lease. Active rendering/uploads are preserved.
- Validation: 24 frontend tests, eight backend tests, real native GPU browser
  cancellation/re-enable/camera/export regression and lint passed. Browser test
  holds the successful startup response after allocation, cancels and immediately
  re-enables tracing; leaked worker is deleted before the replacement starts.
  No document writes; temporary worker/report artifacts cleaned and verified.
  Task main.js LOC delta: 0. Broader regression debt remains unchanged.

## PHOTO-NATIVE-PREVIEW-20261126 — Native hardware rendering and 200 ms quality baseline

**Deeper follow-up 2026-12-05 — MIXED — QUALITY/TIME TARGET REMAINS.** Inspected the current retained-scene native path: it already reuses scene uploads and reports preparation, rendering, readback and transfer separately. Each camera frame still crosses the native render/readback/Float32 delivery boundary. Historical matched tests place one native sample above 200 ms, before final-quality convergence. The reset-order correction does not resolve this architectural/quality budget. A matched foreground-quality benchmark and a reduced fixed per-frame cost remain required; no new convergence claim.

**Core-fix pass 2026-12-05 — MIXED.** Camera resets during native rendering now queue the latest reset until obsolete rendering completes, preventing old samples from contaminating the next camera accumulation. Four unit tests and a real OptiX idle-preview/camera-motion check pass on RTX 2080 SUPER. The 200 ms quality target remains unproven. See `issues_fix_log.md` for validation.

**Goal audit 2026-12-05 — PARTIAL — HARDWARE PREVIEW IMPLEMENTED; FINAL-IMAGE TARGET UNMET. Retained three-trial evidence explicitly fails the requested 200 ms native target and keeps foreground error separate from whole-image SSIM. Later upload/startup/chunk improvements do not automatically qualify that target. Next work needs matched foreground-quality/time comparisons with cold cost reported separately; full Plasmonic/backend physical equivalence and deferred silhouettes remain review scope. No GPU benchmark ran.**

- Implemented a separate persisted Trace preview selector for WebGL / native
  OptiX. Retain native scenes for camera-only frames, serialize asynchronous
  refinement, hide obsolete views and await disposal before export handoff.
  Clearcoat now maps to both Blender 3.x and 4.x inputs. Expose measured native
  startup, render/write, readback and delivery durations.
- Hardware path tracing does not achieve the requested final-image target with
  the current Blender/EXR/float-over-HTTP bridge. RTX 2080 SUPER at 1280×720:
  the optical fixture has no native count under 200 ms (one sample 1.25 s);
  WebGL 2 samples finish in 106.5 ms but foreground RGB RMSE is 0.1626.
  Plasmonic's default full-representation overview has 845,184 triangles and
  5.87% foreground: WebGL 4 samples take 116.4 ms with foreground RMSE 0.1338;
  native one sample takes 752.3 ms. These are three-trial medians. A tested
  count qualifies only if every trial is within 200 ms. Counts tested: 1–32
  in powers of two, independently reset; finite 256-sample raw references.
- Whole-image SSIM can conceal foreground noise: Plasmonic scores 0.9800 at
  four WebGL samples despite 0.1338 foreground error. Metrics use ACES/sRGB
  display RGB and separate primary-visibility masks. Timing includes native
  transfer and GPU completion of shared denoising/compositing, excluding only
  quality readback/scoring. Cold preparation is reported separately.
- Native scene/material mapping remains experimental; no claim of physical
  equivalence between backends or final-quality 15 FPS. Existing native preview
  size limit is 2048 pixels per axis. Progressive native counts recompute;
  geometry-guided temporal reconstruction/zero-copy native transport remain
  future work. User deferred further silhouette changes.
- Benchmark cleanup detected an automatic workspace save on opening the real
  file. Molecular state/history and embedded snapshot equal its existing
  November 24 immutable main revision; the byte encoding was rewritten.
  Harness now blocks workspace saves; repeated app inspection blocked one
  request and preserved SHA256. Evidence: source-audit.json alongside results.

- Validation: **84 focused frontend tests**, **12 backend tests**, native preview
  UI/camera/export handoff, Appearance profile controls, native EM export, and
  WebGL/WebGPU preview/image/video/cache regression all passed; `just lint`
  passed. Four 1280×720 native-browser benchmarks and read-only full-app
  inspection completed. The first multi-file browser invocation selected three
  workers; stopped it and completed the remaining render regression with one
  worker. Temporary worker/browser/report artifacts were cleaned and checked;
  the live viewer credential remains untouched. Task `main.js` LOC delta: **0**.
  Broader regression debt (including existing ISSUE-179) is not cleared.
  Memory lint reports an unrelated missing occupancy-cloud index entry and
  22 size warnings; that broader hygiene check is not a pass.


## PHOTO-TRACE-DENOISE-20261125 — Raw Monte Carlo grain in preview and exports

**Goal audit 2026-12-05 — DENOISING IMPLEMENTED; FULL-SCENE VISUAL REVIEW OPEN. The recorded contour correction and raw/filtered comparison preserve narrow detail at some noise-cost tradeoff. MV-TRACE-DENOISE remains full Plasmonic review; neither the small-fixture SSIM nor motion FPS establishes final-quality acceptance. No filter thresholds or visual goldens changed; future review should retain raw samples, contour contrast and foreground error.**

- **Contour follow-up (2026-11-25):** user reported missing silhouette lines.
  Reproduced 79.5% contrast loss on weak one-pixel contours. Both filter passes
  now guide on raw samples, and a bounded local restoration protects connected
  narrow/curved detail while rejecting isolated noise. Expanded contour tests
  retain 99.2% contrast; raw alpha and full/tiled output agree exactly. FigurePass
  outlines already run after denoising, so no compositor reordering was needed.
  Native reflector SSIM rises to 0.8149; some noise reduction is traded for detail
  (HDR RMSE 0.3100 versus previous filter 0.3071, raw 0.3221). Motion remains
  about 15 FPS. Full Plasmonic visual review remains pending.
- **Implemented:** shared GPU spatial filter with log-HDR/color/alpha edge
  stopping, immediate raw comparison without restarting rays, raw diagnostics,
  profile persistence and six-pixel export halos. Preview reuse is filtered once;
  WebGL/WebGPU/OptiX share the export compositor. Errors report raster fallback.
- **Evidence:** native reflective-fixture 32-sample HDR RMSE improves 4.66% versus
  a finite 128-sample reference, SSIM 0.7742→0.8033; motion retains 15 traced FPS
  at adaptive 1259×708. Compressed-color-only weighting was rejected because it
  blurred bright reflections and worsened HDR error; log luminance protects them.
- **Limits:** spatial filtering can soften fine details and leaves residual
  highlight noise. No temporal/geometry-guided or neural reconstruction. Full
  Plasmonic review remains MV-TRACE-DENOISE. Also restored the previously omitted
  interactive-tracing profile setter while wiring denoise persistence.


## PHOTO-TRACE-THROUGHPUT-20261125 — Completed work waits on timing statistics

**Goal audit 2026-12-05 — THROUGHPUT FIX RETAINED; INITIAL BUILD COST SEPARATE. Current engine selects SAH with four-triangle leaves, while focused scheduler checks passed. Historical readiness/query/metric evidence supports the bounded correction, not a fresh GPU throughput measurement. Keep cold preparation and completed-sample accounting explicit; queued work is not completed tracing.**

- GPU fences could report completion while delayed timestamp availability still
  forced `ready()` false. Separate query collection from readiness using a bounded
  ring, retain one fenced work batch, and tune a bounded 12 ms batch target.
- Our direct BVH worker had silently used CENTER splitting, unlike the upstream
  tracer's SAH builder. Benchmark alternatives; select SAH/four-triangle leaves
  for repeated tracing and retain the existing update/refit paths. Dense initial
  preparation is slower, so measure and report it independently of sampling.
- The faster readiness path exposed a metrics race: completion between the first
  frame poll and a view reset could go uncounted. Credit completed samples once
  before reset/submission without treating queued work as completed.
- Native quality metrics and performance evidence are recorded in the fix log.

## PHOTO-TRACE-SCHEDULING-20261125 — Motion restarts and misleading display FPS

**Goal audit 2026-12-05 — SCHEDULER FIX RECONFIRMED IN SOFTWARE; DENSE TARGET OPEN. Five schedule tests passed in this batch. The documented 15 traced FPS is a bare-metal fixture result, not full Plasmonic or final-quality evidence. Future acceptance must count GPU-completed frames during motion and separate adaptive from final resolution; no hardware timing was generated here.**

- Camera and camera-pinned light changes previously invalidated the complete
  tracing snapshot, reverting to raster until 200 ms of stillness. A 60 FPS
  display could therefore complete zero traced frames during movement.
- Added separate GPU-completed tracing metrics and adaptive-resolution camera
  updates retaining scene resources. Still/export resolution remains unchanged.
- Instrumentation also exposed repeated readiness polls resetting GPU-tuned
  batch sizes to two tiles; retain those measurements until the next timed batch.
  Opaque output avoids alpha compositing; transparent output reads the latest
  ping-pong target rather than a fixed slot that lags on even samples.
- Native RTX benchmark reaches 15 traced FPS on the bare-metal fixture. Dense
  geometry and full Plasmonic qualification are distinct from that result.

## PHOTO-TRACE-SPECKLES-20261125 — Persistent speckles at completed sample count

**Goal audit 2026-12-05 — SAMPLER FIX CONFIRMED BY SOURCE; VISUAL REVIEW RETAINED. Current WebGL engine selects the supported frame-seeded PCG path instead of the mismatched texture sampler. The historical spatial-noise regression is stronger than colored-pixel presence, but full Plasmonic hardware review remains MV-EM-TRACE. No new convergence samples or reference images were generated.**

- User screenshot shows colored strands heavily speckled at 128/128 samples.
  The bundled WebGL sampler's texture dimensions are transposed relative to its
  shader indexing. With our 5+5 bounces, `rand(15)` is out of bounds; reflection
  branch selection stays fixed per pixel instead of varying between samples.
- Select the supported frame-seeded PCG sampler for live/WebGL rendering. Keep
  sample count, geometry, materials, lighting, scheduler and export reuse intact.
  Independent WebGPU and OptiX sampling is unchanged. Real-browser convergence
  regression measures spatial noise rather than only checking colored pixels.
  Full Plasmonic hardware review remains MV-EM-TRACE.

## PHOTO-TRACE-GEOMETRY-20261125 — Tracing restarts before atomistic loading completes

**Goal audit 2026-12-05 — GEOMETRY READINESS FIX RECONFIRMED. Three geometry-load tests passed in the 26-test run, supporting explicit ownership/revision handling rather than a quiet-time guess. Obsolete/failed work must release ownership and late builds must not publish. The actual dense-load/browser acceptance below remains historical; no molecular model or renderer session was created.**

- The live preview inferred readiness from 200 ms without a fingerprint change.
  Fetch/reconstruction pauses could satisfy this while geometry was still absent
  or provisional; subsequent mesh/material installation interrupted tracing again.
- Explicit geometry ownership now holds tracing through native/selected-region
  loads, assembly instances and representation listeners' simulation-coordinate
  waits. Obsolete/failed/cancelled work releases safely; a load revision rejects
  late tracer builds. Ready preview pixels cannot be reused during a load.
- Appearance synchronizes newly installed materials and bounds before the final
  snapshot, avoiding its periodic refresh invalidating that new trace. The live
  status explains the wait and tracing remains enabled for automatic resumption.

## PHOTO-WEBGPU-TILES-20261125 — Export appears vertically wrapped

**Goal audit 2026-12-05 — TILE ORIENTATION FIX RETAINED FROM SPATIAL REGRESSION EVIDENCE. The documented marker/seam/six-tile browser checks support owned-quad UV correction rather than camera-offset changes. This batch did not run a WebGPU export. Preserve separate row-conversion and dependency isolation; MV-EM-TRACE full hardware quality remains open. A new report should retain exact dimensions and tile-boundary markers.**

- User image `nadoc-figure-2560x1271 (1).png` splits particles between the top
  and bottom edges. A spatial browser regression reproduced upside-down single
  tiles and six-tile output with a black seam through a continuous center bar.
- Cause: `QuadMesh` has top-origin UVs, but the tracer's display material already
  flips top-down storage assuming bottom-origin UVs. This reverses each tile,
  independently of its correct camera offset and final canvas placement.
- Fix: normalize an owned WebGPU quad's UVs to match the tracer's display path;
  retain the separate WebGPU → WebGL row conversion and dependency isolation.
  No hardware budget, queue, scientific data or saved-document changes.
- Earlier small optical tests only counted colored pixels; the new regression
  asserts marker positions, seam continuity and six-tile coverage at the reported
  export size. Full Plasmonic hardware quality review remains MV-EM-TRACE.

## PHOTO-TRACE-REUSE-20261125 — Locked controls, discarded samples and silent rendering

**Goal audit 2026-12-05 — REUSE/ERROR HANDLING RECONFIRMED; QUALITY REVIEW OPEN. Reuse, output, limits and errors suites passed 17 tests (1.96 s). Exact completed-pixel reuse still requires matching scene/camera/settings/backend/dimensions; overlays must be freshly composited. These checks do not qualify full-scene performance or MV-EM-TRACE appearance, and no rendered output was created.**

- Advanced controls were disabled with tracing off, forcing an unnecessary render
  before users could choose quality/backend. They now remain editable.
- Export previously destroyed the preview and accumulated every image afresh.
  Exact completed WebGL previews can now supply their linear pixels; a bounded
  last-export cache avoids repeated rays for unchanged output across all backends.
  Camera, field/scene, settings, dimensions and backend mismatches reject reuse;
  annotations/insets are freshly composited. Changed frames retain geometry reuse.
- The image button had no progress UI, video counted only finished frames, and
  OptiX discarded intermediate native status. Image export now owns the standard
  cancellable popup; tile/sample counts and preparation/encoding stages feed it.
  Video reports tracing inside the active frame. OptiX reports operation-scoped
  native status and ignores stale prior-frame progress. Unknown totals are not
  assigned guessed percentages. Full-scene quality/performance remains MV-EM-TRACE.


## PHOTO-TRACE-CAPACITY-20261125 — Fixed geometry and upload limits reject capable hardware

**Goal audit 2026-12-05 — CAPACITY POLICY FIX RECONFIRMED. Three resource-limit tests passed in the 17-test batch. Current admission is hardware/resource bounded rather than the old arbitrary triangle/upload cutoffs; browser free VRAM still cannot be guaranteed. Do not reduce geometry to hide allocation failures or treat successful admission as proof a scene fits. No hardware allocation benchmark was run.**

- **Confirmed trigger:** user’s OptiX scene and atomistic preview both fail the
  shared snapshot’s fixed three-million-triangle check before GPU allocation.
  The native worker repeats that cap and the upload path separately caps 128 MiB.
- **Change:** remove those policy cutoffs. WebGL checks actual packed texture
  dimensions and built BVH size against device limits. WebGPU requests adapter
  buffer/texture limits and checks packed buffers, with scoped GPU errors.
  Native uploads stream to owned scratch and use current OS/container RAM and
  scratch capacity. All visible atoms/emitters remain; allocation errors surface.
- **Limits:** no reliable free-VRAM query in browsers; memory fit cannot be
  guaranteed. 32-bit indexing and API buffer/texture limits still apply. Frame
  tile/sample bounds and single-native-export admission remain workload controls.


## PHOTO-TRACE-RESOLUTION-20261125 — Enlarged low-resolution preview (fixed)

**Goal audit 2026-12-05 — DRAWING-BUFFER FIX CONFIRMED BY SOURCE. Preview uses renderer.getDrawingBufferSize, preserving DPR-sized output rather than the former 1024-edge downscale. Historical resize/fallback checks remain the visual evidence; this batch did not resize a live browser. Adaptive motion resolution from later scheduling work is a distinct intentional mode, not a return to hidden stationary downscaling.**

- **Cause:** a 1024-pixel longest-edge cap rendered the observed 1882×1185
  viewport at approximately 1024×645. More samples could not recover the missing
  spatial detail. No depth-of-field blur is enabled.
- **Fix:** trace actual drawing-buffer pixels (including DPR); bound tile size
  instead of downscaling the image. Report a hardware limit with raster fallback
  if the viewport exceeds maximum target dimensions.
- **Evidence:** DPR-sized 3764×2370 regression, hardware-limit fallback, and real
  1280×64→2560×64 browser resize with target dimensions and retained-engine
  tile resizing verified.

## PHOTO-TRACE-FETCH-20261125 — Unlocalized export network error (diagnostics fixed; original cause unconfirmed)

**Goal audit 2026-12-05 — PARTIAL — DIAGNOSTICS FIXED; ORIGINAL NETWORK CAUSE OPEN. Current error tests passed, but generic backend success never established the original failure cause. The historical 128 MiB early-refusal paragraph is superseded by later capacity/chunk-upload fixes, and bounded upload retries cover lost acknowledgements without replaying render requests. Windows/WSL intermittency remains a separate reproduction task with stage-specific evidence.**

- User reported “Failed to fetch”; requested verification of all export backends.
- WebGL, WebGPU and native OptiX successfully exported generic instanced geometry
  with EM emitters; changed colors and retained sessions were checked. No network
  request failed in those runs. This does not establish the original cause.
- Export failures now include backend/stage and preserve their cause. Native
  HTTP errors retain status/detail; uploads exceeding 128 MiB fail before sending
  rather than risking an early server rejection during a large upload. No
  automatic renderer fallback, duplicate render retry or emitter thinning.
- Exact Plasmonic/high-resolution failure remains pending reproduction; see
  MV-EM-TRACE. Distinguish browser module loading, EM-result fetching and native
  transport instead of inferring a GPU or backend queue fault from the old text.


## PHOTO-TRACE-INPUT-20261125 — Status refresh overwrites unfinished sample input (fixed)

**Goal audit 2026-12-05 — INPUT DRAFT FIX RETAINED FROM RECORDED UI/BROWSER EVIDENCE. The 59-case and real-panel typing/layout result below supports preserving unfinished values across status ticks. No new input/browser test ran in this batch. Keep draft stepping separate from committed 1–512 validation; reopen with focus/blur timing and status updates if digits are lost.**

- **Cause:** the panel calls trace-control sync every 500 ms, replacing typed
  digits with the saved sample target before the user finishes entering it.
- **Fix:** retain a draft until blur/Enter. Custom up/down buttons and keyboard
  arrows step powers of two without committing; clamp committed values to 1–512.
  Move Advanced explanations into hover tooltips and widen label columns.
- **Validation:** 59 focused UI tests and a real Appearance-panel browser flow
  pass, including typing across multiple status ticks and layout at 280 px.


## PHOTO-TRACE-SCHEDULE-20261125 — Single-tile pacing and repeated setup (fixed)

**Goal audit 2026-12-05 — SCHEDULER/ENGINE REUSE FIX RETAINED. The scheduler suite passed five tests in the preceding audit batch, and current reuse tests passed here. Historical browser build/refit diagnostics remain separate from actual GPU throughput qualification. Preserve completion backpressure, cancellation cleanup and exact sample targets rather than equating queued tiles with work done.**

- **Cause:** one trace tile per animation tick tied convergence to display pacing;
  every exported frame rebuilt the renderer, BVH and studio environment.
- **Fix:** timer-sized bounded batches with GPU fences; persistent export engine,
  stable-connectivity BVH reuse/refit and periodic rebuild. Explicit cancellation
  waits for native cleanup; WebGPU workers observe abort while building.
- **Evidence:** browser diagnostics show one build/environment capture across
  color updates, then a refit for moved points. Scheduler tests cover completion
  backpressure, timing adaptation and exact sample targets.

## OPTIX-COLOR-20261125 — Native exports contained only background (fixed)

**Goal audit 2026-12-05 — NATIVE ATTRIBUTE FIX CONFIRMED BY SOURCE. Current worker writes and reads explicit nadoc_color/nadoc_emission corner attributes, avoiding the reserved Blender name. Historical raw/final-pixel CPU/OptiX results remain the execution evidence; no renderer or native export ran here. Unknown native material differences remain separate from this missing-alpha fix.**

- **Cause:** Blender's reserved `color` attribute name yielded zero shader alpha
  even when uploaded alpha was one. Reproduced with CPU Cycles and OptiX.
- **Fix:** use explicit `nadoc_color` / `nadoc_emission` corner attributes.
- **Evidence:** native RTX 2080 SUPER export now renders red and then blue EM
  fields through the same worker; raw linear data and final PNG pixels checked.
  Native request teardown awaits owned worker/scratch cleanup; regression covers
  runtime and OS errors, bounded admission, process reuse and explicit failure.


## PHOTO-TRACE-RELOAD-20261125 — First lazy tracer load reloads the editor (fixed)

**Goal audit 2026-12-05 — PREBUNDLE FIX CONFIRMED BY SOURCE. Current Vite optimizeDeps includes three-gpu-pathtracer and excludes the BVH worker entry from ordinary dependency handling. This matches the recorded activation/build correction while retaining lazy tracer import. No new dev-server activation or production build was run; report any recurrence with dependency-discovery/reload logs.**

- **Evidence:** activating GPU tracing in the browser fixture triggered Vite's
  newly-discovered dependency reload; the current view disappeared.
- **Fix:** prebundle `three-gpu-pathtracer` and leave the BVH worker entry under
  Vite's worker transform. The actual tracer remains lazily imported.
- **Validation:** subsequent GPU browser activation/render/export/off passes;
  production build includes the separate tracer and worker chunks.

## EM-GIF-20261125 — Reused video palette loses new field colors (fixed)

**Goal audit 2026-12-05 — PER-FRAME EM PALETTE FIX CONFIRMED BY SOURCE. Current GIF capture re-quantizes whenever a visible populated EM field is present, while retaining periodic quantization otherwise. Historical render/decode comparison remains evidence for recovered blue pixels. No GIF was generated here; 256-color fidelity and extra encoding cost remain inherent limitations.**

- **Trigger:** export red → blue EM fields through Appearance GIF capture.
- **Cause:** the encoder reused its first palette for twelve frames. Blue dots
  were present in the rendered frame but disappeared after GIF decoding.
- **Fix:** refresh the GIF palette each frame when a populated EM cloud is
  visible, in both Appearance and editor exporters. Retain ordinary periodic
  quantization for videos without EM. This costs more GIF encoding work but
  preserves newly appearing hues; GIF remains limited to 256 colors per frame.
- **Validation:** browser render/decode comparison reproduced zero blue pixels
  before the fix and 184 after it in the optical fixture; per-frame palette
  regression, Appearance PNG workflow and 170 focused frontend tests pass.


## ISSUE-267 — EM counts resident frames and stalls during trajectory playback (2026-11-24)

**Goal audit 2026-12-05 — CLOSED / RETAINED REPORT INSPECTED.** The cited em-
playback-20261124/report.md is present and explicitly limits the 794-to-23 ms comparison to
response preparation, the 2.1 ms result to a field-only software-WebGL view, and the
21-field estimate to the unchanged memory allowance. It records 194 frontend/six API tests
and the real-EM workflow, while retaining the assembly smoke failure. Keep closure for
extraction/delivery/cancellation; no full Run1 FPS or fresh benchmark is claimed.

- **Cause:** sparse trajectory arrays were enumerated only over resident pages;
  the confirmation count and submitted analysis grew as streaming progressed.
  Every playback advance also invalidated look-ahead and aborted demand. Large
  adaptive fields incurred recursive FastAPI conversion on the event loop.
- **Fix:** count the full selected trajectory; collect missing pages without
  changing display or rebuilding DNA meshes. Preserve in-flight playback reads,
  retain priority paused seeks, serialize NumPy directly in a thread, and store
  compact float64 fields/byte masks under the existing memory allowance.
- **Evidence:** on a saved Plasmonic field, app-default response preparation
  median 794 → 23 ms; cache estimate six → 21 fields. Field-only software-WebGL
  cached display ~2.1 ms. These are component timings, not full Run1 FPS.
- **Validation:** 194 focused frontend tests, six API tests and the real-EM app
  workflow pass. Read-only timings and limitations are recorded in
  `.development-artifacts/em-playback-20261124/report.md`.


## ISSUE-266 — Representation change cancels foreground trajectory load (2026-11-24)

**Goal audit 2026-12-05 — CLOSED / CURRENT REGRESSION PASS.** trajectory_downloads.js
increments foreground ownership until settlement; retain() preserves entries with foreground
readers, while explicit cancellation still aborts. All six focused download tests passed
today. This verifies the ownership fix without claiming a new real-EM app run or molecular
change.

- **Cause:** the representation-change listener rebuilds Animation controls, which
  prunes its trajectory cache. Empty animation retention also aborted an active
  simulation visualization page download, producing “cancelled” and resetting
  the trajectory radio before EM analysis could start. Browser abort-stack evidence
  traced this through animation_panel → trajectory_keyframes → trajectory_downloads.
- **Fix:** foreground page reads hold retention leases until settled. Animation
  pruning preserves them; explicit cancellation still aborts them. No rendering
  or molecular geometry changes.
- **Validation:** focused download ownership regression and shared display tests;
  running-app EM trajectory workflow exercises the representation transition.

## ISSUE-265 — EM panel hides default-shell rejection (2026-11-24)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED ERROR RECOVERY.** em_analysis.js
supplies onError, retains the rejection, exposes the explicit bare retry for overlapping
shells and handles its button separately. The default-shell rejection is therefore not
silently converted into a bare calculation. Retain recorded eight-panel/ten-shell and app
acceptance; the stated gap/clearance is a historical specimen measurement, not a newly
measured current design.

- **Cause:** the shared API client returns null after HTTP rejection and supplies
  details through `onError`. EM omitted that callback and replaced the actual
  overlap rejection with “No EM result returned”. Default 20-nt shells require
  13.65 nm clearance; the current Plasmonic part has a 4.55 nm metal gap.
- **Fix:** retain rejection details, report actual gap and required shell clearance,
  and offer explicit bare-mode recalculation for overlapping shells. Defaults
  remain full coverage; no automatic shell clipping or molecular edits.
- **Validation:** eight panel tests and ten backend shell tests pass. The isolated
  browser verified untouched defaults reject with the actual explanation, explicit
  bare-mode recovery computes a map, and coated recalculation/cleanup still work.
  Source design hash unchanged; temporary root verified removed.


## ISSUE-264 — Assembly-exit smoke waits for an absent optional popup (2026-11-24)

**Goal audit 2026-12-05 — STALE ORIGINAL STATUS / RELATED HELPER STILL ACTIONABLE.**
_overlayRects now uses evaluateAll over existing visible nodes, avoiding the missing-popup
locator wait. This is the same corrected setup defect as November 27 ISSUE-276, already
reconciled in the initial ten. Do not count it as a new resolution. A separate
clickEmptyAssemblySpace helper still calls boundingBox() on .tool-popup:visible and catches
only after waiting; inspect/fix that optional-overlay path with a bounded browser
regression. The raycast-scan timeout remains separate, tracked by November 26 ISSUE-268 and
November 23 ISSUE-266. No full smoke pass is claimed.

- **Evidence:** `_overlayRects` in `frontend/e2e/helpers/scene_harness.js`
  calls `locator('.tool-popup:visible').boundingBox()` with no existence check.
  With no popup open, the assembly setup waits until the 60-second test timeout,
  before reaching the assembly-exit assertion. Observed during the nanoparticle
  attachment smoke run; the focused attachment browser workflow passes.
- **Status:** open test-harness defect; timeout/guards unchanged.

## ISSUE-263 — Repaired Plasmonic part cannot save against workspace revision (2026-11-24)

**Goal audit 2026-12-05 — CLOSED HISTORICAL REPAIR / DESTINATION GUARD PRESENT.**
scripts/agent_structure_guard.py checks an existing destination branch head against the
published portable head and refuses mismatches. The cited workspace-reconciliation.json
exists and reports 24 commands, verified status, physical-reference checking and no recovery
snapshots. This supports the recorded repair; it is not a fresh audit of the current part or
workspace branch. No file was republished and no revision history was changed.

- **Cause:** agent publication used an isolated revision store, leaving the
  portable file head different from the existing workspace branch. Save correctly
  rejected `branch_diverged`; this was not backend queue overload.
- **Fix:** independently audited the 24-command repair, confirmed identical
  authored state to the workspace parent, committed it as a child of that parent,
  and republished through the structure guard. Prior revision is preserved.
- **Prevention:** publication rejects a mismatched existing destination head.
  Regression test passes; repeated save preparation of the reopened real part
  passes. Receipt: `.development-artifacts/np-history/workspace-reconciliation.json`.

## ISSUE-270 — Autosave invalidates a ready Corner candidate (2026-11-23)

**Goal audit 2026-12-05 — CLOSED / CURRENT REGRESSION PASS.** corner_tool.js acquires the
shared save hold before proceeding, waits for ready, and releases it on close/reset. The
11-test tool suite passed today, including in-flight-save draining and reset during a
pending hold. Keep backend source/revision policy checks intact; prior native
save/reopen/replay acceptance remains historical.

- **Evidence:** a native bundle followed immediately by preview/Apply failed
  because its pending workspace save advanced the source revision during the
  preview. The strict publication guard correctly refused the stale result.
- **Fix:** reuse the shared feature-editor save hold. Drain in-flight save
  acknowledgements before capturing Corner inputs; defer subsequent saves until
  Apply, Cancel, disposal or document reset. Keep all backend revision, source,
  session and policy checks. Surface the native refusal detail in the popup.
- **Validation:** save-drain and cancellation lifecycle tests pass. Native app
  save/reopen, delete/revert, undo and independent recipe verification pass.

## ISSUE-269 — Corner axis extends through removed duplex stations (2026-11-23)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED OCCUPIED SEGMENTS.** helix_renderer.js
selects segmented rendering for curved axes whenever segments.length is greater than zero,
covering the single occupied interval rather than only multiple segments. This matches the
reported rendering defect without modifying indexed paths or molecular coordinates. Retain
recorded cropped-interval and 6HB/square app acceptance; no current app render was
inspected.

- **Cause:** curved helices with exactly one occupied domain used the entire
  indexed helix path. Corner retains that path for frame evaluation but trims
  strand domains, so a full-path tube drew the removed continuation.
- **Fix:** use the existing domain-segment axis renderer for a single occupied
  interval too. Preserve the indexed paths, topology and approved molecular
  coordinates. Deformation interpolation continues to use segment endpoints.
- **Validation:** targeted renderer regression covers both incoming and outgoing
  cropped intervals. The 6HB and flat 1×8 square app checks assert every visible
  axis segment belongs to an occupied domain; both applied views were inspected.

## ISSUE-268 — Apply recalculates an already completed Corner preview (2026-11-23)

**Goal audit 2026-12-05 — CLOSED HANDOFF SCOPE / COLD PREVIEW STILL OPEN.**
corner_prepared.py retains real evaluated candidates with four-entry, 96 MiB and 900-second
limits; routes_corner.py accepts preview_token and preserves source/revision refusal paths.
The recorded response timings and multi-second paint timings are distinct. Keep the
candidate reuse closure, with the 1–2 s cold Full-preview target tracked separately under
November 23 ISSUE-264. No retained candidate was generated or committed in this audit.

- **Cause:** ready previews discarded the native candidate and supplied only
  display data. Apply generated another command identity, reran construction
  (or history replay), and projected both Full and undeformed geometry again.
- **Fix:** bounded server retention of the real recorded/replayed candidate,
  validation and complete display projections. The Full and undeformed projections
  run concurrently in two bounded, cancellable numerical workers per preview;
  their existing providers and limits are unchanged. Ready carries a single-use token;
  Apply checks parameters, feature identity, document/session, revision and host
  policy, then publishes through the normal undoable replacement transaction.
  No snapshot feature, molecular override or invented history is introduced.
- **Bounds:** four retained results, 96 MiB serialized total, 15-minute lifetime,
  latest ready result per document. Missing/stale tokens refuse with 409 rather
  than silently recomputing. API callers without a preview retain direct authoring.
- **Validation:** exact preview/commit/canonical-response equality, refusal/ownership,
  native replay, undo/redo and saved/reopened history checks pass. In the 6HB and
  square app runs, Apply response headers arrived in 0.38–0.82 s; the complete
  software-rendered scene appeared in 4.3–5.1 s. Edits took 2.8–5.3 s to paint.
  No numerical work repeats on Apply. Initial Full preview still takes roughly
  16–22 s; the 1–2 s target remains open under ISSUE-264.

## ISSUE-267 — Read-only smoke fixture leaves a revision cache (2026-11-23)

**Goal audit 2026-12-05 — OPEN / TEST-ARTIFACT OWNERSHIP REVIEW.** Current global-
teardown.js gathers revision-store IDs from prefixed test files and deletes only stores
proved test-owned. That protects user projects but does not supply before/after ownership
tracking for the unprefixed read-only fixture. The retained preview-reuse-smoke.log confirms
manual removal of two verified new snapshots for that historical run. Next: track newly
created fixture stores in the isolated run and clean only proven new ownership; never delete
a pre-existing project by matching ID.

- **Evidence:** in a fresh isolated workspace with zero revision snapshots, the
  renderer smoke test loads `Examples/2hb_xover_val.nadoc` and leaves two snapshots
  under project `f16cfa15-b59d-4aef-803d-ab03872b6d24`. Their original `Bundle`
  name correctly prevents prefix-only global teardown from deleting them.
- **Disposition:** verified both snapshots belong to that exact read-only fixture
  and removed only this newly-created isolated store after the run. The source
  file and main workspace were unchanged. Both isolated workspaces finish with
  zero snapshots, test parts, sessions, bridge keys or reports. Future smoke
  runs need explicit before/after ownership tracking for this fixture cache;
  never delete a pre-existing user project merely because its ID matches.

## ISSUE-266 — Assembly-exit smoke fixture times out before exit (2026-11-23)

**Goal audit 2026-12-05 — OPEN / RELATED SMOKE INVESTIGATION.** The retained preview-reuse-
smoke.log confirms 26 passed, two skipped, one failure before the exit assertion. Current
_overlayRects has since been corrected, while assemblyInstanceCandidates still performs the
real canvas raycast scan. Link to the canonical November 26 ISSUE-268 investigation and
distinguish the optional-popup fix from unresolved scan/readiness behavior. Next: isolate
fixture readiness and pick cost under unchanged timeout/guards; no new smoke run was made.

- **Corner Apply follow-up:** same fixture timeout at `scene_harness.js:434`;
  smoke again reports 26 passed / 2 skipped / 1 failed. Evidence:
  `.development-artifacts/corner-tool-audit/preview-reuse-smoke.log`.

- **Evidence:** the 60-second limit expires in `assemblyInstanceCandidates` at
  `frontend/e2e/helpers/scene_harness.js:434`, while `loadAssemblyWithParts` is
  preparing the fixture. Reproduced in the integrated Corner tree and a clean,
  untouched `afbc311c` worktree, with a single worker and unchanged timeout.
- **Status:** existing upstream/environment failure; cause not established.
  The full smoke run had 26 passes, 2 skips and this one failure. The exit action
  is not reached, so this is not a verified assembly-exit pass. No timeout,
  test guard or upstream application code was changed to hide it.
- **Evidence logs:** `.development-artifacts/corner-tool-audit/integrated-smoke.log`,
  `integrated-assembly-exit-retry.log`, and `upstream-assembly-exit.log`.

## ISSUE-265 — Corner and measured extension slabs recursively rebuild atoms (2026-11-23)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED INTERNAL GUARD.**
corner_seam_placement.py requests _corner_seams=False and extension_slabs=False for its
internal endpoint query. This matches the recursion prevention while leaving ordinary Full
projection separate. Retain the recorded bounded reproduction and reopened replay checks; no
molecular extension was authored, replayed or promoted here.

- **Cause:** upstream extension slabs now derive from completed atoms. Corner's
  endpoint-only internal geometry query also requested those slabs, recursively
  re-entering the same atom builder after a native extension was added.
- **Fix:** disable extension-slab projection only for that internal endpoint
  query, alongside the existing Corner recursion guard. Ordinary Full rendering
  still derives extension slabs from the completed model.
- **Validation:** native bundle → Corner → terminal extension reproduces the
  recursive call with a bounded assertion. The regression also checks finite
  slabs, unchanged authoring state and independent reopened-command replay.
  The regression, reopened replay and ordinary extension-slab checks pass.

## ISSUE-264 — Corner progress buffered and cold Full fit too slow in the app (2026-11-23)

**Goal audit 2026-12-05 — PARTIAL / COLD LATENCY REVIEW.** corner_preview_stream.py still
sends Content-Encoding: identity, avoiding gzip buffering. The entry itself records cold
browser previews around 16–19 seconds after optimization, far above the requested 1–2
seconds; earlier pre-provider timings in adjacent entries are not current acceptance. Keep
progress/cancellation corrected and Full latency open. Next: measure the unchanged complete
cold path with canonical geometry/replay checks; no solver, timeout or frozen geometry
changes are authorized by this audit.

- **Latest optimization:** measured routing/recording at 0.15–0.30 s; molecular
  projection dominates. Preserve exact seed-cost arithmetic in a compiled helper,
  reuse closure offsets/branch membership, compile existing cross products, and
  avoid generic object introspection for scalar cache-charge leaves. Solver
  iterations/tolerances, geometry and memory limits are unchanged. Paired cold
  backend previews improve 13.30→10.13 s (6HB), 14.33→11.26 s (flat square);
  15° input changes improve 11.23→9.99 s and 15.19→12.27 s respectively.
  `scripts.benchmark_corner` provides native, in-memory reproduction. The
  requested 1–2 s target remains open.
- **Optimization validation:** 36 focused backend checks and both app flows
  pass, including frozen geometry, preview handoff and history edit. The square
  combined workflow reached its 240 s overall limit; an unchanged isolated rerun
  passes in 3.9 min. Cold server previews under the software-rendered browser
  remain 15.85 s / 18.93–19.17 s, so backend benchmark gains do not establish
  equal end-to-end gains. All test artifacts were cleaned after both runs.
- **Cause/evidence:** GZipMiddleware buffered the NDJSON guide/progress stream.
  Small L-BFGS-B fits also spawned a workstation-sized BLAS pool. First app
  attempts stayed at "Preparing cylinder preview" or exceeded the unchanged
  30-second readiness check. No browser console error was reported.
- **Changes:** explicit identity encoding streams observed work immediately;
  Corner numerical scopes use one BLAS thread, loading SciPy runtimes first.
  The provisional cylinder view now hides the detailed live DNA until Full is
  ready, with cancellation restoring it.
- **Status:** progress and responsive cancellation fixed. A disposable bounded
  worker isolates Full calculation from server work; exact arithmetic, scoped
  clash discovery, immutable fit setup reuse and numerical caching retain the
  frozen approved atoms. No geometry oracle or timeout was relaxed.
- **Validation:** six frozen/scoped-placement checks, exact numerical/clash
  oracles, worker cancellation/equivalence and stream checks pass. The 6HB app
  lifecycle and a separate delete/revert/save/reopen/replay test pass. All four
  representative app cases pass; 174 backend and 114 frontend checks pass. Observed cold server preview: 14.09 s 6HB,
  17.51 s square; parameter updates about 22–26 s including browser interaction.
  The cylinder guide passes its 2 s check. The requested 1–2 s Full-preview
  target remains open; physical simulation stability is not validated.


## ISSUE-263 — Corner edit progress reaches 100% before Full preview is ready (2026-11-23)

**Goal audit 2026-12-05 — CLOSED PROGRESS SCOPE / TIMING SEPARATE.** corner_history.py
defines four observed phases and explicitly treats seam work as part of rebuilding rather
than full completion. Its ETA remains approximate. This matches the reported contract fix;
the old pre-provider 2.160-second preview is not a current performance claim. Use November
23 ISSUE-264 for remaining latency work; no streamed app run was repeated.

- **Cause:** the edited Corner's seam counter was displayed as whole-preview
  completion, excluding later-feature replay, validation and Full projection.
- **Change:** count four observed phases, refine seam-phase progress using its
  work counter, and reserve 100% for completed projection. Report an approximate
  remaining-time estimate from elapsed work; no timer-driven progress.
- **Validation:** regression first reproduced the old progress contract. Two
  focused history/stream tests pass. The 1×8 square app flow passes monotonic
  streamed progress, ETA, actual number-control arrows, Apply, undo/redo and
  history edit. Before molecular-provider promotion, preview was ready in
  2.160 s / painted in 2.624 s; current timings are tracked in ISSUE-264.

## ISSUE-262 — Corner arrows snap instead of adding a full increment (2026-11-23)

**Goal audit 2026-12-05 — CLOSED / CURRENT REGRESSION PASS.** corner_popup.js refreshes
input.defaultValue from the entered value and adjusts the angle step origin while retaining
its lower bound. Six focused popup tests passed today; together with the tool/download
suites, 23 tests passed in 2.59 s. This verifies the number-control logic, not the
historical native app/geometry timing. Full-preview latency remains separate.

- **Cause:** native number controls use the original HTML value/minimum as
  their step origin. From 83 bp, Up produced 84 on HC or 88 on square.
- **Change:** anchor native steps to each valid entered value, including the
  linked nm field. Angle steps retain the nonnegative lower bound.
- **Validation:** regressions first reproduced both lattice failures; all 13
  focused popup, parameter and controller tests pass after the fix. The 6HB app
  test passes actual arrow keys, Full preview, Apply, undo/redo, edit, delete,
  and revert. Before molecular-provider promotion, preview was ready in
  1.945 s; current timings are tracked in ISSUE-264. Visual/artifact checks passed.

## ISSUE-261 — Native atomistic inserts use the wrong frame at Corner seams (2026-11-23)

**Goal audit 2026-12-05 — RETAIN APPROVED SCOPE / SCIENTIFIC RECEIPT REVIEW.** The Corner
audit directory is present with retained approval/app/worker logs; current
corner_seam_placement.py remains the scoped provider and part_corner_commands.py explicitly
recognizes versioned history. The original Current/Candidate comparison and its 53-phase
metrics must not be read as current production defects or a stability certificate. This
audit did not independently rerun phase geometries, frozen atoms or simulation stability.
Review the specific provider/diagnostic-scope receipts before extending its insert coverage;
no new molecular authorization or diagnostic exception is inferred.

- **Status:** geometry approved November 23; scoped production provider integrated and frozen regression checks pass.
- **Cause:** native inserts are built before deformation and transported through
  one endpoint's helix frame. Nonparallel Corner wedges need both final endpoint
  frames. The later terminal gamma adjustment can also reopen a closed bond.
- **Evidence:** same-topology 6HB/flat 1×8 square comparisons and all 53 HC/SQ
  2HB phase cases in `.development-artifacts/corner-tool-audit/`. Current has
  nonfinite atoms in 16 phases. Candidate has zero nonfinite atoms, contacts
  below the existing 0.08 nm threshold, or ring piercings; worst measured flexible
  junction bond is 0.192629 nm. This is not a stability/VDW-clearance certificate.
- **Review:** Help → geometry Review → Corner, also `?geometryReview=corner`.
  Complete native source recipes and a separate candidate evaluation process
  accompany Current/Candidate/displacement/defect panels and junction metrics.
  The user explicitly approved the demonstrated provider. Native atom construction
  and Full projection now consume it; cold preview performance remains under work.
- **Scope follow-up:** the diagnostic defers all insert construction, so it now
  rejects non-Corner insert records before patching or building atoms. A native
  Corner → user Join → inserted bases recipe independently replays and is then
  correctly refused by the candidate. Two focused scope/optimizer tests pass.
  This guard does not implement the scoped production adapter or change the
  demonstrated coordinates; the saved comparison is unchanged.

## ISSUE-260 — Corner miter extensions duplicate source endpoint/sequence ownership (2026-11-23)

**Goal audit 2026-12-05 — CLOSED VERSIONED TOPOLOGY SCOPE / QUALIFICATION RETAINED.**
corner_topology.py retains an explicit new_tip_sequences switch, assigns sequence fragments
by source station and treats new duplex bases as N; part_corner_commands.py preserves
supported historical versions rather than globally upgrading them. Retain the recorded
endpoint/sequence and reopened-process checks. No scaffold sequence or topology was
regenerated here; later version-4 routing work does not erase the version-1/2 compatibility
requirement.

- **Cause:** both wedges can occupy overlapping bp station ranges. The extended
  copy could claim an original nick endpoint, rejecting a natively routed
  scaffold, and could copy sequence belonging to the opposite source half.
- **Change:** original endpoints retain their original side of the recorded
  split. New command v3 assigns N to new tip bases; v1/v2 preserve their exact
  recorded sequence behavior. Existing true plane nicks retain separate termini.
- **Validation:** 29 routing/topology/command checks before the sequence fix;
  23 command/history/preview/topology checks and 9 frontend checks afterward.
  Native sequenced continuous-scaffold construction independently replays;
  crossover identities/stations are preserved. Both nicked and routed 6HB app
  flows pass preview, Apply, undo/redo and history edit; screenshots inspected.

## ISSUE-264 — Large-scene backbone rendering and native metadata assignment (2026-11-24)

**Goal audit 2026-12-05 — CLOSED SCOPED PERFORMANCE / VARIABILITY REVIEW.**
docs/desktop_large_scene.md is present and retains matched-camera measurements, byte-
identical compact packets and the slower 31 fps candidate trial. Its three-run medians
support the reported workstation improvement, not a universal 60 fps guarantee. It
explicitly reports unchanged opening and incomparable selection timings. Keep this closure
scoped to the renderer/metadata improvement; investigate trial variability separately if
reliable throughput is required. No new hardware benchmark was run.

[x] Desktop enables fast CG backbone spheres independently of atomistic flags;
photo mode substitutes ordinary spheres and restores original interactive meshes.
A bundled C++ integer domain-assignment kernel retains the existing NumPy fallback
and all molecular placement authorities. Matched-camera ttest medians: Full wide
30.2→59.9 fps, close 29.9→59.9; 68.4% fewer triangles. One candidate trial remained
near 31 fps and is retained. Warm compact preparation 27.35→21.10ms with identical
packet bytes. Opening stayed ~0.55s; no opening or selection speedup claimed.
Part click selection, assembly editing/save/reopen, photo/cancel and installed
normal lifecycle passed. 35 backend, 141 frontend, four host tests. Source files
unchanged, simulations not run. Details: `docs/desktop_large_scene.md`.
`main.js` task delta: 0 lines.

## ISSUE-263 — Applications-menu launch aborted by Ubuntu sandbox policy (2026-11-24)

**Goal audit 2026-12-05 — CLOSED RECORDED INSTALLATION / ENVIRONMENT REVIEW.**
docs/desktop_install.md records exact-executable userns policy and authenticated setup
without --no-sandbox or a global namespace relaxation. It explicitly warns that a different
install path needs its own rule and future acceptance must use the desktop launch context.
Retain the recorded workstation closure; current installed profile/application state was not
modified or revalidated. A future launch failure should first compare installation path,
applied rule and unconfined menu-launch logs.

[x] Initial installed tests inherited VS Code's AppArmor profile. GNOME's
unconfined launch denied Chromium user-namespace capabilities, then aborted at
the unconfigured SUID helper before NADOC logs existed. Installer now prepares
an exact-executable userns profile and authenticated setup script. Applied the
workstation profile through pkexec; kept the Chromium sandbox and global
namespace restriction enabled. Verified `gtk-launch nadoc` from the unconfined
user service manager, new backend ready and visible welcome window captured.
Five focused desktop tests and task lint pass. `main.js` delta: 0.

## ISSUE-262 — Desktop installation and delayed/end-on first display (2026-11-24)

**Goal audit 2026-12-05 — CLOSED RECORDED HOST SCOPE / LIMITS RETAINED.**
docs/desktop_install.md retains the 1.791-to-0.624 second three-sample opening comparison
and diagonal initial-view behavior. It also states cancellation cannot preempt synchronous
Python or mesh generation. Do not reinterpret cooperative cancellation as immediate
interruption or the measured median as a general latency bound. The native HC24/30-mer
publication is historical acceptance, not a new certificate issued by this audit.

[x] Added an Electron host with bundled Python, production static entry point,
workspace selection, capability-protected loopback server and owned shutdown.
Assembly opening delegates its workspace path directly to the existing import
command; the fixed 1.5s success delay is removed. Elongated end-on initial views
choose a diagonal fit, while manual Fit retains orientation. Cooperative Cancel
waits for active work and discards the document. HC24/30-mer native histories
were published and independently replayed. Installed opening median: 1.791s →
0.624s in three samples per frontend version on the same installed executable.
Focused tests and real installed editing/cancellation/shutdown passed. See
`docs/desktop_install.md` for evidence and scope. `main.js` task delta: +3 lines
(import, observer wiring, cancellation dependency wiring); behavior lives in modules.

## ISSUE-261 — Shared Git library with an external runtime workspace (2026-11-23)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / STORAGE CONTRACT REVIEW.**
workspace_location.py gives NADOC_WORKSPACE precedence, then resolves .nadoc-workspace and
refuses unavailable configured storage. shared_design_paths.py resolves only bounded Shared
Designs relocation records and binds source content; it explicitly cannot choose write
destinations. Retain the recorded trusted-link containment/listing tests and Library
acceptance; no workspace symlink, Archive document or job was moved here. Future smoke
cleanup must use the same runtime-root resolution, as tracked by the November 28 smoke
audit.

[x] Git cannot track Shared Designs beneath a symlinked checkout workspace.
Runtime storage now supports the ignored `.nadoc-workspace` directory link,
with `NADOC_WORKSPACE` precedence. The checkout keeps a real tracked workspace;
the external runtime links only Shared Designs back to it. Library listing,
path containment, identity scanning and assembly reference remapping recognize
that exact trusted link while rejecting arbitrary external links and escapes.
Existing Archive documents and jobs stay in place. Thirty-nine focused tests
pass; the live Library browser shows the Pointer through the new layout.
`main.js` task delta: 0 lines.

## ISSUE-260 — Scaffold sequence target overflows its dialog (2026-11-23)

**Goal audit 2026-12-05 — CLOSED CSS SCOPE / CURRENT COMPONENT CHECK.**
scaffold_sequence_target.css stacks the label and constrains width/min-width/max-width with
ellipsis and wrapping. Five focused component tests passed today, but those are not a new
visual-width or real-Pointer authoring check. Retain the recorded 1280/390 px negative-
control and native-endpoint acceptance; no source file or sequence was changed.

[x] The shared Assign Scaffold Sequence target select sized itself from long
imported strand identifiers, exceeding the small modal body. Scoped CSS now
stacks the label and constrains the select to its container with ellipsis.
The real Pointer browser flow reproduces overflow with the old layout as a
negative control, then checks containment at 1280 px and 390 px and applies
M13mp18 through the recorded endpoint. Screenshots visually inspected; no
console errors. Sixteen focused frontend tests and two Pointer backend tests
pass. Tests use complete-history copies in a disposable workspace, never save
to the user's source path. `main.js` task delta: 0 lines.

## ISSUE-259 — NAMD runner scheduling fixture intermittently sees a busy lease (2026-11-22)

**Goal audit 2026-12-05 — TEST ISOLATION / ROOT CAUSE UNCONFIRMED.** Current
test_md_runner_proceeds.py isolates NADOC_MEMORY_BUDGET_DIR and the foreground-demand
directory, but the reported failure occurs acquiring the preexisting analysis lease before
the task starts. A prior isolated pass cannot establish worker/process-state isolation.
Next: inspect lease ownership and teardown within a deterministic contention reproduction,
including cancellation, without mocking away WorkloadBusy or increasing budgets. This is
software scheduling coverage; no NAMD simulation is needed or authorized by the audit.

[ ] Occupancy archive FAST validation failed in
`test_analysis_contention_waits_cancellably_before_launch[False]` before its task
started: `analysis_activity_lease()` raised `WorkloadBusy`. All 20 runner tests
passed in an isolated retry (4.42 s). The fixture already sets a temporary memory
budget directory; background activity sharing process state is a hypothesis, not
an established cause. No runner or scheduling code changed for occupancy archival.
Evidence: `.development-artifacts/occupancy-archive-backend.log` and
`occupancy-archive-runner-retry.log`. Final FAST rerun passed all 21,110 tests. Investigate worker/background lease isolation.




## ISSUE-258 — NAMD row selection waits for full job-list refresh (2026-11-22)

**Goal audit 2026-12-05 — CLOSED / CURRENT SNAPSHOT REGRESSION PASS.**
md_jobs_panel.selectJob merges snapshotJobs before selection; md_selection_snapshot.js seeds
only absent NAMD records, preserving current panel records and rejecting other-engine
snapshots. Its three focused tests passed today. The cited gerling_job_selection_20261122
directory is absent here, so the stalled-request live browser claim was not independently
re-inspected. This fix does not bypass launch/artifact validation or clear the recorded
Create/Close smoke failures.

[x] Selecting Gerling R1 Alpine could leave a second spinning circle indefinitely.
The unified list had saved job metadata, but the NAMD panel awaited its separate
all-job status/provenance refresh before selecting a missing panel record. A stalled
`GET /md/jobs` reproduced the unselected row with `data-selection-pending` intact.
Pass the visible list snapshot to the panel, seed only missing NAMD records, and
preserve already-refreshed panel records. Include parents so production settings
remain available. Live status, artifact checks and launch validation still use their
ordinary paths; selection does not wait for them. No backend or simulation changes.
Regression covers an unresolved list request, parent settings, duplicate records,
and engine isolation. Evidence: `.development-artifacts/gerling_job_selection_20261122/`.
Validation: stalled-request live browser check passed; 404 focused tests passed.
Full frontend: 10,712 passed, 1 skipped; one outdated call assertion corrected
and verified by the focused rerun. Lint passed. Smoke: 22 passed, 2 skipped,
2 existing Create/Close Session failures. Temporary sessions/screenshots cleaned;
Gerling source checksum unchanged. Feature `main.js` LOC Δ: 0.


## ISSUE-234 — [x] VR build test captures background trajectory subprocess (2026-11-20)

**Goal audit 2026-12-05 — RESOLVED, FOCUSED TEST ISOLATION.** A new assertion
reproduced that patching routes_vr.subprocess.run also replaced the unrelated
standard-library launcher. The test now replaces only routes_vr's subprocess
binding with its local fake. Serial/viewer-only build, freshness reuse and .inc
rebuild checks remain intact, and the unchanged global launcher is asserted.
Red: 1 failed; green: 1 passed in 4.30 s. Production VR code and test guards are
unchanged. This removes the demonstrated shared-mock interference mechanism;
it is not a broad-suite pass or a general background-worker teardown claim.
Historical intake below is superseded for this exact test.

[ ] During hybrid benchmark FAST validation, `test_automatic_build_is_serial_and_viewer_only`
expected two mocked subprocess calls but captured a third from trajectory precompute.
The test patches the shared subprocess module while background analysis can run.
Isolated recheck passes (1 test); the broad-suite isolation defect remains open.
Historical logs were removed in the user-requested 2026-11-21 experiment cleanup;
the test counts and diagnosis remain in `docs/oxdna_hybrid_benchmark.md`.
Investigate background-worker teardown or a module-local subprocess dependency;
do not weaken the serial/viewer-only build assertion. No VR code changed here.

## ISSUE-257 — Attachment Apply leaves Move/Rotate open (2026-11-21)

**Goal audit 2026-12-05 — CLOSED / CURRENT TOOL REGRESSION PASS.** translate_rotate_tool.js
uses one confirmation path, guards duplicate attachment commits, awaits commit, verifies
document/selection ownership, detaches and then closes. Failures return without closing. All
63 focused tool tests passed today, including attachment Apply completion. This is current
software evidence; the historical gold browser save/history/closure check was not rerun.

- **Cause:** both the panel and tool button handlers committed directly through
  protein/nanoparticle gizmos, bypassing session confirmation and closure.
- **Change:** one shared Apply route resolves the active attachment controller,
  awaits commit, detaches, and closes the session. No-op Apply closes too; failed
  commits remain open, and duplicate in-flight Apply requests are ignored.
- **Validation:** 134 focused panel/tool/gizmo tests; gold browser regression
  checks the saved translation, single history entry, popup and gizmo closure.


## ISSUE-256 — Move/Rotate Clear selection retains its active cluster (2026-11-21)

**Goal audit 2026-12-05 — CLOSED / CURRENT TOOL REGRESSION PASS.** _clearToolSelection
awaits cancellation, checks the epoch and unchanged document/selection/session, then clears
and reactivates picking. Assembly, nucleotide and attachment paths retain their separate
selection handling. The 63-test translate_rotate_tool suite passed today. No JJ_Hinge app
gesture or molecular transform was performed; retain the recorded browser acceptance as
historical.

- **Cause:** the popup cleared canonical selection only; the independent tool target,
  pending transform and gizmo remained attached. Reported on JJ_Hinge after select → M → Clear.
- **Change:** route the explicit popup action through the tool's cancel/restore path,
  then clear canonical selection and rearm cluster picking. A superseding session,
  document or selection prevents a delayed cancel from rearming the old session.
  Ordinary deselection and assembly/attachment selection semantics are unchanged.
- **Validation:** focused tool/panel/subscription regressions; JJ_Hinge
  browser regression checks clear, disabled numeric fields, and selecting another cluster.


## ISSUE-255 — Completed remote progress retains stale-sync annotation (2026-11-20)

**Goal audit 2026-12-05 — OPEN / CONFIRMED COSMETIC SOFTWARE DEFECT.** snupi_progress.js
still appends last-known sync wording whenever progress_last_known is true, even after
completed status forces the step count to total. This directly matches the symptom; no
remote liveness inference is needed. Next: define terminal-and-collected suppression using
actual result-collection state, test active/disconnected versus terminal-collected cases,
and verify the completed-job label. Do not merely clear all stale flags for any terminal
job, since failed collection remains a different condition.

- **Status:** open cosmetic progress-label debt; completion and stage statuses remain correct.
- **Observed:** completed RunPod SNUPI job `a2b747c76d72` shows all stages Done and 60,000/60,000 steps, but its persisted progress receipt ages into “last known (sync unavailable)” after the pod has correctly been destroyed.
- **Next:** suppress transient sync-staleness wording for terminal, collected jobs while retaining it for genuinely active/disconnected jobs. Do not invent percentages or remote liveness.
- **Evidence:** live result review in `.development-artifacts/snupi-runpod-gpu-20261119/`; Coarse/trajectory rendering and provider selection pass. The inspected temporary screenshot is removed after review.


## ISSUE-254 — Large solver results exceed remote packaging timeout (2026-11-20)

**Goal audit 2026-12-05 — CLOSED PACKAGING SCOPE / HISTORICAL CAMPAIGN REVIEW.**
solver_cluster.py runs the results tar command with timeout=900, matching the bounded
packaging correction without changing compression or implicitly rerunning the solve. The
cited campaign directory exists; this audit did not re-evaluate its native 30-mer receipt or
current remote-volume contents. Retain recorded focused/native acceptance, and inspect the
result identity/collection receipt before any recovery action. No cloud pod, paid operation
or solver run was started.

- **Cause:** 30-mer CUDA solve `f404d25df60e` completed in 693.43 s, but compressing its multi-gigabyte native trajectory on RunPod network storage exceeded the fixed 120-second archive deadline. The failed collection automatically destroyed the pod ($0.6585); raw outputs remain on the existing volume.
- **Change:** bounded 900-second packaging window, preserving archive format/compression, provenance checks, staging and paid-lifetime watchdog. No simulation resubmission or fallback is implicit.
- **Validation:** 19 focused cluster tests pass, including modeled large-archive latency for both solvers and result-identity acceptance. A fresh normal 30-mer run verifies the revised collection path; campaign receipts live under `.development-artifacts/snupi-runpod-gpu-20261119/`.


## ISSUE-253 — Cold RunPod imports exceed solver preflight timeout (2026-11-20)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED PREFLIGHT.** solver_cluster.preflight
uses timeout=180 for the dependency command. memory/project_snupi_dynamics.md retains the
failed cold-import attempt and subsequent campaign scope, separately from packaging time.
Preserve dependency failure propagation and resource/watchdog limits. No remote preflight,
retry or paid operation was performed here.

- **Cause:** a valid managed Python environment on the persistent network volume exceeded the 30-second dependency-import check. The 10-mer job `53d8d2b83be8` failed before solving; its pod was automatically destroyed ($0.0521).
- **Change:** allow a bounded 180-second dependency check; missing dependencies still deny startup. No resource admission, scientific settings or watchdog limits changed. Correct the Clusters help text to describe automatic default SNUPI setup and optional CUDA acceleration.
- **Validation:** 19 solver-cluster checks pass, including cold-import tolerance and dependency-error propagation. Remote retry and larger campaign results are recorded in the SNUPI dynamics project memory.


## ISSUE-252 — FAST tests depend on ambient RAM and background subprocesses (2026-11-19)

**Goal audit 2026-12-05 — OPEN / TEST ISOLATION REVIEW.** tests/test_vr_tours.py still
patches tours.subprocess.Popen on the shared subprocess module in multiple cases, leaving
the documented cross-thread interception mechanism plausible. The separate VR build-budget
mock was isolated earlier in this goal, but that does not repair these tour mocks or mrDNA
ambient-RAM inputs. Next: use module-local process adapters and deterministic test-owned
admission inputs, then verify the reproducing test interaction. Keep production limits
unchanged and do not treat the later broad green run as isolation proof.

- **Status:** open test-isolation debt, observed during SNUPI acceleration validation; no production resource guard changed.
- **Repro/evidence:** `just test-smart` FAST, `.development-artifacts/snupi-gpu-implementation-20261119/test-smart.log`. Four mrDNA field/surface request tests received resource-admission HTTP 409 with only 1.71–1.89 GiB available against a 2.03 GiB estimate, rather than their expected validation/success status. The ligation tour test's mocked `Popen` also captured an unrelated background trajectory-precompute launch.
- **Isolation check:** all four mrDNA cases and all 20 parametrized tour launch cases pass when run separately; logs retained beside the broad run. This does not repair the cross-test interference. Suspected locations: request-test RAM fixtures and lifetime/ownership of trajectory-precompute threads versus process-launch mocks.
- **Next:** make test resource inputs deterministic and ensure background work is joined or scoped before unrelated launch assertions. Preserve production admission limits. The separate duplex-gesture failure remains ISSUE-235. The November 20 rerun passed all of these ambient-resource/background-process cases (21,247 passed overall); the underlying isolation debt remains open.

## ISSUE-251 — SNUPI CPU integration and repeated output reconstruction (2026-11-19)

**Goal audit 2026-12-05 — RETAIN SCOPED PERFORMANCE / SCIENTIFIC REVIEW.**
project_snupi_dynamics.md preserves matched-noise local controls and distinguishes observed
cloud scaling from controlled CPU/GPU speedup. Its remote campaign has one delivered run per
size on differing hosts, excludes provisioning/transfer from solver timings, and retains the
failed 30-mer packaging attempt. Those limitations remain binding. No numerical kernel, RNG,
hydrodynamics model or physical-equilibration qualification was rerun in this audit;
retrieve exact source/binary receipts before extending the claim.

- **Change:** optional float64 CUDA linear/Stokes GJF, sampled translation transfers, bounded linear RMSF, and cached per-frame reconstruction including normals. CPU fallback preserves unsupported models. Actual execution metadata is saved/collected; managed RunPod setup includes CUDA Torch.
- **Validation:** complete local same-host 60,000-step benchmarks: 2-mer 469.294→60.827 s (7.72×); 10-mer 2537.728→280.310 s (9.05×). Full matched-noise 2-mer RMSF max error 1.999e-15 nm. 90 focused tests pass. FAST broad debt remains (ISSUE-235/252); managed RunPod CUDA execution, collection and app visualization are now verified for 2-, 10- and 30-mers; campaign details are recorded in project memory. Evidence under `.development-artifacts/snupi-gpu-implementation-20261119/`; detailed methodology in `memory/project_snupi_dynamics.md`.

## ISSUE-250 — SNUPI results lose depth in point/line fallback (2026-11-19)

**Goal audit 2026-12-05 — CLOSED / CURRENT RENDERER CHECK.** snupi_result_view.js builds
InstancedMesh objects with MeshStandardMaterial, matching the lit opaque rendering
correction. Six focused renderer tests passed today. This supports the renderer contract,
not a new 2-/10-mer five-view/scrub app inspection; retain the recorded app acceptance and
separate CanDo/default-Off scope.

- **Cause:** static results above 50k nucleotides and all trajectory frames used unlit point/line glyphs; deform/trajectory had no categorical colors. The coarse cylinder option also became thin lines above the threshold.
- **Change:** dedicated SNUPI instanced, opaque MeshStandardMaterial sphere/tube renderer consumes the existing bounded result transport at all sizes. Saved axis/joint pairs supply coarse geometry, saved nucleotide positions supply the other modes. RMSF/deviation recolor live; other beads use helix colors. No topology, molecular placements or solver results change.
- **Default:** selecting a completed result opens Coarse FEM output; explicit Off remains respected on later selections. CanDo's renderer and defaults remain unchanged.
- **Validation:** all five views exercised on completed 2-mer and 10-mer jobs, including trajectory scrub to frame 21/40 and Off cleanup. Fresh focused renderer/controller run: 16 passed. Full frontend run: 10,786 passed, 1 skipped, 1 stale-module failure (the neutral-color test was added during the run; fresh rerun passed). Smoke: 27 passed, 2 skipped. Evidence in `.development-artifacts/snupi-rendering-20261119/`.

## ISSUE-236 — Legacy BigO source cannot pass construction replay (2026-11-18)

**Goal audit 2026-12-05 — RETAIN HISTORICAL RECONSTRUCTION / PUBLICATION REVIEW.**
rebuild_legacy_part.py uses the structure-guard audit/publish path and explicitly refuses
unsupported content or molecular differences. The retained installation-checks.json records
70 reconstruction commands, two tests and a successful native proof recheck. This supports
the historical reconstruction record but does not certify current BigO files or authorize
rebuilding another legacy source. No part, assembly or remote job was created in this audit.

- **Status:** reconstructed through real editor commands; original source unchanged. User explicitly requested filling this legacy gap.
- **Cause:** missing recipe root/random historic identities; modern automatic end-clearance rules produce 147 bp instead of the original 126 bp.
- **Fix:** `scripts/rebuild_legacy_part.py` reconstructs the recorded scaffold through Helix Extend, Resize Ends, Nick and Place Crossovers; downstream original operations are rerun with positional selection mapping. Unsupported content or molecular mismatches refuse publication. No router rule or physical constant changes.
- **Evidence:** `BigO-rebuilt.nadoc` passes publication/reopened audit (70 native commands) and full molecular-content comparison at float tolerance 1e-12. Companion receipt preserves original history/checksum. Two focused tests pass. Two-monomer `.nass` passes independent replay of Add Part + Polymerize Periodic and all upstream commands. Visual app check passed.
- **Run:** real RunPod SNUPI coarse Langevin job `fe44cad5dfec` completed for `BigO-poly-2monomer.nass`; see retained timestep evidence directory for receipts.


## ISSUE-235 — Duplex-link private gesture does not move auxiliary cluster (2026-11-18)

**Goal audit 2026-12-05 — OPEN / CONSTRAINT-HOST INVESTIGATION.** The exact test still
requires auxiliary translation, rotation or pivot to change for duplex-link; it then
validates the complete host-accepted placement history. Retained timestep installation
checks also list the known duplex-link failure. No fresh failure was reproduced here, and
the old solver patch installation status is superseded by ISSUE-234/251. Next: inspect the
auxiliary ownership/gesture proposal and independent host replay before considering any
molecular constraint change; do not weaken the motion assertion to obtain a pass.

- **Status:** open; unrelated existing failure discovered by the SNUPI optimization validation sweep; candidate solver patch was not installed.
- **Repro:** `just test-focused 'tests/test_part_transform_gesture_contract.py::test_native_private_gesture_emits_complete_host_accepted_history[duplex-link-duplex-False]'`; fails both in FAST and alone.
- **Observed:** line 267 expects some auxiliary translation/rotation/pivot change; all remain identical. No molecular/constraint changes attempted in the solver optimization task.
- **Evidence:** `.development-artifacts/snupi-timestep-20261118/repository-failure.txt`. FAST: 21,167 passed, one failed, 19 skipped; FULL deferred by existing test-session gate.


## ISSUE-234 — BigO-poly timestep sizing spends hours in default eigsh (2026-11-18)

**Goal audit 2026-12-05 — RETAIN HISTORICAL INSTALLED CANDIDATE / LATER GPU SCOPE.** The
retained installation-checks.json confirms 34 installed numerical checks, source hashes,
70-command reconstruction and native proof recheck, while preserving broad-test failures.
Its gpu_integrator_installed=false describes November 18; the later November 19 ISSUE-251
and project_snupi_dynamics.md record production CUDA work. Keep those dates distinct rather
than treating the prototype as the current whole implementation. No fresh
timestep/operator/stability test was run and no physical constant or solver configuration
was changed.

- **Status:** experimental CPU candidate installed at user request; before case `bebad41f65e7` stopped and pod termination confirmed. 34 installed numerical checks pass; source reconstructed under ISSUE-236; two-monomer RunPod validation completed as `fe44cad5dfec` (60000 steps, 0.13 ps, no retry, finite outputs, pod terminated).
- **Cause:** plain GJF asks a generalized ARPACK eigensolve for machine precision without a practical work limit. Setup also builds scalar electrostatic triplet lists and repeatedly converts LIL/CSR matrices.
- **Candidate:** mass-scaled positive-weight absolute row bound, fixed nine products, downward two-significant-digit timestep; chunked vectorized electrostatics and CSR retention. Explicit timesteps, physical constants, topology and integrator equations remain unchanged.
- **Evidence:** `.development-artifacts/snupi-timestep-20261118/`. Full assembly: ~2 s timestep selection, 0.13 ps, integration begins ~47 s. Practical eigensolver comparator: 5.6 s, ~0.143 ps; conservative choice needs ~10% more steps for equal physical time. 34 numerical checks, BigO operator equivalence and 50-step full-assembly sanity check pass.
- **GPU:** isolated plain-GJF float64 prototype ~5.9× warm speedup over 20 steps, identical noise, ~1e-16 relative state differences. Cold setup offsets short-run gains; no production GPU backend installed or hydrodynamic speedup claimed.
- **Delivery:** installed bounded timestep and vectorized electrostatic modules; original probes and patch retained as evidence. No new molecular structures or saved jobs produced.


## ISSUE-233 — Missing SNUPI activity spinner and stale solver cluster selection (2026-11-18)

**Goal audit 2026-12-05 — CLOSED / CURRENT ACTIVITY CHECK AND RETAINED APP RECEIPT.**
engine_activity_headers.js includes SNUPI and its seven focused tests passed today.
solver_cluster_card retains selected-job display separate from provider payload. The cited
checks.json exists and records the corrected actual-row browser check, spinner behavior,
provider/RAM restoration and cleanup, including initial fixture failures. This retains the
app closure without claiming a new full frontend/smoke run.

- **Status:** fixed; full frontend 10,743 passed / one skipped; 28 existing smoke checks plus corrected focused sidebar check passed; lint passed.
- **Cause:** SNUPI absent from shared tab activity map; solver `showJob` rendered only status text and was called during polling rather than detail selection.
- **Fix:** standard tab spinner for SNUPI; regression coverage for CanDo/mrDNA; detail selection restores provider and saved resources, with selected RunPod job information separate from live quotes. Same-job polls preserve next-run edits.
- **Evidence:** `.development-artifacts/solver-sidebar-activity-20261118/checks.json`. Initial browser fixture failures were repaired; isolated scratch cleanup verified. No backend or live simulation changes.


## ISSUE-232 — SNUPI dynamics timeline remains a single pending stage (2026-11-18)

**Goal audit 2026-12-05 — CLOSED TIMELINE SCOPE / CURRENT CHECK.** snupi_stage_timeline.js
maps observed worker phases, includes conditional remote/hydrodynamics stages and renders
completed stages as done. Seven focused timeline tests passed; the retained checks.json
records the earlier browser/frontend acceptance. This does not close November 20 ISSUE-255,
whose separate dynamics counter still appends stale-sync wording. Historical running-job
telemetry in the receipt is not a present liveness observation.

- **Status:** fixed; 15 focused checks, 10,737 frontend tests and all 28 browser smoke checks passed (one frontend test skipped).
- **Cause:** the engine timeline rendered static job-stage metadata even though the progress stream already identified preparation, integration and analysis phases.
- **Fix:** a shared frontend stage model maps actual worker phases to ordered stages; optional hydrodynamics and remote download follow the selected job. Integration carries the actual step count. Unknown/stale/terminal readings are explicit; no invented timings or setup percentages.
- **Live job:** frontend-only deployment preserves ongoing RunPod job `bebad41f65e7`; no backend/worker restart.
- **Evidence:** `.development-artifacts/snupi-stage-timeline-20261118/checks.json`.

## ISSUE-231 — Test startup can reconcile live remote jobs through route aliases (2026-11-18)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / ISOLATION SCOPE.**
tests/workspace_isolation.py patches every already imported backend.api module exposing
_WORKSPACE_DIR within a restoring MonkeyPatch context. It also isolates NADOC_WORKSPACE and
the shared memory-budget directory. The cited recovery/progress receipt exists and retains
the broad-test debt. Keep this fix scoped to imported workspace aliases; it does not prove
all background process mocks are isolated (ISSUE-252). No live job status was repaired or
polled in this audit.

- **Status:** fixed; all four focused workspace-isolation tests pass.
- **Observed:** broad validation marked live SNUPI job `bebad41f65e7` failed with “controller interrupted” while its API owner, remote process and telemetry remained active. No solver failure occurred.
- **Cause:** the startup isolation fixture redirected assembly/main globals but previously imported engine/activity routes retained their real-workspace aliases. A separate test process has no entry in the live controller's in-memory registry.
- **Fix:** redirect every already imported API workspace alias inside the test isolation context and restore each on exit. Regression exercises both activity collection and the SNUPI catalog against a temporary workspace.
- **Recovery:** restored only this falsely failed job after independently verifying exact owner PID/start ticks, fresh telemetry, provider RUNNING state and the actual remote solver process. Evidence is in `.development-artifacts/snupi-runpod-progress-20261118/checks.json`.

## ISSUE-230 — Remote SNUPI dynamics progress never reaches the frontend (2026-11-18)

**Goal audit 2026-12-05 — STALE QUALIFICATION STATUS / LATER CAMPAIGN COMPLETED.**
solver_runpod.py now calls sync_remote_progress while monitoring remote work. The November
19 campaign in project_snupi_dynamics.md records completed 2-/10-/30-mer trajectories,
collection and finite outputs, superseding this entry’s not-yet-confirmed completion status.
Keep the bounded telemetry implementation closure; the November 20 stale terminal wording is
separately open under ISSUE-255. Historical pod/step/budget observations are not present-
state telemetry and no cloud calls were made.

- **Status:** implemented; live RunPod setup telemetry verified. Completed Langevin trajectory is not yet confirmed.
- **Cause:** the remote controller polled process status but did not retrieve worker progress; remote progress stayed zero. Generic UI step formatting could use the static 20-load-step setting or a weighted setup fraction for dynamics.
- **Fix:** bounded, separate progress receipts; actual completed/planned dynamics counters; named indeterminate setup phases; integration-only rate/ETA with retry reset; explicit last-known labels when transport is stale. No physics/timestep changes.
- **Live check:** BigO-poly job `bebad41f65e7` is listed with 60,000 planned steps and fresh setup phases. Previous job `4c9ec02f01e5` was stopped to deploy the change; provider confirms its pod is absent. Combined prior spend and replacement budget stay under $5.
- **Evidence:** `.development-artifacts/snupi-runpod-progress-20261118/checks.json`.

## ISSUE-229 — Idle SNUPI Stop button remains visible (2026-11-18)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED VISIBILITY.**
snupi_jobs_panel._syncStopBtn derives activity from runningJob(_jobs), disables Stop when
inactive and sets the row display to none. It therefore does not depend solely on the
selected older result. Retain the recorded factory/browser acceptance; no new app visibility
check was run for this entry.

- **Status:** fixed; four factory tests and the real-app visibility check pass. Full frontend: 10,726 passed / one skipped; 26 other smoke checks passed.
- **Cause:** the row was intentionally always displayed; only the button's disabled state followed active jobs.
- **Fix:** hide the row initially and whenever the current document has no queued, preparing or running SNUPI job. Keep cancellation targeted at the active job even when an older completed result is selected.
- **Checks:** factory regression covers active and terminal states; running-app smoke coverage checks computed visibility and enablement.

## ISSUE-228 — Trajectory scheduling queue empty during broad sweep (2026-11-18)

**Goal audit 2026-12-05 — PARTIAL RECONCILIATION / CURRENT MISSING-TICKET CONTRACT
VERIFIED.** TrajectoryActivity.try_acquire now detects a disappeared waiting ticket and
recreates it under the registry lock before selecting min(queue); a disappeared active
ticket raises MemoryBudgetExceeded. All 22 memory-budget tests passed (4.98 s), including
removed waiters rejoining without bypassing active work, missing active tickets failing
closed and cross-process admission. The old blanket no-production-fix statement is stale for
this mechanism. The original broad-run removal cause remains unproven: retain test-
lifecycle/registry ownership review if the failure recurs, rather than weakening admission
or declaring all cross-test interference solved.

- **Status:** intermittent validation failure; isolated rerun passed. No production fix claimed.
- **Observed:** `test_distinct_views_and_jobs_share_one_trajectory_slot` raised `ValueError: min() iterable argument is empty` in `memory_budget.TrajectoryActivity.try_acquire` during the SNUPI environment regression sweep.
- **Validation:** isolated rerun passed (0.31 s call). This test does not execute the remote environment or archive path; recorded separately from the RunPod repair.
- **Evidence:** `.development-artifacts/snupi-runpod-environment-20261118/checks.json`.

## ISSUE-227 — Default SNUPI RunPod environment was never provisioned (2026-11-18)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / RETAINED ACCEPTANCE.**
solver_runpod_environment.py provisions only the default SNUPI Python path, preserving
custom paths and mrDNA scope; solver_cluster.py extracts with --no-same-owner. The cited
checks.json is present and records focused environment/archive/lifecycle tests, successive
retry fixes and live completion while preserving broad-test failures. This supports the
historical provisioning correction, not current remote inventory or a new GPU qualification.
No environment was installed or pod rented here.

- **Status:** fixed; live BigO-poly coarse + RMSF job completed, downloaded and served through NADOC; provider confirmed all retry pods absent.
- **Observed:** BigO-poly coarse job `b6b1359b377e` rented a pod, then failed because `/workspace/nadoc-solver-env/bin/python` did not exist. The default path was only checked, never installed.
- **Follow-up:** the live retry exposed network-volume extraction failing on archived uid/gid restoration. Remote extraction now uses `--no-same-owner`; source contents remain identical. The next retry exposed missing scaffold sequence text files in the archive; all core sequence/runtime data are now included, with an extracted-package import regression test.
- **Fix:** provision the default SNUPI CPU-worker environment on the persistent volume before preflight, inside the existing budget/watchdog lifecycle. Preserve custom paths and external mrDNA installations.
- **Validation:** five environment, 17 archive/cluster and 16 lifecycle tests passed. Job `b958e97feeae` completed in 1129.96 s on a currently available RTX PRO 6000 host (75 GiB/eight CPUs), returning 424,144 finite positions and RMSF for 211,680 FEM nodes. Display/RMSF API reads passed. The original assembly and submitted snapshot hashes are unchanged. All three retry pods were terminated; recorded combined compute spend was $1.025, below the original $5 cap. Evidence: `.development-artifacts/snupi-runpod-environment-20261118/checks.json`.

## ISSUE-226 — Resource-wizard button styling overrides hidden state (2026-11-18)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED CSS.** solver_resource_list.css
explicitly applies display:none!important to hidden descendants of the solver wizard.
solver_resource_wizard.js toggles Back/review and unavailable Refresh state. The retained
solver-resource-list receipt describes inspected captures and the standard widened modal,
including failed/interrupted preliminary attempts. Retain the scoped browser closure; no
current viewport or app run was performed.

- **Status:** fixed; verified in the browser.
- **Repro:** Back was visible on the initial resource-selection step despite `hidden=true`; the shared button class's display rule outranked the browser's hidden rule. An unavailable refresh action had the same symptom.
- **Fix:** scope an explicit hidden-state rule to the solver wizard. Use the standard extra-wide modal so availability/wait/completion columns fit without horizontal clipping on desktop.
- **Validation:** browser assertions check initial hidden actions, review/back visibility and list width; temporary before/after captures inspected and removed by isolated-workspace cleanup.

## ISSUE-225 — Native auto-break proof exceeds synchronous verification deadline in broad sweep (2026-11-18)

**Goal audit 2026-12-05 — OPEN / DEADLINE SENSITIVITY REVIEW.** part_history_verification.py
still sets a 0.5-second synchronous verification deadline. The retained solver-resource-list
checks.json confirms the broad-run 408 and isolated 0.11-second passing call, not a repaired
timing mechanism. Next: capture which proof phase consumed the budget under the reproducing
workload and distinguish scheduling delay from actual proof cost. Keep the deadline, proof
requirements and test guards unchanged; no topology or auto-break execution was performed.

- **Status:** intermittent validation failure; isolated rerun passed. No production fix claimed.
- **Observed:** `test_native_auto_proof.py::test_auto_commands_and_upstream_length_edit[break]` hit HTTP 408 in `part_history_verification.checkpoint` during the second proof, after changing upstream length to 112 bp. This path does not use solver resource estimates or the GPU picker.
- **Focused check:** the same test passed in isolation (0.11 s call). The verification deadline and test guards remain unchanged.
- **Next:** investigate deadline sensitivity under the broad sweep separately from resource-selection work.
- **Evidence:** `.development-artifacts/solver-resource-list-20261118/checks.json`.

## ISSUE-224 — Solver wizard offered RunPod capacity outside the volume location (2026-11-18)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED REGIONAL ADMISSION.** runpod_api.py
accepts dataCenterId or dataCenter. solver_runpod_stock.py requires a known volume
datacenter and queries stock with that datacenter, GPU count and host constraints, refusing
unverifiable availability. The retained resource-list acceptance remains historical. This
prevents the reported global-versus-volume mismatch but cannot guarantee stock at rental
time; no live availability query or paid retry was performed.

- **Status:** fixed; live read-only availability verified, no paid retry performed.
- **Repro:** SNUPI BigO-poly job `3869962f92e9` failed with `SUPPLY_CONSTRAINT` selecting A100 80GB PCIe, 75 GiB RAM and 8 CPUs. Global stock offered the GPU; the volume-scoped EU-RO-1 query returned no matching capacity. Job recorded no pod ID and zero spend.
- **Cause:** solver picker checked global stock; REST network volumes now use `dataCenter`, while the parser recognized only `dataCenterId`.
- **Fix:** accept both volume fields; scope stock/prices to volume and host requirements; recheck before review/rental; report supply races without automatic retry. Wizard and resource-denial actions use standard NADOC themed controls; reviewed settings remain immutable while availability is checked.
- **Validation:** regional-query and lifecycle regression tests pass; broader UI/backend/app results recorded in the fix log.

## ISSUE-223 — mrDNA Fine export stops at residue 100000 (2026-11-18)

**Goal audit 2026-12-05 — OPEN / EXTERNAL FORMAT COMPATIBILITY REVIEW.** The retained mrdna-
fine-review.json explicitly reports 424144 PSF particles, last PDB residue 99999, no OOM
events and failure before Fine ARBD launch. It states Fine GPU capacity was not measured.
Keep the writer/reader-compatible encoding task open, preserving particle order, coordinates
and PSF/DCD/manifest identity; do not reinterpret the failure as insufficient RAM or remove
the assertion alone. No external checkout or scientific input was patched.

- **Status:** open; confirmed software export limit, not a host-memory failure.
- **Repro:** optimized BigO-poly Fine capacity pilot generates a 424,144-particle fine PSF, then external `arbdmodel/submodule/model.py:102` asserts `data['resid'] < 1e5` while writing `mrdna_relax-1.pdb`; its last record is residue 99999. Fine ARBD never starts.
- **Evidence:** `.development-artifacts/bigo-engine-capacity-20261118/mrdna-fine-review.json`, traceback/log and stage-1 PSF/partial PDB. Process RSS peaked at 4.17 GiB; no cgroup memory events. Source designs unchanged.
- **Next:** implement a writer/reader-compatible large-system identifier encoding while preserving particle order, PSF/DCD/manifest identity and all coordinates. Do not simply remove the assertion or truncate/wrap identities. Then retry Fine GPU capacity. No production or external-checkout patch included in this benchmark campaign.

## ISSUE-222 — Repair-draft fixture hits capture limit in broad sweep (2026-11-17)

**Goal audit 2026-12-05 — OPEN / CAPTURE-BUDGET DIAGNOSIS.** part_repair_drafts.py maps both
CaptureLimit and RepairFingerprintLimit to HTTP 413 draft_capture_limit with the underlying
detail. This confirms the status alone does not identify elapsed-time versus graph/byte
exhaustion. Next: recover the failing detail and budget counters from the reproducing
fixture and compare against the isolated pass before choosing a fix. No capture guard, test
classification or molecular fixture was changed.

- **Status:** intermittent validation failure; isolated rerun passed. No production fix claimed.
- **Observed:** `test_committed_draft_remains_pending_and_requires_explicit_new_expectation` failed during `controlled` fixture setup: draft creation returned HTTP 413 `draft_capture_limit`. CPU contention was present, but which capture budget was exceeded is not established.
- **Evidence:** `.development-artifacts/solver-memory-round2-20261117/test-smart.log` and `capture-rerun.log` (1 passed). Capture guards and test classifications remain unchanged.
- **Next:** distinguish wall-clock sensitivity from node/size budget exhaustion; keep separate from solver memory changes.

## ISSUE-221 — Native duplex-link gesture test leaves auxiliary pose unchanged (2026-11-17)

**Goal audit 2026-12-05 — DUPLICATE OPEN SYMPTOM / LINK ISSUE-235.** This is the same exact
parametrized test and unchanged auxiliary-pose assertion as November 18 ISSUE-235, already
audited in this goal. Keep this earlier baseline reproduction as evidence and use ISSUE-235
for the auxiliary-propagation/host-contract investigation. The pre-change solver comparison
separates the symptom from solver memory work; it does not establish the gesture root cause.
No additional closure or passing gesture check is claimed.

- **Status:** open; discovered during solver memory validation, reproduced with pre-change solver code. No gesture fix included in the memory optimization.
- **Repro:** `just test-focused 'tests/test_part_transform_gesture_contract.py::test_native_private_gesture_emits_complete_host_accepted_history[duplex-link-duplex-False]'` fails at line 267: auxiliary translation, rotation, and pivot all remain equal to the original pose.
- **Evidence:** `.development-artifacts/solver-memory-20261117/gesture-rerun.log`, `gesture-baseline.log`, and `baseline-gesture-module-proof.json`; original SNUPI and mrDNA adapter modules were injected for the baseline reproduction without modifying the working tree.
- **Next:** diagnose native private gesture auxiliary propagation and its test contract; root cause is not yet established.

## ISSUE-249 — VMMC wizard rejects empty submodel selection (2026-11-18)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / NATIVE RECEIPT MISSING.**
oxdna_vmmc.validate_request rejects submodel only when its box is non-null, preserving full-
system {box:null} requests. oxdna_jobs_panel treats creating rows separately for submodel
selection and progress/visualization requests. The current wizard/model suite passed 25
tests. The cited vmmc-wizard-422.json is absent here; no native eight-stage run or browser
create/copy acceptance was repeated.

Validation: 6 focused backend; FAST 21,015 passed (90 skipped), FULL deferred by session policy; 10,698 frontend passed (1 skipped). Smoke 23 passed, 2 skipped; existing Honeycomb request timeout passed isolated retry. Native job and copy each completed eight stages with explicit empty-box payload. All test jobs/captures removed. Evidence: `.development-artifacts/vmmc-wizard-422.json`.

[x] The normal production launcher includes `submodel: {box: null}` for a full-system
job. VMMC incorrectly rejected the wrapper's presence as an active submodel, returning
422 before job allocation. Accept the explicit null box while continuing to reject an
actual region. Regression covers both cases with the real RunRequest schema, and the
native browser/API workflow now includes the launcher's explicit empty-box payload.

Optimistic `creating-*` rows now select the submodel draft and skip export trajectory
metadata until the real job exists, avoiding the secondary 404 requests. Feature
`main.js` LOC Δ: 0. Native browser create/edit/run/copy/results validation passed
with the corrected payload; both jobs completed all eight stages and were removed.


## ISSUE-248 — Umbrella results entry points (2026-11-18)

**Goal audit 2026-12-05 — CLOSED UI SCOPE / LABEL UPDATED.** oxdna_umbrella_results.js
supplies one shared modal/results view and returns actions only for vmmc_melting jobs. The
current action label is View results, rather than the older Show umbrella results wording.
Two focused VMMC UI tests passed today. The cited umbrella-results-ui.json is absent;
retrieve or repeat the bounded menu/metrics/export browser check before claiming freshly
inspected gesture acceptance.

Validation: dedicated browser gesture/export test and visual review passed; 10,696 frontend tests passed (1 skipped). Smoke: 23 passed, 2 skipped, unrelated Honeycomb creation request timeout; exact isolated retry passed. Screenshots/traces removed; compact receipt `.development-artifacts/umbrella-results-ui.json`.

[x] VMMC job right-click menu and Graphs and Metrics now expose “Show umbrella
results”. Both open one shared dialog with saved melting curves, uncertainty/
sampling diagnostics and CSV/JSON exports. Pending analyses show the existing
pending-results message; ordinary MD jobs do not show this action. UI-only change;
no simulations or molecular documents authored. Feature `main.js` LOC Δ: 0.


## ISSUE-247 — CPU VMMC equilibrium duplex workflow (2026-11-18)

**Goal audit 2026-12-05 — RETAIN SCOPED IMPLEMENTATION / SCIENTIFIC RECEIPT REVIEW.**
Current VMMC code rejects simultaneous thermal ramps, forces/regions, CPD/hybrid systems and
noncomplementary duplexes, runs CPU stages, persists stage receipts/frozen weights and
reports inconclusive sampling through its precision analysis. The five selected frontend
suites passed 42 tests, but these are not native thermodynamic qualification. The cited
vmmc-development/validation.json is absent here. Retrieve its native stage/seed/sampling
receipts before relying on the historical melting analysis; no simulation or scientific
input changed.

Final checks: 9 focused backend, 10,696 frontend (1 skipped), 24 smoke (2 skipped); lint/diff clean. Edited salt 0.35 M and a fresh-seed copy each completed all eight native CPU stages. All validation jobs/captures removed. FAST: 21,009 passed; four energy compatibility failures fixed/retested, existing aptamer-history HTTP 413 remains. FULL deferred by session policy. Feature `main.js` LOC Δ: 0.

[x] Add a wizard mode mutually exclusive with thermal ramps, with salt/concentration,
fixed tuning/equilibration/production budgets and independently seeded CPU replicas.
Persist stage progress and frozen bias weights, replay interrupted stages, and recover
analysis after restart. Native histogram reweighting and finite-size correction produce
melting curves, replica diagnostics and CSV/JSON exports in settings/metrics. Undamaged
complementary free-solution DNA duplexes only; unsupported CPD/hybrid/force systems
fail preflight. Sparse sampling reports inconclusive rather than a reliable Tm.

Validation: real browser create → API queued edit → native CPU execution of eight stages
→ recorded results → CSV download passed on the existing duplex; all native stages done,
no page errors. Short sampling was correctly inconclusive. Desktop/narrow pixel review
fixed salt alignment and stage-table spacing. Disposable simulation child removed through
API; authored source unchanged. Compact evidence: `.development-artifacts/vmmc-development/validation.json`.


## ISSUE-246 — Finish thermal dwell and prune melted series (2026-11-18)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / PHYSICAL EVIDENCE SCOPE.**
oxdna_thermal_ramp.py records completed fixed dwells before prune_after_melt and defaults
missing legacy stop_on_unpaired fields to false during restoration. Current source supports
the stated legacy/full-schedule distinction. The threshold is a sampled unpaired-base
stopping condition, not proof of equilibrium melting or a reliable Tm. No native HBList or
interrupted-attempt run was re-evaluated in this audit.

[x] New ramp toggle defaults to stopping after a sampled 100% unpaired-base
threshold. Complete the current fixed dwell, persist native HBList evidence,
then skip later temperatures without failure. Preserve legacy full schedules,
manual skips, interrupted-attempt offsets and clean copy/retry semantics.

## ISSUE-245 — Explicit oxDNA DNA concentration and readable units (2026-11-18)

**Goal audit 2026-12-05 — CLOSED UI CONTRACT / NUMERICAL REVIEW SEPARATE.**
oxdna_conditions.js displays requested versus resolved total-strand concentration and box
dimensions; oxdna_wizard.css preserves recorded unit case with text-transform:none. Four
conditions tests passed. This verifies the UI representation, not a new molarity-to-volume
numerical campaign. Retain inherited-box semantics and do not alter saved concentrations or
units to repair presentation.

[x] Added total DNA strand concentration beside temperature/salt throughout the
wizard. Translate molarity into simulation volume, preserve inherited boxes when
blank, and show resolved conditions in saved settings. Visual review found CSS
capitalization changing µM into ΜM; preserve unit case in recorded field labels.

## ISSUE-244 — Full geometry overlays native atoms after oxDNA Off (2026-11-18)

**Goal audit 2026-12-05 — RESOLVED IMPLEMENTATION / APP RECHECK IF NEEDED.**
oxdna_display.stopAndRestore now calls restoreDesignVisible before _restoreHeavy, so native
representation restoration follows scene-ownership restoration; the suspended restore path
also contains ownership restoration. This is the requested ordering correction. No new
atomistic-Off app gesture or teardown renderer regression was run here; if the overlay
recurs, exercise both suspended and terminal display paths before changing representation
ownership.

Select a job, switch to atomistic, show oxDNA positions, then select Off. Native
scene-ownership restoration re-enables the CG root after native heavy restoration
has already hidden it. Restore ownership before applying the selected native
representation. Cover both teardown and suspended display restoration.

## ISSUE-243 — Consistent oxDNA conditions and wizard visual review (2026-11-17)

**Goal audit 2026-12-05 — RESOLVED COMPONENT SCOPE / RESPONSIVE APP REVIEW.**
oxdna_conditions.js provides the shared salt control and saved per-stage conditions; thermal
controls receive the same salt/concentration elements rather than separate implicit
defaults. Four conditions tests and three thermal-settings tests passed. The brief original
dossier has no specific portable desktop/narrow visual receipt; locate it or repeat those
viewport checks if current layout acceptance is needed. No job configuration was edited.

Salt needs a visible control beside temperature for every wizard run type.
Review creation, queued edits and recorded settings at desktop/narrow widths;
remove the asymmetry between thermal and ordinary production and reduce engine
information competing with the experiment's primary conditions.

## ISSUE-242 — Thermal salt inheritance and visible editing (2026-11-17)

**Goal audit 2026-12-05 — RESOLVED STAGE-PLAN SCOPE / CURRENT CHECK.** The eight thermal-
ramp tests passed, including inherited parent salt and explicit stage override propagation.
The wizard passes the shared inheritable salt control into the thermal UI; blank values map
to undefined through saltControl. This supports the implemented inheritance contract, while
a source-switch/clear browser gesture remains historical rather than newly observed. No
preset salt, recorded stage or physical default was changed.

The literature ramp preset overwrote parent salt with 0.1 M. Preserve salt from
the saved continuation stage, expose a dedicated wizard field, and apply explicit
user overrides uniformly across the ramp. Source switching updates inherited
salt until an explicit override is provided; clearing restores inheritance.

## ISSUE-241 — Stopped production runs missing from continuation picker (2026-11-17)

**Goal audit 2026-12-05 — RESOLVED / SOURCE AND CURRENT UI CHECK.**
routes_oxdna._can_seed_production accepts completed/stopped only when is_running is false
and an existing nonempty checkpoint is available. The wizard model has a stopped-parent
eligibility regression and its 25 tests passed; source labels explicitly say stopped (last
saved frame). This is branch eligibility, not permission to resume or modify the original
source. No writer process or checkpoint was altered.

Duplex Run 1 has a saved last configuration but status stopped, so completed-only
filters in both wizard and production API reject it. Permit completed/stopped
sources with a nonempty checkpoint after their writer exits; retain the source
unchanged and label stopped choices as using the last saved frame.

## ISSUE-240 — Raw thermal configuration in View/Edit Settings (2026-11-17)

**Goal audit 2026-12-05 — RESOLVED RECORDED-SETTINGS SCOPE.** oxdna_thermal_settings.js
renders saved stage physics/schedules and queued controls; recordedStageConditions uses
saved values and displays Not recorded for missing data. Three focused thermal-settings
tests and four shared-conditions tests passed. This supports readable settings without
inventing new defaults; no live-job settings view or scientific job was modified in this
audit.

Running thermal jobs exposed nested configuration/metrics JSON as ordinary fields.
Show a readable recorded schedule and saved simulation physics, and formatted
controls for queued copies. Do not substitute new defaults for recorded settings.

## ISSUE-239 — Thermal progress falsely reaches 100% (2026-11-17)

**Goal audit 2026-12-05 — RESOLVED DENOMINATOR / SCHEDULER ACCEPTANCE SEPARATE.**
oxdna_protocol.expected_energy_lines now uses print_energy_every_override before the
approximately-100-sample fallback; oxdna_runner calls it with replaced remaining-attempt
specs for resumed progress. This matches the explicit-cadence defect. No current detached
scheduler was inspected or API reload performed, so the historical scheduler-survival
requirement is not newly verified. Never infer physical completion from the old displayed
100 percent.

Live duplex ramp e88bad894726 reported zero steps left at 25°C while native
oxDNA was around 175M / 2B steps. expected_energy_lines ignored the explicit
50k-step sampling interval and assumed approximately 100 samples per stage.
Correct the denominator for explicit cadence and resumed remaining budgets;
verify the existing detached scheduler survives API server reload unchanged.

## ISSUE-238 — Selected temperature progress in the Jobs card (2026-11-17)

**Goal audit 2026-12-05 — RESOLVED / CURRENT COMPONENT CHECK.** thermalStageProgress
projects the selected plateau into a separate progress object, handles live stage fractions
and finished stages, and leaves underlying job/control identity untouched. Four focused
tests passed. This supports stage versus whole-series display scope, without a new live-job
selection check.

Selecting a temperature child must show that stage's percentage and completed /
scheduled steps beneath the unified progress bar. Keep parent selection scoped
to the whole series; handle pending, done, stopped, failed and skipped stages.

## ISSUE-237 — Literature-informed melting defaults (2026-11-17)

**Goal audit 2026-12-05 — IMPLEMENTED / SCIENTIFIC INTERPRETATION REVIEW.**
project_oxdna_relaxation.md documents the new 2B-step preset, sequence-dependent DNA2,
Brownian interval, timestep/diffusion and inherited salt, while retaining saved legacy
specs. Its later protocol-v4 note explicitly reports not_assessed rather than stationarity
or reliable Tm. Do not treat a fixed literature-scale duration as convergence evidence.
Review the published benchmark and concentration/finite-size applicability before scientific
interpretation; no sampling/defaults changed in this audit.

Use fixed literature-scale dwell and explicit MD physics for new thermal jobs.
Enable sequence-dependent strengths for sequence-specific controls, editable
salt across all temperatures, and preserve existing job specifications. Document
a published duplex benchmark and concentration/finite-size limitations.

## ISSUE-220 — Generic refusal on large constrained Move/Rotate Apply (2026-11-17)

**Goal audit 2026-12-05 — OPEN / EXACT FAILING STATE NEEDED.** translate_rotate_tool.js
propagates returned commit errors and preserves failure rather than silently retrying. The
entry itself reports requested 55/65/90-degree rotations projected to roughly 20 degrees;
those successes do not establish an accepted pose above 50 degrees or reproduce the original
refusal. Next: capture the exact source/history position, selected owners, request and
surfaced refusal from the failing workflow, then investigate that host/constraint path. No
molecular constraint was changed.

- **Status:** diagnosis open; failure reporting corrected. Saved JJ_Hinge accepts successive X requests of 55°, 65°, and 90° in an isolated app, clearing pending poses and appending one feature per Apply. Constraints project these requests to X=19.772/19.820/19.868°, so an accepted pose above 50° is not demonstrated. The user's exact failing editing state has not been reproduced.
- **Change:** the atomic placement endpoint propagates its request-local HTTP/adoption error to Apply; organized moves opt into the same behavior. History-loading refusals are explicit. Pending poses remain intact on failure; no automatic retry or history branching.
- **Next:** capture the specific refusal on the user's failing state; do not treat these successful isolated requests as proof the original defect is resolved.


## ISSUE-219 — Intermittent tether option after M/select; slow coupled preview (2026-11-17)

**Goal audit 2026-12-05 — CLOSED ASYNC CONTRACT / PERFORMANCE REVIEW SEPARATE.**
cluster_attachment.js coalesces same-cluster/design/epoch work and invalidates superseded
requests; its two focused tests passed. tether_network_solver.js retains a default 60 ms
update budget. The 120-update JJ maximum is a recorded hardware/workload result, not a fresh
benchmark or universal guarantee. Retrieve the task receipt before reusing that performance
claim; no solver geometry was recomputed here.

- **Status:** fixed; 10,696 frontend tests passed / 1 skipped, smoke 24 passed / 2 skipped, lint passed. JJ GPU Full-frame benchmark: all 120 updates below 200 ms, maximum 171.8 ms.
- **Cause:** two selection subscribers could attach the same cluster concurrently; gate requests could finish out of order, and waiting-mode options were built before gate discovery finished. Coupled preview repeatedly rebuilt derived display layers and allocated contact geometry inside projection loops.
- **Fix:** coalesce and invalidate asynchronous cluster attachments, reject stale gate responses, and refresh options after discovery. Reuse solver geometry and gradients, refit a conservative rod contact hierarchy, continue unfinished projection within a 60 ms per-update budget, publish the coupled preview in one display transaction, and update only affected cones/slab connectors.
- **Coverage:** delayed gate discovery, superseded requests, cancellation, atomic display publication, contact invariance, and JJ keyboard M then selection with delayed network replies. Performance acceptance and broad results are recorded with the fix receipt.

## ISSUE-218 — Tether collision preview treats flexible neighbors as fixed barriers (2026-11-17)

**Goal audit 2026-12-05 — RETAIN SCOPED IMPLEMENTATION / MOLECULAR APP REVIEW.**
tether_network_motion.js builds the flexible component, pins its largest owner and includes
outside geometry as obstacles; the shared solver retains explicit contact handling. This
matches the stated coupled-preview design but is not a new proof of contour/contact
validity. The entry supplies no concrete receipt path for its JJ reversal/Cancel acceptance;
locate it before extending collision or physical-validity claims. No molecular positions,
constraints or tolerances were edited.

- **Status:** fixed; full frontend 10,688 passed / 1 skipped, smoke 24 passed / 2 skipped, actual JJ rendered-preview/reversal/Cancel test passed.
- **Cause:** direct ssDNA constraints pinned every neighboring anchor, and the contact guard could only clip the selected pose. Flexible small clusters never received a coupled solve; monotonically tightened contact bounds also opposed reversal.
- **Fix:** gate-approved flexible components share a rigid-body tether/contact projection with the largest body fixed. Smaller bodies yield by translation and rotation, with all-part duplex obstacles. All participating poses use the existing atomic preview/Apply/Cancel transaction. Contact bounds remain fixed during each gesture. The checkbox wraps beside its label.
- **Coverage:** yielding, reversal, immovable anchor, external obstacles, large-step barrier crossing, missing-anchor/gate fallback and follower preview capture. Real JJ app and broad validation results are recorded in the task receipt.

## ISSUE-217 — Numeric Move/Rotate bypasses tether projection (2026-11-17)

**Goal audit 2026-12-05 — RESOLVED PATH UNIFICATION / ACCEPTANCE RETAINED.**
cluster_gizmo._setTransform now runs through previewFrame and _projectTetherMotion(false),
so numeric input no longer simply queues an unprojected pose. Retain the recorded
pointer/numeric/controller acceptance, with the later ISSUE-218/219 coupled solver and async
fixes as related scope. No numeric molecular transform or contact test was executed in this
audit.

- **Status:** fixed while adding tethered collision detection.
- **Cause:** numeric `setTransform` painted and queued the requested pose directly;
  only the pointer change handler armed/projected tethers and swung movable links.
- **Fix:** both paths share drag-start snapshots, project the same tether/link
  constraints and pass all moving bodies through the optional contact guard.
  Movable links use their pending pose when another drag begins in the same tool.
- **Validation:** pure contact/controller and panel tests; JJ app exercise and
  broad frontend/smoke results tracked in the current task receipt.


## ISSUE-216 — Smoke fixture setup races asynchronous File > New (2026-11-17)

**Goal audit 2026-12-05 — CLOSED REPORTED RACE / LATER SMOKE DEBT SEPARATE.**
scene_harness.js awaits the actual new-design POST, browser adoption of the named document
and explicit getDesign/getGeometry refresh before fixture use. This supports the creation-
race correction. It does not close later optional-popup/raycast-scan or cleanup-root
failures already categorized in this audit; no full smoke run was made.

- [x] Broad smoke exposes assembly fixture waiting for absent rendered beads
  despite a populated backend, and Square creation checking a request after a
  fixed 500 ms instead of awaiting it.
- [x] Wait for the browser's named new document before fixture mutation, then
  await explicit design/geometry refresh instead of an unacknowledged broadcast.
- [x] Square creation awaits the actual POST as the Honeycomb case already does.
- [x] Affected assembly-exit, Square-create and close-session cases pass in an
  isolated temporary workspace with one worker and unchanged test timeouts.


## ISSUE-215 — Undo during Move/Rotate contaminates displayed positions (2026-11-17)

**Goal audit 2026-12-05 — CLOSED HISTORY BOUNDARY / CURRENT CHECK.** The shared
history_preview module exposes awaited cancellation and its five focused tests passed today.
translate_rotate_tool registers preview restoration at that boundary; response_delta.js
rejects whole-helix delta handling for partitioned/overlapping ownership and requests native
geometry instead. This matches both reported contamination mechanisms. No JJ source was
rewritten or current JJ app Undo/Redo/repair flow inspected.

- [x] Inspect saved JJ_Hinge: F19, identity cluster poses, no nucleotide transforms,
  deformation or atomistic override; do not rewrite the user's legacy source.
- [x] Identify missing preview cancellation before cluster-only Undo/Redo deltas
  capture live renderer positions and commit those into the geometry cache.
- [x] Shared API boundary awaits cancellation/restoration for part and assembly
  Undo/Redo, covering menu, keyboard and programmatic calls; restoration failure
  prevents the history request.
- [x] Repair panel distinguishes recipe verification from viewport state and
  offers display-only regeneration, including stale cached-coordinate reporting.
- [x] Full JJ app regression exposed a second bug: whole-helix history deltas
  ignore partial/shared ownership. These cases now regenerate native geometry
  instead of composing or caching invalid whole-helix deltas.
- [x] Verify full JJ preview/Undo/Redo/display recovery in app, frontend suite,
  smoke console/teardown gates and artifact cleanup.


## ISSUE-214 — Twelve-tether hinge stalls in soft contact relaxation (2026-11-17)

**Goal audit 2026-12-05 — BOUNDED FIX / BROADER COLLISION REVIEW.** Current
flexible_network.py uses staged constrained contact solving and independently evaluates
contour and penetration tolerances. The recorded 12-tether app success supports the
paired-duplex contact model, not atomistic/ssDNA/overhang or continuous motion collision
certification. Next: explicitly scope obstacle and path coverage before extending the solver
or making a noncrossing claim. Keep this distinct from ISSUE-213 initial overlap diagnosis;
no candidate geometry or relaxation run in this audit.

- [x] Reproduced JJ_Hinge failure after marking its final two-base scaffold run.
- [x] Replace false rounded-end clashes with conservative flat-cylinder bounds;
  stabilize nearly parallel segment distances.
- [x] Repair initial contacts, then enforce contact inequalities during tether
  closure (SLSQP); retain independent native checks and atomic rejection.
- [x] Actual JJ app run closes all 12 tethers without detected duplex contacts;
  four views inspected, full-refresh coordinate parity confirmed.
- [x] Geometry Cluster 2 offers and selects Constrained (tethers).
- [x] Focused network/contact regressions and recorded save/replay checks pass.
- [ ] Atomistic, ssDNA/overhang and continuous-path collision certification remain
  outside the paired-duplex contact model.

## ISSUE-213 — Joint flexible relaxation permits rigid-body overlaps (2026-11-17)

**Goal audit 2026-12-05 — BOUNDED FIX / CONTINUOUS-PATH QUALIFICATION.** Current
flexible_network.py retains independent final contact reporting after constrained solving.
The authorized endpoint-clearance integration is implemented; it cannot certify the swept
path or all ssDNA obstacles. Next review: distinguish endpoint feasibility from
collision-free motion and enumerate missing obstacle classes before any new placement
algorithm. The 11-tether numeric result is historical evidence, not a new run or a general
collision certificate.

- [x] User's saved retry closes all 11 tethers but has 28 inter-body capsule
  overlaps (2 nm duplex diameter; maximum penetration 1.835 nm).
- [x] Read-only numeric benchmark compares simultaneous contact penalties,
  contact continuation and constrained SLSQP; largest participating body fixed.
  Continuation recovers closure and clearance within 0.001 nm from both the
  saved jumble and the recorded pre-Relax state. Direct SLSQP trials fail.
- [x] User-authorized production integration: staged capsule contacts, independent
  native-geometry clearance and fixed-body verification before atomic commit;
  exact pose replay and contact diagnostics in the feature log.
- [ ] Full obstacle/ssDNA coverage and continuous collision prevention remain
  follow-on work; successful endpoint clearance is not a noncrossing-path proof.


## ISSUE-212 — Relax all breaks tethers solved earlier (2026-11-17)

**Goal audit 2026-12-05 — RETAIN HISTORICAL CLOSURE / NETWORK REPLAY REVIEW.** The dossier
records a network-wide solve, fixed reference, final contour verification and versioned
explicit-pose replay, rather than a per-pair partial commit. No concrete artifact path is
supplied here and this audit did not independently reopen the saved result or rerun the 48
backend/three browser checks. Locate the native replay/contour/Undo receipts before
certifying that particular relaxed structure. Later preview-network fixes (ISSUE-218/219) do
not independently prove Relax-all publication correctness; no new relaxation or geometry
authorization is inferred.

- [x] Saved JJ_Hinge confirms 3/11 tethers remain overstretched; two worsen.
- [x] Replace independent pair solves with one rigid network solve, fixing the
  largest participating cluster per component and allowing translation/rotation.
- [x] Check every final contour and the fixed reference in actual posed geometry;
  reject nonconvergence without partial commit or false success.
- [x] Add the missing versioned Relax replay contract with explicit poses and
  solver diagnostics; save/reopen, independent replay and undo/redo regressions.
- [x] 48 focused backend checks, 3 dedicated browser checks and frontend suite
  pass. Smoke retains the independently tracked Square New Part assertion,
  ISSUE-180; relaxation checks and assembly exit pass.

## ISSUE-211 — Comparable fixed-duration thermal ramps (2026-11-17)

**Goal audit 2026-12-05 — IMPLEMENTED FIXED-DURATION CONTRACT / DEFAULT SUPERSEDED.**
oxdna_thermal_ramp.py reads but does not serialize or honor legacy adaptive controls;
protocol v4 reports gate_enabled=false and stability_status=not_assessed. The requested 10M
default was later superseded by ISSUE-237’s 2B literature preset, documented in
project_oxdna_relaxation.md. Preserve existing saved durations and distinguish later sampled
melt-pruning from convergence adaptation. No historical job was resized or restarted.

Reduce the default from 50M to 10M steps per temperature and remove adaptive
progression entirely. A single duration in the wizard controls every stage.
Energy remains recorded for metrics without exponential fitting or convergence
acceptance. Old saved gate controls must not re-enable adaptation; preserve
historical decisions, numerical health checks and existing job durations.


## ISSUE-210 — Manual advance of a thermal ramp (2026-11-17)

**Goal audit 2026-12-05 — IMPLEMENTED / RUNTIME RACE ACCEPTANCE REVIEW.**
oxdna_thermal_skip.js addresses the actual current plateau with expected_stage, restricts
the action to local active/interrupted thermal runs and requires a following thermal stage.
routes_oxdna.py delegates to begin_skip/wait_skip and has cancellation handling. This
supports the scoped command, not a new verification of every restart/Stop/natural-completion
race. Retrieve the ownership/duplicate-request race receipt before broadening this
acceptance; no user stage was skipped.

Add Skip to next stage to the Tm parent and every temperature child context menu.
Always address the active plateau; preserve its partial data, mark it skipped,
and use its valid checkpoint to launch the next temperature. Coordinate with
runtime ownership, server restart, duplicate requests, natural stage completion,
and a later Stop request. Do not mark a manual skip as an equilibration pass.


## ISSUE-209 — oxDNA energy needs metrics display/export with thermal annotations (2026-11-17)

**Goal audit 2026-12-05 — IMPLEMENTED READ-ONLY METRIC / EXPORT REVIEW.**
routes_oxdna_metrics.py dispatches the independent oxdna_energy metric;
oxdna_energy_series.py assembles values with resumed offsets, per-row temperatures, stage
names and job IDs. Project memory records independent Generate/Display/PNG/CSV behavior and
oxDNA unit metadata. No energy history was recomputed or current export inspected here;
locate the plot/export receipt if exact per-row/annotation acceptance is needed.

The metrics card exposed geometry but not the recorded oxDNA energy history.
Add independent energy generation for active or completed jobs, an annotated
potential-energy plot, and PNG/CSV export. Preserve resumed samples and exact
per-row temperature identity, and keep metric caches isolated by selected job.


## ISSUE-208 — Energy waiting must fit the complete relaxation history (2026-11-17)

**Goal audit 2026-12-05 — SUPERSEDED EXECUTION POLICY / OFFLINE ANALYSIS ONLY.** The later
ISSUE-211 fixed-duration policy and protocol v4 explicitly remove exponential fitting and
stationarity decisions from execution. project_oxdna_relaxation.md retains historical fits
through an explicit offline analysis script; complete energies remain recorded. Do not
implement this older gate request as current runtime work or infer that old fits prove
convergence. Review offline fit identifiability/uncertainty separately when requested.

Raw energies were retained, but gate v2 used only a bounded trailing portion.
Replace that energy decision with a full-history exponential fit at every sampling
boundary, preserving restart time offsets and exposing complete stored curves.
Report time constant, asymptote, remaining relaxation and uncertainty; reject
unidentified/poor fits rather than manufacture a plateau. Preserve fixed-dwell
nonblocking behavior, old verdicts and independent optional pairing checks.

## ISSUE-207 — Fixed-dwell thermal runs must report actual stability (2026-11-17)

**Goal audit 2026-12-05 — SUPERSEDED STABILITY POLICY / HISTORICAL VALIDATION.** Current
protocol v4 records not_assessed and never substitutes a stability pass for a completed
dwell. Project memory explicitly labels the earlier fixed-dwell stability/gate behavior as
superseded. Numerical health checks remain distinct. The older real 13-temperature
campaign/alerts are historical evidence, not a current validation job or authority to run
CPD sampling. No event monitor or simulation was started.

The cis-anti GPU ramp exhausted its energy gate at 25°C; the native blocks were
healthy. User selected fixed dwell with convergence reported separately. Fixed
dwell previously substituted `passed: true` without measuring stability. Evaluate
the observables in both modes, but only gate adaptive runs. Preserve dissociation
with no retained-pair floor; keep genuine numerical health checks. Add event-driven
stage/failure/stall alerts for the real 13-temperature production validation.

## ISSUE-206 — CPD jobs had no CUDA execution path (2026-11-16)

**Goal audit 2026-12-05 — RETAIN SCOPED EXECUTION CLOSURE / SCIENTIFIC REVIEW.**
project_oxdna_relaxation.md records stable-ID sorting, separate frozen CUDA plugin/build
hashes, selected CUDA for MD/production/thermal and CPU-only MC, with detailed scope in
docs/oxdna_cpd.md. This supports the documented execution path, not current physical
equivalence or small-system performance. No excluded CPD tests, kernels, model parameters or
native workflows were run here; inspect the exact numerical/build receipts before any new
promotion.

The CPU-only plugin and forced backend in preparation/edit/continuation paths
prevented GPU thermal ramps. Implement CUDA permanent welds, frozen package
capability checks, explicit backend selection and idle-job migration. Numerical
audits cover every isomer, adjacent/nonadjacent welds, edge/matrix lists and
actual particle sorting. Four full 13-temperature native workflow checks completed.
Small-system performance is measured independently from execution correctness.


## ISSUE-205 — Extended thermal sampling kept a fixed statistical tail (2026-11-16)

**Goal audit 2026-12-05 — SUPERSEDED ADAPTIVE RECOVERY / HISTORICAL EVIDENCE.** Project
memory explicitly marks this growing-window gate recovery as superseded by v4. Its bounded
windows and old failed ESS checks remain historical, while current execution cannot re-
enable gating from saved legacy controls. Do not retry the old 175f1c31fdd9 sampling or
reinterpret its healthy numerical blocks as statistical acceptance. Any offline statistical
review must retain the original failed verdicts and accumulated data.

User job 175f1c31fdd9 stopped at its first 25°C plateau after 10M healthy steps.
Energy drift/spread passed the final original check, but two 20-sample windows
had ESS below 10. Every extension discarded all but 60 observations, so additional
sampling did not accumulate statistical power. Growing-window checks retain more
evidence without relaxing thresholds; explicit budget extension preserves the
checkpoint and failed checks. Historical data still do not justify acceptance.



## ISSUE-204 — Wizard drops thermal settings before creating production jobs (2026-11-16)

**Goal audit 2026-12-05 — RESOLVED SUBMISSION BOUNDARY / APP ACCEPTANCE RETAINED.**
oxdna_jobs_panel.js now structured-clones wizardPayload.thermal_ramp into the production
body before submission. Current thermal progress/scope modules distinguish stage and parent
views; their component coverage was checked in preceding audit batches. This source evidence
fixes the omitted-payload mechanism, but does not replace the recorded browser
POST/tree/parent-child-parent flow with a new observation. No production job was created.

- Symptom: enabling a ramp in the wizard still creates an ordinary production row.
- Cause: `_launchProduction` rebuilt the request from steps and stage overrides,
  omitting `thermal_ramp`. Earlier UI checks toggled the wizard and separately
  rendered mocked ramp jobs, so they missed the actual submission boundary.
- Fix: preserve the ramp in POST /run. Render selectable temperature children with
  production run numbers, queued/running spinners and complete/error states. Scope
  all metadata, paginated coordinates and reconstruction requests to the selected
  real stage, or to the parent's whole thermal ramp. Preserve resumed segments.
- Regression: browser submits the wizard, asserts POST payload and Tm Run 2 tree,
  advances statuses, then loads parent → 30C child → parent. Backend tests verify
  scope membership, frame counts and marker equivalence. Existing ordinary jobs
  are not relabeled as ramps.


## ISSUE-203 — Thermal-ramp wizard controls inherit incompatible field layout (2026-11-16)

**Goal audit 2026-12-05 — RESOLVED CSS SCOPE / VISUAL RECEIPT MISSING.** oxdna_wizard.css
contains the scoped thermal card, adjacent checkbox rules, responsive grids and subgrid
input alignment. The eight thermal-ramp component tests passed in an earlier audit batch,
but they do not constitute the recorded three-width visual inspection. thermal-ramp-layout-
review.json is absent from this checkout. Retrieve it or repeat bounded viewport checks
before claiming current pixel acceptance.

- [x] Visual inspection showed 142 px field rows, distant checkbox labels and
  unstyled white inputs. The shared three-column layout reserved space for
  provenance that these controls do not have.
- [x] Use themed input/select primitives and a scoped, responsive thermal card;
  group schedule, sampling and stability fields. Subgrid aligns input rows when
  labels wrap. Keep checkbox labels beside their controls.
- Visually inspected at 1440, 760 and 480 px widths. Browser checks cover bounds,
  checkbox spacing and aligned inputs. Screenshots are temporary and cleaned;
  compact evidence: `.development-artifacts/thermal-ramp-layout-review.json`.


## ISSUE-202 — Deferred trajectory analysis outlives deleted jobs (2026-11-16)

**Goal audit 2026-12-05 — CLOSED / CURRENT DELETION REGRESSION PASS.**
trajectory_precompute.py catches FileNotFoundError around both MD and oxDNA job loading
before creating the analysis cache. All four test_trajectory_precompute_deleted.py cases
passed (4.47 s), covering missing-job cancellation and existing corrupt manifests. This
verifies the reported background-load behavior without launching analysis or simulation on
user jobs; it does not imply all later filesystem races are impossible.

- [x] CPD browser cleanup exposed queued background analysis loading job.json
  after deletion and logging FileNotFoundError. Simulation execution was unaffected.
- [x] Treat a missing MD/oxDNA job at background load as cancelled work; do not
  recreate the directory. Preserve failures for an existing corrupt manifest.
- Validation: focused deletion/corruption cases and the backend regression run.


## ISSUE-201 — Atomistic selection resurrects coarse glow geometry (2026-11-14)

**Goal audit 2026-12-05 — RETAIN SCOPED CLOSURE / FOLLOW-UP IS AUTHORITATIVE.** The fix log
explicitly marks its initial highlight implementation superseded by the later color/live-
atom follow-up; use both records rather than the earlier generic-color description. It
retains broad/frontend/app acceptance and separate Square/assembly smoke failures. No
current halo app rendering was inspected here. Future review must check composed pools and
preserved display colors, not merely the base tint buffer; no molecular coordinates changed.

- [x] Resolve all coarse highlight pools against the current representation every
  time they are composed; cached strand entries can no longer bypass filtering
  when Base/End/measurement pools refresh.
- [x] Atomistic selection outlines live atom/bond silhouettes and preserves
  their display/scalar colors. Coarse glow follows whole-design visibility;
  the presentation overlay no longer paints a duplicate atomistic bead halo.
  Stick cluster/group bounds exclude private sphere proxies and
  hidden coarse instances. Coarse crossover tubes remain in coarse views only.
- [x] Preserve insertion-copy and crossover-extra-base identity. Bond/crossover
  filters select actual covalent cylinders, or their endpoint atoms in VDW.
- Validation is recorded in the fix log; molecular coordinates are unchanged.


## ISSUE-200 — Atomistic clicks omit visible bonds (2026-11-14)

**Goal audit 2026-12-05 — CLOSED / CURRENT PICKING CHECK.** atomistic_renderer/picking.js
raycasts visible atom/bond meshes with clipping and endpoint identity handling. Six focused
picking tests passed today. The fix log records the real three-representation click check
and its initial test-selection carry-over correction. Shared-assembly bounding-box picking
remains outside this closure, and no new app gesture was performed.

- [x] Existing design/global and region-override picking already routes through
  the atomistic renderer, but its sphere-only raycast omitted visible cylinders
  and used invisible ball proxies in Stick.
- [x] Pick displayed spheres/cylinders, map bond halves to endpoint identities,
  reject hidden/clipped hits, and refresh bounds after live coordinate changes.
- Validation is recorded in the fix log. Shared-assembly instance bounding-box
  selection is a separate existing path, outside this design-picker correction.


## ISSUE-198 — Relax all visually re-rigidifies flexible bases (2026-11-14)

**Goal audit 2026-12-05 — CLOSED METADATA SCOPE / REPLAY DISTINCT.**
viewer/geometry_codec.js restores sparse b.flex into is_flexible_segment; its regression
explicitly covers populated and absent sparse flags. The fix log records shared
encoding/fallback changes and both deleted-slot and ordinary Relax-all app flows. This is
display metadata preservation, not evidence that every tether physically relaxes or that its
network solve is qualified. No relaxation or molecular file was created.

- [x] Current JJ_Hinge retains all 22 marked bases / 11 flexible connections
  after Relax all; its compact partial geometry response drops the display flag.
- [x] Preserve sparse flexible flags in shared compact encoding/decoding; marked
  designs use the complete-record fallback on the native array shortcut.
- [x] Cover two-base relax responses, undo/redo and sparse field alignment.
- [x] App checks exercise Relax all and check arc bead counts and absence of marked
  bases from rigid meshes, including a deleted-slot anchor.

## ISSUE-197 — Partial cluster selection paints a whole-helix soft halo (2026-11-14)

**Goal audit 2026-12-05 — CLOSED / CURRENT MEMBERSHIP CHECK.** annotation_targets.js uses
clusterMemberFilter for target resolution, matching the regular mesh membership predicate.
All ten annotation-target tests passed today. The fix log records actual halo/tint checks
for nine JJ clusters and preserves unrelated broad/smoke failures. No current
rectangle/sidebar app gesture was performed; retain exact copy/base membership rather than
widening to whole helices.

- [x] Reproduced both styles in current JJ_Hinge: exact bright mesh tint and
  weaker halo extending past the cluster's corner markers.
- [x] Root cause: `presentation_selection` uses `annotation_targets`, which
  expanded `helix_ids` and ignored exact `base_ids`. The regular mesh tint
  already used `clusterMemberFilter`; checking only its buffer missed the halo.
- [x] Use canonical cluster membership in both linear and indexed target matching,
  including loop copies, mixed domains and bases claimed by another cluster.
- [x] Regress the actual halo point buffer and both rectangle/Ctrl-click/sidebar
  workflows; preserve document membership and molecular geometry.

## ISSUE-196 — Connection geometry escapes the active display frame (2026-11-14)

**Goal audit 2026-12-05 — CLOSED DISPLAY OWNERSHIP / RECEIPT MISSING.** display_geometry.js
owns a document-local stable root and exact-key live frame with ordered producers/consumers;
it explicitly does not write authored records. The fix log retains real-renderer and read-
only endpoint comparisons, with assembly instancing and physical atomistic pipelines
separate. Its cited display-geometry-refactor/validation.json is absent here, so those
measurements were not independently re-inspected. Retrieve it before claiming current
endpoint/app acceptance.

- [x] Replace part-editor per-operation arc/insert/link refresh fanout with one
  document-local display owner, exact nucleotide identities and ordered producers.
- [x] Crossover visibility refresh reads live endpoints; it cannot reset a
  simulation or transform to cached native positions.
- [x] Adopt molecular layers under a stable scene root; extensions, inserted
  bases and flexible/linker sites participate in the shared pose lookup.
- [x] Real renderer tests cover amplification, partial frames, copies, extensions,
  inserted-base previews, rebuilds, layout motion, reset and visibility.
- Browser validation and final regression results are recorded in the fix log.

## ISSUE-195 — Auto-sized annotation wraps its final glyph (2026-11-14)

**Goal audit 2026-12-05 — CLOSED / CURRENT FONT-FIT CHECK.** annotation_font_fit.js retains
fractional measured sizing and fixes the inner box before placement. Three focused font-fit
tests passed today. The cited annotation-text-fit/validation.json is absent, so the
historical browser line-count/resize/rotation acceptance is not newly verified. No font size
or manual line-break semantics were changed.

- [x] Reproduced “Anchors” at 13 px as two rendered browser lines (Anchor + s).
- [x] Preserve fractional border-box dimensions and pin them before switching
  to absolute positioning; integer offsetWidth rounded away needed text space.
- [x] Browser regression verifies one line through font/viewport changes, while
  explicit newlines, narrow custom boxes, resizing and rotation still work.

## ISSUE-194 — Autoscaffold ends fall outside an earlier Bend (2026-11-14)

**Goal audit 2026-12-05 — CLOSED VERSIONED SCOPE / GEOMETRY RECEIPT REVIEW.**
part_auto_commands.py explicitly selects inherit_scaffold_end_deformations version 1 or
legacy 0 and refuses unsupported versions. The fix log records independent publication,
cache/native history, complementary images and recorded rename behavior. Do not infer
approval to reroute legacy files or alter original Bend inputs. No guide images, native
geometry or saved/reopened structure were regenerated here; locate the exact capture/replay
receipt before certifying the guide’s current geometry.

The Feature Log guide exposed 268 new scaffold bases outside the earlier Bend's
recorded ranges. The defect first appeared after Autoscaffold, before Autostaple
or history scrubbing. Cached and native history both reproduced the bad state.

- [x] New Autoscaffold commands inherit each extended scaffold end's deformation
  membership without changing original nucleotide coordinates, unselected
  directions, deformation parameters or earlier feature inputs.
- [x] Record the behavior version; preserve legacy replay. Restore later routing
  scopes during cached seek as well as independent command replay.
- [x] Focused tests cover end membership, unchanged original positions,
  save/reopen, seek with/without recovery, Undo/Redo and legacy behavior.
- [x] Recapture and inspect complementary views in the Feature Log guide, including
  before/after routing and the return from history scrubbing.
- [x] Add a mandatory multi-perspective geometry review to guide maintenance.


## ISSUE-193 — Atomistic inset depends on main representation during MD flex/playback (2026-11-14)

**Goal audit 2026-12-05 — CLOSED SOURCE CONTRACT / CURRENT CHECK.** md_inset_source.js owns
a representation-independent atom source, exact subset identities/topology and bounded five-
frame retention. Its five focused tests passed today. inset-exact-app.log is absent here;
the fix log’s 265-atom P1 parity and float tolerances remain historical evidence rather than
new numerical acceptance. Do not substitute coarse slab reconstruction when exact data are
pending.

- [x] Full flex/playback did not request atom coordinates, so the inset transformed
  native atoms from coarse nucleotide poses. Atomistic main views instead supplied
  real trajectory atoms, producing different inset geometry.
- [x] Give MD insets an independent exact source with selected-residue snapshots,
  PSF topology, bounded frame retention, stale-response rejection and direct atom
  interpolation. Hide pending exact data rather than reconstruct it from slabs.
- Read-only P1 check: all 265 saved-inset atoms, including inserts/attachments,
  match in Full and ballstick for flex means, saved frames and interpolated frames.
  Evidence: `.development-artifacts/inset-exact-app.log`.

## ISSUE-199 — Periodic-part guide exposes assembly rendering and Bend admission failures (2026-11-13)

**Goal audit 2026-12-05 — PARTIAL FIX / TWO DISTINCT FOLLOW-UPS.** Current
docs/guides/UX_LEDGER.md still marks GUIDE-UX-013 open for stale closure responses and the
0.515 nm six-unit residual; GUIDE-UX-011/012 document the earlier rendering/admission fixes.
Next: add request-identity protection for asynchronous closure readouts separately from
automatic curvature refinement. The exact manual setting is a reviewed workaround, not
evidence of automatic success. Preserve part/assembly ownership, the 0.5 nm threshold and
complete recorded construction for any new geometry review.

- [x] Shared assembly rendering replaces the source instance buffers; periodic
  continuation preview subsequently read a null color buffer and broke rendering.
  Retain the computed preview while shared rendering owns the buffers. Regression
  reproduces the former exception and checks unchanged preview transforms.
- [x] Owned Bend preparation rejected `route-for-polymerization` despite native
  replay supporting it. Admit it as an ordinary routing command with existing
  deadline and post-command bounds. Tests cover native append and process replay.
- [x] Reopening a Save As copy stamped its filename as the design name without
  recording that metadata change. Library open now records the real rename;
  independent replay and repeated-open idempotence are regression tested.
- [ ] Closure requests can display a stale response after a rapid count change.
- [ ] Automatic six-unit curvature for the guide's 6HB leaves approximately
  0.515 nm residual, just beyond the 0.5 nm threshold. The guide records an explicit
  60.3229° manual setting; automatic refinement remains follow-up work.
- Evidence and workflow handling: `docs/guides/UX_LEDGER.md`, GUIDE-UX-011–013.


## ISSUE-192 — Sequence work has no continuous nonblocking feedback (2026-11-12)

**Goal audit 2026-12-05 — FEEDBACK IMPLEMENTED / LATENCY TARGET OPEN.** Current
sequence_activity.js retains the shared activity owner; the ledger records queued writes,
draft preservation and local geometry updates as implemented. Its repeated
visible-completion measurements remain above one second. Next: measure one consistent
end-to-end resize workflow, separating server derivation, transfer and final paint, before
selecting another optimization. A single 981 ms substitution cannot close reliable subsecond
resizing. No new latency measurement or UI pass was performed.

- [x] Shared spinner spans queued sequence writes, geometry application, the final
  paint, generated-sequence checks, and debounced live hairpin/dimer rechecks.
  It never captures pointer events or disables sequence fields.
- [x] Sequence writes execute in order; a newer unsent draft supersedes an older
  queued draft. Closed/replaced document contexts discard queued writes.
- [x] Keep focused spreadsheet/Overhangs-panel drafts and their Set buttons alive
  through older responses; preserve 2D editor independence and existing Domain
  Designer/Connections focus handling.
- [x] Return atomic partial geometry for local resizes and same-length sequence
  changes; retain full geometry for posed/complex designs. Removes the follow-up
  full-design geometry fetch and intermediate scene rebuild.
- [ ] Subsecond resize completion: optimized server derivation, response/recovery
  serialization and duplicate visibility work; latest live resize completion
  ranges 1107–1648 ms. Same-length substitution reached 981 ms once,
  but repeated at 1150 ms; reliable subsecond completion remains unresolved.
- Validation and measured completion times: see fix log and
  `.development-artifacts/overhang-sequence-feedback-20261112/`.

## ISSUE-191 — QD_OH1 undo latency and passive-read head-of-line blocking (2026-11-12)

**Goal audit 2026-12-05 — CLOSED CACHE CONTRACT / PERFORMANCE RECHECK.**
history_body_cache.js hashes exact recovery-body contents rather than IDs and keeps cache
tags outside authored entries. Its six tests passed today. The fix log preserves redo
follow-up measurements and bounded preceding-source ownership; qd-undo-performance-20261112
is absent here. Thus current software checks do not establish a fresh subsecond end-to-end
result. Reuse the named QD browser latency harness under unchanged limits if current
performance qualification is required.

- [x] Profile the real VoltronCoreArmV2 sequence edit: 55.85 MB undo response,
  redundant deep copy, whole-owning-strand geometry footprint, duplicate display work.
- [x] Use content-verified history body reuse (including same-ID replacement and
  empty bodies), resolve replies against the exact acknowledged request cache,
  and retain the prior copy-on-write design as the diff baseline.
- [x] Stable domain ordinals bound partial geometry to changed domains: QD undo
  updates one helix / 63 nucleotides instead of four helices / 7,107 nucleotides.
  Partial geometry independently matches full recomputation.
- [x] Avoid unchanged selection/visibility notifications, preserve overlay hiding,
  compute atom visibility in one pass, lazily build identity-pose interpolation maps,
  and serialize complete local recovery after paint (flush on pagehide).
- [x] A slow passive read could hold an undo request for seconds before dispatch.
  Give undo/redo one bounded interactive lane; passive transports remain serialized.
- [x] Redo initially took 990/1,062/987 ms because undo removed the edited
  feature from the current acknowledgement source. Retain one preceding source,
  bounded by design/document scope, and reconstruct from that exact acknowledged
  source. After this fix, redo measured 688/905/899 ms, including the Redo menu.
- Browser timing is measured through the restored frame, with source-file hash
  checked and save endpoints blocked. Logs: `.development-artifacts/qd-undo-performance-20261112/`.
  Broad regression and final menu-path measurements are recorded in the fix log.

## ISSUE-190 — Shared overhang sequence resize moves root; undo retains stale arcs (2026-11-12)

**Goal audit 2026-12-05 — SOFTWARE FIX RECORDED / APP ACCEPTANCE STILL DEFERRED.** The fix
log records terminal-domain scoping, native reopened replay and junction-aware arc
invalidation, but explicitly leaves the app exercise as MV-66 because of the active-NAMD
smoke guard. The cited qd-oh1-resize-20261112 directory is absent. Retain that app review
gap rather than reading the checked ledger bullets as a completed real-source gesture. Next:
perform the bounded read-only/copied-source resize/Undo arc workflow when permitted; do not
rewrite the legacy source or alter root geometry without the recorded native path.

- [x] QD_OH1 in VoltronCoreArmV2 shares h_XY_17_25 with other overhangs.
  Sequence resize used the first crossover (bp 72), not its own root (bp 1223),
  and resized the whole shared helix. Resolve the selected strand's free end,
  preserve the root and shared helix span, and retain phase when a dedicated
  helix's bp origin shifts. Shrink-to-one and regrowth preserve root pose.
- [x] Undo restores backend topology exactly, but rendering guards compared
  explicit crossover/ligation records without strand-domain junctions. Include
  those endpoints and reject stale in-place/overlay paths on junction changes.
  Flush persistent arcs when Domain Designer closes after deferred edits/undo.
- Regression: both termini, shrinking/growing, saved/reopened independent replay,
  guarded publication, exact undo/redo, and real renderer-subscriber behavior.
  User source stays unchanged; the legacy design is diagnosis-only.

## ISSUE-189 — Late Slurm stderr makes complete downloads appear incomplete (2026-11-12)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED INVENTORY CHECK.** md_executor.py
refreshes remote_output_inventory after a size mismatch, updates expected sizes only when
local bytes exactly match the refreshed remote size, and preserves failure if SSH is
unavailable or mismatch persists. This matches the narrow late-stderr correction. The
historical 18-file repair and 105-test result are not new remote observations; no status,
files or paused/resumable state were altered here.

- [x] Gerling WITHOUT_EXTRA_T run created November 5 12:47: initial remote
  inventory said stderr was zero bytes; downloaded TIMEOUT message was 106 bytes.
  All trajectory/checkpoint bytes were present, but strict old-inventory matching
  left the job interrupted. Fresh remote inventory independently confirmed all 18
  files. Normal worker retry repaired saved status while preserving paused/resumable.
- [x] Refresh remote inventory on size mismatch; require an exact remote/local
  match before updating counts. Regression covers log growth, persistent mismatch,
  and unavailable SSH. Focused executor suite: 105 passed.

## ISSUE-188 — Zoom volumes omit extension and crossover base selections (2026-11-12)

**Goal audit 2026-12-05 — RETAIN IDENTITY FIX / EXACT SELECTION REVIEW.** Current atom
identity handling distinguishes extension_id/ext_k and insertion copy_k, while the ledger
names concrete zoom membership, backend identity and browser regressions. This audit did not
rerun their combined extension-only/crossover trimming workflow or inspect actual selected
atoms. Retain the software closure with that acceptance scope; if reopened, verify full
membership plus owning-strand metadata and JSON identity, not just the base-ref capture. No
coordinates or bonds were changed.

- Exact base refs were captured, but the zoom lookup omitted the crossover bead
  renderer and treated a partial backbone list as complete. Extension-only source
  trimming discarded the owning strand; isolated linker bases were excluded by
  the ordinary scene renderer's arc-ownership filter.
- Atomistic display JSON also dropped `extension_id`, `ext_k`, and `copy_k`, so
  exact extension/loop selections could not match the atoms they owned.
- [x] Merge complete display membership, retain exact insert/loop identity and
  strand metadata, copy native insert poses, and filter connector endpoints.
- [x] Preserve atom identity in JSON without changing coordinates or bonds.
- Regression coverage: zoom membership/display/persistence unit tests,
  `tests/test_zoom_volume_identity.py`, and `e2e/zoom_volume_bases.spec.js`.



## ISSUE-187 — Trajectory readiness rail loses live progress (2026-11-12)

**Goal audit 2026-12-05 — CLOSED EVENT CONTRACT / CURRENT CHECK.** animation_panel.js polls
readiness and forwards baking_progress to reportReadiness before subsequent event handling.
Four animation_readiness tests passed today. This supports the progress model, not a fresh
compilation/downloaded-video/browser rail acceptance. Keep buffered exact-frame readiness
distinct from blue work percentages and compiled-video validity; no unavailable frame is
inferred ready.

- [x] Player events dropped trajectory identity/range and compilation intercepted them
  before the readiness rail. Forward full progress before compiler handling, publish
  completion, poll cold preparation, and retain same-document readiness across row rebuilds.
- [x] Report actual buffered exact frames during progressive playback; unloaded/evicted
  pages stay dark. Blue work percentages remain distinct from green prepared frames.
- [x] Separate compiled-video rail and keyframe badges track successful saved/loaded
  videos; source, timing, smoothing and preceding-keyframe edits invalidate their status.
- Verification: unit coverage plus isolated browser checks for delayed loading,
  prepared completion, successful compilation and stale-video indicators.

## Full regression follow-up (2026-11-11)

**Goal audit 2026-12-05 — BROAD REGRESSION DEBT RETAINED; SCIENTIFIC REVIEW REQUIRED. Current mrDNA memory explicitly says production still uses the legacy decoder and the isolated candidate remains unapproved. The recorded corner clash and rod overlap failures are likewise not cleared by this audit’s focused software runs. Keep the full-suite watermark red; next actions are separate authorized molecular reviews/diagnoses with unchanged thresholds, not mass assertion updates. CPD remains opted out and no broad/scientific suite ran.**

- Synced upstream after committing the existing work. Full `just test` at
  `12958aee`: 21,492 passed, 8 failed, 26 skipped in 2,510.59 seconds.
- Corrected four stale test contracts: detached oxDNA workers no longer share
  the parent test's mocks/thread registry; empty zoom metadata is excluded from
  the v1 preservation digest; the rebuilt BigO fixture has 24,696 paired FEM
  sites rather than the former snapshot's 21,168; the high-resolution 6HB
  surface correctly exceeds the unchanged 128 MiB response budget.
- Marked the mixed-module CPD display parameter scientific, as required by the
  existing opt-in policy. Its underlying display-contract failure is not fixed
  or claimed as validated; ordinary runs now deselect it.
- Still failing: mrDNA zero-step mean error 0.691 nm (limit 0.10 nm), corner
  fold 13 clashes (limit 11), and rod generation rejected for DNA/gold overlap.
  Corner and rod reproduce independently. The mrDNA decoder defect is already
  documented in `memory/project_mrdna_bead_model.md`; its candidate remains
  unapproved. No geometry constants, placement, topology, or thresholds changed.
- Root cause: test expectations lagged current worker, preservation, fixture,
  and resource contracts. The chain failure is not a supervisor timing race:
  its in-process mocks never reached the detached worker.
- Final focused coverage: 50 passed; 1 CPD parameter deselected. Ruff and
  whitespace checks passed. Remaining owned pytest scratch was removed after
  checking live process references; compact logs and summary were retained.
- Evidence: `.development-artifacts/full-test-20261111/`. The full-suite gate
  remains red; focused validation does not clear the full-suite watermark.

## ISSUE-186 — Display-schema omissions and test contamination (2026-11-11)

**Goal audit 2026-12-05 — PARTIAL RESOLUTION / EXPLICIT CPD REVIEW.** The ledger separates
completed ordinary schema/injector fixes from the remaining CPD display packet. Current
test_part_transform_frontend_contract.py marks its cpd parameter scientific, matching the
session exclusion. Next: retain ordinary completed results and route the CPD packet mismatch
to an explicitly requested CPD contract review; do not update scientific reference data or
include that case in this general audit. Historical placement acknowledgements and
full-suite debt remain separate from that exclusion.

- [x] Classified `zoom_volumes` as presentation state; strict immutable publication
  admits only an empty ordinary list, preserving its closed scope. NAMD input
  identity excludes this display-only field. Added missing camera thumbnail,
  annotation formatting/name and keyframe annotation-selection fields to the
  bounded oxDNA archive copy schema. No simulation parameters or geometry changed.
- [x] Repair cancellation injection now restores before fixture cleanup even on
  an unexpected exception; context reset runs in a finally block. NAMD tests patch
  consumer-module bindings instead of global `json.loads` / `subprocess.run`.
- [x] Reviewed all eight native-placement incidents individually. Their tracebacks
  stop in leaked test injectors before placement comparisons or command launch;
  every recorded source hash is unchanged. Explicit acknowledgements are retained
  in `tools/native_placement_audit/reviews/20261112*.json`; original reports remain.
  The explicit gate is clear. Six corner clashes and zero 26hb clashes are retained
  as numeric evidence; no geometry oracle or golden changed.
- Validation: intermediate `just test-smart` selected FAST: 20,697 passed,
  45 failed, 90 skipped in 193.43 s, no new incidents and no per-test timing violators.
  All 44 display-schema/preservation failures subsequently passed in the 380-case
  focused run; 78 follow-up metadata checks passed. Two browser workflows passed
  after acknowledgement (22.8 s), including server download and offline playback.
- [ ] Remaining: `test_part_transform_frontend_contract.py::test_actual_complete_native_packet_is_accepted_by_frontend[cpd]`
  rejects the experimental CPD packet with “incomplete or unsupported display fields”.
  No CPD changes made: CLAUDE.md excludes that work unless explicitly requested.
  Needs a dedicated CPD contract review; this does not keep the placement latch active.
- Broad-suite debt remains: “DEFERRED: this change would have needed the FULL suite,
  but no test-dedicated session is open, so only the fast suite ran. Parked in
  .nadoc-slow-pending.” No guards, budgets or slow markers changed. Aggregate FAST
  time exceeded 90 s across 20,832 cases; no individual case exceeded 5 s.
- Evidence: `.development-artifacts/native-review-20261111/` (before/after logs,
  per-incident reviews, source hashes, numeric clash records, browser result).


## ISSUE-185 — Compiled-presentation control styling (2026-11-11)

**Goal audit 2026-12-05 — RETAIN UI CLOSURE / VISUAL REVIEW.** animation_compile.js contains
the Compiled video size select. The ledger records a styling regression and single active
modal correction, but provides no exact portable visual receipt here. Locate the browser
check/report before claiming current pixel or duplicate-modal acceptance; retain the
historical closure without a new app assertion. No compilation or export was initiated.

- [x] User reported the unstyled Video size selector. It now declares dark-theme
  colors, border, padding, typography and keyboard focus; a browser regression checks it.
- [x] New library modal is mounted outside mirrored sidebars after the browser test
  exposed duplicate picker controls. Opening now uses one active modal.


## ISSUE-184 — Unrelated view-volume host vetoes presentation export (2026-11-11)

**Goal audit 2026-12-05 — CLOSED / CURRENT HOST-ISOLATION CHECK.** view_volumes.js rejects
an incoming documentId that does not match its current owning document before registering
readiness, and rechecks ownership during pending work. All three view_volumes.idle tests
passed today. Full-app compilation/offline playback remains recorded historical acceptance
rather than a new export. This closure does not permit ignoring a genuine document switch.

- [x] Reproduced with a failing host-isolation unit test while validating Compile
  Presentation: a global presentation event for another document registered a
  readiness promise resolving false, so video capture refused a ready frame.
- View-volume hosts now ignore non-owning document events before contributing
  readiness. A real document switch during pending work still invalidates it.
- Full-app compilation and downloaded-file offline playback passed; regression
  lives in `view_volumes.idle.test.js`.


**Purpose.** A prioritized backlog of UX bugs / tech-debt, run as a tight per-session loop that
mirrors the `main.js` carve-up (`main_js_carveup.md` + `main_js_extraction_log.md`). One **phase** per
session; large issues decompose into phases. The metrics + difficulties ledger live in
`issues_fix_log.md`. Run each session FRESH (token cost scales with conversation length) — these two
files carry all the state a cold session needs.

**The core discipline (what makes this different from "just fix it"):**
1. **Reproduce + pin with a test FIRST**, before proposing any change. A bug you can't reproduce on
   demand, you can't prove you fixed. Write a failing repro (gesture e2e via `e2e/helpers/scene_harness.js`,
   or a unit test) — or, if a gesture is impractical to automate, a written **USER TODO** repro the user
   confirms. The repro is the acceptance test.
2. **THEN ask the user what behavior they want** (`AskUserQuestion`) — do NOT assume the fix. Several of
   these are UX-design calls, not mechanical bugs; the wrong "obvious" fix wastes a session. Ask after you
   can demonstrate the current behavior, so the question is concrete. **Capture the user's answer AS the
   test** where you can — the agreed Given/When/Then *is* the repro from step 1 (specification by example),
   so "what they wanted" and "what now can't regress" can't drift apart.
3. **Implement ONE phase**, gated like the carve-up (vitest green → smoke → app exercise).
4. **Update this ledger + the fix log** on the way out (check the phase box, correct stale notes,
   overwrite the handoff, add a metrics row). **DoD — record the root cause** (one 5-Whys line) **and the
   failed hypothesis** if you chased a wrong fix first, in the fix-log's Root-cause log; if the bug is a
   *class*, add a `LESSONS.md` entry. **On any reopen, log it + bump the reopen counter** — reopen rate is
   the metric that tells you whether your repro + root-cause depth are actually working (a rising rate =
   too-shallow 5-Whys). Distrust a single causal thread: three-layer/topology bugs are usually multi-factor.

> ⚠ **Same map-trust rule as the carve-up:** the "suspected locations" under each issue are *leads to
> verify*, not facts. Read the code and re-derive the real surface before investing. Locations were
> grepped 2026-06-05 and drift as modules move.

---

## ISSUE-183 — Transfer inputs and compact Alpine submission review (2026-11-11)

**Goal audit 2026-12-05 — CLOSED IMPLEMENTATION / APP RECEIPT MISSING.** md_submit_review.js
retains the compact estimate-details help button and tooltip assembly; md_job_wizard.js uses
shared numeric input factories. The cited submit-review-20261111 directory is absent here,
so the representative estimates/expanded-settings/Cancel browser acceptance was not
independently re-inspected. Keep required clearance decisions and errors visible; no
submission or cost estimate was authorized or executed.

- [x] User requested standard upload/download fields and a submission popup focused
  on ETA, cost and speed, with collapsed settings and tooltip explanations.
- [x] Reproduced unstyled numeric transfer controls with a failing regression.
  Shared input/button factories now supply the appearance; step 0.1 aligns with min 0.1.
- [x] Alpine review exposes only three estimate rows by default. Settings retains
  editable resource values and partition re-sizing; explanatory metadata and passing
  clearance diagnostics live in the question-mark tooltip. Required clearance decisions
  and submission errors remain visible. Numeric shortcut blocking now recognizes this dialog.
- Root cause: raw transfer inputs bypassed shared styling; the review printed all
  fourteen estimate/resource rows and explanatory notes at the same visual priority.
- App verified: real wizard transfer controls; real review component with representative
  estimates, expanded settings and cancel only. No job submission. Evidence:
  `.development-artifacts/submit-review-20261111/`.
- [x] 10,308 frontend tests passed / 1 skipped; 36 focused tests passed; live UI check passed; 25 smoke checks passed; lint and diff checks passed.
  Source unchanged and scratch cleanup verified. `main.js` LOC delta: 0.

## ISSUE-182 — Numeric shortcut scope and interrupted temperature edits (2026-11-10)

**Goal audit 2026-12-05 — CLOSED SHORTCUT CONTRACT / TEMPERATURE APP REVIEW.**
input/shortcuts.js checks contenteditable/form focus and visible dialogs/popovers before
numeric commands; its four focused tests passed today. The temperature-draft persistence and
live typing claims retain their recorded scope, but wizard-keyboard-20261110 is absent.
Retrieve or repeat the pending-response/focused-input app check before claiming current
temperature UX acceptance. No NAMD defaults or simulation parameters changed.

- [x] User requested number shortcuts disabled in popups and editable fields, and
  editable NAMD relaxation temperature with the Aksimentiev default.
- [x] Reproduced missing registry-level popup/focus guards and a pending protocol
  response replacing a focused temperature input (five failing regressions).
- [x] Numeric shortcuts now respect open dialogs and focused form/contenteditable
  controls. Temperature input stays attached across plan refreshes, preserving drafts.
- The stable live wizard already accepted typed temperatures; the failing hypothesis
  that relaxation never supports temperature was rejected. Aksimentiev tutorial
  step3 equilibration files specify 300 K for thermostat and barostat; keep that default.
- Evidence: `.development-artifacts/wizard-keyboard-20261110/`.
- [x] 10,272 frontend tests passed / 1 skipped; 115 focused checks passed; live typing/popup checks passed; 25 smoke checks passed; lint and diff checks passed.
  Source unchanged; browser and smoke scratch cleanup verified. `main.js` LOC delta: 0.

## ISSUE-181 — Wizard numeric defaults and literature integrator (2026-11-10)

**Goal audit 2026-12-05 — RETAIN PRESET FIX / APP RECEIPT MISSING.** md_job_wizard_model
tests explicitly distinguish literature/fast defaults and explicit overrides in
pinnedLadderIntegrator, matching the documented premature-global-default cause. Current
numeric controls use shared input factories. wizard-numbers-20261110 is absent here; no
preset-specific browser or integrator qualification was repeated. Preserve explicit user
overrides and do not infer authorization to change recorded timesteps or HMR.

- [x] Reproduced in the running app: unstyled NAMD temperature input had a white
  background with pale text; oxDNA defaults failed native step validation; an
  untouched literature selection still showed/pinned 4 fs and HMR.
- [x] User requested standard numeric fields with visible defaults and direct app
  confirmation. Use shared input styling, valid increments, populated stage editors,
  and the selected preset's integrator defaults; preserve explicit user overrides.
- The integrator regression was pinned with a failing unit test before correction.
  Root cause: `pinnedLadderIntegrator` injected the global fast default before the
  backend could apply the selected preset. Explicit choices remain authoritative.
- [x] Frontend: 10,267 passed / 1 skipped; final focused: 260 passed; direct app audit: passed; smoke: 25 passed; lint and diff checks passed.
- Validation evidence: `.development-artifacts/wizard-numbers-20261110/`.
## ISSUE-179 — Smoke setup timeouts during local presentation validation (2026-11-10)

**Goal audit 2026-12-05 — REPEATED SMOKE OBSERVATIONS / SPLIT FAILURE STAGES.** Later
candidate-scan observations overlap ISSUE-268; the original backbone-readiness and invisible
New Part input waits occur earlier and should not be collapsed into the same proven cause.
Current assembly_exit_cleanup.spec.js still builds its fixture through loadAssemblyWithParts
before exiting. Next: instrument those readiness boundaries and track each exact failure
with ISSUE-268 or ISSUE-180. Dedicated presentation checks are independent successes, not
evidence that the smoke fixture recovered.

- November 26 native-startup validation: isolated smoke again **26 passed / 2
  skipped / 1 failed**, with the same 60 s `assemblyInstanceCandidates` fixture
  timeout at `scene_harness.js:434`, before the exit assertion. Rendering-specific
  native/WebGL/WebGPU/export checks pass; no timeout/guard was relaxed.

- November 25 denoising validation: `just smoke` **26 passed / 2 skipped / 1
  failed**. Assembly fixture setup exceeded 60 seconds in
  `assemblyInstanceCandidates` (`scene_harness.js:434`), called from
  `_enterAssemblyAndFrame`; the exit assertion was never reached. Path tracing
  was not enabled in this flow. No timeout/guard was relaxed, and the unrelated
  assembly renderer/harness was not changed. Six focused denoising/export
  browser checks passed. Root cause of this setup timeout remains unverified.

- November 14 exact-inset validation reproduced the scaffold-mesh setup timeout
  in `assembly_exit_cleanup`; the two real-P1 inset app checks passed.
  Evidence: `.development-artifacts/inset-exact-smoke.log`.
- [ ] `just smoke`: 21 passed, two skipped, two failed before presentation mode
  was entered. `assembly_exit_cleanup.spec.js` timed out waiting for backbone
  meshes in `loadScaffoldedPart` (20 seconds). `smoke.spec.js` “Create dismisses
  the dialog and leaves the welcome screen” timed out filling the invisible
  `#new-design-name` input (30 seconds).
- The other New Part cases, console-error gate, and Close Session teardown passed.
  Root cause and repeatability remain unverified; do not attribute these failures
  to local presentation or mark the smoke gate green. No test limits were changed.
- Compact evidence: `.development-artifacts/animation-presentation/validation.json`.
- Sidebar follow-up: 22 passed, two skipped; only the assembly scaffold-mesh
  timeout repeated. The New Part creation case passed. Sidebar and presentation
  browser workflows passed independently. Evidence:
  `.development-artifacts/animation-sidebar/validation.json`.


## Zoom-list validation follow-up (2026-11-10)

**Goal audit 2026-12-05 — OPEN — SMOKE INFRASTRUCTURE FOLLOW-UP. The recorded before-close progress-appearance timeout is distinct from ISSUE-105’s after-close lingering overlay. Both and the assembly scaffold-mesh setup timeout remain unresolved by zoom-specific browser success. Next isolated repro must record whether progress was ever acquired, which owner held it and fixture readiness. No smoke/browser run occurred here; later green runs are not a root-cause analysis.**

- Zoom-list follow-up (2026-11-10): 21 passed, two skipped, two failed.
  The assembly scaffold-mesh timeout repeated. Close Session also failed before
  closing, waiting for `#op-progress.visible` (8 seconds, smoke.spec.js:342).
  No zoom entries are created by either failing smoke case. Root cause remains
  unverified; the smoke gate is not green. Evidence:
  `.development-artifacts/zoom-volume-entries/validation.json`.
  The same two failures repeated after pulling `84227195`; the complete zoom
  browser workflow passed. Follow-up: `.development-artifacts/zoom-volume-pull/validation.json`.


## ISSUE-180 — Square-lattice smoke request assertion fails (2026-11-10)

**Goal audit 2026-12-05 — REQUEST-WAIT FIX PRESENT / RECURRENT SETUP FAILURES.** Current
smoke.spec.js waits for a matching POST /api/design before reading lattice_type, replacing
the old fixed-delay assumption. It also drains sequence activity before the Close Session
geometry hold. The ledger records subsequent Honeycomb/GET404/setup failures, so the entire
bundle cannot be closed on those two fixes. Next: isolate actual creation completion, modal
lifecycle and matching document/request identity; preserve separate outcomes for Square,
Honeycomb and teardown. No new browser pass was performed.

- November 22 occupancy archive validation: 24 browser checks passed, two skipped,
  and Honeycomb creation hit the existing request timeout; isolated retry passed.
  Cloud-control absence and UV workflow passed. Workspace/session cleanup verified.
  Evidence: `.development-artifacts/occupancy-archive-browser.log` and
  `occupancy-archive-browser-retry.log`.

- November 22 2-base maps layout/export follow-up: 24 browser checks passed,
  two skipped, and the existing Honeycomb creation request timed out again.
  Its isolated retry passed. Progress/dropdowns/PNG+CSV downloads passed in-app;
  no test limits changed. Evidence: `.development-artifacts/two-base-v2-browser.log`
  and `two-base-v2-browser-retry.log`.

- November 22 2-base maps validation: full smoke plus the new app workflow had
  23 passes, two skips, and two document-creation failures (Honeycomb request
  timeout; console-gate document GET returned 404). Both passed isolated retries.
  The 2-base workflow passed on the first run. Root cause of the broad-run
  failures remains unverified; no smoke thresholds were changed. Evidence:
  `.development-artifacts/two-base-browser.log` and `two-base-browser-retry.log`.

- [x] November 16: await the matching creation request instead of a fixed 500 ms
  delay. The next full smoke run passed Square creation (25.3 s including UI work).
  The separate Close Session progress-overlay wait still failed; its fixture can
  leave sequence writes pending, which intentionally suppress geometry busy UI.
  The teardown test now awaits sequence completion before holding its display read.

- November 17 flexible-network validation reproduces Square `lattice_type`
  undefined at `smoke.spec.js:200`: 23 passed, two skipped, one failed.
  Dedicated network browser checks: three passed. New Part code is unchanged.
  Evidence: `.development-artifacts/flexible-network-smoke.log`.

- November 14 annotation-branch validation reproduced both recorded failures:
  Honeycomb request timeout and Square `lattice_type` undefined. Smoke: 22 passed,
  two skipped, two failed. No New Part code changed. Evidence:
  `.development-artifacts/annotation-branches/validation.json`.

- November 13 flex-settings validation reproduced the Square request assertion
  at `smoke.spec.js:200`; Honeycomb also timed out waiting for its creation
  request. Both dedicated flex app checks passed. The New Part path was unchanged;
  evidence: `.development-artifacts/flex-settings-smoke.log`.
- [ ] During inset zoom-button validation, `just smoke` passed 22 checks and
  skipped two, but `smoke.spec.js:180` expected captured `lattice_type` SQUARE
  and received undefined. The focused rerun reproduces the failure.
- The test waits a fixed 500 ms after submitting New Part. Root cause is not
  established; investigate request capture and the New Part submission path.
  No changes to that path were made for inset zoom controls.

## ISSUE-177 — Junction bases missing from spreadsheet and default drill (2026-11-04)

**Goal audit 2026-12-05 — CLOSED UI SCOPE / TRACKED AUDIT INSPECTED.**
docs/audits/extra_base_ui_20261104.json is present and records both connection types, exact
copyable sequences/selection ownership, source hashes, 40 insert runs/226 bases and the
corrected initial scrollIntoView test fixture. That is a UI/read-only source-table audit,
not a certificate for current D003 molecular geometry or provenance. No D003 file or
junction sequence was modified or republished.

- [x] D003's forced-ligation inserts were absent from both strand spreadsheets;
  ordinary crossover inserts used brackets that polluted copied sequences.
  Default picking omitted the separate insert mesh, and selection reconciliation
  recognized only ordinary crossovers as owners of `__xb__` base references.
- A shared projection matches both endpoints along the ordered strand path,
  includes both connection types and loop/skip offsets, and uses CSS arcs without
  clipboard characters. Length and selected-letter highlighting include inserts.
- Default and Strand picking include the insert mesh with its actual strand owner
  and simulation-index base key. Atomistic drill uses the same identity; forced
  ligation references survive refresh. No molecular sequence or geometry changed.
- D003 read-only check: 40 inserted runs / 226 bases, with all sequence lengths
  agreeing. The real browser verifies strand→base, explicit Base parity, refresh,
  arc decoration, selected letters and exact clipboard text. Tests construct
  temporary parts through recorded editor commands and remove their artifacts.
- Validation: [audit](docs/audits/extra_base_ui_20261104.json). `main.js` LOC delta: 0.

## ISSUE-176 — Helix update discards unedited routing properties (2026-11-04)

**Goal audit 2026-12-05 — CLOSED VERSIONED CONTRACT / SOURCE CONFIRMED.**
part_structural_commands.py branches helix-update at version 2 to preserve unedited fields;
part_proof_commands advertises authoring version 2 while supporting versions 1 and 2. This
matches the stated compatibility boundary. Retain the recorded 35 native routing/history
checks; this audit does not re-author D003 spacing or certify its geometry. No helix pitch,
twist or physical constant was changed.

- [x] Authoring D003's published 3 nm helix pitch exposed `helix-update` replacing
  the complete Helix from four editable fields, dropping its grid/frame ownership,
  deletion marks and nondefault twist. This prevented truthful axis editing.
- The existing public PUT operation now shares the pure structural builder and
  records version2 updates preserving unedited fields. Version1 replay retains
  historical replacement semantics. No molecular constants changed.
- All 35 native routing/history checks pass, including saved v2 proof and the
  v1 compatibility oracle. D003 records each source-derived spacing edit.

## ISSUE-175 — Agent replay repeatedly copies recovery caches (2026-11-04)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED CACHE EXCLUSION.**
recorded_review_process.Process normalizes updated state with
model_dump_json(exclude={feature_log}), then preserves the previous prefix separately before
appending the actual command. test_agent_structure_guard.py retains a regression rejecting
serialization of accumulated recovery payloads. This matches the optimization without
weakening proof. No long recipe, saved structure or guard publication was executed in this
audit.

- [x] D003's 1,592-command native recipe exposed quadratic copying of accumulated
  recovery snapshots in `Process.apply`'s molecular-state normalization. The
  original guard verified/published the part, but spent minutes copying caches
  that independent proof expressly does not use as evidence.
- Normalize the molecular/document state without serializing `feature_log`;
  preserve its existing prefix separately as before. Every command still executes,
  and final authoring/physical comparisons and publication refusals are unchanged.
- Regression rejects recovery-cache serialization during replay. All 20 guard
  tests pass, including hidden atom, unknown operation and private-command refusals.

## ISSUE-174 — Legacy D003 scripts bypass native construction history (2026-11-04)

**Goal audit 2026-12-05 — RETAIN GUARDED WORKFLOW / SPECIMEN QUALIFICATION REVIEW.**
tools/design_archive/shared_pipeline.py imports guarded publish/audit, verifies pinned
sources and refuses unqualified extraction profiles or incomplete native compilation. Its
source checks distinguish native reference documents from image/sequence evidence. Retain
D003’s recorded compilation/replay scope; it does not qualify other catalog entries or
certify today’s D003 bytes. No reconstruction, molecular fitting or publication was
performed.

- [x] User requested unified All Origami → Shared Designs authoring with complete
  feature histories. The D003 helpers directly wrote `design.to_json()` after
  importing an image-derived graph and fitting poses; sidecar scripts were not
  executable construction history.
- Legacy snapshot publication now fails `AGENT_PROCESS_REQUIRED`. Existing recorded
  parts flow through one shared detection/fit/guarded-publication workflow; explicit
  operation recipes start from empty roots using real editor recorders. Independent
  saved/reopened replay, all-nucleotide rigidity and coarse clearance are checked.
- [x] D003 now compiles directly from the source PDF: Tables S2/S4 resolve all
  210 staples, including 226 explicit bridge bases. Two independent native builds
  agree exactly in molecular data and fitted panel poses; saved ordinary-load
  replay verifies all 1,692 commands. Native export preserves all 14,281 bases.
  The publication-specific profile and residual rigid-fit junction strain are
  documented; other catalog entries remain unqualified for native compilation.
- Focused regression coverage: `tests/test_shared_origami_pipeline.py`.

## ISSUE-173 — Backend regression findings during shared-workspace setup (2026-11-04)

**Goal audit 2026-12-05 — PARTIAL FIX / REMAINING ENVIRONMENT AND CPD DEBT.** The /mnt/f
ENODEV failure is now reproduced and fixed: optional mounted/browse locations that raise
OSError are omitted without breaking an accessible directory. Two new
mounted-drive/browse-root cases failed before the fix; all 29 filesystem-navigation/archive
tests pass afterward (5.56 s), including the original archive API listing/mkdir case. Other
CPD contract, proof timing and different VR test contamination observations remain separate;
the ISSUE-234 build-test fix is not evidence about every VR mock. No broad regression
watermark, simulation or app check is claimed.

- D003 qualification follow-up: FAST 20,601 passed / 19 skipped / seven failed
  (554.04 s). The capabilities assertion now includes helix-update v2; all 24
  group-version tests pass. Auto-crossover proof hit its synchronous deadline in
  the broad run and passes unchanged in isolation (0.15 s call). Five existing
  failures remain: four unavailable `/mnt/f` enumeration cases and the CPD
  display contract. Broad suite not repeated after the assertion correction;
  FULL remains deferred. Three timing outliers pass isolated at 4.51/3.77/3.32 s;
  no guard, budget or classification changes. Compact evidence:
  `experiments/origami_publication_catalog/recovery/d003_20261104.json`.

- Follow-up All Origami FAST run: 20,592 passed, 19 skipped, eight failed.
  Two obsolete image-workflow snapshot expectations were updated for the user's
  mandatory construction protocol; all 21 focused workflow/import checks pass.
  Six unrelated failures remain: four unavailable-drive enumeration cases, the
  CPD display contract, and VR tab-gallery's shared subprocess mock observing
  a background trajectory-precompute call. The earlier preview-timeout case
  passed in this run. Broad suite was not repeated after the focused correction.
- Timing triage: branch cold replay 5.37s, six-helix routing edit 5.20s, joined-path
  replay 5.07s in the broad run. These execute native routing plus cold-worker
  proof/edit/undo, not external scientific engines. Isolated calls pass in
  3.05s/3.55s/3.40s; retain critical proof coverage, with no budget/marker changes.
  Evidence: `.development-artifacts/shared-origami-validation.json` and matching logs.

- [ ] Resolve independent failures from `just test-smart --base HEAD` (FAST):
  20,584 passed, 19 skipped, six failed. Evidence:
  `.development-artifacts/shared-workspace-test-smart.log`.
- Four directory-picker/archive tests fail because `routes_fs._locations()` calls
  `Path('/mnt/f').is_dir()` on an unavailable WSL device and propagates `OSError(19)`.
  Existing repros: `test_job_archive.py::TestRoutes::test_fs_listdir_and_mkdir` and
  three `test_fs_navigation.py` cases. This is separate from the Library metadata walker.
- `test_part_transform_frontend_contract.py`'s `[cpd]` case rejects incomplete or
  unsupported display fields. CPD work is outside this task; review scientific
  exclusion policy before selecting any follow-up CPD tests.
- `test_part_strict_deformation_preview_http.py`'s cancellation `[twist]` case
  receives `time_limit` at preview creation and then assumes `preview_id` exists.
  The run does not establish whether this is load-sensitive or deterministic.
- Timing triage: joined-path cold replay/edit (5.70 s), mocked headless production
  continuation (5.41 s), seamless extrusion reroute/replay (5.20 s), and the failed
  preview test (5.06 s). These involve worker/replay or mocked lifecycle work;
  no real simulation was selected intentionally. Do not reclassify the timeout as
  inherently heavy or raise budgets based on this single concurrent run. Targeted
  diagnosis/classification remains outstanding; no guards were changed.
- Shared workspace validation itself: five focused tests, live Library endpoint,
  and lint passed. No failure trace passes through the changed listing helper.

## Session kickoff prompt (paste at the start of a fix session)

**Goal audit 2026-12-05 — PROCEDURAL SECTION REVIEWED, NOT AN ISSUE CLOSURE. This is an older reusable fix-session template. Current user-authorized whole-ledger audit and CLAUDE.md govern this session; the template does not require an unsolicited pull/rebase, commit, broad sweep or repeated UX question for mechanical fixes already authorized. Preserve molecular authorization, focused verification and module ownership requirements. No repository synchronization or commit was performed.**

```
Address the next issue in issues_ledger.md (the "fix next issue" loop).

READ FIRST, in order:
1. issues_ledger.md — START with the "Next-session handoff" block (names the recommended
   issue + phase). Then read that issue's dossier.
2. issues_fix_log.md — conventions + difficulties ledger (don't repeat a logged dead-end).
3. .claude/rules/main-init.md — the module map + test harness + "don't grow main.js" rules.

PROTOCOL (do not skip step 1-repro or step 2-ask):
1. Reproduce the bug and PIN IT WITH A TEST (failing gesture e2e / unit test, or a written
   USER TODO repro the user confirms). Demonstrate the current broken behavior before touching code.
2. ASK the user what behavior they want (AskUserQuestion) — these are UX calls, not just
   mechanical bugs. Do not assume the fix.
3. Implement ONE phase. Route the fix through the already-extracted module that owns the code
   (ui/ scene/ app/), NEVER back into the main() closure — see "Don't grow main.js" below.
4. GATE: just test-frontend TEST_FILE… green (≥1 test pinning the fix), plus the relevant app/browser flow. Broad sweeps follow CLAUDE.md’s separate regression-session policy.
5. Update issues_ledger.md (check the phase box, fix stale notes, overwrite the handoff) +
   add a row to issues_fix_log.md. Record the root cause (5-Whys) + any failed hypothesis in the
   fix-log's Root-cause log; on a reopen, bump the reopen counter. Class-of-bug → LESSONS.md.

HARD RULES: git pull --rebase origin master before starting; don't push/amend; one phase per
commit; don't touch _PHASE_*, backend topology invariants, or rendering invariants without
asking. Use `rg` not `grep` on main.js (grep treats it as binary — silently returns nothing).
```

---

## Don't grow main.js (the prime directive of this loop)

**Goal audit 2026-12-05 — PROCEDURAL MODULE-OWNERSHIP RULE REVIEWED. Audit changes remain in existing backend helpers, tests and ledger/evidence documents; frontend main.js has no session diff. This section is development guidance, not an outstanding product defect. No extraction or new composition-root work is implied by the audit.**

main.js is the worst structural debt in the repo and the carve-up loop is actively shrinking it
(16.5k → ~7.5k LOC). A bug-fix session must NOT undo that. This is one instance of the project-wide
**module-first law** that also governs feature work — see [FEATURE_DEVELOPMENT.md](FEATURE_DEVELOPMENT.md)
(the general statement: `main.js` only ever gains imports + factory inits + thin wiring; a fix/feature
commit leaves its LOC flat or lower). Rules:

- **Fix in the module that owns the code, not in main.js.** Most of these subsystems are already
  extracted (`ui/selection_filter.js`, `scene/assembly_pointer.js`, `app/lifecycle.js`,
  `ui/primitives/context_menu.js`, …). The fix + its test belong there.
- **If the buggy code is still inline in main.js:** prefer **extract-then-fix** (do the carve-up
  extraction for that region first, per `main_js_carveup.md`, then fix in the new module). If the
  extraction is out of scope for the session, make the **minimal inline patch** and log the region as a
  future extraction target in `main_js_carveup.md`. Never add a *new* cohesive block to the closure.
- **Every fix gets ≥1 test** that fails before and passes after (the repro from step 1, promoted to a
  committed test). Pure logic → vitest; gesture → `scene_harness` e2e; un-automatable → a USER TODO the
  user signs off (logged as such, mirroring the carve-up's accepted caveats).
- **Reuse the harness:** `src/test-helpers/{mock_store,factory_dom}.js`, `e2e/helpers/scene_harness.js`,
  `just smoke` (console-error + teardown gates), `just test-frontend-watch` for the tight loop.

---

## Intake — where issues come from

### Selected NAMD details remain terminal after an external restart (2026-11-04)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED LIFECYCLE.** md_jobs_panel.js compares
previousSelected.status with the reconciled selected status and reopens detail on change.
md_jobs_panel.test.js retains the external-restart selected-detail/socket regression. The
live Firefox and DOM checks below are historical acceptance, not a simulation run or current
browser check. No warning-policy work was promoted from the isolated copy.

Fixed, visually reproduced in the user's Firefox tab for cis-anti production
`949886d10003`. The live job row/header and Pause run control showed running at
172,500 steps, while the selected timeline retained a failed reseed and 0/100 ns.
Native PID 627917, the API and growing restart output all confirmed running.
Deselecting/reselecting the same row refreshed the timeline to a completed
reseed and running production at 0.72/100 ns, without a page reload or any
simulation restart. `_fetchJobs` in `frontend/src/ui/md_jobs_panel.js` replaces
the list and repaints controls but does not apply the new selected job to its
detail panel. A terminal selection also disarms `mdWatchdogDecision`. An external
start therefore needs to refresh the selected detail and reopen its live status
socket when list reconciliation observes terminal-to-active. The panel now
reopens the selected detail on list-observed status changes and rejects stale
terminal REST responses after a newer detail request. A DOM regression reproduces
the original failure and checks timeline recovery plus one status socket.
Warning-only policy work remains in
the isolated copy recorded by `.development-artifacts/md-warning-policy-location.json`.

### CPD display-contract regression found during HMR validation (2026-11-04)

**Goal audit 2026-12-05 — OPEN / DISPLAY CONTRACT REVIEW.** Current
features/transform_preview_display.js still defines a closed photoproduct
representation_geometry map with backbone_position, base_position and frame_rotation;
display_crosslinks and bond_sites are absent. Do not close this intake based on unrelated
empty-loop/schema fixes. It overlaps the CPD remainder of ISSUE-186. Next: reconcile the
actual native packet with the strict frontend schema and add rejection/acceptance coverage
under the applicable CPD authorization. No excluded CPD test or scientific run was
performed.

Open, outside the integrator change: `tests/test_part_transform_frontend_contract.py::test_actual_complete_native_packet_is_accepted_by_frontend[cpd]`
fails with `Comparison unavailable: incomplete or unsupported display fields`.
The unchanged frontend `transform_preview_display.js` photoproduct schema rejects
the current native CPD payload: `cpd_representation.py` emits `display_crosslinks`
and `representation_geometry.bond_sites`, which that strict schema does not list.
Reproduced by the required FAST sweep (20,532 passed, one failure). These display
files were not modified by the HMR work. Evidence:
`.development-artifacts/cpd-hmr-20261104-launch/test-smart.log`.

Two sources feed this ledger:
1. **Direct triage** — the user reports a UX bug / tech-debt smell; it gets a dossier here.
2. **Push from the sibling loops (the carve-up + manual-validation loops).** When a carve-up extraction
   session (`main_js_carveup.md`) trips over a bug — in the region it's lifting or adjacent to it — that
   session adds a new `ISSUE-N` dossier here (symptom + repro + suspected location), **even if it fixed
   the bug the same session** (then it also marks the issue `[x]` DONE and adds an `issues_fix_log.md`
   row). This keeps every user-facing bug visible to the fix loop instead of dying in the carve-up's
   *extraction difficulties ledger* (which is for extraction dead-ends only). Likewise a regression the
   manual-validation loop surfaces (`manual_validation_debt.md` → REGRESSION FOUND) opens an issue here.

A bug pushed in already-fixed still earns a dossier + fix-log row — the record is the point.

---

## Priority / sequencing

**Goal audit 2026-12-05 — STALE AGGREGATE PRIORITY TABLE — INDIVIDUAL AUDITS GOVERN. The August/October ordering and blanket closed/open claims are historical, superseded by the dated audit on each title/date and later qualification. In particular ordinary grouping/deformation qualifications must not be reopened solely from this old next-task text. Open roll-return, assembly animation/export, performance and molecular-policy reviews retain their individual next actions. This audit categorizes them without inventing a new user priority or archiving evidence.**

Ordered for the loop. Functional bugs with a bounded surface come before big UX overhauls that need
design decisions + research (so early sessions build the loop's muscle on tractable wins).

**Rebuilt 2026-08-08.** This table is the authoritative open set. Closed dossiers retained below are
historical only and should move to `issues_ledger_archive.md` during the next archive compaction.

**Active October 15 user override:** finish standard-part geometry first. G1's
ordinary grouping omission is focused-fixed (ISSUE-99); the next item is the
reproduced bend/twist preview lifecycle defect (ISSUE-100). The older ordering
below remains background backlog, not the active geometry delivery sequence.

| Order | Issue | Type | Size | Needs UX research? |
|-------|-------|------|------|--------------------|
| **→ 1** | **ISSUE-22** oxDNA/MD roll-return staleness remains user-confirmed broken after multiple fixes (promoted from MV-OXSTALE). | correctness / workflow | medium | reproduce exact gesture |
| 2 | **ISSUE-23** Assembly animation keyframes persist `configuration_id`, but the playback engine never reads it (promoted from MV-8). | functional bug | medium | no |
| 3 | **ISSUE-21** Exported animation video has three shared-frame-loop defects. | export correctness | medium | no |
| 4 | **ISSUE-19** Scaffold routing may extend through a linker/staple while validation misses the double occupancy. | routing correctness | medium | no |
| 5 | **ISSUE-18** Scaffold helpers can nick/ligate staple strands because two filters are missing. | routing correctness | small | no |
| 6 | **ISSUE-20** Fast-suite timing measures contended wall time and misclassifies healthy tests. | test infrastructure | medium | no |
| 7 | **ISSUE-11** Deformed-continuation helices carry `grid_pos=None`; obvious repair is Three-Layer-sensitive. | data model | small if approved | decision required |
| 8 | **ISSUE-8** Multi-section autoscaffold end-turn policy remains decision-gated; re-probe reachability before accepting the old “default-off” claim. | routing correctness | medium | decision required |
| 9 | **ISSUE-13** Strand-end resize still uses the questioned axis endpoint convention. | geometry | small | ask-first |
| 10 | **ISSUE-12** `cluster_create` still falls through the generic move/rotate feature-log branch. | functional bug | small | no |
| 11 | **ISSUE-1** Context-menu consolidation remains a large multi-phase UX program. | UX / debt | large | decisions banked |
| 12 | **ISSUE-59** Creating an all-helix cluster drops the lattice placement cluster and produces a saved design that cannot reload. | persistence / cluster correctness | triage | no |
| 13 | **ISSUE-60** Extrusion into fresh cells leaves new helices outside the default placement cluster; moving that cluster moves only the original cells. | geometry / cluster correctness | triage | no |
| 14 | **ISSUE-70** Free Join can reject an otherwise attachable brace when the maximum precursor connection set contains a connector-only cycle. | Join correctness | triage | attachment policy |
| 15 | **ISSUE-71** Native import can reverse derived flexible-connector anchor order and change connector nucleotide positions. | persistence / geometry | triage | geometry review |
| 16 | **ISSUE-80** Assembly cold loading and Full frame rates remain costly; validated prepared CG switches are fast, but load/GPU targets remain unmet. | performance / responsiveness | medium | no; load/FPS targets unmet |
| done | ~~**ISSUE-16**~~ ✅ FIXED — all relevant `eigsh()` calls now pass deterministic `_eigsh_v0(...)`; focused verification still owed before archival. | reproducibility | — | — |

ISSUE-8 and ISSUE-11 remain decision-gated. Closed ISSUE-9/14/15/16/17 belong in the archive, not in
future priority calculations.

---

## ISSUE-1 — Too many context menus (UX + tech debt)

**Goal audit 2026-12-05 — PARTIAL / UI CONSOLIDATION REVIEW.** Current frontend/index.html
still contains blunt-end-ctx-menu; spreadsheet.js, assembly_context_menu.js and
empty_space_menu.js still build bespoke menus. overhang_orientation_menu.js uses
createContextMenu, and cadnano-editor/main.js now uses it for a strand menu, so the June
inventory is not a complete current migration map. The former overhang_binding_menu.js path
is absent and must be traced before treating its historical migration as present under that
name. Next: refresh the per-builder inventory and complete bounded migrations with
factory/app coverage using the already approved distinct-editor/global-section spec. No new
product decision is needed for the previously approved Phase 2 scope.

- **Status:** Phase 1 `[x]` DONE 2026-06-05 (inventory + spec). Phase 2 `[~]` IN PROGRESS — **2a-binding `[x]` DONE 2026-06-05** (overhang-binding menu migrated); **2a-orientation `[x]` DONE 2026-06-05** (overhang-orientation menu migrated → `ui/overhang_orientation_menu.js`; primitive gained a `{ type:'custom', el }` passthrough for the rep flyout; main.js −83 LOC; 16 vitest tests); 2a-blunt `[ ]`, 2b–2e `[ ]`. Phase 3+ `[ ]` (content cleanup).

### Phase 1 OUTPUT — inventory + target spec (banked 2026-06-05)

**Inventory (18 builders, 3 editors; only 3 use the shared `createContextMenu` primitive):**

| Target | File | Primitive? | Editor | Items |
|--------|------|-----------|--------|-------|
| Assembly part instance | `ui/assembly_context_menu.js:52` | bespoke | Assembly | Repr, Move/Rotate, Define Connector, Fixed, Allow Part Joints, Show/Hide, Edit Part, Duplicate, Polymerize, Group, Ungroup, Delete |
| Assembly linker | `scene/assembly_pointer.js:554` | ✅ shared | Assembly | (header), Relax linker |
| Assembly belt path | `scene/assembly_pointer.js:605` | ✅ shared | Assembly | (header), Attach part to belt |
| Blunt end ring | `main.js:2897` | bespoke | Design | Extrude, Bend, Twist |
| Overhang orientation | `main.js:2813` | bespoke | Design | Edit/Reset Orientation, Set Label, Generate OH binding strand, Representation ▸, Open Overhangs Manager, Clear All Overhangs |
| Overhang binding | `main.js:1688` | bespoke | Design | (header), Bind/Unbind, Delete binding |
| Spreadsheet strand row | `ui/spreadsheet.js:362` | bespoke | Design | Go to strand |
| Spreadsheet 5′ cell | `ui/spreadsheet.js:633` | bespoke | Design | Go to strand, Clear sequence |
| Spreadsheet seq cell | `ui/spreadsheet.js:664` | bespoke | Design | Go to strand, Set binder sequence, Clear sequence |
| Spreadsheet 3′ cell | `ui/spreadsheet.js:699` | bespoke | Design | Go to strand, Clear sequence |
| cadnano strand | `cadnano-editor/main.js:1597` | bespoke | Cadnano | Make Active/Reference, Convert to OH binding strand, Convert to scaffold, Edit extensions |
| cadnano crossover/ligation | `cadnano-editor/main.js:1847` | bespoke | Cadnano | Add/Edit extra bases, Delete |
| cadnano overhang | `cadnano-editor/main.js:1488` | bespoke | Cadnano | Set name, Generate binding strand |
| Empty 3D space | `scene/empty_space_menu.js:13` | bespoke | Design | Extrude |
| Plate / pathview / sliceview canvases | `ui/plate_view.js` / `ui/overhang_pathview.js` / `cadnano-editor/sliceview.js` | bespoke | both | (contextmenu *suppressed* via preventDefault only — no menu) |

> ⚠ Locations grepped via Explore 2026-06-05; verify each line before editing (they drift). cadnano `pathview.js:4681` is a *router* that dispatches to the three cadnano builders above — not a 4th menu.

**Duplicates / dead items found:** cross-editor doubles (strand→reference, overhang labeling, generate-binding-strand — design vs cadnano, implemented twice w/ different UX); "Go to strand" ×4 + "Clear sequence" ×3 in spreadsheet; global/bulk actions ("Open Overhangs Manager", "Clear All Overhangs") hanging off a single-overhang menu; z-index sprawl (1000→9999→10000); 3 different dismissal mechanisms.

**TARGET SPEC (user AskUserQuestion decisions, 2026-06-05 — these gate Phases 2–3):**
1. **Shape = fewer-but-still-multiple.** NOT one-unified-menu-per-type. Goal is to cut redundant menus + dead items and make the surviving menus consistent — not to collapse everything into a single per-type menu.
2. **Primitive first (Phase 2 = pure migration, NO behavior change).** Migrate all 15 bespoke menus onto `createContextMenu` → one positioning/dismissal/z-index/keyboard impl. ≥1 factory test per migrated builder. Kills the z-index sprawl + 3 dismissal mechanisms. This phase ALSO discharges the inline Assembly-menu carve-up extraction debt (satisfies the interleave rule — `assembly_context_menu.js` is already its own module, so migrating it IS the unification).
3. **Editors stay DISTINCT.** Design vs cadnano keep separate builders; clean up within each editor. Accept the design↔cadnano duplication (strand→reference, overhang labeling, generate-binding-strand stay doubled) — do NOT build a shared cross-editor builder.
4. **Global/bulk actions stay in-menu but in a separated section.** Don't move them to a sidebar. Put global actions (e.g. overhang menu's "Open Overhangs Manager" + "Clear All Overhangs") in a clearly-separated bottom section using the primitive's `separator`/`header`, visually distinct from per-object actions.

**Refined phase plan (post-spec):**
- **Phase 1** ✅ inventory + spec (this).
- **Phase 2 — primitive migration.** All 15 bespoke menus → `createContextMenu`, pure consolidation, ≥1 test each. LARGE — recommend splitting per file-group to keep each session cheap & reviewable: **2a** design-editor main.js menus (blunt-end / overhang-orientation / overhang-binding), **2b** spreadsheet (×4 menus), **2c** `empty_space_menu.js`, **2d** `assembly_context_menu.js` (= the carve-up extraction), **2e** cadnano-editor menus (×3). Each sub-phase: migrate verbatim → factory test → smoke → app exercise. main.js LOC Δ ≤ 0 (menus 2a move OUT of main.js into a module as part of migrating).
  - **2a is itself split (the 3 menus differ a LOT in migration cost — verified 2026-06-05):**
    - **2a-binding `[x]` DONE 2026-06-05** — overhang-binding menu → `ui/overhang_binding_menu.js` (clean dynamic builder, header + Bind/Unbind + Delete). Required a tiny reusable `danger` flag on the primitive (`context-menu__item--danger` + CSS). main.js −81 LOC. 9 vitest tests.
    - **2a-orientation `[x]` DONE 2026-06-05** — overhang-orientation menu → `ui/overhang_orientation_menu.js` (Edit/Reset Orientation, single-overhang Set Label/Generate, rep flyout, Open Manager, Clear All danger). Extended `createContextMenu` with a reusable `{ type:'custom', el }` HTMLElement passthrough (the rep flyout from `createRepresentationMenuItem` rides in as a custom item — `selection_manager.js:420` uses the same flyout and is now a cheap future migration). main.js −83 LOC. 16 vitest tests (12 menu + 4 primitive-custom-item). `danger` flag covers "Clear All Overhangs".
    - **2a-blunt `[ ]`** — blunt-end menu is NOT a builder: a **static HTML element** `#blunt-end-ctx-menu` (index.html) with three heavy pre-wired handlers (`blunt-extrude/bend/twist-btn-ctx` at `main.js:~2974`, bodies launch slice-plane / deform tool / set mode-indicator). Converting → dynamic `createContextMenu` means moving those 3 handler bodies + deleting the static element. Largest & riskiest of the 3 — do it as its own phase.
- **Phase 3+ — content cleanup (one target-type per phase).** Apply the spec: separate the global section in the overhang menu (decision 4), normalize "Go to strand"/"Clear sequence" labels+ordering in spreadsheet, remove any dead/unguarded items (e.g. cadnano "Generate binding strand" already-bound guard), consistent ordering (primary top / destructive bottom). Factory test per revised menu.

### Original dossier (pre-Phase-1 — leads, superseded by the inventory above)
- **Symptom (user):** for any right-clickable location there are often multiple/overlapping context-menu
  items; the UX is confusing. Needs unification + revision.
- **Repro (to pin):** right-click each target type (bead/strand, overhang, blunt end, empty space,
  assembly part, cadnano grid, spreadsheet row, plate well) and catalogue the menu(s) shown + duplicate /
  conflicting items. A written inventory table IS the repro here (this is a survey bug, not a single
  broken gesture).
- **Suspected locations (verify):** there's a shared primitive `ui/primitives/context_menu.js`
  (`createContextMenu`) but it's inconsistently used. Distinct `contextmenu` listeners live across
  `scene/selection_manager.js`, `scene/assembly_pointer.js`, `ui/assembly_context_menu.js`,
  `scene/empty_space_menu.js`, `scene/slice_plane.js`, `scene/domain_ends.js`,
  `scene/cross_section_minimap.js`, `ui/overhang_pathview.js`, `ui/spreadsheet.js` (×4),
  `ui/plate_view.js`, `ui/strand_length_histogram.js`, plus the cadnano-editor (`pathview.js`/
  `sliceview.js`). **≥12 independent menu builders** — that's the tech debt.
- **Decomposition into phases (proposal — confirm with user before committing to it):**
  - **Phase 1 — inventory + design.** Build the full right-click → menu(s) → items table. Identify the
    duplicates/conflicts. ASK the user which items belong where, what should merge, what's dead. Output: a
    target menu spec (no code). *This phase is the "ask" — it gates all later phases.*
  - **Phase 2 — unify the primitive.** Migrate every builder to `createContextMenu` with one consistent
    structure (positioning, dismissal, sectioning, keyboard). No behavior change yet — pure consolidation
    + tests. Shrinks the per-site boilerplate.
  - **Phase 3+ — apply the spec.** One target-type per phase: revise its menu to the agreed spec, remove
    dead/duplicate items, add a factory test per menu.
- **UX research (starting points, NOT decided):** progressive disclosure (show the 3-4 common actions,
  "More…" for the rest); consistent ordering (primary action top, destructive bottom, separated);
  context-scoped sections vs one flat list; avoid menus that differ only by which layer was clicked.
  Research deliverable, if the user wants it: a short comparison of how Blender / Figma / cadnano-style
  tools scope right-click actions to the hovered object. Park it in this dossier when produced.
- **Open questions for the user (ask in Phase 1, after the inventory):** which menus feel redundant?
  Is a single unified menu-per-object-type the goal, or fewer-but-still-multiple? Any items that should
  move to the left/right sidebar instead of a context menu?

## ISSUE-8 — Autoscaffold doesn't route irregular multi-section designs to a single scaffold strand (routing correctness + tech debt)

**Goal audit 2026-12-05 — PARTIAL STATUS UPDATE / ROUTING ACCEPTANCE.** Current seamed and
seamless routers invoke route_sections for multi-section coverage without the historical
NADOC_SECTION_ROUTER switch; the default-off handoff below is obsolete. Current
section_router.py documents corrected clean teeth input and bounded gap intrusion, and
test_section_router.py retains explicit gap-extension/clearance checks. The ledger itself
retracts the original 5/11-strand result as a corrupt-fixture measurement. Next: reconcile
the complete irregular-design matrix and prior visual acceptance against the actual clean
fixtures; do not revive the obsolete window-face choice or close general single-strand
support from the End-to-side fix. No new design or gap policy was authored.

- **Status:** `[~]` IN PROGRESS — **warn-only mitigation shipped** (commits `e9d6750` + `91fa2ac`,
  2026-06-08). **Build session 2 (2026-06-08): single-strand construction SOLVED + GENERALIZED in the
  harness** (NOT yet codified): reuse-trunk + reuse-window-cycles + 2-opt splice gives **1 strand, 0 bad
  transitions, full coverage, no double-coverage, buried nick** on BOTH teeth (square) and the 10-6-10
  dumbbell (honeycomb). Prototype: `scripts/section_router_prototype.py` (+ `..._harness.py`). Full decode +
  session-3 checklist in plan `~/.claude/plans/floating-crunching-widget.md` and `project_autoscaffold_single_strand.md`.
  **CODIFIED + GATED (default-OFF `NADOC_SECTION_ROUTER`) in `backend/core/section_router.py`; 1837 tests
  pass.** **FIXTURE CORRECTION (user caught it):** `teeth.nadoc` IS the reference base pre-fine-routing (same
  grid/bp_start/axis; differs only in helix length); `teeth_unrouted.nadoc` is an IDEALIZED uniform-face
  block, NOT representative — validate on `teeth.nadoc`. Added `_uniformize` (square ragged faces) so the
  REAL ragged teeth.nadoc routes to **1 strand, full coverage, 0 bad transitions, 0 overflow** (+ dumbbell).
  **NOT visually done:** the reuse approach over-extends ~822 bp of scaffold INTO THE GAPS on teeth (bloated
  teeth, unlike the reference's clean no-gap route). **REMAINING = non-extending window end-turns (construct
  the end turns at/just-past the true faces) → eyeball on teeth.nadoc → flip default.** See
  `project_autoscaffold_single_strand.md` + plan.

  **OPEN USER DECISION (window-face tradeoff) — blocks codification.** Sub-bundle routing extends helix
  geometry+scaffold past the section faces (router end-search = first valid ≥ hi+3, so +3…+period). Fine for
  the TRUNK (wanted blunt ends; propagate the extended helices). For WINDOWS it pushes helix+scaffold into the
  physical gaps. Lossless suppression is impossible when no valid crossover sits exactly at a window face
  (measured offsets: raw `teeth_unrouted` ≤6 bp, production-shaped `teeth.nadoc` ≤1 bp, HC dumbbell ≤4). So a
  window end-turn lands either (a) just INSIDE → ≤6 bp tooth-TIP coverage gap, or (b) just OUTSIDE → ≤ a few
  bp minimal extension into the gap but FULL coverage. On real designs both are ≤1 bp. Pick (a) or (b) →
  implement window end-turns at nearest-valid-to-face → propagate trunk extension → codify
  `section_router.py` (gate `_has_multisection_helix`, DEFAULT-OFF flag) → tests → `just test` → write teeth +
  dumbbell `.nadoc` → USER EYEBALL → flip default.
- **Symptom (user-facing):** a single *connected* design — one cluster of helices that share valid scaffold
  crossover adjacency — routes to MULTIPLE scaffold strands instead of one. It should be one strand per
  connected cluster (multiple strands only across genuinely *disconnected* clusters). Measured: `teeth.nadoc`
  → 5 (seamless) / 11 (seamed) pieces; the 10-6-10 dumbbell → 2–3 pieces. Uniform prisms (6HB/18HB) already
  route to 1.
- **What shipped (mitigation only):** both `auto_scaffold_seamed` and `auto_scaffold_seamless` now emit a
  warning when a connected cluster fragments into >1 scaffold strand ("Scaffold routed into N strands across M
  connected cluster(s)…"), so the gap is visible/actionable instead of silent. Helpers
  `scaffold_strand_clusters()` + `append_single_strand_warning()` in `backend/core/seamed_router.py`. (Same
  work: matched-ends became the seamed default — uniform prisms → 1 matched-end strand — and the CSP /
  advanced-seamed / advanced-seamless routers were deleted.)
- **Why the easy fix does NOT work (empirically falsified — do not re-try it):** you cannot consolidate by
  adding scaffold crossovers at valid mid-strand sites. Proven on teeth/seamless: a SINGLE crossover between
  two distinct pieces *splits* (5→6); a DOUBLE crossover (bp, bp+1) *swaps* (5→5). Neither merges. The
  fragments are **linear strands** whose 5'/3' termini must be joined — that's end-joining (forced-ligation
  territory, manual-only) or a **2-opt cycle reconnection** (remove one crossover from each of two cycles, add
  two that cross-connect them). 2-opt is the real path; it is the "cycle merging not implemented" gap the
  deleted CSP router had noted.
- **Caution:** this is the area `memory/LESSONS.md` **H18** records as repeatedly producing
  tests-pass-but-visually-wrong results. Do the rework with a real design loaded in the running app + visual
  confirmation at each step, NOT tests alone.

### Reference fixtures — hand-made + validated scaffold routings (use these to troubleshoot)
`workspace/Scaffold routing/` holds **hand-routed, user-validated** scaffold paths for the teeth design — the
*correct target outputs* to diff the router against when debugging fragmentation / single-strand routing:
- `workspace/Scaffold routing/teeth_seamed_route1.nadoc`, `…/teeth_seamed_route2.nadoc` — validated **seamed**
  routings (two variants). Each: 16 helices, **1 scaffold strand**, 62 crossovers.
- `workspace/Scaffold routing/teeth_seamless_route1.nadoc`, `…/teeth_seamless_route2.nadoc` — validated
  **seamless** routings (two variants). Each: 16 helices, **1 scaffold strand**, 38 crossovers.
All four are the single-strand TARGET (`scaffold_strands == 1`). The "yields 5/11 pieces" claim was measured
on a CORRUPT fixture (see below); on the clean fixture the standard routers route teeth to 1 strand. Clean
pre-routing input fixture: `tests/fixtures/teeth.nadoc` (replaced 2026-06-08 with `workspace/preroute_teeth.nadoc`).

## ISSUE-21 — Exported animation video: three defects in the SHARED frame loop (found 2026-08-02 while building the photo-mode video export)

**Goal audit 2026-12-05 — PARTIAL / SOFTWARE INTEGRATION.** Current export_video.js
editorVideoFrame and GIF paths await player.settleFrame({exact:true}); the original
statement that no quiescence signal exists is stale. This is source evidence, not a new
heavy-trajectory export acceptance run. _preparePlayer still calls player.play(animation)
without the joint callback, and animation_player.js still does not consume configuration_id.
Keep (b) and (c) open; configuration work overlaps ISSUE-23. Next: test heavy trajectory
frame identity for (a), implement and verify display-only joint/configuration evaluation for
(b)/(c), and address the distinct November 30 ISSUE-285 entry before ordinary encoded-export
acceptance.

- **Status:** `[ ]` OPEN — found while wiring `exportPhotoVideo` (see `memory/project_photo_mode.md`
  → "Video export"). User decision 2026-08-02: **fix only the photo-specific material/bounds gap;
  file these three.** None is photo-specific — all three hit the **existing** Animations-tab
  raw-canvas export identically, and have since it shipped.
- **Why filed together:** all three are the same root shape — `export_video.js`'s frame loop assumes
  `player.seekTo(t)` leaves the scene fully settled and fully driven, and in three places it does not.

**(a) A trajectory frame can capture the PREVIOUS frame's atoms.**
`animation_player._applyAt` → `trajectoryKeyframes.show()` → `ctrl.showFrame(idx)`
(`ui/oxdna_display.js:1460`), which calls **`_applyHeavy()` (`:938`) — `async`, and NOT awaited.**
In a heavy rep it can `await api.getOxdnaFramesAtomistic(...)`. `seekTo` returns before the atoms
land, so `renderFrame()` photographs the frame before. Partly masked by `play()` calling
`trajectoryKeyframes.setPlaying(true)`, which forces coarse granularity onto the pre-built grid
(usually a cache hit) — but a grid miss is a real `await`. Sibling: `trajectory_keyframes.js:137`
`_swap()` returns from `show()` **without showing anything** while a second job on the same engine
reloads, holding the stale frame for the whole reload.
*Fix needs* a quiescence signal from the display controllers (`oxdnaDisplay` / `mdViz`) that the
frame loop can await — there is none today.

**(b) Assembly joints animate in NO exported video, at all.**
`export_video.js` calls `player.play(animation)` with **no opts**, so the player's `_onJointUpdate`
is null and the `joint_values` lerp writes nowhere. The panel supplies it only for live playback
(`ui/animation_panel.js:1327`), and does so as an **unbatched fire-and-forget
`api.patchAssemblyJoint` per joint per frame** — so the naive fix (pass it through) turns a 300-frame
export into hundreds of unawaited HTTP writes whose effects land whenever. Wants a display-only
joint path before it can be exported.

**(c) `configuration_id` is authored but inert on the player.**
Zero references to it in `animation_player.js` (`grep -c` → 0). The panel writes it
(`animation_panel.js:1067`) and counts it in the dirty signature (`:1293`), but `_kfState` never
reads it. Assembly configuration transitions run through a *separate* animator,
`scene/assembly_config_animator.js:81`, with its own `performance.now()` + rAF tween and a trailing
`await api.restoreAssemblyConfiguration(...)` — not on the player's frame path. So a keyframe with a
configuration plays back as a no-op, in the app and in every export.

- **Also noted, not filed as a defect:** a surface-rep animation whose baked states differ in vertex
  count **snaps at `t=0.5`** and drops vertex colours until stop (`_rebuildTopology`, see
  `memory/project_animation_all_reprs.md`). Deterministic, but visually discontinuous mid-clip.
- **Suspected locations (leads — re-derive before investing):** `frontend/src/scene/export_video.js`
  (the two frame loops), `frontend/src/ui/oxdna_display.js` (`_applyHeavy`, `showFrame`),
  `frontend/src/scene/trajectory_keyframes.js` (`show`/`_swap`),
  `frontend/src/scene/animation_player.js` (`_applyAt`, `play` opts).
- **Repro shape (step 1 of the loop is still owed):** author an animation with (a) a trajectory
  keyframe over a job whose heavy rep is on, (b) an assembly `joint_values` keyframe, (c) a keyframe
  with a `configuration_id`; export it from either tab; compare frames against live playback.

---

## ISSUE-20 — The fast-suite guard's per-test budget measures CONTENDED time, so it flags healthy sub-2s tests and ratchets them out of the fast suite

**Goal audit 2026-12-05 — TEST POLICY REVIEW / EXISTING AUTHORIZATION BOUNDARY.** Current
scripts/test_guard.sh still consumes per-test violation records; focused commands bypass
broad timing classification by design, and the current resource guard serializes heavy
checks with lower worker defaults. These changes reduce contention but do not prove the
original wall-time misclassification problem resolved. Next: review a concrete
serial-remeasurement proposal using existing timing evidence before changing guard
semantics. Preserve the explicit do-not-relegate-healthy-tests decision, budgets and
test-session protection; no guard or classification changes in this audit.

- **Status:** `[ ]` OPEN — found 2026-07-16 during the AF-39 loop (`/automate-feature`). Diagnosed + evidenced,
  **not fixed**: the fix changes the test guard itself (a risky-action / infra file), so it wants a decision first.
  User decision 2026-07-16: **stop and file it; do NOT relegate the healthy tests.**
- **Symptom.** `just test-smart` prints `HEAVY TEST IN THE FAST SUITE — N unmarked test(s) over the per-test
  budget` for tests that are **not heavy**. Triaging them "fixes" the run, and then the *next* run flags a fresh
  batch of equally-healthy tests. An infinite ratchet: each round silently removes real coverage from the fast suite.
- **Evidence (same session, no code change to any of these tests between the two runs):**

  | test | run A | run B | **standalone** |
  |---|---|---|---|
  | `test_snupi_hydro_coarse::test_generalized_rpy_min_eigenvalue_is_stable_in_N` | 4.28s | **6.21s** | **1.28s** |
  | `test_simple_router::test_full_autostaple_splits_oversize_seam_bridge` | 4.11s | **5.95s** | **1.21s** |
  | `test_atomistic_validation::test_backbone_closure_connects_and_preserves_rigid` | 3.61s | **5.27s** | **0.74s** |
  | `test_overhang_geometry::test_cadnano_overhang_axes_use_trimmed_physical_span` | 4.26s | **5.20s** | **1.54s** |

  All four are **0.74–1.54s uncontended** (`pytest -p no:xdist -p no:randomly --durations`), i.e. 3–7× UNDER the
  5s budget, yet all four crossed it in run B purely from scheduling noise. The 3 tests triaged in run A
  (`test_model_nt_grows_by_exactly_the_insert_total`, `test_voltroncore_model_grows_by_334_beads`,
  `test_pdb_serials_hybrid36_past_9999`) were likewise 1.2–1.6s standalone.
- **Root cause (5-Whys).** The guard reads per-test `seconds` from a pytest run executed under `-n auto`
  (12 workers) at `nice -n 10`. That number is wall-clock **under contention**, not the test's intrinsic cost, and
  it inflates ~4–5×. So `NADOC_PER_TEST_BUDGET_SEC=5.0` is in practice a **~1.2s standalone bar** — low enough that
  a large fraction of the suite's legitimate mid-weight tests sit within noise of it. Whichever tests happen to
  land on a contended worker that run become "violators".
- **Why this matters / why it's not just cosmetic.** `CLAUDE.md` makes triage *mandatory* on a per-test violation
  and forbids raising the budget — both correct **given the premise that an over-budget test is genuinely heavy**.
  That premise is false here, so following the letter of the rule relegates healthy tests forever. Note the
  guard already reasons this way about the *aggregate* backstop ("it grows with test count and CPU load, so a
  fixed ceiling just ratchets healthy tests out") — the per-test budget has the same disease and no such caveat.
  The next tier is already queued at the line: 4.95s / 4.50s / 4.48s / 4.32s.
- **Suspected location (lead, verify before investing).** `scripts/test_guard.sh` — the per-test budget check and
  the `.nadoc-slow-candidates.json` writer; `NADOC_PER_TEST_BUDGET_SEC`, `NADOC_TEST_NICE`.
- **Candidate fixes (decide first — do NOT just raise the budget, which is explicitly forbidden and would also
  mask real regressions):**
  1. **Re-time before flagging** — when a candidate exceeds the budget under `-n auto`, re-run *just that test*
     serially and only flag it if it's still over. Costs a few seconds on the rare violating run; makes the
     number mean what the rule assumes it means. Most faithful to the existing policy's intent.
  2. **Budget on standalone CPU time**, not wall-clock (e.g. per-test `user+sys` rather than elapsed), which is
     contention-invariant — then re-derive an honest threshold from the current distribution.
  3. **Scale the budget by observed contention** (e.g. `budget × (total_test_seconds / wall_clock)`), cheapest
     but still an estimate.
- **Do NOT (banked so a future session doesn't relearn it):** relegate an under-2s-standalone test just because
  the guard flagged it; raise `NADOC_PER_TEST_BUDGET_SEC`; set `NADOC_TEST_FORCE=1`. The 2026-07-16 triage round
  *was* sound on its own merits and stays (two real mrDNA/16k-nt builds relegated per existing precedent, one
  genuine redundancy removed — `export_pdb` was rebuilding an all-atom model the test had already built,
  verified byte-identical), but it was fixing the symptom, not this.

---

## ISSUE-19 — [x] The scaffold router EXTENDS ITS DOMAIN THROUGH a linker/staple (double occupancy), and the validator doesn't notice

**Goal audit 2026-12-05 — RESOLVED / STALE OPEN STATUS.** Current validator.py reports
shared nucleotide-slot occupancy as a failed check, and routing transactions reject
obstructed candidates without changing source/history. The exact end-zone linker test now
asserts zero occupancy conflicts; all 41 test_routing_integrity.py and 10 strand-isolation
cases pass. The user-authorized September 22 R1 resolution in
docs/audits/topology_conversion_20260922/routing_resolution.md supplies
four-router/two-lattice/both-face and earlier browser evidence. This supersedes both
no-validator and undecided-policy claims below. No new routing policy or molecular change
was introduced.

- **Status:** `[ ]` OPEN — found 2026-07-13 while fixing ISSUE-18 (its sibling: same rule, different verb).
  Repro'd, not fixed — the fix changes *where the scaffold is allowed to extend*, i.e. real routing behaviour
  on every overhang/linker design, so it wants a decision first (see below).
- **Symptom.** Plant a LINKER at bp `-9..-4` REVERSE on a helix — i.e. in the region the near-end turn extends
  INTO, not overlapping the scaffold's original footprint. Route with `auto_scaffold_seamed`. Result:

  ```
  scaffold dom  81 -> -9  REVERSE      # extended straight through the linker
  LINKER        -4 .. -9  REVERSE      # still there
  ```

  Two strands now occupy **the same nucleotides on the same helix in the same direction** — physically
  impossible. ISSUE-18's allowlist correctly stops the router *nicking/ligating* the linker, and a pre-existing
  guard correctly refuses the scaffold↔linker crossover with a clear warning ("both halves must be the same
  strand type") — but nothing stops `_extend_scaf_domain_lo` / `_extend_helix_lo` from **extending over** it.
- **`validate_design()` returns `passed=True` on that design.** There is **no double-occupancy check at all** —
  nothing anywhere asserts that a given `(helix, bp, direction)` nucleotide is claimed by at most one strand.
  That is the more alarming half of this: the invariant isn't merely violated by the router, it is *unowned*.
- **Where:** `seamed_router._extend_scaf_domain_lo/_hi` (~:421-470) and `_extend_helix_lo/_hi` (~:376-420) —
  they extend to the turn bp with no occupancy test. The `bounded_ends`/section-router path is likely exposed
  the same way.
- **Two things to decide (why this is filed, not fixed):**
  1. **What should the router DO when the end-turn zone is occupied?** Refuse the turn for that pair and warn
     (route degrades to >1 scaffold strand — it already warns about that today)? Or search *inward* for the
     next legal crossover site that clears the obstruction? The second keeps the single-strand route but moves
     the turn, which changes routing output on existing designs.
  2. **Should double occupancy become a hard validator error?** It looks like a genuine missing invariant, but
     turning it on may light up existing saved `.nadoc` files (unknown blast radius until measured).
- **Test seam already exists:** `tests/test_scaffold_router_strand_isolation.py` has the fixture helper
  (`_with_strand_at`) and the exact end-turn-zone case
  (`test_scaffold_router_leaves_a_linker_in_the_end_turn_zone_alone`, which today asserts only that the linker
  is not *edited* — it deliberately does NOT yet assert non-overlap).

## ISSUE-16 — `predict_shape(with_rmsf=True)` is NONDETERMINISTIC (unseeded ARPACK start vector)

**Goal audit 2026-12-05 — IMPLEMENTATION PRESENT / NUMERICAL ORACLE FOLLOW-UP.** Every eigsh
call in current fem_solver.py now supplies _eigsh_v0, which uses a local default_rng(0)
normal vector. The unseeded-call diagnosis is obsolete. However,
test_g12_salt_ignored_by_cando still describes random-start noise and allows drift below
1e-2; no current numerical reproducibility run was made here. Next: test same-input
reproducibility and salt invariance under the intended solver, then correct the stale test
description/tolerance using measured evidence. Keep hardware/library-dependent numerical
limits explicit; no solver or scientific settings changed.

- **Status:** `[ ]` OPEN — found 2026-07-13 while chasing a "flaky" test in the full suite. Repro'd, not fixed
  (it lives in the SNUPI/FEM area under active development on the other machine — coordinate before touching).
- **Symptom (the messenger):** `tests/test_snupi_element.py::test_g12_salt_ignored_by_cando` fails
  intermittently in the full parallel suite (`assert cando_drift < 1e-2`) and passes in isolation and as a
  whole file. It only *runs* on an idle box — under a live NAMD job the sim guard skips it, which is why the
  earlier runs in that session looked clean.
- **The actual bug (worse than the test):** `predict_shape(design, with_rmsf=True)` **does not return the same
  answer twice for identical inputs.** Measured on the suite's own `routed_6hb` fixture, three consecutive
  calls: `max|run0 − run1| = 3.7e-3 nm`, `max|run0 − run2| = 2.6e-3 nm`. The FEM RMSF output is simply not
  reproducible.
- **Root cause:** every `eigsh(...)` call in `backend/physics/fem_solver.py` (lines ~1376, 1441, 1443, 1475,
  1477) omits `v0=`. SciPy/ARPACK then draws a **random start vector** from numpy's global RNG, so the
  shift-invert eigenvectors — and hence the RMSF built from them — differ run to run.
- **Why the test is a trap:** it asserts the cando cross-salt drift is `< 1e-2`, where the true value should be
  **~0** (cando has no electrostatics ⇒ `mgcl2_M` is inert). So the quantity under test is *pure eigensolver
  noise*, and the assertion is really "is today's noise small enough". Its docstring claims that noise is
  ~1e-4 nm; it is actually ~3.7e-3 nm, **~37× larger** than documented.
- **Fix shape:** pass a deterministic start vector (e.g. `v0=np.ones(n)/sqrt(n)`, or a seeded RNG draw) to every
  `eigsh` call, so the eigenproblem is reproducible. Then re-tighten the test's tolerance to something that
  actually discriminates (with a deterministic solver the cando drift should be ~0, not ~1e-3), and correct the
  docstring's noise figure.
- **Blast radius:** anything that fingerprints or diffs FEM RMSF — the SNUPI-vs-CanDo comparators, the
  shape-gap diagnosis, and any oracle asserting on RMSF floats. A cross-engine comparison whose own solver has
  ~4e-3 nm of run-to-run jitter cannot resolve differences below that.

## ISSUE-9 — Autoscaffold is not idempotent — ✅ FIXED 2026-07-13

**Goal audit 2026-12-05 — RESOLVED STATUS CONFIRMED / EXISTING FIX.** All 12 current
test_scaffold_idempotence.py cases pass in this audit, including repeated routing,
multi-section inputs, crossover accumulation and forced-ligation reset refusal. Current
routing-integrity protections restrict the old staples-are-the-design shortcut; see
memory/project_autoscaffold_single_strand.md and the September 22 resolution. Retain the
already-fixed status. This is not a new fix and does not certify every possible constrained
route or replace any still-requested visual acceptance.

- **Status:** `[x]` FIXED 2026-07-13. `backend/core/scaffold_reset.py` + wiring in
  `seamed_router` / `seamless_router` / `section_router`; pinned by `tests/test_scaffold_idempotence.py`
  (12 tests, 8 verified can-go-red against the pre-fix source).
- **It was NOT teeth-specific** — the dossier below implies it was, and that framing is wrong. Measured on a
  plain 4HB honeycomb bundle with no teeth, no sections and no section-router: helices ratcheted
  `168 → 189 → 199 → 210` bp and crossovers `6 → 9 → 12` over three routes, unbounded, on **both** the seamed
  and the seamless router. Teeth is only where it was *visible* (the extension intrudes into the inter-tooth
  gaps); on a plain bundle it silently lengthens your helices with no visual tell, which is worse.
- **Verified root cause.** The near/far end-turn legitimately extends a helix a few bp past the scaffold's
  terminal face so the scaffold has ssDNA to turn around in (`MIN_SSDNA_MARGIN`, see `scaffold_invariants`).
  But the router derives the face it extends FROM `_scaffold_coverage(...)` — i.e. from its own previous
  output. On a second call `face` is the already-extended terminus, `near_floor = face - 3` searches strictly
  further out, and it extends again. The extenders are monotone (`if new_lo >= helix.bp_start: return`), so it
  is a ratchet, not an oscillation. It rewrites `bp_start`/`length_bp`/`axis_start`/`phase_offset` in place —
  destroying the very information needed to undo it — and persists to the `.nadoc`.
- **Second, independent bug found in the same code:** the seamed router stamps THREE `process_id`s on the
  crossovers it creates (`auto_scaffold_seamed:seam`, and the bare `create_near_ends` / `create_far_ends`), but
  `_clear_auto_scaffold_route_for_seamed` only matched the `auto_scaffold_` prefix. The end-turn crossovers
  therefore survived every "clear" — which is why crossovers accumulated, and means that clear helper (used by
  `auto_scaffold_matched`) had never actually worked. `scaffold_reset.is_route_crossover` now owns the full set.
- **The fix — staples are the structure** (user's rule, then verified against real designs). Autoscaffold never
  touches staple strands, so a helix's true extent is the bp span of its STAPLE domains. Confirmed: across three
  re-routes the staple spans stayed at `[0,167]` while the helices ratcheted to `[-30,179]`. And in the real
  multi-section fixtures the staple intervals are *identical* to the scaffold sections, gaps and all —
  `teeth`: `[(0,41),(84,125),(168,209)]`; `dumbbell`: `[(0,41),(126,167)]` — i.e. exactly the "clean per-domain
  seed" this dossier asked for. So the routing algorithm was left untouched; only its INPUT is normalised:
  retract each helix + re-seed the scaffold to the staple-defined extent, then route. `reset(route(fresh))` now
  reproduces `fresh` field-for-field, so N calls ≡ 1 call.
- **Deliberately conservative:** the reset only ever CLAMPS INTO the staple intervals, never grows the scaffold
  to fill them (a scaffold left short of its staples was never routed there — growing it would silently edit an
  unrouted design). Forced ligations bail out with a warning: a manual fixed-edge topology is not derivable from
  the staples.
- **Consequence — the "latently corrupt" fixture concern is retired.** `10-6-10hb_seamed.nadoc` being pre-routed
  no longer poisons anything, because a re-route now resets to the structural seed first.

<details><summary>Original dossier (2026-06-08) — kept for the history; its "teeth" framing and its
"root cause (to verify)" were both only half right</summary>

- **Status:** `[ ]` OPEN — discovered 2026-06-08 while fixing the teeth fixture (ISSUE-8).
- **Symptom:** running an autoscaffold mode on a design that was ALREADY autoscaffold-routed does NOT reset to
  a clean per-domain seed first — it routes the previously-EXTENDED scaffold geometry, pushing domain ends
  further past the section faces and into the inter-tooth gaps. Each re-run compounds. This is how the old
  `tests/fixtures/teeth.nadoc` got corrupted: it was a seamless-routed file whose tooth faces had already been
  pushed from the clean `[0,41] [84,125] [168,209]` out to ragged `[-3,47] [72,132] [157,218]`, etc. Measuring
  the section router against THAT baseline made clean routes look like they over-filled the gaps (172 bp in-gap
  vs the clean route's ~9 bp worst extension / 32 bp gap clearance). It cost most of a session chasing a
  non-existent "gap-stagger" problem.
- **Root cause (to verify):** `auto_scaffold_seamed` / `auto_scaffold_seamless` (and the matched variant) do
  clear `auto_scaffold_*`-prefixed crossovers, but they re-route on the existing (already-extended) scaffold
  DOMAINS / helix lengths rather than resetting each scaffold strand to its clean per-domain extent first. The
  seamed `_extend_helix_*` / `_extend_scaf_domain_*` then extend an already-extended domain.
- **Desired behavior:** autoscaffold is idempotent — N calls produce the same result as 1. Before routing,
  reset the scaffold to its clean per-domain seed (un-extend faces back to the design's true section extents,
  drop prior route crossovers) so a re-route starts from the bare structure, not a prior route's output.
- **Repro (write as the pin):** load a clean multi-section design (`workspace/preroute_teeth.nadoc`), run seamed
  autoscaffold twice; assert run-2 output == run-1 output (same domains/faces/crossovers), and that no scaffold
  domain end has been pushed further into a gap on the second run. The section-router gap invariants in
  `tests/test_section_router.py` (`intertooth_gap_extension`, `min_per_gap_clearance`) are the ready-made checks.
- **Caution:** `tests/fixtures/10-6-10hb_seamed.nadoc` (the dumbbell) is ALSO a pre-routed file (14 scaffold
  strands, 12 crossovers, `_seamed` in the name) — same latent corruption; its tests happen to pass but it
  should likely be replaced with a clean pre-routing dumbbell when this is fixed.

</details>

## ISSUE-11 — Deformed-continuation helices carry `grid_pos=None` (data-model inconsistency; ask-first)

**Goal audit 2026-12-05 — TOPOLOGY/GEOMETRY CONTRACT REVIEW.** Current
make_bundle_deformed_continuation still constructs new Helix records without grid_pos,
unlike the ordinary continuation constructor; tests/automation_harness.py still sorts raw
grid_pos keys. The original omission and fragile oracle remain source-visible. Next:
establish the intended coordinate/frame contract and consumer behavior before adding grid
coordinates. Oracle hardening can be considered separately, but a stable sort cannot make
omitted molecular frame ownership correct. No axis, phase or topology mutation is authorized
by this classification.

- **Status:** `[ ]` OPEN. Discovered 2026-06-17 during AF-5 (`/automate-feature`, deformed-continuation
  headless wrapper). NOT fixed — it's a three-layer/directionality question (see "desired behavior").
- **Symptom:** `make_bundle_deformed_continuation` (`backend/core/lattice.py:1234`) is the **only** bundle
  builder that does not set `grid_pos` on the new `Helix` it creates — `make_bundle_design`,
  `make_bundle_segment`, and `make_bundle_continuation` all pass `grid_pos=(row,col)`. Because the new helix's
  id collides with the source cell's (`h_XY_0_0` → `_unique_id` → `h_XY_0_0_1`), the legacy
  `_recover_grid_pos` regex (`fullmatch r'h_XY_(-?\d+)_(-?\d+)'`) does NOT back-fill it either, so the helix
  ends up with `grid_pos=None`.
- **Impact:** any design containing a deformed continuation crashes `canonical_topology` /
  `assert_roundtrip_stable` (`TypeError: '<' not supported between NoneType and tuple` — it sorts on
  grid_pos). More broadly, grid_pos drives cluster reconciliation, overhang-neighbor lookup, and
  `loop_skip_calculator` (which raises "no grid_pos") — so a deformed-continuation segment may be invisible to
  or break those features. AF-5 worked around it by using a pure geometric oracle (`assert_on_deformed_frame`)
  instead of the round-trip oracle.
- **Where:** `backend/core/lattice.py` ~1322 (the `Helix(...)` constructor inside
  `make_bundle_deformed_continuation`); `canonical_topology` in `tests/automation_harness.py:52`.
- **Desired behavior (ASK USER FIRST — do NOT just patch):** likely fix = add `grid_pos=(row, col)` to that
  constructor to match every sibling builder. BUT the omission may be **intentional**: a non-None grid_pos
  could make the straight-geometry path (`_helix_lattice_params`, which derives x/y from grid_pos) recompute
  the helix's lattice position and *clobber the baked deformed world-coordinates* the deformed continuation
  stores in `axis_start`/`axis_end`. This is a three-layer (topology↔geometry) boundary question — confirm
  with the user whether geometry reads grid_pos or the baked axis for these helices before changing it.
  Secondary (defensive, independent): make `canonical_topology` tolerate `grid_pos=None` (stable sort key)
  so the round-trip oracle degrades instead of crashing.
- **Scope:** one-line builder change IF approved; small oracle hardening. Medium priority (blocks round-trip
  validation of any deformed design; may mask feature breakage).

## ISSUE-12 — `cluster_create` feature-log entries mislabel as "move/rotate" in the log panel (UI correctness)

**Goal audit 2026-12-05 — SOFTWARE FIX PRESENT / APP ACCEPTANCE NOT RECHECKED.** Current
feature_log_panel.js explicitly distinguishes cluster_create from cluster_op, renders Make
Cluster and does not offer the pose editor. All 10 feature_log_transform_history.test.js
cases pass, including creation label/no-Move-Rotate and creation revert. The original
catch-all diagnosis is obsolete. Current revert support is intentional and should not be
removed merely because the old proposal requested delete-only. Next: recover exact prior app
evidence or verify creation-row behavior in a recorded native part before claiming the
original app acceptance gate complete; no browser run in this audit.

- **Status:** `[ ]` OPEN. Discovered 2026-06-18 during AF-16 (`/automate-feature`, loggable cluster creation).
  NOT fixed — frontend work outside the backend design-automation loop's scope; logged for cross-loop intake.
- **Symptom:** the feature-log panel's render dispatch (`frontend/src/ui/feature_log_panel.js`) switches on
  `entry.feature_type` with explicit branches for `deformation` / `overhang_rotation` / `routing-cluster` /
  `snapshot`, and a **catch-all `else` (line ~1374) that assumes any remaining entry is a `cluster_op`** (it reads
  `entry.cluster_id`, renders `"F#: move/rotate <name>"`, and wires an edit button to the cluster-transform editor
  `onEditFeature`). The NEW `cluster_create` entry type (AF-16) ALSO carries `cluster_id`, so it falls into that
  `else` and renders as a misleading **"move/rotate"** row with an edit button that opens the *transform* editor on
  a grouping entry (wrong tool; may error or produce nonsense).
- **Impact:** LOW today — `cluster_create` entries are only produced by a **headless** `add_cluster(..., log=True)`
  build; no UI path emits one, so it surfaces only when a user *loads* a headless-/automation-built `.nadoc` that
  used the AF-16 log path. But once the generated 4-bar/parallelogram parts (which is the AF-16 motivating use case)
  are saved and opened, every bar's creation step will mislabel.
- **Where:** `frontend/src/ui/feature_log_panel.js` ~817 (`_brokenReason`, returns null for the type — fine) and
  ~1374 (the catch-all `else` that should test `entry.feature_type === 'cluster_op'` explicitly and give
  `cluster_create` its own branch). Model: `ClusterCreateLogEntry` in `backend/core/models.py`.
- **Desired behavior:** add an explicit `else if (entry.feature_type === 'cluster_create')` branch rendering a
  sensible label (e.g. `"F#: Group <name> (N helices)"` with a distinct icon) and a delete button (no transform
  edit/revert — creating a cluster isn't a posable op). Tighten the trailing `else` to `feature_type === 'cluster_op'`
  so a future unknown type doesn't silently inherit the move/rotate UI. Route through the panel module; gate vitest
  + smoke + one app exercise (load a headless design carrying the entry). Low priority.

## ISSUE-13 — `resize_strand_ends` re-trims a helix axis to a different endpoint convention than `create_bundle` (geometry-convention off-by-one; ask-first)

**Goal audit 2026-12-05 — MOLECULAR AXIS-CONVENTION REVIEW.** Current resize_strand_ends and
shift_domains still derive the high-axis offset from hi_bp-old_bp_start, whereas fresh
bundles span their full length. The old proposed one-line change has downstream axis/frame
implications; no new inverse-resize or visual comparison was performed. Next: qualify both
endpoint conventions and affected consumers using a compliant demonstrated review before
selecting a canonical convention. Do not silently normalize saved axes or change locked
phase constants. This remains separate from the missing-grid contract in ISSUE-11.

- **Status:** `[ ]` OPEN. Discovered 2026-06-26 during AF-30 (`/automate-feature`, strand end-resize headless
  wrapper). NOT fixed — it's a geometry-convention question (CLAUDE.md: geometry/axis changes ask-first).
- **Symptom:** `make_bundle_design` (and siblings) set a fresh helix's `axis_end` to
  `axis_start + length_bp · BDNA_RISE_PER_BP` (for a 42-bp helix: `42·rise ≈ 14.028 nm`). But the axis re-trim
  inside `resize_strand_ends` (`backend/core/lattice.py:4490`) recomputes the endpoints from the strand-coverage
  union as `axis_start + (max_bp_index − min_bp_index) · rise` — i.e. `(length_bp − 1)·rise ≈ 13.694 nm`, one
  rise SHORTER. So the FIRST resize of *any* strand end on a freshly-created bundle silently shifts that helix's
  `axis_end` by ~0.334 nm even when the resized end is the *other* end, and the shift never reverts.
- **Impact:** LOW for geometry correctness — **the convention shift does not change the nucleotide count** (the
  geometry kernel emits per `length_bp`, which is identical under both axis-endpoint conventions; the resize's own
  intended count change is a separate, correct effect that AF-30's `assert_geometric_length_delta` pins cleanly). The
  visible effect is the axis-arrow length and any consumer that reads `axis_end` directly. The concrete bite: a
  `+δ` then `−δ` resize is NOT a `canonical_topology` identity from a raw bundle (the fingerprint includes axis
  floats), even though the strand bp-ranges restore exactly — AF-30's inverse-pair test works around it by
  capturing `start` AFTER a settling resize (both ±δ runs then share the re-trim convention).
- **Where:** `backend/core/lattice.py:4515-4516` (`offset_hi_nm = (hi_bp - old_bp_start) * BDNA_RISE_PER_BP`)
  vs the `make_bundle_*` constructors' `length_bp · rise`. `shift_domains` (`lattice.py:4554`) uses the same
  re-trim convention, so it shares the discrepancy.
- **Desired behavior (ASK USER FIRST — do NOT just patch):** decide which convention is canonical — `length_bp·rise`
  (axis_end one rise past the last bp center) or `(length_bp−1)·rise` (axis_end at the last bp center) — and make
  both `create_bundle` and the re-trim agree. This is the same family of three-layer/geometry-boundary question as
  ISSUE-11; confirm whether downstream geometry/rendering expects the axis to bracket bp centers or span the full
  bp count before changing either site.
- **Scope:** a one-line change at one of the two sites IF approved; would let AF-30's inverse pair drop its
  settling step. Low priority (cosmetic axis offset; no nucleotide-count impact).

## ISSUE-14 — `assembly_exit_cleanup` smoke spec fails — ✅ FIXED 2026-07-13 (it was the TEST HARNESS, not the app)

**Goal audit 2026-12-05 — CLOSED HISTORICAL HARNESS FIX / LATER DEBT SEPARATE.** Current
scene_harness.js awaits real document creation/adoption, paints the scaffold through the
live route and explicitly refreshes geometry. scripts/sim_guard.py still refuses smoke under
heavy simulation. These match the original setup-race/dead-route correction and later
refinement in ISSUE-216. Separate November raycast/optional-popup/cleanup failures remain
tracked; a spec name does not establish a teardown console error. No guard override or smoke
run was used.

- **Status:** `[x]` FIXED 2026-07-13. **The recorded diagnosis above was WRONG** and is preserved below as a
  lesson in what a red gate does NOT tell you.
- **There was never a console error.** The assembly teardown is clean — `d5be41c` DID fix it. The spec died in
  `e2e/helpers/scene_harness.js` during **setup**, so the console-error assertion it was blamed for never
  even ran. The failure the ledger recorded ("a console error fires while exiting assembly mode") was an
  inference from the spec's *name*, not from its output. Reading the actual error took 5 minutes and pointed
  somewhere else entirely.
- **Two real defects, both in the harness** (`loadScaffoldedPart`, shared by **9 specs**):
  1. **A race.** `await page.waitForTimeout(500)` after File→New assumed the design had reached the backend.
     The welcome screen hides as soon as the *page* has a design, but the POST may still be in flight — and on
     a cold smoke backend it takes >500 ms. `page.request` then hit the doc before it had a design and got
     **404 "No active design."**, collapsing every downstream call (`design.helices[0].id` → undefined). Now an
     `expect.poll` on `GET /design` == 200 — poll the backend's own view, never guess a duration.
  2. **A dead route.** `POST /design/auto-scaffold` has returned **405 Method Not Allowed** since `e9d6750`
     (2026-06-08) consolidated it into the `-seamed`/`-seamless`/`-matched` variants without updating the
     harness. It had been 405-ing into its `scaffold-domain-paint` fallback for a month. The fallback is what
     actually works, so it is now the primary path and the dead call is gone.
- **Why it looked like an app bug:** the race is load-sensitive, so it only bit when the box was busy — which
  is exactly when someone runs a gate. It surfaced 2026-07-06 under a *backend-only* CanDo change, which is
  itself the tell: a frontend teardown bug cannot be caused by a backend-only diff.
- **Second-order finding — smoke was ALSO being starved.** With the harness fixed, the heavy browser specs
  still time out when a production NAMD job is running (measured: NAMD `+p6` = ~5.5 of 12 cores, load ~10;
  a spec that passes in 16 s takes >30 s). The failure *moves between specs* run-to-run, which reads as a flaky
  app but is pure CPU contention. `just smoke` now **refuses to run** under a live sim (`scripts/sim_guard.py`,
  reusing `hardware.heavy_sim_running()`); it fails LOUD rather than skipping, because a silent skip on a
  *commit* gate is no gate. Override: `NADOC_IGNORE_SIM_GUARD=1`.
- **Lesson (banked in [[LESSONS]] H13):** when a gate goes red, read the captured error before believing the
  spec's name. A spec named "no console error" failing does not mean there was a console error.

## ISSUE-15 — `fetch_outputs` marks a remote MD job `completed` even when its output download failed (correctness; surfaced-by-review, ask-first)

**Goal audit 2026-12-05 — CLOSED RETRY CONTRACT / CURRENT SOURCE.** md_executor.py checks
both fetched is False and _completion_checkpoint_present before marking a completed
scheduler job locally complete, increments bounded fetch_attempts and retains re-polling
before final failure. Current inventory verification is additionally hardened by November 12
ISSUE-189. Preserve the user-approved retry semantics; no remote files, job state or
scheduler process was changed.

- **Status:** `[x]` FIXED 2026-07-08. A SLURM-COMPLETED job whose checkpoint restart set
  (`.coor/.vel/.xsc`) failed to download is no longer reported `completed`: `reconcile_remote_job` now checks
  `_completion_checkpoint_present` after `fetch_outputs` and, if no segment has a complete local restart set,
  keeps the job **re-pollable** (`status=running`, stays in `is_remote_active`) so the supervisor re-fetches on
  the next pass; after `_MAX_FETCH_ATTEMPTS` (3) it surfaces a genuine `failed` (`failure_kind="fetch_incomplete"`)
  naming the missing files. New `MdJob.fetch_attempts` counter (reset to 0 on a clean completion). End-state
  semantics (re-pollable auto-retry vs a distinct `fetch_failed` state) confirmed with the user = re-pollable.
  Pinned by `tests/test_md_executor.py::test_reconcile_completed_missing_checkpoint_{stays_repollable,fails_after_retries}`
  (both can-go-red against the old source, verified via stash-rerun). Conservative predicate: a job with any
  surviving checkpoint or no segments passes, so a good fetch is never falsely flagged; a *partial* drop that
  keeps some-but-not-the-seed checkpoint is not caught (acceptable — the reported total/near-total failure is).
- **Symptom:** `backend/core/md_executor.py` `_poll_one`/reconcile calls `fetch_outputs` inside a try/except that
  only **logs a warning** on failure and then **unconditionally** marks the remote (Alpine/SLURM) job
  `completed` (around `md_executor.py:621-633`). So a job whose `output/<ckpt>.coor/.xsc` did not (fully) download
  is still reported `completed`. A completed job is no longer re-polled by `poll_remote_jobs`, so the missing
  outputs are never re-fetched automatically.
- **Why it matters (the P2 trigger):** the job-planner chain executor (`advance_chains`) seeds stage N+1 from stage
  N's checkpoint; a `completed`-but-outputs-missing stage makes `spawn_md_production` 400 ("Checkpoint … were not
  found locally"). P2 now HARDENS its own side (bounded spawn retry, `_MAX_STAGE_SPAWN_ATTEMPTS`), but because the
  completed job is never re-polled, retries exhaust and the chain halts requiring manual intervention — the true
  fix is on the `md_executor` side (don't mark `completed` on a failed/partial fetch; keep it re-pollable).
- **Where (leads, verify):** `md_executor.py` `fetch_outputs` + `_poll_one` completion transition; check whether a
  partial/failed download can be distinguished (rc / expected-file manifest) and whether the job should stay
  `running`/`fetching` for a re-poll instead of flipping to `completed`.
- **Repro FIRST + ASK before fixing** (loop discipline): construct a remote job whose fetch fails (mock the
  transfer) and assert it does NOT go `completed` with missing outputs; confirm the desired state (re-pollable vs
  a distinct `fetch_failed`) with the user — it's a UX/semantics call, not purely mechanical.

## ISSUE-17 — `polymer_router` synthesizes staples over bare scaffold ends — ✅ NOT A BUG (by design, 2026-07-13)

**Goal audit 2026-12-05 — CLOSED BY USER DESIGN DECISION / NO FIX REQUIRED.**
routes_scaffold_routing.py retains the explicit route-for-polymerization endpoint as the
connector/bridging-staple operation. The historical user ruling permits that explicitly
requested operation; it is not permission for scaffold autorouting to silently add staples.
Keep part seam ownership separate from assembly repeat/polymerization and do not convert
polymerization strands into ordinary extensions. No topology was authored.

- **Status:** `[x]` CLOSED as WORKING AS INTENDED — user ruling 2026-07-13. **Do not "fix" this.**
- **Raised because:** `backend/core/polymer_router.py` reads scaffold coverage and manufactures a STAPLE
  complementary to each unpaired scaffold run at a helix cap (`_complement_strand` ~:146-157, appended ~:277),
  and errors with *"No unpaired scaffold ends found"* (~:270-274). Under `feedback_staples_are_user_intent`
  that looked like blunt-capping the very ssDNA loops the law protects.
- **Why it's fine:** those staples are exactly the ones **defining how individual structures link to each
  other**, and creating them is otherwise manual work — polymer_router is a *shortcut for the user*, not a
  router inferring intent. It runs **after** individual-structure validation, as an explicit user-invoked op
  ("Route for polymerization"); it is never reachable from a scaffold auto-route. So it falls under rule (c) of
  the law: an explicit user-invoked staple operation may create staples. **polymer_router gets a pass.**
- **Note for the law:** despite the name, it is a STAPLE op, not a scaffold router. The ban in
  `feedback_staples_are_user_intent` is on *scaffold routers* silently touching staples — not on user-invoked
  tools whose entire purpose is to create linking staples.

## ISSUE-18 — [x] A SCAFFOLD router can nick/ligate a STAPLE — two unfiltered helpers in `seamed_router`

**Goal audit 2026-12-05 — RESOLVED / STALE OPEN STATUS.** Current
seamed_router.is_routable_scaffold is a positive SCAFFOLD-and-not-reference allowlist used
by the relevant nick/ligation helpers. All 10 test_scaffold_router_strand_isolation.py cases
pass, including seamed/seamless preservation of LINKER, STAPLE and OH_BINDER paths. The
exact missing-filter defect is already corrected. This closure is separate from routing
occupancy, general single-strand acceptance and molecular-placement qualification. No
routing code changed during the audit.

- **Status:** `[ ]` OPEN — surfaced 2026-07-13 by the same audit. Latent via `section_router` (its sub-design
  holds scaffold only), but **live** on the direct `auto_scaffold_seamed` / `auto_scaffold_seamless` API path,
  which runs against the full strand list.
- **The rule it breaks:** scaffold routers must **never** create, extend, trim, split, or delete a staple. They
  may extend helices and scaffold domains only. Every other router obeys this; these two shared helpers don't.
- **Where (leads, verify):**
  1. `seamed_router.py` ~:307-311 — `_nick_if_needed` calls `lattice._find_strand_at`, which iterates **all**
     strands with **no `strand_type` and no `is_reference` filter**. On any bp where the scaffold does not reach
     but a staple/linker occupies the scaffold-direction slot (LINKER complements are documented to do exactly
     this; so can OH_BINDER domains and hand-drawn staples), the scaffold router will `make_nick` a staple —
     creating a strand and trimming a domain. Contrast `nick_all_major_ticks`, which *does* filter.
  2. `seamed_router.py` ~:339-350 — the ligation terminal maps (`three_p` / `five_p`) are built over **every**
     strand with no type filter, so any staple/linker/binder whose 5'/3' terminus lands on a scaffold-crossover
     half gets fused into the scaffold. Contrast `ligate_crossover_chains` (lattice.py ~:2002), which filters.
     `_linearize_circular_scaffolds` (~:1074-1095) inherits both.
- **The designations already exist — this is not a modelling gap.** `StrandType.LINKER` (its own docstring:
  *"skipped by most pipelines (geometry render, scaffold validators, **auto-routing tools**)"* — i.e. the
  contract is already written down), `StrandType.OH_BINDER`, `Domain.overhang_id` / `binds_overhang_id`, and
  `Strand.is_reference`. Peers honour them (`build_strand_ranges` excludes LINKER; `validator.py:161`;
  `lattice.py:2423`). These two helpers simply never consult them.
- **Fix shape:** gate both on a **positive allowlist** — `strand_type == SCAFFOLD and not is_reference` — not on
  a linker/overhang blocklist. The allowlist also excludes OH_BINDERs and plain hand-drawn staples (a blocklist
  would still let the scaffold router nick those) and stays correct for any strand type added later.
  Mechanically the same guard the lattice-level equivalents already carry. Low risk, but it changes
  scaffold-routing behaviour on designs with linkers/overhangs, so pin it with a repro first (route a design
  carrying a linker whose complement sits in the scaffold-direction slot; assert no non-scaffold strand is
  nicked or fused).

## ISSUE-22 — Roll/return staleness workflow remains broken after multiple fixes

**Deeper follow-up 2026-12-05 — MIXED — CLOSE DURING GEOMETRY FIXED.** Added a generation check after asynchronous geometry synchronization, so closing while the roll geometry is loading returns null instead of authorizing a follow-up run/view on a closed document. Both MD/oxDNA regressions pass; real browser Close Session checks pass for delayed roll response and delayed geometry. Nine roll tests plus eight shared staleness-controller tests pass. Complete native roll/follow/return acceptance remains open.

**Core-fix pass 2026-12-05 — MIXED.** MD/oxDNA roll requests capture document generation, own their exact progress token, and ignore responses after reset, including reset before dispatch. Unit and real Close Session/late-roll checks pass. Full native roll/follow/return workflow acceptance remains open. See `issues_fix_log.md` for validation.

**Goal audit 2026-12-05 — OPEN / EXACT APP REVALIDATION.** toast.js replaces controls when
reusing the persistent slot and toast.test.js retains the discriminating action-swap case.
Those source/test contracts and prior API lifecycle passes do not resolve the user-confirmed
end-to-end failure. Keep the exact current-app roll→follow/view→return check for both MD and
oxDNA as the next action, with fingerprints/history and stale markers verified. No job
snapshot was rolled into a document and no app pass is claimed.

- **Status:** REVALIDATION REQUIRED — API lifecycle green; one frontend edge fixed 2026-08-08.
- **Observed:** user-confirmed failure on 2026-06-24 persisted across multiple fix rounds. Rolling the
  feature log to a job's design and returning does not reliably clear stale state and restore the live
  trajectory workflow.
- **Why this is an issue:** expected behavior was exercised and failed. Do not return it to manual-
  validation debt.
- **Audit/automation (2026-08-08):** `assert_roll_return_lifecycle` now drives and asserts the complete
  oxDNA simulate → edit → 409 guard → roll → fingerprint/cursor/log restore → warning clears → return
  → exact latest fingerprint/cursor/log restore → warning reappears lifecycle. The MD API test now drives
  the real `save_current=false` return endpoint and asserts parity. All focused tests pass.
- **Confirmed edge fixed:** `showPersistentToast` reused one global persistent-toast slot but updated only
  its message. If a loading/status toast already occupied that slot, the roll-complete message retained
  the old action (or no action), so **Return to latest was unavailable**. Repurposing a persistent toast
  now replaces severity, loading state, and controls; a discriminating Vitest test pins the action swap.
- **Identity root cause fixed (2026-08-08):** cross-design roll remains allowed, but now switches to the
  job snapshot's own Feature Log instead of splicing the active file's history onto unrelated topology.
  `Design.id` now follows rename/move; Save As and detected copies mint a new UUID. Persisted
  `identity_last_known_path` + `identity_confirmed_at` provide the location signoff. Legacy files claim
  their path without changing UUID; duplicate legacy UUIDs are separated deterministically during the
  library audit. Managed/external moves remap simulation `design_source_path` provenance across all seven
  job engines. Old files remain schema-compatible through metadata defaults.
- **Seek latency/UI follow-up (2026-08-08):** Feature Log scrubbing no longer opens the global
  `Loading F…` persistent toast or the generic slow-request popup. The seek route avoids an unnecessary
  full-design deep copy, while MD/oxDNA stale-marker refreshes are coalesced and run after the scene has
  applied the selected state. Roll responses carry their authoritative fingerprint match, so starting
  the requested workflow no longer waits for a synchronous re-list of every historical job.
- **Next:** hand-drive the exact roll → follow/view job → return gesture in the current app. If it passes
  for oxDNA and MD, close this as a stale historical report; the former June failure is now API-pinned.

## ISSUE-23 — Assembly animation playback ignores keyframe `configuration_id`

**Stage 1 prerequisite implemented 2026-12-05.** Edit in assembly context now hosts
ordinary part authoring, part-specific history and cadnano with a frozen assembly
backdrop. Explicit Save updates shared references through recorded source-update
commands; part history records the authoring context. See
[workflow](docs/assembly_edit_context.md). This does not implement named part states
or legacy part-internal animation channels; ISSUE-23 remains open for that follow-up.
The earlier blocked status below records the decision preceding this implementation.

**User decision 2026-12-05 — BLOCKED ON EDIT IN ASSEMBLY CONTEXT.** Remaining ISSUE-23 work is blocked until an explicit **Edit in assembly context** feature is developed. Preserve the completed whole-instance configuration playback, seeking/export, restoration, and joint-capture precedence fixes. The prerequisite must define replayable part-owned edits with recorded assembly context and explicit source/update ownership before revisiting legacy part-internal configuration states and the broader assembly-animation workflow. This status supersedes the earlier MIXED/ACTIONABLE queue notes below; it does not claim the prerequisite is implemented or authorize implicit source mutation.

**Deeper follow-up 2026-12-05 — MIXED — ORDINARY JOINTED CONFIGURATIONS FIXED.** Deeper review found that the create-keyframe endpoint automatically captures all assembly joint values. Rejecting every configuration plus joint-values record therefore rejected ordinary jointed assemblies. Configuration-bearing keyframes now use the named saved pose as authority, ignoring incidental auto-captured joint values. A following nonconfiguration frame may carry matching joint values; a separate joint-only pose change still requires a saved configuration and fails explicitly. UI labels this Configuration pose. Seven focused playback tests and real assembly playback/export pass. Legacy part-internal overrides remain unsupported under the part/assembly ownership boundary.

**Core-fix pass 2026-12-05 — MIXED.** Whole-instance configuration playback now interpolates saved poses, supports seeking/export, and restores the original display on Stop without mutating the assembly. Fixed lazy animation-panel initialization in assembly mode. Real browser playback verified halfway/end/restoration and WebM export. Missing configurations, loading sources, mixed configuration/joint-value timelines and differing legacy part-internal overrides fail explicitly; unsupported channels remain open. See `issues_fix_log.md` for validation.

**Goal audit 2026-12-05 — ACTIONABLE ANIMATION SOFTWARE / UNIMPLEMENTED CONTRACT.** Current
animation_panel.js still persists configuration_id, while animation_player.js contains no
direct configuration_id consumption and only applies joint values through its optional
callback. Next: trace the complete assembly playback host and add a
configuration-bearing-keyframe regression before integrating configuration transitions and
export settlement. Do not infer configuration support from joint interpolation or Appearance
trajectory export work. Real playback/export and cancellation/reload qualification remain
required; no assembly state or frontend behavior changed here.

- **Status:** OPEN — stage 1 context-editing prerequisite implemented; named part states and internal-state playback remain follow-up. Originally promoted from MV-8 on 2026-08-08.
- **Static repro:** `ui/animation_panel.js` persists and displays `configuration_id`, while
  `scene/animation_player.js` has no `configuration_id` reference. Playback therefore cannot apply a
  configuration attached to a keyframe.
- **Reference implementation:** `_animateAssemblyConfiguration` in `frontend/src/main.js`.
- **Next:** write a failing playback test with a configuration-bearing keyframe, then route configuration
  application through the animation player. Manual validation comes after the functional fix.

## Next-session handoff

**Goal audit 2026-12-05 — HISTORICAL HANDOFF / CURRENT REVIEW LINKS.** Treat the dated
handoff as navigation rather than current completion evidence. December 5 audits under
ISSUE-8, ISSUE-11, ISSUE-16, ISSUE-23 and the feature-history dossiers record remaining
decision/qualification scope; deterministic eigensolver source alone does not prove the
requested reproducibility gate. ISSUE-1 still has incomplete builder migration, confirmed
against current files. Preserve the explicit optional-user-decision scope for ISSUE-4
assembly drill/text breadcrumb; no permission to add them is inferred. The old live-process
and app anecdotes below are not current-state observations.

Feature-history status was reconciled October 26, 2026. Use the
[current handoff](docs/audits/feature_history_20261014/session_handoff.md)
for counts and next work. ISSUE-100 is resolved for ordinary supported history;
cluster lifecycle, ordinary connections, remaining repair, retained host lifecycle
and integrated qualification remain. Older S/U narratives below are history.

**Earlier queued work, deferred behind the user's geometry priority:** ISSUE-22
live revalidation, then ISSUE-23. The complete oxDNA/MD roll-return lifecycle is
now API-automated and green, and the missing-Return-action persistent-toast edge is fixed. Hand-drive the
roll → follow/view → return gesture; if green, close ISSUE-22 as stale and proceed to ISSUE-23.

**ISSUE-16 is no longer open:** deterministic `_eigsh_v0(...)` is present on the relevant FEM eigensolver
calls. Run the focused reproducibility tests, add a fix-log row if missing, then archive its dossier.

**Decision-gated:** ISSUE-8 and ISSUE-11. Do not infer either product/geometry decision.

<details><summary>Superseded 2026-06-08 handoff (ISSUE-1 Phase 2a-blunt) — kept for its banked detail</summary>

**OLD NEXT PICK: ISSUE-1 — context-menu migration, Phase 2a-blunt.** ISSUE-4's drill overhaul is functionally
complete and its legacy is deleted, so ISSUE-1 (deferred behind it) resumes. Phase 2a-blunt is the
biggest/riskiest of the 2a sub-phases: the blunt-end menu is NOT a builder — it's a **static HTML element**
`#blunt-end-ctx-menu` (index.html) with three heavy pre-wired handlers (`blunt-extrude/bend/twist-btn-ctx` in
main.js, bodies launch slice-plane / deform tool / set mode-indicator). Migrating → dynamic `createContextMenu`
means moving those 3 handler bodies into a new `ui/blunt_end_menu.js` factory + deleting the static element +
its CSS. Route the fix THROUGH the new module (main.js LOC Δ ≤ 0). The primitive supports `danger` AND
`{ type:'custom', el }`. ≥1 factory test; gate vitest + smoke + app exercise. (Alternative if the user prefers:
ISSUE-1 2b spreadsheet ×4, or 2c empty-space — cheaper than 2a-blunt. Or pick up ISSUE-4's optional
assembly-unification / text-breadcrumb, both low-priority.)

> **OPTIONAL USER TODO — re-eyeball the deleted-legacy build** (the deletion is "no behavior change", e2e+smoke
> green, but the multi-helix visual was eyeballed BEFORE deletion): `just frontend`, load
> `Examples/26hb_platform_v3.nadoc`, confirm the click ladder / Tab cycle / level persistence / crossover tube
> still behave exactly as before. (Expected identical — only dead code was removed.)

**ISSUE-4 STILL OPEN (optional, low-priority — pick only if the user asks):**
1. **Assembly unification (decision G)** — assembly adopts the same 1st-click-part / 2nd-click-subelement shape.
   Net-new (no assembly drill exists today).
2. **(Optional) text level-breadcrumb (decision-E)** — a persistent `Strand ▸ End` text trail in ADDITION to the
   glow + filter-row highlight. Confirm before building (the user previously did NOT want a text widget).

**ISSUE-1 context-menu migration — remaining phases (now unblocked):** 2a-blunt (NEXT PICK above), 2b–2e
(spreadsheet ×4 / empty-space / assembly / cadnano ×3), Phase 3+ content cleanup. The primitive supports
`danger` AND `{ type:'custom', el }` (HTMLElement passthrough — for flyouts/widgets the flat-item model can't
express; clicks inside don't auto-dismiss, wire that in the el); reuse both. The rep hover-flyout in
`selection_manager.js` uses the same `{type:'custom'}` pattern, so it's a cheap future migration.

**ISSUE-1 spec recap (banked from the user, so Phase 2/3 don't re-ask):** fewer-but-still-multiple (not
one-menu-per-type); primitive-first then content; editors stay distinct (accept design↔cadnano duplication);
global/bulk actions stay in-menu in a separated bottom section (not moved to a sidebar). Full spec + inventory
table + refined phase plan are in the ISSUE-1 dossier above.

**Sub-phase B notes for whoever audits the badge next:** `ui/sync_badge.js` now composes TWO orthogonal
signals via `_render()` — the base sync status (`setSyncStatus`) and a co-editing sibling count
(`setSiblingCoediting`); the co-edit annotation only paints over the resting green "saved" state, so don't
assume `dot.className` is `sync-dot <state>` anymore (it can be `sync-dot coedit`). The `debugLogging`
gate (sub-phase C) is untouched and must stay panel-tied. The pure `countCoeditingSiblings` deliberately
EXCLUDES same-docId siblings (cadnano child windows share our backend doc = genuinely in-sync).

</details>

**Gotchas banked** (still live — these outlive the issues that produced them):
- **Two-context Playwright canNOT reproduce ISSUE-2.** `BroadcastChannel` does NOT cross Playwright
  browser contexts, so tab B never receives tab A's `file-saved` echo → `selfSavedPaths` never gets the
  path → the SSE reload fires even on the OLD code. The bug only manifests between two REAL same-browser
  tabs (shared BroadcastChannel) that hold DIFFERENT sticky doc ids. Pin the logic with the
  `registerSiblingSave` unit tests; app-verify with the two-real-tab USER TODO in the ISSUE-2 dossier.
- **doc-id model:** independently-opened main-app tabs each mint a sticky per-tab id (`doc_id.js`), so
  "same file in two tabs" ⇒ two different backend docs. Same-doc only happens for child windows opened
  with an inherited `?doc=` (cadnano editor, part editor).
- `grep` treats `frontend/src/main.js` as binary and silently returns no matches — use `rg` or `grep -a`.
- **`getInstanceCenters()` IS populated on the shared (default) renderer for a real loaded `.nass`** (62
  for Belt_test1) — the `scene_harness.js` comment "empty on the shared path" only holds for freshly-built
  INLINE designs (empty `instBoundingBox`). So assembly union-box / center-based features DO work in the
  real app; they just can't be asserted in the inline-fixture e2e (`loadAssemblyWithParts`). Use
  `__NADOC_DBG__.{store,assemblyRenderer}` + `importAssembly` to exercise center-dependent rendering on a
  real fixture (see how ISSUE-3 was app-verified).
- The assembly move/rotate gizmo auto-arms on plain-click (`activateTranslateRotateTool`) and OCCLUDES
  nearby parts in the tight `loadAssemblyWithParts` fixture — so "plain-click A then Ctrl+click a DIFFERENT
  part B" can't be driven in that e2e. Pin that branch with a unit test instead (ISSUE-3 did:
  `toggleInstanceSelection`).


> **History.** Closed issues live in [issues_ledger_archive.md](issues_ledger_archive.md). Read on demand only — never in a routine loop.

## ISSUE-24 — [x] Animation trajectory rows wait forever on stale operation timing

**Goal audit 2026-12-05 — CLOSED INITIALIZATION SCOPE / DOCUMENTED LIMITS.**
docs/animation_trajectory_loading_audit.md explicitly records visible lookup bypass,
independent row initialization and the bounded two-second background idle wait.
animation_panel.js initializes visible choices independently of idle-only polling. The
original orphaned timing callback cause remains unidentified; the fix prevents it from
hanging these rows rather than proving no orphaned timings exist. Retain the report’s
separate rendering/performance limits; no playback or compilation was launched.

User observed all trajectory dropdowns stuck at Loading jobs with indeterminate bars.
Read-only browser evidence showed unfinished POST /design/import timing after the backend
was idle. Job-list lookup awaited the timing idle gate without a deadline; row metadata
and preparation subscriptions depended on that lookup. The exact orphaned render-callback
origin was not established. Fixed visible-request bypass, bounded background wait, and
independent row initialization. Regression tests cover stale timing and pending job lists;
the original panel fails the new pending-list regression. See
[trajectory audit](docs/animation_trajectory_loading_audit.md) for validation and the
subsequent ordered preparation/readiness feature. No topology changes; main.js delta 0.

## ISSUE-25 — PEG coating setup UI and validation boundaries

**Goal audit 2026-12-05 — REVIEW / SPLIT SOFTWARE AND SCIENTIFIC CONTRACTS.** The existing
docs/peg_coating_setup.md barrier catalogue remains the detailed review queue. PEG-06
requires saved-state restoration/engine-activation lifecycle coverage; PEG-08 requires
strict raw validation on legacy persistence paths; PEG-09 requires the stiffness input
numeric contract to accept existing values. PEG-07 is a compatibility decision about half-
count rounding, not permission to change physical graft counts. Keep these four follow-ups
open; prior styling/setup validation does not close them. No engine or scientific inputs
changed in this audit.

2026-09-11, user-requested PEG setup work. [x] Numerical fields now match adjacent
sidebar colors and pass browser contrast checks; invalid raw PEG values are rejected
by the new setup review. [x] Removed density/charge step constraints that rejected
the existing density default and fractional charges.

Open follow-ups: saved setup enablement after entering Simulations (PEG-06),
frontend/backend half-count rounding (PEG-07), shared validation for legacy
Store/New job (PEG-08), and older floor-stiffness step validity (PEG-09). Evidence,
scope and next actions: [barrier catalogue](docs/peg_coating_setup.md).

## ISSUE-26 — PEG Live rejected prepared coating jobs

**Goal audit 2026-12-05 — PARTIAL / NATIVE EXECUTION QUALIFICATION.** docs/peg_live.md
explicitly distinguishes fake-oxpy subprocess coverage and mocked browser Live frames from
real CPU/CUDA stepping. It states the real worker stepping tests have not run and retains
the execution-validation barrier. Keep the implemented UI/worker plumbing, but do not close
real-engine force/sampling validity based on compilation/import. No engine test, simulated
job or guard override was performed.

2026-09-11: [x] Replaced the unconditional PEG Live rejection with an isolated
persistent PEG oxpy worker, job-specific capability gating, retained coating
topology and PEG CM frame output. Reconfiguration preserves topology and current
pose. Build script compiles bindings without replacing stock oxpy. Browser start/
frame/stop test passes with mocked engine responses; real stepping remains gated.
Evidence and unresolved validation: [PEG Live](docs/peg_live.md).


## ISSUE-27 — First autosave erased a blank document's NAMD surface setup

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED FIRST-SAVE SCOPE.** md_jobs_panel.js
recognizes previousPath=null with a new path and no selected job as firstSave, preserving
controls; other path changes reset trajectory/selection/settings. This matches the blank-
document setup correction rather than preserving drafts across unrelated documents. Retain
the recorded charged-surface browser persistence check; no draft job or file was created
here.

[x] Fixed 2026-09-13 within the requested blank-document charged-wall workflow.
Playwright reproduced the enabled surface resetting after New job triggered the
first save. `workspace-path-change` now preserves unsaved controls on that first
save; actual file switches still reset. The charged-surface browser regression
creates a real draft and checks persisted charge, salt and temperature.

## ISSUE-28 — GPU electrode loading and restart initialization

**Goal audit 2026-12-05 — CLOSED LOADER/ORDERING / PHYSICAL LIMITS RETAINED.**
docs/namd_electrode_gpu.md records ./electrode_gpu.so loading, initialization after
finalized settings and per-job checksum pins. Its later screening section explicitly says a
normal 4 fs exit does not prove unbiased screening; matched controls and physical-time
sampling matter. Retain loader/restart acceptance without upgrading scientific validity. No
plugin, engine, timestep, force input or native run was changed.

[x] Fixed 2026-09-14. Managed launch exposed the loader's need for `./electrode_gpu.so`;
client creation also freezes NAMD settings before the existing restart writer adds
new coordinates/output settings. Package conversion now uses explicit relative
loading and initializes after all settings. Force inputs/engine are checksum-pinned.
Native managed 4 fs pilot passes; config and fallback regressions pass. Details:
[managed GPU electrodes](docs/namd_electrode_gpu.md).

## ISSUE-29 — Process adoption matched the validation controller's shell text

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED ARGUMENT MATCHING.**
namd_runner._segment_pid delegates to namd_process.is_segment_command, which requires a
recognized executable basename and a separate exact stage/resume config argument. Shell text
merely mentioning NAMD no longer qualifies. No process was adopted, signalled or launched
during this audit; retain the historical native API acceptance.

[x] Fixed 2026-09-14. `_segment_pid` searched the entire command string for both
"namd" and a config filename, so a shell that mentioned them could be adopted as
NAMD and stall launch. Matching now requires a native executable plus a real config
argument. The same prepared job subsequently launched through the normal API.

## ISSUE-30 — Screening time and stationarity depended on an assumed cadence

**Goal audit 2026-12-05 — CLOSED TIMING CONTRACT / SCIENTIFIC LIMITS.**
docs/namd_electrode_gpu.md records DCD/segment timestep cross-checks, restart handling, a
600 ps health window and separate physical-time block fits. Its explicit matched-control and
timestep-bias limits remain in force. This is not a fresh reanalysis of saved trajectories
or confirmation of physical stationarity; no sampling or health threshold was changed.

[x] Fixed 2026-09-14. Standalone screening used a hardcoded 2 fs time axis, and the
managed health window was 60 frames. A 4 fs run with 2 ps output would mislabel time
and shorten the health question to 120 ps. DCD/segment timing is now cross-checked;
restart rollback is respected; health retains 600 ps and reports its actual span.
Sampling diagnostics use physical-time blocks and report correlation explicitly.

## ISSUE-31 — LAN viewer crashed before join when secure UUID API was absent

**Goal audit 2026-12-05 — CLOSED / CURRENT CAPABILITY CHECK.** viewer_test_bridge.js returns
an inert disposer when crypto.randomUUID is unavailable; viewer_performance.js also has a
fallback identifier for manual metrics. Four focused bridge tests passed. The recorded
nonsecure-origin browser check remains distinct from localhost and was not rerun here. The
nested ensemble-submit issue below is separately audited.

[x] Fixed 2026-09-20. The prepared viewer initialized its optional performance
automation bridge, which called `crypto.randomUUID()` unconditionally. A real
HTTP LAN origin lacks that secure-context method, so startup failed before name
entry. Earlier app checks used localhost, which browsers treat as trustworthy
and therefore did not cover this condition. The optional bridge now stays inert
when UUID support is absent; ordinary rendering and manual performance capture
remain available. A unit regression and production browser test on non-secure
`http://nadoc-lan.test` verify join, rendering, pointer orbit and completed metrics
with both `crypto.randomUUID` and `crypto.subtle` actually undefined. The secure
localhost project passes as well. No `main.js` change for this fix.

### ISSUE-32 — Alpine ensemble review discarded its partition before submitting [x]

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED CONTEXT CAPTURE.** md_submit_review.js
destructures partition with jobId, clusterName, mode, parentId and count before disposing
the overlay. This matches the nested ensemble-submit correction, separate from CPD ISSUE-32.
Retain its existing payload regression; no ensemble or remote job was submitted.

- **Found:** 2026-09-21 while adding the periodic-image submission block.
- **Trigger:** Open ensemble submission review and click Submit.
- **Cause:** `dispose()` cleared `_ctx`, then the ensemble branch read `_ctx.partition`.
- **Fix:** Capture the partition with the other submission values before disposing the overlay.
- **Verification:** `md_submit_review.test.js` exercises ensemble submission with the independent image-gap override and checks the parent, partition, and payload.

<!-- ISSUE-31/32 below were independently assigned on the CPD branch; historical IDs retained. -->

## ISSUE-31 — CPD builder retained a reactant planar improper

**Goal audit 2026-12-05 — RETAIN HISTORICAL TOPOLOGY FIX / QUALIFICATION REVIEW.** The
forcefield tree retains per-isomer topology_audit.json records of added/removed impropers,
while project CPD documentation limits native numerical admission separately from physical
validation. This audit did not rerun or independently rederive the CSV6 atom-type delta,
minimization or 2 ps dynamics. Retrieve the cited native_check.json and exact topology
hashes before relying on that particular model; no CPD test or forcefield edit was
performed.

[x] Fixed 2026-09-20. The bundled THY topology has a planar C5 improper absent
from the v6 research fixture. Native startup of a builder-created CPD reproduced
missing parameters for `CS005 CS001 CS006 CS003`. The CSV6 patch explicitly
removes both reactant C5 impropers; the static audit verifies this exact delta.
Native minimization and 2 ps dynamics passed with all lesion stereocenters intact.
Evidence: `.development-artifacts/cpd-builder-integration-v1/native_check.json`.

## ISSUE-32 — Raw solute coordinates could bypass CPD placement

**Goal audit 2026-12-05 — RETAIN BYPASS-FIX RECORD / CPD BOUNDARY REVIEW.** The original
defect concerns post-placement raw coordinate replacement and graphene-only topology
omission, not merely valid seed import. Retain the stated refusal contract and its two
bypass regressions; this audit did not independently execute the solvation/placement
pipeline or certify a product. Next review should inspect both overrides against formed
products and exact seed/topology audit authority, without loosening placement admission or
rerunning excluded CPD work.

[x] Fixed 2026-09-20 during strand-builder integration. The solvation builder
applied `solute_coords` after audited product placement, permitting reactant
coordinates to overwrite the product. Formed products now reject that raw
coordinate override and graphene-only topology omission. Atomistic seed models
still go through placement and topology audits. Regression covers both bypasses.

## 2026-09-22 VR inspector validation: unrelated backend gate failures

**Goal audit 2026-12-05 — HISTORICAL BROAD-RUN DEBT; NO CURRENT BASELINE CLAIM. This September run lacked a baseline comparison; neither pre-existing status nor present failure is established by its totals. Later focused corrections must be evaluated per dossier. Missing fixtures, geometry failures and transport cases need their exact current repro before closure; no broad suite or CPD execution was launched. Timing-budget policy remains unchanged.**

`just test-smart` selected FAST (full suite deferred without a test session):
8,685 passed, 30 failed, 9 errors, 118 skipped. Recheck after the current workspace
changes settle; no baseline checkout was used, so these are not asserted to be
pre-existing. Failures are outside the inspector files: absent workspace
`smallO-poly.nass`, oxDNA physics-build rejection, aptamer fixture initialization,
animation seek geometry and photoproduct round-trip metadata. Full output retained
at `.development-artifacts/scrywrite-inspector/validation/test-smart.log`.

Timing triage: real upstream oxDNA hybrid execution (8.10s) moved to the existing
slow/oxdna registry; default-preset unit test no longer probes host NAMD. The
Chudoba compiler fixture took 0.33s alone versus 8.16s contended and stays fast.
Ten further offenders in the 68s fast rerun all passed in isolation (0.01–1.78s
calls; 9s guarded run); they stay fast per ISSUE-20. Budgets unchanged.

## 2026-09-22 — Live VR matrix transport interruptions (open)

**Goal audit 2026-12-05 — OPEN — VR TRANSPORT/TIMING REPRODUCTION. The retained capture-heavy motion lateness and socket timeouts have no established root cause. Later decoder throughput improvements do not prove these interruptions fixed. Next authorized physical/instrumented run should use the bounded single-profile probe and preserve frame/sequence/socket timing; no silent input retry, raised deadline or profile blame. No headset/process run was started by this audit.**

Combined, capture-heavy Extrude runs intermittently abort with either a motion
lateness error (250 ms versus the unchanged 150 ms budget) or a three-second
Unix-socket timeout. Native viewing resumes focused; input cleanup releases held
buttons. Root cause is not established; do not label this a profile failure or
silently retry input mutations. Retained examples:
`.development-artifacts/scrywrite-inspector/visibility-03/profiles-1790105505697705522/report.json`
and `visibility-05/profiles-1790106183551253079/report.json` under the same root.
New single-profile reruns (`extrude_probe --preset`) avoid repeating already checked
profiles; failures now retain operation/frame/sequence context in report.json.
The timing/transport budgets remain unchanged. This infrastructure issue is separate
from the reproducible variable-profile wheel-detent overshoot and visible-path fixes.

## ISSUE-33 — null native tool draft stops VR event polling

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED NULL GUARD.** main.js
_requestVRToolPreflight explicitly cancels and returns when draft is absent before reading
target_kind/target_identity. This corrects the undefined-versus-none branch mechanism. The
recorded physical fit/Undo and painted-commit acceptance was not repeated; no native event
stream or molecular commit was produced.

- [x] Guard target resolution when native tool_config draft is null.
- Reproduced in physical fit/undo run: browser pageError at main.js target_identity access after configuration sequence9; polling stopped before valid painted preflight.
- Root cause: optional chaining returns undefined, and undefined !== 'none' incorrectly treated a missing draft as a target snapshot. Guard existence before comparing; same fix for plane-pick branch.
- Regression: vr_painted_commit.spec.js dispatches null draft before valid paint and commit/undo. Validation recorded in VR fit artifacts.

## ISSUE-34 — VR status reader races launch publication

**Goal audit 2026-12-05 — RETAIN RECORDED FIX / SESSION-RACE REVIEW.** The dossier records
atomic private-session replacement and reader nondeletion, with old-record/new-record races
tested. Current VR control modules use temporary-file replacement, but that adjacent pattern
alone is not proof of the exact session-status path. Retrieve the named focused session
race/physical-launch receipt before certifying current behavior. No session file, native
process or orphan was created or removed here.

- [x] Publish complete private session JSON with atomic rename; readers never unlink.
- Physical test launch failed chmod because another status reader removed its partially written state. Native process existed but status reportednone.
- Focused tests observe old record until replace and simulate an invalid old read racing a new record. Owned orphan terminated; diagnostic restored.
- Physical launch/commit/Undo passes after fix (fit-undo-atomic).

## ISSUE-35 — autosave invalidates native topology refresh

**Goal audit 2026-12-05 — RETAIN BOUNDED RETRY FIX / PHYSICAL REVALIDATION.** Keep the
recorded same-design-only snapshot-publication retry contract distinct from replaying
extrusion. The dossier specifies unchanged-revision and switched-document refusal tests;
current save acknowledgements are covered separately under ISSUE-36. This audit did not
execute scene serialization or the three-attempt race. Retrieve those exact
regressions/physical sixhb receipts before generalizing the closure; no topology operation
was repeated.

- [x] Retry snapshot publication for a newer revision of the same design, at most three attempts; never replay extrusion.
- Reproduced with real six-helix42-bp VR paint: commit201, save-workspace advances revision, scene-refresh409 during serialization. Native remains empty.
- Regression covers same-design revision advance, unchanged revision, and switched document refusal. Physical confirmation recorded in sixhb artifacts.

## ISSUE-36 — confirmed autosave leaves VR preflight revision stale

**Goal audit 2026-12-05 — CLOSED ACKNOWLEDGEMENT CONTRACT / CURRENT CHECK.** state.py
captures previous_revision and revision with design_id; frontend client.js advances the
watermark only when previous_revision equals its current watermark. All eight
workspace_save_sync tests passed today. This verifies the acknowledgement boundary, not a
new physical existing-frame commit/Undo roundtrip or a scene-serialization speedup. Retain
the recorded physical acceptance and latency limitation.

- [x] Lightweight confirmed-save acknowledgement includes design_id, previous_revision and revision captured under the state lock.
- Browser advances watermark only for its current design and exact previous watermark, without replacing Design or restarting autosave.
- Reproduced live: all painted cells acquired, repeated frame preflight409 with expected_revision4 after a confirmed autosave. Frontend-only fix was insufficient because the response omitted revision; failure retained.
- Unit regressions cover concurrent edits, document switch and stale acknowledgements. Physical existing-frame commit/Undo/edit/save/reload passes with complete fix; scene serialization remains slow.
- Evidence: `.development-artifacts/vr-workflows/existing-frame-complete/`, save-ack test logs.

## ISSUE-37 — native End selection returns default selection mode in live workflow

**Goal audit 2026-12-05 — PARTIAL / ORIGINAL MODE FAILURE SUPERSEDED.** The entry already
records that two-hand acquisition reached End mode and that browser/native ordering guards
were fixed. The remaining unsuccessful target acquisition belongs to ISSUE-38, rather than
evidence that mode selection still fails. Current native interaction and selection-owner
code retain exact-End filtering. Retain physical workflow review: confirm the two-hand
menu/event ordering on the current build and link the result here; no headset or live native
run was performed in this audit.

- [ ] Diagnose native selection-level publication/browser feedback ordering.
- New physical end probe reaches a visible terminal using captured depth and the
  production selection sphere (12cm in front of controller). Submitted-eye image
  confirms overlap. Browser feedback reports selection_level default and two
  strand owners; native selection_kind stays none after5s. No geometry committed.
- END was requested through the options menu. Root cause not established;
  reordered Paint exit before END still fails. Stop repeating unchanged probe;
  inspect native level state/event publication and browser event ordering next.
- Evidence: `.development-artifacts/vr-workflows/end-observed/` (trace, pick/
  selection-volume stereo) and `end-level/`. All temporary workspaces cleaned;
  idle diagnostic viewer restored and observed focused in end-restored.json.

### ISSUE-37 follow-up — menu acquisition and event ordering separated

- Live hover assertions show END was not hit: aiming with the hand holding the
  wrist menu changed the target. Two-hand setup (left menu/right input) fixes
  acquisition; end-two-hand trace now reports selection_level end.
- Fixed two code ordering hazards separately: browser processes mode before
  selection from one poll; native ignores level feedback predating a newer local
  choice. Frontend event-order regression and native sequence guard tests pass.
- End commit still unverified: acquired selection contains two terminal owners
  plus an axis alias mapping to the distant end. Record below, not a mode failure.

## ISSUE-38 — end volume acquisition includes coarse spanning axis owners

**Goal audit 2026-12-05 — PARTIAL / PHYSICAL USABILITY REVIEW.** Current
native/vr_viewer/src/selection_owner_index.hpp and interaction.hpp reject segment identities
in End mode; interaction_test.cpp includes the single-remote-end segment case. Recorded
physical Confirm/Undo/save/reload evidence in this entry supports the exact-target fix, but
does not resolve dense/noisy acquisition or the documented need for 4x zoom. Keep the
usability remainder open. Next: current-build physical acquisition at normal and adjusted
scale, preserving exact owner identity and extrusion scope; no new headset evidence is
claimed.

- [ ] End-mode sphere on a visible terminal returns multiple end owners, including
  a remote endpoint from a spanning axis alias; browser correctly refuses a single
  tool target. Two terminal nucleotides at the local face are also within25mm sphere.
- `selectionVolumeOwnerToken` picks the first matching typed alias; current
  `resolveSelectionVolumeHits` also forwards unresolved coarse identities.
- Need explicit exact-end acquisition behavior/diagnostic scale and a regression
  excluding distant endpoints. Do not weaken target identity or silently widen
  extrusion scope. Evidence: end-two-hand trace and selection-volume eye images.

### ISSUE-38 checkpoint — live exact-end continuation succeeds

End-mode owner lookup now rejects primitives with multiple end aliases instead
of choosing the first; unresolved End primitives are excluded from selection.
Native regression covers ambiguous axis, interior and exact terminal cases.
The physical probe targets a visible terminal backbone bead (ideal pixel/depth
acquisition), verifies the selected owner and commits42→63bp on exactly one helix.
Native Undo restores42/42; cadnano edit/save/reload preserves210nucleotide positions.
`end-roundtrip-framed` passes. Broader coarse primitives with only one remote end
alias, arbitrary multi-end usability, noisy acquisition and through-lens visibility
still need coverage; do not generalize this diagnostic to all end picking.

### ISSUE-38 spanning single-end alias follow-up

End filtering now also excludes `segment:` identities even if their alias list
contains only one end. Regression covers this formerly ambiguous coarse case.
Physical end-segment-filter passes exact Confirm/Undo/cadnano edit/save/reload.
Dense multiple exact terminals still remain a user acquisition/usability concern;
no arbitrary owner selection or extrusion-scope widening was added.

### ISSUE-38 combined-workflow scale evidence

The12helix combined workflow could not acquire the visible terminal at its initial
recentered scale (`combined-authoring`). A recorded4×normal two-hand zoom allowed
exact end acquisition and continuation (`combined-zoom`, `combined-transition`).
No selection tolerance or owner-scope changes. This diagnoses an acquisition-scale
usability boundary; noisy acquisition remains unresolved, not closed by ideal zoomed input.

## ISSUE-39 — Tools menu Extrude does not open paint tablet

**Goal audit 2026-12-05 — RETAIN MENU FIX / PHYSICAL WORKFLOW REVIEW.** Native
interaction.hpp explicitly recognizes targetless Extrude/Sweep configuration identities. The
original record also requires shared visible-menu initialization and forbids treating hidden
semantic activation as menu evidence. No native viewer or headset check was run here.
Retrieve the menu-capability-fixed physical receipt and initialization regression before
claiming current visible-UI roundtrip acceptance; do not widen other tools’ selection
requirements.

Reproduced through profiled visible Tools→Inspect→Extrude clicks in physical viewer
(menu-activation-real). Tool settings open but extrude.open staysfalse.
Radial/semantic activation initializes the lattice; the tools-menu branch omitted
that block. Existing framing helper also hid the discrepancy by activating tools
internally; it now accepts an explicit visible-UI callback. Extract existing lattice
initialization to one shared helper and invoke it from both paths. First fix alone
exposed a second gate: ToolShell classified targetless Extrude as unsupported,
so the menu never entered configuration. Targetless Extrude now explicitly requires
configuration; other tools retain their selection requirements. Native regression
added; menu-capability-fixed physical VR-first roundtrip passes. Native36tests
and26focused tooling tests pass. Shared initialization opens the tablet through
visible menu controls, including framing callbacks, without semantic activation.
No geometry or input-tolerance change.

## ISSUE-40 — VR labels silently drop minus signs

**Goal audit 2026-12-05 — CLOSED GLYPH FIX / PHYSICAL LABEL REVIEW.** stroke_font.hpp
contains distinct minus and plus bitmap rows; minus is no longer the blank fallback. This is
the exact rendering omission described. No native eye capture or numeric behavior changed in
this audit. Retain the settings-sign submitted-eye check separately from hover/action
correctness; retrieve its report if current label legibility needs confirmation.

Observed in settings-targets-steady/wheel-before-drag/left.png: intended -1 BP
renders as 1 BP, DIRECTION - loses its sign, and SIZE - is indistinguishable by
sign. Root cause: stroke_font.hpp supports '+' but omits '-' and defaults unknown
characters to blank glyphs. The numeric target/hover checks still pass, so they
cannot establish label clarity. Add the horizontal minus glyph and regression
that it differs from both blank and plus. No action IDs or numeric behavior change.
Validation and submitted-eye review: settings-sign-* artifacts; status recorded
in settings-targets-validation.md. This mechanical correction is within the user's
explicit VR UI clarity goal.

## ISSUE-41 — Native authored-pixel presence check accepts an unhelpful review view

**Goal audit 2026-12-05 — CLOSED OPT-IN ORACLE / COMFORT STILL OPEN.** review_view.py uses
ordinary observation gestures and requires at least 1000 pixels, useful major/minor coverage
and edge margins, instead of relying on the old 100-pixel presence test. It does not mutate
design records. The opt-in/legacy distinction remains explicit. Keep physical headset
comfort and authoring-trace delivery open; submitted-eye/desktop screenshots do not prove
through-lens visibility or interaction comfort. No viewer was launched.

Resolved for opt-in authored-geometry review checks2026-09-23; physical headset
comfort and authoring-trace delivery remain separate open validation work.
Originally observed in combined-profile-approach/freeform/framed/left.png.
Desktop reload image usefully shows both bundles. Native1852x2056submitted eye
has only82x64authored-pixel bounds (1383nonzero IDs); the >=100pixel assertion
passes despite poor review visibility. Native view is largely end-on. Do not infer
missing/malformed geometry: independent19helix/2frame/1554position save-reload
oracles pass. Whether additional scale/bounds behavior contributes remains unproven.

Next: improve observation via ordinary view rotation/zoom, retaining original
capture as the failed observation condition; verify useful nonempty projected
bounds and distinguish both frame groups. Strengthen the visibility oracle with
negative tiny/offscreen cases. Check delivered desktop mirror separately; native
submitted eyes are not through-lens evidence. Do not enlarge hitboxes or alter
canonical geometry to fix an observation condition. See cell-approach-validation.md.

Resolution: `tools/vr_workflows/review_view.py` applies ordinary grip rotation and
bounded scale gestures after authoring, retaining the original view. Both-eye
coverage, per-cluster visible primitive counts and RGB checks reject tiny, blank,
edge-clipped, missing-group and black-image cases. Enable `NADOC_VR_REVIEW_VIEW=1`
and `NADOC_VR_DESKTOP_REVIEW=1`. Combined and variable_deliberate VR-first pilots
pass independent geometry/round-trip and actual X11 mirror checks. Configuration
and scene revision remain unchanged by observation. Existing legacy presence-only
checks remain when flags are absent. Evidence: `.development-artifacts/vr-workflows/review-view-validation.md`.

## ISSUE-42 — Simulations browsing prepares an entire assembly; recommendation GET rejected

**Goal audit 2026-12-05 — CLOSED PASSIVE-REQUEST CONTRACT / AUDIT INSPECTED.**
simulation_context.js distinguishes methods and excludes passive engine job/status reads
from assembly materialization. The tracked assembly_simulations_20260927.md records the GET-
body reproduction, isolated browser checks and unchanged source hashes, while retaining
broad-suite debt. This supports passive browsing separation, not a new assembly launch or
flattened authored part. No assembly or Design slot was modified.

2026-09-27: [x] Opening Simulations reached automatic availability/list/recommendation
requests which all unconditionally materialized the assembly into the Design slot.
The recommendation also supplied a body with GET, rejected by real Chromium.
Request preparation now distinguishes passive browsing from design consumers;
assembly facts and job identity no longer require flattening. Failed preparation
cannot launch against stale Design state. See
`docs/audits/assembly_simulations_20260927.md` for the reproduction, parity scope
and validation. No scientific topology or physical sampling changed.

## ISSUE-43 — Assembly FEM launch rebuilds browser geometry and polling rehashes full topology

**Goal audit 2026-12-05 — RETAIN SCOPED EXECUTION FIX / LIMITS INSPECTED.** The tracked
assembly_fem_execution_20260927.md distinguishes compact explicit FEM preparation and
snapshot-owned display from passive browsing, preserves numerical inputs and records final
isolated smoke/frontend acceptance. Its expensive-mode/aggregate-test limitations remain
separate. No native FEM solve, assembly flattening or result computation was repeated in
this audit; do not treat the historical completed checks as current remote capacity.

CanDo/SNUPI assembly launch prepared a full frontend Design projection before creating
jobs; matching backend fingerprints could then incorrectly select live-part geometry
for assembly result display. Preparation and large result reads also occupied the API
event loop, while FEM polling bypassed the shared revision fingerprint cache.

Fix: compact backend-only preparation, snapshot-owned display, worker-pool API work,
shared revision fingerprint cache, CPU launch policy and failure-safe optimistic rows.
The native BigO check additionally exposed a no-RMSF node-summary error: unpaired
terminal bases were counted as duplex nodes. Counts now use the FEM axis records.
Validation and expensive-mode limits: [execution audit](docs/audits/assembly_fem_execution_20260927.md).

## ISSUE-44 — CanDo thermal reconstruction repeats immutable geometry and hides progress

**Goal audit 2026-12-05 — RETAIN JOB-LOCAL OPTIMIZATION / AUDIT INSPECTED.**
cando_thermal_optimization_20260927.md records one job-local numeric reconstruction context,
representative full reconstruction as oracle, per-frame cancellation and a 15-test native
lifecycle pass. Its originally stopped BigO job is historical state, not a currently
observed process. Retain numerical-equivalence and workload limits; no sampling count,
solver or thermal job was changed.

BigO's 48 thermal frames rebuilt full reference geometry and discarded full
orientation/axis records on each iteration; progress updated only every five frames
and gave all thermal work an 8% weight. Stop waited for the whole prediction.
Fixed with a job-local numeric reconstruction context, XYZ-only frame path,
bounded statistics/streaming persistence, per-frame labels and cancellation
boundaries. The original full reconstruction remains the representative geometry
path and numerical oracle. [Evidence and limits](docs/audits/cando_thermal_optimization_20260927.md).

## ISSUE-45 — Completed BigO CanDo views freeze during scene rebuilds and joint remapping

**Goal audit 2026-12-05 — CLOSED SCOPED DISPLAY FIX / PERFORMANCE LIMITS.**
cando_visualization_guards_20260927.md records compact all-position display above 50k
nucleotides, bounded metrics/caches, cancellation and read-only completed-job checks. Its
SwiftShader timing is explicitly not a hardware-GPU guarantee and its broad sweep retained
eight unrelated photoproduct failures. Keep these boundaries and the detailed small-view
behavior; no solver rerun or new full-scene timing was made.

Four result modes rebuilt detailed geometry or performed quadratic cylinder-joint
mapping; hidden shared source meshes remained in render traversal. Stale loads
could override newer mode choices, and large metric graphs downloaded full JSON.
Fixed with compact exact-position point/line displays above 50k nucleotides,
indexed joints, root visibility, bounded transport/caches, cancellation epochs,
and GPU scalar recoloring. Detailed small-result views remain available. See
[visualization audit](docs/audits/cando_visualization_guards_20260927.md).

## ISSUE-46 — Simulation fingerprint cache can match a recycled object ID

**Goal audit 2026-12-05 — CLOSED / CURRENT ID-REUSE REGRESSION PASS.** oxdna_staleness.py
stores a weak reference alongside the cached fingerprint and validates actual object
identity. The exact deterministic reused-object-ID regression passed via just test-focused
(1 passed, 4.70 s). This confirms the reported cache collision fix without retaining closed
large designs or changing simulation fingerprints.

Closing and reopening a document can recycle the Python design object's ID at
the same revision. The cache now verifies a weak reference to the actual design
before returning its fingerprint, avoiding stale results without retaining closed
large designs. A deterministic ID-reuse regression and all 18 staleness tests pass.

## ISSUE-47 — SNUPI result views rebuild large scenes and unbounded trajectories

**Goal audit 2026-12-05 — CLOSED TRANSPORT SCOPE / RENDERER SUPERSEDED.**
snupi_visualization_guards_20260928.md records bounded frame/index transport, cancellation
and metric ownership, with explicit broad-test failures and no new physical simulation. Its
point/axis-line appearance is historical: November 19 ISSUE-250 replaces SNUPI’s fallback
with lit instanced sphere/tube rendering. Retain the transport/ownership closure without
claiming the old glyphs remain the current renderer or applying the SNUPI change to CanDo.

SNUPI retained the pre-guard FEM visualization paths, uncancelled panel races and
per-job metric caches. Dynamics downloaded every JSON frame and rebuilt position
objects on every tick. Static modes now reuse the bounded compact renderer and
metrics controller; trajectory playback indexes and loads one frame at a time,
reuses GPU buffers and cancels stale scrubs. [Audit](docs/audits/snupi_visualization_guards_20260928.md).

## ISSUE-48 — VR representation acknowledgements fall back to Full; selective loads erase Full

**Goal audit 2026-12-05 — CLOSED LOADING CONTRACT / MOTION LIMIT RETAINED.** The tracked
vr_representation_parity_20260929.md records all eleven acknowledgements, selective-load
availability and both-eye geometry. It explicitly says the heavy-session motion matrix did
not pass and retains 151–163 ms late reaches, while the separate final cylinder matrix
passed. Do not collapse those into an all-representation comfort/timing pass. No native GL
or headset run was performed.

- [x] Share all eleven representation names across both browser publishers.
- [x] Install only genuinely available native blocks; injected reference axes do
  not replace Full geometry or blank Beads.
- [x] Reuse desktop cylinder geometry/default radius and persisted colors; draw
  sidebar aiming rays before trigger presses.
- [x] Add actual browser acknowledgements and per-representation stereo model
  pixel checks to the reusable VR tour.

The stale four-name API allowlist caused the 99% state despite desktop success.
A separate nonempty-block test confused injected reference axes with requested
geometry. See [audit](docs/audits/vr_representation_parity_20260929.md).

## ISSUE-49 — VR shadow parity and continuous sidebar navigation (2026-09-29)

**Goal audit 2026-12-05 — CLOSED RENDER/SCROLL SCOPE / COMFORT LIMIT RETAINED.**
vr_shadow_scroll_20260929.md records common lit cylinders, 200 ms adjacent-row scrolling,
clipping/ancestry fixes and final five native tests plus smoke. It preserves missed
acquisitions and the earlier browser baseline race; dense-scene timing, physical comfort and
OS-window occlusion remain unproven. Keep those follow-ups distinct from the corrected
shadow/scroll behavior; no geometry, radii or native input tolerance changed.

- [x] Stick/Ball & Stick bonds bypassed lighting via a GL_LINES branch; use the
  shared cylinder color/shadow geometry and lighting path.
- [x] Touchpad focus could not reach off-page rows; reveal one adjacent item with
  a 200 ms eased transition, including simulation jobs/visualizations.
- [x] Clip moving row graphics and hit boxes consistently; retain fixed custom
  headers, prevent inverted offscreen hit rectangles, and clamp scrollbar thumbs.
- [x] Indent category descendants from catalog ancestry rather than label guesses.

Verification and retained failed attempts: [audit](docs/audits/vr_shadow_scroll_20260929.md).

## ISSUE-50 — Representation loading blocks VR frame delivery (2026-09-29, OPEN)

**Goal audit 2026-12-05 — RUNTIME PERFORMANCE / HEADSET REVIEW.** The tracked
vr_loading_frame_delivery_20260929.md still records the 73.87 ms Surface gap, correlated
62.13 ms runtime wait and failed fourth profile. Those results support the CPU preparation
fix but not closure of presentation latency. Next: capture the same registered
representation-loading/browser-representation workflows on the intended physical host with
current runtime provenance, then separate GPU, XR-end and compositor waits. Physical comfort
remains an explicit review item; do not change runtime settings or thresholds based on
historical timing alone.

- [x] Reproduce with real browser launches and controller-selected Stick,
  Ball & Stick and Surface; retain end-to-end CPU phase traces.
- [x] Locate 226–806 ms style-application blocks outside the old frame timer.
- [x] Reproduce a separate 112 ms Surface frame gap at 49.198%.
- [x] Attribute the earlier gap: synchronous avatar-state publication (335 ms).
- [x] Move CPU preparation off the XR loop; stage GPU uploads within a budget.
- [x] Preserve bounded resident caches, add loading guards and frame-time gates.
- [ ] Resolve residual XR submission/presentation waiting: final 73.87 ms gap
  with nearby SteamVR wait-for-present 62.13 ms (GPU <5.87 ms).
- [ ] Complete all four controller profiles without replay deadline failure
  (three completed; variable_deliberate failed at 162 ms) and headset comfort review.

Diagnosis and primary-source research: [audit](docs/audits/vr_loading_stalls_20260929.md).
Implementation and finer profile: [follow-up audit](docs/audits/vr_loading_frame_delivery_20260929.md).
Reaching 100% is functional success, not evidence of comfortable frame delivery.

## ISSUE-51 — Detailed VR representations trail during motion (2026-09-29, OPEN)

**Goal audit 2026-12-05 — RUNTIME REGRESSION / CONTROLLED MOTION REVIEW.** The tracked
vr_motion_regression_20260929.md retains the restored-renderer result and a failed Ball &
Stick motion window, and identifies local desktop GPU contention as a possible confound. The
tour catalog still exposes four-profile representation workflows. Next: compare matching
original/current motion conditions on the physical runtime, keeping lighting, quality and
head-relative tracking intact. A loaded 100% model or a passing stationary pixel check
cannot close this regression; no current headset session was examined here.

- [x] Record the user's baseline: loaded-model motion was satisfactory before
  the loading-freeze changes; treat new blur/lag as a regression.
- [x] Remove speculative lighting/shadow optimizations and restore original
  head-relative lighting and shadow rendering, including removal of shadow reuse.
- [x] Compare legacy/staged GPU uploads with the same saved Stick scene: identical
  final pixels and approximately equal 5.5 ms median GPU time.
- [ ] Isolate remaining post-load frame-delivery regression in the real runtime.
- [ ] Complete all four motion profiles and physical-headset review.

[Investigation and retained unsuccessful experiments](docs/audits/vr_motion_regression_20260929.md).

## ISSUE-52 — Hidden animation slab connectors contain NaNs (2026-09-30, FIXED)

**Goal audit 2026-12-05 — CLOSED / CURRENT RENDERER CHECK.** All three
helix_renderer.simulation_visibility tests passed today, covering the recorded
hidden/restore display path. Retain the finite collapsed-connector contract without changing
visible placement; no authored molecular state or live presentation frame was generated.

- [x] Reproduce by fading a slab to zero scale; its connector matrix becomes
  nonfinite and the shared-presentation host rejects the frame.
- [x] Skip rotation decomposition for collapsed slabs and hide their connectors
  with a finite zero-scale matrix. Visible slab placement is unchanged.
- [x] Regression test covers the hidden endpoint and restoration to visible geometry
  in `helix_renderer.simulation_visibility.test.js`.

## Archive transfer progress appears stalled during a large file — 2026-10-03

**Goal audit 2026-12-05 — ARCHIVE PROGRESS FIX CONFIRMED BY SOURCE; HISTORICAL TRANSFER TERMINAL. Current copy loop advances moved_bytes per 8 MiB chunk, matching the recorded fixed status and earlier memory reconciliation. The old running snapshots and do-not-reload warning describe the completed October transfer, not a confirmed live handle now. cube_pore recovery is historical receipt evidence; no new transfer, deletion, restart or live-job probe occurred. New moves still require exact ownership and verified copy-before-delete.**

- **Status:** Fixed 2026-10-03 after the original transfer finished; user explicitly authorized the fix and recovery of a later interrupted cube_pore move. Copy progress now advances every 8 MiB; frontend reports a lost/idle task after restart instead of polling forever. Regression reproduced red before implementation; 22 archive tests and the frontend interrupted-task test pass.
- **Observed:** Change directory for `small_plate` production job `a5e2cf157a76` to `/mnt/f/NADOC/a5e2cf157a76` shows roughly 1.2 GiB (1%) and appears stopped.
- **Read-only evidence:** `/api/md/jobs/a5e2cf157a76/archive-status` reports `state=running`, `error=null`, `moved_bytes=1318619828`, `total_bytes=201664351423`. Meanwhile the destination `package/small_plate_namd_solvated/output/small_plate_01_production_200ns_k0.dcd` grew across checks from 643,497,984 to 2,162,028,544 to 3,809,603,584 and now 23,384,252,416 bytes. The transfer is progressing; the displayed count excludes the current file.
- **Confirmed cause:** `backend/core/job_archive.py::_copy_tree_with_progress` calls `shutil.copy2(s, d)` for an entire file, then increments `progress['moved_bytes']` only after it returns. Frontend polling displays the stale backend counter correctly. This is transfer-progress reporting granularity, not evidence of a stopped copy.
- **Follow-up after completion:** Add progress within a single large file (bounded chunk copying or another low-overhead mechanism), preserving metadata, copy-then-delete safety, rollback behavior, and throughput. Pin a regression test proving progress advances before the first large file finishes; verify monotonic totals and failure handling.
- **Operational constraint:** Do not edit backend/scripts, restart/reload NADOC, cancel, remount, or modify source/destination files during this transfer. The move task runs in a background thread and would be interrupted by a backend reload. Verify terminal transfer status and destination/index consistency before starting the fix.

**cube_pore recovery completed (2026-10-03):** Interrupted Alpine production job
`a4cb52583c26` resumed and verified against its original using SHA-256 for all
37 files. Archive index updated, original removed only after verification; archived
job loads successfully. Audit: `.development-artifacts/archive-recovery-cube-pore-20261003/`.

## ISSUE-53 — Backend FAST environment failures during tool validation (2026-10-04, OPEN)

**Goal audit 2026-12-05 — ENVIRONMENT/SCIENTIFIC INVENTORY / HISTORICAL BROAD DEBT.** This
bundles missing native viewer/build and external CPD evidence, a host-admission refusal, a
CPD comparison and contention-inflated timings. Current CLAUDE.md requires serialized
focused validation and explicit CPD opt-in. Next: assess native build/host requirements only
on the intended runtime and inventory unavailable external evidence; route CPD to its
dedicated session. Do not alter geometry references, weaken WSL admission or reclassify
healthy tests to make this historical broad report green.

Reproduced with `just test-smart`: 9,633 passed, 19 failed, 17 skipped. Ten VR
representation tests require missing `native/vr_viewer/build/nadoc-vr-viewer`;
seven photoproduct review tests require an unavailable external definition-review
packet; VR startup rejects this WSL host; CPD snapshot-refresh preservation fails
its coordinate comparison. These failures are outside the design-tool changes.
Evidence: `.development-artifacts/tool-selection-clear-20261004/backend.log`.
Next: reproduce in the relevant environment/fixtures; investigate the CPD
comparison without updating locked scientific geometry or its reference data.
The 186 s aggregate runtime warning has no per-test violators (maximum 4.06 s);
the run overlapped the frontend suite. Slow-test triage made no classifications
or budget changes because no individual heavy test was identified.


Linear-pattern validation follow-up (2026-10-04): `just test-smart` chose **FAST**;
9,640 passed, the same 19 failures, 17 skipped, 243.15 s. FULL remains deferred.
Six timing flags occurred while the backend, frontend and browser suites competed
for CPU. Isolated `just test-focused` reruns all passed below 5 s per test
(including setup); no marker or budget changes were warranted:

| Test | Contended call (s) | Isolated call (s) | Work measured |
|---|---:|---:|---|
| `test_undo_cap_enforced_for_large_assembly` | 8.64 | 1.59 | 15 history snapshots of 2,000 instances |
| `test_display_route_surfaces_extension_tails` | 6.65 | 1.41 | 6HB routing and mocked relaxation display |
| `test_teeth_spec_matches_hand_calls` | 5.79 | 0.80 | Two equivalent bundle/extrusion builds |
| `test_prepare_excludes_both_extra_bases_topology_exactly` | 5.78 | 1.47 | Small atomistic export and mocked solvation |
| `test_display_route_surfaces_extra_bases` | 5.70 | 1.40 | 6HB routing and mocked relaxation display |
| `test_namd_bundle_zip_contents` | 5.05 | 0.51 | 6HB atomistic PDB/PSF archive generation |

Evidence: `.development-artifacts/linear-pattern-test-smart.log` and
`.development-artifacts/linear-pattern-timing-triage.log`. No broad rerun was
needed to re-diagnose the already-known missing-environment failures.

Custom-vector/UI follow-up: FAST has 9,644 passes, the same 19 failures, and
17 skips (115.65 s pytest / 121 s guard). FULL remains deferred. The timing report
has no per-test violators (maximum 4.39 s across 9,680 cases); the frontend suite
ran afterward. Slow-test triage found aggregate suite cost rather than an
individual over-budget test, so no classifications or budget changes were made.
Evidence: `.development-artifacts/linear-pattern-custom-smart.log`.


Headless parity follow-up (2026-10-11): final `test-smart` decision **FAST**;
10,529 passed, 90 skipped, one archive timeout and four CPD fixture errors
(121.62 s). **FULL DEFERRED**, recorded in `.nadoc-slow-pending`. The CPD preview
fixture rejects `cis-anti-I` after separate working-tree chemistry-definition
changes; those scientific assets were left untouched. The archive test's path
does not call the new runtime; its retry passed in 0.32 s. All six timing-flagged
tests passed in an isolated 6.06 s run (individual calls 0.23–0.85 s); no genuine
heavy work or reclassification. An earlier run's three IPC failures were caused
by overlong AF_UNIX paths under the archive TMPDIR; a shorter test-owned path
resolved them. The earlier native review-gate timing flag fell from 10.4 s to
0.30 s on retry. Polling responsiveness tests now bind a temporary workspace for
every engine catalog, avoiding real workspace scans; all ten pass in 1.31 s.
No test budgets or guards changed.

Frontend validation: 7,796 passed, one skipped, two unchanged
`md_jobs_panel.test.js` RAM-confirmation failures (lines 2067/2109), reproduced
in isolation. Readiness app exercise: two passed; smoke: 23 passed. Lint has five
unrelated unused-import findings in VR prompts and CPD tests. Evidence and exact
failure names: `.development-artifacts/headless-api-parity-20261010/`.

## ISSUE-54 — Pattern confirmation treated rejected requests as success (2026-10-04, FIXED)

**Goal audit 2026-12-05 — CLOSED / CURRENT REQUEST REGRESSION PASS.**
pattern_requests.test.js asserts both circular and linear wrappers reject the backend error
while retaining the current design, rather than syncing null as success. All five tests in
that file passed. This confirms API rejection handling; a new real panel/app gesture was not
performed.

[x] `createCircularPattern` previously passed `_request`'s null failure through the
sync helper. The tool then closed its preview as though creation had succeeded.
Circular and linear request wrappers now reject with the recorded backend error,
so the panel retains its inputs and preview for correction. Covered by
`frontend/src/api/pattern_requests.test.js` and the linear panel rejection test.
## ISSUE-59 — All-helix cluster creation leaves a dangling lattice placement reference (2026-10-05, RESOLVED FOR CURRENT AUTHORING)

**Goal audit 2026-12-05 — RESOLVED FOR CURRENT AUTHORING / LEGACY REPAIR SEPARATE.**
routes_clusters.add_cluster now delegates to part_group_recording.create_group, which
records GROUP_CREATE_VERSION=3; the old default-removal implementation is no longer the
authoring path. Existing
test_ordinary_all_members_group_records_v3_with_one_undo_and_valid_serialized_state passed
via just test-focused (1 passed, 4.53 s): actual route, version-3 record, valid JSON
roundtrip, independent verified replay, and Undo restoration. test_group_creation_v2.py also
documents retained empty placement owners; the separate legacy characterization
intentionally preserves the invalid version-1 effect. Close the current product defect; do
not infer that the retained Benchy file or legacy histories were repaired or republished.

- **Status:** `[ ]` OPEN; observed during the native-tool Benchy benchmark. The saved design was repaired through existing tools; product cluster code is unchanged.
- **Repro / observed:** Create a square-lattice bundle, continue it with `hb.extrude`, then call `hb.add_cluster(..., helix_ids=all_helix_ids)` and save normally. The resulting Benchy file has 1,157 helices and one new cluster, while `lattice_frames[0].placement_cluster_id` still names the removed default cluster. `Design.from_json(...)` rejects the saved file with `Value error, lattice frame placement cluster is missing`.
- **Confirmed location:** `backend/api/routes_clusters.py::add_cluster` removes an emptied default cluster from `cluster_transforms`; the observed output retains its ID in `lattice_frames`. No broader behavior is inferred.
- **Evidence:** [Retained invalid native design](.development-artifacts/benchy_20261005/Benchy_v4_initial_invalid.nadoc), [frame/cluster IDs and native reload error](.development-artifacts/benchy_20261005/cluster_bug_evidence.json).
- **Benchmark workaround:** Keep the existing placement cluster and rename/patch it through `update_cluster`, then save normally. The corrected file passes native reload; see [final native geometry validation](.development-artifacts/benchy_20261005/native_model_validation.json).
- **Follow-up:** Pin a minimal create-cluster → save → native-reload regression before changing placement-cluster handling.

## ISSUE-60 — Extruded fresh cells are omitted from default placement-cluster membership (2026-10-05, OPEN)

**Goal audit 2026-12-05 — PARTIAL / EXACT CONTINUATION REGRESSION NEEDED.** Current
backend/core/lattice_frames.py append_frame_bundle appends fresh helix IDs to the referenced
placement owner; routes_frame_extrusion.py uses that helper for frame-based extrusion.
test_group_creation_v2.py contains a refill-empty-owner regression. This is stronger than
the original statement that no membership handling changed, but it does not establish the
exact headless extend_inplace Benchy contour path followed by whole-cluster Move and
saved/reopened replay. Keep open pending that bounded regression and route trace. No
benchmark file or molecular placement was changed.

- **Status:** `[ ]` OPEN; observed during the native-tool Benchy benchmark. Only the benchmark design received a native membership patch; product extrusion/cluster code is unchanged.
- **Repro / observed:** Create 443 square-lattice cells, then call `hb.extrude(..., extend_inplace=True)` for successive contours containing fresh cells. The completed design has 1,157 helices, but its default placement cluster still contains only the original 443. Moving that cluster by `[-1.649, 0, 0]` nm moves 443 helices and leaves 714 unmoved. Actual occupied-domain geometry then differs from the intended uniformly moved reference by 972 missing and 874 extra sampled cell-slabs.
- **Evidence:** The final saved file's last `extrude-continuation` post-state still records the 443/1,157 membership before the workaround; [read-only extracted counts and observed movement](.development-artifacts/benchy_20261005/cluster_bug_evidence.json). [Native build log](.development-artifacts/benchy_20261005/build.log) records the contour growth. Entry points to investigate are `backend/api/headless_build.py::extrude` and its native bundle-continuation route; no deeper cause has been established.
- **Benchmark workaround:** Use native `update_cluster` with `PatchClusterBody(helix_ids=all_1157_ids, commit=True, log=True)`, retaining the intended whole-model Move, then save. [Native domain validation](.development-artifacts/benchy_20261005/native_model_validation.json) now matches all 11,984 measured cell-slabs with zero missing, extra, or off-grid intervals; [occupied-domain renders](.development-artifacts/benchy_20261005/native_model_views.png) preserve the openings.
- **Follow-up:** Pin a minimal fresh-cell continuation → default-cluster Move regression and verify membership/placement after normal save/reload.

## ISSUE-55 — Native atomistic and print export fail above 702 strands (2026-10-05, FIXED)

**Goal audit 2026-12-05 — CLOSED IDENTITY IMPLEMENTATION / NATIVE EXPORT SCOPE.**
chain_ids.py provides unbounded alphabetic encoding/decoding with the original A..ZZ prefix
unchanged. This addresses the 702-label indexing limit, not arbitrary PDB identity/format
limits or physical correctness. Retain the recorded 3062-strand/export compatibility checks;
no Benchy model or print surface was rebuilt or published in this audit.

- [x] Reproduce the 3,062-strand Benchy failing before surface extraction: `build_atomistic_model` indexes beyond `A`…`Z` while assigning chain 702.
- [x] Replace the two-letter limit with shared alphabetic chain labels (`A`…`ZZ`, `AAA`…), preserving all existing 702 labels. Generalize PDB single-character cycling and the matching NAMD package/playback encoders.
- [x] Verify 24 focused chain tests, including a real 3,062-strand atomistic model and legacy semantic component IDs such as `ST0`. Existing NAMD segment-order, streptavidin preparation, and large-design PDB-connectivity compatibility tests also pass. Native Benchy print export now completes.
- **Scope:** Identity bookkeeping only; no topology, atom placements, phase constants, or surface algorithm changes. See `backend/core/chain_ids.py`, `tests/test_chain_ids.py`, and [native export provenance](.development-artifacts/benchy_20261005/Benchy_v4_candidate.provenance.json).

## ISSUE-56 — VR Extrude Confirm leaves editing windows open; menu text collides or fades (2026-10-05, FIXED)

**Goal audit 2026-12-05 — RETAIN FUNCTIONAL CLOSURE / TIMING FAILURES RETAINED.**
vr_menu_formatting_20261005.md is present and explicitly preserves 0.153/0.155-second late
reaches against the unchanged 0.150-second limit, as well as the successful
layout/render/commit evidence. Those failed timing attempts are not cleared by the 12001
layout or 425 render counts. Physical through-lens legibility/reach comfort remain separate;
no native viewer or headset was launched.

- [x] Accepted Confirm dismisses the painter and right-hand menu immediately, freezes the submitted target/configuration, and clears the successful draft while retaining feature-bound Undo. Failed/refused commits restore the draft with fresh validation.
- [x] Audit all sidebar tabs, tool pages, legacy menus, desktop chrome, View Tools, loading panels and component galleries. Separate titles/subtitles/value columns, bound dynamic text, retain padding and readable tab labels, and keep text clear of controls, progress bars and borders.
- [x] Correct transparent-menu alpha handling, framebuffer restoration during cache allocation, and texture aspect preservation after the width cap; wide desktop headers retain visible lettering.
- **Evidence:** 12,001 layout states, 425 production-rendered states, native lifecycle regressions, the full frontend suite, and an actual browser-backed VR commit. Initial observation failures and human-headset limits remain recorded in the [audit](docs/audits/vr_menu_formatting_20261005.md).

## ISSUE-57 — Nick tour cannot reliably observe scissors and bond glow together (2026-10-05, OPEN)

**Goal audit 2026-12-05 — VISUAL TEST DIAGNOSIS / MISSING LOCAL CAPTURES.** Current
nick_pixels.py projects controller forward along -Z and still requires minimum coverage .66;
the registered Nick tour remains available. The cited vr-edit-wheel-20261005/nick directory
is absent here. Next: recover captures or execute the existing isolated tour on the proper
runtime, diagnose occlusion at every squeeze state, and retain evidence before changing
either observation or rendering. The corrected axis alone does not certify full
Nick/Undo/Redo or justify weaker pixel gates.

- **Status:** `[ ]` OPEN. Found during right-touchpad-wheel regression work; wheel selection succeeds before this failure.
- **Repro:** `uv run python -m tools.vr_workflows.nick_tour --validate --profile steady_fast`. The isolated one-helix fixture fails the existing stereo/mirror scissors-and-glow coverage requirement at open, half, or almost-closed squeeze.
- **Confirmed test defect fixed:** `nick_pixels.py` projected blades along controller +Y although the current renderer and quiver oracle use controller -Z. Its corrected projection has an independent unit check. `audit_observation.py` now uses the same forward-axis contract for clearance.
- **Remaining evidence:** `.development-artifacts/vr-edit-wheel-20261005/nick/` and the retained `nick-visible`, `nick-final`, `nick-face-on`, `nick-clear`, `nick-review-size`, `nick-beside`, and `nick-scaled` attempts. The corrected oracle passes the retained `nick-visible/open` frame, but that does not clear the whole workflow.
- **Failed observation approaches:** near-side target selection, face-on wrist, contact offsets within the unchanged selection radius, enlarged mirror, and ordinary grip zoom did not establish all squeeze states. Experimental pose/zoom adjustments were removed from the maintained probe. No production geometry or pixel thresholds were changed.
- **Follow-up:** diagnose blade/model/glow occlusion across squeeze states before changing rendering or accepting a new observation setup. The separate right-wheel document-history tour verifies Undo/Redo without depending on scissors visibility.

## ISSUE-58 — Ligate tour stretched-preview pixel coverage fails (2026-10-05, OPEN)

**Goal audit 2026-12-05 — VISUAL TEST DIAGNOSIS / MISSING LOCAL CAPTURES.** Current
ligation_pixels.py still requires minimum .7 coverage and the tour catalog retains the
ligate workflow. The cited local ligate evidence directory is absent. Next: recover or
recapture the stretched preview and inspect line projection/occlusion in both eyes before
touching the oracle. Historical execution stopped before commit; later commit/save/Undo are
unverified, not implicitly successful. No ligation geometry or controller behavior was
changed in this audit.

- **Status:** `[ ]` OPEN; discovered during right-wheel regression work after Ligate was selected successfully through thumb input.
- **Repro:** `uv run python -m tools.vr_workflows.ligation_tour --validate --profile steady_fast`. The isolated one-helix fixture acquires an end and rejects a same-polarity release, then fails at the stretched-preview pixel assertion before committing a bond.
- **Evidence:** `.development-artifacts/vr-edit-wheel-20261005/ligate/`. Coverage is 3/7 left-eye samples and 2/7 right-eye/mirror samples, below the unchanged 0.7 requirement. Captured state, images and input reaches are retained.
- **Scope / follow-up:** No Ligate geometry or preview renderer was changed by the wheel conversion. Diagnose projected-line occlusion and observation setup before assigning a production root cause or altering the oracle. This failure does not establish whether later commit/save/Undo steps pass; they were not reached.

## ISSUE-65 — Native cluster creation loses attachment ownership during history replay (2026-10-08, FIXED)

**Goal audit 2026-12-05 — CLOSED HISTORY OWNERSHIP SCOPE / REPLAY REVIEW.**
feature_history_clusters.py restores active creations from cluster_snapshot and handles
historical snapshot baselines. This matches parent/driver preservation rather than
permission to substitute snapshots for new construction. Retain the recorded
98-boundary/28428-position result as specimen-specific historical evidence; no 4NP file was
reopened or independently replayed here.

- **Status:** `[x]` FIXED during generator conversion to ordinary operations.
- **Repro / cause:** Seeking to an attachment's native Create cluster entry could omit its parent and duplex driver, because the entry only retained helix/domain membership. Snapshot substitution also omitted original groups when seeking before generation.
- **Fix:** Optional full cluster-creation snapshots preserve ownership; a small replay helper reconstructs active creations before pose replay. Native generator snapshots restore the full cluster baseline; legacy v1 histories retain compatibility.
- **Evidence:** `tests/test_feature_history_clusters.py`; all 98 history boundaries in the isolated `4NP_standard_operations.nadoc` review passed. Geometry equivalence remains 28,428 positions with maximum delta 0 nm.

## ISSUE-61 — Pending-review regression was not isolated from WSL platform rejection (2026-10-07, FIXED)

**Goal audit 2026-12-05 — CLOSED TEST PRECONDITION / REVIEW RECEIPT INSPECTED.** The exact
test stubs only _native_platform_reason. The retained review.json explicitly identifies the
infrastructure-only WSL precondition failure and binds the original report SHA-256. That
historical acknowledgement is not a current all-incidents-clear audit and is not molecular-
placement evidence. No incident was acknowledged, cleared or deleted during this task;
production platform checks remain unchanged.

- **Status:** `[x]` FIXED; discovered during readiness-feature FAST validation. The test-only platform isolation is verified and the infrastructure incident explicitly reviewed. Runtime platform policy, placement geometry, and review-gate behavior are unchanged.
- **Observed / cause:** `tests/test_native_placement_vr_failure.py::test_pending_review_prevents_relaunch_without_duplicate_incident` expects the structured `NATIVE_PLACEMENT_REVIEW_REQUIRED` response. On this WSL2 host, `launch_vr` calls `_require_local` first and receives the platform rejection as a plain-string HTTP 503. The test's `detail["code"]` assertion then raises `TypeError` at line 121, before the pending-review check is reached.
- **Incident handling:** The test's synthetic `NativePlacementError("Review me")` uses its temporary incident directory. Separately, `tools/native_placement_audit/pytest_plugin.py` intentionally retains the outer marked test failure in the durable directory captured at pytest configuration. Thus this report records a test/platform precondition failure; it contains no measured placement discrepancy. It is not evidence that the temporary incident store leaked.
- **Evidence:** [Preserved incident report](.native-placement-review/incidents/20261007T180833-b0aaf4e5ebcb/report.json), incident `20261007T180833-b0aaf4e5ebcb`; the failing host's `/proc/version` identifies `microsoft-standard-WSL2`. Original report, source traces, and focused logs remain retained.
- **Focused remediation (2026-10-07):** The single pending-review test now stubs only `_native_platform_reason`, retaining real locality checks and all runtime behavior. All 18 VR-failure assertions pass; that pre-acknowledgement process exited 1 for the preserved unresolved incident. All four supported/unsupported-platform cases pass separately. No molecular coordinates were evaluated by the original failing call; this fix makes no molecular-placement certification.
- **Review completed:** After inspecting the candidate review and source trace, Codex (OpenAI coding agent) explicitly acknowledged this incident at `2026-10-07T18:22:10Z`. The [recorded review](.native-placement-review/incidents/20261007T180833-b0aaf4e5ebcb/review.json) binds the original report SHA-256; the explicit audit check is clear and the journal has no pending incidents. A passing rerun did not clear the gate. See ISSUE-53 for separate broader-suite environment failures.

## ISSUE-63 — SNUPI PDB reader drops adjacent negative coordinates (2026-10-07, FIXED)

**Goal audit 2026-12-05 — CLOSED / SOURCE-CONFIRMED FIXED-WIDTH FALLBACK.**
backend/physics/snupi_reference.py retains normal parsing and falls back to header identity
plus eight-character XYZ columns starting at 30, 38 and 46. This matches adjacent-negative
fields without changing order/coordinates. Keep complete mapping and the independent 0.1 nm
residual gate; no external SNUPI output or scientific comparison was rerun.

- **Status:** `[x]` Fixed during the three-design Exp comparison.
- **Repro:** Official SNUPI platform output contains `11.250-155.885` in adjacent 8-character coordinate fields. Whitespace parsing silently returned 5,572 of 6,766 graph nodes.
- **Root cause:** The reader assumed separators between every coordinate even though SNUPI writes PDB-width xyz fields.
- **Fix:** Preserve the existing whitespace reader and fall back to xyz columns 30:54 plus the existing node identity prefix. No node-order, topology or coordinate changes.
- **Evidence:** `tests/test_snupi_reference.py::test_parse_snupi_pdb_adjacent_negative_coordinate_fields`; task artifacts under `.development-artifacts/exp_local_20261007/`. The comparison still requires complete mapping and a 0.1 nm geometric residual check.

## ISSUE-64 — Requested MgCl2 absorbed by Mg counterion count (2026-10-07, FIXED)

**Goal audit 2026-12-05 — CLOSED RECIPE CONVENTION / PHYSICAL INTERPRETATION.**
namd_solvate.ion_counts explicitly adds requested salt to neutralizing counterions and
documents historical max behavior, new audit convention and unchanged old packages. Its
docstring distinguishes nominal added-salt concentration from equilibrated free Mg
concentration. No ion counts, packages, coordinates or defaults were modified; retain the
original focused/native tutorial evidence without inferring a universal concentration.

- **Repro:** DNA -6982 e and a requested 84 MgCl2 units produced 3491 Mg / 0 Cl,
  because `ion_counts` selected max(counterions, salt). UI describes salt excluding counterions.
- **Fix:** Add salt to neutralising Mg; record the concentration convention in new
  charge audits and distinguish historical package notes. Existing packages are unchanged.
- **Evidence:** Official tutorial PSFs contain DNA -865 e / 516 Mg / 167 Cl;
  `.development-artifacts/mg_recipe_audit_20261007/tutorial_census.json`.
  Thirteen focused ion-recipe tests pass, including odd charges, zero Mg, bare ions,
  added NaCl, both salt/counterion regimes and historical/new protocol notes.
- **Regression:** `just test-smart` chose FAST: 9,978 passed, 90 skipped. FULL
  deferred without a test-dedicated session; retained log in the audit directory.

## ISSUE-62 — Fast relaxation PME cadence contradicts manifest (2026-10-07, OPEN)

**Goal audit 2026-12-05 — CONFIRMED SOURCE MISMATCH / SIMULATION INPUT REVIEW.** Current
md_protocols._common_header still emits fullElectFrequency 2 while protocol_fidelity reports
ours=1; the separate production builder uses 1. Thus production-path tests do not clear the
relaxation-header discrepancy. Next: pin actual generated relaxation configurations against
the reported manifest for each supported timestep, and obtain review of the intended cadence
before changing scientific inputs. Correct reporting and physical parameter selection are
distinct decisions. No active package, manifest, remote job or dynamics was changed.

- **Observed remotely:** job `8466ccc17eff` has 4 fs relaxation configs with
  `fullElectFrequency 2` (8 fs full electrostatics). Remote hashes match the local
  package. `protocol_fidelity` claims frequency 1 / 4 fs instead.
- **Location:** `md_protocols._common_header` writes literal frequency 2;
  `protocol_fidelity` reports 1. The separate production builder uses 1 at 4 fs.
- **Evidence:** `.development-artifacts/runpod_8466_audit_20261007/audit.json`,
  `remote_hashes.json`, and the submitted `24hb_0xT_04_300K_NPT_MGHH_only_p100.conf`.
- **Scope:** Read-only audit while the pod is minimizing; no dynamics yet, so this
  does not establish observed instability. No active job or production code changed.
- **Follow-up:** Derive cadence from timestep consistently, pin actual generated
  4 fs configs against manifest, and review active prepared inputs before dynamics.

## ISSUE-66 — Add Loops/Skips recomputation retains obsolete marks (2026-10-08, FIXED)

**Goal audit 2026-12-05 — RETAIN RECORDED ATOMIC FIX / REPLAY RECEIPT REVIEW.** The dossier
identifies the specific calculation-copy versus committed-source merge defect and names
test_tool_api_recomputes_atomically_and_supports_history plus stale/atomic-failure coverage.
This audit did not run the topology-mutating path or independently recheck its saved
histories. Review that exact regression and active-bundle-only clearing before any
reopening; retain reference/overhang/linker marks and revision refusal. No loops/skips were
authored.

- **Status:** `[x]` Fixed while extending realization to sweeps.
- **Repro:** Seed a routed bundle with a loop at a helix end, then run Add Loops/Skips. The recomputed pattern excludes that end, but the old mark survives.
- **Root cause:** Calculation cleared a local design copy; commit merged the new marks into the original, uncleared design.
- **Fix:** Clear the active bundle helices inside the commit before applying the new pattern. Reference, overhang and linker marks remain preserved. A revision guard rejects a calculation made stale by another edit.
- **Evidence:** `tests/test_sweep_loop_skips.py::test_tool_api_recomputes_atomically_and_supports_history` covers HC/SQ, forbidden sites, repeat application, undo/redo, feature revert and JSON persistence; stale-computation and atomic-failure tests cover transaction boundaries. Existing 75 loop/skip tests pass.

## ISSUE-67 — Build animations reuse current topology and wall-clock video timestamps (2026-10-08, FIXED)

**Goal audit 2026-12-05 — RETAIN BUILD-STATE FIX / EXPORT LIMITS.** encode_video.js
explicitly defines offline timing from the animation clock; the dossier separately records
adjacent-state/topology ownership and sweep-reveal follow-up. build-animation/validation-
status.json is absent from this checkout, so decoded frame-count and headed acceptance were
not independently re-inspected. This closure does not implement assembly joint/configuration
export (ISSUE-21), and the later ordinary callback defect (November 30 ISSUE-285) remains
open. No video or molecular build state was produced.

- **Status:** `[x]` Fixed under the user's construction-animation/export request.
- **Repro:** pin two keyframes several feature ticks apart. The old player blended
  only endpoints; earlier routing and deleted sites were rendered using current
  meshes. On Voltron, a future gold particle also remained visible at the initial
  state. MediaRecorder assigned export timing from render wall time.
- **Cause:** endpoint-only bake planning, current-topology mesh ownership,
  ordinary snapshot substitution omitting nanoparticle collections, and a live
  recording encoder used for offline frame stepping. Atom serials also cannot
  identify the same atom across different historical topologies.
- **Fix:** adjacent historical-state planning, external-snapshot DNA/arc/particle
  rendering, nanoparticle snapshot restoration, topology-aware atomistic frames,
  and WebCodecs/WebM encoding with explicit timestamps and frame backpressure.
  Export rejects FPS/timing combinations that cannot sample every build step.
- **Evidence:** `animation_build_sequence.spec.js` visits forward/reverse/held
  states on an isolated Voltron copy and decodes actual downloads. Pure/factory
  tests cover sequencing, snapshot restoration, missing states, encoding errors,
  and atom-identity changes. Evidence: `.development-artifacts/build-animation/`.
- **Final validation:** headed Voltron preview plus decoded Animations/Photo
  exports passed (132/22 frames, both 11s); 7,658 frontend tests passed (1 skipped),
  26 animation and 17 evaluation backend tests passed. FAST: 10,215 passed,
  90 skipped; three existing failures (mutable Benchy count, native VR IPC crash,
  disk forecast) remain. Benchy incident reviewed and acknowledged; native
  placement gate clear. Broad FULL deferred to `.nadoc-slow-pending`.
  Smoke: 23 passed; production build passed. Test artifacts were removed.
  Lint retains one unrelated unused import. Evidence and timing triage are in
  `.development-artifacts/build-animation/validation-status.json`.
- **Boundary:** State pins remain top-level feature-log ticks; routing children
  stay grouped. This does not implement assembly configuration/joint export
  (the separate open work in ISSUE-21).


ISSUE-67 sweep follow-up (2026-10-08): sweep additions now reveal along authored
path order, with reversed ordering for source-start continuations and symmetric
reverse playback. CG/atom sites scale locally; tube/surface triangles use cached
path ordering and draw ranges. Non-sweep transitions retain their existing behavior.
Surface pre-bake accepts the empty initial build state and retains nucleotide
identity for the reveal. Verified headed Full/Cylinders/Ball-and-Stick/Surface
views and decoded WebM; 7,664 frontend tests and 27 focused backend tests passed.
Evidence: `.development-artifacts/build-animation/sweep/` and `sweep-*.log`.
Sweep follow-up final gates: 23 smoke tests and production build passed. FAST:
10,216 passed / 90 skipped / three unchanged baseline failures. The two flagged
slow tests took 0.05s and 0.02s in isolated reruns (no real engine work); no budget
or classification changes. Native placement review gate clear. Test artifacts
removed. Decoded sweep video has exactly 76 frames / 9.5s at 8fps. Full validation
record: `.development-artifacts/build-animation/sweep-validation.json`.

## ISSUE-68 — UI polling falsely stops live headless simulations (2026-10-11, FIXED)

**Goal audit 2026-12-05 — SOFTWARE FIX RETAINED; cross-process validation scope. `docs/simulation_runtime.md` documents persistent-inode flock ownership, workspace-scoped registries and generation-scoped stop commands across seven local engines, with focused runtime/API regressions. This prevents a polling process from declaring another owner dead. No real simulation was started for this audit; future reports should identify workspace, execution generation and lease owner before orphan recovery.**

- **Repro:** start native CanDo from a separate process and poll its job through
  the UI API. The polling process's empty thread registry previously classified
  the live job as orphaned. The interrupted Benchy run exposed this defect.
- **User specification:** headless simulation operations must share the ordinary
  user lifecycle; private workspaces must not be necessary to keep a job alive.
- **Root cause:** process-local registries and child PIDs did not establish
  ownership across processes or across preparation, inter-stage and publication
  work; stale stop/recovery writes could also overwrite a new execution.
- **Fix:** `simulation_runtime.py` owns a persistent-inode kernel lease and
  generation-scoped control mailbox. All seven local native engines share it;
  start, stop and orphan writes are serialized. Workspace scope is context-local.
  Detached workers inherit ownership through a publication gate. Read-only
  legacy completed NAMD planning creates no runtime files.
- **Pinned by:** `test_simulation_runtime.py` and `test_simulation_runtime_api.py`
  cover separate processes, HTTP polling, stop/resume, actual owner death,
  workspace isolation, stale generations and detached launch/stop races. Native
  CanDo and SNUPI solver launch checks passed. Scope and limitations are in
  `docs/simulation_runtime.md`; evidence is under
  `.development-artifacts/headless-api-parity-20261010/`.

## ISSUE-69 — Native menu-spacing gate fails on existing Extrude layout (2026-10-11, OPEN)

**Goal audit 2026-12-05 — ACTIONABLE NATIVE UI / REPRODUCTION NEEDED.** Current
native/vr_viewer/tests/menu_spacing_test.cpp still checks content-rail alignment and
contains an Extrude-specific right-rail calculation. The historical
native-spacing-baseline.log is absent locally, so the old failure cannot be claimed current
from that log. Next: run this exact native target under the resource guard against current
headers; if it fails, inspect the offending row bounds and rendered layout before choosing
layout versus oracle correction. No test threshold, compiler parallelism or native source
was changed here.

- Repro: build/run `nadoc-vr-menu-spacing-test`; it throws `extrude: row does not align to content rails` before reaching Join.
- The identical failure occurs with untouched HEAD headers and test source at `d6e10e23aeb7149580575fa4699caf04296340c5`; retained proof: `.development-artifacts/vr-join-20261011/native-spacing-baseline.log`.
- Scope: existing Extrude layout versus the spacing oracle; root cause and intended rail alignment are not yet established. No Extrude behavior or spacing assertion was changed during Join development.
- [ ] Determine whether the layout or oracle is stale, then restore this broad native gate. Join-specific layout, footer and production GL checks pass independently.

## ISSUE-70 — Extra precursor Join connections prevent an otherwise valid brace (2026-10-11, OPEN)

**Goal audit 2026-12-05 — ACTIONABLE MATCHING / TOPOLOGY REALIZABILITY.** Current
cluster_join_free.py still passes routes=None for deferred precursors before join_precursors
realization, consistent with the reported separation between candidate matching and route
feasibility. Next: recover the exact two-/three-/four-pair evidence and constrain final
selection by realizability while preserving the no-native-nick rejection. The newer
End-to-side join is not proof for this free precursor workflow. Any topology ambiguity
requires clarification; no candidate placement or algorithm change here.

- Repro: `.development-artifacts/braced-corner-20261011/braced-rounded-corner-v3/baseline.nadoc`
  plus `join-request.json`: a rounded 90-degree 1x6 Sweep and separate flat 1x6 brace,
  both ends within the requested 3 nm reach. Native preview rejects atomically with
  `Saved joins form a cycle with no native backbone available for a scaffold nick.`
- Captured root cause: the precursor matcher selects four of seven candidates.
  The two desired end attachments are compatible. Two additional adjacent side
  attachments form a 14-nt cycle containing two original nucleotides and twelve
  connector nucleotides, with no surviving native bond available to nick.
  `maximum_connections(..., routes=None)` optimizes attachment/clearance only;
  `realize_join_constraints` subsequently rejects this selected set correctly.
- Evidence: `validation/cycle-diagnosis.json` records the exact directed cycle.
  Isolated unchanged realization accepts the desired two-pair subset and either
  of two three-pair alternatives. These diagnostic alternatives are not product
  changes. The public workflow succeeds at a narrower reach; Seamed routing
  preserves all Join bonds and produces one scaffold.
- [ ] Make precursor matching respect realizability before final selection;
  retain strict rejection of cycles without a permitted native nick. A braced
  corner primitive also needs explicit two-arm/two-end coverage validation.
- No routing, placement, polarity, phase constant, or validation rule was changed
  during this feasibility investigation. This does not establish that arbitrary
  braced corners are routable in either routing mode.

## ISSUE-71 — Flexible connector geometry changes on native import (2026-10-11, OPEN)

**Goal audit 2026-12-05 — LATER ORDERING SUPPORT / EXACT LEGACY RECHECK.** Current
part_flexible_choices.py captures/applies explicit reference-only ordering, and Join,
scaffold and flexible-mark recording/replay use it. This supersedes the assumption that all
paths rely only on set discovery; it does not automatically certify this historical
unrecorded fixture. Next: compare the exact native import in fresh processes with its saved
ordering, using the later ISSUE-290 Nov 29 implementation as context. Preserve valid
historical choices rather than inventing placement intent, and require demonstrated review
for a changed arc geometry.

- Repro: the braced-corner fixture at
  `.development-artifacts/braced-corner-20261011/final/routed-seamed.nadoc` passes
  topology and Join-preserving Seamed routing. Ordinary export/import via
  `tests.automation_harness.roundtrip_nadoc` changes `flexible_connections` and
  resolved connector nucleotide positions by 1.16348546 nm in the first process
  and up to 1.97979197 nm in a second process. Plain model
  JSON serialization preserves the original records and does not expose this.
- All original nucleotides, staple strands, forced bonds, rigid cluster poses,
  deformations and lattice frames remain unchanged. Both reciprocal brace-end
  attachments remain present and every exported strand remains a complete
  linear chain. The stricter geometry-preserving persistence audit fails.
  The detailed second probe moves eight connector nucleotides and zero
  nonconnector nucleotides.
- Evidence: `final/independent-validation-detailed.json` and the same-frame
  before/imported models under `final/import-drift/`. One observed connection
  swaps anchors A/B and reverses its bead order; its nucleotide identity and
  contour length are unchanged.
- Suspected mechanism: load/import recomputes the derived cache through
  `derive_flexible_connections`, which discovers marked components and anchors
  through sets. Anchor reversal changes the resolved arc in this fixture.
  Inspect deterministic ownership/ordering and reversal behavior before choosing
  a repair; do not treat arbitrary set order as molecular placement intent.
- [ ] Pin native import and cross-process ordering with a regression, review
  concrete before/after geometry, then restore geometry-preserving persistence.
  No molecular geometry formula, phase constant or topology rule was changed
  during this investigation.

## ISSUE-72 — VR range acknowledgement briefly restores old frame bounds (2026-10-12, FIXED)

**Goal audit 2026-12-05 — SOFTWARE FIX RECONFIRMED. Current trajectory configure calls `cancel(false)` before publishing the new range, suppressing the transient old-bounds notification. The trajectory and Join frontend suites passed together (35 tests, 1.26 s). Physical wheel acceptance remains historical, not a new headset check.**

- Repro: the slow/fast live range-wheel tour changes End 1225 → 515; the native
  drag trace is correct but the first acknowledged desktop snapshot says 1225.
- Cause: trajectory `configure()` called notifying `cancel()` before assigning
  new bounds, publishing the old range with the new event acknowledgement.
- [x] Suppress that intermediate cancellation notification inside configure and
  publish the completed range once; ordinary Cancel still publishes normally.
- Regression: `vr_simulation_trajectory.test.js` observes exactly one final-range
  notification. Original live failure is retained in
  `.development-artifacts/vr-range-wheels-20261012/initial/`.

## ISSUE-73 — Simulation snapshots close the right VR menu and representation changes discard results (2026-10-12, FIXED)

**Goal audit 2026-12-05 — FIX RETAINED; historical physical evidence unavailable locally. Native `simulation_panel_test.cpp` explicitly asserts that snapshot adoption leaves the right sidebar open; current trajectory tests passed in the 35-test focused run. The cited dual-menu/representation artifact directory is absent in this checkout. Keep the software closure narrow; retrieve that receipt or repeat the prescribed physical tour if headset/representation acceptance is needed.**

- User repro: load a trajectory and try to open the right controller menu beside
  the focused left simulation menu. Periodic snapshot adoption closes it again.
- Cause: `SimulationPanel::adopt` explicitly closed the adjacent sidebar; the
  representation lifecycle also cleared simulation overlays and assumed Full-only
  trajectory pages. Local page indices did not encode the sampled source frame.
- [x] Preserve both sidebars, enforce the simulation representation allowlist in
  native and desktop controls, retain physical positions/scalars, and map sampled
  page indices to exact source frames for atomistic reconstruction.
- [x] Materialize standalone/compact FEM and mrDNA views against the job snapshot
  when changing representation. Restore all representation choices on Off.
- Regression evidence: native panel tests, representation/trajectory/fallback
  tests, and the reusable dual-menu simulation tour with submitted stereo review.
  See `.development-artifacts/vr-simulation-representations-20261012/`.

## ISSUE-74 — Disabled transport controls intercept trajectory number-popup hits (2026-10-12, FIXED)

**Goal audit 2026-12-05 — FIX RETAINED; native regression present. `simulation_panel.hpp` places raised popup controls first because SidebarMenu chooses the first overlapping hit; its native test aims at all ten digit centers. The initial live failure directory is absent locally. Native ray tests were inspected, not executed in this audit; physical acceptance is not renewed.**

- Repro: open the source-frame popup in the focused VR trajectory menu and point
  at digit 2. Disabled frame/scrubber rows below the raised popup can win the hit.
- Root cause: SidebarMenu returns the first overlapping control; SimulationPanel
  listed the disabled background before the modal controls.
- [x] Order popup controls first, matching their visual foreground ownership.
- [x] Regression sends actual rays to all ten digit centers through SidebarMenu.
- Failed live evidence: `.development-artifacts/vr-trajectory-loop-20261012/initial/`.

## ISSUE-75 — Large exported Flex Stick renders at half headset cadence (2026-10-13, FIXED for the measured workload)

**Goal audit 2026-12-05 — WORKLOAD-SPECIFIC PERFORMANCE FIX RETAINED; physical review stays open. The recorded comparison supports the eight-instance grouping improvement for the named exported Stick workload, with two final left-eye IDs explicitly unknown. It does not resolve MV-44 worn-headset doubling or certify every workload. Next physical review must use the retained frame-identity procedure and preserve unknown samples; no renderer/geometry change or live capture was made here.**

The retained `24hb_0xT` P1 Alpine Aug 7 Flex Stick workload renders about 44.763
new images/s while the compositor presents about 89.526/s. Session/eye/frame/CRC
markers decode all 179 baseline presentations in both eyes: 90 distinct application
images and 89 repeated pairs. Independently tracked molecular features hold on
reused IDs and jump up to 12 pixels on advanced IDs. Applied hand/model translation
agrees within 7.1e-8 m. Rendering cadence explains these software jumps; the user's
monocular optical symptom remains separate physical validation debt MV-44.

Same-map Full/oxDNA and small 2HB Stick render at about 90 Hz. The first exported
Full trial was stationary because recorder preparation expired the two-second
scripted-input lease. Its replacement verifies 15 cm model movement and 179 unique
consecutive IDs in both eyes. The harness now requires fresh post-ACK grip, measured
model span, pose coherence, capture-window containment and successful cleanup.

Two eye passes dominate the original dense Stick GPU interval (about 5.4 ms each),
plus about 2.1 ms shadows. Exact body/cap batch merging was slower; precomputed
normal transforms did not improve cadence. Those attempts remain preserved.
An eligible opaque fragment specialization saves about 2.6 ms but remains at 45 Hz.
Grouping eight tiny instances while preserving batch/instance/triangle order brings
moving total GPU time to 5.64 ms and restores 90 Hz. On the same binary, disabling
grouping gives 11.17 ms and 45 Hz. Shadow time stays about 2.1 ms; eye passes fall
to about 1.3 ms each. This locates the demonstrated cost in the exported eye path.

The optimized final capture decodes 179 consecutive right-eye IDs and 177 left-eye
IDs, with two left-eye component-limit rejections retained as unknown. The disabled
control decodes both eyes completely and reproduces 89 repeated pairs. Original
molecular geometry, colors, draw order and instance data are preserved. Native GL
comparisons cover exact color/depth/object IDs and ordered vertex outputs.
Both optimizations are now defaults for eligible geometry, with explicit environment
`=0` rollback and safe legacy fallback. Final default-path validation passed fast
15 cm movement and all four unchanged human-motion presets for marked/unmarked
large Stick, same-map exported Full, and small 2HB exported Stick. All remain near
90 Hz. The physical double-image symptom remains open as MV-44.

Evidence: Archive `vr-output-capture-20261012/frame-identity-20261013/index.html`.
Reusable entry: Debug → VR Tours & Tests → Controls & layout → Origami tracking.
No scientific geometry/topology changes or global SteamVR configuration changes.

## ISSUE-76 — Normal VR launch reopened the original renderer and recorder (2026-10-13, FIXED for normal-launch integration)

**Goal audit 2026-12-05 — INTEGRATION FIX RETAINED; evidence retrieval/physical review. The cited normal-launch handoff JSON is absent locally, so the detailed launch/decoder results below remain historical evidence rather than a reproduced audit result. Historical PIDs are not current owner identities. Keep MV-44 and combined foreground workload qualification open; retrieve the pinned build/capture receipts before claiming optical resolution or broad-suite success.**

Normal API launch now selects the versioned optimized native build and final-output
recorder through owner-controlled Archive configuration. It provides an inspect
socket, pose journal, recording-only markers and executable provenance. Journal
failure prevents a complete-diagnostics claim; configured recorder failure is
explicit rather than silently using application-eye capture. Fresh status probes
retain the original launch readiness snapshot separately.

The real Tools action saved 179 final images with zero accounting drops; a second
recording on the final physical inspect viewer also saved 179. All-frame pixel
audits verified both clips and durable direct-I/O persistence. Final calibrated
decoding joins all 716 eye images to exact CRC/session/eye/frame records: 179 unique
consecutive IDs per eye per clip, matching both eyes, with zero repeats, gaps or
regressions. The wide ROI and first tight-ROI failures remain recorded. The fix
ignores already subminimum components before the unchanged 64-candidate cap;
other acceptance thresholds are unchanged. ROI calibration used menu frame 0 only;
178 later menu frames and all 179 physical-inspect frames were held out.
These stationary checks validate integration, not the user's torso bug.

Integration checkpoint proof: normal-managed viewer 378253/start 96081361, native SHA256
1e830a7fd2e8c273cec04aba917e64903ccc3b166a692659158314cac8c53b76;
original Stick/Flex placement restored within 2.4e-7 m, scientific export unchanged,
default grouped/opaque programs active, pass timing off. Physical inspect preserves
haptics, desktop pointer/click and touch scrolling; controllers were untracked at
the snapshot. The original NADOC browser tab then reattached to the same PID/session:
real visualization and view-tools sequence publications advanced, with exact
presentation/scientific content and geometry payload preserved; Help shows Exit VR
enabled. This verifies the poller beyond mere events-path presence. NADOC is now
foreground; the original desktop-3D-during-VR preference remains true, and the prior
capture does not certify the combined foreground workload. The one-shot restore
binding was removed, all four global VR config hashes match, and SteamVR was not restarted.

Validation: 101 focused backend tests, four readiness cases and five native v2
checks passed; 175 tracking/decoder checks plus 24 subtests passed. The initial broad FAST run retained 14 failures, 8 errors, 10,830
passes, 92 skips and 2,500 warnings. After three Unix-socket fixture failures were
resolved by shorter Archive paths, final FAST reports 10,832 passes, 11 failures,
8 errors, 92 skips and 2,500 warnings; five timing overruns remain. psfgen path and
CPD stereochemistry failures are documented. No broad-green, clean-worktree,
optical-equivalence or subjective-resolution claim.

Evidence: [integration handoff](.development-artifacts/vr-output-capture-20261012/normal-launch-integration-20261013/launch-handoff.json),
[recording review](.development-artifacts/vr-output-capture-20261012/normal-launch-integration-20261013/recording-validation/index.html),
[calibrated identity proof](.development-artifacts/vr-output-capture-20261012/normal-launch-integration-20261013/recording-validation/postfix-summary.json),
[final configuration/document verification](.development-artifacts/vr-output-capture-20261012/normal-launch-integration-20261013/final-config-document-verification.json),
[browser reattachment](.development-artifacts/vr-output-capture-20261012/normal-launch-integration-20261013/browser-reconnect/verification.json).
Worn-headset doubling remains MV-44.

Historical intake (retained):
The private optimized diagnostic viewer exited; ordinary browser launch still selected
the original executable and application-eye recorder. The user’s new torso clip
therefore was not a controlled post-fix recording. Integrate the tested native
renderer/tools into the main checkout and bind normal launch to a pinned Archive
build/layer, private inspect socket, recording-only image markers and pose journal.
Save executable provenance in every new recording; never claim full diagnostic
completion after journal failure. Keep active user design/Flex presentation and
existing VR editing/Join behavior. Validation evidence is in
`.development-artifacts/vr-output-capture-20261012/normal-launch-integration-20261013/`.
Worn-headset doubling remains MV-44.

## ISSUE-77 — Menus/hover coincide with renewed VR lag after the dense Stick fix (2026-10-13, OPEN)

**Goal audit 2026-12-05 — RUNTIME CAUSAL INVESTIGATION / EVIDENCE RECOVERY.** The cited
interaction-timing-findings.json is absent here. The retained ledger records correlation
with reused images, not a proven hover/haptic cause; historical process IDs and deployment
claims are not current live-state evidence. Next: recover the exact-ID capture or obtain
paired menus-open/closed and actual hover input using the existing telemetry on the intended
runtime. Preserve the proven launch/mirror path and user session; do not disable effects,
haptics or restart SteamVR speculatively. Keep separate from the no-hover temporal-splitting
recording in ISSUE-97.

The user reports that doubling is substantially reduced, but lag/frame drops
remain as menus enter view or the other controller aims, hovers or vibrates while
moving the model. Request 962531370889719 saves all 179 final presentations with
zero capture drops. Complete CRC/session/eye/frame decoding joins all 358 eye
images: 144 distinct submitted images and 35 two-presentation runs in each eye
(19.55% of presentations reuse the previous image), matching both eyes, with no
unknowns, forward gaps or regressions. A retrospective bounded ROI-follow trial
improves observation coverage; the original fixed-ROI result 313/358 with 22 proven
pairs per eye and 45 unknowns is preserved. Acceptance thresholds were unchanged.

The journal has 143 predicted-in-window application rows; its 144 distinct decoded
images use a different boundary and must not be conflated with that count. All 242
journal rows report head/hand tracking flags 15: no flagged tracking dropout is
shown, which does not exclude pose jitter. Both menus stay logically open, while
original images show changing visible coverage. The longest input/actions stage
is 1.61 ms; xrEndFrame reaches 20.88 ms with mixed 11/22 ms application intervals. This
locates a long host wait, not its GPU/menu/haptic cause. The old journal lacks
per-frame hover and haptic telemetry.

Exact-ID grouping gives median host/xrEndFrame durations of 22.242/20.259 ms
for reused-image frames, versus 11.104/2.347 ms for single-presentation frames.
This is a correlation with application-image reuse, not a causal haptic/menu test.

Native inspection found event-triggered synchronous xrApplyHapticFeedback calls,
not an unconditional vibration loop; vibration duration is not the API call's
blocking duration. Sidebar hover can invalidate cached textures before the
existing total GPU timer starts. Visible menu rendering includes backdrop copies
and frosted-glass sampling. These are candidates to measure, not established
causes, and no rendering or haptic behavior fix was applied.

The normal viewer now records bounded capture-only hover, actual haptic dispatch
results/durations, texture/cache counters, and per-eye menu/backdrop host spans.
The offline summarize-interactions reader retains unavailable old telemetry and
performs optional exact identity joins. Six native checks passed, including actual
GL hover/cache changes and OpenXR dispatch/result spies; 45 reader checks and 69
marker checks passed. A normal closed-menu recording 963838453284914 saved 179
frames and 288 journal rows with diagnostics enabled, zero clock errors/overflow
and zero UI clock calls, as expected. The initial incorrect expectation of positive
UI clocks is retained as a failed verification; no native change or recapture was
needed. This check does not exercise a physical hover or establish a performance fix.

Current deployment: physical-inspect viewer 545874, session 545874-963676394554697,
native SHA256 65bcd41e1de02d1d6271c19a1aa7d04683087358eb0dd78a17d4eb282cb8a4d3;
existing compositor 2783034. The actual browser reattached, scientific export is
unchanged, and placement normalization differs by at most 1.0547e-7. The reload
closed the menus and did not restore their old positions. Reopen/place them and
capture the reported physical menu/hover motion with the new telemetry; compare a
menus-closed condition. MV-44 remains improved but open. No optical-equivalence,
clean-worktree or broad-green claim is made.

Evidence: [native pathway audit](.development-artifacts/vr-output-capture-20261012/menu-hover-followup-20261013/native-audit.json),
[complete identity follow trial](.development-artifacts/vr-output-capture-20261012/menu-hover-followup-20261013/recording-analysis/identity-follow-summary.json),
[frozen native build](.development-artifacts/vr-output-capture-20261012/menu-hover-followup-20261013/native-freeze.json),
[interaction findings](.development-artifacts/vr-output-capture-20261012/menu-hover-followup-20261013/interaction-timing-findings.json),
[final deployment verification](.development-artifacts/vr-output-capture-20261012/menu-hover-followup-20261013/deployment/final-verification.json),
[browser attachment](.development-artifacts/vr-output-capture-20261012/menu-hover-followup-20261013/deployment/browser-connected.png).

## ISSUE-78 — VR Join remains checking after Cancel and reselection (2026-10-13, FIXED)

**Goal audit 2026-12-05 — SOFTWARE FIX RECONFIRMED. Current `vr_join.js` restores a valid cached result only for the same pose/document/revision and otherwise schedules checking; it no longer leaves unchanged reselection indefinitely checking without work. Join plus trajectory suites passed (35 tests, 1.26 s). Cancel/reselect/Apply/Undo headset behavior below remains historical physical evidence.**

The physical Join tour selected the donor again after Cancel, received valid
connection feedback, then could not Apply. A duplicate tool-preview event for
the unchanged pose made `loadTarget` publish checking; `queuePose` deduplicated
the already-validated transform and scheduled no replacement result.

The controller now republishes the cached valid result for that exact pose or
schedules validation when none exists. The event-order regression failed before
the fix and passes afterward. The physical steady-fast tour subsequently
completed Cancel, reselection, Apply, one routed scaffold and Undo. Evidence:
`.development-artifacts/vr-join-20261013/reselection-repro.log`,
`reselection-fixed.log`, and `physical-fixed/steady_fast/`.

## ISSUE-97 — Ball+Stick Flex temporal splitting at half application cadence (2026-10-15, IMPROVED, OPEN)

**Goal audit 2026-12-05 — IMPROVED SOFTWARE / PHYSICAL MOTION ACCEPTANCE.** The referenced
vr-temporal-fix-20261015/index.html is absent locally; the ledger explicitly withholds
closure pending torso-motion capture despite improved quiet timing. Next: recover the
reviewed build/evidence, verify current rendering provenance and compare actual
moving-landmark image reuse in both eyes on the physical headset. Do not treat mean 87 Hz as
proof against splitting or merge this with menu/hover correlation. No historical deployment
PID was treated as live.

User recording 140701076018774 contains 179 final stereo presentations but only
90 distinct submitted images. Actual molecular landmarks shift on a reused image
and return when the next application image arrives; four landmarks across both
eyes agree. Recorded grip transforms follow current controller poses, with no
flagged tracking dropout or hover/haptic event in that recording. The symptom is
temporal position splitting, not an established duplicate silhouette in one frame.

The restored 24HB Flex Ball+Stick view draws 22.95M triangles per eye. Plain exact
indexing reduced repeated vertex records but left the live workload near 13 ms
GPU / 45 application Hz. Exact groups of eight indexed sphere meshes reduced the
per-instance rendering cost while preserving all vertices, ordered triangles,
matrices, colors and normal/shadow arithmetic. Optional resource failures fall
back. Existing small-stick grouping is unchanged.

The normal deployed candidate now averages 87.343 application Hz (median gap
11.166 ms, maximum 22.447 ms). Three full 120-result GPU windows have medians
8.497/8.473/8.577 ms, zero query skips. Scientific export and geometry payloads are
unchanged; actual eye output and browser attachment were verified. Eight native
checks and 50 focused tour checks passed; `main.js` LOC delta is zero.

Occasional misses remain, and a fresh physical torso-motion capture is pending.
Do not close this issue or MV-44 on the quiet timing result alone. ISSUE-77's
menu/hover correlation is a separate unresolved comparison. Review and rollback
evidence: [.development-artifacts/vr-temporal-fix-20261015/index.html](.development-artifacts/vr-temporal-fix-20261015/index.html).

## ISSUE-79 — Selecting assembly parts writes animations and rebuilds large Full assemblies (2026-10-13, FIXED)

**Goal audit 2026-12-05 — BOUNDED FIX RETAINED; performance follow-up separated. The tracked Benchy audit records passive-selection, retained-mesh and recoloring improvements while expressly retaining expensive cold loads and broad-suite failures. This resolves the unintended writes/rebuild trigger for that measured workflow; ISSUE-80 remains the performance follow-up. No fresh browser performance numbers or broad-green claim are introduced.**

- Repro: open the seven-part native Benchy, select previously unanimated parts,
  and wait. A hidden animation panel seeds a default animation by PATCHing the
  entire part; invalidation starts a full geometry rebuild. Independent sidebar
  caches fetch the same sources repeatedly and the busy overlay obscures the view.
- Fix: passive selection is read-only; share versioned base-source reads; retain
  selection DOM and unaffected renderer meshes; reuse coordinates on representation
  changes; coalesce refreshes and cancel obsolete builds. Batch indexed sweep axis
  evaluation, preserve unrelated backend cache entries, and reuse compact payloads.
- Color changes repaint retained buffers instead of constructing temporary
  molecular geometry; forced part refreshes block stale authoring callbacks.
- Final Full Benchy run: selection 64–449 ms, recoloring 290 ms (previously
  10.39 s), no basic-action or idle rebuilds/busy overlays, 462,002 nucleotides
  retained, 32 rendered fps during idle. Cold load and explicit mesh builds
  remain expensive and are measured separately in the audit.
- Validation is recorded in `docs/audits/benchy_full_performance_20261013.md`.

## ISSUE-80 — Assembly cold loading and Full frame rates remain costly (2026-10-13, PARTIAL)

**Deeper follow-up 2026-12-05 — MIXED — GPU AND SERVER WORK REMAIN.** Deeper review confirms that client abort does not cancel already-running synchronous source geometry work. The retained measured Hinge500 workload submits about 1.517 billion triangles and reaches 2.36/1.85 Full FPS versus 59.21 Cylinders FPS (October 13 evidence, not a new benchmark). Closing this requires cancellable server preparation and a measured Full-representation rendering improvement while preserving its visual contract; request cleanup alone cannot close it. New history-warning inspection deduplicates/caches source versions to avoid adding per-repeat reads.

**Core-fix pass 2026-12-05 — MIXED.** Assembly GET reads and read-only POST geometry now participate in document cancellation; closed/replaced assemblies cannot leave client reads and progress alive. Cancellation regressions pass. Already-running backend work, representative cold-load timing and 500-instance Full FPS remain open. See `issues_fix_log.md` for validation.

**Goal audit 2026-12-05 — OPEN — PERFORMANCE / USER PRIORITIZATION. The retained assembly-loading audit still falls short of the sub-five-second and large-instance goals; the final measured 500-hinge Full rate is only about 1.9–2.4 fps. Preserve the unresolved selector/state evidence discrepancy and distinguish repeated-instance from unique-part cost. Next work is an isolated cold-load/render profile with new artifact names, then targeted optimization; do not close this based on ISSUE-79 selection improvements.**

- **Status:** `[~]` PARTIAL for measured cold-load/GPU limits. Implementation, final frontend, post-fix smoke, hardware measurements and cleanup are complete. This follows ISSUE-79's resolved selection/recoloring defects and does not reopen them. Sub-five-second cold loading and historical 2,000/5,000-instance targets remain unmet.
- **Baseline / scope:** this session's Benchy has seven distinct sources and 462,002 nucleotides; hinge500 is 500 copies of one source. The earlier hardware workflow measured 69.71 s opening and 22.60 s first Full, with different opening boundaries. Do not substitute repeated-instance performance for unique-source cost.
- **Implemented:** bounded native compact production, lossless NDGB/default-JSON cache interchange, versioned renderer readiness and base/display Design separation, hidden library/panel deferral, semantic backend readiness, exact hull-work reuse, prepared CG primitives and lazy indexes. Ordered optimistic CG saves preserve source versions, rollback and accepted API provenance; atomistic/surface confirmation remains. Inactive volumes/warnings, semantic panel/joint reuse and lazy connectors avoid repeated UI work. Autosave is quiet; manual Save retains progress.
- **Final Benchy measurement:** one document/browser/source-cold run, `release_benchy_766e00d2745c`: 34.203 s navigation→paint / **29.669 s import→paint**; first Full **33.0 ms**, Beads 93.8 ms, Cylinders 76.4 ms, restored Full 35.4 ms. All seven close, 462,002 nucleotides, 91,752,688 triangles/35 calls; steady Full **21.075/21.597 FPS**, Cylinders 59.460. Only startup geometry busy; no errors, Design PATCHes or context loss; hashes/cleanup pass.
- **Final hinge500 measurement:** `release_hinge500_4ea9e7c55fdd`: 10.481 s navigation→paint / **6.119 s import→paint**; first Full **485.2 ms**, Beads 1,058.8 ms, Cylinders 689 ms, restored Full 205.8 ms. Unchanged native camera/LOD, all 500 close, 1,517,472,000 triangles/five calls; Full **2.363/1.855 FPS**, Cylinders 59.210. No errors/busy/Design PATCH/context loss; hashes/cleanup pass. One readiness GET remains pending at close.
- **Measurement limitation:** timings start at the trusted option click, exclude menu navigation, and measure renderer submission/next rAF rather than compositor/input-to-photon. The release hinge first-Full screenshot shows Cylinders selectors despite recorded Full store/renderer state; cause not reproduced. The separate `controls_hinge500_a993d498ff87` run checks 500 controls after each Full/Beads/Cylinders/Full phase with zero mismatches and a Full screenshot; its 5.964 s import/233.8 ms Full is diagnostic, not a replacement for the primary run. No unproven cause or repair is claimed.
- **Remaining background cost:** the intermediate post-map/flatten-reuse profile measures cold hinge500 readiness at 39.604 s before final lifetime cleanup (flatten 6.507 s, standard readiness 5.812 s, fingerprint 0.326 s, roughly 27 s projection/canonical remainder). Bounded 20-copy legacy→new is 1.515→1.343 s with exact report/fingerprint equality. Server cancellation is absent; pending requests may continue competing with foreground work.
- **Correctness:** early representation switches wait by source version/membership/mode, retaining dirty and versionless authority; fresh inline/legacy snapshots restart conservatively. Source failures reject later poll/Show waiters until explicit rebuild start, with no automatic geometry retry. Accepted API provenance confirms equal optimistic snapshots through synchronous clones and excludes unmarked delayed snapshots. Independent reviews are clean; exact seven-source transport/hull parity passes.
- **Final validation:** frontend **8,075 passed, one skipped / 697 files / 314.18 s**; post-fix smoke **23 passed / 2.6 minutes**. Backend FAST **10,603 passed, 22 failed, 21 skipped, four collection errors / 191.09 s pytest / 203 s guard**; failure/error IDs exactly match baseline, zero individual timing violators, aggregate 90 s warning remains. FULL is deferred verbatim in the [audit](docs/audits/assembly_loading_performance_20261013.md). Focused batches overlap; final correctness scope has 122 unique cases and readiness scope 131. Ruff passes 23 changed backend/test files; native gate/diff clean, `main.js` net −2. Aggregate lint retains two pre-existing unused imports; memory lint retains four unchanged-file errors/60 warnings.
- **Final preservation:** `final-cleanup-verification.json` confirms identical 205 project-store paths, five document IDs and nine original source hashes, zero test-prefixed artifacts/bridge credentials, and all 109 frozen app/test hashes unchanged with no added/removed scope files. No acceptance work remains pending. Earlier runs remain checkpoints; PARTIAL is retained for the performance limits and unresolved screenshot observation.


## ISSUE-81 — Long pose histories pay missing-attribute lookup costs (2026-10-14, FIXED)

**Goal audit 2026-12-05 — BACKEND OPTIMIZATION RETAINED; historical benchmark verified. The tracked completion JSON contains 14 cases, all equivalent and none exceeding its stated regression gate. Current cluster history code discriminates `feature_type` before snapshot-only fields. The numbers are the retained October benchmark, not a new run or an app latency claim; no numerical or geometry benchmark was executed.**

- [x] Reproduced on pushed `bd9248cc`: the 1,000-pose evaluator cases take about 3.6 ms against a 0.64–0.68 ms frozen reference, failing the existing unchanged timing gate.
- Join/Pattern recovery scanned every pose using `getattr(entry, "op_kind", None)`. On Pydantic variants without that field, repeated fallback/exception handling dominated the work. Empty cluster-creation scans also copied an unchanged design.
- Added feature-type discrimination before snapshot-only access and returned the unchanged design when there are no cluster creations. No molecular algorithms, phase constants, history semantics, or timing thresholds changed.
- All 14 evaluator equivalence/timing gates now pass; 1,000-pose cases are about 0.30–0.32 ms. Join, pattern, creation-history and evaluator focused tests pass. Evidence: `docs/audits/feature_history_20261014/evaluation_benchmark_p2_completion.json` and the preserved failing baseline samples. No app/browser claim; backend-only optimization.


## ISSUE-82 — Producer parameter edits retain stale downstream routing (2026-10-14, PARTIAL)

**Deeper follow-up 2026-12-05 — WARNING MITIGATION FIXED.** User-requested warning symbols now identify parts with missing roots, unsupported root versions, unsupported commands or invalid command metadata. Hover/accessible text: “This part may load, but its history is not replayable and may result in errors.” The symbol appears beside the standalone loadout selector and beside assembly instances. Read-only support endpoints use the existing command-contract registry, never replay, certify, or migrate parts. Repeated assembly sources share versioned, document-scoped results. Three backend and two UI tests plus real part/assembly hover coverage pass; source hashes are unchanged. This completes the requested mitigation, not general legacy regeneration.

**Core-fix pass 2026-12-05 — FAILED.** Remaining unsupported/legacy-history scope was not resolved. Existing truthful producer/downstream regeneration passes all eight recipe-edit tests, including poisoned recovery data and concurrent publication. Missing authoring operations cannot be recovered by inventing history or trusting snapshots. A concrete refused recipe and its missing user-facing replay operation remain needed; compound/CPD coverage is not claimed. See `issues_fix_log.md` for validation.

**Goal audit 2026-12-05 — PARTIAL — HISTORY COVERAGE REVIEW. Current recipe evaluation documentation still publishes unsupported selection/command boundaries; the recorded producer regeneration fix is not blanket legacy-history support. Keep general unsupported/legacy regeneration and unverified compound/CPD branches open. Next action is to identify the exact refused recipe and capability boundary before implementing its user-facing replayable operation; do not repair it by trusting recovery snapshots. No molecular replay or CPD execution was performed in this audit.**

- The old snapshot editor rebuilt only the selected producer and carried later routing rows forward without executing their commands. A bundle length edit could retain a joint log entry while dropping its authored joint state.
- Fully covered recipes now regenerate from inputs, rebuild recovery data, and publish with an expected revision/source identity. Tests in `test_part_recipe_edit.py` cover downstream joints, poisoned payloads, cascade, undo/redo, invalid references, unlogged changes and concurrent edits.
- Unsupported/legacy histories retain recovery compatibility; their general regeneration remains open. This issue is therefore partial, not globally fixed.
- Broad regression caught newly stamped sweep parameters rejected by the strict request schema and versioned rows in rootless documents routed into native proof editing. Both compatibility boundaries were corrected. Native sweep edits also now persist normalized detachment parameters rather than only normalizing during execution.
- A final focused first-helix test exposed unlogged response-time default-cluster creation. The native helix builder now includes deterministic default placement before recording; the empty-root proof regression passes. This does not claim all response-time authoring bypasses are closed.


2026-10-15 — ISSUE-82 continuation: native contracts expanded to 83 kinds with explicit method/action restrictions. Independent deletion now resolves actual failed commands; producer edits reuse one independently proved prefix. Added empty-root lifecycle, generated-scope, hash-seed/thread-isolation and poisoned-payload regressions. Framed paste retained missing frames; refinement selection was made independent of live session state; older cluster membership setters no longer erase later extrusion membership during recovery. Compound branch generation and unbounded CPD conversion remain unverified, and existing history UI limits are published by capabilities. ISSUE-82 remains PARTIAL; no blanket legacy/agent-enforcement claim.

## ISSUE-83 — Interrupted prepared-model publication can leave a partial commit (2026-10-15, FIXED)

**Goal audit 2026-12-05 — TRANSACTION FIX RETAINED. Current `part_replacement_transaction.py` restores the exact source, complete undo/redo stacks, revision and request markers on `BaseException`, including the publication tail. The historical focused regression result remains the execution evidence; this audit inspected the implementation rather than rerunning model publication. No new user-data incident is established. Reopen on an exact rollback failure, not merely on later unrelated repair UI failures.**

- Audit found that `state.set_design` appended undo, cleared redo and replaced
  the design before publishing its revision, without rollback around that tail.
  An injected exception or cancellation after the swap reproduced the risk;
  this was not an observed user-data incident.
- The extracted replacement transaction preserves the exact source reference,
  full bounded undo/redo stacks, revision and request markers on `BaseException`.
  It retains the existing single undo snapshot and does not change callbacks,
  molecular builders or validation policy.
- Eight state transaction tests and fifteen repair job tests pass, including
  full-stack eviction, empty source, failed snapshot, stale admission, partial
  revision publication, cancellation, and retry of the same evaluated candidate.
  The first test run exposed a fixture teardown still using the injected hook;
  isolated owned-session cleanup corrected that fixture, without a product change.

## ISSUE-84 — Maximum-size saved repair proposals could fail their own roundtrip (2026-10-15, FIXED)

**Goal audit 2026-12-05 — SCHEMA FIX RETAINED. Current `RepairDraft` bounds raw input before construction and validates `model_dump(mode="json")` afterward, covering optional-default expansion in the persisted envelope without loosening limits. The recorded boundary regressions support this specific roundtrip fix; no fresh coating benchmark or performance qualification was run. Preserve draft correctness separately from evaluation latency.**

- The retained-draft coating benchmark found that a sparse proposal near its
  byte limit was accepted, but serialization added optional action defaults.
  Undo's dump/validate copy then rejected that larger canonical envelope. No
  user design was involved; prepared publication failed before changing state.
- Four boundary regressions cover node/byte limits for both repair action
  variants. Before the fix, three failed at save/reload and one passed.
  `RepairDraft` now validates its canonical serialized form as well as bounding
  raw input before construction. Limits and undo validation are unchanged.
- All 35 schema, 18 draft API and 16 persistence cases pass after the fix.
  The benchmark's aborted attempt is retained in
  `docs/audits/feature_history_20261014/coating_jobs_draft_boundary_failure_p4.json`;
  performance qualification is reported separately from this correctness fix.

## ISSUE-85 — Evaluated candidates could outlive their document session (2026-10-15, FIXED)

**Goal audit 2026-12-05 — SESSION-LIFETIME FIX RETAINED. Current state capture accepts/returns host session identity, and source/session matching and guarded publication check it. This closes the same-object/same-revision reopened-session ambiguity described here; historical session regressions remain the execution evidence. No claim of universal session/cache isolation is made. A new report should retain the original session identity and exact close/reopen phase.**

- Source identity and revision alone did not distinguish a dropped document
  session from a recreated session containing that same object/revision. This
  was an audit finding, not an observed user-data incident.
- Evaluation capture now retains a host-only session identity under the same
  lock. Supervision, polling, commit and already-committed handle reuse check
  that identity. Saved files, worker output and request fields cannot supply it.
  Guarded capture/publication refuses a closed session without recreating it.
- All 21 session regressions pass, including close/reopen before admission,
  during worker execution and during candidate decode; missing context; locked
  nonblocking probes; and idempotent commits within the original session.
  Existing verification and default three-value capture remain compatible.

## ISSUE-86 — Browser number serialization rejects unchanged repair expectations (2026-10-15, FIXED)

**Goal audit 2026-12-05 — SOFTWARE TRANSPORT FIX RECONFIRMED IN FOCUSED FRONTEND CHECKS. `part_repair_fields.js` carries `expected_old_json` unchanged, and field/commit/refresh suites passed together (38 tests, 2.17 s). Exact numeric encoding remains distinct from displayed-value equality; the broader browser-to-HTTP codec validation below is historical, not newly rerun. Invalid-parameter recognition remains a separate contract scope.**

- Input metadata can contain an exact authored float such as `12.0`, but browser
  `JSON.stringify` returns `12`. The repair planner deliberately distinguishes
  these JSON representations, so the unchanged field incorrectly reports
  `repair_conflict`. Python-only HTTP fixtures had preserved the decimal text.
- The real Node/browser action builder followed by HTTP draft submission
  reproduced both diameter and pose failures: **two failed in 2.71 seconds**,
  each with HTTP 409 at the selected field. This was a development audit finding,
  not an observed user-data incident.
- Input metadata now supplies bounded canonical `expected_old_json` text. The
  browser carries it unchanged; action parsing checks its displayed value,
  restores the exact old representation, and retains the encoding in the draft.
  Duplicate keys, nonfinite numbers, excess depth and aggregate envelope excess
  are rejected. Boolean/number equivalence is never permitted. Strict planning
  expectations, output identities, versions and final regeneration are unchanged.
- Regression coverage includes actual browser/HTTP roundtrips, portable reload,
  rebase, native repair evaluation and rejection without publication. All 43
  codec and eight actual transport cases pass, together with 229 related
  metadata/planning/draft/persistence/source/repair regressions (280 total).
  Invalid-parameter contract recognition remains separate work.

## ISSUE-87 — Repair Apply mistakes a commit receipt for a full design (2026-10-15, FIXED)

**Goal audit 2026-12-05 — SOFTWARE INTEGRATION FIX RECONFIRMED; APP ACCEPTANCE OPEN. Current commit tests verify metadata-only receipts, refresh of the original revision and read-only retry after refresh failure; refresh tests cover document/session checks. All three focused repair frontend suites passed (38 tests, 2.17 s). Preserve MV-45 visual/app acceptance debt and unknown-publication handling; this does not certify a fresh browser or headset workflow.**

- Integration audit found that the actual evaluation commit endpoint publishes
  one revision and returns only job/design/revision metadata. The new desktop
  repair controller passed that receipt into a response adapter requiring a
  complete Design. Its unit mocks returned a full model and concealed the gap.
- The visible consequence would be a successful server commit followed by an
  error and stale displayed geometry. A second Apply or cancellation must not
  be presented as though the model had never been published.
- The correction retains the committed receipt, privately fetches design and
  geometry from the original document, checks exact revision/design identity
  and the original job's session status, then synchronizes once. A failed read
  leaves an explicit refresh action; it does not recommit or cancel publication.
  This uses the compatibility host's existing revisioned mutation contract and
  is separate from future immutable strict storage and candidate previews.
- The first full frontend run also caught six failures in the new metadata
  summary adapter: two absent identities compared equal through optional
  chaining, then dereferenced a null prior summary. The fix must tolerate
  identity-less legacy response fixtures without changing those fixtures.
  Initial full result: 8,155 passed, one skipped, six failed in 308.92 seconds.
  Eight targeted commit/refresh regressions then failed before implementation
  (789 ms); final corrected validation is recorded below.

- Lost/failed commit transport now retains a separate original job identity and
  unknown-publication notice. Explicit status inspection can confirm publication;
  there is no automatic recommit or cancellation of a possibly published result.
- Root review also found the default-document sentinel mismatch: browser null
  differs from server `__default__`. Three of ten refresh tests failed before the
  exact mapping fix (779 ms); absent/null server identities are now rejected.
- Final focused desktop validation: 86 passed across 12 files (4.92 seconds).
  Full `just test-frontend`: **8,181 passed, one skipped, 708 files** in309.16
  seconds. App/smoke remains unrun because Archive is unavailable (MV-45); this
  is tested integration code, not a claim of visual/headset qualification.

## ISSUE-88 — Session cache aliases unsafe document identities (2026-10-15, FIXED)

**Goal audit 2026-12-05 — IDENTITY ADMISSION FIX RETAINED. Current `_doc_dir` calls the shared exact validator, which refuses unsafe characters, non-string/empty/oversize values and dot entries rather than sanitizing or truncating them. Autosave explicitly skips unsupported identities while allowing supported documents to flush. The historical 122-test result remains the regression evidence; cache restore qualification and typed immutable namespaces are separate. No existing cache was migrated, renamed or removed.**

- Static audit found that `_doc_dir` replaces non-filename characters and
  truncates document IDs to 80 characters. Distinct live identities therefore
  share a cache directory: `a/b`, `a?b` and `a_b`, or any IDs with the same first
  80 characters. Exact `.` and `..` instead address the cache root and its
  parent. This is a development finding, not observed user data loss.
- Regression dossier: `tests/test_session_cache_identity.py` checks refusal
  before state capture or file access, collision and dot-entry deletion against
  pytest-owned sentinel files, unchanged supported paths, and strict creation
  refusing unsafe identities before it creates a session. No workspace files,
  cache lifespan or background threads participate. Parent ran the baseline
  after checkpoint `7d02a5f2`: **29 failed, nine passed in 2.99 seconds**. The
  nine existing-safe-path cases passed; all unsafe-admission cases failed.
- Reviewed correction: require exact nonempty `[A-Za-z0-9_.-]` identities of at
  most 80 characters, excluding `.` and `..`; reject rather than sanitize or
  truncate. A shared pure validator will gate cache paths and new strict HTTP
  contexts. Unsafe autosave must report an explicit unsupported identity and
  allow other valid documents to flush. No existing cache files are renamed,
  migrated or deleted by this correction.
- Current UUID/default identities, browser `shared-arm`, and headless
  `__headless_build_*__`, `__headless_oxdna_*__` and `__headless_assembly_*__`
  all remain exact supported paths. Existing pruning tests do not depend on
  sanitizer behavior. Root cause: a lossy filename sanitizer was used as the
  persistence identity boundary while live sessions retain the original ID.
  Typed immutable-cache namespaces and restore qualification remain separate
  later work.
- The narrow correction passes 122 parent-run regressions: 50 identity, six
  cache pruning, 61 strict HTTP and five scalar revision cases. Cache
  writes now reject before capture, flushes report bounded unsupported-identity
  warnings and continue supported documents, and strict HTTP rejects unsafe
  resolved identities before reading the body. Added canonical-type/whitespace
  and no-body-acquisition cases; no tests were executed by the implementation
  agent. Existing restore and pruning policies are unchanged.

## ISSUE-89 — Inert generator annotations pass admission but fail strict native replay (2026-10-15, FIXED)

**Goal audit 2026-12-05 — EXECUTION FILTER FIX RETAINED. Current `part_proof_commands.py` removes only `_generator` from a private parameter dictionary after the scoped handoff. The regression dossier explicitly checks annotation preservation, both executors, forged authority and real scope validation. Historical fresh-worker results support the bounded fix; this audit did not run a new molecular proof. Annotation text must still never provide missing command authority.**

- The shared dependency resolver deliberately removes `_generator` annotation
  metadata, and scoped execution does the same. Ordinary `execute`/`execute_long`
  instead pass the annotation into strict native schemas. A valid annotated gold
  row is admitted but cannot regenerate; invalid-input repair exposed this older
  inconsistency. This is a development audit finding, not an observed data-loss
  incident. Metadata must not supply command parameters or output identities.
- The isolated regression dossier `tests/test_part_generator_annotations.py`
  uses valid gold create/patch rows with poisoned recovery, direct and spawned
  independent proof, both executor modes, scoped controls and forged/missing
  native identities/versions. It verifies that recorded annotations are retained
  verbatim and excluded before reference validation/building. Against reversible
  checkpoint `08af575e`, the root-run red target produced **five failed and 11
  passed in 3.68 seconds**, including failed proof in a real fresh worker. Scope
  and forged/missing-authority controls already passed.
- Reviewed correction: after the existing scoped handoff, remove only the inert
  `_generator` key from a private execution-parameter dictionary. Keep original
  recorded parameters, native schemas, `_generated_scope` validation, versions,
  output IDs and actual typed reference resolution unchanged. Do not normalize
  other unknown fields or infer missing inputs from metadata.
- That shared execution filter is now implemented. Unannotated commands avoid
  an extra parameter copy; annotated rows keep their original recorded JSON.
  Parent-run corrective and related regression validation passed 393 cases,
  including all 16 annotation regressions and the 48 invalid-gold repair cases.
  Fresh-worker proof, saved-draft evaluation, source restoration and generated
  scope guards remain covered; no molecular model or version changed.

## ISSUE-90 — Pending NP candidate deletion clears unrelated direct-binding metadata (2026-10-15, API FIXED; LATENCY UNQUALIFIED)

**Goal audit 2026-12-05 — API FIX RETAINED; LATENCY / APP REVIEW OPEN. Current compatibility deletion immediately removes an unapplied candidate without global binding synchronization, preserving unrelated direct-bound owners. Applied deletion remains a separate path. The historical native/compatibility tests and timings below are not new measurements, and do not establish legacy provenance. Next qualification is the exact pending-delete app workflow and latency target; applied connections and candidate movement remain separate scope.**

- The existing pending connection delete route called `_sync_np_applied_bindings`
  for the entire design after deleting one unapplied candidate. That helper
  reconstructed surface bindings solely from applied candidate versions, so an
  unrelated legacy direct-bound handle lost its `bound_overhang_id`.
- `tests/test_part_pending_np_connections.py` reproduces the defect with two
  native-created gold/thiol owners, an explicitly retained legacy direct binding
  on the other particle, and two pending candidates. Delete must remove only the
  chosen candidate and preserve the other owner's exact metadata. The parent
  recorded the tests-only red dossier: 31 failed, 18 passed in 3.29 seconds;
  unknown new contracts dominate, while this actual route failure is preexisting.
- The correction bypasses global synchronization for unapplied deletion in both
  the strict pending native builder and compatibility route. Applied workflows
  remain separate and retain existing behavior. This does not certify old direct
  bindings or reconstruct their missing historical inputs.
- Native pending create/rename/delete now retain all exact owner/reference inputs,
  output identity/time and the version discriminator. Lock-owned recording and
  rollback regressions are included. The parent's final target passed 66 cases
  in 4.20 seconds; editing regressions passed 95 in 3.58 seconds, including the
  separately checked seven identity-policy cases: 161 distinct green cases.
  Thirty-repeat measurement passed all ten cases and five native cold proofs.
  Latency remains unqualified: maximum native request/lock/lightweight request
  were 88.57/82.35/86.30 ms; larger native medians were about 24 ms versus 17 ms
  compatibility. The initial larger cold-capture refusal is retained. See
  `validation_pending_np_connections_p4.json`. No app check is claimed; applied
  connections and pending-candidate movement remain separate increments.

## ISSUE-91 — Missing physical-input evidence is indistinguishable from a match in job APIs (2026-10-15, API/SHARED UI FIXED; FULL RECEIPTS/APP OPEN)

**Goal audit 2026-12-05 — PARTIAL FIX / PHYSICAL RECEIPT COVERAGE REVIEW.** Current
physical_input_freshness.py deliberately reports unknown for matching legacy hashes; the 14
current jobs-panel freshness tests pass. This fixes false equivalence at the display
boundary, not complete provenance for every engine/source/restart. Next: inventory actual
receipt coverage and result selection per engine against physical_freshness_plan.md, then
verify those labels in app. Do not retroactively certify old jobs or infer physical
freshness from authoring replay.

- Legacy `out_of_date: false` includes equal, missing and incomparable hashes;
  the shared v4 projection also omits consumed cluster/nucleotide transforms and
  ordinary proteins. Equality cannot establish complete physical freshness.
- Additive `input_freshness` reports stale for a known partial-model difference,
  otherwise unknown with explicit reasons and nullable `model_match`. List/detail
  handlers reuse existing fingerprints once; no additional traversal, hashing,
  disk walk, job rewrite or scientific work. Existing booleans/guards stay compatible.
- The first 29-case target failed before implementation; all 29 now pass, plus
  18 oxDNA and 12 MD regressions. One old MD fixture failed independently with
  unchanged `7886cd42` route/fingerprint modules: its alleged pre-recipe file
  retained a native recipe root. Corrected the fixture and added the complementary
  no-unlogged-topology assertion; production restoration is unchanged.
- API and shared frontend unknown/stale labels are fixed in `764b413b` and
  `6abb5dde`. Frontend validation passed 39 focused cases and the full 8,192
  cases with one skipped. These are automated results, not an app-validation claim.
- Complete engine-specific input/solver/source/restart receipts and
  result-selection qualification remain open under the physical freshness plan;
  MV-46 app validation is also open. No historical simulation receives a current
  certificate.

## ISSUE-92 — Applied NP connection lifecycle leaves stale ownership and constraint metadata (2026-10-15, FOCUSED CORRECTION VALIDATED; APP OPEN)

**Goal audit 2026-12-05 — METADATA FIX PRESENT / LIFECYCLE ACCEPTANCE REVIEW.** Current
nanoparticle_connections.py clears inactive constraint root/radius; the ledger retains
explicit affected-handle ownership tests and later application contracts. The original
global-sync/constraint diagnosis must be assessed against those current paths rather than
reapplied blindly. Next: verify apply/unapply/conflict/delete and subsequent pending-handle
motion through the actual UI, including unrelated legacy owners and saved replay.
Assembly/collective-relaxation and molecular placement are separate scopes; no new placement
test or fix here.

- Static audit found that `_set_np_version_applied` clears applied/relaxed/
  residual/duplex state on unapply or conflict replacement, but retains
  `constraint_root_nm` and `constraint_radius_nm`. The strict pending contract
  correctly rejects that retained active state, so apply→unapply cannot return
  to native pending-handle motion without a lifecycle correction.
- The same helper calls `_sync_np_applied_bindings` over the whole design. Like
  ISSUE-90's earlier pending delete, this can clear unrelated legacy direct
  bindings absent from the candidate-version table. Applied deletion invokes
  this global synchronization again. Only explicitly affected handles may be
  synchronized; unrelated compatibility metadata must remain untouched.
- Relocation updates the driven strand/domain and auxiliary overhang carrier,
  but leaves the NP surface record's `helix_id` at its removed original helix.
  Refreshing that metadata alone would make `compatible_particle_handle`
  consider a bound handle free; it needs an explicit bound-owner exclusion.
  Native placement, register, inverse-pose and restoration formulas remain
  unchanged. Existing typed saved topology retains the original helix.
- `tests/test_np_applied_lifecycle_ownership.py` is the eight-case tests-first
  dossier: actual apply/unapply constraints, subsequent native motion, unrelated
  binding preservation through apply/unapply/delete, current carrier and saved
  roundtrip, explicit planner exclusion, and displaced-version cleanup. Root
  recorded **eight failed in 2.85 seconds**: two stale-constraint/motion cases,
  three unrelated-binding cases, and one each for carrier, planner and conflict
  cleanup. The existing
  native fixture supplies both owned handles and the ordinary target. No test
  or simulation was run by the implementation agent.
- The narrow correction passed all eight new cases plus related regressions:
  180 passed and one older HTTP-status assertion failed in 29.18 seconds. The
  failing pending-create path was identical to the earlier `a24b60b7` checkpoint;
  it already returns typed 422 invalid_selection with an exact auxiliary target
  reference. Updating that stale 400 assertion to the complete structured
  diagnostic passed in the following focused run (181 distinct green total).
  Only the
  selected handle and actually displaced applied/retained handles synchronize;
  untouched conjugations/records remain unchanged. Unique consistent live
  strand/domain/auxiliary ownership refreshes the surface carrier; ambiguous
  legacy ownership is left visible rather than guessed. Unapply/conflict reset
  clears the inactive constraint root/radius, deletion avoids a second global
  sync, and the generator explicitly excludes bound handles. No geometry
  formula, numerical pin, solver or replay schema changed.
- The parent authorized these local metadata corrections as part of P4 native
  applied lifecycle work. The new replay contract, explicit output IDs, exact
  conflict/restore selectors, bounded admission and cold proof still need their
  own reviewed tests before broader implementation. Assemblies and collective
  relaxation remain outside this checkpoint.

## ISSUE-93 — Private DNA comparison disposal can mutate shared renderer metadata (2026-10-15, FOCUSED FIX VALIDATED; APP OPEN)

**Goal audit 2026-12-05 — SOFTWARE FIX VERIFIED / APP RESOURCE ACCEPTANCE.** Current
transform_history_preview.js detaches clone userData before clearing shared, preserving the
native template marker. All 12 transform-preview and 14 deformation-preview cases pass now.
Next: verify repeated open/cancel/dispose in the live owned editor and bound resource
behavior before clearing the original app/resource acceptance gap. The old description of an
unshipped adapter is historical; production rollout status must follow the current editor,
not that intake wording.

- The unshipped private DNA adapter identifies alpha-enabled private geometry
  clones before disposal. Three's `BufferGeometry.copy` shares the `userData`
  object by reference, so clearing `shared` in place also changed the native
  template marker and allowed a later disposal to release that template.
- The first focused run caught a real shared-template disposal failure (alongside
  five obsolete source-text assertions after extraction of the native connection
  constructor): 193 passed and six failed in 3.79 seconds.
- The correction detaches metadata on the proven private alpha clone before
  clearing its private marker. Tests retain the normal scene's matrices, geometry
  identity and shared metadata through private construction/disposal. The five
  constructor-text checks were replaced by behavior checks of exact buffer
  sizes, all RGBA channels, transparency and native quadratic samples.
- Corrected focused run: 195 passed across 11 files in 3.97 seconds. Actual native
  Python packets also pass the Node renderer oracle (14 matrix-parity packets
  and two explicit refusals for metadata-only ligations). Full frontend subsequently passed 8,291 cases (one skipped) across 717 files in
  314.43 seconds. Live app/resource qualification remains separate; no geometry
  formula changed.

## ISSUE-94 — Cold strict DNA decode depends on prior Helix construction (2026-10-15, FOCUSED CORRECTION VALIDATED; MEASUREMENT OPEN)

**Goal audit 2026-12-05 — COLD-DECODE FIX PRESENT / MEASUREMENT REVIEW.** Current
part_immutable_revision.py explicitly calls Helix.model_rebuild at import. This addresses
the documented initialization dependency without changing model fields. Next: reconcile the
later production immutable-worker qualification with the exact mixed-DNA/large-source HTTP
measurement and cancellation cases originally deferred here; rerun only missing focused
cases. The old failed benchmark is retained evidence, not proof the fix still fails. No new
large-resource run in this audit.

- The first real strict-byte benchmark completed six gold publications and two
  independent proofs, but mixed DNA and the 50,000-residue source both refused
  before evaluation with `MockValSer` / `SchemaSerializer`. The source remained
  unchanged and the worker/session cleanup passed. Failed measurements remain
  in `benchmark_immutable_part_jobs_bytes_initial.json`.
- A minimal fresh process independently reproduced the failure: validating
  nested Helix data through Design builds the outer schema without completing
  Helix's own serializer, whose LoopSkip type is declared later. Exact
  `serialize_as_any=True` serialization then fails. Direct Helix construction
  in ordinary fixture setup had hidden this initialization dependency.
- Initialize the existing Helix schema once when the strict immutable boundary
  is imported. No schema/geometry field, molecular formula or pinned model file
  changes; exact serialized roundtrip and admission remain mandatory. Add an
  independent subprocess with nested loop/skip data and a real spawned native
  DNA worker regression. Focused validation passed 115 distinct cases after
  correcting one new assertion to compare the complete independent proof report.
  Controlled cancellation during owned decode also reaps within two seconds
  and releases both buffers. Corrected actual HTTP measurement remains pending.

## ISSUE-95 — Copying an oxDNA job drops its packaged sequence parameters (2026-10-15, FOCUSED FIX VALIDATED)

**Goal audit 2026-12-05 — PACKAGE COPY FIX RETAINED; SCIENTIFIC RECEIPTS SEPARATE. Current oxDNA Copy Job path includes `oxDNA2_average_sequence_parameters.txt` alongside packaged mobile-gold inputs. The recorded present/absent-file regressions establish byte propagation while preserving legacy absence. No solver was launched, and this does not certify source isolation, complete physical inputs or restart provenance; those require their own receipts.**

- Preparation freezes `oxDNA2_average_sequence_parameters.txt` in the job package;
  the runner selects that exact file when rendering stage inputs. Copy Job omitted
  it, so a copied job could fall back to the currently installed parameters.
  The copy therefore did not preserve all consumed physical inputs.
- The copy file set now includes the existing shared protocol filename. Existing
  bytes are copied exactly and independently; legacy absence is retained without
  inventing historical evidence. Fresh seeds, protocol overrides, topology, forces,
  lineage and queued state retain their established behavior.
- Tests first: the added present-file case failed with FileNotFoundError; the
  absent-file control passed (3.66 s). Both cases and 42 related physics/freshness
  tests then passed in a combined 4.95 s run; seven unrelated new pending-connection
  early-refusal cases intentionally remained red. No production simulation ran.
- This repairs package propagation only. It does not certify source isolation,
  complete physical receipts or per-attempt solver/restart provenance.

## ISSUE-96 — Three-anchor platform generator rejects its second fitted connection (2026-10-15, BASELINE REPRODUCED; OPEN)

**Goal audit 2026-12-05 — MOLECULAR GENERATED-ASSET REVIEW.** The tracked
np_application_generator_baseline.json is present and records the exact historical-helper
comparison failing with fitted-duplex intersection at the platform case. It explicitly used
current generator/native algorithms, not a full old binary. Next: localize the offending
atoms/owners and assess current generator behavior with compliant provenance before
proposing a reviewed correction. Do not dismiss it as extraction noise, weaken collision
checks or assume later NP metadata fixes solve the placement defect.

- The focused existing generator regression
  `test_multiple_connections_close_without_moving_centers[platform-HONEYCOMB-3]`
  fails at connection 2/3 for nanoparticle 1 with a fitted-duplex collision. The
  other 289 cases in that run pass, including all 50 initial native application
  contract cases. The two later admission regressions also pass after correction.
- Exact seven pre-extraction nanoparticle route helpers from `acad1d51`, executed
  in a private namespace with the same current generator/native algorithms,
  reproduce the same failure (18.64 s). Evidence:
  `docs/audits/feature_history_20261014/np_application_generator_baseline.json`.
  This isolates the helper extraction; it is not a whole historical binary run.
- Keep this as generated-asset coverage/placement debt. No collision threshold,
  molecular placement, optimizer, test expectation or numerical pin was changed.
  Diagnose the actual collision before any proposed scientific correction.

## ISSUE-97 — Sequence application truncates a shared overhang host (2026-10-15; FIXED 2026-10-28)

**Goal audit 2026-12-05 — BOUNDED FIX RETAINED; HISTORICAL OPEN CLAIM SUPERSEDED. Current `overhang_patch.py` distinguishes same-length assignment from host resizing using actual backing-domain length. FH-25 completion records the shared-host same-length correction and ordinary workflow qualification. The earlier general defect paragraph is historical for this case; arbitrary shared-host length changes remain outside this closure. No geometry or sequence operation was executed by this audit.**

- Two native 12-base overhangs can reuse the same 42-base helix, with reverse
  domains 41→30 and 11→0. The existing connection-version Apply path normalizes
  each sequence to its live domain length, then `_build_overhang_patch` resizes
  the entire host to that sequence length. After the first patch, its range is
  30–41; the other domain remains 11→0 and loses its canonical linker anchor.
- Reproduced from the pending-connection test's authentic bundle/extrusion
  recipe without changing generated coordinates. Both ssDNA and dsDNA legacy
  Apply controls fail with `NativePlacementError` before a new adapter exists.
- Initial registered finite-linker application requires a unique dedicated host
  and a backing domain spanning that host. Shared/partial hosts must refuse
  explicitly before sequence or topology work. Existing native kernels remain
  unchanged; correcting the general shared-host sequence operation is open.

October28 correction: same-length sequence assignment retains the host bounds and
backing domain addresses. Native shared/partial-host finite connection admission
now validates actual backing domains; cold replay and the ordinary shared-host
browser workflow pass. This fixes the connection normalization defect; it does
not authorize arbitrary shared-host length changes. See FH-25 acceptance.

## ISSUE-98 — Cold coating tests author numerical pins in the wrong process (2026-10-15, FOCUSED TEST FIX VALIDATED)

**Goal audit 2026-12-05 — TEST-ISOLATION FIX RETAINED; SCIENTIFIC RUNTIME POLICY UNCHANGED. The recorded failure concerns process-local numerical fingerprints after MDAnalysis imports, not an erroneous production refusal. Preserve worker-authored pins and the cold-worker integration test boundary; do not replace them with parent fingerprints or relax matching. The 258-case run below is historical evidence, not a fresh audit run. Reopen with the exact import order and parent/worker library inventories if it recurs; no numerical packing or cold scientific run was launched here.**

- The two lifecycle modes passed alone but failed after the API/MDAnalysis group
  with `runtime_mismatch`. A minimal inspection established that importing
  MDAnalysis adds a GNU OpenMP library to the parent fingerprint; NumPy/SciPy
  fingerprints otherwise remain identical. Limiting threads does not remove
  this loaded library. The fresh evaluation worker correctly refuses that pin.
- The cold lifecycle test now authors both packing/repacking and their pins in
  the actual isolated append worker, then performs independent cold replay with
  poisoned recovery. A parent runtime probe fails the test. Rigid move/remove
  and retained-input/identity assertions remain; no pin, source algorithm or
  production runtime policy was changed or weakened.
- The formerly failing ten-module order passed **258 tests** (95 existing
  warnings) in 29.43 s. Both lifecycle modes now perform five real workers and
  are classified as intentional slow `namd` integration tests (7.10/7.22 s).
- Primary-source context: threadpoolctl documents that its inventory describes
  libraries loaded into the current process and expands with additional imports:
  [runtime introspection](https://github.com/joblib/threadpoolctl#python-runtime-programmatic-introspection).

## ISSUE-99 — Ordinary grouping can omit its construction inputs (2026-10-15; RESOLVED 2026-10-27)

**Goal audit 2026-12-05 — QUALIFIED ORDINARY SCOPE; OLD APP-OPEN CONTINUATIONS SUPERSEDED. The tracked FH-18 October 27 qualification explicitly covers ordinary creation/name/style/membership, finite dissolution, component repair, app undo/reopen and cold proof. It also explicitly refuses posed/special-owned/dependent dissolution and preserves FH-27 broad-test debt. All three October 16 continuation status paragraphs below are historical checkpoints, not new blockers to the qualified scope. No new app or model replay occurred in this audit.**

Current cluster scope is qualified under FH-18: ordinary sidebar/context creation,
membership/name/style edits, finite dissolution and component repair are recorded;
placement, explicit dependency refusal, undo/reopen and cold replay pass in app.
Make Cluster v3 preserves posed/domain owners; unavailable recovery refuses without
mutation. Posed/dependent dissolution remains explicitly refused. The historical
APP OPEN and PartGroup rollout clauses below are superseded by the
[current handoff](docs/audits/feature_history_20261014/session_handoff.md) and
[qualification evidence](docs/audits/feature_history_20261014/group_placement_migration_plan.md#fh-18-lifecycle-qualification--october-27-2026).
MV-48 retains aggregate FH-27 integration/resource debt only.

- The cluster panel and selection menu omit `log`; the ordinary route and
  headless wrapper defaulted it to false. Group membership changed and was
  persisted without a `cluster_create` record, so subsequent moves could depend
  on a group that native history never created.
- New `backend/api/part_group_recording.py` shares the pure `cluster_create`
  builder and always publishes a versioned grouping entry. `log` remains an
  accepted, ignored compatibility argument: omitted, false and true all record
  exactly one group. No recipe root or missing historical construction is
  inferred for legacy documents.
- Source selection, allocation, building, validation and publication use one
  existing non-reentrant state lock. The helper calls the lock-owned replacement
  publisher rather than nesting `state.set_design`; failures and cancellation
  preserve source, undo/redo and revision. Grouping directly owns membership,
  so it adds neither topology reconciliation nor full history proof to the edit.
- Creation at a historical cursor now refuses with explicit HTTP 409
  `historical_cursor` before allocation/building. The user must return to latest;
  the old partial timeline truncation is not retained as an implicit branching
  policy. A grouping entry between two nicks preserves their chronological
  routing boundaries and independently replays.
- The first green focused run passed **101 cases, 108 warnings, 5.57 s**. After one
  additional routing-boundary regression, the group file passed **16 cases,
  16 warnings, 2.88 s**. These overlapping runs establish **102 unique checks**,
  not 117. Ten checks cover deformation lifecycle controls/characterizations;
  they do not mark ISSUE-100 fixed. Two obsolete unlogged-group tests were
  updated while retaining the missing-provenance negative control.
- **Not verified in app, broad suite or performance measurements.** MV-48 owns
  desktop validation. `frontend/src/main.js` delta **0**; no scientific formula,
  numerical pin, capture budget or private rollout gate changed. G1 remains open.

### ISSUE-99 continuation — ordinary group PATCH (2026-10-16, IMPLEMENTED; APP OPEN)

- Sidebar name/style and selection-menu membership omitted `commit`, so the old
  route silently changed authored state without a feature row. Explicit commits
  also read outside ownership and validated after publication. New red tests
  reproduced these paths, missing/ambiguous references and rollback failures.
- Ordinary authored fields now force one recorded transaction and undo. Pure
  pose previews retain their old lifecycle; direct pose confirm shares the owned
  publisher. Typed/bounded selectors and exact emitted-input admission precede
  publication. Membership dependencies include helices/owning strands and a
  conservative topology barrier; no full proof runs during ordinary edits.
- The client persists/broadcasts these operations and consumes embedded matching
  geometry for membership/mixed-pose edits. Pure style and gizmo pose commits
  remain lean. Legacy group inference is excluded from owned responses; it must
  not silently rewrite a just-recorded candidate.
- Existing tests that intentionally expected cosmetic edits outside history
  were replaced with undoable/replayable style checks. Saved v1/v2 builder
  semantics and numerical pins remain unchanged. See
  [checkpoint evidence](docs/audits/feature_history_20261014/validation_group_edit_recording.json).
- FH-18 remains open for logged deletion, placement-preserving regrouping and
  auxiliary group lifecycle. MV-48 remains open; no app/performance claim.

### ISSUE-99 continuation — recorded group dissolution (2026-10-16, ADMITTED SUBSET IMPLEMENTED; APP OPEN)

- The old DELETE filtered a live group without recording its inputs. Imported
  group omission looped through those deletes and ignored failures before Save;
  timeline creation/pattern/Join restoration could resurrect removed groups.
- `cluster-dissolve` v1 now records an atomic selected-ID batch under the shared
  group transaction. Single DELETE and batch POST share bounded typed incoming
  reference and native placement admission. One undo/revision, input-only replay,
  producer-edit/cascade and exact new-row recovery payload preservation are tested.
  The old unlogged-delete implementation and sequential import-removal loops were
  removed; their tests now assert recorded behavior and failure preservation.
- Only identity/zero-pivot nonempty groups and eligible empty identity groups
  are admitted. Posed, repivoted, child/duplex-owned or deformation/pose-overlapping
  groups refuse rather than move their members. This is an explicit supported
  subset, not completion of the original placement-preservation milestone.
- Recovery merges selected presence/order from already decoded snapshots and
  filters chronological removals after all existing restorers. Later explicit
  recreation clears a prior removal; histories without this new command retain
  their existing creation-restoration path and avoid new inventory limits.
  Rootless response normalization also respects authored removal histories; a
  later read cannot silently bootstrap their removed groups or refill membership.
- Moves, Join and pattern baselines now respect explicit recreation lifetimes;
  imported initial groups and original pattern poses survive backward seek.
  Missing/evicted dissolution bodies refuse timeline seek with typed 410 before
  publication; malformed/over-budget metadata refuse with 409. All dissolution
  PRE/POST bodies are required by this conservative reader, including end seek;
  native input regeneration remains independent. Ordinary histories retain
  their prior recovery behavior.
  A pattern that implicitly reuses a removed ID without explicit creation is
  refused rather than silently losing its new wrapper during recovery.
- Sidebar **Dissolve** preserves hidden state on refusal/stale responses. Import
  omission is one all-or-none request and stops Save on error/cancellation or a
  superseded result. See [evidence](docs/audits/feature_history_20261014/validation_group_dissolve.json).
  FH-18 remains open for posed/regrouped and auxiliary lifecycle; actual desktop,
  serialization/undo/geometry cost and interaction latency remain MV-48/FH-27.

### ISSUE-99 continuation — auxiliary grouping recording (2026-10-16, IMPLEMENTED; APP OPEN)

- Unassigned-component grouping previously authored incomplete unversioned rows
  and could publish over newer state. It now emits complete native v2 inputs,
  computes privately with reference/graph bounds, and publishes once after an
  exact source/session/revision/policy check. No-op keeps state and undo intact.
- Duplex pivot selection previously changed pose without a feature input. It
  now records the native absolute pose rebase as v1, preserving original recovery,
  physical and presentation data. Geometry work is preflighted and stays outside
  the state lock; unchanged native helpers remain the oracle.
- Frontend pivot failures and stale replies preserve pending moves and selection.
  Later rootless reads respect recognized authored group intent, so empty
  membership is not silently refilled. Unversioned legacy inference is unchanged.
- Removed duplicate unowned route publication/truncation code; shared preparation
  and the existing failure-atomic publisher own both paths. See
  [U5 evidence](docs/audits/feature_history_20261014/validation_group_auxiliary_recording.json).
  FH-18 remains open and has reached three checkpoints: task growth is explicitly
  flagged, with a finite [migration plan](docs/audits/feature_history_20261014/group_placement_migration_plan.md).
  Count remains 18/38, no changed exit/denominator. MV-48/FH-27 retain desktop and
  measured latency acceptance.

## ISSUE-100 — Bend/twist history preview replaces canonical state before Apply (2026-10-15, RESOLVED FOR ORDINARY SUPPORTED HISTORY)

**Goal audit 2026-12-05 — ORDINARY BEND/TWIST FIX QUALIFIED; OLD QUEUE SUPERSEDED. The tracked release-acceptance document explicitly reconciles October 26 status to acceptance complete with production gates on, superseding S53/S54 and old open C8 claims. Current editor-focused tests passed in the 58-test audit run. Preserve the separate FH-27 integration/broad-test scope and excluded history classes; neither the old bug-characterization green tests nor this unit run alone certify every history or app path.**

**October 26 reconciliation:** October 20 Bend/Twist C1–C9 acceptance and enabled isolated production paths supersede the open claims below. Exact Cancel and canonical-state isolation are qualified. FH-18/27/28 retain their distinct cluster/integration/lifecycle exits; excluded sealed rollout is not a prerequisite.

**Historical evidence (superseded status/queue):**

  **User sequencing (October 18):** Complete Bend, Twist, Sweep and Extrude, including outstanding desktop/latency acceptance, before other areas. FH-21/FH-22 implementation credit does not close that acceptance. S54 remains the sole next task; fixed exits and counts unchanged.

  **Bend-series current:** S53 qualifies independent, attached-start and sticky-detached Sweep history editing with later Extrude. Native fixture4 and source-contract40 passed, harness22 passed, focused frontend23 passed; final three-case browser matrix passed with clean consoles. Prefix source inventory, ligation draft controls, fixed-origin orientation, saved source/detach identity, exact Cancel, full native geometry, Apply and persistence are covered. Test synchronization corrections required no production change. S54 Sweep downstream-nick success/refusal desktop workflow is the sole unstarted successor. No milestone advanced. See [S53 evidence](docs/audits/feature_history_20261014/sweep_source_matrix_20261018.md). **21/38 complete, 17 remaining (8 core, 9 parked), delta +0/+0; U1–U60 (60 engineering checkpoints; FH-20 at 5 and FH-28 at 11, both growth flagged).** ISSUE-100/MV-48 remain open; production legacy paths, polymer/all-target controls, routing/Sweep chains, failure cases and full resource/broad acceptance remain. Historical sequencing below is superseded.

  **S04 current evidence:** [one guarded attempt](docs/audits/feature_history_20261014/deformation_history_browser_20261017.md), 2 launch failures because isolated XDG cache hides installed headless Chromium; zero lifecycle assertions. Root/process/port/fixture cleanup checked. S07 repairs this boundary only, unstarted. Issue/debt remain open; no gate or milestone changes. Earlier S03 no-browser claims are historical.

- Latest broad evidence: [full software run](docs/audits/feature_history_20261014/full_software_validation_20261017.md) completed with failures; no baseline or desktop clearance. S05 test isolation and [S06 native revalidation](docs/audits/feature_history_20261014/native_offline_revalidation_20261017.md) are delivered (30 targeted native passes); S04 launch is blocked; S07 browser-path repair is next, unstarted. This issue remains open.

  October 17 follow-up: [failure triage](docs/audits/feature_history_20261014/preexisting_failure_triage_20261017.md) fixes four unrelated assertions and classifies three timing offenders; 88 focused cases pass. Non-CPD geometry failures persist; S06 subsequently resolves the 30 native dependency entries in focused runs only. CPD experiments are now excluded from broader development tests by explicit user instruction; their evidence is not required here. This does not clear ISSUE-100/MV-48 or S02 broad debt; S04 subsequently failed at browser launch.


- **October 17 S03 current reconciliation:** isolated history harness source is
  delivered (4 app/recipe, 4 launcher, 3 frontend checks pass), but no browser ran.
  Actual history popup/private scene, persistence and one-Apply assertions await
  S04. The later user-requested portability correction removes Archive as a
  prerequisite here: OS-temp storage preflight passes; browser acceptance is still pending. See the [acceptance matrix](docs/audits/feature_history_20261014/bend_twist_release_acceptance.md#s03-isolated-history-harness-source-delivered-browser-blocked).
  Production registration from S02 remains disabled; legacy peel/delete/seek is
  still live, so ISSUE-100 remains OPEN. S02 incomplete FAST/deferred FULL,
  three timing violations and recorded failures remain in [compact evidence](docs/audits/feature_history_20261014/validation_deformation_registration.json).
  No baseline/regression clearance, paired enablement or obsolete preview retirement.
  Historical missing-implementation statements below describe earlier checkpoints.

- `tests/test_geometry_history_preview_lifecycle.py` mirrors the current desktop
  sequence on a tiny native part: delete the committed deformation with preview
  mode, add/update a temporary preview, then discard it before history Apply.
  The feature log still names the original operation, but the canonical design
  no longer contains it. Apply correctly refuses with HTTP 409
  `recipe_not_reproducible`, leaving that already-altered source in place.
- Cancel's timeline seek restores the committed overlay but adds an undo entry
  and clears redo. The added undo point contains the peeled, unreproducible
  state. These are reproduced integration defects, not desired semantics.
- All **10 bend/twist cases** pass as a mixture of bug characterization, direct
  native-edit/undo controls, failure atomicity and a guard against full proof on
  preview drag. Their green result does **not** certify preview correctness.
- Root cause: the legacy preview workflow uses canonical silent setters as its
  working state; the newer history editor correctly requires a reproducible
  source. Next implement a bounded, source-bound private preview whose Cancel
  only discards temporary state and whose Apply commits native inputs once.
  Preserve current geometry calculations and keep full replay off drag paths.
  See the [proposed G1 preview lifecycle](docs/audits/feature_history_20261014/remaining_standard_part_checkpoints.md).
- No preview implementation fix, app check or performance qualification is
  claimed in the grouping checkpoint. MV-48 retains desktop lifecycle debt.
- Subsequent G1 work implements the private bounded prefix/local evaluator with
  34 passing cases and 46 native controls. No live host lifecycle, render DTO or
  frontend integration is enabled, so this issue remains open. Follow the
  [continuation evidence](docs/audits/feature_history_20261014/validation_geometry_integrity_continuation.json).

- October 16 private continuation adds source/session/revision/policy-bound host
  leases, guarded Apply and a complete bounded native preview DTO. All 27 host
  and 27 DTO cases pass with related controls. There is still no public route
  or editor wiring, broader core-prefix/control parity or app/latency evidence;
  ISSUE-100 remains open.

## ISSUE-101 — Forced ligation can replace an intervening authored edit (2026-10-15, FOCUSED FIX VALIDATED; APP OPEN)

**Goal audit 2026-12-05 — TRANSACTION FIX PRESENT / APP ACCEPTANCE.** Current
record_forced_ligation acquires the state lock before source selection and loadout
admission. This supports the recorded lost-interleaved-edit fix. Next: reconcile or perform
the focused app interleaving/refusal/undo workflow against the existing continuation
evidence, keeping extension fallback and periodic seams intact. No new authoring or geometry
change; broad-suite and latency conclusions cannot be inferred from this source audit.

- The ordinary route selected strands and built `_ligate` output before taking
  the recording lock, then returned that prebuilt design while ignoring the
  recorder's current source. A deterministic intervening nick was discarded.
  Protected-loadout refusal also occurred after native building had already run.
- `part_routing_recording.record_forced_ligation` now owns selection, actual
  endpoint labels, affected-helix scope, extension fallback and one `_fl_id`
  allocation under the existing state lock. It invokes the shared pure ligation
  builder through lock-owned `record_minor`, with a session/source/revision
  guard. No nested lock, extra snapshot or replacement publisher is introduced;
  the recorder retains one snapshot, reconciliation and pending-ligation retry.
- Tests first: **3 failed / 11 passed, 14 warnings, 3.26 s**, exposing unlocked
  building, the lost interleaved nick and protected-loadout work. All **107
  forced-ligation-related cases, including the 14 new cases,** are now green. The
  combined 141-case run had 139 passes and two unrelated preview-fixture failures
  (86 warnings, 5.23 s); correcting those fixtures yielded two further passes.
  These are overlapping runs, not an additional 14 beyond the 107.
- Coverage preserves exact errors, extension full-response fallback, periodic
  seams, native authoring parity, one undo/revision, input-only replay with
  poisoned recovery, interleaved work, protected refusal and rollback of values,
  stacks and request markers. Rollback keeps the existing detached-snapshot
  semantics; it does not promise original source-object identity after failure.
- Scientific formulas and valid geometry are unchanged. Batch-nick suppression,
  resize terminal-reference admission and prebuilt auto-crossover publication
  remain separate follow-ups; this fix does not close G1. **No app, broad-suite
  or performance qualification**; MV-48 remains open and `main.js` delta is **0**.
  See [continuation evidence](docs/audits/feature_history_20261014/validation_geometry_integrity_continuation.json).

## ISSUE-102 — Live Fine Routing silently accepts invalid batch selections (2026-10-16, FOCUSED FIX VALIDATED; APP OPEN)

**Goal audit 2026-12-05 — STRICT BATCH FIX PRESENT / APP ACCEPTANCE.** Current nick and
strand-end resize routes share _record_checked_batch under the recording lock with
protected-loadout checks. The recorded invalid-selection/rollback correction remains
applicable. Next: verify actual Fine Routing batch errors, no partial mutation and one-step
undo in the UI; preserve tolerant legacy builder semantics only where explicitly intended. A
passed characterization of the old builder is not acceptance of the ordinary strict path.

- Batch nick reused the tolerant legacy builder, silently skipping missing,
  terminal, repeated or otherwise inapplicable targets. Resize did not apply the
  native history terminal-reference guard; a wrong helix or empty-domain target
  could become an apparently successful recorded operation. Nick response scope
  was also collected before acquiring the recording lock.
- `part_routing_recording` now uses the existing strict sequential nick builder
  and resize reference admission with one lock-owned `record_minor` transaction.
  Missing references return typed 404 diagnostics; inapplicable selections return
  typed 422 diagnostics with parameter paths. A failed later selection preserves
  design values, history/redo, revision and request markers. Valid native building,
  one snapshot/reconcile/retry, partial geometry and empty-batch behavior remain.
- Red: **10 failed / 19 passed, 29 warnings, 3.80 s**. Green: **174 passed,
  101 warnings, 7.09 s** across eight related files, including 31 adapter cases.
  Coverage includes poisoned-recovery replay, undo/redo, multi-helix splits,
  deterministic interleaving and absence of full-history proof in these edits.
- The old tolerant builder remains for legacy compatibility and its direct
  regression is named accordingly. No molecular formulas or source pins changed.
  **Not verified in app or broad/performance testing**; MV-48 remains open.
  `main.js` delta is zero. Auto-crossover and live preview integration remain
  separate work; these focused fixes do not close G1.

## ISSUE-103 — Automatic crossover publication can discard newer edits (2026-10-16, FOCUSED FIX VALIDATED; APP OPEN)

**Goal audit 2026-12-05 — TRANSACTION FIX PRESENT / LATENCY AND APP REVIEW.** Current
record_auto_crossover snapshots under lock, builds outside it and rechecks
document/session/revision/source/policy before recording, refusing stale output with 409.
The original overwrite mechanism is corrected in code. Next: validate the app
stale-source/refusal and protected-loadout paths, then measure the additional full-copy cost
at representative size if that acceptance remains missing. No need to move expensive native
calculation back under the lock or loosen source guards.

- The native fixed-point builder received the live mutable source before the
  recorder acquired its lock. Its prebuilt result could replace an intervening
  nick; protected-loadout checks ran after native work. A failing builder could
  also leave mutations through the live alias.
- The ordinary adapter now captures one detached full source under the state
  lock, builds outside it, and checks document/session identity, source object,
  revision and construction-policy generation before `record_feature`. Changed
  inputs return 409 without overwriting newer work. Strict/protected refusals
  precede capture and calculation. Native fixed-point logic, seed, statistics,
  labels, full response and one recording snapshot/reconcile/retry are preserved.
- Red: **4 failed / 6 passed, 10 warnings, 3.41 s**. Green related run:
  **117 passed / 1 skipped, 65 warnings, 10.43 s**, including 12 new cases;
  72 of those passes overlap the earlier nick/resize run. The retained skip is
  an existing native-router conditional, not a new disabled regression.
- The extra full source copy is a real additional cost; larger-design lock and
  request latency are not qualified. The expensive native calculation remains
  outside the state lock. No scientific algorithm or numerical pin changed.
  App testing remains MV-48; `main.js` delta is zero.

## ISSUE-104 — Typed error explanations appear as raw JSON (2026-10-16, AUTOMATED FIX VALIDATED; APP OPEN)

**Goal audit 2026-12-05 — SOFTWARE FIX VERIFIED / VISIBLE ERROR ACCEPTANCE.** All 22 current
error_detail.test.js cases pass. The adapter recognizes typed explanations while retaining
fallback behavior. Next: verify an actual typed refusal is readable in the running editor,
including the affected routing/history dialog, before clearing the exact app acceptance
requirement. No formatter change was needed; test success is not being presented as a new
browser check.

- `errorDetailToMessage` understood a direct `msg`, but new native reference
  diagnostics use `detail` and other refusals use `message`. The browser therefore
  displayed serialized codes/reference metadata instead of the explanation.
- Two direct string checks now prefer `msg`, then `detail`, then `message`.
  Existing strings, validation arrays, empty/non-string fields, circular values
  and unknown-object diagnostics keep their established behavior; there is no
  recursive reinterpretation or new truncation rule.
- Tests-first red: **6 failed / 16 passed, 1.65 s**. Full frontend passed
  **8,300 cases / 1 skipped across 717 files in 345.21 s**, including all 22
  error-detail cases; see the [checkpoint evidence](docs/audits/feature_history_20261014/validation_core_geometry_lifecycle.json).
  App error-display checks remain MV-48; `main.js` delta is zero.

## ISSUE-105 — Historical bend/twist group changes retain old affected helices (2026-10-16, BACKEND CORRECTED; DESKTOP OPEN)

**Goal audit 2026-12-05 — ROLLOUT STATUS STALE / RETARGET ACCEPTANCE RECONCILIATION.** The
October 26 status reconciliation in bend_twist_release_acceptance.md says production gates
are ON and ordinary Bend/Twist acceptance is complete, superseding the old gated-popup
statement. That broad status alone does not identify every historical group-retarget case.
Next: map recorded group/plane All/None, undo/reload and downstream replay evidence to this
exact issue; rerun gaps only. Do not re-enable an already-enabled gate or change native
deformation math.

- The ordinary popup offers group selection, but the historical commit sends
  the saved context's cluster IDs. Even with new IDs passed directly,
  `part_overlay_commands.edit_entry` retains `affected_helix_ids` from the
  original operation. Native deformation evaluation and membership filtering
  still use that list, so changing group metadata does not reliably retarget
  the operation. This is a selector/recording gap, not a molecular formula gap.
- Authored group changes now resolve through existing plane/scope selectors
  against the owned prefix and record explicit affected IDs. Unchanged group
  membership, including reordering, retains historical custom affected IDs.
  Saved v1 replay is unchanged. Missing, duplicate and empty-intersection groups
  refuse; native `[]` retains its unscoped meaning. Frozen strand/domain targets
  remain protected; only unscoped operations advertise `change_clusters=true`.
- Tests-first red: 11 failed/7 passed in 3.06 s. Eighteen retarget cases now pass
  inside the final 373-case run, including two disjoint moved groups, initial
  and final JSON roundtrip, preview/Apply/native-selector parity and cold replay.
  A prior green attempt exposed ISSUE-106's invalid source fixture; correcting
  that setup retained the real save/reload checks and recorded the defect.
- The gated popup submits current checked IDs and retains failed Apply. Actual
  desktop All/None, group/plane reversals, undo/redo and save/reopen remain MV-48;
  do not claim ordinary desktop closure until the integration gate is qualified.

## ISSUE-106 — Grouping every helix removes a retained lattice-frame owner (2026-10-16, PREVENTION + LIVE/SAVED REPAIR IMPLEMENTED; APP OPEN)

**Goal audit 2026-12-05 — VERSIONED PREVENTION PRESENT / LEGACY REPAIR REVIEW.** Current
part_overlay_commands retains an empty group when cluster_create version is at least 2,
preserving a referenced frame owner. The old v1 characterization intentionally demonstrates
invalid legacy behavior and cannot serve as a green acceptance test. Next: separately review
ordinary current grouping save/reopen, explicit legacy repair and broader posed/group
lifecycle coverage. Never rewrite v1 replay or certify invalid files just because
independent replay reproduces them.

- `part_overlay_commands.build("cluster_create", ...)` drops the default group
  when its final helices move into named groups. A retained
  `LatticeFrame.placement_cluster_id` still names that group, so the resulting
  model fails real JSON save/reload validation with **lattice frame placement
  cluster is missing**. Ordinary `create_group` uses this same builder. The
  failed retarget validation run exposed six save/reload failures; membership
  editing itself had passed. The source fixture was invalid before that edit.
- The dedicated [characterization](tests/test_group_frame_ownership_characterization.py)
  constructs a valid native bundle, groups all helices and demonstrates the
  dangling reference. It deliberately records invalid legacy behavior, not an
  acceptance criterion. Input-only reproduction previously returned `verified`
  because the same builder recreates the invalid output; this does not establish
  structural validity. The isolated characterization passes inside the final
  373-case run; its passing result reproduces the defect and does not fix it.
- Keep ISSUE-105's acceptance fixture valid using its named arm plus the real
  surviving default group, both moved through native inputs; retain initial
  and final full JSON roundtrips. Do not remove the save/reload check.
- New grouping uses `cluster_create` v2, retaining all existing identities and
  order even when membership becomes empty. Saved v1 remains exact and is now
  flagged as structurally invalid separately from successful reproduction.
  Final history-edit/repair candidates require bounded frame-reference closure;
  direct deletion cannot remove a referenced placement owner. No full model
  validation or structural inventory enters the isolated slider path.
- Generated joins select the stem by ID; namespaced grouping uses a deterministic
  v2-only identity seed. Ordinary empty/missing group selections no longer create
  bend/twist operations whose empty affected list means all helices. These are
  authoring guards, not changes to native deformation math or saved v1 replay.
- The schema extension uses an explicit exact-manifest compatibility policy for
  the three affected numerical families; no stored pins, numerical kernels,
  constants, data or geometry goldens are rewritten. Proof discloses transitions.
- The explicit `upgrade_cluster_creation` action now replaces only a recognized
  v1 typed row's version. Its complete original-definition digest survives saved
  proposals and explicit rebase. The repair panel offers the action separately
  from numerical upgrades; Evaluate rebuilds the full recipe in the existing
  worker, and Apply publishes one valid candidate with one undo. Native tests
  cover downstream move/bend/twist, save/reload/cold proof, stale revisions,
  cancellation and session changes. Source-free overlay discovery no longer
  serializes typed definitions under the state lock.
- Subsequent FH-19 delivery implements bounded saved-file recovery as a separate
  downloaded copy. FH-18 U4 adds broader typed incoming group-reference refusal
  and recorded admitted dissolution. Still open: actual desktop save/reopen,
  selection and latency, plus general posed/regrouped membership and auxiliary
  group lifecycle. Retention does not solve grouped-end continuation.
- Validation: **563 distinct backend passes**, including three fresh-process
  numerical compatibility cases. [Evidence](docs/audits/feature_history_20261014/validation_grouping_structure.json)
  retains red/integration failures and cleanup. MV-48 desktop/latency and broad
  regression debt remain open. That prevention checkpoint changed no frontend;
  the later repair checkpoint adds the explicit panel choice. No scientific
  golden or molecular algorithm was changed.
- Repair validation: **631 focused backend passes/14 warnings**, full frontend
  **8,464 passed/one skipped**, scoped Ruff/diff clean, `main.js` delta zero.
  [Repair evidence](docs/audits/feature_history_20261014/validation_grouping_repair.json)
  includes preserved red failures and cleanup. **NOT VERIFIED IN APP**; this
  does not clear invalid-file recovery, broad backend or interaction timing debt.

## ISSUE-107 — Standalone geometry responses lack a revision contract (2026-10-16, SOURCE-AUDITED; OPEN)

**Goal audit 2026-12-05 — ACTIONABLE RESPONSE-ORDERING CONTRACT.** The current code has
design revision tracking and embedded response guards, but the standalone geometry path
still needs its own demonstrated capture/adoption contract. Source inspection of
get_geometry and _applyGeometryResponse does not prove the required reversed GET ordering
case. Next: hold revision-A full/partial reads, adopt revision B, then release A and verify
current geometry plus complementary partial data. Do not substitute a global latest-request
counter that discards useful partial responses; this remains open pending exact
reproduction/coverage.

- `crud.get_geometry` captures a Design but its response has no document/revision
  identity; `client._applyGeometryResponse` applies completed GET results without
  a design-revision check. Two same-document reads can therefore finish out of
  order. Document-reset cancellation alone does not address that interleaving.
- Required reproduction before a general fix: hold GET A from revision A, apply
  revision B and GET B, then release A. Verify the newest Design and geometry
  stay paired. Include complementary partial reads and metadata-only revisions;
  a global newest-request token could incorrectly discard useful partial data.
- FH-18 membership/mixed authored-pose PATCH avoids this seam by embedding exact
  accepted candidate geometry in the revision-bearing design response. The
  client regression reverses those PATCH responses and retains the newest pair.
  This does not fix standalone GETs or the older-server fallback.
- General capture/response/merge qualification remains within the existing
  FH-27 milestone, not a new estimated update. No live app reproduction or
  general fix is claimed; MV-48 retains the interaction acceptance work.

## ISSUE-108 — Native crossover growth drops authored helix metadata (2026-10-16, REPRODUCED; OPEN)

**Goal audit 2026-12-05 — KNOWN METADATA LOSS / GUARDED REFUSAL.** Current
test_group_lineage_crossovers.py explicitly characterizes dropped metadata and guards
organized growth before builder invocation, including intermediate batch growth. That is
containment, not a native preservation fix. Next: retain every authored helix field through
growth and independently verify source/frame/save/replay behavior before removing refusal.
Any resulting molecular placement change requires the existing demonstrated authorization;
no builder or metadata rewrite in this audit.

- **Trigger:** single/batch crossover motion extends beyond a helix's stored
  range. Both native growth branches reconstruct `Helix` with a partial field
  list, omitting `lattice_frame_id`, `label`, `direction`, `native_source` and
  `native_residues`. In a two-junction batch, intermediate growth uses original
  opposite endpoints even when the final middle domain fits its stored range.
- **Evidence:** native controls in `tests/test_group_lineage_crossovers.py`
  reproduce ordinary metadata loss and the original-opposite-endpoint case.
  Corresponding new-organization tests refuse before builder invocation and
  preserve the source. Both HC/SQ in-bounds native parity remains covered.
- **Current containment:** private organizational replay refuses affected
  metadata-bearing helices when the source/final endpoint envelope could enter
  the native growth branch. It also refuses inverted/overlapping moved output.
  Existing native builders and legacy behavior are unchanged; this does not fix
  their omission or establish complete crossover consumer support.
- **Required exit:** preserve authored fields through native growth, verify
  complete native output/frame/source behavior and batch intermediate cases,
  then remove the qualified refusal. Keep molecular placement unchanged; any
  actual scientific change requires the existing A/B authorization gate.
  This belongs to existing core geometry/Fine Routing qualification, not a new
  counted overhaul milestone. Desktop acceptance remains open.

## ISSUE-109 — Repair capture rejects native deformation direction enums (2026-10-16, FIXED IN FOCUSED CHECKS)

**Goal audit 2026-12-05 — EXACT ENUM CAPTURE FIX RETAINED. Current `part_repair_capture.py` admits only the exact native `Direction` scalar and charges its encoded value; unrelated enums are not granted a stringify escape. The scoped capture fix is supported by historical backend evidence, not a fresh numerical replay. Its original disabled-rollout wording predates the later ordinary Bend/Twist qualification; consult that qualified scope rather than treating this entry as a blanket present-day app blocker.**

- **Trigger:** a recipe contains a resolved scoped deformation. Its typed
  `DeformationRange.direction` is the native `Direction` enum; cloning the
  definition for repair inspection or a saved proposal raised the generic
  "typed definitions and JSON inputs only" error. This also affected repairs
  of another row when the capture included that deformation definition.
- **Cause and fix:** `_Copier.clone` admitted exact strings and typed models but
  omitted their closed immutable direction scalar. It now admits only the exact
  native `Direction` type, charges its value against the existing byte budget,
  and preserves the enum. Arbitrary enums remain rejected; there is no generic
  stringify fallback, serialization under the source lock, or budget increase.
- **Evidence:** `tests/test_part_deformation_repair.py` includes the native enum
  control, an unrelated string-enum refusal, resolved named bend/twist recipes,
  and their repair lifecycle: 31 core cases and eight repair-job cases pass.
  Complete checkpoint evidence records 967 distinct focused backend passes
  and 8,601 frontend passes/one existing skip in
  `docs/audits/feature_history_20261014/validation_named_deformation_lifecycle.json`.
- **Scope:** this fixes capture of existing native definitions. Named target
  editing, historical display intervals and owned publication are the separate
  U11 integration around it. **NOT VERIFIED IN APP**; rollout gates remain
  disabled, MV-48/FH-27 remain open, and FH-18 checkpoint 9 does not change the
  overall **18/38** milestone count.


## ISSUE-110 — Move Apply discarded refused pending placement input (2026-10-16, FIXED IN SOFTWARE CHECKS)

**Goal audit 2026-12-05 — SOFTWARE ACKNOWLEDGEMENT FIX RECONFIRMED. Current placement commit regressions passed (8 cases within 58 total frontend checks, 2.03 s), covering accepted/refused inputs and request ownership. The older pending FH-23/disabled-gate statement must be read with later ordinary placement qualifications; do not infer all placement or VR acceptance from these unit checks. Remaining review is exact app/latency scope for any newly reported refusal, with accepted IDs and document generation retained.**

- **Trigger/source evidence:** the gizmo's sequential commit awaited
  `patchCluster` without checking its nullable response, counted the request as
  accepted, then cleared every pending transform. A failed request could therefore
  close the tool and lose the preview without a recorded edit. No live-app
  reproduction is claimed; the original source is preserved in the parent commit.
- **Correction:** extracted placement commit checks each acknowledgement and
  removes only the exact accepted local inputs. Legacy partial acceptance reports
  accepted IDs for geometry reconciliation and retains all unaccepted/newer inputs.
  Active organized parts use one bounded atomic existing-placement command with
  complete matching geometry; the tool avoids a second geometry transform.
  Failure keeps the current editor open. Document/reset/attempt guards retire
  obsolete replies and local tool state without restoring an old design.
- **Evidence:** actual gizmo factory, shared commit, tool lifecycle, API adoption
  and HTTP/native cold-replay/undo tests are recorded in
  `docs/audits/feature_history_20261014/validation_group_placement_ui.json`.
  The first attempted factory red run failed on an InvalidURL mock/import seam,
  not this behavior; it is explicitly not counted as a behavioral reproduction.
- **Remaining:** ordinary earlier placement editing is still guarded for active
  organization pending FH-23's isolated editor. New-group movement ownership,
  desktop/VR and latency acceptance remain open. No placement arithmetic changed;
  the public organization gate stays false. MV-48 still applies.


## ISSUE-111 — Queued visibility rollback and same-ID reload (2026-10-16, CORRECTED BEFORE U12 CHECKPOINT)

**Goal audit 2026-12-05 — VISIBILITY RACE FIX RECONFIRMED. Current visibility-controller suite includes serialized rollback and same-ID replacement with a held old-generation save; all 34 cases passed in the 58-test focused run. This is document/reset ownership behavior, not new molecular authoring. Retain aggregate FH-27 app/resource debt separately; no fresh visual latency claim is made.**

- Final review of the new organized visibility adapter found two cases:
  an earlier successful save advances the document revision before the latest
  queued save fails, invalidating a gesture-time rollback token; and old pending
  saves suppress hydration when a replacement uses the same design ID.
- Bind rollback to serialized dispatch while retaining the gesture's prior
  visibility/undo and local edit epoch. Count pending saves per document-reset
  generation, force replacement hydration, and ignore old completion bookkeeping.
  An empty named-group selection also avoids building a topology index.
- Focused regressions hold the requests and assert both visible bases and undo
  after success/failure/reset interleavings. U12 evidence records actual results.
  This was corrected during implementation, not a claimed released-app defect
  or a new milestone. Desktop/latency acceptance remains MV-48/FH-27.

## ISSUE-112 — Held deformation Prepare blocks reopening after reset (2026-10-16, FIXED IN SOFTWARE CHECKS)

**Goal audit 2026-12-05 — EDITOR OWNERSHIP FIX RECONFIRMED. Current history editor retires the opening generation after its first open state transitions to closed, and late completion cannot clear a replacement owner. The editor suite passed 16 cases within the 58-test focused run. The original no-rollout statement is a historical checkpoint; later ordinary deformation acceptance governs that scope. A new report should capture reset timing and the held transport, not assume cancellation was honored.**

- **Trigger:** reset the document while private Prepare is pending and its
  transport ignores cancellation. The controller retired the lease immediately,
  but the app owner kept its local `opening` flag until that request settled.
  Opening another tool was refused despite the replacement document being ready.
- **Cause/correction:** the render listener returned before observing closed
  controller state while `ready` was false. Track the current opening's first
  open emission, then retire its generation on a later closed emission. Ignore
  the controller's initial invalidation; late packets/finalizers cannot affect
  a replacement editor. Shared creation/history ownership uses the same fix.
- **Evidence:** the held-Prepare reset/reopen regression failed at the immediate
  `active() === false` assertion, then passed with a new tool opened before the
  old response arrived. The 20-case app/editor focused pass includes this case.
  Full checkpoint results are in
  `docs/audits/feature_history_20261014/validation_deformation_creation.json`.
  Other intermediate fixture failures are recorded separately, not counted as
  behavioral reproductions. No live-app reproduction or rollout is claimed.


## ISSUE-113 — Strand visibility queried by rebuilding every mask (2026-10-16, FIXED IN SOFTWARE CHECKS)

**Goal audit 2026-12-05 — QUERY-COST FIX RECONFIRMED. The current visibility suite explicitly checks repeated strand queries and unrelated store notifications against the cached effective mask; its 34 cases passed in this audit. The deterministic regression supports removal of repeated scans, while larger-part end-user latency remains unqualified. Next performance review should measure the requested workload rather than extrapolate from query counts.**

- With a hidden placement, each spreadsheet strand query iterated the complete
  geometry to rebuild a visibility mask already held by the controller.
- A deterministic iteration-counter regression observed 40 extra geometry scans
  during 40 queries; use the prepared effective mask instead. It also includes
  named-group hiding and existing explicit show exceptions.
- This removes repeated query work; larger-part latency remains unqualified.
  U14 evidence records the failing regression and final software checks.

## ISSUE-114 — Saved Join decorations ignore endpoint hiding (2026-10-16, FIXED IN SOFTWARE CHECKS)

**Goal audit 2026-12-05 — DISPLAY FIX RETAINED; PUBLICATION SCOPE SEPARATE. Current `cluster_join_tool.test.js` checks endpoint hiding immediately, retaining line/geometry/material identity and avoiding disposal. This audit inspected that regression but did not execute the Join suite in this batch. Keep native Join admission/publication and later Join qualifications separate from this display-only closure; a new report should distinguish hidden endpoints from placement visibility.**

- Native candidate selection used the effective endpoint visibility callback,
  but saved dashed bridges checked placement IDs only. Hiding their bases or
  named group could leave those lines visible.
- Saved lines now retain tiny endpoint/placement references; visibility changes
  toggle the existing line without rebuilding/disposal. Regressions assert line,
  geometry and material identity, placement masks and inert disposal.
- This is display behavior only. Native Join admission, port generation and
  calculations are unchanged; organized Join publication is still unqualified.

## ISSUE-115 — Save/export can race queued presentation writes (2026-10-16, FIXED IN SOFTWARE CHECKS)

**Goal audit 2026-12-05 — SAVE/EXPORT SOFTWARE FIX RECONFIRMED. Current file I/O drains presentation writes under a captured document incarnation and checks identity at asynchronous boundaries. File I/O, pattern and Sweep editor suites passed (76 tests, 2.39 s). Already-dispatched writes/closed files remain non-recallable as documented; this is not a new app acceptance run. The nested ISSUE-111 both-fail reopening is also audited: its null/throw acknowledged-checkpoint regressions passed in the preceding 34-case visibility suite; the original FH-18-open statement is superseded by later qualification.**

- Hide persists asynchronously; immediate Save/Save As/export previously read
  the server before that write completed. A reset during a held save could also
  assign an old path or download the replacement document.
- File I/O drains the current presentation queue, including newly appended
  writes, and binds the operation to the original document incarnation. Guard
  each asynchronous read/writer boundary and late path/status/mirror/download;
  remove the now-unused duplicate client export function.
- Failing held-write/reset regressions precede the fix. An already dispatched
  server write or committed file close cannot be recalled by these guards.
  U14 evidence and MV-48 retain software/app distinctions.

### ISSUE-111 reopened during U14 — both queued saves fail (reopen count: 1)

The prior cases covered either an earlier success or a later success. When both
requests failed, restoring the latest gesture's before-state retained the earlier
unsaved hide. Two null/throw regressions failed on the still-hidden bases. Keep
one acknowledged presentation/undo checkpoint per document generation; an eligible
latest refusal restores it. A later accepted complete save retains both user
gestures and their undo. Existing source/revision/reset guards remain intact.
This corrects the same queue defect before rollout; it reopens no completed
milestone because FH-18 remains open. App qualification remains MV-48/FH-27.


## ISSUE-116 — Empty new display field breaks prior strict recovery bytes (2026-10-16, CORRECTED BEFORE U14 CHECKPOINT)

**Goal audit 2026-12-05 — SERIALIZATION COMPATIBILITY FIX RETAINED. Current `hidden_part_group_ids` uses `exclude_if` only for an empty list, preserving nonempty masks and existing fields. The historical strict recovery/worker checks below establish the bounded byte-compatibility correction; they were not rerun here. No stored cache bytes or integrity policy were rewritten. Reopen with an exact old-record/new-serialization difference if compatibility fails.**

- During schema review, adding the default-empty group mask made serialized
  designs differ from otherwise valid prior strict records. Three tests failed
  at canonical-byte equality, stored preparation and real spawned recovery.
- Omit only this new empty field during serialization; retain all existing
  fields and nonempty group masks exactly. The strict preservation projector
  validates the new list is empty before retaining its original three-field
  digest. No normalization exception, cache rewrite or integrity weakening.
- Tests include ordinary snapshots, nonempty roundtrip and unknown/missing-field
  refusal controls. Exact original bytes/lease survive worker materialization.
  This was an unreleased intermediate regression; no completed milestone reopens.

## ISSUE-117 — Pattern refusal/reset and delayed geometry adoption (2026-10-16, FIXED IN SOFTWARE CHECKS)

**Goal audit 2026-12-05 — PATTERN RESPONSE FIX RECONFIRMED. The current pattern request and Sweep/editor/file suites passed together (76 tests, 2.39 s), including five pattern request cases. Keep exact-candidate embedded geometry and reset ownership distinct from the explicitly unchanged shared legacy fetch path. Historical app/latency statements require their later qualification evidence; this focused software result does not qualify all geometry-fetch callers.**

- Pattern panels previously closed after a null response and retained old previews
  during a same-ID reset while committing. Preserve refused drafts, retire reset
  previews and bind source/document/revision/feature identity before dispatch.
- Design-only responses delegated to a second unbound geometry fetch; a delayed
  fetch could overwrite geometry from a later edit. Count-preserving history
  edits could also return a partial response to the full-response dispatcher.
  Pattern creation and owned historical edit now embed current/straight geometry
  from the exact candidate. Publication and response formatting remain separate.
- The shared legacy geometry-fetch path outside patterns is not changed here.
  MV-48 retains desktop/latency acceptance; software evidence is in U15.

## ISSUE-118 — Copied Sweep consumes original operation identities (2026-10-16, CORRECTED IN ORGANIZED PATTERNS)

**Goal audit 2026-12-05 — ORGANIZED COPY FIX RETAINED. Current `part_pattern_organization.copy_deformation` remaps Sweep `preceding_op_ids` only when the identity is in `copied_operation_ids`; other predecessors remain unchanged. This matches the recorded linear/circular independent checks. Those coordinate checks remain historical, not a fresh numerical comparison. Legacy pattern behavior and visual acceptance are outside this bounded fix.**

- Pattern copies assign new deformation identities. Sweep's consumed-operation
  list must follow those identities so a copied earlier Bend/Twist is not applied
  again. The organized copier remaps only operations actually copied; historical
  selectors and the native numerical evaluator retain their existing meaning.
- Independent coordinate checks pass for linear and circular copies of a Sweep
  with a preceding Bend. This correction is confined to the new organized path;
  legacy pattern behavior is unchanged. MV-48 retains visual qualification.


## ISSUE-119 — Historical continuation keeps stale source receipts after input edits (2026-10-16, CORRECTED IN OWNED EXTRUSION EDITOR)

**Goal audit 2026-12-05 — INPUT RECEIPT FIX RETAINED. Current `part_extrusion_edit_inputs.py` recomputes continuation `_source_helix_ids` from `continuation_sources(prefix, ...)` after input normalization. The old receipt cannot stand in for newly selected prefix dependencies. Historical full-rebuild/worker evidence remains the execution basis; later Extrude workspace qualification in the handoff supersedes blanket old editor-not-qualified wording, without closing aggregate FH-27 debt.**

- Changing continuation cells or its source frame can select different prefix
  helices, while generic identity preservation retains `_source_helix_ids` from
  the old definition. That receipt must describe the edited input dependencies.
- The private extrusion evaluator refreshes only the selected continuation's
  receipt from the independently rebuilt pre-feature design, after preserving
  output identities. It rejects missing frame/helix selections with typed input
  paths. Untouched rows, native builders and output identity rules are unchanged.
- Source binding, full historical reconstruction, failed-edit atomicity and real
  worker transport are covered by the U16 checks. Desktop acceptance remains
  FH-27/MV-50; no additional milestone credit is assigned to this correction.

## ISSUE-120 — Native Sweep preview used legacy downstream rebasing (2026-10-16, CORRECTED IN GATED EDITOR)

**Goal audit 2026-12-05 — NATIVE PREVIEW SEMANTICS RETAINED; OLD GATE STATUS HISTORICAL. Current Sweep preview validates the selected source against its prefix, and current editor tests passed (8 cases in the 76-test run). The recorded typed downstream-nick refusal is distinct from legacy proportional recovery rebasing. Later ordinary Sweep acceptance supersedes the October 16 disabled-rollout checkpoint; preserve unsupported suffix/refusal boundaries and use the current handoff for qualified scope.**

- The legacy history preview proportionally rebases routing addresses and follows
  attachments using recovery snapshots. Native Apply rebuilds saved command
  inputs. Those two meanings must not share an authoritative preview claim.
- The owned editor rebuilds the historical prefix and selected Sweep privately,
  labels the feature stage, and checks the complete source/suffix only at Apply.
  A later nick retains its recorded address. Removing its helix now gives a typed
  reference issue and the failing feature ID, without changing the source/draft.
- The first backend pass exposed the missing single-nick reference check and
  lost feature attribution. Corrected checks pass; native geometry formulas and
  still-used legacy recovery behavior remain unchanged. Rollout stays disabled.

## ISSUE-121 — Preview Apply could exceed deadline during preservation (2026-10-16, CORRECTED)

**Goal audit 2026-12-05 — PUBLICATION DEADLINE FIX RETAINED. Current `part_deformation_preview_sessions.py` checks monotonic time again after preservation/dependency work and before issuing publication authority, alongside source/lease ownership. This matches the deterministic expiry regression recorded below. No fresh backend Apply or timing run was made; a new expiry report should identify whether time was spent before or after the final guarded publication boundary.**

- The legacy-source branch checked the deadline before preserving presentation
  and validating dependencies but could publish after that work exceeded it.
- Recheck the deadline, original source and lease immediately before publication,
  using lock-owned checks rather than reacquiring the non-reentrant state lock.
  Failure restores the ready lease and preserves source/undo. A deterministic
  post-preservation expiry regression covers the shared host.

## ISSUE-122 — Legacy picker callbacks and newer-view ownership during Sweep (2026-10-16, CORRECTED IN GATED EDITOR)

**Goal audit 2026-12-05 — PRIVATE EDITOR OWNERSHIP FIX RECONFIRMED IN SOFTWARE. Current Sweep editor tests exercise private prefix controls without canonical writes; its eight cases passed in this audit. Picker release must remain bound to the owning context, including reset/camera/tool transitions. The old gated-editor/MV-51 wording is a historical checkpoint, not proof the later ordinary Sweep rollout is still disabled; physical and broader app claims require their own acceptance evidence.**

- A hidden Extrude button/Enter handler could still call canonical authoring
  while the picker held Sweep's private prefix. Private context now refuses
  legacy extrusion/placement callbacks; releasing it restores ordinary behavior.
- Closing an old editor must not hide a newer camera/view's picker. Picker
  release and panel cleanup retain exact context ownership, including camera
  transitions. Held Prepare can be cancelled from Escape or another tool.
- These are isolation corrections within FH-22, not new milestones. Actual
  controls and ownership regressions are included in U17; desktop remains MV-51.

## ISSUE-123 — Native move history could discard requested inputs or retain stale reset targets (2026-10-16, CORRECTED IN NATIVE HISTORY API)

**Goal audit 2026-12-05 — NATIVE INPUT FIX RETAINED; CONTROL SCOPE SEPARATE. Current `part_geometry_inputs.py` explicitly preserves omission of derived reset receipts on retargeting; the recorded native-movement dossier covers strict inputs, refreshed prefix references and failure atomicity. This audit did not rerun native movement/replay. Keep new-group movement and complete controls/display acceptance separate; use exact role, selected row and failing feature when reopening this issue.**

- Placement edits ignored unknown fields and target changes; nucleotide edits
  accepted coerced booleans and empty batches. A reset target change kept the
  former nucleotide's target receipt. Generic output protection also incorrectly
  treated an extra-base movement's crossover reference as an output identity.
- The four ordinary movement roles now share strict selected-row inputs and
  prefix binding. Preserve actual output/proof identities; resolve references
  explicitly and refresh reset receipts from that prefix. Typed failures identify
  the selected or downstream failing feature and leave source/revision/undo intact.
- Initial red tests reproduced all of these API failures. Native placement math
  and pinned identity factory are unchanged. This is FH-23 implementation progress,
  not closure of the complete controls/display or new-group movement contract.

## ISSUE-124 — Sweep test generated random collection IDs under xdist (2026-10-16, CORRECTED)

**Goal audit 2026-12-05 — DETERMINISTIC TEST COLLECTION FIX CONFIRMED BY SOURCE. The protected Sweep parameter now uses a fixed UUID literal in `test_identity_and_saved_transport_cannot_be_edited`; runtime fixture UUIDs are not collection IDs. This removes the identified xdist node-ID divergence. No fresh multiworker sweep was run, and this closure does not clear missing CPD fixtures or broad-suite debt; CPD execution remains excluded.**

- The U17 protected-identity test generated its parameter UUID at import time.
  Separate pytest workers collected different node IDs, stopping the standard
  fast suite before execution. Use a fixed distinct UUID for this test case.
- The standard run also encountered the separately unavailable Archive-backed
  CPD fixture during collection. Fixing the test ID does not clear that environment
  failure or deferred FULL-suite debt; focused multiworker validation is separate.

## ISSUE-125 — Historical constrained movement omits linked owner writes (2026-10-16, RESOLVED FOR QUALIFIED CLUSTER/INDIVIDUAL SCOPE)

**Goal audit 2026-12-05 — QUALIFIED MULTI-OWNER FIX; OLD SINGLE-OWNER LIMIT SUPERSEDED. The current tracked checkpoint table marks FH-23 complete for cluster/individual movement with atomic complete-owner publication, constraints and downstream history. The October 16 U20 open clause is historical. Retain retired arbitrary named-group motion and explicit differential-end rigid-insert refusal; this is not general permission to infer linked poses or rewrite topology. No new physical control or cold replay run occurred.**

**October 26 reconciliation:** October 26 FH-23 acceptance covers atomic complete multi-owner publication and linked/joint constraints, cold replay and desktop behavior. The old single-owner limitation below is historical. Arbitrary named-group motion is retired; differential-end rigid-insert motion explicitly refuses.

**Historical evidence (superseded status/queue):**

- Code audit: `cluster_gizmo._paintLinks` queues solved absolute poses for linked
  owners, while `translate_rotate_tool`'s history branch edits and clears only
  `editCtx.clusterId`. Detach does not discard the other pending owner transforms.
  This is an audited mismatch; no application reproduction is claimed yet.
- The existing flexible-relax snapshot also records only the cluster ID list,
  not accepted poses or complete solver inputs, so it is not a replay substitute.
- The complete FH-23 contract retains all linked/joint/tether controls. Implement
  an explicit complete multi-owner input operation and atomic private ownership;
  preserve old single-row meaning and never infer coupled historical rows by
  proximity or adjacency. Do not call the ordinary single-owner host a fix.
- Required regression: selected + linked + fixed owners through actual control
  solve, failed Apply/cancel, downstream edits and cold proof. Archive-dependent
  app qualification remains FH-27. This issue is existing scope, not a new milestone.

U20 progress: the gated owned editor now records all emitted native poses in
`placement-poses`, with explicit old-row upgrade, frame/source guards and one
publication. Focused tests cover complete queued auxiliary writes and fixed-owner
refusal; native compound Apply/cold-replay/undo checks pass. Actual linked-control
solve matrices and qualified rollout remain open, so the still-used legacy path
and this issue are not declared resolved.

## ISSUE-126 — Connection-version DS application can retain duplicate bridge occupancy (2026-10-16, FIXED — COLLISION-FREE EXECUTION/PUBLICATION)

**Goal audit 2026-12-05 — COLLISION-FREE PUBLICATION FIX RETAINED; STALE FOLLOW-UP STATUS UPDATED. Current state admission refuses any remaining occupancy conflict, including equal/decreased counts from an invalid source, with `nucleotide_double_occupancy`. The current checkpoint table marks FH-25 complete and records the unequal Duplex/shared-host corrections, superseding the paragraph claiming FH-25 and ISSUE-143 remain open. This does not authorize polarity or geometry changes; future repair must remove all conflicts atomically.**

**October 26 correction:** The user requires a completely collision-free result,
including edits to already-invalid sources. Native connection construction and
shared recipe execution now reject duplicate occupancy with
`nucleotide_double_occupancy`; cold proof identifies the failing connection.
Ordinary publication no longer permits equal/decreasing conflict counts;
undo/redo reject conflicting snapshots before changing state or stacks. Complete
atomic repair remains allowed; partial repair is refused. Interval sweeps count
each conflicting slot once and preserve all claimant identities in diagnostics.
No molecular formula, strand polarity, sequence or geometry golden changed.
See the [connection closure](docs/audits/feature_history_20261014/ordinary_connection_completion_plan.md)
and [handoff](docs/audits/feature_history_20261014/session_handoff.md) for validation.
FH-25 and the independent ISSUE-143 remain open.

**Historical evidence (superseded status/queue):**

- The native mixed-end fixture with `root-to-root-dsdna-linker` produces two
  FORWARD bridge domains on the same virtual helix. This is existing output,
  already visible as duplicate-occupancy warnings in
  `benchmark_finite_connection_apply_route_warning_diagnostic.json` in the
  feature-history audit. U19's complete transform inventory detects it again.
- `overhang_ops._check_linker_compatibility` has a DS mixed-polarity check, but
  the legacy/finite connection-version application path does not call it. This
  audit does not authorize changing native strand polarity or existing outputs.
- Retain a native-output characterization and whole-display refusal regression.
  Qualify positive DS display using an existing compatible authored connection
  type, not edited strands or relaxed occupancy checks. Complete application
  admission/repair remains the original ordinary-connection milestone FH-25;
  no new milestone or completed credit is created.

## ISSUE-127 — Four regression expectations lagged grouping and dependency contracts (2026-10-16, CORRECTED TESTS)

**Goal audit 2026-12-05 — TEST EXPECTATION RECONCILIATION RETAINED; BROAD-SUITE DEBT SEPARATE. The historical correction tightened structured references and refusal atomicity rather than relaxing production behavior. Do not freeze new tests to the historical v2 pin: subsequent FH-18 qualified Make Cluster v3. The repair-job setup error remains only an unreproduced broad-run observation here; its eight-case isolated pass does not establish global isolation. Next action on recurrence is to retain the failing test order and owned-session teardown evidence.**

- Standard FAST exposed a v1 grouping pin after the v2 recorder change, two
  generic missing-owner expectations after typed reference resolution, and an
  authored Bend scope test still expecting silent removal of a missing group.
- Update those existing tests to exact v2/structured-reference/409 contracts.
  Keep no-partial-candidate and feature attribution checks; strengthen rejected
  scope checks to preserve source, revision and undo/redo contents and identities.
  A finalizer removes the test's synthetic redo branch even after assertion failure.
- Observed red cases pass in focused reruns. No production behavior is relaxed.
  The broad run also reported a repair-job setup error that did not reproduce in
  its eight-case file; retain it as unresolved broad-suite debt. Other recorded
  environment/scientific failures and deferred FULL validation remain separate.


## ISSUE-128 — Late Apply reply could obscure confirmed publication (2026-10-16, CORRECTED)

**Goal audit 2026-12-05 — PUBLICATION-AUTHORITY FIX RECONFIRMED. The current shared controller suite explicitly tests confirmed Cancel/publication authority surviving conflicting late Apply replies and transport failures. All 78 controller cases passed within 114 focused frontend tests (1.91 s). A malformed late reply remains reportable but cannot erase a confirmed receipt or authorize duplicate commit. No browser acceptance claim is added.**

- A Cancel reply could confirm publication while the original Apply remained in
  flight. A subsequent malformed Apply reply retained the receipt but set
  `publicationUnknown` again, obscuring an already confirmed save.
- Preserve confirmed authority while reporting the conflicting reply. The shared
  controller regression was observed failing and now passes; do not infer a
  second commit from transport failure. Transform receipts require their full
  exact origin/role; legacy small-receipt enrichment keeps its prior contract.

## ISSUE-129 — Private joint drag preview/final pose used incomplete callback state (2026-10-16, CORRECTED PRIVATELY)

**Goal audit 2026-12-05 — PRIVATE GESTURE FIX RETAINED; OLD ROLLOUT STATUS SUPERSEDED IN QUALIFIED SCOPE. Later FH-23 ordinary cluster/individual acceptance covers the linked/joint control path; October 16 paired-rollout-off wording is historical. Current private gesture tests retain captured historical targets and native drag behavior. This batch inspected those tests without executing their suite; complete native pose ownership and active-drag refusal remain required. Unsupported movement must still refuse rather than approximate the solver.**

- Actual offset-axis ring tests exposed an interim translation mismatch and a
  release-time callback that preceded the native final pending pose. An accepted
  preview response could also replace the native gesture's starting owner pose.
- The owned adapter composes the existing native live delta against its captured
  baseline and adopts the native finalized pending pose after pointerup. Preview
  redraws preserve that baseline until release. Active-drag Apply refuses;
  reset/dispose/lock/newer numeric motion invalidates queued completion.
- Independent world-point oracles and real native gesture-to-host tests retain
  native joint limits, exact complete linked poses, source isolation and cleanup.
  No molecular solver/math change. Paired rollout remains off; MV-52 app debt stays.

## ISSUE-130 — Terminal extension CRUD bypassed feature-history inputs (2026-10-16, CORRECTED PRIVATELY)

**Goal audit 2026-12-05 — RECORDED EXTENSION PATH RETAINED; SCOPE REVIEW. Current extension command/publication modules retain explicit upsert/delete kinds and versioned admission (v2 upsert, v1 delete); existing input-only provenance remains mandatory. Current endpoint/dialog checks passed in the 114-test run, but they do not certify legacy rootless histories, complete scientific geometry, or every replay prefix. Original rollout flags are dated checkpoint evidence; qualify the exact ordinary path from current acceptance rather than blanket-closing extension geometry work.**

- Ordinary terminal sequence/modification create/update/batch/delete changed the
  design without executable feature inputs. New closed top-level upsert/delete
  commands retain authored IDs, typed strand/extension failures and cold replay.
- All supplied batch items validate before valid repeated termini coalesce;
  omitted update fields and explicit clearing retain ordinary semantics. Delete
  keeps its synthetic-only response and skips topology reconciliation/retry.
- Historical upsert v1 retains global postprocessing and its dependency barrier.
  U25 adds extension-only v2 plus the owned organized transaction. Placement arrays,
  overlapping/opposite-domain owners, parent/driver frames and empty frame owners
  stay exact. V2 upserts/deletes order through the extension inventory; unrelated
  placement edits do not acquire a topology barrier. Gates remain false.
- Ordinary five-URL CRUD captures bounded source inputs, then publishes only
  extensions and one row through the existing permit/undo transaction. No-op edits
  return an explicit same-revision receipt. Native full upsert geometry belongs to
  that candidate; deletion keeps synthetic-only geometry. Shared 2D/3D controls
  preserve failed input. Desktop/performance remains MV-48/MV-52/FH-27.
- Legacy rootless documents are not automatically certified. New commands add no
  public strict-policy bypass; repair UI/catalog completion remains FH-26/FH-29.

## ISSUE-131 — Private movement display rejected junctions owned by flexible arcs (2026-10-16, CORRECTED PRIVATELY)

**Goal audit 2026-12-05 — FLEXIBLE-JUNCTION DISPLAY FIX RETAINED. Current transform-preview regressions require actual native flexible-path coverage and reject unrelated flexible endpoints or a companion that failed to render. This supports the bounded completeness correction without weakening topology checks. Those renderer tests were inspected, not executed in this batch. Later FH-23 qualification supplies ordinary scope; a new failure needs the omitted bond/path keys and actual companion result.**

- Actual empty-root three-arm flexible/joint histories exposed a completeness
  check that counted only rigid cones/connectors. Native flexible arcs own the
  internal forced-ligation bonds, so valid packets were refused before rendering.
- The private adapter accounts for actual consecutive flexible-path keys and
  reuses the ordinary display's suppression of duplicate anchor-to-anchor chords.
  Do not weaken junction completeness, alter authored topology or replace native
  flexible coordinates. Real source→renderer→gesture→Apply proof is the exit.

## ISSUE-132 — Reaped verification workers could release admission before buffer cleanup (2026-10-16, CORRECTED)

**Goal audit 2026-12-05 — RESOURCE-OWNERSHIP FIX CONFIRMED BY SOURCE. Current `part_verification_jobs._dispose` keeps retrying `worker.close()`, reports stopping and retains admission until child/buffer cleanup succeeds. There is no three-attempt release. Historical shared-memory regression results remain the execution evidence; no worker or new allocation was launched here. Persistent cleanup failure is an explicit operational blocker requiring its close/unlink error, not permission to admit more work.**

- The shared supervisor treated three cleanup failures after process death as
  sufficient to release its single worker slot. Process death does not prove
  that shared-memory mappings have closed or named buffers have been unlinked.
  Repeated failures could therefore admit further allocations while leaking old
  transport. This matters before reusing the supervisor for numerical previews.
- Keep the job visibly stopping and retain admission until `close()` succeeds,
  with the existing polling interval. Remove the obsolete three-retry constant;
  the file-recovery supervisor already follows this stronger ownership rule.
- A failing regression reproduced the premature release. Coverage includes five
  repeated close failures, real shared-memory unlink retries, live-child cleanup,
  cancellation and source changes. A persistent OS cleanup failure deliberately
  leaves admission occupied; the service must not pretend that resources are free.


## ISSUE-133 — Numerical preview phase transitions could lose results or authorize a duplicate retry (2026-10-16, CORRECTED PRIVATELY)

**Goal audit 2026-12-05 — FRONTEND UNCERTAINTY FIX RECONFIRMED; BACKEND RACES RETAIN HISTORICAL EVIDENCE. Current shared controller tests cover unavailable/404 status without losing publication uncertainty and charge local validation against the response lease; all 78 controller cases passed. Backend sequence/admission/timer corrections below were not re-executed by this audit. Keep numerical readiness, scalar receipts and authoritative publication separate; no timer/status transport failure alone permits a duplicate retry or renews the lease.**

- Integration review reproduced four backend races: a stale Apply bound a newer
  sequence, a busy claim erased a completed packet, receipt-timer failure removed
  an already published result, and a failed ready timer retained a prefix/result
  alongside terminal failure. Fixed request binding, admission-before-retirement,
  authoritative receipt retention and terminal-prefix cleanup close these cases.
- Frontend regressions reproduced a Status404 clearing unknown-publication state
  and local display validation being credited back to the lease. Status transport
  refusal proves no publication outcome; only a validated terminal worker refusal
  permits retry. Local receive time anchors the final lease budget.
- Timer callbacks bind to their own deadline; numerical computation, ready inputs
  and scalar receipts have distinct lifetimes. Polls never renew them. Targeted
  red/green evidence lives in the U23 numerical lifecycle report. The ordinary
  editor limits and scientific builders are unchanged; rollout stays gated.


## ISSUE-134 — Extension requests and dialogs could lose ownership or report false success (2026-10-16, CORRECTED)

**Goal audit 2026-12-05 — EXTENSION OWNERSHIP FIX RECONFIRMED IN SOFTWARE. Current extension endpoint and dialog suites passed (26 and 10 cases respectively, within 114 total). Retain null-refusal drafts, reset ownership and explicit same-revision no-op authority; a no-op does not waive native-work admission for full geometry. Desktop/representative latency and full native transport coverage are not established by this frontend run. Long-extension geometry remains separate development scope.**

- The old dialog treated a null API result as success and closed; keyboard Delete
  cleared selection before acceptance. The new shared dialog retains failed input,
  and accepted deletion clears only the still-matching selection. Held responses
  cannot affect a reset document or replacement dialog. Protected edits never
  activate another loadout and retry old strand IDs.
- Transport regression reproduced a same-source/session-object incarnation reset
  during body acquisition; bind the scalar session identity as well. Publication
  already checks source/revision/policy, candidate identity, cancellation and expiry.
- Review found unchanged nonempty upserts wrongly required an incremented revision.
  Explicit host no-op receipts acknowledge unchanged Apply without an extra row;
  false/malformed same-revision packets remain refused. Empty partial deletions
  preserve geometry caches rather than entering the generic full-replacement branch.
- No-op upserts, including empty batches, still return full geometry and therefore
  require native-work admission. The bounded host validates closed input before
  snapshots/publication. U25 evidence retains regression failures and corrections;
  desktop behavior and representative latency remain unverified.

## ISSUE-135 — Saved terminal-nucleotide pose moves atomistic tail but not Full tail (2026-10-16, RESOLVED UNDER USER-SELECTED LOCALITY)

**Goal audit 2026-12-05 — RESOLVED UNDER THE RECORDED LOCALITY DECISION. The named current regression exists and asserts preservation of unselected tails in both representations. The historical discrepancy characterization and pending-policy language below are superseded by the October 26 reconciliation. This audit did not run a molecular comparison or change tail placement; no new locality policy or geometry authorization is inferred.**

**October 26 reconciliation:** The user selected single-nucleotide locality: unselected tails remain fixed. Later identity-alias/bridge repairs and the October 26 accepted Move/Rotate scope supersede the historical discrepancy and unresolved-policy claims below. Current regression: `tests/test_part_motion_native_characterization.py::test_saved_terminal_pose_preserves_unselected_tail_in_both_representations`. This does not authorize a new tail-placement policy.

**Historical evidence (superseded status/queue):**

- Native empty-root 8-bp duplex → two extension-upsert v2 sequence tails → one
  terminal nucleotide rotation/translation reproduces the disagreement at both
  5′/3′ ends and in both directions. The selected terminal moves in both outputs;
  the Full tail moves 0 nm, while its atomistic counterpart moves 3.01685–6.71209 nm
  in these examples. Unselected atoms/Full records, atom identities and bonds
  remain exact. This is not a comparison between coarse and atomic coordinates;
  it is a comparison of each representation's response to the same saved pose.
- Cause: extension atoms retain the terminal helix/bp/direction and fall through
  `atomistic.apply_nucleotide_transforms`' ordinary-base lookup. Full extension
  records have synthetic helix IDs, and their construction anchors precede the
  later nucleotide-pose pass. They therefore miss the same transform.
- Reproduction: `just test-affected tests/test_part_motion_native_characterization.py --tb=short -s`.
  Four passing characterization cases describe the bug, not desired semantics.
  Replace their discrepancy expectation when an explicitly demonstrated common
  molecular policy is authorized; do not silently make either representation
  the oracle or update a geometry golden.
- No production correction is made in U26. The full member-motion companion/frame
  matrix and inspectable molecular authorization remain required. This issue is
  within existing FH-18/FH-23 scope and adds no milestone. See
  [U26 evidence](docs/audits/feature_history_20261014/validation_member_motion_order.json).


## ISSUE-136 — Ordinary routing calculations could use a different source than their history row (2026-10-16, CORRECTED)

**Goal audit 2026-12-05 — ROUTING OWNERSHIP FIX RETAINED. Current `part_routing_recording.py` captures and validates the source under the existing recording transaction and computes ordinary operations once. Source identity/incarnation checks precede work/publication. The historical 47-case ownership suite is the execution evidence, not a new run; representative lock time and app responsiveness remain separate FH-27 review. Preserve no-op semantics and typed missing-reference refusals.**

- Loop insertion and loop/skip twist/bend computed an updated design before
  acquiring the recording lock, then ignored the callback's current source.
  A concurrent edit could be overwritten while the history row described inputs
  applied to another design. Crossover movement calculated twice, with response
  scope/no-op decisions from the first source and recorded geometry from the second.
- `part_routing_recording` now selects the source under the existing recording
  lock and invokes each native operation once. Source/session/incarnation/revision,
  policy and protected-loadout checks precede work and publication. Existing
  recorders still own reconciliation, retry, one history row and undo/rollback.
  No-op moves remain no-ops. Missing explicit twist/bend helix IDs now refuse;
  silently omitting them would record inputs that strict replay cannot reproduce.
- Red ownership coverage: 17 failed / 25 passed before the correction. The final
  expanded 47-case ownership suite passes, including legitimate empty intervals,
  stale-mark removal and no full recipe proof on ordinary routing gestures.
- Native molecular calculations and constants are unchanged. Representative lock
  time and desktop responsiveness remain FH-27; this fix earns no extra milestone.

## ISSUE-137 — Native routing failures could lose the actual failing history child (2026-10-16, CORRECTED)

**Goal audit 2026-12-05 — ERROR ATTRIBUTION FIX RETAINED; OLD MILESTONE STATUS HISTORICAL. Current routing edit evaluation retains selected feature/child identities and wraps native input failures separately from resource outcomes. The recorded two-case reproduction supports this bounded diagnostic fix. Do not use the October 16 unfinished-FH-26 statement as current rollout status; later repair qualification must govern its own scope. A new report should preserve the actual downstream child and error category.**

- Regeneration attributed typed reference failures, but a native `ValueError`
  (for example nicking an already nicked site) escaped without its child identity.
  Two legacy/organized owned-editor tests reproduced the lost row attribution.
- Wrap native input failures at the executing row, preserving the actual later
  child's identity when a downstream step fails. Resource/time/cancellation
  outcomes retain their distinct semantics and do not become invalid-geometry
  accusations. The candidate remains private and undo/redo remain untouched.
- Bounded routing HTTP edits also refuse partially specified source guards rather
  than falling through to address-only legacy editing. Full FH-26 repair remains
  a separate unfinished milestone; these diagnostics do not close it.


## ISSUE-138 — Owned history edit responses could retain stale browser recovery bodies (2026-10-16, CORRECTED)

**Goal audit 2026-12-05 — FULL-HISTORY RESPONSE FIX CONFIRMED IN SOURCE. Current routing and extrusion feature routes explicitly request `full_feature_log=True` with matching accepted-candidate geometry. This prevents old later-row recovery bodies from being restored solely by unchanged IDs. Historical eight-case HTTP evidence below covers the affected families; no fresh backend regeneration was run here. Native command replay remains authoritative and response-size/app qualification remains separate.**

- Routing, extrusion and organized pattern edits regenerate later snapshots/diffs
  while retaining feature IDs. Their HTTP replies preserved only the selected
  row's body. The browser's partial-history merge would restore older later-row
  bodies by ID and persist them in its recovery cache.
- Eight HTTP regressions reproduced incomplete history replies across all three
  families, including a response formatted after another source change. These
  owned regeneration replies now use the existing full-history response option;
  their history and geometry describe the same accepted candidate. Ordinary
  append responses keep their existing slimming, and the explicit 2D skip
  contract is unchanged. The existing cumulative recovery allowance is 8 MB.
- No new cache authority or alternate snapshot replay path is introduced. Native
  input replay remains authoritative; response-size/desktop qualification remains
  FH-27. This adjacent regression correction does not add milestone credit.


## ISSUE-139 — Combined Connect default naming mutates held source versions (2026-10-16, CORRECTED)

**Goal audit 2026-12-05 — SOURCE-ALIAS FIX RETAINED FROM RECORDED REGRESSION EVIDENCE. The historical 111-case run includes held-source and failed-publication controls for copied connection-version records. No fresh native Connect run was made in this audit. The earlier unfinished-FH-25 statement is superseded by the tracked ordinary connection qualification; it does not weaken the requirement that naming leave held source objects untouched. Reopen with exact before/after source identities and names if aliasing recurs.**

- `model_copy(deep=True, update={...})` applies update objects without deep-copying
  them. Combined Connect supplied the original connection-version records, then
  default naming mutated their blank names through shared references.
- Canonical failure rollback already restores the recorder snapshot; this issue
  affects holders of the original source object, including successful callbacks.
  Two actual native parity controls and a real failed-publication control exposed
  the mutation. No molecular helper is mocked or changed.
- Copy the version records supplied in the update before naming, including the
  proposed new version. Keep the existing whole-design copy, one undo and native
  calculation order. Exact authoring parity and held-source/revision/history/redo
  regressions pass in the111-case focused run. Combined native history remains
  unfinished under FH-25; this correction does not grant a new replay capability.


## ISSUE-140 — Direct replacement retains Duplex ownership and relocation (2026-10-16, CORRECTED)

**Goal audit 2026-12-05 — DIRECT-REPLACEMENT FIX RETAINED; EARLY APP/HISTORY LIMITS SUPERSEDED FOR QUALIFIED SCOPE. Later FH-25 ordinary direct/finite/indirect acceptance supersedes the October 16 claim that full direct history is still unfinished. Preserve exact binding/Duplex restoration before replacement, rather than dropping display records to conceal invalid topology. The 157-case result is historical; this audit ran no native replacement or geometry qualification.**

Ordinary connection-version Apply removed conflicting bindings/linkers but never
removed their display Duplex records or restored unequal-length Duplex-owned
topology. Native bundle/extrusion controls reproduced all eight equal/unequal,
direct-type and finite/indirect replacement cases. Cleanup now uses existing
binding and Duplex restoration before patching replacement sequences, then drops
all conflicting direct records. No new molecular placement is introduced.
Twenty new cases cover explicit/blank sequences, direct type switching, complete
restoration and source isolation; six-file regression157passed. Full direct
history contracts remain FH-25 work. App/visual qualification remains unverified.


## ISSUE-141 — Conditional direct binding IDs make downstream replacement brittle (2026-10-16, OPEN)

**Goal audit 2026-12-05 — ORDINARY PATH ENABLED / LEGACY MIGRATION REVIEW.** Current
routes_connection_versions.py enables NATIVE_CONNECTION_OWNER_SELECTION_ENABLED;
part_connection_owner_selection.py resolves creator namespaces while preserving literal
legacy IDs. October 28 ordinary-connection qualification supersedes private/gates-off
wording. Next: distinguish newly recorded v2/v4 branch-changing edits from legacy consumers
requiring explicit reviewed upgrade_connection_owners; verify repair acceptance separately.
Do not silently rebind old saved contracts or request manual internal-ID edits.

An equal-to-unequal upstream extrusion edit changes native direct ownership from
binding+display Duplex to a bound Duplex. Exact consumer conflict lists retain the
conditional binding ID, so downstream replacement fails with a typed missing
reference. Native regression proves attribution/source isolation and an explicit
isolated recipe correction followed by independent verification. That does not
qualify manual internal-ID editing as acceptable UX. Resolve stable logical creator
selection or reviewed prefix rebinding before FH-25/FH-26 rollout; preserve literal
saved contracts, strict missing/ambiguous ownership checks and native algorithms.
Research/evidence: [U35](docs/audits/feature_history_20261014/ordinary_connection_completion_plan.md#branch-changing-upstream-edits-issue-141-remains-open).

ISSUE-141 U36 update: new direct v2/linker v4 recipes select the stable creating
namespace and validate its rebuilt native owner set. Equal/unequal branch edits
no longer require internal binding-ID repairs. Old literal recipes intentionally
retain their saved meaning; reviewed legacy rebinding and public qualification
remain open. No molecular builder or restoration snapshot format changed.

## ISSUE-142 — [x] Ordinary Unapply/Delete UI omits Duplex teardown and is non-atomic (2026-10-16; RESOLVED 2026-12-05)

**Audit 2026-12-05 — RESOLVED.** The October 28 production qualification supersedes the
historical gates-off paragraph below: `nativeConnectionRemovalEnabled()` returns true and
the panel uses the shared atomic disconnect/delete controller. Its seven current frontend
cases pass. The direct/finite/indirect browser matrix and backend/reload evidence are
recorded in `docs/audits/feature_history_20261014/ordinary_connection_completion_plan.md`,
under Ordinary connection qualification. Integrated repair and general legacy admission
remain separate; no new browser run is claimed. Historical intake below is retained;
superseded status statements do not override this audit.

Source audit: `frontend/src/ui/overhang_connections_panel.js::_onApply` and
`_deleteVersion` call `_teardownPair` and then patch/delete saved metadata in
separate requests. `_teardownPair` deletes only the first pair linker and binding;
it never selects a Duplex. Unequal native direct connections have a bound Duplex
and no binding, so this helper cannot restore their driven topology. Equal native
connections also retain a display Duplex unless separately removed. An earlier
request may commit before a later failure. U37's metadata-only recipes deliberately
do not disguise this as geometric disconnection.

Required existing FH-25 exit: one source-bound, failure-atomic explicit
Unapply/delete-with-disconnect operation over exact owned pair materialization,
using shared native restoration admission; preserve metadata-only CRUD semantics
for explicit API use. Wire the UI to that operation, qualify both direct branches
and finite/indirect types, incoming-owner refusal, undo/reload/cold replay and
failed-publication source preservation. Do not broaden pair teardown to unrelated
third-endpoint conflicts or reinterpret `applied=false` as a successful removal.
No molecular placement change is authorized by this finding.

ISSUE-142 U38 update: explicit registered exact-pair disconnection now restores
linker/binding/Duplex owners and changes saved metadata in one transaction.
Private source-bound HTTP and shared UI Unapply/Delete controller are wired;
the unused `_teardownConflicts` helper was pruned. Native family/branch replay
and third-endpoint preservation pass. Both rollout gates remain disabled;
MV-54 desktop/latency acceptance is outstanding, so the public defect is not
claimed resolved. Existing metadata-only API semantics remain unchanged.

## ISSUE-143 — Unequal direct relocation leaves stale Duplex registers (2026-10-17; FIXED 2026-10-28)

**Goal audit 2026-12-05 — REGISTER FIX QUALIFIED; OLD FAILURE STATUS SUPERSEDED. Current Duplex command code transports endpoint offsets through old/new backing domains; the October 28 FH-25 record qualifies unequal cases and cold replay. The old NOT FIXED paragraph is historical. The nested ISSUE-141 U43 update is also reviewed: owner upgrade remains an explicit guarded proposal/regeneration, never automatic historical rewriting on load. No new A/B authorization or molecular comparison is inferred from the old evidence.**

October28: endpoint registers now transport through the existing domain offset
mapping on relocation and inverse restoration. All four unequal cases preserve
pairing offsets and exact full geometry in isolated A/B evidence, pass schema,
reapply, save/reopen and independent cold replay; production browser profiles pass.
No clamping, dropped Duplex, molecular placement or phase-constant change.
Historical reproduction below is retained; its open-status statements are superseded.
See [FH-25 acceptance](docs/audits/feature_history_20261014/ordinary_connection_completion_plan.md#ordinary-connection-qualification--october-28-2026).

U41's owned connection matrix proves both direct types with A-longer/B-longer
endpoints reproduce native output that fails `Design.model_validate`: a Duplex
end still references its pre-relocation bp interval while its backing domain has
moved. Equal complementary endpoints pass. The unorganized native oracle fails
the same validation, so organization ancestry is not the origin of the defect.
`relocate_duplex` calls `apply_bind_topology`, then sets the snapshot/bound flag
without updating the Duplex end register. Examples: right interval[7,0] against
backing[34,41], or left[41,30] against backing[4,15]. Root cause lead: relocation
updates domain addresses without transporting this dependent register.

Reproduction/containment: `tests/test_connection_recipe_recording.py`, unequal
`test_owned_apply_disconnect_one_undo_and_replay` cases assert both the native
schema failure and the owned worker's `invalid_connection_output` refusal, with
unchanged source/revision/undo. This is NOT fixed and the four unequal direct
cases are not qualified successes. Input replay parity alone is insufficient.

Required FH-25 exit: preserve the intended molecular pairing through relocation,
restore and subsequent edits, then prove schema/reload/geometry/sequence parity
and the complete matrix. Do not clamp ranges, skip validation or drop a Duplex.
Any correction affecting pairing/geometry needs the established concrete A/B
molecular review before deployment. The current checkpoint only strengthens
worker diagnostics and leaves native molecular algorithms unchanged.

ISSUE-141 U43 update (2026-10-17): an explicit `upgrade_connection_owners` repair
now migrates recognized direct v1/linker v3 consumers to creator selection v2/v4.
An exact command-input receipt guards the target; only unique preceding native
producer definitions can identify an owner. Output IDs, seeds, time and unrelated
inputs remain fixed. Draft discovery reads no recovery and performs no producer
scan/hash; full repair regenerates the root and suffix before publication. The
repair panel offers a reviewed proposal, not an immediate mutation. Both shorter/
longer dependency branches and finite/indirect restoration pass; a native worker
case commits once and reloads. Ordinary historical recipes are not rewritten on
load. Desktop qualification and ISSUE-143's independent unequal native output
failure remain, so this is private migration evidence, not a full public closure.


## ISSUE-144 — Full software suite can touch real job metadata and audit logs (2026-10-17, FIXED — focused validation)

**Goal audit 2026-12-05 — TWO DEMONSTRATED TEST WRITERS ISOLATED; GLOBAL CLAIM EXCLUDED. The tracked S05 repair report confirms module-scoped startup workspace/logger isolation and private verified seed inputs, with 18 distinct focused passes and source guards. This audit read that evidence without running the full suite or touching the real job/audit files. No pre-incident byte snapshot exists, so preserve their provenance. New broad runs still require the established test guards; this does not certify every possible writer.**

The authorized October 17 full run touched existing
`workspace/mrdna_jobs/102c5d2a99dc/job.json` and `.runtime.lock` and added two
`logger_ready` events to the real Alpine audit log. The mrDNA seed test directly
calls `build_namd_seed_from_mrdna` with real `_WS`, which reconciles status.
No pre-run byte snapshot exists; preserve the completed job and audit provenance.
The [full validation report](docs/audits/feature_history_20261014/full_software_validation_20261017.md)
records the original evidence, scope and limits. S05 now isolates both demonstrated
paths using module-scoped startup workspace/logger state and private verified seed
inputs. Source hash/stat/namespace guards and failure cleanup pass, including real
seed reconstruction: 18 distinct focused tests, lint clean. See
[repair evidence](docs/audits/feature_history_20261014/regression_repair_20261017.md).
No new broad run or claim about every possible workspace writer. Existing source
job/audit provenance is preserved. Other full-run failures remain separate.

## ISSUE-145 — Bend end menus lack sidebar DOM and discard explicit scope (2026-10-17, FIXED — targeted browser validation and S18 production smoke)

**Goal audit 2026-12-05 — MENU FIX RECONFIRMED IN FOCUSED SOFTWARE; HISTORICAL APP SMOKE RETAINED. Current menu/creation-launcher suites passed 40 tests (2.10 s), including mounting real sidebar markup and explicit selection behavior. The tracked S18 report records 23/23 smoke cases and cleanup, superseding both the initial no-correction and later smoke-pending paragraphs. These are historical browser results, not a new app launch; later release scope belongs to the current handoff.**

S16 real-browser acceptance at `96ab701e` plus existing worktree reproduces two
blockers. Sidebar left-click reaches a path whose `blunt-panel-*`/`blunt-bend-btn`
elements are absent from real HTML; optional listener/access wiring silently skips
it. Context right-click → Bend prepares `targets: null` despite explicit strand
`scaf_XY_0_0` selection; `beginDeformation` hardcodes null. Existing unit tests
manufacture sidebar DOM and assert null, so their passes do not qualify either
requirement. No correction performed: S16 stops on demonstrated production defects.

[S16 evidence](docs/audits/feature_history_20261014/bend_end_menu_20261017.md):
2 browser failures in one invocation; context end placement, preview/Cancel
canonical/browser/saved-byte preservation, disposal and empty console pass before
scope failure. 104 focused unit tests pass. Apply/undo/reopen unexecuted in these
cases. S17 is the sole unstarted repair/reacceptance successor in the handoff;
FH-20/FH-27/ISSUE-100/MV-48 remain open. No geometry or gate change is authorized
by this report; no milestone credit.

S17 correction: restored real sidebar markup and Properties reveal; both owned
menu paths now resolve explicit selection with the existing toolbar resolver,
refuse invalid explicit selections, and use null/default placement scope only
when selection is empty. Both S16 browser cases pass through Apply/undo/reopen,
with exact Cancel preservation, strict console/disposal and no legacy mutations.
[S17 evidence](docs/audits/feature_history_20261014/bend_end_menu_repair_20261017.md)
records tests and cleanup. Required production smoke is S18, not yet run. No
rollout/milestone credit; earlier S16 failure and unexecuted claims above are history.

S18 follow-up to ISSUE-145: required production smoke now passes **23/23** in one
isolated invocation, with cleanup and unchanged Example digest independently
verified. [Smoke evidence](docs/audits/feature_history_20261014/production_smoke_20261017.md).
Earlier S17 smoke-pending text is historical. No full deformation release claim;
S19 Twist menu parity is the sole current successor in the handoff.

## ISSUE-146 — Part recipe repair launcher hidden in configuration-only toolbar (2026-10-19, FIXED)

**Goal audit 2026-12-05 — REPAIR LAUNCHER FIX RETAINED; PART-CONTEXT GUARD PRESENT. Current repair panel controls launcher visibility through the part context. Recorded Sweep/Extrude proposal workflows below supply the historical end-to-end acceptance; this audit did not rerun browser Save/reopen/replay. Reopen if the actual launcher host is hidden by an assembly-only ancestor, retaining the document mode and DOM ancestry rather than treating unit-created hosts as visual proof.**

The part history repair launcher was mounted inside the assembly configuration toolbar,
whose parent is hidden in part mode. Source repair browser checks timed out before
opening the panel. Mount the existing launcher in its own sibling host; its existing
part-context guard controls visibility. Sweep and Extrude saved-proposal workflows now
pass selection, evaluation, Apply, undo/redo, reopen and independent replay.

## ISSUE-147 — Replay cache skips repair progress accounting (2026-10-19, FIXED)

**Goal audit 2026-12-05 — TRACKED REPLAY FIX CONFIRMED BY SOURCE. Both `part_repair_selection` and `part_recipe_repair` invoke regeneration with `use_cache=False` for their accounting executor. Normal untracked reconstruction caching is not disabled by this bounded fix. The recorded repeat-selection/repair regression remains historical execution evidence; no new source replay was run. Reopen with the exact repeated request and planned/observed command order if tracking diverges.**

Repeating a source-selection or repair proposal with a cached prefix skipped the
tracking executor and failed with “Repair replay diverged from planned command order”.
Disable only the outer result cache for these tracking callbacks; normal feature
rebuild caching remains enabled. The regression forces cache eligibility and repeats
both selection and repair, checking all prefix/recipe rows were accounted for.

## ISSUE-148 — Complete linked Move/Rotate falsely refuses posed crossover insert (2026-10-22, FIXED)

**Goal audit 2026-12-05 — COMPLETE-OWNER FIX CONFIRMED BY SOURCE. `part_placement_pose_commands.build` stages all selected owner poses before calling `carry_member_poses` once on the final frames. This avoids an artificial intermediate differential-end refusal while preserving true differential refusal. Native four-case/host/browser results below remain historical; this audit did not execute geometry or loosen joint constraints. Qualified scope remains the accepted complete-owner movement contract.**

Reproduced with two native owners and an individually posed extra base: a single
complete pose command moves both crossover ends identically but sequential
transport checks an intermediate one-end state and refuses. Stage all owner
inputs before carrying member poses through final frames. Native4 cases prove
all-atom/Full rigid chronology, cold replay, input-order independence and retained
atomic refusal for genuinely differential end motions. Host6 and actual app1 also pass.

## ISSUE-149 — Undo of carried member poses leaves stale native display fields (2026-10-22, FIXED)

**Goal audit 2026-12-05 — DISPLAY INVALIDATION FIX CONFIRMED BY SOURCE. Current `render_diff` excludes residue-pose-bearing changes from the cluster-only shortcut and returns a nucleotide-transform change category when those fields differ. The recorded native/browser checks establish exact Undo/redo/reopen behavior at that checkpoint; no fresh browser or geometry run was made. A new failure should retain both response category and site-frame/inserted-base fields, not only bead positions.**

The real multi-owner history editor passed Apply but undo selected `cluster_only`
even though `nucleotide_transforms` also changed. The client moved beads while
retaining edited site frames and reconstructing slabs from display matrices.
Classify residue-pose changes as requiring the existing full per-nucleotide
response, including inserted-base data; positions-only is also insufficient.
Native response regression reproduces the old failure; host6/render-diff22 and
browser1 pass after repair, with exact geometry after undo/redo/save/reopen.

## ISSUE-150 — Fine Routing rebuild refusals omit feature-log failure badges (2026-10-25, FIXED)

**Goal audit 2026-12-05 — FAILURE FEEDBACK FIX RECONFIRMED. `feature_log_routing_history.test.js` passed all nine cases (2.51 s), exercising source-bound failure/blocked-suffix feedback and cleanup. This is transient UI evidence; canonical history must remain unchanged on refusal. Historical native browser retry acceptance is retained separately, with no fresh browser run claimed.**

The native routing editor preserves its refused draft and displays the attributed
error, but does not connect the shared transient feature-history feedback. The
failing child and blocked suffix consequently appear healthy. Attach feedback to
the source-bound editor lifetime, clear it before retry, and dispose it on Cancel,
reset or success. Canonical geometry/history remain unchanged on refusal.
Regression: `feature_log_routing_history.test.js` checks the failing child, blocked
suffix and exact cleanup; native browser refusal and corrected-retry cases pass.

## ISSUE-151 — Ordinary large-part Fine Routing editor refuses during capture (2026-10-25, FIXED)

**Goal audit 2026-12-05 — BOUNDED CAPTURE FIX RETAINED; PERFORMANCE REVALIDATION SEPARATE. The recorded large native/app acceptance supports selecting the existing CAD capacity for routing rather than raising generic policies. Current routing evaluation retains exact captured-context/input-receipt checks. This audit did not remeasure the 18HB fixture or independently rerun capacity admission; a new 413 report needs capture size/timing and current policy before changing limits. The five-second operation and transport bounds remain part of acceptance.**

The actual 18HB × 504 bp scaffolded/autostapled desktop fixture cannot open its
resize history editor: HTTP 413 `routing_capture_limit`. The generic source copy
has a 25 ms allowance; measured native capture needs about 34 ms. Select the
existing Bend/Twist/Sweep CAD capture capacity for routing before copying, retain
its finite node/byte/time bounds, and apply matching candidate admission. No
fallback retry, new host, test-budget change or molecular change. Other ordinary
recipe families retain their existing capture policy. Reference catalogs also
separate the 30,000 record/domain allowance from expanded JSON nodes (32 per
record); the 2 MB transport bound remains. Large native and actual app validation pass. The five-second owned-operation deadline remains intact.

## ISSUE-152 — Seamless fallback changes across Python hash seeds (2026-10-25, FIXED)

**Goal audit 2026-12-05 — DETERMINISTIC FALLBACK FIX CONFIRMED BY SOURCE. Current `seamless_router.py` extends its traversal stack with sorted unvisited neighbors, removing the identified set-order dependence. The hash-seed 1/2 cold-replay results are historical evidence, not a new scientific run. This preserves the existing no-Hamiltonian-path fallback; it neither promises a different routing solution nor authorizes new seed/geometry changes.**

The 6×3 honeycomb scaffold adjacency has four degree-one vertices and no
Hamiltonian path. Seamless routing falls back to its connected-component order;
unordered set traversal made that order differ between ordinary creation and the
isolated replay worker. Identical authored inputs then produced different native
helices, strands and crossovers, and history correctly refused the mismatch.
Sort newly visited neighbors before pushing them onto the traversal stack. The
existing fallback and native geometry builders remain; no phase constant, seed,
lock or golden changes. Native 18HB cold replay now agrees under hash seeds 1
and 2, and the large routing lifecycle/atomic-capacity regression passes.

## ISSUE-153 — Nested routing forms hide fields outside the modal (2026-10-25, FIXED)

**Goal audit 2026-12-05 — RESPONSIVE LAYOUT FIX CONFIRMED BY SOURCE; VISUAL EVIDENCE HISTORICAL. The editor CSS now uses a two-column bounded grid, full-width nested objects/lists, wrapped action rows and a one-column narrow-screen rule. The recorded 22-form bounds matrix supplies historical visual acceptance; no screenshot or browser check was run here. Reopen with the affected form/viewport and actual control bounds, since keyboard scrolling alone is not visibility proof.**

Live desktop inspection of the positional resize editor showed only the first
reference fields: the shared no-wrap flex layout pushed Direction, End and Delta
past the dialog's horizontal edge. Keyboard/browser automation could scroll them
into view, masking the defect in earlier functional checks. Give this editor a
scoped responsive grid: nested lists/objects span the full row, scalar controls
wrap into two columns (one on narrow screens), and action rows wrap. The app
matrix now checks every input/select's horizontal bounds in all 22 forms.

## ISSUE-154 — Organized placement Apply loses carried member poses (2026-10-25, FIXED)

**Goal audit 2026-12-05 — MEMBER-POSE PUBLICATION FIX CONFIRMED BY SOURCE. Current organized group recording includes prepared `nucleotide_transforms`, while the shared complete-pose builder stages owners before carrying member poses. This addresses both false intermediate refusal and dropped residue poses. Independent atom/ordering/replay checks below remain historical; no new molecular comparison was made. One recorded atomic operation and exact recovery remain requirements.**

The organization recorder applied selected placements sequentially, falsely refusing
common movement of both ends of an individually posed insert. It also published
only cluster transforms, dropping the carried residue poses. Stage all accepted
owners through the existing complete-pose command, publish their member poses,
and record one snapshot-backed feature. Single-owner moves carrying poses use the
same recovery path. Native regressions compare every atom to independent rigid
arithmetic, both input orders, history seeking, undo/redo and cold replay.

## ISSUE-155 — Move/Rotate entry drops multiple selected placements (2026-10-25, FIXED)

**Goal audit 2026-12-05 — MULTI-SELECTION ENTRY FIX RETAINED; FACTORY REGRESSIONS PRESENT. Current `translate_rotate_tool.test.js` explicitly covers menu and shortcut activation with C1/C2, requires `attachGroup` and forbids single-owner attach. That suite was inspected, not run in this batch. The organized browser qualification below is historical; explicit targeted single-owner actions retain their intended scope.**

Menu/keyboard activation passed the primary selected placement as an explicit
target, bypassing the existing common group gizmo. Preserve multiple valid
placement selections at activation. Explicit targeted actions retain their
single-placement meaning. Both entry paths have factory regression coverage;
the organized posed-insert browser case requires both owners in one feature.

## ISSUE-156 — Organized-part HTTP undo/redo/reopen refuses an admitted lifecycle (2026-10-25, FIXED)

**Goal audit 2026-12-05 — HTTP LIFECYCLE NAME FIX CONFIRMED BY SOURCE. Current CRUD undo/redo guards use the same `undo`/`redo` names as state admission; state load uses `load_design`. The recorded organized HTTP lifecycle regression remains the execution evidence. The historical default-off statement is checkpoint context, not a new claim about all current gates. Preserve strict policy and exact source/undo/reopen checks; do not bypass admission to make an unsupported lifecycle pass.**

The HTTP routes checked legacy_undo/legacy_redo/legacy_design_load while the
organization gate admits the reviewed undo/redo/load_design lifecycle names. Native undo worked, but the UI
received409 and retained its moved display. Align the route checks with the
existing state lifecycle names; retain the default-off gate and strict policy.
HTTP regression covers accepted move, undo, redo and reopen on an organized posed insert.


## ISSUE-157 — Ordinary multi-cluster Apply publishes sequentially (2026-10-25, FIXED)

**Goal audit 2026-12-05 — ATOMIC ORDINARY APPLY FIX RETAINED. Current `placement_commit.js` requires the atomic batch editor for the complete-cluster path rather than silently using sequential partial acceptance. Its focused suite passed earlier in this audit (8 cases). The native/browser proof below remains historical and establishes the bounded ordinary two-owner case; no new pose or replay operation ran. A missing batch API must refuse, not fall back to partial publication.**
- Reproducer: select two clusters and Apply; `placement_commit.js` called `patchCluster` in a loop, retaining the first accepted move if the second refused.
- Root cause: ordinary placement publication had no complete-operation boundary, unlike the experimental organized path.
- Fix: one revision-checked ordinary cluster-pose request uses the existing `placement-poses` command and replacement publisher, complete member transport, recovery snapshots and one undo step.
- Evidence: backend8pass (cold replay/seek/reopen, undo/redo and six refusal modes), frontend79pass; actual ordinary two-cluster posed-insert creation1pass with exact Cancel and replay.
- Scope: no organizational-group authoring, native geometry constants or scientific manifests changed.

## ISSUE-158 — Posed cluster undo can retain moved display coordinates (2026-10-26, FIXED)

**Goal audit 2026-12-05 — POSE-FIRST DISPLAY FIX CONFIRMED BY SOURCE. Current `render_diff` checks residue-pose changes and owner changes with residue poses before topology differences, requiring full native geometry even when the pose list itself is unchanged. This matches the recorded undo failure mechanism. Historical response/browser/baseline results are not a new broad-green result; no native geometry or app test was run in this batch.**
- Reproducer: Move/Rotate a single cluster in the nucleotide-pose fixture, Apply, then undo; owner state restores but the geometry differs from its original native records.
- Root cause: topology classification took precedence over pose recovery. A simultaneous staple reclassification admitted a partial occupancy patch and omitted other moved helices; unchanged pose records also admitted lean cluster recovery.
- Fix: pose recovery takes priority over topology classification; cluster changes with residue poses require full native geometry even when pose records compare equal.
- Regression: render-diff22pass/1fail became23pass; real partial-response regression8pass/1fail became9pass. Final creation/undo/reopen app5pass, backend19429pass with exact83 baseline failures unchanged. Evidence in the transform plan.

## ISSUE-159 — Asset publication races autosave and loses its save target (2026-11-01, FIXED)

**Goal audit 2026-12-05 — SAVE-IDENTITY FIX RETAINED; APP EVIDENCE HISTORICAL. Current `part_save_identity.py` retains saved identity confirmation metadata, and the recorded controller/save coordination and real asset flows support the original fix. This batch did not rerun the asset controller, cold replay or app flow. Preserve source/save ownership during unknown publication; if a new save fork appears, retain original path, document/session identity and job receipt before retrying.**
- Reproducer: File → New, coat a particle, attach biotin DNA, edit an earlier coating row, save/reopen. Autosave replaces source objects during a private job; rebuilt publication drops the existing identity path and subsequent saves can fork the file.
- Root cause: recipe publication rebuilt authoring from its root without retaining host identity metadata; the asset controller had no coordination with in-flight/queued saves and treated metadata-only object replacement as an authoring change.
- Fix: retain the exact source identity path/confirmation, wait for in-flight saves, hold new saves through editing/publication, and bind adoption to document/loadout/revision/session. Unknown publication retains the hold until the same job confirms its outcome.
- Evidence: controller/save/editor focused19pass; real biotin flow passes through upstream edit, undo/redo, library reopen and cold proof (`remaining-assets-browser-library-20261101.log`). Generated app flow also passes (`generated-assets-browser-capture-20261101.log`). Final aggregate validation remains in the campaign handoff.

## ISSUE-160 — Generated history capture exhausts its unchanged deadline (2026-11-01, FIXED)

**Goal audit 2026-12-05 — CAPTURE OPTIMIZATION RETAINED; SAFE REFUSAL STILL PART OF THE CONTRACT. Current reviewed copy helpers retain exact type/field admission and fallback rather than dropping model fields. The recorded qualification is 29/30 captures and 30/30 publications, not zero refusals or a real-time guarantee. No new capture benchmark was run. Reopen with workload and lock-time evidence if refusals recur; unchanged budgets and correctness must not be relaxed to improve the percentage.**
- Reproducer: create a generated native part, then edit its graft. The app returned413; all30 original captures failed. The twelve-anchor fixture independently reproduced the deadline refusal.
- Root causes: generic model/container allocation dominated the source lock; a recursive copy closure retained its memo in a cycle; history header construction repeatedly inspected built-in empty-container factories. Biotin undo copying also allocated its large scalar atom graph under the publication lock.
- Fix: bounded empty destinations allocate outside the source lock; exact model/crossover/atom copies retain aliases and unknown-field fallbacks. Module-level copy recursion releases acyclic copies immediately; fresh header defaults preserve the original fields-set. Complete undo copies retain history/display data.
- Evidence: lifetime regression fails before/passes after; capture/copy/admission checks **145pass**, final complete-copy file **18pass**. Final twelve-anchor HTTP qualification has **29/30 captures, 30/30 publications**, capture-lock p95 **24.522 ms** and publication-lock p95 **18.177 ms**; one safe clock refusal remains. Real generated edit/save/reopen/cold proof passes in the app. These are cooperative bounds, not real-time guarantees; full evidence is in the campaign handoff.
- No field, byte/node allowance, deadline, GC policy, molecular formula or geometry lock changed. Scalar-leaf seeding and prefilled dictionaries worsened timings and were removed; failed profiles remain in `.development-artifacts/feature-history-focus/`.

## ISSUE-161 — Diagnostic history retains final atoms and loses source placement owners (2026-11-01, FIXED)

**Goal audit 2026-12-05 — RECOVERY/DISPLAY FIX RETAINED; AUTHORING BOUNDARY EXPLICIT. Current render classification forces full geometry when atomistic references change. The historical diagnostic recovery evidence below does not make a materialized assembly a valid authored part or authorize recreating private diagnostic feature logs. Current AGENTS publication/process requirements supersede any broader interpretation of those old examples. No structure was generated or republished in this audit.**
- Reproducer: seek a fully logged FH-27 materialized assembly back to its source bundle or current molecular stage. The final atom reference survived backward seeks; missing source cluster owners made recovered lattice frames invalid.
- Cause: topology substitution retained live physical references and final cluster lists. Render classification also treated changed atom references as unchanged geometry.
- Repair: diagnostic snapshot recovery restores its recorded reference, placements and deformations; atom-reference changes require a full render refresh. No candidate solver runs during seeking. Ordinary histories retain their prior reference recovery behavior.
- Focused regression: missing references before creation, exact return to tip, source-owner roundtrip validation and mandatory molecular render refresh. App qualification is recorded in the FH-27 handoff; no molecular placement or detector changed.

## ISSUE-162 — Full representation connects an extension's far tip to its host (2026-11-02, FIXED)

**Goal audit 2026-12-05 — DISPLAY CONNECTOR FIX RECONFIRMED. All eight extension-renderer cases passed in this batch (36 total frontend checks, 2.26 s), covering extension-root ordering rather than new molecular placement. Keep the exact S37 → Extension - 0[-5›1] requirement. The historical twelve-root/app result is separate evidence; this display closure does not validate polymer conversion or long-tail chemistry.**
- User reproducer: 01 Terminal linker, staple S37 position 1 connects to `Extension - 0[-5›16]`; it must connect to `Extension - 0[-5›1]`, as in atomistic views.
- Cause: the Full renderer sorts extension indices by the parent helix's FORWARD/REVERSE direction. Extension indices instead count away from the attachment; 5′ tails traverse descending indices and 3′ tails ascending indices.
- Scope: correct rendered connector ordering, including the cross-helix arc; do not move any nucleotide or alter atomistic geometry/topology.
- Reproduction: actual renderer regression fails for FORWARD 5′ and REVERSE 3′ 16-base tails; single-base controls and the other two orientations pass. Eight extension cases pass after the correction; existing loop/continuation checks make 58 focused passes. Isolated app confirms all 12 roots use ›1, S37's actual Properties labels and Full→Beads→Full recovery; zero browser errors. Complete frontend: 800 files, 9,527 passed / 1 skipped (384.68 s). Evidence: `.development-artifacts/extension-connectivity-20261102/`.

## ISSUE-163 — Assembly materialization silently converts polymerization strands to extensions (2026-11-02, DEFERRED)

**Goal audit 2026-12-05 — DEFERRED DEFECT CONFIRMED; USER-DECIDED FOLLOW-ON. Current `assembly_flatten._materialize_periodic_strands` still synthesizes `StrandExtension` records. The active polymerization scope memory explicitly says to track dedicated treatment as follow-on and leave production preparation unchanged for now, including no immediate refusal. Next work needs a reviewed dedicated simulation representation preserving polymer identity and process; neither truncation nor ordinary extension substitution is an acceptable inferred solution. No conversion or new structure was run here.**
- User decision: polymerization strands retain their identity and require dedicated simulation treatment. There is no user-facing convert-overhang-to-extension operation.
- Current defect: `assembly_flatten._materialize_periodic_strands` completes unmatched terminal staple fragments by synthesizing ordinary `StrandExtension` records. This is reached by assembly simulation preparation and readiness, not only the retired review writer.
- Required behavior: no implicit conversion and no private agent authoring feature. Preserve source topology/process; do not guess a replacement by truncating, discarding sequence, or restoring synthetic duplex tails.
- Agent publication now refuses private diagnostic/assembly feature rows even when they independently replay; focused regression covers valid native publication, refused private steps and unrecorded physical references (18 passed). This blocks republishing the old review construction as a part; it does not repair the production simulation materializer.
- Explicit follow-up decision: **“Track the conversion change as follow-on work.”** Leave production simulation preparation unchanged for now; do not add an immediate unsupported-case refusal. Dedicated molecular treatment remains unimplemented; deferral does not approve the existing conversion policy.

## ISSUE-164 — Long-extension molecular geometry needs further development (2026-11-02, DEFERRED)

**Goal audit 2026-12-05 — DEFERRED MOLECULAR DEVELOPMENT / USER REVIEW. The active scope memory keeps long-extension chemistry separate and scheduled after the feature-log/dependency work, with no authorized arbitrary length cap. The retained piercing/stereochemistry/root issues and failed candidate remain unresolved evidence. Next acceptance needs truthful native reproducers, short/long 5′/3′ controls and concrete molecular review; this audit provides no A/B grant or candidate promotion.**
- **Separate from the feature-log/dependency overhaul; schedule afterwards.** The user says extensions were intended to be short, and long-tail geometries were never comprehensively developed. No arbitrary length cap is authorized.
- Retained example: 01 Terminal linker, S37, bond from O3′ of `Extension - 0[-5›3]` to P of `Extension - 0[-5›2]` pierces the former's sugar ring. The long polymer tails themselves came from the rejected conversion in ISSUE-163.
- Existing diagnostics also expose overstretched 5′ attachment bonds and reversed local C3′ stereochemistry. The isolated internal-linker candidate leaves the roots unchanged and introduces a 0.07524 nm OP2–C4′ contact in the phase stress control; it is not a production solution.
- Future acceptance: native user-operation reproducers with complete feature logs, appropriate short/long 5′/3′ controls, chemical connectivity, reachable anchors, stereochemistry, ring-piercing/clash checks and representation agreement. Establish dedicated polymerization simulation semantics separately. Preserve phase constants/oracles and require concrete molecular review before promotion.

## ISSUE-165 — Clash visualizer omits ring piercings and can show a failed read as clean (2026-11-02, FIXED)

**Goal audit 2026-12-05 — DISPLAY REQUEST-LIFECYCLE FIX RECONFIRMED. Clash overlay and progress suites passed alongside extension rendering (36 total tests, 2.26 s). Failure/pending reports must not become a clean zero, and superseded responses must not restore old markers. Historical app counts/screenshots remain separate; no detector run or threshold/coordinate change occurred. Piercing visibility does not repair the underlying geometry tracked in ISSUE-164.**
- User request: add piercing detection and distinguish it from clashes in the visualizer legend. Existing backbone distance checks cannot detect a bond passing through a nucleotide ring.
- Repair: the visualizer additionally runs the existing ring detector on the same model used by the atomistic display. Red clash halos and cyan wireframe diamonds mark involved bases independently. The legend gives separate counts and definitions; shared views retain both. A bounded report explicitly displays `200+` when truncated.
- Identity: preserve extension indices, loop copies and crossover insert indices, rather than mapping these residues to their common anchor. Retained 01 Terminal linker reports zero backbone clashes and one piercing, marking S37's `Extension - 0[-5›3]` and `Extension - 0[-5›2]`.
- Related stale-read defect: the old overlay treated a null API response as zero clashes and could apply an older report after a newer one. Pending/failure states now clear stale markers; request generations discard superseded results.
- App qualification: exact copies of retained terminal-linker evidence and the corner fixture; Full off/on screenshots inspected, terminal-linker atomistic screenshot inspected, representation return and toggle-off clearing checked. Corner: six clashes / one piercing, including distinguishable red and cyan markers on the same base; zero browser errors. No molecular coordinate, detector threshold, feature log or production simulation preparation changed.
- Evidence: `.development-artifacts/clash-piercing-20261102/`. Focused qualification: 55 frontend checks and five backend checks. Required SMART: FAST 19,954 passed / 19 skipped; FULL deferred by the existing session gate. Full frontend: 801 files, 9,538 passed / one skipped. Isolated smoke: 23 passed. Lint passes; aggregate FAST timing warning reviewed with zero per-test offenders. Test workspaces, services and reviewed screenshots were removed; source-file hashes remained unchanged.

## ISSUE-166 — Piercing checks repeatedly rebuild ring triangles and provide no progress (2026-11-02, FIXED)

**Goal audit 2026-12-05 — BOUNDED SCAN/PROGRESS IMPLEMENTATION RETAINED. Current `ring_piercing_scan.py` precomputes ring data and uses bounded batches with actual bond-count progress and cancellation checkpoints; frontend progress/overlay checks passed in the 36-test run. The 74× comparison and platform timings below are historical warm-read/app measurements, not a fresh performance guarantee. Detector equivalence was not rerun here; ISSUE-163/164 remain deferred independently.**
- Reproducer: the retained 49,086-atom terminal-linker review takes 32.25 s for the combined check; 31.76 s is the ring scan. Profiling identifies 268,742 scalar bond/ring tests and repeated centroid-fan construction.
- Optimization: precompute ring triangles, query neighbour candidates in bounded bond batches, and vectorize the existing segment/triangle predicates. Preserve ordering, tolerances, shared-atom exclusions and bounded-report semantics. The terminal-linker scan falls to 0.43 s (about 74× faster), with 0.86 s for the combined check; corner 8.82 → 0.36 s. Both saved reports are exactly equal before/after. Timings are unprofiled warm reads, not browser latency guarantees.
- A 208,000-atom platform still takes 4.40 s. The legend therefore displays a spinner and percentage beside the piercing count after one second. Atom preparation remains 0%; percentage advances from actual scanned heavy-atom bonds. Completed or obsolete requests clear the indicator, poller and ephemeral document-scoped record; cancellation stops at a scan checkpoint.
- Focused qualification: 40 existing detector controls, six batched/scalar comparison/progress checks, five display-adapter checks, four backend progress checks and 27 frontend lifecycle checks pass. Evidence: `.development-artifacts/piercing-performance-20261102/`. No authored structure, molecular coordinate, threshold, phase constant or feature history changed; ISSUE-163/164 remain deferred. `main.js` LOC delta: 0.
- App: terminal/corner retain their expected findings in Full. The large platform in Cylinders shows the spinner at 1.03 s, actual 15→32→44→59→76→94→99% updates, completion at 7.57 s and clean toggle-off cancellation. The initial Full/headless timing failures are retained in the evidence; no artificial delay was added. Three screenshots inspected and pruned, three isolated app roots removed and original source hashes unchanged.
- SMART: FAST 19,964 passed / 19 skipped (428.60 s); FULL deferred by the existing session gate. Timing triage: no individual violators (maximum 3.93 s), summed test time 1,582.3 s versus prior 1,596.1 s; no new shared-delay evidence, budget or test classification change.
- Full frontend: 802 files, 9,545 passed / one skipped (383.99 s). Isolated `just smoke`: 23 passed (2.6 min), including console-error and teardown gates; its owned root was verified absent. Lint and memory hygiene pass.

## ISSUE-167 — Cadnano crossover indicators alias cells across Sweep lattice frames (2026-11-03, FIXED; user review pending)

**Goal audit 2026-12-05 — FRAME-IDENTITY FIX RECONFIRMED; USER VISUAL REVIEW RETAINED. Current crossover keys include lattice frame, row and column; focused cadnano suites passed 14 tests (1.48 s). Historical real-editor/full-suite evidence is not renewed here. MV-55 remains user visual review; the old autoscaffold deferral refers to that checkpoint and must be read alongside the later ISSUE-169 implementation, not as proof it remains unimplemented.**
- Symptom: staple indicators and Shift-hover scaffold indicators disappear in continued sections of `workspace/test.nadoc`.
- Cause: `_ensureXoverIndicatorLayout` indexed neighbors by row/column alone. Sweep creates a second lattice frame with the same local cells; the later row overwrote the earlier neighbor. Coverage checks then rejected a destination in the wrong segment.
- Fix: use frame/row/column identity for both insertion and lookup, preserving the existing crossover tables, strand occupancy rules and click command.
- Verification: frontend 9,601 passed / one skipped, four real editor placement/undo/redo/reload cases passed with preserved coverage and feature recording, smoke 23 passed, lint passed. The initial browser harness retained old canvas coordinates; resetting observations on background repaint fixed the harness without further product changes. MV-55 tracks user visual review.
- User review boundary: stop after crossover verification. Autoscaffold's next-valid-site clearance change remains deferred until user review.

## ISSUE-168 — Attached Sweep appears as a separate helix block in cadnano (2026-11-03, FIXED; user review pending)

**Goal audit 2026-12-05 — CONTINUED-ROW FIX RECONFIRMED; USER REVIEW RETAINED. All eight continued-row cases passed within the 14-test cadnano run. Projection remains read-only and ambiguous/detached segments must remain distinct. MV-56 visual acceptance is not established by this unit run. The later autoscaffold dossier supersedes the earlier implementation-deferred wording without supplying the user’s editor approval.**
- Symptom: `test.nadoc` displays 20 helix rows although its ten extrusion helices continue through ten attached Sweep segments at bp 55→56.
- Cause: pathview layout equated one helix record with one display row; separate segment IDs became separate tracks and coaxial arcs.
- Fix: a read-only continued-row projection uses active Sweep attachment provenance or certified existing longitudinal connections. All native IDs, frames, features and molecular data remain intact. Picking/hover/nicks resolve the member by bp; selection, gutter reordering and painting address all appropriate members. Slice labels match the shared source row. Detached/ambiguous equal-cell segments remain separate.
- Verification: 12 focused unit checks and four real editor cases passed, including aligned rows, crossover placement, preserved coverage, history, undo/redo/reload, per-segment nicks and whole-row gutter moves. Full frontend: 9,609 passed / one skipped; smoke: 23 passed; lint passed. Read-only inspection of `test.nadoc` confirms 20 segment records map to ten rows at bp 0–231. Test artifacts cleaned.
- Review: MV-56; autoscaffold remains deferred until the user's editor review is complete.

## ISSUE-169 — Autoscaffold rejects end turns after bow normalization reduces staple clearance (2026-11-03, FIXED; user review pending)

**Goal audit 2026-12-05 — IMPLEMENTED CLEARANCE FIX; USER REVIEW STILL PENDING. The recorded native/browser/replay evidence supports checking final normalized clearance under the unchanged minimum; this audit did not rerun construction or routing. The heading’s user-review requirement is not cleared by automated results. Next review is the named near/far end-turn behavior and retained staples in the actual editor; no new molecular change or numerical constant is authorized.**
- Reproducer: `test.nadoc`, same-cell 56-bp extrusion plus Sweep to bp 231. Matched near selection chose −3 then normalized to −2, leaving only 2 bp to the staple beginning at 0.
- Candidate search now checks final normalized sites against the existing 3-bp minimum on both helices and tries the next outward legal site (−12 in this case). Far translation reserves clearance after left-partner normalization and advances all matched pairs together when needed. Local searches check clearance within their existing windows.
- Preserves crossover/nick rules, lattice tables, continuation bonds, staple strands, recorded history and transaction/extension guards. Regression includes public construction/routing and independent replay; real browser coverage is `frontend/e2e/autoscaffold_clearance.spec.js`.
- Validation: FAST 19,994 passed / 19 skipped; FULL deferred (no session). Focused clearance 10, continuations 25, seamed 8 passed / 2 skipped; actual browser routing/undo/redo/reload and visual review passed; lint passed. Two timing outliers passed below budget in isolation. Compact evidence and cleanup: `.development-artifacts/autoscaffold-clearance-20261103/validation.json`.

## ISSUE-170 — Selected internal crossover pairs block one another during drag (2026-11-03, FIXED)

**Goal audit 2026-12-05 — JOINT-DRAG FIX RECONFIRMED IN SOFTWARE. The four crossover-drag cases passed within the 14-test run, covering collective endpoint/occupancy behavior. Recorded public-command and browser replay evidence remains historical. Preserve atomic batch movement and existing lattice/bow constraints; no source design was mutated in this audit.**
- Reproducer: select the internal scaffold crossovers at 116/117 in `test.nadoc`, then drag to 127/128. Individual moves snap, but the selection does not.
- Cause: each crossover's candidate search used the other selected crossovers and their original domain intervals as stationary blockers before intersecting legal displacements.
- Fix: exclude all selected crossover slots from stationary occupancy, then validate all endpoint edits together. Shared domains move both endpoints; each ghost uses the same joint endpoint state and its actual domain track. Existing lattice/bow rules and the atomic recorded batch command are retained.
- Coverage: joint endpoint/occupancy unit tests (including 20 crossovers and reference overlays), browser canvas gestures against the existing fixture, and a public-command construction/batch-move/publish/reopen/independent-replay regression. Original `test.nadoc` is read-only. Main composition roots LOC delta: 0.

## ISSUE-171 — Agent publication audit cannot replay saved Main loadout state (2026-11-03, OPEN)

**Goal audit 2026-12-05 — ORDINARY JOURNAL IMPLEMENTED / PROTECTED-LOADOUT CONTRACT.**
Current document_operation_provenance.md confirms independent source/target replay,
saved-branch/revision checks and ordinary Main/loadout journaling. It now also documents
visible Document ops rows, superseding the intake statement that all UI exposure is
deferred. Protected simulation loadouts and unrecorded legacy wrappers remain uncertified;
annotations/visuals and animation remain deferred. Next: specify protected-branch provenance
and separately review any explicit legacy migration. Never invent historical initialization,
strip physical fields or bypass publication refusal.
- **November 3 implementation, scoped resolution:** ordinary newly recorded documents now retain a separate semantic operation journal. Main initialization occurs once; repeated autosaves add no operations or visible feature rows. Rename/metadata and loadout create/rename/select/delete use the real routes, including assembly part-loadout routes.
- The guard independently replays operation inputs, verifies every embedded branch including physical fields, and checks portable head/base revision receipts. Current/native metadata replay and document ownership are preserved through regeneration and branch navigation. No snapshot/import-root exception was introduced.
- Existing wrappers without recorded initialization are not retrospectively certified. Protected simulation loadouts still lack their dedicated contract and remain refused; ISSUE-171 stays open for those boundaries. UI exposure, annotation/view-volume operations and animation uses are explicitly deferred by the user. See [document provenance](docs/document_operation_provenance.md).

- Discovered during ISSUE-170 persistence verification: importing existing `workspace/test.nadoc`, executing the recorded batch move and verifying native history succeeds, but `scripts.agent_structure_guard.publish` refuses with `AGENT_PROCESS_REQUIRED: Unrecorded or irreproducible changes: active_loadout_id, loadouts`.
- The input already contains a Main loadout snapshot. The guard's structural comparison includes that state, whereas replay from its authoring commands does not reproduce it. No file was published, no loadout/history was stripped, and no guard was weakened.
- Follow-up: establish the truthful recorded loadout lifecycle at the publication/replay boundary. ISSUE-170's persistence regression instead builds a fresh design through public bundle/scaffold commands and passes the unchanged guard; it does not certify the original fixture for agent republication.

- **Integration review (November 3):** `project_revisions.refresh_active_revision` automatically creates the `main` / `Main` loadout during ordinary workspace persistence. `design_loadouts.encode_snapshot` retains its construction log but strips nested loadouts. This is not evidence of a molecular edit or a missing native CAD command.
- `part_history_contract.FIELD_ROLES` classifies loadouts, active/last-editable selection and atomistic references as physical state. Native CAD proof excludes that layer; the agent guard deliberately compares it. Neither `part_proof_commands` nor the feature registry records the loadout lifecycle. The create/rename/select/delete endpoints instead use ordinary state/branch replacement.
- **Development review required:** define a recorded document/loadout lifecycle for Save and explicit branch actions, including pinned branch inputs, active selection and portable revision references. Independently replay every retained branch and check its physical references; a branch snapshot is input to verification, never a replacement for construction. Protected simulation loadouts require their own provenance contract.
- Do not resolve this by excluding the physical fields, stripping the Main branch, copying it into the replay result, or adding a private diagnostic/import-root feature. Existing saved files cannot acquire invented past loadout actions. No geometry decision or molecular candidate promotion is needed; this is a document-provenance development task.
- The initial regression characterized the refusal before this implementation. It now verifies ordinary recorded Main persistence/publication; separate tests preserve refusal for unrecorded legacy wrappers and protected simulation branches. Validation evidence is recorded with the implementation result.

## ISSUE-98 — VR numeric popup buttons miss angled rays (2026-10-20)

**Goal audit 2026-12-05 — SOFTWARE CORRECTION RECORDED / HEADSET ACCEPTANCE.** Current
SidebarMenu::raySurfacePoint intersects raised controls at their controlDepth before falling
back to the base panel. That supports the general correction mechanism but is not a current
physical angled-ray acceptance test. Next review: open the applicable numeric popup in the
headset, approach above/below its drawn face, verify Cancel leaves value/frame untouched and
Apply changes exactly the requested value. MV-48 remains open; a direct action callback or
perpendicular ray alone is insufficient.

- [x] Reproduce against production `SidebarMenu::hit`: aim at the drawn popup face from above/below, then Cancel and Apply.
- [x] Match hit/control-observation depth to the rendered 0.070 panel-local face; prioritize generic numeric popup controls over disabled background rows.
- [ ] Physical headset verification after the user's current viewer session ends (MV-48).

Root cause: raised numeric controls used the base panel ray plane. Earlier tests aimed perpendicular rays or invoked Apply directly, masking parallax. Regression covers trajectory and generic numeric edits, unchanged frame/request on Cancel, and requested seek/value on Apply. Existing simulation tour now exercises Cancel before Apply.

## ISSUE-99 — Atomistic VR frame packing and repeated native style acknowledgement (2026-10-21)

**Goal audit 2026-12-05 — SOFTWARE CORRECTION RECORDED / PHYSICAL COMFORT.** Current main.js
still routes native representation acknowledgement through ensureRepresentation; the
representation switcher avoids reapplying an already settled representation. The tracked
cpd_vr_hitches_20261021.json explicitly excludes startup-confounded observations and leaves
MV-49 through-lens comfort unverified. Next: review continuity and remaining transport/GPU
limits with the existing workflow when that physical/CPD session is explicitly selected.
This audit only read existing records; it does not launch excluded CPD validation or certify
hitch-free playback.

- [x] Profile the completed CPD jobs and isolate resident 24HB playback from disk reads.
- [x] Cache immutable local vertex templates; pack current instance matrices/colors directly into Float32 buffers. Geometry, saved coordinates, visibility and material semantics remain unchanged.
- [x] Reproduce native lazy-style acknowledgement reapplying the desktop's settled representation, rebuilding geometry and pausing playback. Route this acknowledgement through `ensureRepresentation`; retain explicit forced rebuilds. The new regression failed before implementation.
- [x] Extend the registered playback benchmark to both 24HB jobs, remove setup request interception before measurement, and wait for native style preparation. Report delivered scene versions separately from headset submissions and browser endpoints.
- [ ] Physical through-lens comfort/continuity review: MV-49. Large-scene GPU and transport limits remain; no claim of hitch-free playback.

Evidence and final validation: `docs/audits/cpd_vr_hitches_20261021.json`, `docs/vr_cpd_playback.md`. Main.js task delta: 0 lines (one thin call replacement).

## ISSUE-100 — Overhang menu test leaves deferred bindings after jsdom teardown (2026-10-21)

**Goal audit 2026-12-05 — TEST TEARDOWN FIX CONFIRMED BY SOURCE. Current overhang orientation tests await deferred binding and dispatch Escape before DOM teardown. The tracked October 21 audit exists; its full frontend result is historical. Runtime menu code is outside this test-only correction. Reopen with post-suite uncaught output rather than treating passing assertions alone as clean shutdown.**

- [x] Full frontend run: all 8,384 assertions passed, then a `document is not defined` uncaught exception originated from the unchanged overhang-orientation menu test.
- [x] Test cleanup now drains the zero-delay binding and dispatches Escape through the normal menu lifecycle before removing DOM. Runtime context-menu code is unchanged.
- Validation is recorded with ISSUE-99 in `docs/audits/cpd_vr_hitches_20261021.json`.

## ISSUE-101 — Repeated atomistic snapshot rebuild/transfer (2026-10-21)

**Goal audit 2026-12-05 — IMPLEMENTED TRANSPORT / HEADSET ACCEPTANCE.** The tracked
vr_transform_stream_20261021.json and vr_cpd_playback.md describe lossless absolute
transforms, base validation and retained geometry buffers, while explicitly preserving
large-model GPU limits and no physical comfort claim. Next: review current end-to-end
scene-delivery versus headset-submission cadence and MV-50 through-lens continuity; do not
infer it from publication acknowledgements. Read-only historical audit only, with no new CPD
or native session.

- [x] Negotiate lossless absolute transform packets with legacy fallback and immutable full-base validation.
- [x] Preserve mesh/index/group buffers; alternate fenced instance buffers under the unchanged staging budget.
- [x] Verify exact frontend encoding, backend rotation, native CPU/GPU bytes, rendered pixels and replacement-base rejection.
- [x] Compare resident CPD/24HB playback and retain failed attempts in `docs/audits/vr_transform_stream_20261021.json`.
- [ ] Physical headset continuity/comfort: MV-50. Large-scene GPU limits and publication boundary stalls remain.

Main.js task delta: zero. No topology, source-coordinate or geometry-authority changes.

## ISSUE-102 — Per-vector stream-read overhead in native transform decoding (2026-10-21)

**Goal audit 2026-12-05 — BOUNDED DECODER OPTIMIZATION RETAINED; PHYSICAL REVIEW OPEN. The tracked final-pass JSON documents up to 1024 instances per read using 48 KiB scratch with exact ordering/finite checks/arithmetic retained. End-to-end improvement and scene medians are historical measurements, not a new native benchmark. MV-50 physical review remains; no CPD repeat, viewer or headset run occurred.**

- [x] Compare original scalar decode with bounded block reads, retaining exact matrix bytes and arithmetic.
- [x] Validate block boundaries, truncation/nonfinite late blocks and production GL pixel/buffer parity.
- [x] Measure 24HB P1 end-to-end: native preparation improves ~12%; scene medians unchanged. Decoder-only tuning has diminishing returns.
- Long CPD repeat and cleanup: `docs/audits/vr_final_pass_20261021.json`. Physical review remains MV-50. Main.js task delta: zero.


## ISSUE-103 — Dense trajectory sphere meshes dominate large-model GPU work (2026-10-21)

**Goal audit 2026-12-05 — DEVELOPMENT PROPOSAL / RENDERING FIDELITY REVIEW.** The tracked
vr_gpu_20261021.json limits its evidence to offline both-eye mesh rendering, and
vr_cpd_playback.md still describes analytic sphere rendering as the next target. Existing
ray/capsule picking is not an analytic display renderer. Next: scope a renderer with exact
centers/radii/colors and stereo, clipping, inside-camera, depth, bond-occlusion and fallback
validation before runtime performance claims. Group-size sweeps did not establish a
consistent win; do not silently reduce tessellation or promote the rejected culling variant.

- [x] Reproduce 24HB P1 ball-and-stick/VDW and preserve source-job fingerprints.
- [x] Add guarded, version-matched native-oriented offline inputs and exact-pixel
  group sweeps to the registered playback workflow. Reject blank comparisons.
- [x] Exclude the initial unrotated export; actual-eye inspection detected wrong
  framing. Correct export with the production backend camera rotation.
- [x] Evaluate 1/2/4/8/16/32/64 groups twice per style; no consistent improvement.
  Culling is faster but fails exact depth/color equivalence, so it remains offline.
- [ ] Implement and qualify explicit analytic sphere rendering with unchanged
  simulated centers/radii and correct stereo, clipping, depth and bond occlusion.

This initial investigation made no production GPU change or new through-lens claim.
The compact-buffer follow-up is ISSUE-104. Initial audit:
docs/audits/vr_gpu_20261021.json. Main.js task LOC delta: 0.


## ISSUE-104 — Burst-prone Smooth playback and repeated GPU attributes (2026-10-21)

**Goal audit 2026-12-05 — PARTIAL PERFORMANCE FIX / RESIDUAL STALLS AND HEADSET REVIEW.**
The tracked vr_gpu_iterations_20261021.json retains >200 ms scene gaps and an earlier ~1 s
publication gap, with explicit limits on attributing upstream/queue delay to GPU.
vr_cpd_playback.md records the later GC isolation while still declining
seamless-motion/comfort claims. Next: instrument remaining browser encoding, queue and
publication intervals separately from native scene presentation, then perform MV-51 physical
review in an explicitly selected session. Retain raw 12 Hz source sampling and the current
Smooth policy; no CPD validation or runtime alteration in this audit.

- [x] Start Smooth pacing after pair preparation, stretch transitions to at least
  250 ms, and wait for busy publication without catch-up skipping.
- [x] Keep raw saved-frame 12 Hz and source coordinates unchanged.
- [x] Add bounded exact compact sphere/bond-group vertices with original-buffer
  fallback; leave index-size/order experiments offline.
- [x] Exercise all four CPD isomers in three atomistic representations.
- [x] Isolate a pre-handler publication stall to 149.6 ms full-heap GC and add a
  dedicated startup factory that excludes the permanent import graph from later
  collections. Dynamic cycles remain collectible. Long-window upload maxima
  improve 160.8→31.8 ms raw and 58.8→26.7 ms Smooth.
- [ ] Resolve remaining browser encoding/scheduling outliers and physically
  assess continuity. Older 929/361/147 ms uploads lacked GC instrumentation;
  do not attribute every historical outlier retrospectively.
- [ ] Physical headset continuity/comfort: MV-51. Large sphere meshes remain a
  substantial GPU workload; this does not claim perfectly seamless rendering.

Evidence: `docs/audits/vr_gpu_iterations_20261021.json`. Main.js task LOC delta: 0.


## ISSUE-105 — Close Session smoke leaves operation-progress overlay visible (2026-10-27)

**Core-fix pass 2026-12-05 — FIXED.** Document reset retires document-owned progress immediately, including completed requests awaiting minimum-visible timers and in-flight mutations, without aborting mutations or hiding independent owners. Real Close Session browser coverage passes with held geometry and a late roll response. See `issues_fix_log.md` for validation.

**Goal audit 2026-12-05 — OPEN — INTERMITTENT CLOSE-SESSION CLEANUP / APP REPRODUCTION. The actual smoke test still asserts that #op-progress loses visible after closing a loaded document; current progress UI tracks concurrent owners. Later unrelated smoke passes do not identify the root cause or prove this intermittent report resolved. Next action is the isolated Close Session case with progress-token acquisition/release diagnostics and document-reset timing; do not blindly hide all owners or attribute it to the inventory menu. No browser reproduction was run in this batch.**

- Status: open; observed during Nanobase inventory validation outside the feature workflow.
- Repro: `just smoke`, `frontend/e2e/smoke.spec.js` test “Close Session from a loaded
  design tears down cleanly”. At line 357, `#op-progress` retains class `visible`.
- Result: 22 other smoke tests passed; inventory and Image evaluation browser exercises passed.
- Evidence: Archive `runtime/development-artifacts/nanobase-inventory/smoke.log`.
- Root cause uninvestigated; no claim that the menu change caused it. Preserve the existing
  regression test and investigate cancellation/progress cleanup separately.

## ISSUE-106 — Figure detector misses verified diagrams and can identify grids as routing (2026-10-27)

**Goal audit 2026-12-05 — RECONSTRUCTION RESEARCH / COVERAGE AND FALSE POSITIVES.** Current
image_evaluation.py still states embedded raster routing is unsupported by its vector
detector. Separate publication_raster_tracing helpers do not establish that the
article-screening endpoint supports automatic raster reconstruction. Next: recover the
21-record evaluation, maintain grid/plot negatives and verified routing positives, and
qualify source registration/direction/nicks/indels before publication. Do not equate
detected crossover-like pixels with authored connectivity or certify an unsupported native
reconstruction.

- Open. All 21 verified Nanobase figure records evaluated: only 3 yield candidates.
  Fourteen records have raster routing, which the current vector-only detector cannot trace.
- Rotation/4× normalization of List ring/dumbbell figures produces tens of thousands of
  apparent crossovers from grids. These experimental hypotheses are rejected, not promoted.
- Evidence: Archive `runtime/development-artifacts/nanobase-reconstruction-20261027/`
  `evaluation/summary.json` and `normalization-summary.json`. Application detector unchanged.
- Stage-two prototype preserves primitive evidence and requires explicit registration,
  reviewed direction/nicks/indels; no claim of automatic reconstruction accuracy.

## ISSUE-107 — NADOC caDNAno-to-oxDNA geometry differs from converter-matched deposited starts (2026-10-27)

**Goal audit 2026-12-05 — SCIENTIFIC COMPARISON / NO ROOT CAUSE ESTABLISHED.** The recorded
trial comparison excludes loop-copy alignment and one deposited start has nonzero simulation
time. These are material comparison limits, not proof that either exporter is physically
wrong. Next: recover exact source/config/converter hashes, qualify directed mapping
including loop copies and compare positions/orientations in a shared frame before proposing
placement changes. No converter rerun, external retrieval, simulation or geometry promotion
here; native provenance and molecular authorization remain independent requirements.

- Open investigation; no production geometry modification authorized or made.
- Ten native-file trials: equal particle counts/strand-length multisets and zero mismatches
  on tested single-copy address-mapped directed neighbors. Loop-copy alignment excluded.
- Proper rigid alignment to tacoxDNA b8a1706d yields position RMSD 0.66–16.20 nm;
  nine trials have median a3 deviations about 175–180 degrees, one about 18 degrees.
- Nine deposited starts (eight records) reproduce fresh tacoxDNA positions/orientations to
  numerical precision; the tenth (record35) has nonzero simulation time despite its label.
- Evidence: Archive `nanobase-reconstruction-20261027/export-comparison.json`, exported
  configurations, source hashes/manifests, converter logs. These comparisons do not prove
  a root cause or simulation failure. Preserve direction/placement authorization gates.

## ISSUE-108 — oxDNA nucleotide walk omitted forced-ligation inserts (2026-10-28)

**Goal audit 2026-12-05 — EXPORT WALK FIX RETAINED. Current oxDNA exporter indexes forced ligations as part of insertion handling, consistent with the recorded full directed-endpoint correction. The six-case and native sequence/backbone verification below are historical, not a new simulation/export run. Preserve unique particle keys and crossover ownership; no placement formula or sequence was changed by this audit.**

- [x] Fixed. Gerling Fig.S1's saved design contains forced ligations carrying TT;
  the canonical exporter emitted only inserts belonging to crossover records,
  shortening published staples despite the insert sequence remaining in the file.
- Match each forced ligation to its full directed consecutive-domain endpoints;
  emit its bases through the existing insertion walk. Covers same-helix and
  unequal-BP joins and preserves crossover ownership/unique particle keys.
- Six focused regression cases pass; three reproduced missing bases before the
  fix. Existing crossover/terminal-insert checks:48 passed,6 skipped. Both corrected
  Gerling variants pass full native sequence and reciprocal-backbone verification.
- No atom-placement formula, molecular phase constant, or simulation was changed.

## ISSUE-109 — Linker authority test triggers persistent placement review (2026-11-02)

**Goal audit 2026-12-05 — ACKNOWLEDGED INCIDENT FIX RETAINED; NO NEW GLOBAL CLEAR CLAIM. The portable review for 20261103T064355-2dbec3347e96 is present and records absent-boundary decorative connector suppression with unchanged native inputs. It explicitly excludes physical-headset and new molecular-placement comparison. This audit did not acknowledge another incident or run the current global audit check; the historical clear result must not be reported as present global state.**

- [x] Resolved 2026-11-03 after user-authorized review. October 29 commit
  `9cbbf654` reused zero-scale DS connector meshes for playback, including when
  native bridge boundary records were absent. The original absence assertion
  remained valid; the placeholder also entered connector picking candidates.
- `_makeDsLinkerMeshes` now waits independently for each side's native boundary.
  Collapsed connectors backed by real native records still expand during playback.
  No nucleotide coordinates, placement constants or geometry goldens changed.
- Original regression retained; added partial/full/cleared rebuild, exact endpoint,
  input immutability and missing-bridge picking checks. 53 focused frontend tests
  and 90 native full/slab/API/history/VR placement tests passed before acknowledgement.
- Explicit review recorded for incident `20261103T064355-2dbec3347e96`;
  `python3 -m tools.native_placement_audit check` reports clear. Immutable original
  evidence retained; portable acknowledgement is in `tools/native_placement_audit/reviews/`.

## ISSUE-110 — [x] Trajectory buffer expectation differs from actual fill (2026-11-02)

**Audit 2026-12-05 — RESOLVED.** The current regression explicitly accounts for 12-byte
Float32 frames: the 8-frame seed plus four 16-frame pages retain 72 frames within 900 bytes.
It also verifies exact requested-frame availability, eviction and the byte ceiling. All
eight `frontend/src/scene/trajectory_stream.test.js` cases pass on this audit. The old
24-frame expectation was stale; this does not claim unlimited trajectory buffering.
Historical intake below is retained; superseded status statements do not override this
audit.

- [ ] Open. `just test-frontend` failed `trajectory_stream.test.js:108`: expected
  buffered 24, received 72, with limited=true and complete=false.
- Found during YggDNAsil validation; no trajectory code changed. Root cause and
  intended fill behavior require investigation. Existing test is the repro.


## ISSUE-172 — Master relaxation bypasses replayable import history (2026-11-03, FIXED)

**Goal audit 2026-12-05 — REPLAYABLE RELAXATION INTEGRATION RETAINED. The tracked November 3 integration audit records private-session Make Cluster/Move/Rotate publication, independent proof and optional-import save/reopen acceptance. Unsupported fits preserve the import and explanation; numerical fitting alone is not authoring history. No optimizer, import, molecular structure or replay was executed by this audit. Reopen with pinned import identity and exact failing recorded step if it recurs.**

- [x] Merge integration reproduced two missing scadnano relaxation responses: the
  replayable import returned before the newly added option ran. The new manual
  action also used an unregistered snapshot operation on native recipes.
- Preserve the pinned import and execute fitted poses through recorded Make Cluster
  and Move/Rotate commands in a private session, then independently verify before
  publication. Native manual relaxation commits once with undo/redo and rejects a
  changed source; unsupported import fits keep the original import and explanation.
- Geometry equality against the fit, independent replay, failure atomicity and
  native undo/redo are covered. Real-browser optional import/save/reopen replay
  passes. The optimizer and molecular placement constants are unchanged.
- Validation and cleanup: [final master integration audit](docs/audits/feature_history_merge_20261103.md).

## ISSUE-178 — Autostaple shadows source cells after sweep continuation (2026-11-04, FIXED)

**Goal audit 2026-12-05 — FRAME-SCOPED ROUTING FIX RETAINED; NESTED TEST RACE FIXED IN THIS AUDIT. The historical routing/replay result remains bounded to recorded frame-scoped semantics; original loadout provenance refusal is not cleared. Current tour tests still patched shared subprocess.Popen, matching the nested November 5 race. Added a module-local subprocess namespace and an assertion that the global launcher remains unchanged; all 55 tour tests passed (4.77 s), without launching VR. Nested capture-budget observations remain intermittent safe refusals, not permission to raise limits; retain failing order/timing if they recur.**

`workspace/test.nadoc` has two lattice frames with the same ten cells. The saved
full-autostaple placed 193 staple crossovers in the sweep and zero in the source
bundle, leaving its ten staples as straight 56-nt strands. `all_valid_crossover_sites`
used a global `(row, col) → helix` dictionary; later sweep helices replaced source
helices. Frame-qualified lookup now retains all segments and respects their bp
coverage. Both full-autostaple and standalone auto-crossover record the new
`frame_scoped_crossovers` semantics; missing historical parameters retain legacy
lookup for independent replay. Recorded sweep regression: both frames routed,
order-independent candidates, no cross-frame candidates, guarded save/reopen/replay.
The user's original file is unchanged. Its independent publication audit separately
fails on unreplayed loadout fields (`AGENT_PROCESS_REQUIRED`); no derived copy of
that file was published.

### 2026-11-05 — FAST VR-tour subprocess mock interference

During folding-order regression validation, the ligate/validate case in
`test_vr_tours.py::test_ligation_tour_launches_isolated_workflow` read a
`backend.core.trajectory_precompute` command from its global `subprocess.Popen`
mock instead of the expected tour command. Captured traceback shows the background
precompute worker entering that mock. Exact isolated retry passed (0.04 s call).
This is an observed suite-isolation race, not an autostaple failure; no VR or
trajectory behavior changed. Compact evidence: `.development-artifacts/folding-routing-validation.json`.

### Scaffold sequence scope validation — regression observations

- `tests/test_aptamer_history.py::test_import_delete_handles_dependent_moves_and_independent_imports`
  returned HTTP 413, “Part verification capture budget exceeded”, in the FAST run.
  Exact isolated retry passed (0.37 s call). No capture budgets or aptamer code changed.
- Annotation box validation repeated the same HTTP 413 capture-budget symptom in
  `test_move_rotate_edit_delete_and_revert_preserve_native_sites`. Its isolated retry
  passed (0.62 s); no verification limits or aptamer code changed. Evidence:
  `.development-artifacts/annotation-box-controls/validation.json`.
- Read-only audit of the existing `workspace/test.nadoc` reports
  `AGENT_PROCESS_REQUIRED` for `active_loadout_id`, `last_editable_loadout_id`, and
  `loadouts`. The same mismatch occurs before scoped sequence assignment; no
  derived file was published. Native scope fixtures independently replay correctly.

Evidence: `.development-artifacts/scaffold-sequence-scope-validation.json`.


## ISSUE-179 — Live oxDNA intermittently stalls despite smooth playback (2026-11-09)

**Deeper follow-up 2026-12-05 — MIXED — SNAPSHOT FAILURE DIAGNOSTICS FIXED.** The producer already retained the last valid frame identity on capture failure, but the UI ignored its error and reported healthy Live status; successful captures also retained the stale error indefinitely. The worker now clears capture errors on success; the UI reports snapshot unavailable/retrying and resumes normal presentation after recovery. The fake-engine capture regression, 38 controller tests and real-display browser error/recovery check pass. Native slow-producer/transport acceptance still needs a matched job trace; no new scientific run was launched.

**Core-fix pass 2026-12-05 — MIXED.** Live playback no longer caps measured producer cadence at two seconds. The first interval initializes cadence, later intervals smooth it. A steady three-second producer regression runs 120 simulated seconds without underruns. Playback/controller and real display checks with intercepted frames pass; no new native simulation was run, so MV-59 remains unqualified. See `issues_fix_log.md` for validation.

**Goal audit 2026-12-05 — LIVE SOFTWARE FIX RETAINED; MV-59 VISUAL CONFIRMATION OPEN. Current Live adoption uses frame identity (with burst fallback), consistent with the atomic snapshot/queued-playback correction. Deterministic capture/jitter results below remain historical; this batch ran no native simulation or new playback checks. Next acceptance must observe native Live timing/queue behavior and distinguish source, network and render stalls using the existing diagnostics.**

- **Status:** fixed in code; native-simulation visual confirmation remains MV-59.
- **Cause:** burst count advanced before captured positions were published. Polls
  during capture could tag old positions with the new count and cause the browser
  to discard the actual new snapshot as a duplicate. A single spline-lookahead
  frame provided no jitter reserve. Response-relative polling added request time
  to every interval; allocation-heavy curve preparation ran at render boundaries,
  and live subframes repeatedly performed display ownership cleanup. Live also
  lacked the foreground lease that pauses competing trajectory-cache backfill.
- **Change:** atomically publish frame ID/count/positions; expose burst/capture/age
  timing. Fill/refill four queued frames, cap the queue at eight, preserve spline
  knots, smooth arrival cadence, prepare cached packed curves ahead, poll at a
  start-to-start cadence, perform ownership cleanup only on entering Live, and
  hold the existing foreground-work lease until engine teardown.
- **Evidence:** deterministic blocked-capture regression; slow-request single-flight
  test; jitter-buffer, bounded-queue and interpolation tests. Popup Timing details
  expose remaining source/network/render stalls instead of guessing their cause.
  No native simulation settings, molecular coordinates or topology are authored.


## Zoom volume persistence and animation output (2026-11-10)

**Goal audit 2026-12-05 — ZOOM PERSISTENCE/COMPOSITION FIX RETAINED; BROAD DEBT SEPARATE. Recorded browser evidence covers stable display-only definitions, fullscreen placement and exported inset pixels. This batch did not rerun save/export or author a document. Preserve serialized request ownership and distinguish the separate smoke progress/assembly setup failures from zoom functionality. Reopen with the exact part/assembly identity, inset ID and saved/frame state if persistence or composition regresses.**

- [x] Per-entry +/- magnification was camera-local, zoom definitions disappeared
  on document reload, and video export copied the main canvas without inset canvases.
  Fullscreen presentation excluded overlays appended outside its viewport subtree.
- User-requested correction: persist complete display-only inset definitions and
  stable IDs in parts/assemblies; retain magnification through previews/playback;
  compose ready insets into editor and photo animation frames; host DOM overlays
  beneath the fullscreen viewport. Serialized writes protect rapid clicks against
  stale full-document responses. Zoom remains adjustable during inset rebuilds.
- Browser regressions verify independent lenses/limits, saved zoom, keyframe preview,
  fullscreen hit testing and rendered export pixels. Evidence and remaining broad
  validation debt: `.development-artifacts/zoom-volume-persistence/validation.json`.

## MAGICDNA-SCAFFOLD-POINTER-20261126 — [x] Native crossover predecessor corruption

**Goal audit 2026-12-05 — EXACT-ANCHOR INTERCHANGE FIX CONFIRMED BY SOURCE. Current prepare_matlab patch writes the prior-pointer row before advancing Z0, matching the recorded native reciprocity failure. Historical MATLAB exports and upstream Hinge.mat restoration remain the acceptance evidence; no MATLAB/native export or source download ran. Preserve directed edge verification and avoid interpreting this pointer fix as a geometry change.**

Native MagicDNA 2 `ConvertScafSQ/HC` assigned the current bp to `Z0` before
writing the preceding nucleotide pointer at each crossover. Actual native exports
failed reciprocity (6HB: helix 1, bp 16). The reproducible exact-anchor patch in
`tools/magicdna/prepare_matlab.py` preserves the previous bp until the pointer is
written. Native MATLAB re-export now matches every directed site/edge for both
6HB and 3×6 bundles. No geometry algorithm was changed. The package also omitted
its default `Previous Mechanism/Hinge.mat`; restoring the existing upstream
example fixes GUI startup. Details: `docs/magicdna_interchange.md`.

## JOIN-CORNER-AUTOROUTE-20261128 — [ ] Seamless routing after a whole-face Join

**Goal audit 2026-12-05 — ACTIONABLE ROUTING / DISTINCT FROM END-TO-SIDE.** Current
tests/test_join_corner.py still expects Routing would change forced ligation and exact
source preservation. corner_scaffold_policy.native_corner_links explicitly excludes
mode=free, so ISSUE-323 End-to-side seam discovery does not establish closure for this
whole-face free Join. Next: preserve exact authored seam ownership in the supported
whole-face routing contract, with versioned replay and an exact failure-to-success
regression. Joining already-routed bundles remains a separate deferred policy decision; no
topology interpretation or guard weakening is authorized by this audit.

- Reproduction: Extrude two square 4HB precursors, Bevel their end faces, apply
  Corner-style Join, then run seamless autoscaffold. Covered by
  `tests/test_join_corner.py::test_whole_face_join_and_replay` for both cut sides.
- The seamless router proposes changed forced-ligation seam records; the existing
  routing-integrity guard rejects the route and retains the exact original design.
  Join creation, independent replay and undo/redo work. This is not a successful
  Join → autoscaffold workflow, and the guard must not be weakened to claim one.
- Remaining work: seam-preserving autorouting and a separate policy for joining
  already autoscaffolded bundles. User explicitly deferred the latter guards.
  Native molecular placement and helix-phase constants are unchanged.

## CORNER-FAST-FIT-20261128 — [~] Faster placement requires whole-model rejection and cold-operation qualification

**Goal audit 2026-12-05 — PERFORMANCE TARGET OPEN / CANDIDATE REVIEW.**
docs/corner_cold_load_performance.md still states the five-second cold target is unmet;
recorded full calculations are approximately 13-22 seconds, and corner-fast-fit candidate
evidence is present locally. Persistent cache reuse is a warm-load improvement, not
cold-operation qualification. Next: separately review candidate geometry/whole-model vetoes,
straight-projection failures and complete-operation cold timing. No candidate promotion,
golden update or new geometry comparison was performed. This shares the projection failure
family with CORNER-SQUARE-PROJECTION but is not a duplicate of its performance scope.

- Target: all relevant Corner operations below five seconds from a cold start.
  Current production still misses this target; atom-build timing alone is not
  an end-to-end result.
- A nonplanar analytic seed plus local early-stop screen is implemented only in
  the read-only Review Corner Placement path. Native honeycomb phases 73 and
  75 bp introduced ring piercings despite acceptable bond lengths and no severe
  contacts. The unguarded candidate is rejected for production.
- A screened profile adds an independent whole-model veto and retains exact
  Current placement whenever the trial contains a ring piercing, severe contact,
  nonfinite coordinate or out-of-envelope flexible backbone bond. It remains a
  review candidate pending demonstrated authorization. All 53 posed phase cases
  now replay and pass final screens; 10 retain Current on veto. Sixteen native
  operations fail straight-display construction, so the complete-operation gate
  remains open.
- The existing native command also fails to finish the straight display in
  some phases (reproduced at HC 64 and 68 bp):
  `crossover_extra_base_frame` divides by a zero norm; the local environment
  then rejects nonfinite coordinates. Authoring has already been recorded before
  response generation fails. Do not label these operations successful based on
  posed-model results alone. No production geometry repair is included here.
- The larger `corner_test` full A/B evidence exceeds the review's 64 MiB output
  budget. No oversized or truncated review was delivered. This is separate from
  ordinary compact display persistence.
- Code, measurements and reproduction: `docs/corner_cold_load_performance.md`.
  Local evidence: `.development-artifacts/corner-fast-fit/`. No simulation run,
  part publication, geometry golden update or production fitter change.


## CORNER-PATTERN-FIT-20261128 — [ ] Patterned Corner inserts bypass specialized recognition

**Goal audit 2026-12-05 — MOLECULAR REVIEW / PROVIDER OWNERSHIP.** Current
corner_insert_links still requires an operation-owned :seam: prefix and 24-hex suffix; it
does not resolve ordinary remapped pattern ownership. The local corner-scaling
results/summary are present. Replaying a pattern does not prove copied atoms use the same
provider. Next: recover copied-seam lineage and compare exact original/copy placement using
a compliant review process before changing dispatch. No blanket prefix relaxation, new
geometry or production provider change in this audit.

During the requested cross-section benchmark, the unchanged
`workspace/corner_test.nadoc` contains 72 forced seam links with 200 inserted
bases. `corner_insert_links` recognizes only the original 36 links / 100 bases;
the Linear pattern copy has ordinary remapped connection IDs, which fail the
recorded Corner operation-prefix/`:seam:` recognition. `atomistic.py` excludes
only recognized IDs from the generic insert path. The copied half therefore
does not use the same specialized Corner placement path as the original.

This is a separate confound from cross-section scaling and requires an explicit
placement/provenance review before changing dispatch. No geometry change is
included in the benchmark. Native source history independently replays; replay
alone does not establish equivalent placement of patterned seam atoms. Evidence:
`.development-artifacts/corner-scaling/` and `scripts/benchmark_corner_cross_section.py`.

## CORNER-SQUARE-PROJECTION-20261128 — [ ] Square Corner Straight projection can contain non-finite atoms

**Goal audit 2026-12-05 — MOLECULAR REVIEW / COMPLETE-OPERATION FAILURE.** Current
crossover_extra_base_frame has bow/cross-product fallbacks but still divides by norm_y after
the second cross; a zero line direction is not established as safe. This source inspection
is not a rerun of the failing square commands. scripts/study_square_corner_units.py remains
available. Next: isolate the exact degenerate input and qualify both authoring and response
generation, preserving native placement until an authorized candidate is demonstrated. Do
not silently choose a new molecular frame or count a committed mutation with a failed
response as success.

The square template study reproduced a native direct-create response failure for
16 helices, 203 bp, 90° Corner: 2 rows × 8 columns at direction 0°/bp101 and
direction 90°/bp100 or bp101. `atomistic_helpers.py` divides by a zero frame-normal
length during Straight projection reconstruction; `LocalEnvironment` subsequently
rejects non-finite coordinates. The authoring mutation precedes this response
failure, so a successful topology commit alone cannot count as a successful tool
operation. No failed design was published and no geometry workaround was applied.
The delivered controls use direction 0°/bp100, with 2×8 and 8×2 lattice occupancy;
both complete native reconstruction and independently replay. Reproduce with
`scripts/study_square_corner_units.py --direction 0 --position 101`, or
`--direction 90 --position 100`. Same failure family as the earlier phase sweep.

## ISSUE-278 — [x] Pending Corner search with no placement broke status polling (2026-11-28)

**Goal audit 2026-12-05 — NULL-GEOMETRY RESPONSE FIX RETAINED FROM RECORDED REGRESSIONS. The two documented status cases distinguish absent geometry from retained provisional placement; this batch did not rerun the background search or app check. No molecular fitting or validation changes are implied. Reopen with the actual pending worker payload and status response if polling fails before placement exists.**

The background Corner worker can persist `geometry: null` while an off-table fit
has not produced a placement. The status route unpacked that value as a mapping,
returning HTTP 500 during the search. The 2x3, 82-degree running-app check caught
this through its console-error gate; the worker itself still finished screening.

Status now omits absent geometry and leaves the existing provisional scene intact.
Regression tests cover both null geometry and a retained provisional placement.
The exact-lookup case did not encounter this intermediate state. This is a fix to
response construction, with no topology, molecular placement or validation changes.

## ISSUE-265 — D014 length-only image screen includes scaffold strokes (2026-11-26)

**Goal audit 2026-12-05 — PARTIAL — IMAGE SCREENING FIX; RASTER ROUTING REVIEW OPEN. Current anchor mapping admits classified staple traces and counts excluded scaffold paths instead of reverting to unclassified strokes. The three source matches remain rejected scaffold evidence, not candidate staple placements. Ambiguous junctions/endpoints remain unresolved; next work needs supported continuity/endpoints rather than hue-only topology. No source image reinterpretation or native structure generation occurred.**

- **Status:** fixed for scaffold/staple screening and conservative connected tracing.
  Full raster routing remains incomplete at ambiguous junctions and endpoints.
- **Reproduction:** inspect the three image-span matches for core p49-r230 in
  `.development-artifacts/d014-stable-anchors/image-mapping-report.json` against
  source supplement page 45 (Figure 31).
- **Observed:** all three are blue scaffold strokes, at visible helices 80, 89
  and 0. They are not established placements of the cyl_lip/Pal staple core.
- **Cause:** `publication_anchor_image_mapping.py` screens horizontal chromatic
  spans by length without scaffold/staple lane classification or whole-strand
  endpoint/crossover identity. Its machine-readable result says length-only;
  the earlier narrative overstated these as plausible placement alternatives.
- **Fix:** paired-lane/color-phase classification plus visible-composition pixel
  tracing; only classified staple domains with supported color continuity reach
  sequence matching. Distinct-color straight crossings can continue; same-color
  junctions and gaps remain explicit. Tests reject all three measured source
  false positives and retain blue staples. No topology is inferred from hue alone.
- **Evidence:** `.development-artifacts/d014-alignment-review/alignment-issue.png`
  and `review.json`. No native structure was generated.

## ISSUE-266 — Pattern browser checks click a cluster colour control (2026-11-27, FIXED)

**Goal audit 2026-12-05 — BROWSER TEST TARGET FIX CONFIRMED BY SOURCE. Current linear-pattern browser selection clicks the row at x=10/y=12, avoiding the color control while retaining real input. The historical circular/viewport checks support the bounded harness correction; no fresh browser was launched. A failed test should retain canonical selection and hit target before blaming pattern authoring.**

The part linear-pattern and circular-confirm checks clicked the centre of the
cluster row. With the current sidebar width that point hits the colour button,
which deliberately stops selection propagation; the tool correctly remains in
"Select a cluster" with empty canonical selection. The real viewport-picking
circular-axis check passes. Target the row's left selection area explicitly;
retain real mouse input and all preview, construction, history and undo assertions.

## ISSUE-267 — Part autosave invalidates an unchanged pattern draft (2026-11-27)

**Goal audit 2026-12-05 — ACTIONABLE EDITOR LIFECYCLE / SOURCE GUARD RETAINED.** The
existing report concerns a part draft opened before a later autosave revision, not assembly
pattern refresh. Earlier Extrude save coordination shows a relevant existing mechanism but
is not proof it is wired into both pattern panels. Next: inspect linear/circular draft
lifetimes and reproduce autosave during an open draft; reuse appropriate coordination and
preserve revision/session refusal for actual edits. Waiting for a prior autosave in the
fixture is only setup containment, not a production fix. No guard weakened.

Open: the existing part `save-workspace` path increments the design revision;
metadata polling advances the frontend watermark without replacing the displayed
source object. A linear-pattern draft captured at revision 12 is then refused
at Confirm after autosave advances it to 13, despite unchanged topology/geometry.
Reproduced by the part linear-pattern browser check after creating seven source
clusters. The strict source-bound guard is retained; broad persistence/concurrency
semantics are outside whole-origami assembly pattern authoring. The browser fixture
now waits for its preceding autosave before opening a draft. Assembly patterns
refresh their authoritative context at open and retain revision/history guards.

## ISSUE-268 — Assembly exit smoke setup times out scanning thin rods (2026-11-27)

**Goal audit 2026-12-05 — ACTIONABLE BROWSER HARNESS / CANONICAL SCAN INVESTIGATION.**
Current assemblyInstanceCandidates performs roughly 3,300 in-page raycasts over a fine grid;
its comment that density is free is not performance evidence. assembly_exit_cleanup still
invokes the full loadAssemblyWithParts path before the exit it intends to test. Next: use a
genuine rendering-readiness prerequisite for exit cleanup and retain raycast/picking
coverage in tests that actually need it. Reproduce current setup timing and verify real
exit/console cleanup with the unchanged timeout. Link repeated Nov 25–28 observations here;
retain other setup stages and workspace teardown as separate defects.

Open: `assembly_exit_cleanup.spec.js` exhausts its 60-second timeout in
`scene_harness.assemblyInstanceCandidates` / `_enterAssemblyAndFrame`, before the
exit action. Reproduced both in `just smoke` and alone with one worker in an
explicit isolated workspace. The new assembly-pattern workflow enters, renders,
creates/edits patterns, undoes/redoes, and exports/reloads successfully. The exit
check needs a rendering-readiness prerequisite instead of unrelated raycast/framing
setup; no timeout increase or test guard bypass was applied. The other 26 smoke
checks passed (two experimental autostaple cases skipped).

## MERGE-20261127 — Corner reference-coordinate baseline failures

**Goal audit 2026-12-05 — OPEN — BASELINE GEOMETRY REVIEW. Four approved-coordinate failures reproduced on both integration and baseline according to the retained evidence; unrelated suite passes do not clear them. No coordinate reference, tolerance or molecular file was altered. Next review must bind the current native inputs/output deltas to the approved reference and establish authorization before any molecular correction; no numerical revalidation was run here.**

During worktree synchronization, all four approved-coordinate cases in
`tests/test_corner_seam_placement.py` failed on both the integrated worktree
and isolated baseline `3853b8f7` (before the remaining-worktree snapshot).
Both runs passed the other two scope/override tests. No geometry references,
assertion tolerances or molecular documents were changed to clear these failures.
The integrated assembly-pattern backend tests, 182 focused frontend tests and
terminal-T, forced-TT and extension-plane motif suites passed.

## HINGE-FLEX-MARKS-20261129 — [ ] Autoscaffold leaves flexible markers on removed scaffold strands

**Goal audit 2026-12-05 — ACTIONABLE REFERENCE INTEGRITY / LEGACY SOURCE LIMIT.** Current
hinge_router.py has no direct flexible_segment_marks remap; other Join routing and explicit
flexible-choice capture are separate consumers and do not prove this defect resolved. Next:
construct a compliant recorded regression preserving each marker by directed nucleotide
identity through rerouting, refresh derived connections, and assert no dangling
strand/domain reference. Do not merely drop marks or infer full legacy history from a
successful routing invariant. The old source remains diagnostic evidence, not a publishable
rebuilt part.

Read-only compatibility audit of `workspace/Hinge_test.nadoc`: public seamed
Autoscaffold routes30 scaffold strands to1 with58 crossovers, preserves all6
forced-ligation records and realized bonds, full nucleotide coverage, cluster
poses and joint definitions. However, all54 previously valid flexible-segment
marks retain old strand references that no longer resolve. Generic topology
validation and scaffold routing invariants both pass, so they miss this defect.
Reproduced with corner routing versions5 and6: predates the seam-centering change.
The dedicated hinge router, not the native Corner optimizer, handles this input.
Required repair: preserve each marker's original helix/bp/direction identity,
remap it to the resulting strand/domain, and refresh derived flexible connections;
add a regression that rejects dangling markers after a successful reroute.
No production fix or source-file mutation in this audit. Evidence and public
command reproducer: `.development-artifacts/hinge-autoscaffold-check/`.
Both tested legacy files lack recipe roots/proof contracts, so full construction
replay remains unverified and no derived part was published.


## ISSUE-279 — Partial video endpoint rounds to frame grid (2026-11-29)

**Core-fix pass 2026-12-05 — FIXED.** Partial endpoints omit constant-frame-rate metadata for both formats. MediaBunny 1.61.3 is pinned with an idempotent postinstall patch emitting explicit WebM BlockDuration for variable-rate video. Vite consumes patched ESM directly to avoid stale optimized dependencies. Real encode/demux checks verified WebM and MP4 durations of 0.25 and 0.30 seconds at 10 FPS; whole frames retain FPS metadata. See `issues_fix_log.md` for validation.

**Goal audit 2026-12-05 — PARTIAL — MP4 FIX RETAINED; WEBM ENDPOINT ROUNDING OPEN. Current encoder omits fixed-FPS track metadata only for partial MP4 endpoints; WebM retains it. This matches the documented muxer limitation and must not be marked globally resolved from mocked frame timestamps. Next work requires actual WebM duration/BlockDuration support and browser-encoded measurement at a partial endpoint, preserving full-frame behavior.**

Browser encoding of 0.25 s at 10 fps yielded 0.20 s in new MP4 and 0.30 s in
existing WebM. Fixed-FPS track metadata selects an MP4 timescale equal to FPS
and rounds WebM packet durations; mocks did not expose muxer quantization.
MP4 now omits that hint for partial endpoints and preserves the authored duration.
WebM retains its prior behavior: omitting the hint alone gives a zero-duration
last SimpleBlock because the writer does not serialize video BlockDuration.
That pre-existing WebM partial-endpoint limitation remains open (less than one
frame of rounding); full-frame WebM and MP4 regression coverage is retained.

## ISSUE-280 — Test backend reaped a live video pod (2026-11-30)

**Goal audit 2026-12-05 — INCIDENT CONTAINMENT RETAINED; NO REMOTE RECOVERY ACTION. Current RunPod supervisor explicitly excludes signed video rental names from simulation reaping, and standard browser config disables startup autoconnect. The lost-frame incident remains real historical impact, not a provider failure. Regression results below do not establish recovery of the missing frames. No cloud access, paid pod, job mutation or new incident message was initiated.**

An isolated browser-test workspace still inherited the installation identity and
stored RunPod key. Startup autoconnect found no local video receipt and the
simulation orphan reaper terminated active video pod k77o8vp1tbfq18. User job
dd559156a265474581778f3efacbde81 retained 31/35 frames. This was a development
incident, not a provider failure. The user was informed immediately.
Simulation reaping now leaves signed video rentals to their detached controller,
watchdog, deadline and exact-job recovery. Both standard browser-test configs
explicitly disable startup autoconnect. Regression coverage includes an empty
second workspace and existing simulation orphan/adoption behavior.

## ISSUE-281 — [x] Cloud worker completion raced its controller poll (2026-11-30)

**Audit 2026-12-05 — RESOLVED.** Current `backend/video/controller.py::worker_snapshot`
reads exit before progress.
`tests/test_video_history.py::test_worker_finishing_between_polls_is_not_a_failed_exit`
explicitly completes the worker between those reads and is included in the audit run. This
reconciles the already-completed matching fix-log entry; no cloud job or paid retry was
launched. Historical intake below is retained; superseded status statements do not override
this audit.

A worker could finish encoding while the controller downloaded checkpoints from
an earlier progress receipt. Reading the exit marker afterward paired a clean
exit with stale nonterminal progress and discarded successful remote output.
The A5000 and 4090 four-frame comparison trials exposed this. Controller polling
now reads exit before progress, preserving the worker's write ordering. The
focused asynchronous snapshot test covers completion between reads. Failed
trial cost remains in the comparison ledger; retries use the remaining original
combined $1 allowance, with fresh identical frames for fair timing.

## ISSUE-282 — [x] Smooth EM omitted from export palette refresh detection (2026-11-30)

**Audit 2026-12-05 — RESOLVED.** All five current `frontend/src/scene/em_export.test.js`
cases pass, including populated Smooth EM volumes and hidden-parent/material visibility. The
matching fix-log entry records earlier actual trajectory/crossfade WebGL and OptiX export
checks. No new EM calculation or molecular change was made during this audit. Historical
intake below is retained; superseded status statements do not override this audit.

`hasVisibleEM` checked only point clouds. Smooth trajectory fields contain volume
meshes, so the raster/video frame session could advertise that its palette did
not need refreshing after field changes. Recognize visible populated Smooth EM
volumes too, respecting material visibility/opacity and hidden ancestor groups.
Reproduction/regression: em_export.test.js Smooth EM crossfade visibility case;
real trajectory-to-Appearance export checks cover session integration.

## ISSUE-283 — RunPod video runtime omitted compiled Smooth EM sources (2026-11-30)

**Goal audit 2026-12-05 — RUNTIME BUNDLE FIX CONFIRMED BY SOURCE; FRESH PAID BOOTSTRAP UNQUALIFIED. Current package allowlist includes native/smooth_em; bootstrap installs g++ and invokes build_smooth_em.py. These support the packaging fix but do not substitute for a fresh worker acceptance receipt. Keep that deployment qualification explicit; no paid bootstrap was launched.**

The production runtime allowlist included the build script but omitted
`native/smooth_em`, and bootstrap never compiled it. A fresh worker could not
use the new compiled preparation/evaluator. Include sources, install g++, build
the library and require native EM after that stage. Bundle-content regression
and shell syntax pass; no fresh paid RunPod bootstrap was launched for this fix.

## ISSUE-284 — [x] Cloud video benchmark scene reproducibility (2026-11-30)

**Goal audit 2026-12-05 — SCENE REPRODUCIBILITY FIX CONFIRMED BY SOURCE. Current design renderer stores requested axis visibility and reapplies it to rebuilt helix controllers, matching the December 1 root cause. Historical 7-mesh captures establish the bounded correction; prior 241-mesh GPU rankings remain invalid. No new cloud benchmark or ranking was produced. Use exact frozen mesh/light/field manifests for future comparisons.**

Identical frozen inputs previously yielded241 versus7 native meshes across starts.
The extra234 are display axis cylinders; the remaining7 meshes and EM fields match
byte for byte. Local export now waits for tracked geometry loads/deformation
display transitions; fresh normal/native and package-only captures agree on7
meshes, lights and fields. The historical cloud cause is not fully established,
so prior mismatched GPU rankings remain invalid. This issue was mistakenly called
278 in the profiling notes;278 already belongs to Corner status handling.

**Root cause (2026-12-01).** Photo mode hides helix-axis cylinders through
`designRenderer.setAxisArrowsVisible(false)`, which reached only the current helix
controller. A design rebuild after photo-mode entry created a new controller with
axes visible. Headless workers enter photo mode right after page load, so a later
geometry rebuild restored the 234 axis cylinders (gray grid under the structure,
thin lines from nanoparticles). `design_renderer.js` now records the requested
visibility and re-applies it to every rebuilt controller (also preserving the
View → Helical axes toggle across rebuilds). Verified in the isolated backend
worker: Plasmonic animation 1 packages 7 meshes (was 241) and frames match the
in-tab render. Earlier cloud GPU rankings recorded with the extra meshes stay invalid.

## ISSUE-285 — [x] Ordinary animation video export references undeclared callbacks (2026-11-30)

**Fix 2026-12-05 — RESOLVED / BROWSER VERIFIED.** Removed the two
undeclared callback arguments from ordinary `captureVideo`'s encoded handoff.
New MP4 and WebM regressions both reproduced `ReferenceError: onArtifact is not
defined` before the fix, then passed with frame rendering, encoded-blob download,
filename and player-stop assertions. Focused export, encoder and save-destination
suites: **50 passed**. Follow-up `animation_video_export.spec.js`: **1 passed**
in Chromium using isolated running app servers. The real Animations-tab controls
exported MP4 (8,157 bytes) and WebM (10,193 bytes), both 676×634 and 0.4 seconds;
both downloads decoded and played to completion. No encoder mock in this browser
check. It covers the download fallback, not the interactive OS save picker.
The earlier localhost refusal was sandbox-restricted access; both dev endpoints
responded HTTP 200 outside the sandbox. Browser acceptance used dedicated test
servers to preserve the user's live session. Downloads were deleted and artifact
cleanup checked. This supersedes the actionable-defect status below.

**Goal audit 2026-12-05 — CONFIRMED / ACTIONABLE SOFTWARE DEFECT.** Current captureVideo
still passes undeclared onArtifact and onFrameTiming to _captureEncoded in the non-GIF
branch. _captureEncoded does not consume either callback, while capturePhotoVideo declares
and handles its own callbacks separately. Next: reproduce ordinary MP4/WebM export with a
mocked encoder regression, remove the stray arguments or implement an explicit supported
callback contract, then verify the ordinary Animations-tab route in the app. No fix or app
acceptance is claimed by this audit.

Static inspection during dedicated Appearance sidebar integration found
`captureVideo` in `frontend/src/scene/export_video.js` passing `onArtifact` and
`onFrameTiming` into `_captureEncoded`, although neither identifier is declared in
that function. Its non-GIF branch can therefore throw `ReferenceError` before
encoding. The Appearance `capturePhotoVideo` branch declares these callbacks and
is separate. Not changed in this task; reproduce the ordinary Animations-tab
MP4/WebM route before fixing and add a focused regression.

## ISSUE-286 — [x] Native video owner falsely considered dead after WSL clock shift (2026-11-30)

**Goal audit 2026-12-05 — PROCESS-IDENTITY FIX CONFIRMED BY SOURCE. Dedicated/local/controller receipts now record owner_start_ticks and recovery uses PID plus Linux start ticks when present, avoiding wall-clock creation-time drift. The deliberate wrong-wall-clock regression remains historical evidence, not a live owner probe. No process was signalled or job status rewritten in this audit.**

Real sidebar validation observed the same live PID with `psutil.create_time()`
changing by one second between the owner and API processes. A creation-time-only
receipt triggered a false interrupted-job status. Dedicated jobs now record Linux
`owner_start_ticks`, matching the existing cloud/local-recovery owners, and use
the existing PID-plus-start-ticks identity check. Focused regression deliberately
makes the wall-clock creation time wrong while preserving the live start ticks.

## ISSUE-287 — [x] Video history absent until Appearance lighting enabled (2026-11-30)

**Goal audit 2026-12-05 — HISTORY ACCESS FIX RETAINED; CURRENT UI CHECKS PASS. Photo mode now constructs its panel during initialization rather than only on entry; video-history/local-export/progress suites passed 18 cases (1.88 s). The real saved-MP4 reload check below remains historical, not a new browser run. Opening history must not change lighting or molecular state; reopen with actual fieldset/host visibility if access disappears.**

A real native export completed after browser reload, but video history could not
be reopened: `initPhotoMode.enter()` lazily constructed the entire Appearance
panel, and its history button inherited the lighting fieldset's disabled state.
Initialize the controls/job polling at app startup and place history access
outside that fieldset. A read-only browser test plays an actual previously
rendered MP4 before and after reload while lighting remains off. No molecular
state or rendering setting is changed merely to open history.

## ISSUE-288 — [x] Pausing a building WebGL preview leaks an abort rejection (2026-11-30)

**Goal audit 2026-12-05 — ABORT OBSERVATION FIX RETAINED FROM RECORDED INTEGRATION EVIDENCE. The documented correction observes early cancellation without replacing the rejected promise needed by the BVH race. This batch did not reproduce the pause-during-snapshot browser timing. Keep unhandled-page-error checks active; a new regression must distinguish expected cancellation from an unobserved promise rather than suppress AbortError globally.**

The full native sidebar flow completed rendering, resume, reload, playback and
download, but Playwright collected two unhandled `AbortError` events. The WebGL
engine creates a cancellation promise before awaiting its asynchronous scene
snapshot; only the later BVH build attaches `Promise.race`. Aborting during the
snapshot rejects that unobserved promise even though snapshot cancellation is
handled. Attach a rejection observer immediately, retaining the original rejected
promise for the BVH race. Do not suppress page errors in the integration test.

## ISSUE-289 — [x] Trajectory-only animation unnecessarily replayed build state −1 (2026-11-30)

**Goal audit 2026-12-05 — UNPINNED TRAJECTORY FIX RETAINED. Current player explicitly limits history baking to history pins, and the trajectory suite passed 62 cases in this batch. The design/trajectory handoff retains buffers and resume state; it does not author history. Historical Plasmonic reproduction remains separate. Explicit history pins still require replay and must not be bypassed to avoid a preparation refusal.**

Plasmonic_test.nadoc animation 1 has four camera keyframes followed by a smooth
oxDNA trajectory, with no feature-history pins. Adding that trajectory made the
player bake the current history cursor anyway; the geometry-batch request returned
409 and playback failed with “Build state -1 could not be prepared” before loading
any simulation frames. Bake history only for explicit history pins. Existing
history-replay validation remains unchanged; this is display/export, not authoring.

Unpinned camera segments also need the complete design-display handoff after
trajectory preparation paints its first saved frame. Restore through the shared
controller's suspendToDesign path, retain its trajectory buffers, and restore the
playback flag on resume so Smooth interpolation still applies. Focused regressions
cover no-history-fetch playback, initial camera handoff, retained frames and resume.

## ISSUE-290 — [x] Dedicated export must await unsmoothed trajectory pages (2026-11-30)

**Goal audit 2026-12-05 — EXACT EXPORT SETTLEMENT RECONFIRMED. Current trajectory settlement awaits `showFrameForExport` for exact unsmoothed frames; the 62-case trajectory suite passed. Live coarse-frame policy remains distinct. This validates request settlement, not a new encoded movie or native rendering benchmark.**

The synchronous trajectory showFrame path can start a page fetch and return before
painting it. Smooth keyframes already await their interpolation endpoints, but an
unsmoothed keyframe's settle could finish before its saved frame was ready. The
dedicated exporter now requests exact settlement through the shared player and
controller's existing showFrameForExport path. Live playback retains its normal
coarse-frame policy. A deferred-controller regression proves export settlement
waits rather than capturing the previous displayed frame.

## ISSUE-291 — [x] Appearance video progress hidden or stalled during local preparation (2026-11-30)

**Goal audit 2026-12-05 — PROGRESS/CANCELLATION UI FIX RECONFIRMED. Current video stage/history/backend-local suites passed 18 tests, covering preparation-stage presentation and backend-owned requests. Historical visual/footer/transfer behavior was not rerun in a browser. Retain immediate job ownership and cancellation during preparation; no paid transfer or local render was started.**

Local export opened modal progress while its sidebar job stayed at zero during
preparation. Connect the shared session to the local job card immediately,
including within-frame native progress. Keep the footer visible while settings
scroll. RunPod transfers show ETA before the first measured render frame.
Cancel aborts local preparation as well as requesting worker cancellation.

## ISSUE-292 — [x] In-progress video history cannot preview completed checkpoints (2026-11-30)

**Goal audit 2026-12-05 — CHECKPOINT PREVIEW UI FIX RECONFIRMED. Current history cards expose Preview so far, disable redundant encode requests until the prefix grows and retain cached playback actions; history tests passed in the 18-test run. Actual encoding/cache artifact production was not exercised here. Partial previews remain separate from final movie receipts and must be requested explicitly.**

Add an explicit Preview so far action for native and RunPod jobs with saved frames.
Encode only on request; cache the result separately from the final movie and
renderer receipts. Disable another encode until the available completed prefix
exceeds the cached preview count. Cached playback does not encode again.

## ISSUE-293 — [x] Cancelled video history hides saved-output actions (2026-11-30)

**Goal audit 2026-12-05 — UNFINISHED-JOB ACTION FIX RECONFIRMED. Current terminal unfinished cards offer Open folder and conditional partial download, disabled when no completed frames exist. Video history tests passed. This audit did not open user directories or encode/download files; cached partial output must remain clearly named and cannot be reported as a completed export.**

Completed-only card actions hid Open folder even though the backend could open a
cancelled job's directory. Terminal unfinished jobs now expose the existing styled
folder action. Dedicated/RunPod checkpoint jobs also offer Download video so far:
encode the completed prefix on request or reuse its cached MP4, with a partial_
filename. Jobs without frames have the download button disabled.

## ISSUE-294 — [x] Static EM disappears when animation enters a trajectory (2026-11-30)

**Goal audit 2026-12-05 — EXPLICIT TRAJECTORY EM FIX RECONFIRMED IN SOFTWARE. The current keyframe control persists Include EM analysis and optical settings; player forwards explicit EM intent and trajectory tests exercise settlement. Trajectory/control/gold suites passed 69 cases (1.85 s). No EM batch was computed. Requested missing fields must still fail export; preserving stale static fields is not an acceptable substitute.**

Read-only diagnosis of cancelled Plasmonic job 02c77437a78c4323bca4e0371f501d87:
the captured package explicitly changes smoothEM to false, volumes to empty and
camera cells to empty at frame 211 (7.033 seconds). Rendering faithfully consumes
that package; it did not lose the EM in OptiX. Static em_analysis invalidates a
field when the nanoparticle fingerprint changes. Simulation EM is a separate
batch workflow, enabled/calculated from simulation controls; animation keyframes
persist trajectory range/smoothing/ions/box but no EM intent or prepared fields.
The simulation export guard returns when its visualization toggle is off; after
static invalidation there is no remaining EM requirement to reject export.

Recommended extension: per-trajectory Include EM analysis with persisted optical
settings and explicit preparation of the selected saved-frame range, reusing the
existing batch solver/cache/settlement and smooth endpoint blending. Presence of
NPs alone is insufficient: validate supported gold spheres, trajectory particle
mapping and optical limits. Export must fail with a useful preparation message
when requested fields are missing, not silently omit EM. A checkbox alone or
retaining a stale static field would not fix this. No trajectory EM batch was
launched and no molecular document or existing package was changed by diagnosis.

Resolved: trajectory keyframes now store an explicit **Include EM analysis** opt-in
and a snapshot of the current optical settings. The control is disabled with an
explanatory tooltip when the model has no nanoparticles. Playback/export prepares
only the keyframe's selected source-frame interval as a trajectory batch, waits
for the exact field (or both smooth-transition endpoints), verifies the displayed
nanoparticle pose, and fails rather than rendering an EM-requested frame without
its field. Reverse playback reuses the same ascending calculated interval. Fields
are bounded by the existing frame cache and cancelled when the trajectory segment
is left. This does not retain or reinterpret the invalid static field.

## ISSUE-295 — [x] Local MP4/WebM export failed silently and needed the tab open (2026-12-01)

**Goal audit 2026-12-05 — BACKEND-OWNED EXPORT FIX RECONFIRMED IN SOFTWARE. Current local worker launch persists errors and retains completed-frame/package state, and backend-local UI tests passed within the 18-test run. The historical full render remains separate from this validation. Tab closure is not permission to lose error receipts or delete retry inputs; no new render job was launched.**

Plasmonic_test animation 1 (trajectory keyframe, smooth playback, trajectory EM,
lighting, Native OptiX, adaptive) reported only "Graphics preparation stopped".
The in-tab dedicated path cancelled the job on any browser error without
recording it, and deleted the partial package. One attempt was killed when WSL
shut down during ~20 minutes of in-tab preparation. An isolated reproduction of
the same configuration completed preparation and rendered correctly, so the
renderer itself was not broken. Fix: MP4/WebM local exports are backend-owned
(`POST /api/video-jobs/local-render`) and the tab may close; worker errors are
persisted on the job; a prepared native package is retained for Retry.


## ISSUE-296 — [x] Gold nanoparticles turn dull when selected in Appearance (2026-12-01)

**Goal audit 2026-12-05 — MATERIAL OWNERSHIP FIX RECONFIRMED; STATUS NOW EXPLAINED. Current nanoparticle refresh preserves Appearance-owned studio material during selection/fluorescence updates and returns to editor material outside that mode. All five subsystem tests passed within the 69-test run. The original entry only described the cause; this note supplies current correction evidence. No new traced/exported image or browser visual comparison was produced.**

Selecting/deselecting a gold particle (also fluorescence/quenching refreshes)
ran `nanoparticle_subsystem.refreshAppearance()`, which assigned the editor gold
(metalness .575, roughness .34, emissive fill .15/.35) over Appearance's studio
gold (metalness 1, roughness .16, boosted environment). Photo mode's change
fingerprint hashes mesh/geometry ids, not materials, so the studio material was
never re-applied for the rest of the session, including traces and exports.
Exiting also restored the entry-time (stale) selection material.

## ISSUE-297 — [x] Background export looked stuck on frame 1; slow graphics preparation (2026-12-01)

**Deeper follow-up 2026-12-05 — MIXED — RETRY AND FAILURE CLEANUP FIXED.** Two new regressions reproduced cancelled-future reuse on immediate retry and orphaned temporary payloads after failed atomic publication. Forget now retires the exact pending future before cancellation, completion callbacks cannot evict a replacement, and failed encoding publication cleans its temporary file. Seven EM cache tests pass. Global prewarming remains bounded; this does not establish end-to-end 90-frame 1080p preparation throughput.

**Core-fix pass 2026-12-05 — MIXED.** EM speculative prewarming is capped globally at four outstanding jobs per executor, replacing four per archive. An eight-archive regression verifies the bound; five cache tests pass. Existing progress fixes stand. Representative complete export throughput and quality/convergence targets remain open. See `issues_fix_log.md` for validation.

**Goal audit 2026-12-05 — PROGRESS MODEL VERIFIED; PERFORMANCE CLAIMS REQUIRE MEASUREMENTS. Current per-stage card tests passed (five cases within 18 total), and worker preparation waits for tracked geometry settlement. This supports stage presentation, not fresh proof that every reported triangulation/upload/compression bottleneck is resolved; retain representative preparation timings as performance review before claiming a speed target. The nested December 4 ISSUE-302 discriminator follow-up is confirmed in current `part_join_command.py`: legacy Corner excludes mode=free and corner_t is distinct. Broader saved free-movement molecular qualification remains open.**

A 90-frame 1080p trajectory-EM export showed "EM field ready for this trajectory
frame" with a frozen bar for its whole preparation: per-frame EM status replaced
the "Preparing frame k/N" counter and carried no fraction. Further card faults
found while verifying: early worker boot reported `starting` (40%) before
preparation (0%), late page heartbeats flipped rendering back to Prepare, native
sub-stage fractions made the bar wobble, the preparation ETA included the one-time
EM solve, and `queued` had no label. Profiling showed preparation waited mostly on
the API: each trajectory EM field was re-triangulated and re-serialized per fetch
inside the API interpreter (≈11 s, fetched twice), uploads used 1 MiB chunks with a
job.json rewrite each, and SHA-256/shuffle/gzip ran serially on the main thread.


### ISSUE-302 follow-up — December 4, 2026

The replay and Corner-provider discriminators now explicitly exclude
`mode='free'`; the new depth-controlled T method has its own `corner_t`
discriminator. A schema regression plus existing terminal-Join, legacy Corner,
API and history checks pass. This fixes the observed dispatcher collision;
the broader saved free-movement molecular qualification remains open and is
not implied by the new T method's atom/replay checks.

## ISSUE-307 — [x] Join mode-specific rows ignore the hidden attribute (2026-12-04)

**Goal audit 2026-12-05 — LAYOUT FIX RECONFIRMED. Current Join CSS explicitly hides [hidden] descendants and allows bounded controls; panel tests passed in the 15-test display batch (1.87 s). Historical real-browser visibility evidence remains separate from jsdom. No geometry or app screenshot was changed.**

The shared `.def-row` display rule overrode the browser's hidden styling. The
T Join browser screenshot showed legacy outward-shift/cap controls and the
minimum-length row although their `hidden` properties were true. Scope an
explicit `[hidden] { display: none !important }` rule to the Join panel; allow
selects to shrink beside their labels. The real browser regression checks
visibility, rather than only the DOM property.

## ISSUE-308 — [x] End to side hull picks used triangle winding (2026-12-04)

**Goal audit 2026-12-05 — PICKING FIX RECONFIRMED. Current face picker uses DoubleSide materials and native vertex normals; its raycast regression passed. The occluded-stem observation remains valid failed evidence, not a reason to change picking to the desired face. Exact live face acceptance below is historical.**

The new picker initially treated Hull Prism triangle winding as its outward
face direction and used one-sided materials. Native panel geometry supplies
outward vertex normals separately and the existing picker uses two-sided
surfaces. The Join picker now follows those contracts; raycast tests cover
end and lateral faces, and the live workflow asserts actual face identities.
The first camera-centered test also selected an occluding stem correctly;
the corrected test targets an exposed crossbar region. Failed observation is
retained as `.development-artifacts/corner-t-join-20261204/join-picking-occluded.png`.

## ISSUE-309 — [x] Long Join reports push Apply outside the visible popup (2026-12-04)

**Goal audit 2026-12-05 — FOOTER LAYOUT FIX CONFIRMED BY SOURCE. Current Join CSS separates a scrolling body from a nonshrinking action footer; panel/display checks passed. The actual 1600×1100 complete-button bounds result remains historical; a future layout regression needs viewport and complete control bounds, not only click success.**

Native End to side visual review at 1600×1100 showed Apply below the scroll
viewport. Join now uses a fixed flex action footer and a scrolling options body;
per-helix cuts are collapsed by default. The browser asserts the complete Apply
button fits within the viewport. The native model is framed clear of the panel
in the retained review image; this is an observation adjustment only.

## ISSUE-310 — [x] Join browser runner SIGTERM skipped cleanup (2026-12-04)

**Goal audit 2026-12-05 — RUNNER CLEANUP FIX CONFIRMED BY SOURCE. The Join runner installs SIGTERM handling and restores the previous handler in its cleanup path. The interrupted run remains unpassed. No runner was launched or unrelated process stopped in this audit; future signal failures require owned-PID and scratch-root verification before deletion.**

A layout rerun received SIGTERM after its checked preview, leaving its isolated
servers and scratch directory. The run was not counted as passed. Only its
owned processes were stopped and its temporary root was removed. The runner
now handles SIGTERM through the same KeyboardInterrupt/finally cleanup pattern
as the existing deformation-history runner. Normal and failed test runs still
use owned-process verification before scratch removal.

## ISSUE-311 — [ ] Fresh display cache can report SQLite locked (2026-12-04)

**Deeper follow-up 2026-12-05 — MIXED — CONCURRENT READERS FIXED.** A real exclusive writer still defeated the previous timestamp-only fix at CREATE TABLE. Cache connections now use WAL, avoiding journal-mode transitions once configured. The regression failed before and passes after; existing reads survive both immediate and exclusive writers. Eight concurrent threads and four independent processes initialize fresh databases successfully. Twelve cache tests pass, with the molecular Corner fixture excluded. An externally held pre-initialization schema lock still uses bounded fallback; no timeout increase, polling loop or user-cache deletion. Broad intermittent application incidence is not certified eliminated.

**Core-fix pass 2026-12-05 — MIXED.** Valid cached payloads survive contention on the optional eviction timestamp write, with a zero-timeout best-effort touch. A real BEGIN IMMEDIATE writer regression passes. Fresh/exclusive schema-lock contention still falls back to native computation. Cache suite: 9 passed, 1 molecular-fixture case deselected. See `issues_fix_log.md` for validation.

**Implementation follow-up 2026-12-05 — PARTIAL FIX, CONTENTION STILL OPEN.**
A real exclusive SQLite writer reproduces CREATE TABLE failure after the existing
100 ms timeout. Retaining the failed connection proved it was still open; the
caller never received it and could not close it. `_connect` now closes on failed
initialization and rethrows to the existing native fallback. The regression checks
closure and successful fresh initialization after the writer releases its lock.
Red: 1 failed; green: 8 passed / 1 deselected in 5.45 s across the focused cache
file. The deselected case reconstructs a legacy Corner molecular fixture; no
provider/kernel changed. Current coverage includes fresh-process reuse, invalidation,
partial responses, bounded storage and corrupt/read-only fallback. Original
intermittent app contention is not claimed resolved; no increased timeout, retry
loop or cache deletion. Follow-up remains concurrent-startup characterization.

**Goal audit 2026-12-05 — ACTIONABLE SOFTWARE / CACHE INITIALIZATION.** Current
backend/api/display_result_cache.py opens SQLite with a 0.1-second timeout and runs CREATE
TABLE on every connection. Tests cover corrupt/read-only fallback, but not concurrent fresh
initialization. Additionally, a failed CREATE exits _connect before the caller owns its
connection for closing; deterministic resource cleanup merits coverage. Next: reproduce
contention with an isolated temporary database and verify bounded fallback/connection
closure before selecting a fix. Existing native fallback is retained; no cache deletion or
increased global timeout is proposed.

The isolated End to side layout run logged `sqlite3.OperationalError: database
is locked` in `display_result_cache._connect` during initial table creation.
Both load and save fell back to native geometry as designed; no molecular
mutation or cache bypass was introduced. Inspect concurrent fresh-cache
initialization separately. Reproducer context: `run_join_t_e2e --layout-only`,
fresh `NADOC_DISPLAY_CACHE_DIR`; occurrence is intermittent.

## ISSUE-312 — [x] Staged hull selector misses late geometry (2026-12-04)

**Goal audit 2026-12-05 — LATE-GEOMETRY FIX RECONFIRMED IN CONTROLLER CHECKS. Current Join controller suite passed 28 tests (3.50 s), including staged target behavior. The app fixture separately waits for axes and nucleotide geometry. Do not treat readiness waits as proof of face correctness; both are retained requirements.**

Join previously built staged hulls only on selection/catalog changes. A cold
fixture run showed blank geometry at its first click. The controller now
rebuilds targets when native axes or nucleotide geometry arrive; a unit test
activates without axes, supplies them later, and checks real hull targets.
The app test refreshes its loaded fixture and waits for nonempty geometry
before attempting canvas gestures, distinguishing setup readiness from picking.

## ISSUE-313 — [x] Partial curved-cylinder overrides reference an out-of-scope radius (2026-12-04)

**Goal audit 2026-12-05 — CURVED RESTORE FIX RECONFIRMED. Mixed-curved and polarity regressions passed in the 15-test display batch, exercising the restored partial-cylinder path without the missing-scope radius error. This is display construction, not a molecular radius/coordinate change. No new browser comparison was made.**

Restoring a saved partial curved-cylinder override raised `CYL_TUBE_R is not
defined`. That constant only existed in the initial domain builder. The clipped
builder now uses the same radius expression in its own scope. Polarity coverage
exercises partial override → temporary whole-helix cylinders → restore.

## ISSUE-314 — [x] Curved coloring discards domain ownership (2026-12-04)

**Goal audit 2026-12-05 — DOMAIN-COLOR FIX RETAINED WITH FOCUSED COVERAGE. Mixed-curved/polarity tests passed in this batch, supporting retained domain ownership rather than hardcoded domain zero. Historical shared/native parity remains separate; no geometry golden or molecular data changed. Reopen with the exact domain/direction and representation transition.**

Both native and shared-assembly curved recoloring hardcoded domain index zero.
They now retain actual domain metadata, needed for direction coverage as well
as cluster ownership. Shared/native color parity includes polarity; clipped
mixed cylinders refresh their colors too.

## ISSUE-315 — [x] Join browser fixture races New Part initialization (2026-12-04)

**Goal audit 2026-12-05 — FIXTURE READINESS FIX CONFIRMED BY SOURCE. Current End-to-side browser test awaits the New Part upload completion, native axes/nucleotides and hull targets before gestures. No direct-create workaround was added. The full browser pass below is historical; no new fixture or structure was authored.**

The modal hides before New Part finishes creation and its first workspace upload.
Installing the fixture at modal dismissal could leave a blank scene and no hull
targets. The app test now awaits the initial upload response and both actual hull
proxies before clicking. A direct createDesign-only fixture attempt did not
establish the complete editor lifecycle and was stopped with verified cleanup.
The complete native browser flow then passed. No application workaround added.

## ISSUE-316 — [x] End to side placement ghost overlaps its original cluster (2026-12-04)

**Goal audit 2026-12-05 — PRIVATE PREVIEW FIX RETAINED; SOURCE ISOLATION REQUIRED. The Join controller suite passed 28 cases; the recorded backend and held-request browser checks provide historical evidence for the posed-component/private-owner handoff. No native placement endpoint or browser was run here. Clearing preview must restore live display without publishing the provisional pose.**

The quick placement stage used a translucent cyan overlay and left the live model
visible, unlike the checked native preview. The placement endpoint now supplies
the posed native component to the same private preview owner. Selected clusters
use their temporary blue/red cylinder styling; the live display root is hidden
and restored on preview clear. Backend coverage verifies the source document is
unchanged. Browser coverage holds the checked request to inspect this stage alone.

## ISSUE-317 — [x] Corner cylinder joints have independent flat ends (2026-12-04)

**Goal audit 2026-12-05 — MITER DISPLAY FIX RECONFIRMED. All seven Corner-cylinder geometry tests passed within the 15-test display run. Native/shared display classification and historical coloring checks remain distinct from molecular seam acceptance. Welded display rings do not authorize changing native topology or treating a rendered elbow as a validated seam.**

Add welded-ring miter geometry to Corner guides and reciprocal native Corner
seams. Terminal-axis intersection prevents skew short links from becoming rigid
elbows. Tests cover multiple angles, rail pairing, visibility and shared assembly
coloring. Shared assembly Full preloading initially hid the new meshes; give them
the existing cylinder detail bucket and source-row offset instead of classifying
them as fixed-LOD linkers.

## ISSUE-318 — [x] End to side settings revert and overlap while checking (2026-12-04)

**Goal audit 2026-12-05 — PROVISIONAL PREVIEW FIX RETAINED. Current Join controller checks passed; the documented cached-frame path preserves ownership while native validation is pending. Apply must remain tied to the latest checked token, and invalid changes must disable it. This audit did not perform a new native fit or visual timing check.**

Clearing the preview on every edit restored the source pose, then awaited full
native placement projection. Use cached native face frames for synchronous
provisional miter paths, omit participating untrimmed cylinders, and preserve
preview ownership while debounced native validation runs. Apply remains tied to
the latest checked token. Invalid edits keep the last display but disable Apply.

## ISSUE-319 — [x] Join cluster stages omit ordinary snap highlighting (2026-12-04)

**Goal audit 2026-12-05 — SELECTION ADAPTER FIX RETAINED. Current Join controller suite passed, while the actual browser test explicitly uses ordinary nearest-bead cluster selection before hull face stages. Keep eligibility/visibility filtering and glow cleanup separate from face picking. No new headset or canvas run was made.**

Join previously intercepted cluster picks through invisible hull meshes, bypassing
the selection manager's nearest-bead magnet and yellow cluster preview. Its two
cluster stages now share the ordinary resolver through a tool-owned adapter;
face stages retain hull picking. Eligible/visible cluster filtering excludes the
fixed cluster during moving-cluster selection. Stage/leave/reset/close clear glow.

## ISSUE-320 — [x] Corner Join fixes one layer pairing before polarity matching (2026-12-04)

**Goal audit 2026-12-05 — VERSIONED ARRANGEMENT FIX RETAINED; SUPERSEDED BY V3 SAFETY RULES. Current Corner Join schema admits versions 1/2/3 and defaults to 3. V2 enumeration is historical progression, not permission to accept the invalid alternatives described in ISSUE-321. Each selected arrangement still needs its own native feasibility/Apply authority; no molecular enumeration was executed here.**

Add algorithm-v2 bounded directed arrangement enumeration, explicit selectable
side/end slice pairs, shared native planning and immediate display of those rows.
Keep version-1 authoring replay stable. Separate polarity discovery from native
feasibility; selected alternatives cannot borrow another arrangement's Apply
check. Expose the same catalog/selection through headless commands.

## ISSUE-321 — [x] Join arrangements delete outer arms or cross retained cylinders (2026-12-04)

**Goal audit 2026-12-05 — V3 ARRANGEMENT SAFETY RETAINED; NATIVE ACCEPTANCE HISTORICAL. Current Corner Join defaults to algorithm 3 while retaining explicit prior versions. The nested pairing/cross-section acceptance below is recorded historical evidence, not re-executed in this frontend batch. Do not infer molecular clearance from cylinder display tests; new alternatives require native whole-model screens and versioned replay.**

Version-2 polarity matching admitted geometrically invalid layer assignments.
Version 3 enforces nested outer-to-inner pairs and both arms of every host slice,
checks side-end clearance, and guards retained native bp planes at all three
outer cross-sections. Unsafe alternatives are rejected before preview/routing.
Checked display retains the continuous envelope; short arrows show scaffold
5′→3′ flow at the three outer ends. Historical replay remains versioned.


## ISSUE-322 — [x] T-shape3 published outside the active workspace (2026-12-04)

**Goal audit 2026-12-05 — WORKSPACE PUBLICATION FIX RETAINED FROM HISTORICAL RECEIPT. The documented guard/reopen/library verification establishes the original destination correction, not a current live-library observation. This audit did not republish or move T-shape3. Future authored examples must resolve the intended active workspace and obey the current shared-reconstruction destination and publication/process rules; an old exception cannot authorize bypassing them.**

The example was saved in the checkout's `workspace/Join Tests`, while the live
app resolves `.nadoc-workspace` to runtime storage. The welcome listing was
correctly scanning a different root. Published the unchanged, reviewed document
through the structure guard into `default_workspace()/Join Tests/T-shape3.nadoc`
and independently audited the reopened destination. The live library API and
welcome tree both now show T-shape3 beside T-shape1 and T-shape2. The authoring
recipe resolves the intended workspace before switching to scratch storage.

## ISSUE-323 — [x] Autoscaffold omitted End to side seams; renames looked like moves (2026-12-05)

**Goal audit 2026-12-05 — SEAM DISCOVERY/RENAME FIX CONFIRMED BY SOURCE; GEOMETRY LIMIT RETAINED. Current seam discovery includes Corner-style cluster-join bridge seeds, and name-only group recording emits source=rename with a dedicated history regression. Native scaffold/replay results and guarded publication below remain historical. The bp47 piercing refusal is not cleared by the passing bp48 control; no geometry threshold or source design was changed.**

Rebuilding T-shape3 exposed that Corner-aware scaffold routing recognized native
Corner features but not Corner-style Join bridge seeds. Routing after an unrouted
Join therefore did not receive its authored seams. The shared discovery now
includes these joins, preserving explicit historical connection selections.
Regression constructs two automatic clusters, renames them, lets End to side
position them, and routes both seamed/seamless to one strand across all 32 helices.
It checks complete occupancy, unchanged seams/staples/poses and native replay.
Name-only group edits now record source `rename` and display Rename Cluster;
they no longer imply a Move/Rotate or open its unrelated pose editor.

The native geometry check rejects this unrouted example at bp 47 for two ring
piercings; the ordinary attachment control at adjacent bp 48 passes, including
checks repeated after Autoscaffold. No geometry kernels or thresholds changed.
The rebuilt active-workspace T-shape3 has six native features and one scaffold;
guarded replacement and saved/reopened independent replay passed. Evidence:
`.development-artifacts/join-t-shape3-20261205/`.

## ISSUE-324 — [x] Checked Join preview stays in cylinders and Apply refits geometry (2026-12-05)

End to side deliberately retained its provisional miter display after receiving
native Full data; the shared renderer also forced selected helices to cylinders.
Use Full after successful routing/geometry checks, while keeping synchronous
miter updates during edits. Render failure invalidates Apply; stale requests
cannot install a preview after cancellation.

Route Join through Corner's exact canonical provider and record explicit native
fallbacks. Preserve both providers' existing validation boundaries. Retain a
bounded, document/source/provider-bound display result for Apply, checking its
fingerprint against its server-evaluated native proposal before publication.
Preview independently replays that proposal; Apply uses ordinary feature
recording without recalculating it. No display coordinates enter authoring
history, and native process replay remains required.

## ISSUE-325 — [x] Join guidance crowds controls and depth input offers impossible choices (2026-12-05)

Move guidance/results into control and information tooltips, retain explicit solve
stage labels, and use the Extrude ghost material before checked Full geometry.
Bound depth from the selected cross-section and rotation before scheduling work;
reserve a continuous side layer for short connections where needed. Native depth
checks remain authoritative. Actual T-shape3 depth1/depth2 timings and independent
replay are recorded in `docs/cluster_join.md`; isolated browser checks exercise
selection, transient preview, Full display, Apply and cleanup.

## ISSUE-326 — [x] T Join connectivity traversal copies the visited graph per nucleotide (2026-12-05)

`components()` subtracted `membership.keys()` from a tiny adjacency set on every
visit. Repeated visited-set materialization dominated the 48 component walks in
proposal plus independent replay. Check only adjacent-node membership instead;
retain root order, native crossover selection and replay. T-shape3 depth1/2
reinforcement measured0.503s/0.252s, below the one-second target. Exact canonical
lookup coverage remains a separate limitation, documented in docs/cluster_join.md.

## ISSUE-327 — [x] End to side trims before querying canonical corner construction (2026-12-05)

Join previously chose miter tips and shortest inserts independently, preventing
the canonical library from supplying its solved offsets/counts. Algorithm 4 now
queries continuous local intersections first, selects unchanged solved offset
candidates from the versioned portable square 90° table, and validates native
material/contour/whole-model routing and geometry. Table SHA256 is recorded;
legacy 1–3 replay is preserved. Native atom fitting remains necessary when endpoint
coordinates do not match exactly. See docs/cluster_join.md for fractional handling.

## ISSUE-328 — [ ] End to side cluster hover has no highlight in cylinder representation (2026-12-05)

Real Playwright mouse movement after selecting End to side: Full representation
shows a yellow cluster glow; Cylinders shows zero glow entries at the same canvas
positions. `selection_manager` supplies `createToolClusterPicker` with visible
backbone-bead picking and `_nearestBead`, which excludes hidden bead meshes.
Cylinder geometry has no equivalent adapter in this tool-owned hover path.
Opening Join currently forces Full, so verify the actual representation after
activation rather than trusting the representation selected before opening it.

Reproduction: `NADOC_T_JOIN_HOVER_ONLY=1 just validate-safe uv run python -m
scripts.run_join_t_e2e --layout-only`. The opt-in hover spec asserts canvas hit
ownership before moving the real mouse, records rendered glow visibility/count,
and captures screenshots. Current cylinder assertion deliberately exposes the
unfixed failure. Ordinary Join e2e selection is unchanged. Evidence:
`.development-artifacts/join-hover-check/`. No product behavior changed in this
verification task; all authored fixtures use disposable native histories.

## ISSUE-329 — [x] Join retries offset-independent failures and can mislabel the measured attempt (2026-12-05)

An unsupported beam angle or exhausted canonical corner offset set was retried
nine times even though the varying setting affects only short connections.
Full-depth joins also repeated identical failed geometry despite having no short
connections. Typed construction failures now stop immediately, and a completed
geometry check stops offset search when no short bridges exist. If a later
attempt cannot construct, retain the earlier geometry report with its actual
candidate and short offset. Canonical rejections expose per-gate counts and the
failed helix pair; unsupported geometry is not labeled physically impossible.

Regression: `tests/test_join_failures.py`. Six reproduced full-depth failures
drop from 35–37s to 5.0–6.0s without changing their geometry verdicts. Placement
and validation thresholds are unchanged. Complete matrix and scoped A/B probe
evidence: `.development-artifacts/join-all-positions/`; `docs/cluster_join.md`.


## ISSUE-330 — [x] End to side assumes perpendicular axes and leaves solvable Join cases rejected (2026-12-05)

Algorithm5 records the actual intersection angle, uses independent transverse
frames and true helix/plane intersections, and selects canonical recipes from
five portable angle shards. Bounded native construction retries change only
conflicting corner choices or directed seam lengths, within existing limits.
Native reinforcement can inspect a second lattice repeat after nearby sites
fail. No atom override, phase change, forced ordinary crossover or detector
relaxation is used. Immediate and solved previews share the actual angle.

The complete960-case T-shape3 panel now has628 clean solve+Apply outcomes and332
material/end-protection rejections. All15 previous90° geometry failures and five
canonical gaps resolve. Detailed timings, construction histories, saved-state
replay proofs and actual browser flow evidence are retained under
`.development-artifacts/join-oblique-solve/`; see `docs/cluster_join.md`.

## ISSUE-331 — [x] Seamed Autoscaffold turns end crossovers into invalid interior junctions (2026-12-05)

At105°/attachment bp15/depth1 in the T-shape3 panel, Join solve+Apply succeeds,
but routing version6 chose end turns atbp98/101 before extending their helices
tobp103. The final invariant correctly rejected three unpaired interior
crossovers and excess per-track seams; the source remained unchanged.

New native Autoscaffold records routing version7. A selected end turn and any
farther occupied site on either directed arm are now mutually exclusive in the
routing graph, including preference-relaxation fallback. Versions0–6 retain
their replay behavior. Both seamed and seamless native routes now produce one
scaffold covering all32 helices, preserve every authored Join connection and
independently replay. Existing final checks remain mandatory.

Evidence: `.development-artifacts/join-oblique-solve/scaffold-seamed-diagnosis.json`
and `scaffold-v7-audit.json`. Regressions: tests/test_scaffold_end_turn_bounds.py,
end-to-side native integration, and shared Corner routing/fallback contracts.
The960-row Join panel does not claim exhaustive downstream Autoscaffold coverage.

## ISSUE-332 — [x] Join ghosts obscure cluster ownership and rebuild identical cutting inputs

Provisional end-cluster cylinders now use red, with blue side-cluster arms and a
sharp material boundary at every shared miter ring. Colors indicate cluster roles,
not scaffold direction. Full solved geometry and saved appearance are unchanged.
Request-scoped reuse binds an uncut atom model to the complete source JSON and
canonical rankings to exact planner coordinates. Native command replay, fitting,
clash/piercing checks and routing still run for every candidate. Twelve paired
native solves preserve every attempted atom/bond array and final recorded input;
all saved results replay. Timings improve9–37%; the two-second target remains open.
See docs/cluster_join.md and local `.development-artifacts/join-optimization/`.

## ISSUE-346 — [x] Same part can retain different editable histories in separate sessions (2026-12-08)

Nvidia v10 has one saved Main/head (58 rows), but five recovery sessions expose
58/77/78/79/79-row states. Each old cache matches a saved ancestor exactly.
Document handles independently owned their state/undo; broadcasts were scoped to
handle IDs, startup restored each cache independently, and loadout selection
cleared undo. Save-time conflicts cannot prevent divergent live histories.

The user retains intentional loadouts but requires one authoritative part state
and one chronological undo/redo chain spanning them. Shared owners, distinct
handle lifetimes, transient calculation isolation, atomic owner recovery,
server invalidations and serialized atomic saves are implemented. Verified with
238 backend cases, frontend contracts and a three-context 3D/cadnano browser
flow. All five live Nvidia handles match its unchanged saved document.
Durable undo and distributed ownership remain outside this implementation.
See [contract, findings and limits](docs/part_history_sync.md).
