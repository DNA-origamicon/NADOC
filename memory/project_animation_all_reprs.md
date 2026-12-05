---
name: Animation system — all representations
description: CG beads, atomistic, and molecular surface all participate in the animation pre-bake + lerp pipeline
type: project
originSessionId: 7e08699f-f784-4b54-ac56-e0a843377a6f
---

# Animation across representations

## Topic navigation and current boundaries

Reorganized October 17, 2026. Read the retained contracts here, then only the
matching detail below. Dated results and old handoffs are not new verification
or authorization; current user instructions and `CLAUDE.md` take precedence.

All three representations are animated via the same pre-bake pipeline in `animation_player.js`.

> **Scope (2026-08-02):** this file covers the **feature-log** pre-bake only. **Trajectory
> keyframes no longer bake here at all** — they drive the jobs panels' display controllers via
> `scene/trajectory_keyframes.js`, so they inherit that path's per-job cache, memory budget,
> topology-once fetch and serialised fetch queue. See `.claude/rules/animation.md` →
> "Trajectory keyframes". The player's private trajectory pipeline (`_bakedTrajectories`,
> `_bakedTrajAtom`, `_bakedTrajSurf`, the fixed 40/20-frame caps) is **deleted**.

## Cloud video validation messages (2026-12-02)

Cloud and backend-local video dialogs use `errorDetailToMessage` for API failures,
so a model-level 422 shows its explanation instead of serializing the complete
submitted document. Compact NAMD DNA trajectory packaging is now implemented (see below); feature
animation, oxDNA cloud trajectories, and solvent/trajectory-EM overlays remain blocked.
The saved `646edfb1` input, submitted to preview with cloud execution, reproduces
that gate (30,329-byte validation response). The running dialog now displays only
the explanation and keeps Submit disabled. No pod or job was created. Verified
40 focused frontend tests and a browser check against the live validation endpoint;
reproducible read-only harness: `.development-artifacts/cloud-video-validation-20261202/`.

## Compact NAMD cloud dependencies (2026-12-02)

`backend/video/compact_trajectory.py` packages the authored trajectory ranges at
their selected per-segment stride, adjacent interpolation knots, and startup/model
frames. It retains original raw/composite numbering and stores lossless DNA-prefix
float32 arrays and full-precision cell data in streaming NPZ files with explicit
`.compact.json` sidecars. These are read-only display dependencies, never new
simulation outputs or authored structures. Missing coordinates fail explicitly.
Allowlisted shared PSF/PDB/mapping metadata and the upstream frozen design travel
once. Background full-trajectory scientific precomputation is disabled in the
private compact workspace. Surface playback uses the same lightweight measured
atom tables as atomistic playback; five source-frame comparisons were bit-identical
to the ordinary surface extraction in 2hb_1xT.

The cloud controller builds and hashes dependencies before renting, verifies the
frozen package on resume, includes dependency storage in worker sizing, uploads
it separately from the runtime, and the worker unpacks it into its private workspace.
The dialog reports included source frames. Current scope: NAMD DNA trajectories;
oxDNA, solvent/box overlays, trajectory EM, and feature animation remain blocked.
Preparation retains the whole selected keyframe range (not merely the output
frame timestamps), so a short clip can include extra source frames required by
current playback preparation. A 2,048-source-frame limit prevents accidental full
trajectory transfers; narrow the range or increase trajectory stride when needed.

2hb_1xT evidence: 51 source frames out of 5,000, 2,557,471 bytes uploaded versus
1,992,340,552 source DCD bytes, including shared metadata. All 51 raw coordinate/cell
frames were exactly equal. Isolated compiled OptiX export completed three frames
at 1920×1080, 128 samples, using only the compact archive. Evidence and harnesses:
`.development-artifacts/compact-video-20261202/`.
Live browser review/submission then completed RunPod job
`9e6dcf5c055243b398aae25eed47f556`: RTX 4090, three 1080p frames, each native tile
reported 128 samples. Download/frame-count verification passed; decoded first/last
frames visually matched the local reference geometry. Recorded spending $0.1107;
provider absence independently confirmed after teardown. 68 focused backend tests
and 41 frontend tests passed (three empty-segment fixture regressions corrected and
the affected nine-test surface file rerun). No full-movie export or broader engine
support is implied.

