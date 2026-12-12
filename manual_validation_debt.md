# Manual Validation Debt — shift register

- **MV-OXDNA-SUBMIT-20261209 — ALPINE VERIFIED IN APP:** Real Nvidia v10
  Submit accepted as SLURM 37361462; independently confirmed PENDING then
  RUNNING on ah200 with the saved H200 MIG slice. Screenshot shows the receipt,
  Stop Run and no stale error. Local/RunPod/Delta full user flows and remote
  cancellation remain separate manual coverage. 70 focused backend and 84
  frontend tests passed under the user-authorized 2 GiB HC3 coexistence scope.
  Evidence: `.development-artifacts/nvidia-v10-alpine-submit-20261209/`.

- **MV-JOB-CREATION-PROGRESS-20261209 — BROWSER CONTROLS VERIFIED:** Both real
  wizard implementations passed isolated Chromium checks for bottom progress,
  spinning disabled button, failed save staying open, and successful retry.
  Saves were deferred mocks; no documents, structures or jobs were created.
  Full end-to-end backend preparation remains separate coverage. Percentage
  counts creation steps (settings ready, save acknowledged), not server runtime.
  Test: `frontend/e2e/job_creation_progress.spec.js` (2 passed).

- **MV-PART-OPEN-GENERALITY-20261209 — VERIFIED IN APP (local RTX 3080 Ti):**
  Fourteen final cold starts across Nvidia v10/v8, VoltronCoreArmV2, D005,
  Tangential paired wheel, revolute_test and Brick-like passed. Display
  1.12–3.43 s, selection 1.40–4.81 s. Voltron native extension completion
  matched exactly at 17.07 s; no source/history changes. Fresh processes/caches,
  OS disk cache retained. See `docs/performance/part_open.md`; original failures
  and interrupted attempts retained.

- **MV-PART-OPEN-20261209 — VERIFIED IN APP (local RTX 3080 Ti):** Three final
  cold starts reached visible-ready in 2.92–2.99 s and real selection in
  3.43–3.48 s. Browser screenshots inspected; offscreen/restored/empty controls
  passed. Eventual background native poses matched the ordinary native response;
  source bytes and 58-entry feature log unchanged. Fresh backend/browser/display
  and Vite caches; OS disk cache not flushed. Original baseline 66.40 s; failed
  intermediate measurements retained. [Scope and reproduction](docs/performance/part_open.md).

- **MV-LINEAR-SOURCES-20261206 — AWAITING USER STAGE-1 REVIEW:** Open Tools →
  Linear Pattern and pick sources before or while the tool is open. Review the
  scrollable Simulation Anchors-style selected-items table and retained scene
  highlights; remove rows or cancel to release selections. Review automatic
  previews for all six source types: extrusion-style DNA cylinders, nanoparticle
  spheres and posed protein ovoids. Review bent DNA and representative elongated
  proteins visually. Use the DNA placement selector for independent
  copies versus existing vacant helix sites. Inspect skipped overhang counts and
  refusal text before confirming.
  Unit/API coverage includes both DNA modes, overhang phase/vacancy, native
  identities, sequence, parent ownership, save/reopen replay and history edits.
  Browser coverage exercises selection, evaluated preview, cancel, commit,
  undo/redo, saved reload and independent replay. Review dense source lists,
  representative protein/overhang designs and the explicit first-stage limits.
  December 7 helical-period mode: overhang selection defaults to the increasing-bp
  attachment axis; toggle searches successive 21 bp honeycomb / 32 bp square
  positions using the native arrow-equivalent vacancy/crossover predicate.
  Missing periods are skipped; exhausted requested copies are reported. Counts
  include the source; negative custom axis searches backwards. Overhang-only,
  unposed XY-root limits still apply. Preview/commit share recorded parameters.
  Read-only strain-gauge check: OH1/OH2 each have valid sites at bp 39, 71, ...,
  359 (eleven further 32 bp positions); the user's file was not changed.
  User review: select OH1/OH2, toggle Next helical period, vary count and inspect
  preview/created native overhangs. Cylinder preview inspected in the isolated app.
  Cluster-to-cluster automatic ligation remains the next stage, not implemented.
  December 7 latency: bare NP/free-protein drafts update locally, cache protein
  bounds and reuse instance buffers; native validation still gates Confirm.
  Final browser measurements: 0.4–4 ms geometry updates, ordinary frames
  18–46 ms; headless 128→3 transitions reached 104–108 ms (DNA-heavy scenes
  slower). Original sphere detail is retained.
  Review rendered-frame latency on the user's hardware; do not treat the local
  update deadline as a universal <100 ms presentation guarantee. The December 7
  earlier smoke rerun was blocked by the simulation guard (GPU utilization 86%).
  After helical-period implementation, the isolated overhang browser workflow and
  all 29 smoke checks passed; both launcher roots were verified absent afterward.
  December 8 overhang latency: synchronous period drafts use indexed staple ends,
  canonical crossover locations and full-span cell occupancy, with reservations
  across preview instances. Native copying now rejects interior-span collisions
  too. Selection-to-buffer measured 9–27 ms; draw submission 64–130 ms on Chromium
  SwiftShader. The two-animation-frame observation was 121–199 ms (a conservative
  boundary, not a hardware presentation timestamp). Visible <100 ms on user GPU
  remains to be measured. Local/native matrices matched; isolated browser commit,
  save/reopen/replay passed and OFF/ON screenshots were inspected. Both run roots
  were verified absent. Evidence: `.development-artifacts/linear-overhang-preview-latency.json`.

- **MV-LOOP-SKIP-HIGHLIGHT-20261208 — NOT VERIFIED IN APP:** Click an Add
  loops/skips row in 3D and cadnano with normal markers hidden; verify only that
  entry's added/changed marks highlight, click-away restores visibility, older
  removed marks are annotation-only, and rapid selection/document changes discard
  late responses. Inspect actual OFF/ON screenshot pixels with visible native
  construction. The sweep browser regression now covers 3D reveal/clear and
  historical marks after Clear All. Its new screenshot uses Playwright output;
  existing prefixed part/revision and bridge cleanup remains global teardown.
  Frontend/backend focused commands timed out waiting for HC3's validation lock
  before tests started. No browser launched or new design artifact was created.
  Scoped Ruff and JS syntax checks pass; smoke and app exercise remain pending.

- **MV-LOOP-SKIP-PREFLIGHT-20261208 — NOT VERIFIED IN APP:** Both editors
  now inspect active feature history before Add Loops/Skips. Repeated checks
  show the prior F number; geometry/routing/manual-mark edits invalidate it.
  Focused Vitest (including 100,001-entry <100 ms assertion), extended
  `sweep_loop_skips.spec.js`, and smoke remain pending: HC3 holds the shared
  validation lock. The queued test command was stopped without starting tests.
  Syntax/diff checks passed; no timing or running-app claim. Browser follow-up
  must inspect the popup in both editors, verify no realization request on a
  repeat/reload, and verify clearing marks enables recalculation. Existing sweep
  test persists only its prefixed part/revision store (global teardown), isolated
  bridge credentials (global teardown), and the existing local screenshot.


- **MV-OVERHANG-LOCATION-PICK-20261206 — NOT VERIFIED IN APP:** Nearest location
  arrow within 18 CSS pixels highlights yellow and owns right-click priority in
  part/assembly views. 73 focused tests pass (projection, material reset,
  capture priority, pan suppression, tool toggles, assembly/part routing).
  The isolated browser gesture check timed out waiting for its web server;
  launcher cleanup was verified. Run `overhang_locations_bend.spec.js` through
  the history launcher with `NADOC_HISTORY_E2E_GREP="overhang location arrows"`.
  Review the radius/highlight on dense designs and rotated assemblies; verify
  misses and toggle-off preserve ordinary menus, and right-drag still pans.

- **MV-CONTEXT-EDIT-20261205 — PENDING EXTENDED REVIEW:** Stage 1 browser coverage
  verifies rotated-context entry, part extrusion, cadnano synchronization, shared
  source updates and discard/return. Review Assembly opacity and screen continuity
  on representative production assemblies; exercise expired-session recovery after
  a real backend restart. Unit tests cover coordinate transforms, retained buffers,
  sidebar widths and document isolation. Bounded benchmark timings do not certify
  arbitrary large-scene speed or restart UX. See `docs/assembly_edit_context.md`.

- **MV-DELTA-ENGINES-20261204 — PENDING NATIVE EXECUTION:** oxDNA/SNUPI/mrDNA
  Delta routing, part/assembly browser contracts and background lifecycle checks
  pass. oxDNA native installation 25000823 is queued; verify build and a bounded
  compute-node run after admission. SNUPI/mrDNA need remote Python/ARBD environments
  and native submission/output qualification. Existing NAMD live evidence does not
  establish execution of these engines. See `docs/delta_integration.md`.

- **MV-DELTA-SETUP-20261203 — LOGIN/NAMD/REFRESH/CANCEL/DOWNLOAD VERIFIED 2026-12-04:**
  Real Delta login, native job submission (Slurm 24999854), advancing CUDA NAMD,
  latest-checkpoint retrieval, advisory pairing health, cancellation and checksum
  verified downloads passed. Shared GPU list/time limits and card selection pass
  the browser flow. Remaining live qualification: preparation under memory pressure,
  preemption/reconnect recovery during computation, every NVIDIA partition and long
  production. See `docs/delta_integration.md`; these are not physical convergence tests.

- **MV-CLOUD-VIDEO-20261130 — PENDING:** Review long cloud MP4/WebM videos for
  temporal quality with/without Smooth EM; calibrate estimator by scene, GPU and
  cold-start cost. Three-frame 1080p production-flow checks cannot establish long
  video throughput. PowerPoint playback remains the user check below. Portable
  assembly/trajectory/feature dependencies and prebuilt container deployment are
  separately unfinished capabilities, explicitly blocked during cloud review.

- **MV-TRACE-REUSE-20261129 — PENDING:** Review a representative full Plasmonic
  MP4 with and without Smooth EM, tracking peak RAM/VRAM and per-frame time.
  Automated native fixtures verify field-only update pixels against rebuilds;
  browser fixtures cover shared EM depth, WebGPU preparation and bounded video
  lookahead. They do not establish long-run throughput or subjective flicker.
  Native OptiX adaptive export is now opt-in; defaults remain fixed-sample.
  Paired Plasmonic still-frame timing/quality evidence does not establish temporal
  stability: inspect faint glow, reflections and flicker in moving video.

- **MV-MP4-PPT-20261129 — PENDING:** User will confirm PowerPoint playback of
  H.264 MP4 exported from Animation and Appearance. Check seeking, playback to
  the final frame, native OptiX/EM video quality and representative 1080p/4K files.
  Browser coverage verifies codec, decoded pixels, timestamps, odd-size padding
  and streamed/Blob output. Real-disk long-run behavior remains separate debt.

- **MV-ATOM-ASSEMBLY-20261127 — PENDING:** Compare part/assembly atomistic colors
  visually on the user's large mixed-source designs under their lighting/photo
  settings. Automated tests check linear color buffers, all atomistic modes and
  live app switching; they do not certify subjective image/lighting equivalence.


- **MV-EM-CONTROLS-20261127 — PENDING:** Review the shorter EM panel and native
  label hover-tooltip readability at normal sidebar width. Automated browser
  checks cover control placement, conditional fields, and all four rendering
  warning actions; they do not assess subjective tooltip readability.

- **MV-EM-CHUNKS-20261126 — PENDING:** Review full-DNA Plasmonic at the user's
  viewport/publication resolution with Native OptiX chunk updates and smooth EM.
  Focused gold-plane test displays every completed chunk and matches uninterrupted
  32-sample output within 3.8e-9; its raw 32-sample MSE against a finite 512-sample
  reference is 9.57e-8 versus 8.52e-6 at one sample. This is not proof of equal
  convergence speed to a field-free scene or a fully converged reference.
  Dense bare-sphere and actual Appearance flow checks cover software behavior.

- **MV-EM-GLOW-20261126 — PENDING (2026-11-26):** Review direct adaptive-volume
  glow on real near-gap fields and overlapping trajectory endpoints at publication
  resolution. The user confirmed the white curved rectangle is fixed after the
  near-coplanar cell precision fix. The former 32 contour shells are replaced by exact tetrahedron-ray
  intervals with quadrature of additive emission. Sampled peaks are retained;
  subpixel peaks, saturation, palette mixing and dark/white backgrounds need
  user review. Camera-visible glow composes over every rendering backend, with
  opaque-depth clipping and approximate eight-light surface illumination. Native OptiX now also traces smooth emission in glossy reflections; review
  gold hotspots and low-sample noise in the complete DNA scene at publication
  resolution. The bare-sphere Plasmonic gold comparison passes with all 363348
  cells; the reviewed image shows red/orange reflected hotspots. Other backends remain
  camera-only. Refractive paths and physical volume scattering remain unsupported.

- **MV-EM-NATIVE-SCALE — PENDING (2026-11-26):** Compact native transport and
  normalized surface illumination have deterministic geometry, power-invariance,
  native primary-pixel, 1k/10k-cloud, and Appearance export coverage. Review full
  Plasmonic at publication resolution, dense transparent overlaps, specular gold,
  crossfade movies and simultaneous simulation load. Compare raw equal-error
  results before denoising. Blender 3.5+ light-tree performance and emission
  heuristics with the camera/illumination split need a compatible-runtime check;
  tested workstation is 3.3.1. WebGL/WebGPU still use legacy emission.


- **MV-NATIVE-TRACE — PENDING (2026-11-26):** Native OptiX preview now retains
  scenes and exposes delivery timings. Real GPU UI/camera/export handoff passed.
  Staged spinner/progress now passes cold/warm and cancellation/sample-change
  browser checks plus full 14.7M-triangle Plasmonic: intermediate snapshot,
  upload and mesh work observed, final 100% verified, warm reuse explicit.
  Evidence: `.development-artifacts/trace-progress-20261126/`.
  Full Plasmonic ball-and-stick now completes native and WebGL diagnostic
  renders (14.7M triangles); large native upload/export regression passes.
  Screenshot settings (Glossy, 8 samples, denoise, WebGPU export, grading)
  passed native 1615×1185 with injected upload-failure recovery.
  Review final-quality Plasmonic at the user's exact zoom and lighting,
  alongside their simulation GPU load. The 200 ms metric is completed-image
  latency including transfers/denoise/compositing; no final-quality performance
  claim follows from low-sample FPS. Native cold startup, EXR/float delivery,
  unsupported material classes, the 2048-pixel preview limit and recomputation
  of the quick sample and final target remain limitations. Async WebGL compilation
  and native progress/pinned-light reuse now have focused browser coverage. Native/profile selection and
  portable unsupported-hardware errors should be checked on the other computer.


- **Performance-goal correction (2026-11-25):** the user's 15 FPS target is
  **finished, adequately sampled images**, not one-sample interactive views.
  The motion benchmarks below do not satisfy it. Measure final-image latency
  against a stated reference quality and resolution before claiming success.

- **MV-TRACE-DENOISE — PENDING (2026-11-25):** Inspect raw/denoised switching on full
  Plasmonic atomistic strands, tightly packed NPs, sharp reflections and EM colors.
  The shared spatial filter is benchmarked on optical fixtures, not the full
  document. Check video flicker, tiny gaps, transparency and HDR highlights; no
  temporal history or geometry guides are used. Review alongside real oxDNA GPU
  work. Native optical benchmark retains 15 FPS at adaptive 1259×708 within a
  1280×720 viewport; it does not establish full-model performance.
  Contour follow-up: weak dark/bright and curved one/two-pixel GPU fixtures now
  retain 99.2% contrast and match tiled output exactly; the native optical rerun
  holds 15.12 FPS at full 1280×720. Raw guides/coherent-detail restoration trade
  some smoothing for contour fidelity. Inspect actual dense strands at the
  user's zoom and sample count; low-sample grain and video flicker remain open.

- **MV-EM-TRACE — PENDING (2026-11-25):** Sampling now uses nonblocking timestamp
  collection, a 12 ms batch target and retained SAH trees. Review responsiveness
  alongside real oxDNA GPU work; the bounded budget is not an exclusive GPU
  reservation or a hard execution-time cap. Native bare-reflector warm preview
  throughput improves 2.10×, but dense initial preparation grows (4.5→12.4 s in
  the stress fixture). Check this startup/refinement tradeoff on Plasmonic.
  The new native RTX bare-metal benchmark
  reaches 15 completed traced FPS during camera motion at native 1280×720
  (one new sample per view). Rendering metrics now report actual resolution, GPU-completed
  FPS and stationary noise. Verify full Plasmonic atomistic views with these
  metrics; the optical fixtures do not establish full-model performance. A separate
  3.03-million-triangle sphere stress scene also reaches 15 FPS at adaptive
  957×539; this does not prove actual atomistic/trajectory throughput.
  Review low-sample motion grain and resolution recovery when stopping. No
  temporal denoising/reprojection is enabled. Camera-dependent EM point geometry
  and moving molecular geometry still take the safe rebuild path.
  In Plasmonic Run1, enable Appearance →
  Art & materials → GPU path tracing. Review EM colors/reflections and noise at
  64/256 samples on the workstation GPU, both paused and during smooth motion;
  export representative PNG/video frames. Include a dense adaptive field and a
  shared assembly. Optical browser tests cover traced pixels and lifecycle, not
  full-scene hardware quality, movie throughput or simultaneous oxDNA GPU load.
  Compare Advanced → Trace export backends WebGL/WebGPU/OptiX at identical dimensions
  and sample counts, including tiled images, transparent backgrounds and motion.
  WebGPU's reported vertical wrap is now reproduced and fixed: spatial browser
  checks pass at 320×159 and 2560×1271 (six tiles). Full Plasmonic visual quality
  and transparent-background review remain separate from this orientation check.
  The user subsequently identified fixed geometry-budget rejection; those caps
  are removed. Native RTX 2080 SUPER now passes 18,000 instances / 3.024 million
  triangles / 175.4 MiB uploads with EM at 64²/four samples. Review the actual
  Plasmonic atomistic view and full-resolution frames with concurrent workloads;
  browser WebGPU checks use the headless software adapter. Check lighting/noise
  differences and dense-field transfer/memory costs before choosing a faster
  backend for a full movie. Check completed-view/repeat-export reuse with the
  actual scene, including changed texture/field settings, annotations and zoom
  insets; review native preparation/sample progress on a long tiled movie.
  November 29: also review long streamed WebM exports to a real disk in Chrome/Edge,
  cancellation while overwriting an existing file, disk-full errors, and background-tab
  behavior. Browser tests use an in-memory seekable sink; GIF, compiled presentations
  and browsers without the save picker still buffer encoded output in memory.
  Switch Full → atomistic with live tracing enabled on the full Plasmonic model;
  Review the colored strands again after the sampler correction: the November 25
  screenshot completed 128 samples but retained biased speckles. The focused
  browser check measures convergence on a glossy plane; full-model noise and
  reflections on the workstation GPU still need review.
  Automated delayed-loader checks now cover the explicit geometry/coordinate gate
  and automatic resumption, but not that model's loading duration under GPU load.

**What this is.** A queue of features that were shipped with the *accepted caveat*
that their **live gesture / visual appearance was never hand-checked in the running
app** — only verbatim-moved + unit-tested + smoke-gated. Sources: the "regression
caught by" / final caveat column of `main_js_extraction_log.md` (the `NOT
hand-exercised` / `NOT hand-driven` / `not visually confirmed` rows) and the USER
TODO column of `issues_fix_log.md`. These are real validation debt: a silent
behavior break would pass every automated gate we have.

**Intake (push, not just mining).** The initial PENDING queue was *mined* from those
two logs, but new items should be **pushed here directly** by the loop that creates
the debt: a carve-up extraction session (`main_js_carveup.md` step 6b) or a fix
session (`issues_ledger.md`) that ships a stateful/gesture region without hand-checking
its live gesture/visual appends a PENDING `MV-N` row itself — manual op + which
extractions/fixes it discharges + a fixture hint. Don't wait for a future re-mine.

**Why a shift register.** The debt is large and each item needs its own
context-dig (exact menu path, element ids, fixture, edge cases) to turn into
runnable manual steps. Doing them all at once is expensive and produces a wall of
instructions nobody executes. Instead we process **one item per loop**: a loop
pulls the head of the PENDING queue, generates an explicit USER TODO block for it,
and shifts the head off so the next loop starts on the next item.

Items are **deduped by manual operation, not by extraction number** — one live
gesture (e.g. the design-mode cluster Move/Rotate commit) validates several
extractions at once (#71/#78/#79/#80/#81). Each entry lists every extraction / fix
it discharges.

---

## The loop protocol (what each `/loop` iteration does)

1. **Read this file.** The next item is the one marked `▶ HEAD` in the PENDING
   queue below (top of the list).
2. **Dig the context** for that one item: grep the codebase for its real UI entry
   points — menu labels, button/element ids, keyboard shortcuts, the fixture that
   exercises it. **Verify the fixture actually exists** (`ls workspace/` /
   `Examples/`); if none does, say so in the block and either name the closest one
   or flag that a fixture must be built first.
3. **Write the USER TODO block** into the GENERATED section (append, newest at the
   bottom). Structure every block as: **SETUP** (which file to load, how to reach
   the feature) → **MAIN CASES** (numbered, the happy paths) → **EDGE CASES**
   (numbered, the things likely to silently break — boundary inputs, cancel/revert,
   re-edit, cross-layer effects) → **PASS CRITERIA** (what "it works" looks like,
   precise enough to catch a regression) → **WATCH FOR** (known-suspect behaviors,
   e.g. a flagged latent bug to confirm/deny).
4. **Shift the register:** move the processed item's PENDING line into the DONE-
   GENERATING list (it stays in the queue conceptually, just past the head), move
   the `▶ HEAD` marker to the new top PENDING item, and update the counts + the
   `## Next loop` pointer at the bottom.