## NAMD smooth surface exports (2026-12-02)

Smooth NAMD movie export now remeshes the heavy atoms at each sampled time,
using the same Catmull–Rom coordinate interpolation as atomistic playback.
Previously export retained one mesh skinned to four nearby nucleotide frames;
flexible ssDNA ends in `2hb_1xT` stretched that fixed connectivity into sheets.
`md_surface_sample.py` preserves atom identity and never mutates trajectory data.
The frames-surface route accepts a bounded sample with explicit spline neighbors;
the shared controller awaits it through `exact_surface_sample.js` on exact export
settling. Both native and browser video exporters request exact settling.
Interactive smooth preview retains approximate skinning; oxDNA is unchanged.
Exact surfaces now reuse the bounded, cancellable MD playback worker instead of
spawning a fresh interpreter for each frame. Every mesh is still rebuilt; imports
and topology are reused, and each request closes its DCD reader in a finally block.
Four ABBA exports (10 frames each, 720p/64 samples) measured surface settling at
4.24 s/frame before reuse versus 1.82 s/frame after; total clip export 173.4 s
versus 128.5 s. All 24 surface payloads per run were byte-identical across all
four runs. Estimated 150-frame duration drops from 20.8 to 14.5 minutes; this is
a projection, not a measured full export. Evidence and reproducible harness:
`.development-artifacts/surface-export-optimization-20261202/`.

Verified five real app/Native OptiX MP4 samples spanning source times 1.667–3.000 s,
including fractional trajectory samples, at the original 1280×720 / 64 samples.
Decoded before/after frames at 2.000, 2.333 and 2.667 s show the scaffold-end
sheets removed. Evidence summary: `.development-artifacts/surface-export-20261202/`.

## Temporally interpolated detailed surfaces (2026-12-02)

The latest detailed-surface export was `646edfb1`; newer `9095ef6f` and
`32e0477f` movies used VdW representation. Consecutive detailed-surface frames
showed ridges/highlights popping despite smooth Catmull–Rom atom positions.
Independent per-output-frame occupancy solves snap atom seeds to the 0.05 nm
lattice; independently changing triangulation/refinement adds temporal variation.

For fractional smooth NAMD export samples, `surface_temporal.py` now interpolates
solved endpoint SES scalar fields. Each strand remains independent. Inverse
atom-displacement transport brings both endpoint fields to the current Catmull–Rom
atom pose; smoothstep blends only the residual fields. It does not ease the atom
motion. Marching cubes extracts fresh topology, allowing contacts to open instead
of stretching old triangles. Exact trajectory knots and still surfaces retain the
existing solve. Interactive approximate preview and oxDNA are unchanged.

Endpoint fields use the existing closing/filter/grid resolution, with halo tiles
and a reclaimable 128 MiB LRU. Sampling is restricted to a conservative envelope
around current atoms; it does not coarsen the surface lattice. The motion mapping
uses four nearby atoms within the same strand and is a display interpolation,
not a new physical SES solution at every intermediate pose.

Verified 24 actual Native OptiX frames spanning 4.0–4.8 s at 1080p/128 samples.
Inspected decoded sequences showed reduced abrupt highlights and intact scaffold
ends. Foreground grayscale temporal second-difference magnitude fell 24.46% after
1-pixel spatial filtering (no temporal filtering); this includes real motion and
render noise and is not a pure shimmer metric. Surface settling averaged 2.55 s
per output frame; performance should not be equated to the earlier different-window
benchmark. 32 focused tests cover motion transport, separation, strand ownership,
tile seams, cache bounds, and unchanged stationary/still detail. Evidence and a
looped before/after video: `.development-artifacts/surface-temporal-20261202/`.
Temporary runtime/workspace snapshots were removed after the sample export.

## Video scheduling and WSL clock changes (2026-12-02)

Three 300-frame dedicated exports (`ab22bb6c`, `cf43cfc6`, `ff892b46`)
failed with the frontend symptom `Missing trajectory surface batch`. All three
backend traces ended at `TrajectoryActivity.try_acquire`: `min()` on an empty
queue. This was not stale browser code: dedicated exports freeze their runtime
and launch their own browser. Reservation liveness compared epoch process start
timestamps, which change when WSL corrects the system clock; launch records
showed boot epoch shifts of 21, 16, and 3 seconds at diagnosis. A live waiting
process could consequently lose its ticket during stale-record cleanup.

Memory reservations now use kernel process start ticks when available, retaining
legacy timestamp fallback. Lost pending tickets rejoin admission without bypassing
active work; lost active tickets fail closed. Tests cover clock adjustments, PID
reuse, removed pending/active tickets, FIFO/health priority and cancellation.
Replacement job `646edfb1773e4a92b19419974e40ce23` completed all 300 frames
at 1920×1080, 30 fps, 128 samples with the failed attempt's exact input hash.
Independent ffprobe counted 300 frames / 10 seconds and a full ffmpeg decode
passed; early/midpoint/final frames were inspected. The monitored boot epoch
shifted by 50 seconds during this successful run. All 39 focused scheduler,
reservation, and MD runner tests passed. Temporary runtime/snapshot cleanup
completed normally.
Evidence: `.development-artifacts/video-queue-clock-20261202/`.

## Progressive trajectory replay (2026-11-11)

Reproduced `2hb_1xT.nadoc`: full playback reaches NAMD frame 50/50, then
replay reports `Could not load trajectory be74a1436d66`. Animation release
cancelled the controller's load signal/epoch even after loading completed.
Progressive pages share that lifetime, so the retained frame count described a
disposed stream. `cancelPendingLoad({preserveTrajectory:true})` now retains a
successfully loaded trajectory; unfinished loads still abort. Full teardown and
job switches retain their ordinary cancellation behavior. The regression test
uses the real display controller and page loader across repeated release/prepare
cycles, including a previously unread page, rather than a cache-only mock.
Verified three consecutive full plays of the saved animation (13 s, frame 50/50,
no error toast; each progressive page downloaded once). Frontend suite: 10,370
passed, 1 skipped. Browser autosave refreshed only the embedded snapshot's gzip
timestamp; decompressed content and all other fields matched the earlier user
session. Diagnostic session/cache and screenshots were removed.

## Compiled offline presentations (2026-11-11)

`Pre-compile` and `Load` share a row (8px gap) below `Start Presentation`. Keyframe
headers compact at 320px and wrap below that; titles show `Keyframe N` or `KN` when narrow; numeric fields reserve space for `99.9` and spinners.
Individual compilation stays in the background, without standalone play/download UI or success text.
Matching film icons mark full or individual compilation; video badges and a separate
readiness rail show matching compiled clips, with stale detection after timeline/source edits. Video size has an explicitly themed select. Compilation renders one WebM
per selected keyframe, exact entry/exit images, captions and companions into an
import-free HTML player. Play/pause, skip, jump, replay, held endpoints and fullscreen
work without any server or trajectory files. This is not an authored molecular part.

`scene/compile_presentation.js` prepares the schedule once and reuses regular export
readiness/compositing/encoding. Individual previews prepare preceding context but
omit later keyframes and encode only the chosen clip; their result does not replace
the full presentation. 720p/1080p, 1–60 FPS, minimum one-frame holds, 256 MiB video cap.
Renderer and player flags restore on success/error/cancel. Entry images reuse the
first sampled frame; separate exact endpoints avoid ending short of the authored pose.
Native WebCodecs prefers supported hardware VP9/VP8, falls back automatically, and
retains quality timing/bounded queuing. WebGL renders the shared scene serially;
no multi-GPU scheduling or large-origami performance benchmark is claimed.