5. **Commit:** `docs(manual-debt): generate manual ops for <item-id>`.
6. **When the user later runs a block and reports back,** move that item from
   GENERATED → **VALIDATED** (pass) or **REGRESSION FOUND** (fail, with a one-line
   note + open a fix). That transition can happen in any loop, out of band. When an
   item is VALIDATED, its runnable GENERATED block is **deleted** (the VALIDATED
   summary replaces it) to keep this file lean.

**Loop ends** when PENDING is empty (every item has a generated block). A second
pass over GENERATED → VALIDATED happens as the user actually executes them.

---

## Register state

**Reconciled 2026-07-13 (docs-cleanup audit).** The block previously carried **three mutually contradictory
counts** (102 = 92+2+8, then GENERATED 1 / VALIDATED 9, then "90 pending rows" — against 95 actual index rows),
and 9 already-VALIDATED rows plus 1 FAILING row were still sitting in the PENDING index, so the queue
over-reported the work left. Counts below are derived from the actual index, not hand-maintained.

- **PENDING (genuinely open): 86.** The index now holds 87 rows: 86 pending + MV-5 (generated, see below). Includes MV-38 and MV-SWEEP, added 2026-10-07.
  *(Was 84/85 — `MV-PHOTO-1`/`MV-PHOTO-2` struck 2026-07-30, see "Retired" below.)*
- **GENERATED (block written, not yet run): 1** — MV-5.
- **VALIDATED: 12** — **MV-ALPINE-GPU (2026-08-07, user-confirmed in app — all pass)** — the whole
  Alpine GPU arc, hand-exercised end to end: GPU-availability popup; the Job Wizard's new step 1
  ("Where it runs" — local hardware probe, Alpine partition table with wait/relative-speed/SU, node
  selection) and the step-3 SLURM inspection block; submit review close-on-submit + double-submit
  guard, with upload/prepare progress and stages; cluster-chip ⇄ wizard state sync; live metrics on
  a running job **including ns/day**; health card populating on reconnect; the one-frame display
  fetch for a running cluster job plus its "Snapshot at step N" label; and the progress bar carried
  forward while signed out, re-anchoring on sign-in.
  **Never entered the PENDING queue** — it was shipped and validated inside one arc, so the debt
  was discharged before it could be mined. Counts above are unaffected.
  **Not covered:** the CPU-partition path (`cpu-normal` is still docs-derived, never sbatch-tested),
  and `just smoke` — the console-error gate stayed blocked by a running NAMD production job
  throughout, so this is a hand-validation, not a smoke-gated one.
- **VALIDATED: 11** — **MV-CLUSTYLE (2026-08-01, user-confirmed in app)** — per-cluster colour + opacity
  across all seven geometry families, incl. the per-nucleotide atomistic fix. The one caveat the user
  accepted: surface still resolved per STRAND at validation time. **That caveat is now GONE** —
  the backend ships a per-vertex nucleotide table (2026-08-01), so the surface resolves per
  nucleotide like everything else. Worth one re-look in app: with two clusters coloured, a
  scaffold-spanning SURFACE should show both colours and match the bead view.
  MV-1, MV-2, MV-3, MV-4, MV-6, MV-7 (all 2026-06-07), MV-LNK (2026-06-07),
  MV-OXDNA (2026-06-14), MV-OXNATIVE (2026-06-20), MV-OXREPS (atomistic 2026-06-21 + trajectory scrub/play
  2026-06-22; surface + flex-map lightly owed). **Struck from the PENDING index 2026-07-13** — they were
  double-counted there for a month.
- **PROMOTED BUGS: 2** — MV-OXSTALE → ISSUE-22 and MV-8 → ISSUE-23 on 2026-08-08. Neither remains in
  the pending count.
- **ID collision resolved 2026-08-08:** the Plan Run overlay formerly called MV-32 is now MV-37;
  MV-32 remains the Chain Simulations sidebar item.
- **Blocked, not pending** (can't be run on either dev machine as-is — don't queue them):
  **MV-ENGINES** (needs a machine with engines *missing*; both dev boxes have every engine installed),
  **MV-34** / **MV-35** (Run button is gated on a real mrDNA/ARBD install).
- **Likely obsolete:** MV-22…MV-27 validate intermediate U2/U3 job-list slices in a stacked-panel UI that
  the Simulate-panel overhaul is actively replacing; MV-28 + MV-30 describe the *replacement*. Collapse
  MV-22…MV-27 into MV-28/MV-30 rather than hand-driving a UI that's being deleted (≈78 open if you do).
- **Retired 2026-07-30 (plan audit): MV-PHOTO-1 + MV-PHOTO-2.** Both validate photo-mode **v1**, which was
  archived wholesale to `frontend/archive/photo_mode_v1/` on 2026-07-29. Every control they instruct you to
  drive — Environment dropdown, Bloom, Mirror floor, the Exposure slider, fluorophore emissive, Sun — no
  longer exists in the shipping photo tab, and their unit pin (`frontend/src/scene/photo_renderer.test.js`)
  moved out of the vitest `include` glob with it. **Not "unvalidated debt" — unrunnable.** The one fix that
  survived into v2 (ACES tone mapping) is unit-pinned in `src/scene/photo_mode.test.js`. Full rows remain in
  the archive; context in [memory/project_photo_mode_archive.md](memory/project_photo_mode_archive.md).
- **Cluster multi-select gestures — browser-driven 2026-07-09** (discharges the additive-click part of MV-MRSEL):
  on `workspace/2x4_Hinge_autoscaff_test1.nadoc`, all four paths driven with real synthetic gestures, 0 console
  errors. Still human-eye only: the green multi-cluster glow's appearance. Rewrite MV-MRSEL down to that one check.

---

## REGRESSION FOUND (user-confirmed fail → fix opened)

### MV-OXSTALE — PROMOTED TO ISSUE-22 (2026-08-08)
Snapshot-restore staleness in the oxDNA display. The bug has **persisted across multiple fix rounds**.
This is **not validation debt — it is an open bug**. Its live owner is now `issues_ledger.md` ISSUE-22;
this historical note remains only to preserve the user-confirmed provenance. It was sitting in PENDING where it
read as "not yet checked" rather than "checked and broken". It should be filed in `issues_ledger.md`
and worked as a real issue; leaving it here hides it.

### MV-3 (2026-06-07) — two issues found running the block → **FIXED + re-validated same session** (see VALIDATED)
1. **Fixed levels still let a single click select a strand.** In domain / end / xover
   (and cluster) level, a click on an element that wasn't that type "soft-fell" to
   selecting the whole strand. Fixed: each fixed level now selects ONLY its own type;
   a mismatched click is a **no-op** (current selection kept). `selection_manager.js`
   `_v2HandleBead` / `_v2HandleCone` / `_v2HandleArc` — removed every `_selectStrandV2`
   fallback (cluster/domain/end/xover). `strand` level still selects the strand.
2. **Lasso crossover highlight ≠ single-click highlight.** Lasso/additive multi-select
   drew a cyan arc-line recolor + green glow spheres; single-click draws a green glow
   tube. Fixed: multi-select now renders the **same green glow tubes**
   (`design_renderer.setSelectionArcs` / `clearSelectionArcs`, a pooled mirror of
   `setSelectionArc`); `_applyMultiCrossoverHighlight` + the shift-click arc toggle both
   route through it.

## RE-TEST NEEDED (fix shipped, user not yet re-confirmed)

_(none — MV-3 re-validated 2026-06-07; see VALIDATED)_

---

## Next loop

**⚠ THIS LOOP HAS STOPPED SHIFTING.** Last validation: ~2026-06-24. Intake has continued (new MV rows keep
arriving from the sim/coverage loops), so the register is accreting debt faster than it discharges. The
`## Next loop` pointer below sat on MV-8 for a month while the index head moved to MV-29.

**▶ Process MV-29 — Cross-engine oxDNA → NAMD handoff.** MV-8 was promoted to ISSUE-23 after static
inspection proved playback cannot consume `configuration_id`; it is no longer validation debt.

(MV-6 + MV-7 were validated directly by the user 2026-06-07 without generated blocks;
MV-RSZ, the 3D overhang-resize-through-boundary fix, was pushed PENDING this session.)

## PENDING queue — index (ordered; first row = next loop processes this)

- **MV-38 — Human-motion live VR/Witness (2026-09-22), PENDING.**
  October 5 menu audit follow-up: confirm physical comfort/readability of all
  sidebar tabs, padded legacy menus and wrapped long labels. Verify Confirm
  dismisses Extrude and its right-hand menu naturally, including recovery after
  a rejected commit. The reusable Menu formatting review atlas and submitted-eye
  controller tests cover software behavior; through-lens readability remains open.
  A complete initial live menu tour passed; final steady-fast attempts hit the
  existing replay-lateness guard (153/155 ms against 150 ms), so timing acceptance
  remains open. [Menu audit and retained attempts](docs/audits/vr_menu_formatting_20261005.md).
  October 5 Extrude follow-up: review through-lens legibility of the frosted painter,
  gray existing-cell rings, and coarse/fine wheels beside the main length readout.
  Verify comfort while watching the model preview and adjusting either wheel.
  Reproduce from Debug → VR Tours & Tests → Extrude beside an existing 1x8 platform.
  Native render/input and source-coordinate checks do not establish physical comfort.
  Tools/settings-menu follow-up: larger 60mm adjustment rows at default scale need physical-headset
  legibility/comfort review; verify edge picking and adjacent-row separation.
  Native bounds regression and submitted-eye evidence do not establish through-lens comfort.
  Wheel follow-up:30mm travel per detent at default scale (was10.5mm); check
  precision versus arm travel and flick/controlled-release comfort.
  Source-plane field follow-up: verify XY/XZ/YZ legibility and selection through the
  physical headset. Native stereo/mirror/actual desktop checks passed; the original
  menu size missed one `variable_deliberate` reach (other three presets hit).
  Evidence: `.development-artifacts/vr-extrude-from/validation.md`. This validates
  a draft field, not DNA creation; blunt-end/freeform and VR commits remain deferred.
  On an isolated scene, inspect a seeded reach and compare physical mirror/Witness motion; verify
  intentional overshoot, target misses, release on interruption, and pacing logs.
  Calibrate a BEHAVIOR segment's source-to-OpenXR origin/axes and controller aim
  correction before replay. Headset pose must stay physical. Automated tests cover
  native IPC, script parsing and controller pixel identities. Live run-03 verifies
  both-eye controller visibility, offscreen rejection and menu hit/miss outcomes;
  user confirmed the desktop demonstration. Four-preset Extrude paint/erase passed;
  variable profiles overshoot wheel detents (vr-extrude-probe/validated-matrix).
  Unified inspector adds captured stereo picking, bounds/rays, input ownership,
  scene hiding and profile-run controls. Human validation still needs desktop
  readability, through-headset agreement and comfortable use of these overlays.
  Hide the chiral fixture after scene-dependent tests. Human fidelity and wheel
  usability remain unvalidated. Runbook:
  `docs/vr_human_motion.md`; fixture: generated seed-42 trace under
  `.development-artifacts/vr-human-motion/`.

**83 pending rows** + MV-5 (generated). Reconciled 2026-08-08: MV-8 was promoted to ISSUE-23;
MV-22 through MV-27 were obsolete intermediate Simulate-panel slices and were consolidated into
MV-28/MV-30; the second MV-32 was renumbered MV-37. Full rows are in the archive's `## PENDING queue`
section — open only the one being processed.