Completed files save to `NADOC_WORKSPACE/compiled_presentations` (default
`workspace/compiled_presentations`). `routes_presentations.py` streams bounded uploads
into temporary files; `core/presentation_library.py` publishes immutable SHA-256-named
HTML and metadata, lists only complete records, and rejects path/symlink escapes.
Downloads are attachments with sandbox/nosniff headers, never app-origin execution.
`Open compiled presentation…` now uses a single library modal outside sidebar mirrors,
not an OS file picker. It lists server entries and this origin's IndexedDB copies.
Opening fetches all videos before playback, validates data-only metadata, and rebuilds
the trusted sandboxed player. Browser persistence is requested; storage failure is
reported without blocking in-tab playback. No arbitrary Downloads-folder access or
remote-machine guess is used. Downloaded standalone HTML remains the independent
backup: local browser storage does not install the NADOC app shell for offline boot.

`Play compiled` embeds video above the canvas. `Inspect in 3D` pauses it, maps the
encoded sample or exact held endpoint into the saved animation schedule, restores
initial camera/joints, and waits for the existing live pipeline. Orbit/zoom and normal
app controls then remain available. Return restores video position and play/pause state.
Cancel, unavailable frames, source changes and obsolete completions leave video usable.
An editor action can take scene ownership without being stopped on return. Live 3D
needs the matching source and reachable/cached data; the HTML carries a source fingerprint,
not molecular data. Fullscreen inspection reveals the normal app and can return fullscreen.

Browser verification covers selected synthetic NAMD frames with ions/box and a read-only
existing example. A second browser profile downloads a server presentation, caches it,
then opens/plays with networking disabled; standalone HTML also makes zero HTTP requests.
Server tests cover complete publication, deduplication, bounded uploads, cleanup and
path protection. Browser files/reports/workspaces and build output use failure-safe scratch.
Library checks: 4 API tests and 2 browser workflows passed; 10,347 frontend assertions
passed / 1 skipped, but the final native-placement audit failed. Build/lint passed.
Follow-up fixed omitted display-field contracts and leaking test mocks. Eight native
incidents were individually reviewed/acknowledged; placement gate is clear. 380 focused
checks, 78 metadata checks and two offline browser workflows passed. The intermediate
FAST rerun had 20,697 passes/45 failures; 44 schema failures subsequently passed focused
checks. One experimental CPD preview-contract failure and deferred FULL-suite debt remain.
See ISSUE-186 and `.development-artifacts/native-review-20261111/`.
`main.js` LOC delta: 0.

## Local presentation mode (2026-11-10)

The parts editor's Animations tab has a red **Start Presentation** button above
Camera Poses. `ui/animation_presentation.js` owns local fullscreen and manual
navigation; it reuses the existing player's preparation, seek and settle paths.
Each keyframe plays its transition and hold, then waits with its caption visible. Click, Space, Right/Down
or PageDown advances, interrupting any remaining transition/hold and starting the next
keyframe. Forward during the final keyframe exits immediately. Right-click, Left/Up,
PageUp or Backspace jumps directly to the previous keyframe endpoint and waits
without replaying its transition. Navigation generations discard obsolete async
frame completions, including rapid input while scene preparation settles. Esc,
native fullscreen exit, cancellation/errors, document teardown, or completion of
the last keyframe restores the editor. Loop/bounce and disabled-pose settings are
restored; saved animation timing is unchanged. If native fullscreen is unavailable,
the canvas fills the browser viewport. Assemblies and assembly part contexts are
excluded by the requested initial scope. This does not create a shared presentation.

## Construction sequences (2026-10-08)

Existing state-pinned keyframes now traverse all intervening **top-level** feature-log
states during their transition, in either direction. Initial (`-2`) and all-active
(`-1`) are chronological endpoints; the last explicit entry and all-active do not
add a spurious extra operation. Null pins inherit, identical pins hold, and zero
transition duration is an intentional cut. Routing children remain grouped under
their top-level tick, matching the existing State picker.

`feature_animation_sequence.js` owns tick planning and adjacent-pair interpolation.
Camera, spin, binding and joint channels retain the whole-keyframe timing. Each
representation uses the same adjacent build pair. Preparation processes one feature
position at a time (with representation requests together), reports progress, and
fails on missing states instead of quietly exporting an incomplete animation.
The compact batch geometry uses the same optimized evaluation/native slab path as
scrubbing; it never seeks the editable document or pushes undo history.

Historical DNA rendering now uses `feature_animation_display.js` and the existing
external-snapshot renderer API: geometry-batch also supplies `display_design`
without feature-log snapshot bodies. This restores earlier routing and sites that
are absent from the currently edited state. Nanoparticles use the same historical
snapshot lifecycle. A larger adjacent topology carries grow/shrink interpolation;
exact tick endpoints use exact historical topology. Stop restores the editor.
Sweep additions reveal in authored path order using the stored bp range and
`SweepParams.direction`, including continuation toward lower bp. Reverse playback
retracts from path end. `sweep_animation_reveal.js` supplies per-site scales for
beads/slabs/atoms/bonds and cached triangle draw ordering for curved tubes/surfaces.
Existing material stays visible. Surface batches retain per-vertex nucleotide IDs;
no molecular coordinates, topology or feature timings are changed by the reveal.
The same seek path drives preview and frame-by-frame video capture.
Rigid cluster motion starts from the historical pair's source shape; unchanged
clusters no longer suppress deformation/position interpolation.

An already-prepared preview can supply CG states to export/replay while the source
Design and geometry objects remain unchanged. Explicit Stop releases the cache.
Background hydration of omitted snapshot bodies does not invalidate preparation;
actual history/model edits still do. The editable topology, feature cursor, and
undo stack are not animation state.
Ordinary snapshot replay now restores all three nanoparticle collections too;
the earlier generator-only restoration left future cargo present during scrubs.

Atomistic batch requests can opt into historical atom/bond metadata with
`include_topology`. Matching identities interpolate; changed atom identities
switch to the appropriate historical model instead of lerping unrelated serials.
`feature_atomistic_display.js` owns that choice. Topology changes in the heavy
representations are discrete model changes, not chemical reaction simulations.