- **MV-29** — Cross-engine chain: oxDNA relax → NAMD (P3) real handoff — with a completed oxDNA relaxation j…
- **MV-30** — Simulate section: one collapsible header + static engine headers + Periodic MD gone — open the…
- **MV-31** — Context Run/Stop/Resume button (oxDNA + NAMD) — with a real running/stopped job. Press Relax →…
- **MV-28** — Engine selector + Simulate section (U4) — collapse the 5 stacked engine panels behind one sele…
- **MV-FLDEL** — Delete a forced ligation / crossover from the 3D view (in-app) — at the xover selection level …
- **MV-MRDNA-PANEL** — mrDNA / ARBD / CUDA rows in Help ▸ MD Engines (in-app) — open Help ▸ MD Engines and confirm th…
- **MV-MRDNA-JOBS** — mrDNA relaxation panel — run + monitor + CG display (in-app) — open the Dynamics tab; the new …
- **MV-CANDO-JOBS** — CanDo FEM shape-prediction panel — run + monitor (in-app) — open the Dynamics tab; the new Can…
- **MV-CANDO-FIELD** — CanDo FEM E-field + Anchors cards — mimics of the oxDNA cards (in-app) — open the Dynamics tab…
- **MV-NAMD-EFIELD** — NAMD Electric-field card in the MD launch panel (in-app) — open the Dynamics tab → Molecular D…
- **MV-NAMD-ANCHORS** — NAMD anchors picker in the MD launch panel (in-app) — open the Dynamics tab → Molecular Dynami…
- **MV-MRDNA-NAMD** — mrDNA fine-stage → NAMD managed-MD seed + panel button (in-app) — the mrDNA panel (Dynamics ta…
- **MV-MRDNA-SEED** — mrDNA fine-stage relaxation → GROMACS MD seed (end-to-end) — the new POST /api/design/export/g…
- **MV-SCAFMENU** — Unified scaffold context menu (in-app) — load a design with a scaffold that has both dsDNA and…
- **MV-MRSEL** — Selection-driven Move/Rotate + revamped panel (in-app) — load a cluster-bearing design (Exampl…
- **MV-SCRYWITNESS** — ScryWrite live VR Witness Mode — run the canonical witness-menu script against `native/vr_viewer/examples/triangle.nadocvr` on the Vive; confirm the physical HMD stays freely observer-controlled, the ghost controllers and corrected 72-degree/16:9 scripted-head frustum face the expected direction, the head-following actor-eye monitor is upright and binocularly comfortable, Options → Tools → Move Rotate is visible and highlighted in sequence, left-menu pause/resume and right-menu single-step work, and a deliberately wrong `expect hover` freezes with a legible red failure marker and no held scripted button. Automated replay/state/hit checks plus the strict `Chiral_test`-derived projection export cover deterministic pose and framing, but cannot establish stereo correctness, physical scale, legibility, or comfort. Physical left-eye mirror motion and through-lens parity are now hand-confirmed for the room grid and framed asymmetric origami; SteamVR idle suppression has a labeled fallback. The live mirror now adds application-side pixel sampling and predicted-time JSONL with `BLACK`, `STABLE`, `FROZEN?`, and `CHANGING` states plus same-pass design/grid/overlay stencil coverage. A live mutation distinguished `GRID ONLY` from the framed `DESIGN+GRID` case. `just scrywrite-frame` now provides reproducible view-relative placement with named orientations and recorded parameters; paired front/top runs are retained. Remaining checks: right-eye behavior, menu/Witness-panel inclusion, aspect-preserving resize, actor monitor comfort, and deliberate moved-head validation of `PX CHANGING`. Per-object IDs/depth, compositor acknowledgement, and side-by-side capture are not implemented.
- **MV-CONNLINK** — Duplex / ds-linker as a MOVABLE LINK in a constrained drag (in-app) — load workspace/2x2_OH_te…
- **MV-CONNTETHER** — Connected overhangs constrain a regular cluster's move ("Constrained (tethers)") (in-app) — lo…
- **MV-DUPMENU** — Duplex overhang right-click routes orientation to the gizmo; standalone keeps the panel (in-ap…
- **MV-DUPTAUT** — Overhang-duplex "Constrained (taut bonds)" free-until-taut drag (in-app) — load a design with …
- **MV-DUPPIVOT** — Overhang-duplex cluster rotation-point dropdown + gizmo spin (in-app) — load a design with an …
- **MV-E2R** — End-to-root Apply regenerates B as A's RC binder (in-app) — load a design with two extruded ov…
- **MV-E2R-RELAX** — End-to-root Relax = kinematic solve closes the splice junction (in-app) — with an APPLIED end-…
- **MV-EXT-ADD** — Additive empty-space extrude (no longer wipes the part) — open a populated design (Examples/6h…
- **MV-SWEEP** — Tools → Sweep lattice picking: in step 1 select cells by mouse on new XY/XZ/YZ planes and a bent existing end, then Next. Verify step 2 hides the lattice, shows the anchored swept bundle, and Previous preserves the footprint/path. Also launch from a selected assembly instance and save the result back. Browser tests cover actual scene-point clicks, gizmo translation, blunt-end right-click → Sweep, both steps, continuation, history edit, undo/redo, and reload; popup screenshots were inspected. Multi-plane lattice raycast picking and assembly save-back remain manual checks.
- **MV-OXCHAIN** — oxDNA chained field runs + full-lineage trajectory view — load a sequenced design (workspace/6…
- **MV-SOLVPREP** — Live NAMD-seed solvation progress bar + ETA + hang detection — load a sequenced design (worksp…
- **MV-OXEQUIL** — oxDNA equil-readiness: auto-escalate instead of crashing at equil — load a large strained sequ…
- **MV-MDSPIN** — MD-job running indicators (spinners + Health card) — load a sequenced design, start an MD (NAM…
- **MV-OXSEED-NAMD** — oxDNA→NAMD seed runs the restrained ladder without blowing up — load workspace/6hb_sim_tests.n…
- **MV-OXLIVE-CUDA** — Live oxDNA field session is snappy on a real design (now CUDA + in-memory readout) — load a se…
- **MV-5** — (generated — see GENERATED) Assembly right-click context menu: right-click a part → linker-rel…
- **MV-RSZ** — 3D overhang-resize through the scaffold boundary: select a staple end whose tail extends past …
- **MV-SCAF** — Section-router scaffold routing of irregular multi-section designs (teeth / dumbbell), seamed …
- **MV-OXDNA-CONFIG** — Clicking an oxDNA job repopulates every card with that run's conditions: load a sequenced desi…
- **MV-BTNBUSY** — oxDNA / MD Start + Stop buttons are spam-proof (immediate spinner + gray-out) — load a sequenc…
- **MV-TRAJ-KF** — Trajectory keyframe plays an oxDNA trajectory in an animation — load a sequenced crossover-rou…
- **MV-OXLIVE** — OxDNA display follows a RUNNING job + next-frame countdown: load a sequenced crossover-routed …
- **MV-BENCH** — Dynamics-panel Benchmark cards (oxDNA + NAMD subsections): load any design → Dynamics tab → ex…
- **MV-ANCHGLOW** — E-field + anchor setup viz: load a sequenced design → Dynamics → oxDNA → open Electric field c…
- **MV-CONJ** — Conjugate Manager — design an azide-oligo conjugate: with a design that has overhangs AND an i…
- **MV-ENGINES** — MD Engines install/status — the MISSING-engine paths (this machine has every engine installed,…
- **MV-DELDEP** — Feature-log delete = roll back geometry + dependents dialog: build a design with a few feature…
- **MV-9** — Assembly open from library: open a .nass from a library row → enters assembly mode cleanly | #…
- **MV-10** — Autosave write-back + server-restart recovery: workspace-backed file + edit burst → debounced …
- **MV-11** — Two-real-tab cross-doc sync + co-editing "saved" badge sibling indicator | fixes #2 #4 | same …
- **MV-12** — Overhang-binding context menu: right-click an overhang-binding line → Bind/Unbind/Delete | fix…
- **MV-13** — FRET / fluorescence glow: fluorophore-labeled design → View menu Fluorescence / FRET toggles →…
- **MV-14** — Representation option sliders real mouse-drag (not JS-dispatch): expand the Representation sid…
- **MV-15** — Properties panel for an overhang-/assembly-anchored protein: select a protein attached to an o…
- **MV-17** — File-load progress overlay: open this tab as a part editor (?part-instance=<id>&assembly-doc=<…
- **MV-18** — Blunt-end (domain-end) menus: load a design → left-click a rendered blunt/domain-end ring → th…
- **MV-19** — Force-Crossover tool (3D forced ligation) live gesture/visual: load a design → click the fxove…
- **MV-FLKEY** — x-key forced ligation live gesture: load a design → engage the End selection level (End filter…
- **MV-16** — Atomistic / surface representation VISUAL: load a design → F6 VDW (space-fill atoms render, CG…
- **MV-PRIM** — Primitive hover-preview animation VISUAL: Tools → Add Primitive → the right-sidebar Primitives…
- **MV-PRIM-FACE** — Add a primitive onto an existing part's FACE (beam, flat end): open a part with exposed blunt …
- **MV-CIRCLE** — Parametric "Circle" primitive gesture/visual: New Part (empty) — try BOTH a HONEYCOMB and a SQ…
- **MV-PRIM-PLACE** — Primitive placement gesture/visual: New Part (empty) → Tools → Add Primitive → select a 6HB ca…
- **MV-OXDNA-SEED** — oxDNA → NAMD seed handoff (Phase 2) live gesture + physics payoff: load a sequenced crossover-…
- **MV-FLEXSIM** — Flexible ssDNA run follows the oxDNA/MD relaxed frame (was: stale geometric arc): load a desig…
- **MV-DELJOBS** — Delete-file → job-folder cleanup popup: in the welcome screen Library panel (and the file-brow…
- **MV-OXTRAJ** — oxDNA continue-production + multi-run flexibility map + trajectory player: load a sequenced cr…
- **MV-OXSPIN** — oxDNA running-job spinners (live animation): load a sequenced crossover-routed design → Dynami…
- **MV-OXRESUME** — oxDNA resume killed job + mid-run flexibility map: load a sequenced crossover-routed design → …
- **MV-OXSEQ** — oxDNA undefined-sequence guard popup: load a design that still has undefined bases — either fu…
- **MV-EFIELD** — oxDNA E-field setup — direction/magnitude gizmo + anchor picker (live gesture/visual): load a …
- **MV-EXT** — Extrude-tool sidebar rework — live cell-pick build + blunt-end continuation: New Part → Tools …
- **MV-OX-PROT** — Proteins in an oxDNA (DNANM) hybrid relax + display: build/load a design with a conjugated pro…
- **MV-MD-PROT** — Proteins in an all-atom NAMD/GROMACS package (Part B / MD): load a design with a conjugated pr…
- **MV-OXLIVEFIELD** — Ephemeral "Live" oxDNA field mode — in-browser start + gizmo-steer + mutual-exclusion (live ge…
- **MV-OXALIGN** — oxDNA "Align to design pose" for CHILD jobs + Dynamics settings reset on design switch: load a…
- **MV-CLIPBOARD** — Cluster copy/paste ghost — hover snap, conflict tint, click-to-place (live gesture/visual): lo…
- **MV-32** — Chain Simulations sidebar — full authoring round-trip. In Dynamics, expand Chain Simulations, …
- **MV-33** — Chain Simulations — real end-to-end launch + job-list integration. With oxDNA (and/or NAMD) in…
- **MV-37** — Plan Run overlay — author + queue a multi-stage chain (P4) — open the Dynamics tab → NAMD MD p…
- **MV-35** — mrDNA Hard-surface card (M8) live gesture → POST body. In the Simulate section select the mrDNA engine, load a design, expand the new **Hard surface** card. Verify: (a) it renders + collapses like oxDNA's floor card (Side / Offset / Stiffness); (b) ticking **Apply** reveals the controls and clicking **Coarse** posts POST /mrdna/jobs with `surface:{dir,offset_nm,stiff}` matching the card (intercept in devtools Network, or confirm the ARBD run installs the wall); (c) with a field ON + surface aimed straight INTO it (e.g. field −Y, side −Y-below) the "needs an anchor" toast does NOT block the launch (deposition exception), while a same-side/parallel surface still blocks. Payload threading + DOM presence are headless-pinned (mrdna_jobs_panel.test.js surface parity + oxdna_floor_setup.test.js custom-ids + engine_capabilities.test.js live-DOM census); this owes the live card-gesture→request check (the `_launch` wiring). Needs a real mrDNA/ARBD install (Run button is gated on availability), same as MV-34. Fixture: any 6HB `.nadoc`.
- **MV-SYSMON** — System-monitor CPU/GPU/RAM sparklines (live visual) in each engine's Graphs-and-Metrics card. In the Simulate section, for EACH engine (oxDNA, NAMD, CanDo, SNUPI): load a design, expand the engine's **Graphs and Metrics** card, then click the **System monitor** sub-toggle at its top. Verify: (a) it expands to three rows (CPU / GPU / RAM) each with a minigraph + a right-aligned value label; (b) with a job running (or just under load) the sparklines scroll left→right and the value labels update ~every 1.5 s (CPU `NN%`, GPU `NN% · x.x/y.y GB`, RAM `NN% · x.x/y.y GB`); (c) on a CPU-only box (or idle GPU) the GPU row reads `n/a` / flat and the CPU+RAM lines still animate; (d) collapsing the sub-toggle (or the whole card, or hiding the browser tab) STOPS the polling (no `/system/resources` requests in devtools Network); (e) the lines fill 0–100% (not autoscaled). Backend endpoint + shaping are pinned (test_system_resources.py) and the factory contract is headless-pinned (resource_monitor.test.js: toggle-gates-poll, cadence, buffer-roll, labels, n/a; sparkline.test.js: layout math) — this owes ONLY the live canvas-draws + poll-cadence visual, which could not be smoke-checked because a NAMD production job was running (sim guard refuses a browser drive during a sim). Fixture: any `.nadoc` (whole-machine readout — no specific job needed). Run `just smoke` once the job finishes for the console-error gate.
- **MV-34** — mrDNA E-field + Anchors cards (M6) live gesture → POST body. In the Simulate section select the mrDNA engine, load a design, expand the new **Anchors** card (select a strand/overhang → "Add selection as anchor") and **Electric field** card (tick Apply, set Force/nt pN + direction, try the V/m helper). Verify: (a) both cards render + collapse like CanDo's; (b) clicking **Coarse** with a field ON but NO anchor shows the "needs at least one anchor" toast and does NOT launch; (c) with ≥1 anchor the launch POST /mrdna/jobs body carries `field:{field_pN,dir}` + `anchors:[…]` matching the card values (intercept in devtools Network, or confirm the ARBD run applies the field). Payload threading + DOM presence are headless-pinned (mrdna_jobs_panel.test.js parity + engine_capabilities.test.js live-DOM census); this owes the live card-gesture→request check. Needs a real mrDNA/ARBD install (Run button is gated on availability). Fixture: any curved 6HB `.nadoc`.
- **MV-36** — SNUPI E-field + Anchors cards repopulate on job-select (oxDNA parity). In the Simulate section select the SNUPI engine, load a design, then submit a SNUPI **predict** job with a field ON (Force/nt pN + direction) and ≥1 anchor. After it completes, edit the E-field/Anchors cards to DIFFERENT values (or clear them), then **click the completed job's row**. Verify: (a) the E-field card repopulates to exactly the magnitude + direction that job ran with (and disables if the job had no field); (b) the Anchors card repopulates the anchor chips + relights the purple 3D halo (and clears if the job had none); (c) clicking a *different* job (or a no-field job) updates/resets the cards to match it; (d) this fires only on an explicit row click, never on a background status poll (start a run, watch it poll — the cards must NOT jump while you're mid-edit). Pure config-extraction is headless-pinned (snupi_jobs_panel.test.js `snupiRunConfig`); the card `applyConfig` methods are the same ones oxDNA drives. This owes only the live click→repopulate visual (couldn't POST a completed field job to the shared dev server to hand-check). Fixture: any duplex `.nadoc` the FEM solves, e.g. `workspace/6hb_curved.nadoc`.
- **MV-ION-VFIELD** — NAMD nanopore ion vector field visual quality on a real trajectory. Select a completed nanopore production job with crossings, choose **View ion vector field**, and compare Na⁺ and Cl⁻ at low/default/high arrow density in both **Arrow size** and **Color coded** magnitude modes. Verify: (a) arrows expose the dominant through-pore route without visually overwhelming the cyan RMSF-average origami or grey graphene/aperture; (b) direction and colour/size gradients are legible from several camera angles; (c) graphene representation/visibility remains identical while toggling paths ↔ vector field; (d) before/after window changes show the full staged progress, while repeated view toggles preserve every setting and do not issue another `/ion-paths` request. Pure binning, scene ownership, WebGL rendering, local controls, and the single-fetch invariant are automated; the scientific visual legibility on a representative real trajectory remains human-eye only.

> **History + full rows.** Every MV row (pending detail, generated, validated) lives verbatim in [manual_validation_debt_archive.md](manual_validation_debt_archive.md). Open only the row you're working.
- **MV-OCONN-1** — Overhang Connections panel: create/delete round-trip against a real backend. Load a design with two extruded overhangs (e.g. a hinge). Expand the right-sidebar **Overhang Connections** section, pick A/B in the dropdowns, choose a LINKER variant, set a length, press **Connect**. Verify: (a) the 3D ds-linker bridge appears; (b) a row lands in `#oconn-list` grouped under the pair header; (c) clicking the row re-selects its overhangs + variant; (d) × deletes it with a confirm and the bridge disappears. Then repeat with a DIRECT variant on two equal-length overhangs ("Make complementary"): both overhangs must REMAIN in the overhang list (neither consumed) and the driven tip must relocate onto the driver's helix. All of this is jsdom-pinned (12 vitest spec files) but has never been hand-driven against a live backend. See [[project_overhang_connections_panel]].
- **MV-OCONN-2** — Direct apply/relax visual chain: 3D duplex render + cadnano + gizmo co-rotation. With a direct connection APPLIED (MV-OCONN-1), verify: (a) the display duplex renders at the attach ends; (b) press **K** — the cadnano 2D view shows NO improper crossover (the relocated extrude crossover should have become a ForcedLigation, and `validate_design` should report no "Improper crossover(s) at invalid lattice positions"); (c) press **Bind / Relax** and confirm the pair closes to a ~0.67 nm tip↔root chord via the linker-bridge method (arc-minimize → midpoint re-seat → clash-spin), NOT a swing; (d) rotate the DRIVER overhang with the gizmo and confirm the driven overhang tracks it — **including on a DIFFERENT-length pair**, which is duplex-only (no `OverhangBinding`) and was fixed 2026-07-30 via `_bound_driver_driven_pairs`; (e) grabbing the DRIVEN overhang's own orientation handle is currently a harmless no-op (block/redirect not built). Backend-pinned (`test_direct_connection_unified.py` 10, `test_overhang_binder_rotation.py` 4) but never hand-driven. See [[project_overhang_connections_panel]] + [[project_overhang_duplex_foundation]].
- **MV-OCONN-3** — Sequence preview after a live drag-resize. Load a design with an overhang, **drag-resize the overhang longer in 3D**, then open the Overhang Connections section and select it as side A with a direct variant. Verify: (a) the `.oconn-seq-preview` line under the seq input pads with undefined `N` bases out to the NEW backing-domain length (`overhangDomainLength` = `abs(end_bp-start_bp)+1`, the authoritative length after a drag); (b) pairing colours are anchored at the **attach** sub-domain with excess at the free tip (green = complementary, amber = mismatch/N, grey = excess/undefined); (c) the binding-details preview anchors at the binding's STORED `sub_domain_a_id`/`sub_domain_b_id`, not a guessed polarity. Pure helpers are pinned (`design_queries.test.js` 53, `.seqpreview` 2); the drag-then-open gesture was never checked against a real backend. See [[project_overhang_connections_panel]].
- **MV-AUTOREFINE-FT** — Autorefine **fine-tune pass** live progress + result block on a REAL GPU run (it is always-on and has never been seen against a real engine). In the Simulate section select oxDNA, load a square-lattice bundle (e.g. a 3×6 SQ design; the seeded `3x6x200_test.nadoc` is the cheap fixture), click **✦ Autorefine** and let it converge. Verify: (a) after the uniform secant converges the panel switches to fine-tune progress and shows the `ft_phase` sequence baseline → candidates → edit with per-edit accept/revert readout (the poll loop reads `phase="finetune"`); (b) the result panel's `_finetuneBlock` renders edits-kept + worst-deviation before→after; (c) on completion the toast reads "Autorefine finetuned skips applied" and the **explicit non-uniform** pattern lands in the design (Feature Log entry is revertable/seekable, and the skip marks are NOT evenly spaced); (d) on a homogeneous design it keeps **0 edits** and does no harm; (e) the run's per-iteration jobs are tagged `[AR]`, selectable and stoppable, and the deviation-map toggle still paints. Backend is pinned only against mock/stub engines (`test_skip_finetune.py` 10, `test_skip_twist_tuning.py` 22) and the 4 e2e specs are mocked (`frontend/e2e/autorefine_button.spec.js`) — **no part of this has ever run on a real GPU pass**, and `identify_finetune_edits` still ranks on an unsigned `dev_max` (LESSONS A6 violation, logged in `project_tech_debt`), so a real run may legitimately pick the wrong sign. Needs a CUDA oxDNA build + ~hours. See [[project_regional_autorefine]] (open defect 2) and `project_skip_twist_curvature_sweep.md` (exp34 Gate 2 was designed as this validation and never resolved it).
- **MV-EDITORDOC** — Cadnano editor **multi-document** path (per-doc `X-NADOC-Doc` routing + independent undo stacks). Pushed here 2026-07-31 by `/audit-debt` TD-03: probing confirmed the editor's only e2e coverage is `cadnano_sliceview_positions.spec.js:86` and `autobreak_edges.spec.js:194,257` — **2 specs, 3 `goto('/cadnano-editor')` calls, none with `?doc=`** — so every automated run exercises only the backend `__default__` document. That is exactly where the undo/redo header bug (`api.js:691`) lived. Manual op: from the 3D app open **two different documents** (each main-app tab mints its own `?doc=`), open the editor from each via `btn-open-editor` (named window per doc, so you should get two distinct editor tabs, not one focused). In editor A make an edit (nick a strand); in editor B make a different edit. Verify: (a) B's pathview does not show A's edit and vice-versa; (b) `Ctrl+Z` in A undoes only A's edit — B's stays; (c) neither tab throws *"Feature index N out of range (log has 1 entries)"* (the symptom of a mutation that lost `docHeaders()`); (d) the Feature Log panel in each editor lists only its own doc's ops; (e) a *standalone* editor tab opened directly at `/cadnano-editor.html` with no `?doc=` still lands on `__default__` and is unaffected by A/B (that asymmetry is deliberate — `shared/doc_id.js:16`). Fixture: any two `.nadoc` from `workspace/`. See `.claude/rules/cadnano-editor.md` → *Doc scoping* / *Two header conventions*.

- **MV-VR-AUTOSTAPLE-SCOPE** — VR machine only (2026-10-18; authored on a machine without VR). The
  VR routing panel now mirrors the desktop "Autostaple scope" popup (Cancel / Entire structure /
  Selection only) when Full Autostaple runs with a selection. Covered only by
  `frontend/src/scene/vr_routing.test.js`. Owed: (a) create a reusable VR tour/test (select a
  strand in VR → Full Autostaple → Selection only → one "Region autostaple" feature, unselected
  staples unchanged; repeat with Entire structure and Cancel; with no selection no popup appears)
  and register it in `tools/vr_workflows/tour_catalog.py` (Debug → VR Tours & Tests, group
  `authoring`); (b) through-lens check that the popup text and three buttons are readable and
  reachable. Fixture: any autostapled 6HB part. See
  `docs/audits/feature_history_20261014/session_handoff.md` (region autostaple).

- **MV-EM-EXPORT-LIGHT — Full-scene EM export lighting (2026-11-25), PENDING.**
  Inspect a full Run1 Appearance movie with glow and optional surface illumination
  on the user's GPU, including dense DNA, close-gap hotspots, white/transparent
  backgrounds and long trajectories. Automated optical-scene pixel checks cover
  PNG tiling and encoded changing fields; hardware-specific throughput and
  publication aesthetics remain manual. Illumination is illustrative.

- **MV-EM-SMOOTH — Full Run1 GPU playback appearance (2026-11-25), PENDING.**
  In Plasmonic_test.nadoc, run trajectory EM and play Run1 with Smooth enabled.
  Inspect moving hotspots at close/far particle gaps with the full molecular
  scene visible, including pause/scrub and stage/loop boundaries. Software checks
  verify unequal adaptive-cloud opacity transitions, endpoint buffering, and
  exact-frame restoration; the app flow passes with gold/EM rendered and dense
  DNA hidden for software WebGL. Full-scene hardware frame pacing and subjective
  crossfade appearance remain manual coverage. Intermediate fields are visual
  approximations, not independently solved Maxwell fields.

- **MV-EM-KEYFRAME-EXPORT — Trajectory-keyframe EM movie (2026-11-30), PENDING.**
  In Plasmonic_test.nadoc animation 1, enable **Include EM analysis** on the
  moving-nanoparticle trajectory keyframe and export a short Appearance MP4.
  Confirm that preparation progresses before capture, EM remains visible after
  the trajectory begins, and the hotspot follows the particle motion without a
  stale field. Also hover the disabled control in a no-nanoparticle design and
  confirm its explanation is readable. Automated checks cover persistence,
  selected-range batch preparation, reverse ranges, pose rejection, cache-backed
  smooth endpoints, and the Animation-panel control; this visual/full-GPU check
  remains manual.

## MV-PANELS-1 — Sidebar stack (layout accepted; broader real-file checks remain)

**SETUP:** Open any part, optionally `small_plate.nadoc` as a real-file example.
Do not save fixture changes. See `docs/expandable_panels_implementation_plan.md`.

**MAIN CASES:** Click Appearance twice to open two shared-state columns. Enable
lighting and change a setting in either copy; both must reflect it. Scroll to
different parts of the controls, drag one width, then close one copy with its X.
Hide/reopen the stack; lighting must stay on. Open Simulations and Animation;
check the rail remains immediately to the right of the last column. Repeat with
right-side Visualization copies; its rail stays immediately left of the stack.
Verify matching strip/header colors on both sides and neutral Properties/Plates.

**EDGE CASES:** Fill available width, attempt another panel, shrink the window,
resize individual right columns, use keyboard navigation/resizing, reload saved layout,
and repeat with an assembly. Check duplicate Feature log, Animation, Simulations,
and Plates controls as well as Appearance. No copy should execute an action twice.

**PASS CRITERIA:** Shared settings/actions, separate scrolling/widths, reachable X
buttons, restrained purple/blue/green/yellow header accents, neutral Plates, no
right-sidebar overlap, no scene changes from hiding controls.

**WATCH FOR:** Native input focus, drag controls, dynamic job lists and plot/canvas
widgets in duplicate views. The generated-design browser regression exercises
Appearance synchronization, width/scroll independence, capacity, closing and
lighting persistence; full real-file engine/plot coverage remains user validation.
Animation geometry ownership and unified exports remain stages 2–3. Detached
browser controls were assessed but are not implemented.


## MV-CPD-PROGRESS — PENDING (2026-09-19)

Open Help → CPD progress on a narrow screen and with touch input. Check label
legibility while rotating crowded sugar fragments, scroll the evidence panel,
and pin/unpin an atom or bond. Desktop Chromium menu navigation, structure
switching, bond evidence, rotation, and closing are automated; the desktop
screenshot was inspected. Small-screen and touch usability remain unverified.
Green must appear only for passing available local checks; missing evidence must
remain gray, and overall readiness must not imply a production-ready CPD.

## MV-ALPINE-RESTART — PENDING (2026-09-13)

Verify the NAMD restart warning and preserved-attempt row in the running app after
local NAMD simulations finish. `just smoke` was refused by `sim_guard` because a NAMD
simulation was active; the guard was not overridden. Fixture: active `2f281ba1a83a`
and preserved `594917c0d119` / 24hb_0xT. Open the warning, verify 120.64 ns preserved,
close without acknowledging, reopen and explicitly choose **I understand**, then
refresh and verify history remains accessible without an alert. Verify the preserved
entry has disabled run controls and is not an independent ensemble replica. Use
`frontend/e2e/alpine_restart_notice.spec.js` for the mocked acknowledgment check;
do not acknowledge a real user's incident merely to run an automated test.

- **MV-38 — PENDING — Mobile gold/strep/biotin/DNA playback (2026-09-16).** In an isolated review workspace, apply one streptavidin tetramer, generate biotinylated DNA, create a CUDA oxDNA job and inspect trajectory playback: core, coating and bound pocket must move together while DNA flexes; restore must recover the authored display. API and native CUDA checks pass; live browser gesture/display was not exercised. See `docs/oxdna_mobile_strep.md`. Delete disposable review outputs afterward.

## MV-ANNOTATIONS-1 — PENDING (2026-09-18)

Annotations tab (right sidebar). Automated: vitest for model/targets/layout/controller/overlay/panel plus
`frontend/e2e/annotations.spec.js` (target capture, text/icon gating, highlight object present, manual
drag pins across a camera move). NOT hand-checked: (a) highlight glow size/visibility at low zoom on a
real multi-helix design, (b) how each callout type (elbow / straight / rounded / shelf) looks over dense
geometry and at Size 2.5×, (c) base / end / domain / cluster / crossover targets on a loaded `.nadoc`, plus placement quality (least design covered, no jitter while orbiting) on a dense multi-helix design and with a real protein / gold particle,
(d) `just smoke` (not run), (e) a real save/close/reopen of a user `.nadoc` with annotations (automated: autosave → file on disk → import round-trip only). See `memory/project_annotations.md`.

## MV-SEPT-MEMORY — PENDING (2026-09-19)

On an isolated large MD trajectory, force the supported JSON transport fallback and scrub/play
past the coordinate-cache budget; inspect heap/GPU memory and representation switching. Typed
array accounting, eviction, and precision have unit regressions, but no large-trajectory browser
memory measurement was performed. Preserve exact requested frames and allow one foreground
page when it alone exceeds the budget. See `docs/maintenance_2026_09.md`.

## MV-VIEWER-PERF — PARTIAL (2026-09-20)

Static Full Voltron production A/B is complete: five measured runs per build on the
user's RTX 2080 SUPER, plus a separate BA confirmation. Initial gates pass;
median FPS 42.34/42.78, p95 26.0/26.6 ms, identical restored overview screenshots,
and restored controls. Tail spikes are retained in the audit. See
`docs/audits/viewer_ab_production_20260920/README.md`.

For subsequent extraction checkpoints, use Help → Open Log → Performance
comparison with VoltronCoreArmV2. Capture one warmup and five 20-second orbits per
variant, then paste Copy latest metrics records. Verify camera/controls restore,
protein/nanoparticle visibility, and that changing tabs/viewport invalidates a run.
Use cube_pore for separately labeled Full/atomistic recorded-playback captures;
do not start simulations. Automated browser capture and teardown checks do not
replace real-device timing or visual acceptance. See `docs/viewer_performance_manual.md`.
<!-- Viewer bridge: local API automation reuses the manual frame capture. -->

### MV-VIEWER-BRIDGE — real-device evidence and visual acceptance

Local development bridge and controller can inspect the connected browser, open
native parts/assemblies using the standard file lifecycle, capture repeated orbits, and retrieve
canvas PNGs outside timing. Unit and actual-app checks cover command isolation,
stale-build rejection, pixel availability, and controls restoration. Manual visual
review of Voltron's protein/nanoparticle and cube_pore's trajectory-specific content
remains required; screenshots do not prove scientific or assembly-asset parity.
Static production-build measurements now pass; browser/OS matrix, standalone
viewer and live meeting measurements remain pending. See
`docs/viewer_performance_manual.md` for reproducible commands and retained evidence.

### MV-PREPARED-VIEWER — experimental static package (2026-09-20)

Check exported `.nadocview` snapshots in `/viewer.html` on real target GPUs: orbit,
pan, multiscale wheel, double-click center and reset; repeated load/close memory;
protein/nanoparticle appearance; saved camera/representation parity. The software
renderer establishes same-pose Voltron pixel parity, but cannot certify interactive
performance of its six-million-triangle scene. The small-scene app exercise covers
pointer gestures and invalid-file preservation. Real-device package A/B, browser/OS
matrix, scientific selection, shared assembly shaders, atomistic impostors,
recorded cube_pore playback and meeting traffic remain open. See
`docs/prepared_viewer.md` and the earlier decoder-only A/B evidence; do not transfer
that earlier performance verdict to the new standalone viewer.

### MV-PREPARED-LAN — two-device invite test (2026-09-20)

Production browser automation covers invite/name entry, auto-download, orbit,
performance dialog, and host-disconnect indication. HTTP host tests cover denied
invites, same-origin joining, four-session limit, package protection, exact static
file routes, expiry and listener shutdown. A real laptop must still confirm the
Windows LAN/firewall path, supported WebGL rendering, Full protein/nanoparticle
appearance and interactive metrics. This prototype is trusted-LAN HTTP; encrypted
remote transport, session roster/slot management, highlights and follow remain
open. `main.js` receives no additional lines for this LAN-host step.


### MV-SHARE-LINK — Help menu / laptop route (2026-09-20)

The actual Help menu, prepared export, clipboard copy, independent alpha/beta
links, guest name entry, correct part title, cookie isolation and individual/all
revocation are covered by the isolated `share_link.spec.js` app check. Native
Windows host/control access also works after separating Node output from the
interactive console and using Windows-side control transport for WSL. A real
laptop still owns the same-LAN/firewall reachability, visual content and GPU
performance check. Current links are frozen snapshots, not live editing or shared
highlights. `main.js` delta for this step: +2 lines of import/factory wiring.

### MV-INTERNET-SHARE — browser-only remote guests (2026-09-20)

Local production HTTPS browser check passes password denial/acceptance, cookie
security, package auto-loading, independent pointer orbit and disconnect. The Help
menu copy/share/revoke regression passes. Provider approval is complete and a browser loaded Voltron through the public
relay with normal certificate validation and no prompts. A separate physical
laptop and four-participant Voltron transfer/GPU measurements remain open. Guests must see no install, account, certificate or file-download
prompts. Stop and expiry must remove only NADOC's public route while preserving
the user's private editor route. This step adds zero lines to main.js.

### MV-PRESENTER-PERSPECTIVES — real-device camera sharing (2026-09-20)

The camera-only phase uses a separate presenter invitation with opt-in Jump/Follow.
Browser tests cover independent guests, direct-input escape, late join, four
participants, presenter disconnect and guest offline/reconnect. Review Voltron on
two physical machines over the public route: motion smoothness, sudden changes of
viewpoint, all three navigation modes, Pause, network interruption, and immediate
return to guest navigation. Measure independent orbit with incoming camera traffic
and add an explicitly labeled Follow capture before declaring performance parity.
Current repeatable captures deliberately exit Follow and pause presenter broadcast;
they cannot certify Follow FPS. Scientific highlights/assembly identity and
recorded cube_pore playback remain later milestones. New-phase main.js LOC delta: 0.

### MV-PRESENTER-RETURN — uninterrupted guest attendance (2026-09-20)

Exercise Leave presentation → privately open a different file/version → Return,
and close/reopen the presenter invitation while a physical laptop remains joined.
Guests must keep the same URL, name, snapshot and independent camera, with no
re-sign-in or file transfer. Presenter sign-in/slot survives absence until meeting
expiry. Automated HTTPS browser coverage checks these actions, private-file
isolation, guest cookie identity, no guest rejoin/reload requests, and presenter
re-entry without input. Verify normal expiry/Stop still ends hosting; this is not
permanent public access. main.js LOC delta: 0.

### MV-EDITOR-BROADCAST — live editor visuals and large-design costs (2026-09-20)

Verify the Help broadcast toggle on VoltronCoreArmV2 and cube_pore using the real
host GPU and a remote laptop. Compare A=off, B=on camera-only repeatable orbit with
identical camera/viewport/representation and warm cache; paste the existing
`[NADOC_VIEWER_PERF v1]` records. Then enable visualizations and capture color,
section, and active-pane changes, retaining `[NADOC_PRESENTATION_UPDATE v1]`
bytes/time records. Check pause/file-switch privacy, guest-independent orbit, and
section-cap appearance. Large prepared-scene replacements may cause transient
rebuild stalls; no real-GPU parity claim is made yet. Full-layout multi-view,
semantic highlights, unsupported shader adapters and recorded playback remain
separate milestones. An older running host requires an explicit meeting restart
before using the new protocol. main.js LOC delta: 0.


### MV-TRAJECTORY-SHARE — Full clips on real guest hardware/WAN (2026-09-21)

Prepare a short cube_pore NAMD Full clip (water off), send the internet invitation to
an ordinary laptop, and exercise play/pause/seek, independent orbit, late join,
reconnect and presenter absence. Check exact paused coordinates against the source
and include graphene/ion overlays in a separate capture. Validate Windows host control
transport, Chrome/Firefox/Safari, and four total participants. Compare 4/8/15/30
requested samples/s and retain Copy trajectory metrics plus hardware render-loop
measurements. Current repeatable orbit pauses sample application, so it cannot
certify render FPS during playback. Record actual guest throughput and source-frame
lag; simulated throttling is not a real WAN/Funnel measurement. No 30 FPS acceptance
claim yet. Clips are bounded (120 samples, 128 MiB host compressed budget, 32 MiB guest
raw cache); disk-backed long recordings, molecular compression/interpolation, atomic
pause refinement, and assembly/multi-view temporal adapters remain later work.
main.js LOC delta for this slice: 0 (one existing init's arguments extended).


### MV-UNIFIED-SHARING — same guest invitation across content changes (2026-09-21)

On a real laptop/WAN connection, join once, update the selected presentation from
static view to a Full clip and back, and verify independent orbit, unchanged URL,
password and sign-in. Inspect presenter Leave/Return after updates, cancellation,
and end-of-meeting expiry. The normal MD Play button remains private; prepared clips
use the shared playback controls. Older hosts need a one-time explicit protocol
restart after their current meeting. main.js LOC delta: 0.


### MV-PERIODIC-IMAGES — sparse periodic-neighbor appearance (2026-09-22)

Inspect View periodic images in Box and solvent on a long origami and a dense plate.
Orbit and zoom out to compare six face neighbors with the central structure; assess
point opacity/size and recognizability when the 12,000-point cap subsamples a large
structure. Browser checks cover real geometry, independent toggles, shared buffers,
and cleanup; visual legibility across designs still needs a human check.
main.js LOC delta: 0.

### MV-REPRESENTATION-SHARING — translucent overlay appearance (2026-09-24)

**Status:** PENDING — automated guest rendering and scene round trips pass; real-device visual comparison remains.
**Charter:** Share a representative large design in Hull Prism, Cylinders, mrDNA
Coarse/Fine and oxDNA. Compare host/guest geometry and colors, then combine three
layers with different opacity and separation. Orbit both sides and check bead/rod
occlusion, lighting and layer ordering. Move/resize a view volume and confirm its
local representation and visible outline update for guests. Guests should retain
independent camera control. See `docs/audits/representation_sharing_20260924.md`.
For independent volume displays, also compare overlapping local color schemes,
rotated box/hex hull openings, and interaction speed with several volumes on a
large design. Small-design and enclosed-volume pixel checks pass; see
`docs/audits/view_volume_display_20260924.md`.
During a remote session, create an overhang, resize an end, and extrude a bundle
on a representative large design; check update latency and guest camera continuity
in native and multi-overlay views. Small-design automated edit coverage passes;
full-snapshot throughput needs real-device validation.

- 2026-09-24 mobile shared viewer: Chromium phone emulation verifies sign-in, landscape layout and actual touch rotate/pinch/pan; physical iPhone Safari/Android Chrome rotation, resume, GPU memory and thermal behavior remain pending. See `docs/audits/mobile_viewer_implementation_20260924.md` for the phone acceptance sequence.

- 2026-09-27 native VR focus navigation: with the Vive, open both sidebars, use
  each trackpad to focus gray/enabled buttons, switch tabs and page, activate with
  the matching trigger, then center-click or deliberately aim to restore pointing.
  Check amber focus visibility, haptic strength and 450 ms handoff comfort. Repeat
  in the detailed Tools menu; verify the right radial shortcut with its menu
  closed. Synthetic live checks are recorded under `.development-artifacts/vr-ui-focus/`;
  physical hand-driven comfort remains pending. See `docs/vr_ui_style.md`.

- 2026-09-27 VR collapsible cards: verify title/child distinction and +/- indicators
  through the headset, including repeated nested simulation titles, with both real
  controllers. Automated hierarchy, pointer/trigger, touchpad/trigger and rendered
  pixel checks are recorded under `.development-artifacts/vr-cards/`; physical
  legibility and preference for initial expanded state remain for human review.

- 2026-09-27 VR grip frames: check through-headset border/handle visibility, physical
  reach comfort, grab/resize haptics and near-border acquisition with actual hands.
  The four synthetic presets exercise the normal grip path but do not establish
  human reach comfort. Use `just vr-menu-tour --grip-checks --validate` for retained
  rendered/motion evidence under `.development-artifacts/vr-grip-frame/`.

- 2026-09-27 VR Dimensions: check live nm label and pinned endpoint markers through
  the headset, plus two-controller pin/recall and model-grip transitions with real
  hands. Synthetic coverage uses `just vr-menu-tour --dimension-checks --validate`;
  see `docs/audits/vr_dimensions_20260927.md`. Measurements persist in the desktop document; see `docs/audits/vr_dimension_persistence_20260927.md`.

- 2026-09-27 shared VR measurements: the new isolated native save/file/relaunch
  workflow is blocked by SteamVR compositor watchdog failure. Run the steady and
  four-profile commands in `docs/audits/vr_dimension_persistence_20260927.md` once
  SteamVR is healthy; desktop file/reopen/icon controls and native unit tests pass.

- 2026-09-27 complete VR representation catalog: inspect all eleven styles through
  the physical headset, especially Surface shading and oxDNA base shape at close
  range, for optical readability and comfort. Automated submitted-eye coverage is
  complete (440 directed switches, four controller profiles; 22 final color-menu
  pixel checks; actual desktop correspondence 1.0). This does not prove panel
  scanout or subjective comfort. Evidence: `docs/audits/vr_all_representations_20260927.md`.

- 2026-09-28 VR guest menus: review a live conversation with a physically worn
  headset for natural arm/menu occlusion and guest readability at independently
  chosen camera distances. Automated coverage checks real guest pixels for both
  sidebar menus, the view-icon tablet, wheel and scissors. Four-profile validation
  was attempted but remains limited by intermittent input-driver timing stalls;
  it does not establish subjective presentation comfort. Reusable
  entry: Debug → VR Tours & Tests → Left sidebar → VR menus and tools in guest view.

### MV-ASSEMBLY-FEM-LARGE-GPU — full nucleotide result interaction (2026-09-27)

**Status:** PENDING hardware-GPU performance check. BigO's 30-copy CanDo coarse
solve completed and its full predicted-shape scene loaded in headless Chromium,
but SwiftShader took about 80 s per rendered frame. The automated execution check
therefore uses the standard cylinder result view at 30 copies and full snapshot
nucleotide deformation at two copies. On the normal GPU-backed app, load BigO,
run CanDo/SNUPI, inspect/orbit full Predicted shape, and return to the native
assembly. Check camera continuity and interaction latency. Full-size NMA/thermal
sampling and SNUPI dynamics performance remain separately unmeasured; the native
execution check explicitly uses coarse prediction with RMSF unchecked.
See `docs/audits/assembly_fem_execution_20260927.md`. main.js delta 0.

### MV-CANDO-COMPACT-GLYPHS — large-result visual quality (2026-09-27)

**Status:** PENDING hardware-GPU/close-zoom visual review. The >50k-nucleotide
CanDo guard retains all positions/segments in zoom-adaptive point/line glyphs, with a
visible status note; small jobs retain spheres/slabs/cylinders. Review BigO at
whole-assembly and close-zoom scales, compare scalar legends to colors, inspect
loop/ssDNA points, and orbit through thermal bends. No molecular positions are
resampled. Check actual-device readability and point size; software-GPU browser
checks are recorded in [the audit](docs/audits/cando_visualization_guards_20260927.md).
This supersedes the CanDo full-snapshot-performance portion of
MV-ASSEMBLY-FEM-LARGE-GPU; SNUPI's separate full-nucleotide path remains unmeasured.

### BUG-CANDO-SMALL-DESIGN-EXPANSION — predicted shape (2026-09-28)

**Status:** OPEN, debugging deferred at the user's request. The completed
`2hb_1xT` CanDo predicted shape expands implausibly beyond its native shape.
The user confirms this is a known unresolved bug. Suspect a design-specific or
small-design issue; the cause is not established. Reproduce on `2hb_1xT`, compare
other small designs, and trace solver output and predicted-shape transforms in a
separate investigation. VR navigation/activation validation must not be reported
as validation of these coordinates. Preserve the saved results in this task.

### MV-VR-SIMULATIONS-HEADSET — physical readability and comfort (2026-09-28)

**Status:** PENDING worn-headset review. The simulation tour verifies 22 available
static modes for completed `2hb_1xT` jobs using software-generated controller input,
submitted stereo pixels and actual desktop-mirror correspondence. Review engine
tabs, long job labels, independently scrolling result options and the rightward
extension with physical controllers. Captured eyes do not prove panel scanout or
subjective comfort. Trajectories are outside this task. Launch **Debug → VR Tours
& Tests → Left sidebar → Simulation results · 2hb_1xT**. See
[the audit](docs/audits/vr_simulations_20260928.md) for exact profile coverage and
retained failed attempts. The separate CanDo shape bug above remains open.

## MV-SNUPI-COMPACT-GLYPHS — hardware-GPU close-up result review

2026-09-28: review SNUPI large static point/axis-line views and trajectory point
playback at whole-assembly and nucleotide zoom on a hardware GPU. All coordinates
remain available, but point glyphs omit orientation/slabs and lines omit cylinder
radii. The automated BigO transport fixture is CanDo static FEM data; a completed
native BigO SNUPI result should also be reviewed when available. SmallO native
SNUPI dynamics is the playback fixture. See the SNUPI visualization audit.


## VR frosted menus and floor — 2026-09-28

**Status:** PENDING worn-headset review. Open Debug → VR Tours & Tests → Controls
& layout → Frosted menus & SteamVR floor demo. Check text contrast over bright
geometry, comfortable blur in both eyes, and floor/outline alignment while walking
and moving/scaling the design. Repeat after SteamVR room recalibration. Automated
stereo and actual desktop checks pass all four controller profiles; they do not
establish subjective comfort. See [audit](docs/audits/vr_room_ui_20260928.md).

## MV-MEETING-ROOM-TARGET — physical print and phone scan (2026-09-28)

**Status:** PENDING on-site review. File → Sharing → enable a guest link → Print
meeting target. Print A4/US Letter at actual size (no fit-to-page), measure the
100 mm ruler and 150 mm marker black border, and scan the small QR on a real
phone. Confirm QR guest-name-only join (ordinary copied links retain passwords) and expiration after ending
the presentation. Software verifies independent QR decode, browser print dimensions
and AprilTag ID 0 with zero bit errors from a rendered sheet. Printer scaling,
lighting/distance and Vive capture remain unverified. Vive spatial alignment remains future work. Mobile QR-relative pose now has a
separate diagnostic; its physical checks are listed below. See
[meeting target instructions](docs/meeting_room_target.md).


## MV-MOBILE-QR-TRACKING — physical phone tracking / name-only QR entry (2026-09-28)

Pending on-site: print the large 150 mm QR at actual size, check its 100 mm ruler,
scan in iOS Safari and Android Chrome, join with only a name, grant camera access,
check target lock/loss/reacquisition, portrait/landscape, realistic room lighting,
range and frame rate. Measure translation/rotation against a ruler and camera
calibration before trusting metric pose. Confirm camera release on Stop/tab hide
and room end. Synthetic-video browser checks do not establish physical accuracy.
Vive registration, world tracking off-target, portal rendering and VR guest
markers are outside this first mobile diagnostic and remain pending.

## MV-VIVE-QR-CALIBRATION — printed-target spatial alignment (2026-09-29)

Pending on-site: print and measure the 150 mm meeting QR or assemble/paint the QR
cube. In VR Share, Calibrate QR code; check edge-preview orientation/comfort,
QR lock, stationary acquisition, and scene **source origin** registration against
the physical target. Test each cube face, range, lighting and perspective; compare
measured physical offsets, repeatability and scene scale/orientation preservation.
Verify cancellation, camera-busy/lost-tracking failure, no movement without lock,
and re-registration after target/SteamVR-room changes. USB exposure timestamps are
not synchronized; do not infer motion accuracy from synthetic pose tests.
See [workflow and limits](docs/vr_qr_calibration.md). Mobile cube alignment and
mobile-to-VR attendee positions remain separate work.

## MV-VR-REPRESENTATION-PARITY — through-lens appearance (2026-09-29)

Submitted stereo images and real GL checks establish visible representations,
shared default cylinder geometry/palettes, and unpressed sidebar rays. Subjective
headset comfort and through-lens appearance across lighting/head movement remain
an on-site check. Compare saved-color cylinders and aim at both sidebars with
molecular point selection active, without squeezing the trigger. Desktop/native
lighting differs. [Evidence and limits](docs/audits/vr_representation_parity_20260929.md).

## MV-VR-SHADOW-SCROLL — through-lens review (2026-09-29)

Review fine atomistic bond shadows and the comfort/readability of 200 ms menu
scrolling in the headset. Submitted stereo images and controller-state samples
verify the rendered path; they do not establish physical through-lens comfort.
Large atomistic scenes exceeded the existing human-motion transport timing limit
in one retained matrix attempt. [Evidence](docs/audits/vr_shadow_scroll_20260929.md).

## MV-VR-LOADING-COMFORT — representation load freezes (2026-09-29)

OPEN for physical-headset review. The 226–806 ms synchronous style blocks and
335 ms avatar-publication stall now have staged/worker fixes. A complete eleven-
representation pass stayed below 25 ms maximum measured loading gap, but Surface
still failed its p99 target with intermittent two-frame delays. The nominal-period guard improved final Surface p99 to 11.80 ms and activation
to ≤14.01 ms, but a residual 73.87 ms runtime/presentation gap and 12/5,963
compositor drops still fail the gate. Three motion profiles completed; the fourth
failed its replay deadline. Review
physical head-motion comfort during cold loading, activation, continuous motion,
expanded poses and active trajectories. Submitted stereo evidence cannot clear
this debt. See [implementation/evidence](docs/audits/vr_loading_frame_delivery_20260929.md).

## MV-VR-POST-LOAD-MOTION — regression after loading changes (2026-09-29)

OPEN. The user confirms steady-state motion/shadows were satisfactory before
loading-freeze work. Experimental lighting/shadow changes were reverted; original
head-relative lighting and shadows restored. An isolated legacy/staged upload
comparison produces identical Stick pixels and comparable GPU time, but does not
clear head/grip motion comfort. Review original framing, Stick and Ball & Stick,
head turns and grip translation/rotation without changing detail or motion
settings. [Evidence](docs/audits/vr_motion_regression_20260929.md).

- **MV-VR-GALLERY — PENDING — Component gallery in-headset comparison (2026-10-01).** Open Debug → VR Component Gallery → Component evaluations → VR demo. User selected 0–1000 / 35% for Extrude and 0–100 / 35% for Bend; those presets are applied. Compare the six Button styles, six Cards and lists styles, and six Scrollable sets styles (added 2026-10-08; also check rail dragging, row actions and persistent selection) for through-lens readability, press feedback, target comfort and aesthetic preference. Desktop render/input checks do not establish headset comfort. Reproduction: `docs/vr_component_gallery.md`. Simulation menu round 5 (2026-10-12) is desktop-only by request. User accepted compact split, narrowed layout, curved tabs and horizontal colour mapper. Compare flat scrubber/inline transport A against raised ridged rail/side Play-Pause B. Review Start/End/Every, explicit Load gate, preparation/cancel, numeric entry and 500+ frame confirmation. Playback style preference remains pending; no headset comfort claim follows from this desktop review. Long-label tab variant B was approved on 2026-10-13 and applied to production VR sidebar tabs. The desktop A/B gallery remains available as a reference. Matched synthetic controller-profile measurements are documented in `docs/vr_sidebar_menus.md`; through-lens readability and human comfort remain pending.

## MV-VR-MOTION-QUALITY — through-lens transition review (2026-10-03)

PENDING. With a private copy of `workspace/24hb_0xT.nadoc`, use Ball & Stick and
Move / Rotate a selected cluster. While moving, bonds use four rather than eight
sides and self-shadows are omitted. After about 180 ms without pose changes, or
after commit/cancel, full tessellation and shadows return. Check through-lens
comfort, selection readability and whether the lighting/detail transition is
acceptable during slow movement and pauses. Debug → VR Tours & Tests → Authoring
→ Move / Rotate cluster · settled drag retains stereo motion/settled captures.
Automated picking, depth (shadow-only mode), full-quality restoration and edit
persistence checks pass; these do not establish wearer comfort. Results and
limits: `docs/audits/vr_motion_optimization_20261003.md`.

- **MV-39 — PENDING — Left touchpad selection wheel (2026-10-05).** In native VR, hold the left pad and slide clockwise from Drill through Cluster, Strand, Domain, Crossover and Bases. Feel a light pulse on each new highlighted sector; confirm that scope changes only on release, center release cancels, and both sidebar menus stay unchanged. Repeat during Move/Rotate and confirm the old preview cancels. Automated tours validate four input profiles and rendered stereo/desktop pixels; physical haptic feel, thumb reach and through-lens label comfort require hands-on review. Entry: Debug → VR Tours & Tests → Controls & layout → Left touchpad selection wheel.

- **MV-40 — PENDING — Right touchpad Edit wheel (2026-10-05).** Hold the right pad, slide toward Ligate/right, Nick/up, Undo/left and Redo/down, and release. Check physical haptic strength, thumb reach, through-lens labels and center cancellation; verify that wrist motion alone does not change the highlighted sector. Automated validation checks command publication, both-eye pixels and desktop delivery. Entry: Debug → VR Tours & Tests → Controls & layout → Right touchpad edit wheel.

- **MV-41 — PENDING — Controller-relative menu placement and tip-sphere grips (2026-10-05).** Open each menu from several wrist poses; check the 30° backward tilt, spawn distance and through-lens comfort. Touch borders with the controller-tip selection sphere at small and enlarged radii, then move, rotate and resize with Grip. Verify physical acquisition feel and haptics. Automated controller-pose, sphere-contact, stereo frame and desktop checks are available under Debug → VR Tours & Tests → Controls & layout → Move & resize menu borders. Evidence: `.development-artifacts/vr-controller-menus-20261005/`.

## MV-CIRCULAR-PART-PREVIEW — popup and part-space review (2026-10-03)

PENDING user review. Tools → Circular Pattern: pick a cluster, then review the
point-cloud copies, lattice, axis and draggable bead in the main part view.
Check popup placement at the usual window size, X/Y/Z/Helices toggles, switching
the source cluster, and Centered about → second cluster. Centering uses the
second cluster’s backbone centroid. Offset and Centered about are exclusive;
Offset alone shows the draggable bead, XYZ fields (three decimal places) and snap
toggle. Centered about alone shows the second-cluster selector. Check BP totals,
Confirm (one undoable copy operation), Cancel (no changes) and undo/redo.
Explanations are tooltips. Automated scene/DOM tests and the browser gesture
exercise cover switching, centering, snapping, instance counts and teardown;
visual density and placement remain for manual review.

## MV-DEFORM-CLUSTER-START — Bend/Twist entry (2026-10-03)

Pending manual review: Tools → Bend or Twist prompts for a cluster in the floating
popup. Pick via the 3D view or cluster list; selection returns to Default and
plane selection begins for that cluster. Check Cancel/Escape and switching tools.

## MV-TOOL-GLASS — desktop popup appearance (2026-10-04)

Pending user review: Circular Pattern, Extrude, Bend and Twist now share a
translucent blurred surface, VR-inspired neutral rim, and NADOC type/control
colors. Drag over a dense part and compare legibility against bright and dark
geometry; review at the usual window size. Reduced-transparency preference uses
an opaque backing. Screenshots: `.development-artifacts/tool-popup-glass-20261004/`.

## MV-VR-DEFORMATION-SET — PENDING (2026-10-06)

In a tracked headset, select multiple clusters, then strands, then domains, and a
mixed set with the existing filters/selection volume. Open Bend/Twist; verify the
summary and highlights retain every member. Change/clear selection, resume plane
picking, drag planes through gaps, adjust shared curvature/twist, Confirm, and
Undo. Group Bend Shape handle holds Plane 1 fixed. Verify legibility, controller
acquisition, untouched partners, and persistence after desktop reopen. Automated
browser and native GL checks are recorded under `.development-artifacts/vr-multiselect*`;
SteamVR was not running during this implementation, so no physical headset or
through-lens check is claimed.

## MV-DESIGN-READINESS — PENDING (2026-10-07)

In the 3D view and standalone cadnano pathview, review the upper-right readiness
ring at the usual window size and over dense geometry. Hover across the gap into
the checklist, try keyboard focus/Escape and click-to-pin, resize the right sidebar,
and judge whether the compact indicator and expanded text are unobtrusive and
legible. On an assembly, open a missing step and check navigation to its owning
part. Automated unit/API and browser checks cover behavior; hands-on visual
preference and touch interaction remain for user review. Simulation completion
is a workflow signal and does not certify scientific convergence or folding yield.

## MV-VR-MOVE-DRAFT — PENDING (2026-10-08)

In a tracked headset, use Move / Rotate's Selection field with cluster, base and
overhang filters. Point at the selected geometry, trigger-drag to translate,
release, grip-drag to orient, toggle 15-degree snapping, and regrab the cyan
preview. Check all six 20%-exposed thumbwheels and one-unit arrows, three-decimal
position readouts, Cancel left/green Apply right, one history entry per Apply,
Undo/Redo and save/reopen. Verify panel-border/scene grips remain accessible.
Run the updated move tour first with steady_fast, then all four unchanged motion
presets. SteamVR was not running during implementation. Native production-handler,
GL panel/layout and actual browser/backend history checks passed; they do not
establish through-lens legibility or physical controller comfort. Evidence:
`.development-artifacts/vr-move-20261008/`.

- **MV-42 — PENDING — Production VR list components and history rail (2026-10-08).** In-headset check Sweep's grouped point markers/XYZ targets, the Dimensions table with long labels and visibility/delete, and job-card text/selection at the normal tablet scale. Scrub Feature Log across more than six entries, release at F0 and a routing sub-step, verify scene readiness, and use edit/revert/delete including cancellation on the in-headset desktop surface. Check assembly/part target changes, tracking loss and both controllers. Automated native layout/actions, production pixels and isolated browser handlers are separate evidence; through-lens comfort and physical controller profiles remain open. Reusable checks: Debug → VR Tours & Tests → Controls & layout → Feature history and production lists.

## MV-VR-JOIN — PENDING (2026-10-11)

Retention update (October 13): completed Join bulk validation data was deleted at
the user's request. Compact result/timing/failure summaries remain; raw evidence
paths below are historical. Future physical review should capture temporarily
and clean up after summarizing, rather than accumulating recordings.

Review Tools → Join through the headset: automatic Cluster selection, trigger
selection and pointer translation, grip rotation, regrabbing the cyan preview,
1 nm / 15° thumbwheel detents, Position/Rotation fieldsets, pointer beams and
frosted panel legibility. Check provisional dashed connections while moving,
checked bridges before Apply, Cancel restoring the entire original pose, and one
Join history entry with routing and Undo/Redo. Review physical acquisition,
comfort and sustained submission cadence separately from software and offscreen
pixel checks. Reusable entries: Debug → VR Tours & Tests → Tools · Authoring →
Join clusters · move, rotate and connect and Join clusters · routing regression.
See `docs/vr_join.md`.

Software controller playback and submitted stereo captures are retained under
`.development-artifacts/vr-join-20261011/`. The variable-deliberate profile missed
a small +1 arrow during redundant fixture preparation; wheel dragging/snapping
is checked separately. Include small-arrow acquisition in human review. Apply
refresh windows showed compositor repeats/drops; smooth preview timings do not
establish uninterrupted 90 Hz delivery throughout the whole operation.

October 13 follow-up: also review the 0.3–10 nm Reach controls. ISSUE-78's
Cancel/reselection/Apply failure is fixed. All four unchanged physical-runtime
profiles pass, producing one routed scaffold with unchanged staples and exact
Undo. CPU maximum is 4.85 ms across 20 Join intervals, with zero compositor drops;
Apply still shows 1–2 repeats per profile. Final compositor recordings save 806
stereo frames, with every eye marker exactly joined, no unknown/reused/gapped
images, and the Apply scene refresh inside the clip. This does not establish
through-lens comfort or a strict uninterrupted-90-Hz guarantee. The post-restart
focus issue was the open dashboard and was resolved remotely through its normal
hide command; physical headset wake was unnecessary.
See `.development-artifacts/vr-join-20261013/verification-summary.json`.

- **MV-43 — PENDING — Live Full simulation menu (2026-10-12).** Wear the headset and review curved engine tabs, focused job/back navigation, compact options, horizontal min/max handles and all six gradient-only palette choices now docked around the left touchpad. Confirm the physical left-touchpad triple pulse, shallow Start/End/Every wheels (single-frame control, speed transitions to 10/100 and release stopping), source-frame popup and 500-frame warning, raised scrubber hover/drag, Load cancellation, Play/Pause and ion/cell alignment. The four-profile campaign passed steady-deliberate and variable-fast; steady-fast encountered an input stall, and variable-deliberate missed the compact Overlays tab. Review that tab’s pointer tolerance and the remaining loading/page-transition stalls. Submitted stereo and software-generated controller trials do not establish through-lens comfort or physical haptics. Benchmark timing and fixture coverage: `docs/audits/vr_simulations_20261012.md`. Atomistic is explicitly deferred by the user. The follow-up P1 RunPod campaign passed both steady profiles; variable-fast selected one map then missed the small palette opener on reopen, while variable-deliberate missed the initial opener. All three reached-wheel captures pass exact gradient checks in both eyes and desktop delivery. Preserve this pointer-tolerance debt; see `docs/audits/vr_palette_pbc_20261012.md`.

Range-wheel follow-up to MV-43 (2026-10-12): both steady profiles passed the
three slow/fast range edits, native/desktop acknowledgement, explicit Load gate,
playback, stereo pixels and desktop delivery on the private P1 RunPod fixture.
The variable-fast profile missed the smallest physical Start cylinder after three
reaches; variable-deliberate missed the existing All Frames button before reaching
the wheels. The actual cylinder highlight, rather than its surrounding sidebar
rectangle, now drives the acquisition oracle. Keep the requested small shape and
unchanged stress profiles visible in the next headset review; evaluate acquisition
and 1/10/100 speed transitions. Evidence and retained failures:
`.development-artifacts/vr-range-wheels-20261012/review.json`.

Representation follow-up to MV-43 (2026-10-12): the user has now requested VDW,
ball-and-stick, stick, oxDNA and both mrDNA representations during simulation
display. The earlier atomistic deferral is superseded. Review both controller menus
open together, same-frame changes among these styles, scalar color continuity,
progress during reconstruction, and reenabled surfaces/cylinders/prisms on Off.
Software stereo captures establish rendered behavior; physical headset comfort,
legibility and sustained delivery remain a human review item. Reusable entry:
Simulation jobs · representations + trajectory, with
`NADOC_VR_SIM_REPRESENTATIONS=1`. See
`docs/audits/vr_simulation_representations_20261012.md`.

Trajectory-loop follow-up to MV-43 (2026-10-12): review the new Loop On/Off
button beside Smooth using the physical controller. Confirm the active highlight,
readability at the compact menu scale, and Pause after the selected range wraps.
Automated source-frame, stereo and desktop checks do not establish worn-headset
comfort. Reusable coverage: Debug → VR Tours & Tests → Left sidebar → Simulation
jobs · representations + trajectory loops; `NADOC_VR_SIM_LOOPS=1` focuses the tour.

Loop-campaign popup limit (2026-10-12): after fixing modal hit ordering (ISSUE-74),
both steady profiles passed exact-frame entry. Variable-fast missed numeric key 1;
variable-deliberate missed the source-frame popup opener. Keep their three-attempt
failures in `vr-trajectory-loop-20261012/final/`. The separate focused loop campaign
plays the range to its end and does not clear this popup pointer-tolerance debt.

Final direct-loop validation: steady-fast, steady-deliberate and variable-fast
passed. Variable-deliberate remains unverified after a 155 ms setup input stall,
before simulation controls were reached (`vr-trajectory-loop-20261012/focused-final`).
No timing thresholds or motion presets were relaxed. Re-run this profile under a
quiet host condition before claiming complete four-profile coverage.

- **MV-44 — IMPROVED, OPEN — Timing-related physical double vision (2026-10-13).**
  **October 15 Ball+Stick update:** ISSUE-97 groups exact exported sphere meshes
  in batches of eight. The same restored Flex scene improved from about 45 to
  87.343 application Hz, with occasional missed refreshes still present. Native
  exact rendering checks pass; this does not close the physical symptom. A fresh
  two-second gripped-model torso recording and monocular report were requested
  with the candidate live. See
  [current evidence](.development-artifacts/vr-temporal-fix-20261015/index.html).
  The following October 13 evidence remains historical context.
  The user reports substantially reduced doubling after the normal optimized
  viewer deployment, with remaining lag/frame drops when menus enter view or the
  other controller aims, hovers or vibrates. The speed-dependent monocular symptom
  during model movement and coupled torso/head/controller motion remains the
  validation target. New final recording 962531370889719 saved 179 presentations
  with zero capture drops; exact stereo identities show 144 distinct submitted
  images and 35 reused-image pairs per eye. This is renewed application-image reuse,
  not proof of the exact percept or of haptics as its cause. ISSUE-77 is open.
  The browser is reattached to the new physical-inspect diagnostic viewer. A later
  closed-menu recording validates the new telemetry with zero UI activity; actual
  hover/haptic dispatch tests passed separately and a worn-controller reproduction
  with the new fields remains due. The reload closed the sidebars and did not
  restore their prior positions: reopen/place them before the menu comparison.
  In 24hb_0xT/P1 Alpine Aug 7 Flex/Stick, use right Tools → Record final output 2s,
  wait until recording starts after preparation, perform the motion, and wait for
  Saved. Record menus open and closed; inspect each eye separately. Retain final
  compositor pixels, encoded image IDs, viewer binary identity, synchronized pose
  journal, all missing frames/failed matches, and capture overhead. Single-frame
  clarity never excludes temporal doubling; physical panel/optical evidence remains
  separate. Normal configured launches retain physical controllers in inspect mode.
  Use the bounded journal hover/haptic/menu counters and summarize-interactions
  review without treating host GL-call spans as GPU time, draw counts as visibility,
  or a haptic dispatch as independently observed vibration. Old journals lack these
  fields; missing telemetry must not become zero activity.
  Reusable workflow: Debug → VR Tours & Tests → Controls & layout → SteamVR final
  output · capture and calibration; original manual recordings remain preserved.

Feature-history session scope update (2026-10-15): the user explicitly deferred
VR/headset validation to a later machine-specific session on VR-capable hardware.
This machine cannot perform those checks. Preserve their pending status; desktop
checks in MV-45–MV-47 remain in scope and are not covered by this deferral.


2026-10-16: QR shared-position AR tools retired at user request. Earlier QR calibration, cube printing, reference-marker and phone tracking entries are historical, not active validation debt. Guest QR invitations remain. VR Share now starts and ends presentations through the desktop lifecycle; see docs/vr_sharing.md.

2026-10-16: Sweep-edit headset Follow regression fixed and verified in real protected-display workflows with both steady profiles. Variable-fast and variable-deliberate controller simulations remain blocked by missed sweep adjustment/point button reaches (three attempts each); do not report those end-to-end cases as passed. See `.development-artifacts/sweep-headset-follow-20261016/results.json` and docs/vr_sharing.md. No target sizes, motion presets or thresholds were changed.

2026-10-16 compact sweep preview: direct enlarged-node dragging and guest preview lifecycle passed steady_fast, steady_deliberate (avatar hidden), and variable_deliberate (mobile-sized guest). variable_fast was blocked by the overlapping Feature Log Close control; a Menu-button dismissal diagnostic also failed and was reverted. Existing noisy numeric-button reach debt is not resolved by enlarging 3D nodes. No motion preset, retry count or acceptance threshold was relaxed. Evidence: `.development-artifacts/sweep-preview-20261016/results.json`.

2026-10-16 — OPEN, deferred by user: eight simultaneous guests worked while the presenter shared headset perspective and edited a sweep, but VR became very laggy and maintaining good framerate was difficult. No measured FPS or bottleneck attribution is available. This is functional evidence, not a performance/capacity sign-off. See docs/vr_sharing.md.

- **MV-45 — PENDING — Standard-part recipe repair panel (2026-10-15).**
  Exercise Check / repair recipe from the desktop Feature Log using an isolated
  `__e2e__` native part. Inspect a missing reference, choose a valid prefix target,
  change a scalar/pose input, save/reload/rebase the proposal, evaluate privately,
  cancel, Apply once, and Undo while retaining proposal metadata. Confirm source
  replacement uses the selected original file and preserves upload limits.
  Switch document/loadout during requests and confirm no stale result reaches
  the scene. Simulate display-refresh failure after successful Apply: publication
  must remain acknowledged and Refresh must only read, never recommit. Verify
  keyboard focus, narrow-window layout, readable diagnostics, and cleanup after
  both successful and interrupted runs. Unit tests and HTTP/Node transport tests
  do not establish this app/visual behavior. App and smoke runs remain unexecuted:
  Archive is unavailable for the browser runtime/capture output policy. The
  dedicated Playwright scenario is `frontend/e2e/part_repair.spec.js`; its output
  inventory and isolation prerequisites are in the feature-history repair UI
  plan. Candidate visual comparison and native VR repair are separate unfinished
  phase work, not features certified by this entry.

MV-45 automated update (2026-10-15):86 focused and full8,181 passed/one skipped
across708 frontend files. Receipt/unknown-publication/default-document integration
passes. App/smoke/headset remains PENDING; no browser was launched without Archive.

- **MV-46 — PENDING — Physical input freshness labels (2026-10-15).**
  Inspect oxDNA, NAMD and unified simulation job rows with matching legacy,
  changed and unavailable inputs. Confirm `Inputs unverified` is readable at
  narrow panel widths and beside run/health/storage status; matching partial
  evidence must not read as a complete current result. Confirm the existing
  stale warning still opens its normal protected-loadout action and an evidence
  label triggers no run, repair or model mutation. Check unchanged polling does
  not restart row spinners and changed evidence updates its label/tooltip.
  Automated DOM/model checks pass; app/smoke remains unexecuted because Archive
  is unavailable for browser runtime/capture output. No native/headset behavior
  changed in this increment.

MV-46 automated update: 39 focused cases and the full frontend suite (8,192
passed, one skipped, 709 files, 310.21s) pass. App validation remains PENDING.

- **MV-47 — PENDING — Private authored repair comparison (2026-10-15).**
  On the isolated native gold fixture in `frontend/e2e/part_repair.spec.js`, save
  and evaluate the proposal, then Compare authored geometry. Confirm the two
  panes visibly differ at the expected particle, share one camera/frame, and
  remain labeled published authored/unverified versus evaluated proposal.
  Exercise orbit, keyboard rotation/F fit, narrow windows, close/reopen, and
  cancellation or expiry while visible. Check that ordinary scene, export and
  simulation inputs remain unchanged before Apply. Repeat with a small free
  protein (including a no-C-alpha ovoid) and quantum dot. Unsupported DNA,
  coatings or anchored proteins must report unavailable without showing a
  partial model. Confirm document/loadout/proposal changes dispose both panes,
  and one Apply still uses the normal guarded publication/refresh path.
  The 115 unique focused frontend cases cover lifecycle, bounds, native nm/pose
  adaptation and GPU cleanup, following one caught/fixed pose-wrapper mismatch;
  they do not establish visual correctness, device responsiveness or near-limit
  display cost. Full frontend validation passed 8,263 cases with one skipped
  across 714 files in 311.62 seconds. **NOT VERIFIED IN APP**:
  Archive remains unavailable, and no browser or native/headset run was made.
  Assemblies and molecular-engine comparison authorization remain outside this
  display scope. The existing dedicated e2e isolation/output cleanup rules apply.

- **MV-48 — PENDING — AGGREGATE INTEGRATION/RESOURCE SCOPE (reconciled 2026-10-27).**
  FH-18 cluster lifecycle and ISSUE-99 are qualified; ordinary Bend/Twist acceptance is complete. The remaining debt is FH-27 aggregate integration/resource acceptance, including broad regression failures. The Dimensions-save toast was traced to retired passive reads, corrected and verified in an isolated close/reopen browser case on October28. Current authority and evidence: [handoff](docs/audits/feature_history_20261014/session_handoff.md). Historical APP OPEN, cluster lifecycle and PartGroup requirements below are superseded.
  Ordinary Bend/Twist acceptance is complete; ISSUE-100 is resolved at that scope. Only aggregate integration/resource gaps remain. S53/S54 queues, gate-OFF claims and PartGroup requirements below are historical.

  **Historical charter and evidence; old status/next-task claims superseded:**

  **User sequencing (October 18):** Complete Bend, Twist, Sweep and Extrude, including outstanding desktop/latency acceptance, before other areas. FH-21/FH-22 implementation credit does not close that acceptance. S54 remains the sole next task; fixed exits and counts unchanged.

  **Bend-series current:** S53 qualifies independent, attached-start and sticky-detached Sweep history editing with later Extrude. Native fixture4 and source-contract40 passed, harness22 passed, focused frontend23 passed; final three-case browser matrix passed with clean consoles. Prefix source inventory, ligation draft controls, fixed-origin orientation, saved source/detach identity, exact Cancel, full native geometry, Apply and persistence are covered. Test synchronization corrections required no production change. S54 Sweep downstream-nick success/refusal desktop workflow is the sole unstarted successor. No milestone advanced. See [S53 evidence](docs/audits/feature_history_20261014/sweep_source_matrix_20261018.md). **21/38 complete, 17 remaining (8 core, 9 parked), delta +0/+0; U1–U60 (60 engineering checkpoints; FH-20 at 5 and FH-28 at 11, both growth flagged).** ISSUE-100/MV-48 remain open; production legacy paths, polymer/all-target controls, routing/Sweep chains, failure cases and full resource/broad acceptance remain. Historical sequencing below is superseded.

  **S04 current evidence:** [one guarded attempt](docs/audits/feature_history_20261014/deformation_history_browser_20261017.md), 2 launch failures because isolated XDG cache hides installed headless Chromium; zero lifecycle assertions. Root/process/port/fixture cleanup checked. S07 repairs this boundary only, unstarted. Issue/debt remain open; no gate or milestone changes. Earlier S03 no-browser claims are historical.
  Latest [full software validation](docs/audits/feature_history_20261014/full_software_validation_20261017.md) is failed, not app acceptance. S05 test isolation (ISSUE-144) and [S06 native revalidation](docs/audits/feature_history_20261014/native_offline_revalidation_20261017.md) are delivered (30 targeted native passes); S04 launch is blocked; S07 is next, unstarted; no gate or manual acceptance changes.

  October 17 follow-up: [failure triage](docs/audits/feature_history_20261014/preexisting_failure_triage_20261017.md) fixes four unrelated assertions and classifies three timing offenders; 88 focused cases pass. Non-CPD geometry failures persist; S06 subsequently resolves the 30 native dependency entries in focused runs only. CPD experiments are now excluded from broader development tests by explicit user instruction; their evidence is not required here. This does not clear ISSUE-100/MV-48 or S02 broad debt; S04 subsequently failed at browser launch.

  **October 17 S03:** [Current acceptance matrix](docs/audits/feature_history_20261014/bend_twist_release_acceptance.md#s03-isolated-history-harness-source-delivered-browser-blocked)
  records the new tiny Bend/single-helix Twist history spec, isolated launch and
  cleanup contract; 11 focused checks pass. **No browser/app check ran.** Archive
  belongs to the other machine; subsequent user-requested portable storage
  correction passes local preflight. S04 attempted this spec once; both cases failed before their bodies. All gates remain false;
  ISSUE-100 and this debt stay open. Resource/representative workflow/creation
  acceptance and S02 incomplete FAST/deferred FULL remain separate requirements.
  **October 16 U15 ordinary patterns (FH-18 checkpoint 13):** after qualified
  organization enablement, select explicit placements and create both Linear
  (including 2D/custom/negative spacing) and Circular patterns (axis/center).
  Review copied named groups, required deformation targets and explicit none;
  verify source groups stay unchanged and fresh copies have independent styles
  and stable identities. Regroup/edit a copy, change pattern count and inspect
  the missing downstream-reference refusal when removing a used copy. Edit
  spacing/angle with evicted recovery, then undo/save/reload/cold regenerate.
  Verify one coherent current/straight geometry update, no delayed geometry
  overwrite, refused draft retention, same-ID reset cleanup and no stale popup
  closing a replacement tool. Include a sweep with earlier bend/twist inputs.
  Measure complete HTTP response/geometry, lock/read tails and heap on real
  parts; bounded metadata and a tiny spawned worker do not qualify latency.
  **NOT VERIFIED IN APP:** Archive is unavailable; rollout remains disabled.
  **October 16 U14 persistent visibility (FH-18 checkpoint 12):** after qualified
  gate enablement, hide a named group, add/remove members and terminal extensions,
  dissolve/undo, seek and reload. Its current members must follow its identity;
  old saved base masks and same-text placement masks keep their old meaning.
  Check empty/overlapping groups, explicit Show exceptions and Show All. Click
  Save/Save As/native Export immediately after Hide; the saved file must contain
  settled visibility. Reject both queued saves and verify the display/undo return
  to the last accepted state. Reset during drain/export and verify no replacement
  document is downloaded, mirrored or assigned the old path. Inspect saved Join
  dashed lines following endpoint hiding without geometry recreation. Measure
  representative large-part latency/memory. Existing U12 current-member-only
  expectation below is historical and superseded for new named-group hides.
  **NOT VERIFIED IN APP:** Archive is unavailable; rollout remains disabled.
  **October 16 U13 ordinary Bend/Twist creation (FH-18 checkpoint 11):** after
  qualified gate enablement, use both toolbar actions and all four end-menu
  actions on named/mixed targets and explicit whole/placement scope. Preserve
  auto-placed and picked planes, end semantics, angle/radius/direction, twist
  units/handedness, polymer count, preview off/on and Change/Clear selection.
  No provisional feature or autosave change may occur before Apply. A successful
  Apply must add one editable feature with one undo, exact save/reopen and cold
  regeneration. Confirmed prepublication Cancel and definitive Apply refusals
  retain the saved design; uncertain/in-progress Apply must resolve status. Reset during
  Prepare/evaluate, immediately open another tool, then deliver the old response;
  no stuck busy state or replacement-tool change is allowed. Resolve lost Apply
  through status without a duplicate append. Inspect guides and all representations
  on larger parts; measure request/render tails and undo copying under lock.
  **NOT VERIFIED IN APP:** Archive is unavailable; all gates stay false and
  MV-48/FH-20/FH-27 remain open. Automated tests do not qualify these gestures.
  **October 16 U12 Groups/Placements continuation (FH-18 checkpoint 10):**
  after explicit qualification enables the gates, verify separate ordered
  Placements and Groups lists, scene/sidebar selection and framing (including
  equal text IDs, overlaps, empty groups and domain-backed groups). Create,
  replace membership, rename, style and dissolve through sidebar and context
  menus; confirm failures retain the document and selected inputs. Inspect all
  representations, terminal extensions, minimum overlapping opacity and saved
  hide/show of **current member bases**. Later membership additions must not be
  described as dynamically hidden. Reject queued visibility saves, reload the
  same document during a save and verify rollback never changes newer content.
  Select explicit placements and Apply one/multiple moves; exactly one undo must
  restore them, save/reopen/cold replay must agree, and geometry must not move
  twice. Refuse a move, retry, cancel/reset and reload during Apply; no old gizmo
  or pending transforms may survive into the next document. Organized ordinary
  new Bend/Twist and earlier placement edits currently explain unavailable owned
  adapters; these guards do not qualify those tools. Record structural redraw,
  style/selection, full undo lock and request/render tails on larger designs.
  **NOT VERIFIED IN APP:** Archive is unmounted; conversion/backend gates stay
  false, MV-48/FH-27 remain open. U12 changes no numerical algorithm or golden.
  **October 16 U11 named-selection continuation (FH-18 checkpoint 9):** after
  explicit qualification enables the organization and isolated-preview gates,
  edit a named-group bend and twist with whole-helix and domain-backed groups.
  Retarget, return to the original group, change planes/parameters, and toggle
  visual preview off/on. Private plane guides must follow the server's selected
  scope even with geometry off; placement context must remain unchanged, even
  when a group and placement share the same ID. Empty selection must refuse;
  mixed/primitive selections must remain read-only. Later nick/resize/shift must
  not reinterpret an earlier operation's frozen interval from current ordinals.
  Exercise Cancel, failed Apply, delayed responses, expiry and document switches;
  canonical state must change only after confirmed Apply, with one undo step.
  In the repair panel, replace a missing named target using prefix-valid groups,
  save/reopen/rebase the proposal, Evaluate/Compare/Apply, then undo/redo and
  save/reopen/verify. Inspect native curved axes and nucleotide orientation,
  including a comparison after later routing changed source domain identities.
  **NOT VERIFIED IN APP:** gates remain disabled; automated software results do
  not establish popup usability, responsiveness, memory/geometry tails or broad
  rollout. Record actual interaction measurements under FH-27. This continuation
  adds no milestone credit: overall **18/38**, FH-18 remains open. Final software
  evidence belongs in `validation_named_deformation_lifecycle.json` in the
  existing feature-history audit directory.
  **October 16 FH-18 auxiliary checkpoint:** choose **Cluster Unassigned
  Components**, confirm complete history entries but one undo/revision, and
  save/reopen/verify. Existing groups and poses must survive; no-op must not add
  history. A formerly groupless source retains the native empty default owner.
  Change a duplex rotation point to each root and centroid: geometry must stay
  in place, a pose row must appear, and undo/redo/seek/reopen must preserve it.
  Reject/cancel a pivot request or switch document/group/tool before its reply;
  an unfinished move and the newer selection must survive. Inspect actionable
  historical/protected/stale/size-limit errors. Measure request, geometry,
  lock/undo and render tails separately; admission limits are not latency proof.
  Authored empty membership must stay empty after later reads, without silently
  becoming verified. Posed dissolve/regrouping remains open under the finite
  organization/placement migration plan; U5 is the third FH-18 checkpoint and
  explicitly triggers task-growth review. No app or broad-suite pass is claimed.
  **October 16 FH-18 dissolve checkpoint:** use **Dissolve** on an ordinary
  unmoved/unrepivoted group. Members must stay in place, one history row/undo
  must appear, and repeated scrub/undo/redo/save/reopen must not resurrect it.
  Inspect the wider button's sidebar layout. Try frame owners, child/Join/flexible
  dependencies, posed and deformed groups: refusal must explain the limitation
  without changing visibility or geometry. In caDNAno/scadnano import, omit
  groups and check all-or-none removal; failure must stop Save. Replace the
  document or make a newer edit while the response is pending; stale replies
  must not alter visibility or save the wrong state. Native proof/regression
  checks are automated, but full snapshot/undo/geometry and request/render tails
  still need measurement. General posed dissolve/regrouping is not yet supported.
  Exercise an evicted dissolution: seek/preview must explain unavailable recovery
  and preserve the current model/cursor. Check imported and pattern-created groups
  while scrubbing backward, and explicit same-ID recreation through saved history.
  **October 16 FH-18 authored-edit checkpoint:** rename/recolor/change opacity
  and assign selected strands/domains to an existing group through ordinary
  controls. Each accepted action must add one history row and one undo step,
  survive save/reopen, and pass input regeneration. Clear color and empty
  membership explicitly; membership display must match the accepted geometry.
  Rapid successive edits must not let a late response revert design or geometry.
  Reject missing members/historical positions/protected branches; inspect error
  text and verify local style preview reverts on refusal (popover error cleanup
  is still unqualified). Confirm pose-only dragging still stays responsive and
  does not request geometry on each frame. Regrouping placement preservation and
  deletion are not fixed by this checkpoint. Actual request/render timings,
  viewport comparison and standalone geometry-GET race remain FH-27 debt;
  no app or smoke pass is claimed without Archive storage.
  **Explicit group-repair continuation:** In an already-open legacy v1 part,
  inspect the broken grouping row in the repair panel and choose **Preserve empty
  group owners (v2)**. Check Save proposal, reopen the panel, explicit rebase,
  Evaluate, Cancel and Apply. Apply must retain downstream move/bend/twist,
  produce one undo, and pass save/reopen plus independent verification. Undo
  must restore the original broken definition and its honest warning. Inspecting
  a different row must invalidate detached old buttons. Invalid saved-file
  admission is still separate work; do not claim this repairs a file that cannot
  load normally. Actual desktop behavior, visual comparison and interaction
  latency remain unqualified; automated panel/worker tests are software evidence.
  **October 16 grouping-v2 checkpoint:** 563 focused backend passes include real
  spawned numerical compatibility; no frontend file changed or app was exercised.
  Group every helix, confirm the retained empty frame owner and named group,
  save/reopen, append in the original frame and undo/redo. Check the visible 0h
  group, color ordering and group-picker defaults. Selecting only the empty owner
  for bend/twist must refuse without changing the document; deleting a frame owner
  must explain its missing-reference dependency. Old v1 output must remain
  unchanged and explicitly fail structural verification. Saved-file recovery,
  moved-default regrouping pose preservation and grouped-end continuation are
  separate open work. Measure actual interaction latency; bounded unit tests do
  not qualify responsiveness. See [evidence](docs/audits/feature_history_20261014/validation_grouping_structure.json).
  **NOT VERIFIED IN APP.** On a fresh small native bundle, create a group from
  selected strands and then selected domains through the normal cluster panel
  or selection menu. Confirm one visible grouping entry, unchanged molecular
  geometry, exact membership (including intentional overlap), and one undo/redo
  step. Move/rotate that group, commit, edit its recorded parameters, save/reopen
  and explicitly verify its recorded construction. Repeat nick→group→nick and
  check that history preserves the operation order. At a historical cursor,
  creating a group must explain that the user must first return to latest and
  leave document/history unchanged.
  ISSUE-99 has 102 unique focused checks: the first green 101-case run (108 warnings,
  5.57 s) plus a 16-case overlapping group rerun (16 warnings, 2.88 s). These
  checks do not establish browser behavior, visual correctness, broad regression
  coverage or interaction latency. `main.js` delta is zero.
  **Known open defect, ISSUE-100:** bend/twist history previews currently replace
  canonical state before Apply; Cancel adds undo and clears redo. After the
  isolated-preview fix, hand-check drag/Cancel/Apply, an existing redo branch,
  stale/document switching, and upstream/downstream feature editing. Cancel
  must preserve committed source/history/undo/revision, Apply must create one
  valid edit, and no temporary preview may become export/simulation input.
  The ten automated deformation cases presently include bug characterization;
  their passing result does not discharge these steps. No browser was launched
  for this checkpoint; Archive is unavailable for required browser/runtime
  artifacts. VR/headset validation and assemblies remain separately deferred.

  **Forced-ligation continuation (ISSUE-101):** from the desktop and caDNAno
  views, join selected 3′/5′ ends, then undo/redo and save/reopen/verify. Confirm
  one Fine Routing child, correct strand/end ownership, unchanged nucleotide
  positions, and preservation of a separate nick made during rapid edits.
  Exercise periodic seams, selected terminal extensions (full geometry refresh)
  and protected-loadout refusal without losing work. The 14 new tests sit within
  107 green related cases; they do not qualify app behavior or responsiveness.

  **Nick/resize continuation (ISSUE-102):** repeat multi-selection nick and end
  resize from the 3D and caDNAno views. Valid batches should create one undoable
  child and refresh all affected helices. A batch with a missing or inapplicable
  selection must explain the failed target and preserve the complete prior
  document, including redo. Confirm rapid edits do not leave half-refreshed
  cross-helix strands. All 174 related focused cases pass; actual gesture,
  error-display and latency checks remain pending.

  **Automatic crossover continuation (ISSUE-103):** run ordinary automatic
  crossover, then undo/redo and save/reopen/verify. If another edit occurs while
  it calculates, expect an explained refusal and preservation of that newer
  work. Confirm protected loadouts refuse before calculation. Measure larger
  designs, including the new detached-source copy; native work remains outside
  the state lock but no interactive timing qualification is claimed. Native
  HC/SQ parity and input-only replay pass within 117 related tests (one existing
  conditional skip). The shared error formatter now reads typed `detail` and
  `message` explanations; check readable feedback for all these refusals.
  Full frontend validation passed 8,300 cases with one skip across 717 files in
  345.21 s, including all 22 error formatter tests. This does not replace the
  pending app exercise or measured larger-design responsiveness.

  **Private isolated-preview integration (October 16):** the new HTTP adapter
  remains disabled/unregistered. Transport/controller/renderer now connect to
  the real editor/popup behind a separate default-false qualification gate. Automated
  Python-to-Three.js checks establish exact native nucleotide matrices and
  curved-axis display for ordinary, grouped and selected bend/twist, including
  a single-helix twist. They do not validate screen appearance or interaction.
  Before rollout, exercise the complete existing popup controls against the
  fixed feature-stage prefix, visual preview off, repeated replacement/disposal,
  expiry/busy feedback, lost Apply responses and source changes during refresh.
  ISSUE-105 additionally needs real group retargeting, All/None, moved groups,
  and matching preview/Apply/replay. Measure whole request/render tails and
  cancellation with representative larger designs; do not infer speed from
  one combined response bound or the finite private limits.
  Include group/plane changes followed by returning to their original values,
  untouched Apply preserving exact curvature, reopening after hover/drag,
  canonical sibling arcs/labels staying hidden in feature preview, and explicit
  status/refresh recovery after a lost Apply response. Unit tests do not prove
  this interaction is usable. ISSUE-106 additionally needs exhaustive grouping,
  frame continuation and save/reopen after its compatibility-aware correction.
  This checkpoint passed 373 focused backend tests and the full frontend suite
  (8,441 passed/one existing skip, 727 files, 320.32 s). Those results leave all
  desktop, broad backend and measured responsiveness debt above outstanding.

- **MV-49 — OUTSIDE REQUIRED COMPLETION — LEGACY RECOVERY (reconciled 2026-10-26).**
  Operating contract §10 excludes old-file conversion/repair from completion. Retain the optional recovery evidence and test charter below as historical convenience work; no app qualification is claimed and no milestone credit is added.

  **Historical charter and evidence; old status/next-task claims superseded:**
  **NOT VERIFIED IN APP.** Open File → Recover recipe from file… with a supported
  native empty-root `.nadoc` containing the known v1 grouping ownership defect;
  the tiny fixture is generated by `tests/test_part_recipe_file_recovery.py:saved`.
  Preserve the original file and work in an isolated validation workspace with
  Archive mounted for runtime/browser artifacts. Keep a different part open
  with undo/redo available. Inspect the file, review each offered grouping repair
  and the excluded data, explicitly select repairs and acknowledge exclusions,
  then evaluate and download the recovered copy. Reopen that download separately,
  verify its history and edit an upstream parameter. Check the new document ID,
  stable feature identities, regenerated geometry and readable diagnostic text.
  The original file and the previously open part/history must remain unchanged.
  Cancel during inspection and evaluation, close/reopen, switch files while a
  reply or hash is pending, and retry after busy/timeout feedback. No late reply
  may enable a stale download. Check unsupported/imported/oversize files, strict
  host refusal, browser SHA support, keyboard focus and download filename/bytes.
  Measure actual request/render responsiveness and larger admitted recipes;
  bounded unit tests and tiny HTTP reconstruction do not qualify interactive
  latency. Full desktop acceptance remains FH-27; this does not add a milestone.


- **MV-50 — DONE — ORDINARY SUPPORTED EDITOR (reconciled 2026-10-26).**
  October 19 Extrude C1–C9 acceptance and source-reference repair supersede the S51/S52 partial status below. Aggregate FH-27 remains; retired organization/legacy work is not part of MV-50.

  **Historical charter and evidence; old status/next-task claims superseded:**
  **PARTIALLY VERIFIED IN APP (S51/S52).** Initial Bundle, Segment, Continuation, Deformed Continuation, Frame, Circle and Overhang lifecycles pass Cancel, source-bound Save, native geometry/proof, downstream replay and undo/redo/save/reopen with clean consoles. S52 commits changed cells/placement organization where applicable, offsets/strand filters, Continuation source frame, Deformed Continuation derived frame, independent Frame translation/name and Overhang length/reuse choice. See [S52 evidence](docs/audits/feature_history_20261014/extrude_family_matrix_20261018.md). Remaining alternate input/source modes and failure/resource charter stay open; use verified machine-local scratch. Continue coverage for Bundle, Segment,
  Continuation, Deformed Continuation, Frame, Circle and Overhang history edits
  from the latest cursor, including earlier rows with later features and evicted
  recovery. Change cells/lengths and each relevant ordinary option; check source
  frame/helix selection against the historical prefix, derived versus stored
  frames and explicit placement. Inspect the resulting geometry; undo/redo,
  save/reload and independently verify the complete history. Check missing
  sources and broken downstream references retain the current part and draft.
  Switch/reset documents during an outstanding Save, exercise protected-loadout
  refusal and a lost response, and ensure no stale result replaces newer work.
  Check table scrolling, keyboard focus, source-ID usability and error messages.
  Measure representative capture/proof/publication and complete HTTP/display
  latency separately; the five-second worker budget excludes response geometry.
  Legacy recovery editing remains available where its prior conditions hold.
  Organized mode requires its existing disabled host gate; this task does not
  qualify rollout. This is part of existing FH-27, not an added milestone.

- **MV-51 — DONE — ORDINARY SUPPORTED EDITOR (reconciled 2026-10-26).**
  October 19 Guide-only Sweep C1–C9 acceptance supersedes the S50/S53 partial status below. Both production gates are ON; aggregate FH-27 remains.

  **Historical charter and evidence; old status/next-task claims superseded:**
  S48/S49 verify upstream Bend/Twist edits with downstream attached Sweep in the ordinary app, including exact native placement and persistence; they do not qualify editing Sweep itself. S50/S53 exercise that editor. See [S49 evidence](docs/audits/feature_history_20261014/twist_sweep_replay_20261018.md).
  **PARTIALLY VERIFIED IN APP (S50/S53).** Attached-end (S50), independent, attached-start and sticky-detached source modes (S53) pass the tiny editor lifecycle with later Extrude, native geometry/proof, exact Cancel/redo preservation, Apply and undo/redo/save/reopen. S53 verifies prefix source inventory, plane availability, ligation draft toggles, explicit endpoint orientation and saved source/detach identity; moving the origin back stays detached. [S53 evidence](docs/audits/feature_history_20261014/sweep_source_matrix_20261018.md). S54's two Sweep→nick success/refusal scenarios are the sole next task, unstarted. Source switching, alternate planes/strands, cell picking, canvas transforms, races and resource acceptance remain open; the full charter below is retained.
  Exercise independent and attached start/end sources, prefix-only cells and
  frames, plane/strands/ligation, add/remove path points, automatic and explicit
  orientation, canvas translation/rotation and sticky origin detachment.
  Previous/Next must retain the draft. Check warning visibility with visual
  preview on/off, feature-stage labelling and canonical scene restoration.
  Apply a length change through a later nick: keep its recorded address, rebuild
  later history and verify undo/redo/save/reload/cold proof. Remove its source
  cell: show the failing feature and missing helix; retain the source and draft.
  Cancel during Prepare/evaluation, Escape, switch tools/documents, same-ID reset,
  expiry and a lost Apply response must never publish or adopt a stale result.
  Check that hidden legacy Extrude controls cannot commit from the private picker.
  Measure actual capture/evaluation/Apply, HTTP/display, lock and retained-memory
  costs on representative admitted recipes. Tiny tests and cooperative deadlines
  do not qualify interactive speed or larger designs. Both rollout gates remain
  false until qualification; legacy creation/recovery remain available. This is
  the existing FH-27 exit, not additional milestone scope. VR stays deferred.


- **MV-52 — DONE (revised cluster/individual scope) — Move/Rotate history (2026-10-26).**
  Production client/host gates ON. Existing creation/history controls, constraints,
  chronological poses, downstream failure/dependents, mid-log refusal, exact Cancel,
  single Apply/undo, redo/save/reopen and independent cold replay qualified in app.
  Single and multiple clusters publish complete native geometry atomically; pose
  recovery takes priority over partial topology display after staple reclassification.
  Small6×84 / large18×504 / posed-large preview translation p9576/889/909ms,
  rotation67/877/890ms; Apply421/2670/3059ms; Cancel59/59/77ms.
  Forty samples each; GPU raster excluded (SwiftShader). One follow-up remains for
  nominal500ms preview; all C8 values satisfy existing2× allowances. Experimental
  arbitrary named-group motion is retired. Assembly/VR and broad regression debt
  are excluded from this closure; see the transform plan and current handoff.


- **MV-53 — DONE (ordinary-part editor) — Fine Routing history inputs (2026-10-25).**
  Production editor ON. All22 native forms exercised through the Feature Log,
  including reference-prefix controls, nested batch add/remove/reorder, immutable
  output slots, exact Cancel, downstream sibling/Bend/Extrude rebuild, one undo/redo,
  save/reopen and independent cold replay. Clear-all has an honest no-input view.
  Actual native downstream failure retains the draft and source, marks the failing
  child/blocked suffix, and clears on Cancel or corrected retry. Dependency deletion,
  mid-log refusal and delayed reference-load Cancel/reset pass. Full field bounds
  and the corrected18×84 desktop were inspected; final matrix/visual23pass.
  Small6×84 / large18×504 input p9528/41ms, Apply1.95/7.51s, Cancel78/286ms;
  opening2.04/4.64s. Large Cancel has one retained200ms-target performance task,
  within the contract's2× allowance. GPU raster excluded;18×504 SwiftShader visual
  timeout remains a stated limitation. No retained preview session after repeated
  opens; RSS includes warm caches. Source capture and packet capacities now admit
  the representative large part without weakening native proof or request guards.
  Organizational rollout, assembly/VR, physical qualification and broad baseline
  debt remain separate. Evidence and final regression counts:
  [Fine Routing acceptance](docs/audits/feature_history_20261014/fine_routing_history_editor_plan.md).

- **MV-54 — DONE — Ordinary connection lifecycle/removal (reconciled 2026-10-28).**
  Production Unapply/delete, source guards, failed-operation atomicity, undo/reopen and cold replay are qualified across direct, finite and indirect ordinary DNA connections. [FH-25 acceptance](docs/audits/feature_history_20261014/ordinary_connection_completion_plan.md#ordinary-connection-qualification--october-28-2026). Aggregate FH-27 regression/resource debt remains separate. Gate-OFF statements below are historical.

  **October 26 scope/defect update:** ISSUE-126 is corrected by native and
  publication occupancy refusal; incompatible dsDNA choices must fail atomically,
  not be qualified as successful connections. ISSUE-143 and ordinary desktop/
  resource qualification remain. PartGroup rollout and old-file owner migration
  in the historical U41–U43 extensions below are retired requirements. Use the
  portable scratch policy, not the obsolete mandatory Archive-mount instruction.

  **NOT VERIFIED IN APP.** With Archive mounted, privately enable backend
  `part_connection_disconnect.ENABLED` and frontend `nativeConnectionRemovalEnabled`
  together. Exercise Unapply and Delete on both direct types with equal/A-longer/
  B-longer endpoints and all finite/indirect variants. Verify restoration, absence
  of stale binding/Duplex/cluster/linker display, one Undo/Redo, save/reload and
  later reapplication. A failed/stale/refused request must leave the original
  design intact and never retry through separate legacy mutations. A saved A/B
  alternative must not disconnect an active A/C pair. Metadata-only API deletion
  remains distinct from the UI's applied Delete operation. Check protected
  loadouts, loading/error messages and current/straight geometry refresh; measure
  complete request/lock/serialization/render latency and retained memory.
  This is existing FH-25/FH-27 qualification, not new milestone scope. Gates stay
  off; assembly and machine-specific VR validation remain deferred.

  U41 organized lifecycle extension (2026-10-17): additionally qualify private
  `part_connection_organized_routes.ENABLED` with group rollout and the matching
  UI gates. Create/Apply/Connect/metadata/Unapply/delete and history editing now
  use the shared owned worker/publication host. Verify named group membership,
  complete geometry/history responses, input edits and repair, one Undo/Redo and
  save/reload. ISSUE-126 ambiguous dsDNA occupancy and ISSUE-143 unequal direct
  registers remain explicit failures, not qualified families. Capture diagnostics
  measured3–7ms normally but144.953ms when generation-2 GC overlapped142ms; the
  unchanged25ms capture deadline refused that request. Functional test cleanup is
  not a production latency fix. Qualify GC/load tails before enabling any gate.

  U42 repair extension: in the existing repair panel, inspect a broken connection
  definition, choose a prefix-derived Overhang A/B or saved-version replacement,
  save/review the proposal, rebuild and Apply. Verify stale expectations, failed
  prefixes, limited candidate lists, downstream results, one Undo/Redo and reload.
  Candidate eligibility must not appear as full recipe validity. Compound creator
  migration is still unavailable; do not present this adapter as complete repair.

  U43 owner-migration extension: on a recognized old literal-owner replacement,
  inspect inputs and choose “Follow native connection creators”. Verify the
  proposal names the selected feature, Save/Evaluate precede Apply, stale receipts
  and overlapping edits refuse, and output identities stay unchanged. After repair,
  change an upstream endpoint length across equal/unequal branches and back; verify
  suffix regeneration, undo/reload, and honest independent ISSUE-143 errors. Native
  dependency migration is not molecular validity. No automatic migration on load.

### MV-55 — Cadnano crossover frame fix — user review requested (2026-11-03, ISSUE-167)
Open `test.nadoc` in the cadnano editor, zoom in until crossover indicators are visible,
and inspect staple indicators plus Shift-hover scaffold indicators in both the original
and swept sections. User explicitly requested this review before autoscaffold work resumes.
Automated placement/undo/redo/reload checks are tracked under ISSUE-167; visual acceptance
belongs to the user. No autoscaffold changes are included.

### MV-56 — Extrude/Sweep continuous cadnano rows — user review (2026-11-03, ISSUE-168)
Refresh the editor for `test.nadoc`: ten rows should span bp 0–231, with the Sweep
continuing at bp 56 on the same tracks. Review numbering, the join, crossover
indicators and picking in each section. The design remains separate feature/segment
records internally. Automated checks exercise shared rows and real editing gestures;
user visual acceptance remains pending. The user authorized resuming autoscaffold
work on November 3; it is no longer blocked on this review.

2026-10-16 VR clipboard, updated after minimum-domain scope clarification: the registered tour validates clusters, overlapping base/bond/extension selections, and proteins/nanoparticles in rendered stereo and document history across all four motion profiles (12 cases). All canonical part-editor selection kinds are resolved; small picks copy the minimum owning domain(s), while explicit strand/cluster picks retain their scope. Native rigid-element export and post-paste visibility are now covered. Physical controller comfort and through-lens preview legibility remain manual coverage. Final evidence: `.development-artifacts/vr-clipboard-all-20261016/app-visible/`. Diagnostic capture settling is outside timed human-motion intervals; the earlier 289 ms variable-fast input-delivery failure remains retained in `.development-artifacts/vr-clipboard-20261016/app-isolated/`.

### MV-48 — PENDING: VR numeric popup dismissal (ISSUE-98, 2026-10-20)

After the current viewer session ends, start the rebuilt viewer. Load CPD p1 Alpine
trajectory with defaults; select the frame field. Aim from above and below the
panel, enter digits, Cancel: popup closes and displayed frame remains unchanged.
Reopen, enter a loaded source frame, Apply: popup closes and requested frame appears.
Check invalid input keeps Apply disabled but Cancel usable; repeat a generic numeric
option. Run Debug → VR Tours & Tests → Simulation jobs with trajectory-loop
validation across all four motion profiles. Production ray unit regression passes;
live stereo pixels and physical headset behavior remain unchecked because viewer
PID 1671029 was kept running. No SteamVR/session restart was performed.

### MV-49 — PENDING: exact-frame CPD and 24HB VR continuity (ISSUE-99, 2026-10-21)

Use the four completed CPD production jobs, default selected frames, Smooth OFF, and ball-and-stick, stick and VDW. Play after Load finishes and confirm no unsolicited pause following a style switch. Compare with 24HB P1 Alpine; separate head-motion judder from trajectory update cadence. Automated submitted-eye images establish visible molecular output, not physical comfort. Retain saved-coordinate fidelity; do not mask hitches by changing geometry or interpolation. The registered CPD playback benchmark supplies repeatable software measurements.

### MV-50 — PENDING: persistent-transform playback in the headset (ISSUE-101, 2026-10-21)

Repeat the registered CPD production playback workload across all four isomers and ball-and-stick, stick and VDW with Smooth OFF, then 24HB P1. Check head-motion stability separately from saved-frame delivery, including style switches and replay/seek. Automated exact-buffer/pixel parity and submitted stereo checks do not establish physical comfort. No molecular simplification is authorized by this optimization.

MV-50 follow-up (ISSUE-102, 2026-10-21): bounded block decoding retains exact CPU/GPU/pixel parity. Three-minute CPD and resident 24HB P1 checks are summarized in `docs/audits/vr_final_pass_20261021.json`; physical continuity remains pending.


### MV-51 — PENDING: slower Smooth pacing and compact vertices (ISSUE-104, 2026-10-21)

Use Debug → VR Tours & Tests → CPD production playback, then the large-workload
variant. Compare Smooth on/off across ball-and-stick, stick and VDW while moving
the head. Smooth deliberately advances saved endpoints more slowly and retains
all seven display interpolation fractions. Confirm the slower presentation feels
continuous, including pause, seek, loop wrap and style changes. Submitted stereo
and automated pixel/timing evidence do not establish through-lens comfort.

Publication follow-up (2026-10-21): startup-heap freezing removes the identified
long backend GC scan without changing GC for later objects. Four-isomer
atomistic checks pass, but browser-side request waits and encoding outliers
remain. Use the new startup factory on the next normal backend start; the live
session was deliberately not restarted. See `docs/audits/vr_publication_20261021.json`.

### MV-52 — PENDING: scientific alignment of p7560 reconstruction markers (2026-10-27)

Review Gerling Fig.S1 Page3 with reference42hb(1)-(3), offset17 and proposed
nick/junction markers enabled. Confirm helix40/41 markers under the selected BP
calibration and legibility at desktop size. These are hypothesis coordinates;
markers do not recalibrate the PDF or change design topology. Automated DOM/API
checks cover selections, numeric helix labels and four marker targets. Full
scientific alignment remains conditional on the editable row/BP calibration.

### MV-57 — Spreadsheet sectional selection (PENDING, 2026-11-04)

In a sequenced design with overhangs and crossover insertions, select a base,
domain, overhang, and crossover in 3D and in the cadnano editor. Verify the exact
letters are highlighted, changing sections on the same strand replaces marks,
and deselection clears them. Check multi-selection, reverse domains with loops,
overhang editing, and sequence search while marked. Unit coverage exercises both
spreadsheet hosts; a read-only browser check verifies domain/base marks and clearing
through canonical selection. Live picking gestures and appearance remain pending.

### MV-58 — Staple temperature heatmap readability (PENDING, 2026-11-05)

Open an existing sequenced part with both 21-bp and 42-bp crossover spacing in
Full/Beads view. Cycle the Tm button beside Length through domain, total Tfold,
and off. Inspect domain boundaries at close zoom and the adjustable legend
(default 20–90 °C) at whole-object zoom; gray must be distinguishable from blue low-temperature
regions. Check the longer-domain regions against the assigned sequences, rather
than assuming crossover spacing alone fixes Tm. Confirm that total mode gives a
uniform color per staple and off restores its prior colors. Numerical/model and
DOM lifecycle tests cover the calculations, unsupported states, sequence edits,
and restoration; the browser exercise covers actual mesh colors on U6hb. Human
assessment of readability on a mixed-spacing design remains pending.

MV-58 cadnano follow-up (2026-11-05): the same control is available beside Length
in the standalone editor. Check close-zoom domain boundaries, crossover colors,
selection visibility, and legend readability on mixed 21/42-bp routing. Browser
coverage compares the rendered path-canvas pixels across both modes and Off.

### MV-59 — Live oxDNA smooth motion (PENDING, 2026-11-09)

In Dynamics, select an existing prepared/completed oxDNA job and start Live.
Check the upper-left 3D-view popup; toggle Smooth while steering the field.
Smooth now fills/refills four queued frames and uses the same four-frame
Catmull–Rom interpolation as trajectories. Check startup latency, field-steering
latency, knot transitions, and Timing details under native simulation load.
Verify visually continuous CG motion, endpoint holds during slow frame production,
responsive toggle-off, and no residual updates after Stop or switching jobs.
Unit coverage exercises buffering, duplicate snapshots, teardown and stale-session
responses; the browser exercise uses intercepted frames, not a physical oxDNA run.
Real-simulation visual quality remains a manual check. No new design is required.


### MV-60 — Detached sidebar controls across physical monitors (PENDING, 2026-11-11)

Use View → Un/dock sidebars with an existing part or assembly, move the controls
window to a second monitor, and check readability and keyboard focus while
opening/closing columns. Compare local and Tailscale editor windows: controls
must affect only their own spawning editor. Exercise prepared trajectory seeking,
canvas-based plate interactions, feature drag/reordering, file/color pickers,
and modal/context-menu placement. Close the session, open another in the same
editor, and close/redock the popup. Do not launch a new simulation for this check.
Automated coverage exercises representations, native sliders, lighting, equal
column widths, session lifecycle, and owner isolation; unit coverage includes
repeated-control labels, dialogs, blocked popups and pointer-capture adaptation.
Physical-monitor behavior and the remaining specialized widgets require manual
inspection; no molecular geometry change or new design artifact is needed.


### MV-61 — Shared Extrude/Sweep cross-section workflow (PENDING, 2026-11-11)

Use the 3×6 square-lattice Extrude guide in `docs/guides/extrude.html`.
Compare XY/XZ/YZ cross-section selection, Next's 3D length view, long/short and
negative previews, and Previous with retained cells/length. Check camera framing
beside the popup at narrow and wide window sizes, free orbit in Step 2, and
normal-view alignment on straight/deformed continuation entry. Compare Sweep's
Step 1 behavior. Check history edit Apply and close/Escape cancellation. Browser
captures and software assertions exercise the workflow; human camera comfort,
legibility, the 0.5 s eased transitions (including rapid plane changes), and 15%
existing-geometry opacity (including crossover arcs) remain for review. Check original opacity returns on
close/Apply and after history-edit cancellation.
No deformed square-lattice extrusion is required; its existing implementation
limitation remains GUIDE-UX-004.

### MV-62 — Immediate simulation-job deletion (PENDING, 2026-11-12)

- Exercise Simulations → select a stopped job → Delete for each supported engine.
  Confirm that the row and selected-job details disappear immediately after any
  confirmation, including oxDNA descendants; another job remains selectable while
  backend deletion finishes. Failed deletion must restore the rows and show the
  engine's error without clearing a newer selection.
- Automated browser exercise: `frontend/e2e/simulation_job_deletion.spec.js`, using
  a read-only existing fixture and intercepted job requests (no authored jobs or
  molecular structures). Covers delayed response, stale refresh, and failure.
- App exercise and smoke are pending: `scripts/sim_guard.py smoke` refused on
  November 12 because a production NAMD process was running. No override used.

### MV-65 — Ctrl-right camera pan (PENDING, 2026-11-12)

Exercise Ctrl + right-drag in Turntable, Trackball and Multiscale, in part and
assembly views. Camera and target should translate together without rotation;
plain right-drag still rotates and middle-drag still pans. Regression exercise:
`frontend/e2e/mouse_pan.spec.js` (camera only, no authored structures or jobs).
App exercise/smoke blocked by the active-NAMD simulation guard; no override used.

### MV-63 — Inset title typography (PENDING, 2026-11-12)

Review centered titles in inset top border bars with long labels and 10–96 px
annotation font presets, including narrow windows and bottom-corner placement.
Browser assertions cover rendered typography, export compositing and save/reopen;
human judgment of legibility and long-title truncation remains for review.

### MV-64 — Visualization card layout (PENDING, 2026-11-12)

Review collapse-header affordances and View Actions label legibility at unusually
narrow sidebar widths and nondefault UI scale. Browser checks cover keyboard
activation, reload persistence, mirrored cards and uniform button metrics; a
rendered default-width screenshot was inspected during implementation.

### MV-66 — QD_OH1 sequence resize and undo arc restoration (PENDING, 2026-11-12)

In VoltronCoreArmV2, shorten the 3′ QD_OH1 sequence, then Undo and Redo. Its
root at h_XY_17_25[1223] must remain fixed; only the free end moves, and the
crossover arc must restore immediately. Verify Full and cylinder views and
both Overhangs/spreadsheet entry points. Backend real-file diagnosis and native
process replay pass; renderer-subscriber tests cover stale-junction invalidation.
The isolated browser now exercises the real file through sequence shortening and
Undo (including the menu), checks restored endpoints, and verifies subsecond
visible response in three final samples; a rendered screenshot was inspected.
Redo now also has menu/API browser coverage, six subsecond post-fix measurements,
and an inspected rendered screenshot. Full/cylinder and both editing entry points
remain pending.
The broad smoke suite is blocked by the active-NAMD guard; no override used.


### MV-67 — Sequence activity feedback across editor surfaces (PENDING, 2026-11-12)

ISSUE-192 adds shared nonblocking sequence-work tracking. The 3D spreadsheet
browser exercise covers rapid queued edits and preservation of an unfinished draft;
queue/indicator/recheck tests cover overlapping work and delayed checks. Manually
review the same indicator from the Overhangs Set/Gen controls, Connections,
Domain Designer sub-domain overrides, and 2D spreadsheet while changing drafts.
Confirm placement at narrow widths and that a failed edit clears activity while
retaining the ordinary error message. Shared request/lifecycle code and existing
editor regressions cover these routes, but those visual entry points have not all
been individually driven in the browser this session.


### MV-68 — Automatic annotation branch readability (PENDING, 2026-11-14)

Load `VoltronCoreArmV2.nadoc`, select the purple X3–X15 strands, and attach one
annotation with **Use selection**, then enable **Multiple anchors** (default off).
Orbit and zoom through dense and edge-on views;
check that endpoints remain identifiable and elbow detours remain readable.
Repeat with separated bases/domains, a rotated manual box, and multiple nearby
labels. Automated checks cover branch membership, exact selections, live positions,
shared-view preservation and export; subjective readability and motion stability
across these views still need a hand-check. No molecular edits are involved.

### MV-69 — Atomistic contact readability and base picking (PENDING, 2026-11-14)

Open an existing sequenced duplex in Ball & Stick, then Stick. In Representation
Options toggle **Hydrogen bonds & base stacking**; inspect cyan donor–acceptor
segments and amber centroid segments from several angles. With the checkbox off,
use the Base selection filter and click one base, Shift-click a second, then clear
selection. Confirm only the single-base selection automatically shows contacts,
and orbit through dense and edge-on views to judge dash legibility. The browser
regression exercises the real checkbox and representation buttons, supplies base
selection through the canonical controller, and checks rendered contacts. The
pointer-to-base gesture and subjective readability across dense designs remain
manual checks. No molecular edits are involved.


### MV-70 — Tethered collision drag feel (PENDING, 2026-11-17)

Open JJ_Hinge, relax its flexible network, select Geometry Cluster 2, open
Move/Rotate and choose Constrained (tethers). Drag translation arrows and rotation
rings toward the loose bundles behind the hinge with Detect collisions during
tethered motion on and off. With detection on, check that the six small flexible clusters yield in both
rotation directions while Cluster 1 stays fixed; also check stopping at immovable barriers,
separation from an initially overlapping pose, and smooth continuation after
release/regrab. Cancel and Undo must discard the complete preview. The automated
app exercise covers the real toggle, numerical motion, 60 repeated TransformControls
change events at 0.1/0.5/1 degree increments in both directions, and all-part
contact metrics. Keyboard M before selection is tested with delayed gate replies.
The desktop GPU run additionally covers completed Full frames (gl.finish),
120 updates across the relaxed and saved poses, max 171.8 ms on RTX 2080 SUPER.
Subjective raycast/pointer feel near crowded contacts remains a manual check.

### MV-71 — VR File popup comfort and physical feedback (PENDING, 2026-11-23)

Open left File → New Part in the headset. Check that the sidebar closes and
that all 42 large QWERTY keys and the filename remain comfortably visible. Type a name,
change case, delete, cancel, and reopen. Verify single hover-entry and activation
vibration on the pointing controller, including transitions to disabled controls.
Open the part browser, navigate folders and scroll a long file list; compare text
and metadata with the welcome library. Check Save As, overwrite confirmation,
New Part creation, saving before Open, native model replacement, and Close Session.
New Assembly must remain disabled. Offline production hit tests exceed 95% under
all four synthetic profiles at 0.6 m; they do not qualify physical human accuracy,
through-lens readability or comfort. The visible File demo additionally exercises
real native IPC, standalone popup rendering, typing/editing, cancellation, folder
navigation and session close with stereo and actual desktop evidence. It creates
no molecular structures. See `.development-artifacts/vr-file-qwerty/live/`.
Default placement and through-lens comfort still need human review; the demo
explicitly positions the wider keyboard 1.10 m away without shrinking its keys.

### VR File gallery styles — through-lens comparison (PENDING, 2026-11-23)

Compare all six options under Debug → VR Component Gallery → File menus.
Assess folder silhouettes, text density, selection visibility and comfortable
controller targets at the default gallery distance. Verify switching from minimal
recent files to the detail table and split inspector without moving the panel.
Automated native interaction/render checks and synthetic controller profiles do
not establish human preference, comfort or physical haptic feel. Sample actions
are intentionally confined to gallery state and do not operate on documents.

MV-71 update — approved option 4 is now the production VR File table, with
six-row paging and fixed commands. Verify through-lens readability of the
Modified/Size columns, long-name truncation, and default wrist placement on a
large real library. Desktop browser styling is unchanged. Native layout/ray tests
cover 14 entries over three pages; the live non-creating workflow checks actual
folder metadata, command switching, keyboard cancellation and session close.
Evidence: `.development-artifacts/vr-file-table/`. Commit-save, overwrite and
loading a real saved structure remain outside the non-creating demo.

MV-71 update (2026-11-24): shared QWERTY text entry now serves filenames and custom
scaffold sequences; numeric pads remain separate. Verify through-lens comfort,
Shift/symbol-page feedback and the new symbols target with real controllers.
Four button styles are desktop-only studies, not a selected production style.
Native images and synthetic controller profiles cannot close this comfort debt.

MV-71 follow-up (2026-11-24): Bevel / Slate production keyboard now has analog
6 mm local key travel. Native tests and all four synthetic ray profiles pass;
first-profile live pressure/hold/release/partial Cancel checks pass. Complete
four-profile live rerun and through-lens feel remain outstanding after SteamVR
`VRInitError_Init_HmdNotFound`. Retained attempts and cleanup:
`.development-artifacts/vr-keyboard-slate/`; see `docs/vr_text_keyboard.md`.

MV-71 update (2026-11-24): keyboard opening scale 0.84 and visible border now pass
all four browser/native motion profiles: trigger move/resize, physical grip move,
pressure/typing and cancellation, with 57 stereo/desktop review stages. Native
checks cover two-grip resize and acknowledgement persistence. Synthetic accuracy
at the new scale is 96.419–100%. Prior live completion debt is resolved by
`.development-artifacts/vr-keyboard-border/live-05/`; through-lens feel/comfort
remains open. Failed attempts and observation changes are retained in the parent
review directory. No structures saved; workspace/credentials/viewer cleanup verified.

## MV-CORNER-FAST-FIT-20261128 — PENDING molecular-placement review

Inspect Current, Candidate and exact defects for the screened faster Corner
candidate in Help → geometry Review. Pay particular attention to the 6HB bond
changes and the 2HB case whose faster trial pierces a ring and must retain Current
placement. Automated checks cover independent process replay, numeric screens,
UI rendering/focus/representation and open-document immutability. They do not
provide human geometry authorization or demonstrate NAMD relaxation/stability.
The 53-case posed phase sweep is complete (10 fallbacks); 16 native straight-display
failures and end-to-end cold-operation timings remain separate gates.
Production placement and geometry goldens remain unchanged.

## MV-74 — Video library desktop folder and PowerPoint playback

The history popup, real local MP4 playback/download naming, controls and GPU
relative-speed labels passed the browser flow. Check Open folder on the user's
Windows/WSL desktop and confirm that PowerPoint opens the resulting MP4. The
backend dispatches an explicit platform file-manager command; desktop-window
presentation was not visually verified from the headless browser. No further
rental is required for either check.

## MV-75 — Voxel-grid EM reflections and background local export (PARTLY DONE, 2026-12-02)

User reviewed the A/B and approved the voxel grid as standard; item 3 confirmed working by the user. Remaining: item 2 (long-movie temporal stability) and a paid RunPod dedicated-renderer validation.

1. EM analysis → Experimental · Native OptiX reflections: toggle Tetrahedra ↔
   Voxel grid with Native OptiX preview on; confirm the gold-surface glow
   reflections look the same to you (A/B sheet:
   `.development-artifacts/em-voxel-ab-20261201/comparison-frame0.png` and
   `reflections-crop-frame0.png`). Judge especially the gap hot spot and any
   blockiness at 128.
2. Render a long trajectory-EM movie with the voxel option and check temporal
   stability (no flicker/stepping from the per-frame regridding).
3. Render locally → close the tab → confirm the job completes and appears in
   View/Download Videos on your desktop session (automated run used an isolated
   backend). Automated evidence covers 4-frame runs only.

### MV-72 — File → Save Selection as New Part (PENDING, 2026-12-01)

Build a part with two separate extrusions (lattice extrude twice at
non-adjacent cells), move one cluster, then select the other extrusion's cluster
and run **File → Save Selection as New Part…** to a new name. Expect a success
toast listing carried/left-behind feature counts and any notes (renamed default
cluster, dropped lattice-frame registration). Confirm the open part and its file
are unchanged, the new file appears in the library, and opening it shows only the
selected helices with a feature log containing only that extrusion and its later
edits. Repeat with half of a single extrusion selected: expect a refusal naming
the feature that also creates unselected helices, and no file browser. Then select
part of a routed design whose scaffold/staples cross to unselected helices: expect
the "needs to be nicked/cut" dialog listing cut sites by visible helix label and bp,
Continue disabled with an "not supported yet" tooltip, Cancel closing it, no file. Backend slicing,
replay proof and the UI module are unit-tested (`tests/test_part_selection_save.py`,
`frontend/src/ui/save_selection_part.test.js`); the real menu/browser flow is not.

### MV-73 — Import option "Reconstruct features for NADOC?" + helix label field (PENDING, 2026-12-01)

File → Import caDNAno with `Examples/cadnano/2x4sq.json`, tick **Reconstruct features
for NADOC?** in the options dialog. Expect a toast "Reconstructed from 80 native editing
steps; history verified…" with the recentring note, a feature log of ordinary helix /
strand / crossover / sequence steps (no import row), and the same strands and colors as
an ordinary import (positions shifted only by the reported translation). Repeat with
`Examples/VoltronCore.json` (~1–2 min; busy indicator must stay up, no timeout) and
scadnano `Examples/VoltronCore.sc` (labels such as 53/54 must survive the gap where the
importer skipped helices 52 and 57). Import `Examples/Voltron_Core_Arm_V6.sc` with the
option: expect the warning "2054 unassigned scadnano bases ('?') imported as N" and a
reconstructed receipt after ~7 min (busy indicator must persist). Select a nucleotide, use the
helix **track** row: Fit to strands → Trim shortens the track without moving any nucleotide;
a range cutting occupied bp shows the refusal; one undo restores the track. Then select a nucleotide, edit **label** in the Properties panel helix
section, press Enter: the viewer label changes, one undo restores it, and the feature log
shows "Label helix …". Backend reconstruction and the label command are tested in
`tests/test_import_reconstruction.py`; the dialog/toast/editor units in
`import_origami_options.test.js` / `helix_label_editor.test.js`; the menu flow is not.

### MV-74 — Extrusion defaults and scaffold recommendation framing (PENDING, 2026-12-02)

Open Extrude in honeycomb and square parts: expect 42 bp and 64 bp respectively,
including straight/deformed continuation entry points. Select cells, click Next,
then a scaffold recommendation: the camera must fit the full new preview.
Previous/Next retains the selected length, reopening starts at the lattice default,
and history editing restores the recorded length. Regression coverage is prepared
in `frontend/e2e/extrude_defaults.spec.js` and
`frontend/src/scene/slice_plane_selection.test.js`. Execution was blocked by another
session's long-running corner continuity check holding the validation guard;
syntax and diff checks passed, but unit/browser/smoke checks remain pending.

### MV-76 — Feature log edge-railed scrubber (PARTLY VERIFIED, 2026-12-03)

In the full app, open a long feature history and scroll the selected feature
offscreen in each direction. Confirm the circle stays below the sticky loadout
controls or above the sidebar bottom, can be dragged to a visible feature, and
a click without movement leaves history unchanged. Repeat in assembly history
and configurations, with expanded clusters and after resizing the sidebar.
Five focused unit tests and three Chromium tests passed. Full-app read-only
`VoltronCoreArm.nadoc` (94 entries) was opened through the file-open UI, with
the library request redirected to in-memory import to avoid identity writes,
workspace saves blocked, and source bytes checked unchanged. Its selected last
feature moved from screen Y=1809 to Y=917 while the thumb stayed at Y=704;
at Y=694 the thumb aligned with the now-visible feature. Viewer rendering was
paused through the test hook to keep this sidebar-only check responsive under
headless rendering. Both edge drag gestures passed with the isolated panel.
Remaining: full-app assembly/configuration and expanded-cluster gestures, and
actual backend seek replay. No molecular fixtures were authored.


### MV-T-JOIN-20261204 — Corner depth and layer readability (PENDING user review)

Tools → Join → Corner-style T. Select a face-aligned square-lattice crossbar
and perpendicular stem. Compare depths 1 and 2 on two 4×4 beams: eight versus
sixteen duplex corners, with the inner stem connected at depth 1. Inspect the
remaining continuous crossbar layers, local native crossover reinforcement and
reported scaffold count. Confirm selection labels and colored bridge overlays
are readable at the desired medium-detail representation. Review undo/redo
and reject an intentionally rolled or nonperpendicular pair. Automated native
routing, atom checks, replay and control tests cover correctness; human visual
and design-quality review remains pending as requested by the user.

### MV-END-SIDE-20261204 — End to side face selection (PENDING user review)

Tools → Join → End to side: pick side cluster, lateral Hull Prism face,
end cluster, end cap. Inspect the native preview at the default midpoint,
then change attachment bp, Center, quarter turns and depths 1/2. Confirm
face highlighting, keyboard alternatives, Escape/back navigation, and panel
legibility on the user's display. The prior T Join row's prerequisite of
manually perpendicular beams no longer applies to this method. Honeycomb
and incomplete/single-row cross sections remain unsupported. Final routing
may reject a geometrically valid pose for polarity, material or atom checks.

### MV-POLARITY-20261204 — Scaffold-direction cylinders (PENDING user review)

End to side: before a cluster pick no hull faces; after a pick only that hull
appears and the selected cluster uses lattice-canvas blue/red polarity cylinders
without arrows. Check readability on the user's display, back/reset/cancel restoration,
and rotated bundles. Visualization → Coloring → Cylinder polarity applies to
helix-level elements in Full, Beads, Cylinders and mixed regions. Gray means
unknown/mixed. Review curved and shared-assembly appearance, partial visibility
and opacity controls. Automated native Join browser flow and shared GPU-buffer
checks pass; these do not replace human review of all assembly/view combinations.

### MV-CORNER-CYLINDERS-20261204 — Connected corner surfaces (PENDING user review)

Inspect the blue/red End to side placement preview while the corner check runs:
the end cluster's original location should not appear. Cancel/back should restore
the live model. Inspect the continuous miter surfaces at the eight depth-1 T
corners, then Apply and switch to Cylinders. Review standalone Corner guides at
other angles, radius changes, colors, hidden/partial regions, deformation and
assembly distance-based detail changes. These surfaces are display geometry,
not a modification of the molecular corner or its routing.

- **MV-END-SIDE-INSTANT-20261204 — PARTIALLY REVIEWED:** Real 4×4 square-lattice
  app test holds native validation while changing depth/bp/rotation; synchronous
  layout measured 2.5 ms, with 16 complete miter paths at depth two and original
  hidden. Screenshot inspected; checked Apply and independent replay pass.
  Larger-design interaction feel and subjective cylinder styling await human
  review. Provisional geometry is a cylinder guide; exact cuts/short seams still
  come from the checked native result.

- **MV-JOIN-CLUSTER-SNAP-20261204 — PARTIALLY REVIEWED:** Both End to side
  cluster stages use the ordinary selection magnet and yellow cluster glow.
  Real browser clicks verify hover glow and its removal on the face-stage
  transition; screenshot visually inspected. Full Join Apply/replay passes.
  Broad representation combinations and subjective picking feel remain for
  manual review; no separate Join snap radius was introduced.

- **MV-JOIN-ARRANGEMENTS-20261204 — PARTIALLY REVIEWED:** Native matcher tests
  cover both end faces, four quarter-turns, depths one/two, ambiguity rejection,
  deterministic choices and bounded discovery. Browser exercises the real
  Arrangement selector, immediate redraw, selected checked state, Apply and
  independent replay; selector screenshot inspected after improving wrapping.
  The 4×4 display update measured 2.1 ms. Non-default native validation may take
  about a minute. User review of alternative physical layouts and larger models
  remains open; polarity compatibility is explicitly not a feasibility claim.

- **MV-JOIN-OUTER-SECTIONS-20261204 — PARTIALLY REVIEWED:** Supersedes the v2
  arrangement acceptance. Tests now enforce both host-arm inventories, the full
  free end section, protected native bp planes, and nonpenetrating cylinder
  volumes including miters at depths one/two. The actual browser checked all
  48 outer endpoints/arrows on the 4×4 fixture and completed Apply/replay.
  Checked preview screenshot inspected with a three-quarter camera exposing
  all three outer ends. Broader manually authored cross-sections remain for
  user review. Unsupported pairings are rejected, not offered as solutions.


## MV-JOIN-DEFAULT-COLORS-20261204 — T-shape3 manual review

Default strand colors replace the red/blue Join override and global polarity
option. Short scaffold end arrows retain their 5′→3′ direction in standard axis
gray. Focused frontend (77) and live Join selection/preview/Apply checks pass;
32-helix T-shape3 was inspected in the native cylinder renderer at overview and
joint-detail scales, and publication/reopened independent replay passed.
Human acceptance of the example and larger/irregular cross-sections remains
open; see `workspace/Join Tests/T-shape3.nadoc` and `docs/cluster_join.md`.

## MV-JOIN-POST-SCAFFOLD-20261205 — rebuilt T-shape3

The previous seven-feature example is superseded in the active workspace by
six native steps: Extrude, Rename Cluster, Extrude, Rename Cluster, End to side,
Autoscaffold. One scaffold covers all 32 helices; all 32 seam records, staples
and poses survive routing. Native geometry and saved/reopened replay pass.
Overview and miter-detail views inspected; normal editor reopening and cluster
rename are checked in an isolated copy. User acceptance and broader cross-section
coverage remain open. Open **This computer → Join Tests → T-shape3**.

## MV-JOIN-FULL-PREVIEW-20261205 — solved Full representation

Automated browser checks and an inspected overview confirm the transition from
instant miter cylinders to Full DNA after checks. The visible bead/base inventory
matches the native packet; source/provisional cylinders are hidden, Apply returns
the same coordinates, and the native command independently replays. Selected
view: `.development-artifacts/join-full-preview-20261205/solved-preview.png`.
Human acceptance of dense junction legibility and larger cross-sections remains
open. This revision does not change the active T-shape3 design. Current runtime
canonical coverage is 0/16 pairs for the 4×4 fixture; the checked native fallback
is explicit, and the newly completed experimental 1HB library is not promoted.

## MV-JOIN-TOOLTIPS-DEPTH-20261205 — compact solve workflow

Inspected the real browser's uniform Extrude-style ghost cylinders and compact
panel, followed by checked Full DNA at depths 1 and 2. Both browser workflows
pass native replay and complete Apply; control tooltips and coarse pending/ready
progress are covered by factory tests. The precomputed bound is tested for
4/6/8 layers and rectangular quarter-turns, including blocking solve requests.
Human review of tooltip ergonomics and additional cross-sections remains open.
Evidence: `.development-artifacts/join-tooltip-depth/`; actual T-shape3 was read
and replayed in isolated memory, not modified or republished.

## MV-JOIN-CANONICAL-OFFSETS-20261205

End to side algorithm 4 uses the canonical library's solved retained-tip offsets
and reciprocal insert counts before native assembled validation. Inspect the
T junction at depths 1 and 2 in Full and cylinder representations, especially
both crossbar arms and the nonjoining stem end. Automated browser coverage checks
native Full preview/Apply equality, complete representation inventory, hidden old
geometry and replay; screenshot review covers the standard 4×4 fixture. Other
cross-sections, assigned sequences and nondefault face/roll combinations are not
claimed as exhaustive visual coverage. Evidence is local under
`.development-artifacts/join-library-offsets/`. No user design was republished.


## MV-JOIN-OBLIQUE-20261205 — native oblique panel

Automated actual-app checks at60°/depth2 and120°/depth1 exercise real cluster and
hull-face clicks, Beam angle, immediate cylinders, solved Full preview, Apply,
saved replay and cleanup. Screenshots were visually inspected. The complete
headless960-case T-shape3 panel is measured separately. Manual aesthetic review,
VR gestures and other face/roll combinations remain unqualified. Evidence:
`.development-artifacts/join-oblique-solve/`. The end-adjacent Autoscaffold defect is fixed by version7 (ISSUE-331);
additional real UI qualification is recorded with the panel evidence.

## MV-JOIN-HONEYCOMB-20261205 — current HC implementation (PENDING user exploration)

Use Tools → Join → End to side on two honeycomb clusters. Pick the side cluster,
its hull face, the end cluster, then its end cap. Exercise 0.5 depth increments,
30° end rotations, the five beam angles and attachment bp. For the native 4×4
reference, Side1 / Finish end / rotation180° / centered90° is a passing control.
Apply after Full preview, then use Seamed Autoscaffold if one scaffold is wanted.

Fresh actual-app validation passed cluster snap highlighting, hull selection,
depth0.5/1 miter counts, the depth2 limit, a 30° width rejection, the accepted180°
orientation, Full preview, Apply and independent history replay with zero detected
clashes/piercings. Miter and Full screenshots were visually inspected; temporary
captures were pruned after review and all owned test state was cleaned. Compact
evidence: `.development-artifacts/join-honeycomb-manual-handoff.log` and receipt.
The 46-case and longer-beam reports document the known width/strand-role rejections
and non-corner clearance failures. Other cross-sections, arbitrary source poses,
rapid interaction sequences and subjective appearance remain for user review.

## MV-JOIN-SHARP-MITER-20261205 — cluster role colors

Actual-app60°/depth2 and120°/depth1 pass real cluster/hull clicks, sharp blue/red
provisional materials, immediate setting updates, complete solved Full preview,
Apply and saved native replay. Screenshots inspected at1600×1100: red moving stem,
blue fixed arms, hard miter boundary and standard arrows; source geometry hidden.
Unit checks cover all five angles and a zero-length arm. Other face/roll choices,
VR and subjective aesthetic approval remain unqualified. Both owned workspace
roots and bridge files were removed. Evidence: `.development-artifacts/join-optimization/`.

- **MV-SHARED-HISTORY-20261208 — VERIFIED for single-backend editors:**
  Independent Chromium contexts (two 3D windows and cadnano) share edits, real
  loadout selection, two keyboard undos/redos and cadnano undo. One measured edit
  reached both remote editors in 517 ms, including request and polling. Five live
  Nvidia handles match the unchanged saved file and one owner. Large-part sync
  latency, offline/multiple-backend editing and durable undo are not established.
  Isolated browser artifacts were removed. [Details](docs/part_history_sync.md).