WebM export in both Animations and Photo uses `encode_webm.js` with Mediabunny /
WebCodecs, explicit presentation timestamps, per-frame readiness, and encoder
backpressure. Wall-clock rendering delays cannot stretch or truncate the movie.
Unsupported WebCodecs produces an actionable error; GIF remains available.
An export whose FPS cannot sample every intermediate operation is rejected with
a minimum FPS / longer-transition instruction rather than silently skipping it.
The regular exporter composites the canvas over its visible CSS background.
API references: [WebCodecs](https://www.w3.org/TR/webcodecs/) and
[Mediabunny output](https://mediabunny.dev/guide/writing-media-files).

Verification evidence is retained under `.development-artifacts/build-animation/`;
the final headed Voltron check passed (1.3m): forward/reverse/hold pixels,
historical particle visibility, unchanged editable cursor, preview bake reuse,
132-frame/11s Animations WebM and 22-frame/11s Photo WebM. Actual downloads
were decoded and inspected. Source SHA-256 stayed unchanged; test copies were
removed. The repeatable headed browser workflow is
`frontend/e2e/animation_build_sequence.spec.js`. It uses an isolated Voltron copy,
visits forward/reverse/held states, downloads WebM, and decodes the actual file
with ffmpeg/ffprobe. Source workspace designs are not modified.

<a id="shared-presentation-playback-2026-09-30"></a>
- [Shared presentation playback (2026-09-30)](details/project_animation_all_reprs/01-shared-presentation-playback-2026-09-30.md#shared-presentation-playback-2026-09-30)

<a id="pre-bake-endpoints-called-once-before-playback-starts"></a>
- [Pre-bake endpoints (called once before playback starts)](details/project_animation_all_reprs/01-shared-presentation-playback-2026-09-30.md#pre-bake-endpoints-called-once-before-playback-starts)

<a id="per-frame-lerp-inside-_applyat"></a>
- [Per-frame lerp (inside `_applyAt`)](details/project_animation_all_reprs/01-shared-presentation-playback-2026-09-30.md#per-frame-lerp-inside-_applyat)

<a id="surface-topology-aware-lerp"></a>
- [Surface topology-aware lerp](details/project_animation_all_reprs/01-shared-presentation-playback-2026-09-30.md#surface-topology-aware-lerp)

<a id="apply_deformations_to_atoms"></a>
- [`apply_deformations_to_atoms`](details/project_animation_all_reprs/01-shared-presentation-playback-2026-09-30.md#apply_deformations_to_atoms)

## Stop/finish cleanup

November 10, 2026: captured/updated camera poses store a small JPEG thumbnail of
the rendered 3D canvas. Pose rows and the keyframe pose listbox display it on
hover/focus; legacy poses need Capture/Update to acquire an image. V, pose-list Capture
and keyframe Capture share the saved-pose snapshot/name/thumbnail helper. Keyframe Capture
creates a normal Pose N and selects its ID only, preserving other settings. Keyframe cards
collapse while keeping selection, play/pause and delete available. Trajectory scrubbers
sit below titles with bounded first/play-pause/stop/last controls underneath; collapsed
play shares that state. Title selection seeks to the endpoint. Whole-animation controls
also sit below their scrubber. Per-keyframe `Smooth playback` (default off) reuses Simulation
interpolation, bounded neighbors and stage breaks; video compilation awaits the same subframes. Annotation checkboxes select all/none/a subset of the
right-sidebar entries (now renameable/collapsible). Null selection retains legacy
visibility; explicit IDs transiently override it without changing working notes.

On `stopped` or `finished` events: `_atomDataCache = null` + re-fetch atomistic, `_surfaceDataCache = null` + re-fetch surface. Restores strand colours and correct deformed state after animation ends.

**Why:** Pre-baked states leave atom positions and surface mesh in the last lerped frame. Re-fetching from the live backend restores the correct deformed geometry including strand colours.

<a id="automatic-trajectory-preparation-2026-09-04"></a>
- [Automatic trajectory preparation (2026-09-04)](details/project_animation_all_reprs/02-automatic-trajectory-preparation-2026-09-04.md#automatic-trajectory-preparation-2026-09-04)

## December 5, 2026 — playback/export follow-up

Partial WebM/MP4 endpoints preserve 0.25/0.30-second durations at 10 FPS in real
encode/demux checks. MediaBunny 1.61.3 is pinned with a version-checked postinstall
patch adding explicit BlockDuration for variable-rate video; Vite consumes its
patched ESM directly. Whole-frame exports retain frame-rate metadata. Assembly
whole-instance configuration playback works; see project_assembly_configurations.md
for refusal boundaries. Live oxDNA cadence has no two-second ceiling; synthetic
slow-producer and real display tests pass, but native MV-59 remains open.
See `issues_fix_log.md` for the complete validation receipt.

December 5 deeper Live follow-up: capture errors retain the last valid frame
identity but now surface as snapshot-unavailable/retrying instead of healthy Live.
A successful native capture clears its prior capture error; presentation resumes
without stopping the live engine. Fake-engine, controller and real-display browser error/recovery checks pass;
this does not qualify the native MV-59 timing target.
