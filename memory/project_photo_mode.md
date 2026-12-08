---

## EM controls and rendering warning (2026-11-27)
EM panel layout/contextual visibility lives in `ui/em_analysis_panel.js`; wavelength
is shared through `em_settings.opticalSettings` and the backend solver (default520,
bundled table range187.9–1937nm). `em_render_warning.js` prompts before photo entry
or tracing enable when a visible EM overlay exists. Profiles load before entry
approval; onEnter skips reapplying the profile so Disable remains effective.
`em_export` clear registry invalidates standalone fields and disables simulation
EM controls. Cancel/X/Escape do not activate lighting. No molecular edits.
name: photo-mode
description: "Photo mode — GPU path tracing with EM emitters, unified materials, six Art Themes, studio lighting, scientific silhouettes, Advanced grading, and shared photo/compiled export. v1 remains archived."
metadata: 
  node_type: memory
  type: project
  originSessionId: caf07b9d-c547-4a4a-b679-8f8f745bc1f2
---

# Photo mode

## Large-surface raster export — December 7, 2026

Offscreen frame sessions now install the same bounded mesh draw wrapper as the
interactive renderer, avoiding oversized single draws in Firefox. Focused photo
and draw-splitting tests: 110 passed. A small real-WebGL Soft tissue surface
export is visibly nonblank, with empty/offscreen/restored screenshot controls.
The full Nvidia v9 4200×2970 export remains NOT VERIFIED IN APP: regenerating
its Detail Surface caused a global OOM, killing a ~7.6 GiB Python worker inside
VS Code’s scope. A bounded browser does not contain shared backend work. Do not
repeat this request without containing the backend calculation too. The small
visual check blocked backend API requests and ran with 1 GiB/no swap. Evidence:
`.development-artifacts/nvidia-results-export-20261207/`.

## Native preview reset ordering — December 5, 2026

Latest camera resets wait for pending native work to finish, preventing obsolete
completion from repopulating the next camera sample count. Four focused tests
and the real OptiX idle-preview check pass. The 200 ms quality target remains
unproven. See the ten-issue receipt in `issues_fix_log.md`.

## Worker startup audit — December 5, 2026

See [audit](../docs/audits/video_startup_20261205/README.md). New workers reject
occupied application ports and failed startup processes; native recovery requires
an explicit consistent frame offset and refuses multiple eligible packages.
Historical axis-rebuild fix remains present; this audit did not rerun the cloud
241-versus-7-mesh experiment. Transient view-state capture, immutable local retry
dependencies and per-frame content comparison remain open fidelity work. Frozen
old job runtimes do not automatically receive these changes.

## Inactive settings and native defaults — December 3, 2026

Appearance settings remain editable before activation and after exit. Profiles
load when the panel initializes; enabling lighting uses the current draft, avoiding
the 250ms persistence race. Tab/representation changes refresh material choices.
`photo_backend_defaults.js` probes `/render/optix/capabilities?verify=true` and
defaults new preview/export choices to OptiX only after native device initialization
succeeds. Saved/manual choices are preserved; Reset uses the detected defaults.
Detection starts only when lighting/Appearance is enabled, never at panel creation
or when opening the tab. Exit aborts the request and cancels probe startup on the
backend. Trace status is off while Appearance is inactive, even with a saved
path-tracing preference enabled; exit immediately hides its progress indicators.
The backend serializes probes with session admission, reuses active-device evidence,
caches results for five minutes and closes probe workers without rendering a scene.
Coverage: `photo_backend_defaults.test.js`, `test_optix_capabilities.py`,
`appearance_setup.spec.js` (supported and unsupported devices).

## Nanopore ion paths — December 3, 2026

Appearance keeps `LineMaterial` intact in raster rendering; mesh-material and
depth/shadow overrides cannot represent its instanced wide-line geometry. The
shared trace snapshot converts tagged ion paths into colored round-capped tubes
(`path_trace_ion_paths.js`), respecting `instanceCount`, visibility, the parent
transform and screen-space thickness. Preparation keys include the camera for
these pixel-sized paths. This is disposable render geometry, not authoring state.
Tubes have subtle emission (0.15) through a per-segment species/time-color palette,
including native export, so dense paths remain readable without incoming light.
Coverage: `path_trace_ion_paths.test.js` and `ion_paths_lighting.spec.js`.

## Backend-owned local video export — December 1, 2026

Appearance **Render locally** for MP4/WebM submits `POST /api/video-jobs/local-render`
(`source='backend'`, `VideoSpec.execution='local'`); the tab may close. The local
owner (`backend/video/local.py`, user-systemd, 8 GiB) freezes the runtime once,
snapshots referenced oxDNA/NAMD jobs + ancestors read-only (`job_snapshot.py`:
copies small files, hard-links trajectory outputs, rewrites archive paths) and runs
`worker.mjs`. `renderer='dedicated'` (GPU tracing + Native OptiX + dedicated
eligibility) runs `renderDedicatedVideo` in the headless page against the private
API; its nested dedicated job renders with the compiled worker. Otherwise the
RunPod frame-session path is used. `nested_native.py` cancels the nested renderer
and retains a prepared package so **Retry** skips preparation. GIF stays in-tab.
Worker errors persist on the job (no more generic "Graphics preparation stopped").
ISSUE-284 root cause fixed: axis visibility now survives design rebuilds (7 vs 241
meshes). Calibration keys for session jobs unchanged. Docs:
`native/dedicated_renderer/README.md`. Not yet done: in-history "Preview so far"
for backend dedicated jobs (PNGs live in the nested job); `video_progress_layout`
e2e updated to the backend contract.

**Package v2 + experimental voxel reflections (Dec 1).** Dedicated packages are
`nadoc-dedicated-video-v2`: per-buffer content-addressed assets, shuffle4+gzip,
raw SHA-256 verified on read (`package_codec.py`; `package_convert.py` for v1).
Plasmonic 4 frames: 557 → 66 MB. EM analysis → Experimental: native reflection
volume `tetra` (exact, default) or `voxel` (`em_voxelize.py` → one OpenVDB volume,
same shader transfer). A/B (`experiments/em_voxel_ab.py`): 50 → 8.4 s/frame at
256; low-pass RMSE 0.49/255, ~0 bias; MV-75 pending. Export specs carry
`em_settings` so headless workers match the browser's choice.

**Prep speed + job card (ISSUE-297).** Trajectory EM display payloads are encoded
once per frame off the API (`backend/api/em_display_cache.py`, process pool, disk
cache, warmed during the solve). Asset encoding runs in a Web Worker pool with 4
upload lanes; 8 MiB chunks. Steady 1080p prep ≈7–8 s/frame (was ≈11.5; user saw
~30). Worker progress: counter persists, boot counts as preparation, native owns
progress after packaging, monotonic bar, ETA excludes the EM solve. Active job
cards are per-stage bars only (`jobStages`/`stageBars`; `stage_plan` on the job;
worker `stage`/`stages` receipts; `ui/video_worker_progress.js`).
**Dec 2:** voxel grid is the default reflection volume (keys `reflection-volume`/
`reflection-voxel-dim`); specs carry `em_colors`; RunPod may run `renderer=
'dedicated'` (frames hard-linked into `frames/` checkpoints, single outer encode)
— validated on a pod for the NAMD DNA surface case below; compiled cloud EM is not covered by that check. EM tab sectioned, no "experimental" naming.

## Experimental local dedicated movie renderer — November 30, 2026

`native/dedicated_renderer/README.md` documents the working local CLI and source
bundle. One-time isolated read-only browser capture freezes exact Appearance
scene/camera/material/light/EM/depth inputs; `--capture-only` avoids baseline
tracing. Native replay needs no browser/HTTP: persistent OptiX, headless ModernGL
shared camera EM integration/denoise/grade, PNG checkpoints and FFmpeg MP4/WebM.
Hash-checked resume and cancellation retain completed frames. Compatible output
up to2048 per axis combines tiles; larger output retains original bounded tiles.
Field cache has two-entry/128MiB target,256MiB maximum single field. The Appearance
sidebar uses this worker for local Native OptiX MP4/WebM exports. It is not an
independent .nadoc evaluator or the RunPod exporter. Figure effects,
annotations/insets and original-field recomputation in the movie runner remain
outside this CLI's supported scope. Shared C++/WASM EM preparation remains intact.

RTX2080SUPER, animation1 frames45–47,1920×1080,16samples, denoise,520nm363348cells:
browser excluding post-capture overhead372.04/376.12/343.08s; dedicated137.87/
133.81/231.18s. Median2.70×, aggregate2.17×, warm two-frame median1.97×.
Third-frame variation lies inside native render; retained preparation1.4/2.53ms,
not a scene rebuild. Do not extrapolate a stable long-film/GPU ranking from3frames.
Full-frame visible RMSE6.97–7.52/255 after tile/sample-layout change; same-layout
320px smoke RMSE.135, exact alpha. Analytic GPU field/depth oracle passes.
Canonical package/results retained under `.development-artifacts/dedicated-render-local/`
for the requested repeat benchmarks;790836797bytes of preliminary raw captures
pruned with compact receipts. Source remains unchanged. No cloud rental.

Geometry-load readiness now includes deformation display transitions, and export
waits before snapshotting. Extra234 historical meshes were display axis cylinders;
fresh normal/native and package-only captures agree on7 meshes/lights/fields.
ISSUE-284 remains open for historical cloud reproducibility (previously duplicate278).
No molecular geometry, document authoring or main.js task changes (LOC delta0).
Validation:131 focused frontend tests across selected runs,13 backend tests
(including real GPU analytic field/depth and MP4 decode),6 read-only app-boot
checks, the full matched Plasmonic capture/native replay and final MP4 decode pass.
Portable runtime imports outside checkout; clean-environment dependency install
was not separately exercised. Ruff/scoped whitespace checks pass. Temporary
native/browser/pytest workspaces and isolated credentials verified removed; live
5173 credential preserved. Three-frame MP4 is1920×1080 H.264 yuv420p,30fps,0.1s.
PowerPoint playback remains the user's check; main.js task LOC delta0.

## Cross-frame tracing reuse — November 29, 2026

Native scene keys now exclude EM payloads. Field-only requests retain molecular
meshes and separately update the original tetrahedra/transfer values. Same-count
procedural fields update seed attributes, transforms and named material nodes;
unchanged fields skip work. Cell-count/layout changes rebuild field resources,
retaining old Blender IDs until Cycles synchronizes. Blender 3.3 uses the existing
rebuild fallback. Retained frame state follows Smooth EM removal as well as addition.
Volume signatures hash bytes rather than stringify large arrays. No authored
geometry or scientific field values are changed by these optimizations.

Native worker output negotiates a length-checked float32 binary stdout pipe,
removing the raw RGBA disk round trip. Direct Render Result pixel access is tried
first, with cleaned EXR compatibility readback when unavailable. Blender 4.5.9 on
this workstation uses EXR fallback: this change does not eliminate that EXR pass
or the browser's HTTP/GPU upload.

WebGPU export retains snapshot/BVH/material/environment preparation across camera
motion and separately refreshes lights/environment rotation. Light clones retain
source UUIDs (the tracer sorts lights by UUID); serialized light groups must update
their matrices before transfer. Content/material changes and view-dependent EM
points still invalidate preparation. Smooth EM composition shares one scene depth
target per renderer across fields, with reference-counted disposal; opacity/palette
changes do not invalidate depth, but camera/occluder changes do.

Ordinary/Appearance MP4 and WebM frame callbacks prefetch at most the next frame's
saved trajectory pages while rendering. Work is joined before teardown and uses
existing trajectory budgets; insufficient spare capacity skips speculation.
No future frame is applied to the displayed scene. Job/resolution changes stay
foreground. MD atomistic page preparation is excluded because it can change
renderer bindings. GIF and compiled-presentation callbacks do not use this path.

Real native checks compare opacity, intensity, position and palette updates with
explicitly cleared/rebuilt fields: maximum linear-float error 2.98e-8. In the small
64px/32-sample fixture, value/weight/position updates took 60–77ms worker time versus
345–356ms rebuilt; palette update 219ms versus 348ms. These are mechanism checks,
not full-Plasmonic throughput claims. Two Smooth EM fields give exactly twice the
single-field image while sharing one depth pass; moving the camera renders one
new shared depth pass. MP4/WebM browser checks verify next-frame scheduling plus
decoded output through both exporters and streamed/Blob destinations.
Final WebGPU reused-versus-rebuilt comparison has zero pixel difference; warm
camera frame 110ms in the 64px fixture (cold startup/compile 8.9s). Final focused
coverage: 134 JS tests, 24 backend tests, five rendering/video browser regressions
and six read-only app-boot checks passed across targeted runs; Ruff passes.
Browser/native scratch, test reports and isolated bridge credentials were checked
absent afterward; the user's live 5173 credential was preserved. No main.js edits
for this work. Full-design throughput/manual debt remains open.

Adaptive sampling implemented November 29: opt-in **Adaptive sampling · export**
under Appearance Advanced, enabled only for Native OptiX. Profiles persist the
choice. The sample control becomes **Max samples**; noise threshold .01,
minimum min(32, ceiling). Each tile/frame is one complete Cycles adaptive solve;
fixed-count preview chunk accumulation remains unchanged. Changing the option
clears completed export reuse; adaptive exports never reuse fixed preview pixels.
Backend rejects adaptive partial subsets and resets the policy on fixed requests.
Progress labels report the ceiling, not a claimed per-pixel sample count. Native
diagnostics expose the sampling policy and budget; actual per-pixel counts are
not collected. WebGL/WebGPU per-pixel adaptive sampling remains unimplemented.
Plasmonic_test saved Pose 1, 960×540, 256 ceiling, denoise off, RTX 2080 SUPER /
Blender 4.5.9: three paired warm trials gave median full-frame 1.3414s fixed vs
1.2259s adaptive without EM (**8.6% less time**). Smooth EM: 112.6388s fixed vs
117.1309s adaptive (**4.0% more time**, no measured benefit). Field: multipole,
520nm parallel, adaptive resolution33, smooth minimum3/glow, 76,996 samples and
363,348 native cells. Timings include transfer/composition, exclude solver/encoding.
Pairwise RGB8 RMSE .2713 without EM / .3029 with EM; foreground .6585 / .6283.
Four PNGs visually inspected. This is one stationary view, not temporal validation.
Evidence: `.development-artifacts/adaptive-plasmonic/benchmark.json` and four PNGs;
opt-in fixture `frontend/e2e/photo_adaptive_plasmonic.spec.js`, temporary
NADOC_WORKSPACE; WSL hardware browser needs GALLIUM_DRIVER=d3d12,
MESA_D3D12_DEFAULT_ADAPTER_NAME=NVIDIA, LD_LIBRARY_PATH=/usr/lib/wsl/lib.
An early setup attempt hit workspace autosave (different endpoint from Save),
rewriting the source. Exact preimage was not retained; do not claim it was restored.
Final harness disables autosave, blocks design/save*, isolates workspace, verifies
source SHA-256 unchanged and owns native-worker/temp/report cleanup. Setup hashes
and limitations are recorded in benchmark.json. No authored molecular changes.
Focused 105 JS tests, 3 backend tests, Ruff, 6 read-only boot checks and the real
native benchmark passed. The real 280px Appearance control exercise also passed
with adaptive profile restoration and a nontruncated Max samples label. Native
workers, temporary workspaces, browser reports and isolated credentials were absent
after cleanup; the live 5173 credential remains. No main.js edits for adaptive sampling.



## Export preparation and bounded WebM output — November 29, 2026

Preview and export selectors both label the native backend **Native OptiX**.
The export tooltip explains independent selection and exact-match preview reuse.
WebGL export sessions now reuse snapshots, GPU materials/environment and shader
preparation across camera-only frames, refreshing lights and view. Content keys
invalidate geometry/material/ambient/settings changes and view-dependent EM points.
Real browser coverage verifies reuse and material invalidation; this is not a
full-Plasmonic throughput benchmark. Native Cycles already uses persistent data.

Ordinary and Appearance WebM export choose a save destination before preparation
when File System Access is available, then use Mediabunny's chunked StreamTarget
with backpressure. The underlying file transaction commits only after successful
capture; cancellation/failure aborts it even if the muxer closes its wrapper.
GIF, compiled presentation output and browsers without the picker still buffer.
Shared MessageChannel task yields replace export tracing/snapshot timer yields;
WebM compositing no longer requests a CPU readback-oriented canvas. Fixed the
undefined editor frame counter and cleanup on Appearance session allocation failure.

MP4 implemented November 29: Animation and Appearance format menus offer H.264
MP4 through shared `encode_video.js`; compiled presentations retain the WebM
wrapper. MP4 uses standard non-fragmented metadata-at-end output and the same
transactional StreamTarget or Blob download fallback. No audio track is added.
Existing compositor canvases are opaque for MP4, flattening transparency to black;
odd dimensions pad right/bottom to even sizes without scaling or cropping content.
Codec capability checks report unavailable H.264 rather than switching formats.
MP4 partial-final-frame durations omit the fixed-FPS track hint so the muxer uses
its finer timescale. WebM retains existing fixed-rate rounding (up to one frame
at a partial endpoint); its SimpleBlock writer omits per-frame duration, so simply
removing the FPS hint does not correct that container. AVI remains deferred.
MP4 validation: 150 focused unit tests and two browser regressions passed. Browser
checks encode/decode both exporters through streamed and Blob paths, verify H.264,
colors, timestamps, duration and even-size padding. Ruff passes; test artifacts and
the isolated bridge credential were verified removed. No main.js edits (LOC delta 0).
PowerPoint playback confirmation belongs to the user after this stage.
Sources: https://support.microsoft.com/en-us/powerpoint/video-and-audio-file-formats-supported-in-powerpoint
and https://mediabunny.dev/guide/output-formats .
Validation: 76 distinct focused unit tests passed across the targeted runs; all
four browser regressions passed, including EM pixels, WebGPU, preview/export reuse,
camera-only preparation reuse, UI labels and timestamped streamed WebM. Test reports
and the isolated viewer bridge credential were verified removed.
Long-run disk/GPU limits and resumable frame batches remain separate work; see
manual validation debt. No molecular structures authored or modified.

## Idle multiscale camera refinement — November 29, 2026

The user's stalled Plasmonic_test preview was reproduced from its inspected
oblique multiscale camera pose: projecting/normalizing camera.up every controls
update changed the view matrix on all 600 idle updates by up to 4.44e-16. Exact
trace fingerprints continually reset the 200 ms settling timer. Multiscale
controls now retain an already-correct screen-plane up vector within 1e-12,
while still correcting changed or invalid bases. No tracing fingerprint tolerance,
molecular geometry or rendering-quality changes were introduced.

Validation: regression failed before the fix; 32 focused controls/camera/trace
preview tests pass afterward. Real Appearance/native OptiX browser regression
using the reported camera pose and a generic sphere completed on entry and after
camera movement, and issued no further render requests while idle. Browser/native
scratch and isolated bridge credentials were verified removed. The user's live
Plasmonic tab was inspected read-only; the design was not edited or exported.

## Oversized native preview tiles — November 29, 2026

Live OptiX preview previously sent the entire drawing buffer to the native API,
whose 2048-pixel per-axis request bound returned HTTP 422 on wide/HiDPI views.
`path_trace_native_tiles.js` now crops the existing projection into bounded tiles
and stitches bottom-up float pixels at the original viewport resolution. Both
perspective/orthographic projections and pre-existing view offsets are preserved.
The native engine uploads the scene once, reuses it for later tiles, accumulates
sample chunks only after every tile completes, and denoises the assembled image.
The API/worker limit remains unchanged. Full-frame display memory is still needed.

Validation: 34 focused frontend tests; real Appearance controls with native OptiX
on RTX 2080 SUPER, 2560x1440, one sample, no EM: two requests (2048x1440 and
512x1440), second scene reused, complete preview without errors. Generic graphics
fixture only; Plasmonic_test itself was not rerendered. Native scratch, bridge
credentials and browser test artifacts were verified removed. No document edits.

## Native EM sampling and chunk delivery (2026-11-26)

Native preview accumulates disjoint Cycles sample subsets (stable total/offset),
weighted in linear RGBA before the existing display-only denoiser. Completed
counts are 1, 4, 8, 16, 32, then increments of 16. Above 100,000 cells use
16 samples first, then up to 64 new samples per chunk to amortize native per-render overhead.
The previous image remains visible while a chunk runs. Reset/update discards old samples. Exports use the
same protocol but request their whole target; no camera/field authoring changes.
`optix_sampling.configure_sample_chunk` supports modern subsets and legacy offsets.
`path_trace_optix.js` owns accumulation; the native preview adapter schedules it.
Progress reports cumulative samples, diagnostics also expose chunk size/offset.

EM emission now uses an empty/emission Mix Shader branch so non-reflected paths
can bypass interpolation/palette work. Only shadow visibility is disabled.
Do NOT disable camera/diffuse/transmission visibility: Cycles needs their volume
stack if the next reflection starts inside a cell. A discarded broad-visibility
trial failed the inside-cell regression and changed dense retained-frame pixels.

192²/32-sample bare Plasmonic: fresh baseline 52.50 s cold / 51.88 s retained;
optimized 38.26 s cold / 35.28 s retained. All 363348 cells retained. Mean red
reflection gain .02498706 versus .02497234 baseline; retained max delta 2.98e-7.
Dense 1/15/16-sample chunks measured 28.03/35.18/35.61 s; fixed per-render overhead
dominates. Their accumulated red channel differs from whole 32 spp by 6.44e-6.
Five tiny chunks exceeded the unchanged 180 s regression budget; do not restore
that policy for dense fields.
Focused chunk test draws every delivered image and matches whole-frame output
to 3.73e-9. Raw MSE against a finite 512-sample gold-plane reference decreases
from 8.52e-6 at one sample to 9.57e-8 at 32; this does not establish field-free
throughput or full-DNA/publication convergence. See MV-EM-CHUNKS-20261126.


## Native smooth EM reflections (2026-11-26)

Gold reflections now receive the original adaptive volume's emission. Full
Plasmonic bare-sphere validation retains 363348 cells; reviewed reflected hotspots
are present and disappear on clear. Cold preparation ~1.54 s; 192²/32-sample
tracing ~49 s cold / ~48 s retained, so dense tracing still costs time. Mean
reflected red gain .02497234, 12898 changed pixels; retained difference <3e-7.
Use procedural instances on 3.4+, not expanded legacy objects for dense fields.
NADOC's local config now points to the checksum-verified portable runtime at
`/mnt/c/Users/Public/NADOC/renderers/blender-4.5.9-windows-x64/blender.exe`;
installed Blender 3.3 is unchanged. Existing point emitter normalization/transport
and Appearance preview/export checks also pass with 4.5.9. New regression specs:
`em_reflections.spec.js`, `em_np_reflections.spec.js`; native opt-in required.

## Direct adaptive-volume rendering (2026-11-26)

Smooth display now uses `scene/em_volume_data.js`, `em_volume_shader.js` and
`em_volume.js`, replacing contour shells in `em_field.js`. Original adaptive
vertices/tetrahedra are retained; uniform nodes get a conforming tetrahedral split.
Each hull fragment integrates its exact ray interval with eight-point Gaussian
quadrature, clipped to cutoff and scene depth. Additive emission is zero at 1×,
linear in enhancement above 1×, referenced to 100× / 10 nm; no field absorption.
Palette edits reuse cell buffers; trajectory weights scale emission.

White-polygon investigation: Plasmonic bare-sphere data contained 191
numerically coplanar retained cells with float32 barycentric errors up to
2.47e11. `prepareVolumeCells` now rejects relative determinants at double
roundoff before inversion; the shader bounds interpolated intensity to its
source range and rejects invalid intervals. No extra smoothing or changes to
scientific samples. The user subsequently confirmed the white rectangle is fixed.

Raster meshes own depth/radiance targets per renderer and release them on disposal
or export-session teardown. A content-aware cache covers camera, molecular
geometry/instancing, visibility and palette changes; endpoint weights only
composite cached radiance. This avoids reintegrating stationary fields every frame.
Trace snapshots exclude these shader hulls; the shared camera-volume compositor
runs after WebGL/WebGPU/OptiX image output and before grading in preview/export.
The optional eight normalized illumination lights now also enter tracing.
Native OptiX now receives original cell arrays via `path_trace_volumes.js` and
`optix_volumes.py` for glossy reflected emission. `optix_volume_instances.py`
supports legacy 3.3 batches; `optix_volume_nodes.py` uses compact procedural
instances on 3.4+. SVD preserves shear through rotation/scale/rotation; separate
scalar attributes avoid color-alpha unpremultiplication. Shared tetrahedron geometry and
shader interpolate four source values in object-space barycentrics.
Legacy parent-inverse matrices preserve shear; slightly expanded traversal hulls are
clipped back to original tetrahedra in the shader. Primary emission is disabled
to avoid duplicating the compositor. Retired resources survive until render
synchronization to prevent persistent Cycles cache aliasing. Palette shader
ramps retain all 256 LUT entries without generated-texture cache dependencies.
Limitations: other backends have no smooth-volume reflections; no volume
refraction/multiple scattering on any backend. Depth-writing
surfaces clip glow, transparent surfaces do not. Dark backgrounds show additive
glow more clearly. Historical contour tests/helpers remain but are not the active
display path. See docs/em_analysis.md for the transfer and review boundaries.

Validation: 86 focused frontend tests and six app checks pass, including all four
renderers, depth/crossfade/cache behavior and the full bare-sphere Plasmonic flow
(1.9 min). The initial uncached UI timeout was resolved without increasing its
timeout. Review capture showed continuous outer glow and a bright gap; source
document hash unchanged. Temporary captures/native scratch were cleaned.

## EM viewport legend and docked analysis (2026-11-26)

EM Analysis is a right-sidebar stack type (`em`), with ordinary collapse, close,
copy and detached-view behavior. Closing its column retains the standalone field
and validation callback; Clear field cancels/removes it. Simulation fields remain
owned by their own toggle/controller. `em_analysis.js` eagerly mounts its controls
into the parked source pane, so rail opens and restored sidebar layouts work.
Main.js only passes the existing rightSidebar dependency (zero LOC growth).

`ui/em_legend.js` owns an independent viewport legend, cloning the flex legend's
layout and reusing the now prefix-configurable `initFlexScale`. EM uses log-space
handle positions with intensity-unit inputs, shared colormap choices, and separate
browser preferences in `em_color_settings.js`. The legend sits at canvas right-
center and shifts beside an active flex legend; sidebar visibility does not own
it. `scene/em_colors.js` is the common transfer for cloud/slice/contour colors.
Color bounds default to .1–100× / Jet and are independent of the intensity cutoff.
Standalone and trajectory fields listen for color changes; recoloring a smooth
field preserves its tetrahedron buffers. Viewport DOM
legends are not burned into image/video exports; field colors are exported.

Validation: 77 focused tests and six EM app checks pass, including a real
Plasmonic workflow and all four renderers with Plasma. Smoke remains 26 pass /
2 skips / existing ASSEMBLY-SMOKE-FRAMING-20261126 timeout.

The original layer review recorded stepped outer glow edges. The subsequently
authorized direct-volume implementation above supersedes the shell representation.

## PHOTO-EM-SMOOTH-20261126 — Historical contour implementation (superseded above)

EM Display now offers Smooth 3D glow alongside dots/slices, persisted through
shared EM settings and usable by trajectory endpoints/crossfades. New
`scene/em_smooth.js` extracts 32 low-opacity contours. Adaptive fields use
`scene/em_tetrahedra.js` with original sample vertices and backend-derived
Delaunay connectivity; uniform grids retain all source nodes (through 49³). Default cutoff is
now 3× (saved explicit cutoffs retained). Opacity uses intensity-band differences
of tau(I)=1.6*log1p(max(0,I-1)/99)/ln(2), split across entry/exit surfaces.
This makes 1× background transparent, transmits >95% across 1–3× bands and keeps
opacity independent of contour subdivision. No per-frame peak normalization;
strong contours carry more glow weight in raster and all trace backends.
Follow-up validation: 40 focused frontend tests and four renderer app flows
passed with cutoff deliberately lowered to 1× and a visible-hotspot pixel check;
Python lint passed. Native scratch and browser outputs were cleaned. Uniform input uses
log-intensity trilinear interpolation; adaptive vertices use linear intensity
interpolation without averaging or cell-volume weights.
Source arrays and documents are immutable. Cutoff removes subthreshold regions;
dot size is disabled in smooth mode. See `docs/em_analysis.md` for approximation
limits (subpixel peaks, convex-hull boundaries and large-magnification bands).

Peak-preservation follow-up (PHOTO-EM-PEAK-20261126): bare-sphere Plasmonic
parallel solve retains 119.438668× across 76,996 source samples; adaptive glow
has 2.21M triangles (5.53 s topology + 4.26 s contour preparation locally).
19 frontend / 21 backend tests and all four adaptive renderer app checks pass.
Recalculate already-open fields after updating to obtain display connectivity.

Standard emissive meshes survive Photo material swapping and all trace snapshots.
WebGL/WebGPU/native allow 160 transparent intersections when smooth glow is
present (5 otherwise). Native retained-frame state carries this setting through
camera-only refinements; changed smooth geometry forces a full scene snapshot,
while point-only updates keep their compact transport. Smooth contour emission
is illustrative; the normalized native point-light model remains dot-specific.
Synthetic app coverage lives in `e2e/em_smooth.spec.js`; use native/WebGPU opt-in
environment flags and --workers=1. Raster, WebGL, Native OptiX and WebGPU
fixture exports passed, with actual panel mode/cutoff changes and material
preservation. Focused validation: 194 frontend tests, 4 retained-frame backend
tests and Python lint passed. Smoke: 26 pass / 2 opt-in skips, with the assembly
fixture setup timing out both in-suite and alone (ASSEMBLY-SMOKE-FRAMING-20261126).
Test parts, revision stores, captures, bridge keys and native scratch were cleaned.
Full real-field quality review remains
MV-EM-GLOW-20261126. main.js task LOC delta: 0.

## PHOTO-EM-NATIVE-20261126 — Compact emitters and normalized surface illumination

Native snapshots retain every visible EM sample as compact center/radius/palette/
power data plus a shared 20-face template. Molecular meshes/environment survive
EM-only changes. Worker distinguishes geometry, attribute-only and unchanged
clouds; uploaded browser geometry buffers are released after acknowledgement.
Primary-ray markers retain palette/brightness/opacity; user explicitly chose
normalized surface illumination while preserving dot appearance. Weights are
cell volume times max(0, log10(enhancement)), normalized to the existing raster
illustrative scale (.3 * field-radius²), with palette RGB and cloud opacity.
Native emission compensates for two-sided icosahedron area. Reflections/indirect
rays use normalized emission; opacity/occlusion/near-field distribution can still
change with marker size. WebGL/WebGPU retain legacy emission for now.

Initial sampling validation used Blender 3.3.1 / RTX 2080 SUPER: light tree unavailable.
Smooth reflection development subsequently validated 4.5.9 LTS on the same GPU,
including compact volume instances and enabled light-tree support.
Supported runtimes explicitly enable the tree; both old/new material APIs enable
emission sampling. No runtime/driver upgrade. Compact legacy-mode native image
comparison: ~1e-8 RMS difference; 1,000-emitter payload 4,221,301 → 99,873 bytes.
10,000-emitter unchanged warm geometry preparation ~1 ms in the small 96² test.
These are fixture measurements, not full-design quality/FPS claims. Native
normalization checks preserve direct marker pixels, hold mean receiver light
within 1% when doubling radius, and double EM contribution within Monte Carlo
error when doubling power. Regression: generated environment image pixels now
call image.update(), preventing stale world illumination with persistent Cycles.

ReSTIR/native analytic primitives remain future work: current cold native mesh
construction still costs ~1.5 s for 10k points in the synthetic fixture, whereas
unchanged warm tracing is ~25–32 ms at 96²/16 samples. Resolve cold construction
and benchmark full-size image quality before a renderer rewrite. See
`frontend/e2e/photo_em_native.spec.js`; run native specs with --workers=1.

Validation: 340 affected frontend tests pass (one existing skip), 30 focused
backend tests, three serial native browser flows, and repository Python lint
pass. Native browser coverage includes Appearance controls, cancellation, warm
reuse, export handoff, dense cloud/power checks and changed-field export. Owned
worker scratch, Playwright reports and isolated bridge credentials cleaned.
Main.js task LOC delta 0; full-scene visual/performance debt remains in
`MV-EM-NATIVE-SCALE`. No designs or simulations were written.


## PHOTO-TRACE-STATUS-20261126 — Compact rendering status

Per user request, Appearance no longer shows the expandable subprocess breakdown
or Rendering metrics panel. A single accessible status line directly below the
progress bar combines percentage with current phase, readiness/sample counts,
or actionable errors. The spinner and measured cold/warm progress accounting
remain. Internal diagnostics stay available to benchmark tools; the panel no
longer enables optional noise readback. The metrics-panel descriptions below
record earlier work and do not describe the current UI.

Validation: 65 focused frontend tests and the real Appearance controls/native
OptiX startup, cancellation, warm reuse and export browser flows pass. Main.js
LOC delta 0. Unrelated nanoparticle/history work remains outside the rendering
commit; existing broad-regression debt is unchanged.

## PHOTO-TRACE-PROGRESS-20261126 — Measured staged preview progress

GPU path tracing now has the shared NADOC activity spinner and a yellow progress
bar directly below the toggle. The initially added expandable breakdown was
removed by the compact-status follow-up above. Both
WebGL and OptiX use weighted completed work, not a time estimate. Unknown driver
work is explicitly indeterminate; it never advances from a timer. Warm native
renders exclude reused device/snapshot/environment/upload/decode/geometry work
and retain reuse accounting internally. The quick one-sample image and target image
are accounted separately; only final delivery and denoise/display reach 100%.

Preview snapshots yield between vertex batches, with exact output parity against
the synchronous export snapshot. Upload progress counts acknowledged encoded
bytes. Native geometry reports five substeps per mesh weighted by attribute bytes;
Cycles reports samples; readback reports completed steps and client image receipt
counts actual bytes. Legacy unmeasurable parsing/driver operations remain marked
working. Changing the sample target during a native request waits for that request
before reusing the scene; unfinished preparation is not claimed as cached.

Validation: 58 frontend and 12 backend focused tests, lint, WebGL/EM/export browser
flow, and native startup/cancel/warm/sample-change/export browser flow pass.
Read-only full Plasmonic ball-and-stick: 14,743,332 triangles, 1615×1185, eight
samples, cold completion 169.0 s; 10 partial snapshot and 20 partial native-geometry
observations, monotonic overall progress, successful warm rerender, zero browser
errors. Screenshot and compact evidence: `.development-artifacts/trace-progress-20261126/`.
Source hash unchanged; isolated worker/profile/scratch and test artifacts cleaned;
live 5173 bridge preserved. Main.js LOC delta 0. Full-suite watermark and prior
ISSUE-179 smoke debt unchanged; no final-quality FPS claim.

## PHOTO-NATIVE-UPLOAD-RETRY-20261126 — Confirmed screenshot settings; recover connection timeouts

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
  JSON. Interrupted pieces roll back; cancellation/expiry removes owned upload data. No atoms, bonds or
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


## Startup and native refinement fixes — November 26, 2026

Stationary `Plasmonic_test.nadoc` (normal full representation, 845,184 triangles)
showed no scene-fingerprint churn. Its first WebGL draw blocked the main thread
for 36.5 s compiling the tracing shader after 4.7 s geometry preparation. The
500 ms status refresh could therefore remain at the earlier waiting label.
`path_trace_compile.js` precompiles the actual camera/material variant using
Three's async compiler, restoring the live render target before awaiting. The
GPU compile still costs ~35 s in a fresh browser profile, but raster/UI polling
continues. Disposal waits for the compiler's material polling to finish.
Preview forwards native stage/sample progress to the status line.

Native previously rendered 1/2/4/8/... samples from scratch and discarded driver
caches each session. It now renders 1 then target (65 samples total for a target
of 64 instead of 127, two frame deliveries instead of seven). Opening metrics
does not add doubling checkpoints to a renderer without a raw-noise probe.
Camera-pinned
lights no longer force a geometry/environment upload; paired light/rotation
updates reuse retained meshes. Environment and molecular display changes still
invalidate that reuse. Camera changes during a native request coalesce behind
that request, hiding obsolete pixels without restarting the worker. These are
rendering-only changes, not authored structures.

Evidence: `.development-artifacts/trace-startup-20261126/`, Windows Chrome,
RTX 2080 SUPER, actual 672×914 trace buffer. WebGL 2 samples arrived at 42.1 s
before / 40.6 s after; the fix removes the long UI freeze, not the cold compiler
cost. Native 64 samples arrived at 18.3 s / 16.2 s on successive fresh sessions;
the final retained-scene 64-sample request took 789 / 763 ms, including delivery
but excluding browser compositing. A follow-up camera-pinned update on the
actual part completed 64 samples in 2.814 s including settling, the quick image
and final target, with `scene_reused:true` (initial enable 19.5 s that run).
These are diagnostic runs, not repeated
quality benchmarks or measurements at the user's exact zoom/atomistic view.
37 frontend / 11 backend tests, native cancellation/metrics/pinned-light/delayed-
frame/export browser regression, WebGL/EM/WebGPU/export regression and lint pass.
Smoke: 26 passed, two skipped, known ISSUE-179 assembly fixture timeout before
its exit assertion. Owned test artifacts removed; main.js LOC delta zero.
Workspace autosave was intercepted before opening the part; its SHA256 stayed
unchanged. No claim of 15 finished images/s or 200 ms quality follows.

## Native hardware preview and completed-image benchmark — November 26, 2026

Appearance → Advanced → **Trace preview: Native OptiX** selects the persistent
Blender/Cycles NVIDIA renderer independently of Trace export. WebGL remains the
default. Both selectors work before enabling tracing and persist in profiles.
Native preview refines after movement stops; it is not the WebGL interactive
15-view/s mode. One native request runs at a time. Changed views hide stale
results; camera-only updates retain the uploaded geometry/materials/environment.
Camera-pinned light/rotation updates now retain native geometry and environment
pixels; changed environment/materials/geometry and EM billboard views rebuild. Clearcoat materials now work with Blender 3.x and 4.x socket names.
No software fallback is silently selected. Unsupported materials report an error.

Preview/export handoff awaits worker disposal, avoiding competing native sessions.
Startup cancellation now consumes the allocated session acknowledgement before
closing it, preventing an orphaned worker when the response arrives after abort.
`path_trace_native_session.js` owns pagehide/HMR release and heartbeat cleanup.
Admission reclaims expired/dead workers; unclaimed startup replies expire after
10 seconds, claimed idle owners after 120 seconds. Active uploads/renders and
live owners in other tabs remain protected. Cancellation before consuming the
startup response is exercised with the real native worker.
Matching completed native preview pixels can use the existing export reuse path;
new dimensions/scenes acquire an export renderer. The native process currently
renders one quick sample then the requested target; it does not resume a Cycles
accumulation. Driver CUDA/OptiX caches survive worker sessions; only frame scratch
is temporary. Native progress reports upload, preparation, samples and readback.
It still writes/reloads EXR, returns float RGBA through the local API, and uploads
pixels to WebGL for shared denoising/compositing. Native dimensions retain the
existing 2048-pixel per-request axis limit; exports and oversized native previews tile. GPU rendering alone does not
remove this delivery overhead. Native diagnostics expose startup, render/write,
readback and request latency; request latency excludes browser compositing.

`scripts/benchmark_trace_budget.mjs` and `e2e/helpers/trace_budget_fixture.js`
measure zero-accumulation full frames at 1280×720, with three trials/count and
GPU completion after shared denoising and ACES/sRGB presentation. Only quality
readback/scoring is outside timing. A count qualifies for 200 ms only if all
three trials meet it. References are finite raw 256-sample images from the same
backend, not ground truth or a cross-renderer physical-equivalence test. The
independent traced-geometry visibility mask reports foreground error separately.

Initial RTX 2080 SUPER bare-reflector evidence: WebGL 2 samples median **106.5 ms**
(max 114.3), SSIM **0.5894**, foreground RGB RMSE **0.1626** on 0–1 display RGB.
Four samples miss at 216.3 ms median. Native OptiX has **no** qualifying count:
one sample takes 1249.8 ms median; 32 samples take 1908.0 ms, SSIM 0.9417,
foreground RMSE 0.0185 against its own reference. Cold ready times are 39.2 s
WebGL / 35.7 s native. Neither result establishes adequately sampled images in
200 ms, much less 15 finished images/s. Evidence lives under
`.development-artifacts/trace-budget-20261126/`. Shared desktop GPU load is not
reserved or controlled. Plasmonic_test default full representation has 845,184
traced triangles but occupies only 5.87% of the saved overview. WebGL 4 samples
qualify at median 116.4 / max 117.6 ms, whole-image SSIM 0.9800 but foreground
RMSE 0.1338. Native qualifies at no tested count (one sample 752.3 ms median;
32 samples 841.9 ms, foreground RMSE 0.0576). This is not an atomistic close-up.
The first full-document benchmark unexpectedly triggered frontend workspace
autosave despite session-cache isolation. Current molecular content and feature
log exactly match the November 24 immutable main revision; embedded snapshot
also decodes identically. The harness now intercepts workspace save requests,
and the repeated read-only app inspection blocked one save and preserved the
file SHA256. No molecular edit was authored or published. Full-model results and validation are recorded alongside
that evidence; silhouettes remain a separate deferred review.

## Corrected performance goal — November 25, 2026

The user clarified that **15 FPS means 15 finished, adequately sampled images
per second**, not 15 new low-sample camera views. The existing ~15 traced-FPS
benchmarks measure roughly one new sample per moving view and **do not meet
that goal**. Keep completed-image latency/quality distinct from display FPS,
sample throughput and interactive view updates in future reporting. The user
deferred further silhouette tuning to a separate session. The current 200 ms quality benchmark is described above; empty-space sampling
optimization remains future work.

## Spatial denoising — November 25, 2026

Advanced → **Denoise path tracing** defaults on for live preview and WebGL,
WebGPU and OptiX image/video exports. Raw comparison is immediate and does not
reset accumulated samples or rebuild the BVH. Both denoise and interactive
settings restore through Appearance profiles. Diagnostic noise probes and raw
preview reuse remain unfiltered; export applies the filter exactly once before
Figure/Output/grading and before annotations/insets. Export cache keys include
the chosen denoise state, and progress explicitly names denoising.

`trace_denoise.js` owns two GPU edge-stopping à-trous passes (5×5 kernel,
strides 1 and 2). Color, log-luminance and alpha discontinuities limit smoothing.
Both passes now use the **original raw image** as their edge guide, preventing
the second pass from treating already-blurred contours as smooth regions.
The final pass restores coherent narrow detail using tangential support and
normal contrast in the raw 3×3 neighbourhood, including rasterized curved joins.
Isolated speckles lack that support and remain filtered. This bounded blend
does not sharpen beyond the raw/filtered values or add a render target; six-pixel
export halos still cover the complete filter footprint. Explicit FigurePass
silhouettes already run after denoising in both preview and export.
Weights use compressed color/log brightness, but averaged RGB stays linear HDR;
alpha is copied exactly. The log-brightness guard is essential: compressed color
alone visibly softened bright reflections and increased HDR reference error.
The filter never feeds back into ray accumulation. This is a spatial beauty
filter, **not** geometry-guided reconstruction, temporal reuse, OIDN or NVIDIA's
native AI denoiser. Low-sample highlights can remain grainy and fine reflection
features can soften. Raw comparison remains the scientific review reference.

Filtered targets are retained/cached until the raw sample revision changes;
resizing or scene/camera reset invalidates them. Three float RGBA targets cost
about 42 MiB at 1280×720. Errors/context loss report a tracing fallback instead
of breaking the render loop. Exports use a six-pixel real-neighbour halo around
each core tile (clipped at the full image edge), then crop after filtering. This
avoids artificial tile-edge clamping without adding tiles to a normal 1024²
export. The same compositor filters all export backends, including reused raw
preview samples; native OptiX's internal denoiser remains disabled.

Initial filter benchmark, native RTX 2080 SUPER, two bare reflectors, 1280×720: at 32 samples versus a
finite 128-sample reference, linear HDR RMSE **0.3221 → 0.3071** (4.66% lower),
SSIM **0.7742 → 0.8033**. Motion remains **15.0 traced FPS**, final adaptive
trace size **1259×708**. Shared GPU load changed between runs (even sampler-only
timings varied), so these runs do not isolate the filter's incremental cost.
This is not full-Plasmonic performance or a ground-truth radiance comparison.
The constant glossy-plane fixture reduces 16-sample RMSE versus 128 samples by
62.3%; a synthetic noisy-color fixture reduces it by 82%. One-pixel color detail
and alpha are preserved in that fixture, tiled/full-image filtering agrees
exactly, and a 30:3 HDR radiance edge has less than 3e-8 absolute error.
Evidence: `.development-artifacts/trace-denoise-20261125/summary.json`.

**Contour-preservation follow-up:** the original weak one-pixel contour repro
retained only 20.5% contrast. Raw guides plus local coherent-detail restoration
retain 99.2% in the expanded dark/bright, one/two-pixel and curved-contour fixture;
an isolated dark speckle retains only 4.9%. Alpha and tiled/full-image pixels
still agree exactly. Noise reduction is deliberately less aggressive: glossy
plane RMSE ratio is 0.407 (59.3% reduction), synthetic color-noise ratio 0.432.
Native 32-sample reflector RMSE is 0.3100 versus raw 0.3221 (previous filter
0.3071), while SSIM improves to 0.8149 (previous filter 0.8033, raw 0.7742).
The follow-up reaches 15.12 traced FPS at full 1280×720 on the RTX 2080 SUPER;
shared-load differences prevent attributing throughput changes to this filter.
Reviewed raw/filtered captures: broad grain decreases, residual speckles and
bright-highlight grain remain. This does not validate the full Plasmonic scene.
Evidence: `.development-artifacts/trace-denoise-20261125/contour-summary.json`.

The method follows the spatial edge-stopping idea in
[Dammertz et al., HPG 2010](https://diglib.eg.org/server/api/core/bitstreams/577ad3dc-c7f5-467b-8dce-30e7b5a1f645/content),
but does not implement that paper's geometry guides or claim its quality.

## Sampling throughput — November 25, 2026

`path_trace_schedule.js` now uses GPU fences for readiness independently of
asynchronous timestamp availability. Up to four ended queries collect timing in
parallel with later batches; delayed results never stall completed GPU work.
There is still only one fenced batch in flight, with a 12 ms target and at most
16 tile steps. Unsupported/disjoint timers fall back to two tiles. Query/fence
cleanup covers errors and disposal. The budget is a target, not a hard per-draw
execution bound; workload changes can make individual batches exceed it.

The worker now explicitly uses SAH (surface-area heuristic) splitting with four
triangles per leaf. This costs more preparation for dense scenes but reduces
repeated ray traversal; retained BVHs and refits amortize preparation. A finer
one-triangle tree was measured and rejected as the default because it offered
little extra throughput while adding build cost and tree storage. No geometry,
resolution, sampler, sample count, bounce depth or denoising setting is reduced.
Rendering metrics show the batch budget and tree strategy. A completion noticed
between the first frame poll and a camera reset is credited exactly once.

Native RTX 2080 SUPER / Windows Chrome / 1280×720, same bare-reflector scene:
warm 32-sample preview **4.437 → 2.112 s** (2.10× throughput); shared offline
sampling loop **1.737 → 1.355 s** (1.28×). Progressive 1→128 samples **16.543 →
8.572 s**, excluding initial preparation/compilation. Motion remains about 15
traced FPS at native resolution. RMSE/NRMSE/PSNR/SSIM agree to floating-point
roundoff; no nonfinite pixels. The 3.03-million-triangle scene now takes 3.788 s
for warm 32-sample preview and 2.366 s offline. Its preparation is 12.4 s versus
4.5 s with the old CENTER/four-triangle tree; full Plasmonic remains MV-EM-TRACE.
These are native workstation benchmarks, not guarantees for arbitrary scenes or
end-to-end PNG/video export speed.

The benchmark now separates warm preview and offline sample throughput from
shader compilation, probe readback and PNG encoding. `NADOC_BENCH_BVH` can supply
JSON MeshBVH options for controlled tree comparisons (forward through WSLENV
when launching Windows Node from WSL). Evidence: `.development-artifacts/trace-throughput-20261125/`.

## Measured interactive tracing — November 25, 2026

Appearance → Art & materials → Rendering metrics distinguishes display FPS from
GPU-fence-completed traced frames. It reports p95 frame/CPU latency, GPU batch
(not whole-frame) time, preparation time, first sample, samples/s, primary camera
paths/s, actual trace dimensions, triangle count and accumulation resets. Opening
metrics enables a 32×32 exact-pixel probe at doubling sample counts. The difference
between equal independent sample halves estimates normalized RGB standard error;
this is neither a bias detector nor a reference-image accuracy measure. Readback
cost is shown, and motion does not perform noise probes.

Advanced → Interactive tracing targets 15 fresh views/s during camera movement.
For unchanged geometry/materials, preview retains the BVH, geometry, materials and
environment; only camera, physical lights and environment rotation refresh. GPU
completion latency adapts motion resolution (initial 65%, bounded 25–100%). Still
views return to native drawing-buffer resolution after 200 ms. Geometry changes
and camera-dependent EM point radii retain the raster/rebuild path. Partial/moving
frames cannot satisfy completed-preview export reuse. No temporal reprojection,
denoising, geometry simplification or bounce reduction is implemented here.

Opaque renders avoid the old tracer's separate alpha blend targets. Transparent
output selects the actual latest ping-pong target (the dependency's fixed getter
lags on even samples). Repeated readiness polls now retain measured GPU batch
size; only devices without timer queries use the conservative fallback. The GPU
fence and bounded scheduling remain active for sharing with other workloads.

`scripts/benchmark_trace.mjs URL WIDTH HEIGHT [INSTANCES] [SAMPLES]` runs the real
preview in its own Chrome context. Native Windows Node uses the workstation's
ANGLE/D3D adapter; software-renderer results are rejected. The primary fixture
uses two bare reflective spheres, studio illumination and a rough colored plane,
no EM or authored molecular structure. Optional generic sphere instances stress
BVH traversal. Reference RMSE/NRMSE, fixed-peak linear-HDR PSNR and 8×8-window
luminance SSIM are recorded against a finite-sample reference, not ground truth.

RTX 2080 SUPER / Windows Chrome / 1280×720: old moving preview displayed at 60 FPS
but completed zero traced views. New preview completes 15.0 traced views/s at
native 1280×720 during motion, retains one scene build, and refines on stopping.
An initial conservative run used 832×468; the final controller recovers full
resolution when measured completion latency leaves room within the 15 Hz budget.
Stationary refinement from 1→128 samples took 19.9 s before and 16.5 s after,
excluding cold shader startup. The new 128-sample sparse noise estimate was 10.6%
on this glossy HDR scene. These are individual workload-dependent measurements;
full Plasmonic atomistic/trajectory performance remains separate validation.
The optional 18,000-sphere stress scene (3,029,954 triangles, still no EM) also
sustained 15.0 traced FPS, ending at 957×539 and restoring native resolution on
stopping; scene preparation took 5.7 s. Both tests submit one fresh sample/view;
this does not establish 15 FPS for converged multi-sample exports.
Raw JSON is in `.development-artifacts/trace-fps-20261125/` (baseline/native-motion).
No live user browser, design or oxDNA job was changed by the benchmark.

## Persistent live-preview speckles — November 25, 2026

WebGL tracing now explicitly selects the library's PCG random sampler (`RANDOM_TYPE=0`).
The bundled 0.0.20 stratified sampler allocates a depth-by-dimension texture but
indexes dimension-by-depth. Our five ordinary/five transmissive bounces produce
width 15; the diffuse/specular selection calls `rand(15)`, outside that width.
Its result therefore stays at the per-pixel blue-noise offset across samples,
leaving biased speckles despite a completed sample counter. PCG seeds from both
pixel and sample index, avoiding that texture lookup and the dependency's noted
Sobol/macOS compiler issue. This affects live preview and WebGL exports, not the
independent WebGPU or OptiX integrators. No denoising, geometry filtering or higher
sample/bounce budget is introduced. `photo_trace_convergence.spec.js` measures
spatial noise on a uniformly illuminated glossy plane through the real preview.

## Geometry loading and live tracing — November 25, 2026

Live tracing now waits on `geometry_loads.js`, not just a stable scene fingerprint
for 200 ms. Representation changes retain ownership through native mesh loading,
simulation-coordinate waits and the final refresh. Native atom/surface rebuilds,
selected-region atoms, volume layers and both assembly renderers also track their
actual asynchronous work. Superseded owners cannot clear newer waits; removal,
failure and cancellation release ownership. Shared assembly rebuild promises keep
their coalesced identity.

While loading, preview cancels obsolete tracing work, releases its GPU resources,
uses raster rendering and reports “Waiting for geometry to finish loading…”. A
load revision rejects late tracer results even if loading finishes between frames.
The enabled toggle persists. After completion, Appearance synchronizes materials,
lighting bounds and the final fingerprint before rebuilding/accumulating; this
avoids the periodic material refresh interrupting a newly restarted trace.
No molecular coordinates, representation caches or saved documents are changed.

## WebGPU export tile orientation — November 25, 2026

The float-readback pass now uses the tracer's bottom-origin UV convention.
`RenderToScreenNodeMaterial` expects bottom-origin UVs and flips top-down storage
rows itself; Three's `QuadMesh` supplies top-origin UVs. Combining them inverted
each tile before stitching, wrapping center content to the outer image edges.
An owned clone of the native WebGPU quad's UVs is normalized; shared geometry
and the editor's separate Three.js dependency are untouched.
The WebGPU → WebGL `DataTexture.flipY` conversion remains necessary and unchanged.
`photo_webgpu_tiles.spec.js` checks spatial marker positions and seam continuity
through Appearance's PNG API at one tile and 2560×1271 (six tiles, padded rows
and clipped edge tiles). No molecular structures or EM calculations change.

## Tracing output reuse and progress — November 25, 2026

Advanced samples/backend stay editable with tracing disabled. Preview export
leases pause accumulation; a completed exact-size/camera/scene WebGL view can
supply linear float pixels to the export compositor. Other cases release unused
preview GPU resources before creating the export tracer. Partial previews and
cross-backend/resolution reuse are deliberately rejected.

`path_trace_output.js` keys a one-image cache of the last completed export before
annotations/insets; these overlays are freshly composited on reuse. Content
keys include visible buffers/materials, transforms, lights/targets, camera,
settings, texture transforms, impostor radii/compiler identity, native dimensions,
and EM point screen scale. No molecular authoring
or EM recalculation is introduced. The cache is cleared on tracing stop.

`photo_image_export.js` owns the token-scoped cancellable image popup. Sessions
report EM/inset preparation, BVH progress, actual tile samples, composition and
encoding. Unknown totals remain indeterminate; video capture consumes subframe
trace progress. OptiX status uses an operation ID to avoid stale prior-frame
counts, parser-measured Cycles samples, one polling request at a time, and cleanup
on completion/cancel. Validation results are recorded in the fix log.

## Hardware/runtime scene capacity — November 25, 2026

The user reproduced the previously unlocalized export failure: snapshot's fixed
three-million-triangle check rejected OptiX and atomistic preview before GPU
allocation. That policy cutoff and the native worker's duplicate are removed.
WebGL checks packed textures and actual BVH dimensions against the device limit;
WebGPU requests adapter capacities instead of smaller default buffer limits,
checks actual packed storage, and reports validation/OOM/device-loss errors.
No free-VRAM value is guessed. 32-bit indexing and backend API limits remain.

Native upload no longer has the fixed 128 MiB ceiling. It queries current OS RAM,
cgroup ancestor headroom and scratch space, streams into owned scratch, and sends
small frame headers to avoid parsing/re-encoding geometry in the API process.
Older clients remain accepted through the JSON fallback. Concurrent frames are
rejected; partial-upload disconnect closes the worker and removes scratch.
Tile/sample limits remain controls on individual requests, not scene-size limits.

Validation: 24 frontend + nine backend tests; WebGL/WebGPU success flow; native
RTX 2080 SUPER exported two EM states with 18,000 sphere instances (3,024,328
triangles including surface/emitters), each upload 183,912,051 bytes (175.4 MiB).
64²/four samples: first 63.579 s, retained frame 27.566 s including scene transfer.
No full Plasmonic/maximum-capacity benchmark claim. Production build/lint pass;
owned native/build/browser output removed. Main.js task delta zero.
Isolated smoke: 28 passed; existing assembly setup timeout at scene_harness.js:434.
Owned smoke root removed. See PHOTO-TRACE-CAPACITY and MV-EM-TRACE for remaining
full-scene review.


## Native-resolution preview and export diagnostics — November 25, 2026

Preview now uses full drawing-buffer pixels, including DPR. The old 1024-pixel
cap blurred enlarged fine detail regardless of the sample target. Tiles remain
approximately 256 pixels per edge; higher pixel counts cost more tracing work.
A hardware target-size failure keeps raster output and reports the limit.
Export errors identify backend and pipeline step, retain the original cause,
and distinguish missing renderer modules, EM preparation and native transport.
OptiX uploads use current server RAM/scratch capacity instead of the former
128 MiB ceiling (see hardware-capacity update above); there is no silent fallback.
The user's original “Failed to fetch” was not reproduced: WebGL/WebGPU/OptiX
passed generic 512-instance + EM checks, not a full Plasmonic export at 512 samples.
Do not infer a queue fault or claim that original root cause was established.
31 focused tests, native-resolution browser check, all three backend exports and
four Appearance failure-message flows pass; lint passes. Main.js task delta zero.
Final isolated smoke: 28 passed; existing assembly setup timeout at
scene_harness.js:434. Owned browser/native/smoke output verified removed.
See PHOTO-TRACE-RESOLUTION / PHOTO-TRACE-FETCH and MV-EM-TRACE.


## Advanced trace controls — November 25, 2026

Trace sample drafts survive the panel's 500 ms status refresh. Input only commits
on blur/Enter; button and keyboard arrows change the draft to the next/previous
power of two within 1–512. Typed non-power-of-two integers remain valid. Empty
input restores the previous value. Advanced has hover explanations instead of
paragraphs and 96 px label columns; short backend names fit the 280 px sidebar.
The export tooltip explicitly distinguishes WebGL live preview from experimental
WebGPU/OptiX exports. No rendering/backend behavior changed in this UI fix.
Validation: 59 focused UI tests, real 280 px Appearance-panel flow and lint pass.
Smoke: 28 passed; existing assembly setup timeout at scene_harness.js:434.
Owned reports/smoke scratch removed. Main.js task delta zero.

## Experimental export backends — November 25, 2026

Advanced persists `pathTraceExportBackend`: WebGL (default), WebGPU, OptiX.
Preview remains WebGL. WebGPU's isolated pinned Three 0.187/tracer 0.0.28 tree
installs via frontend postinstall; do not mix its objects with editor Three 0.172.
JSON scene transfer + linear float readback preserve the shared compositor.
It still rebuilds BVHs for each frame. OptiX uses a persistent optional
Blender/Cycles worker and reused meshes; one export, two CPU support threads,
owned scratch and exact-process cancellation/idle/shutdown cleanup. All EM points
survive both bridges. Native export rejects textures/layered materials instead
of silently approximating them. Experimental lighting is not parity-certified.
This workstation uses its existing Windows Blender 3.3 on RTX 2080 SUPER because
Linux/WSL OptiX was unavailable; local runtime config is outside the repository.
See `docs/em_analysis.md` for setup/limits and MV-EM-TRACE for full Run1 work.
Validation: 132 frontend + five backend tests, four browser workflows, lint/build
pass. Smoke 28 passed, existing assembly setup timeout at scene_harness.js:434.
All owned test/build/native scratch cleaned. Main.js task delta zero.
Compact timing evidence: `.development-artifacts/em-render-backends-20261125/summary.json`.

## GPU path tracing — November 25, 2026

Art & materials has a persisted GPU path-tracing toggle; Advanced sets 1–512
samples, default 64. Art Themes preserve this independent renderer choice.
The installed `three-gpu-pathtracer` 0.0.20 is integrated through separate
`path_trace_*` modules, not the archived v1 controller. Snapshot projection bakes
visible ordinary/shared instances and recognized sphere impostors, preserving
world poses, colors and alpha. All visible EM points become colored emissive
20-face spheres, including crossfade clouds; raster EM lights are excluded.
No molecular authoring/state changes. Emission is illustrative, not radiometric.

Stationary preview accumulates at drawing-buffer resolution, including DPR,
with at least 4×4 tiles and approximately 256 pixels maximum per tile edge.
The former 1024-pixel cap was removed because it blurred enlarged previews;
sample count reduces noise, not that resolution loss. GPU fences
and timer queries bound/adapt batches toward 4 ms (two-tile fallback). Changes
invalidate old results and temporarily use raster preview. Stable connectivity
reuses the BVH, refitting positions and periodically rebuilding after 32 refits;
changed topology rebuilds. Pending obsolete builds are aborted. Renderer, atlas
and unchanged environment resources persist across export frames.
Exports use isolated camera/context/tiled accumulation and explicitly await EM
readiness. The shared photo/video canvas API now accepts an asynchronous frame.
PNG, GIF/WebM and compiled presentations respect the toggle and sample target.
Shadow-catching floor/guides are omitted; unsupported shaders/clipping or the
actual backend texture/buffer/index limits produce visible fallback/error, never
point thinning. The former three-million-triangle cutoff has been removed.
Toggle-off/deactivation abort preview work and dispose its resources; exports
observe cancellation between tiles and dispose their isolated renderer. Vite prebundles the
lazy dependency to prevent an editor reload on first activation.
See `docs/em_analysis.md` for user behavior and limitations. Large Run1 hardware
quality/performance remains MV-EM-TRACE; automated browser checks use software GL.
Validation: 200 focused checks, three browser workflows, lint and production
build pass. Browser checks exercise traced EM preview, changed-field PNG and
asynchronous video-frame capture, toggle-off, and existing raster exports.
Browser artifacts cleaned. Main.js task delta: zero.
Isolated smoke: 28 passed, one existing assembly-fixture timeout at
`scene_harness.js:434`; owned workspace/cache/report root cleaned.

## EM exports — November 25, 2026

Appearance PNG and frame-session capture now await scene-owned EM preparation.
Video's offline render clock explicitly settles saved/smooth fields before drawing;
unready or mismatched EM fails visibly. EM point sizes scale with full export
height (including DPR) across tiles and restore in finally. Eight optional,
non-shadowing illustrative lights per field survive photo activation. Glow alone
is the default and adds no active lights. Historical no-point-light statements
below predate this feature. Scientific values and molecular materials/topology
are unchanged. Validation: 170 focused tests, optical pixel/decoded-GIF export
and the Plasmonic Appearance PNG workflow pass. GIF refreshes visible EM palettes
per frame. Smoke: 26 passed, two skipped, existing assembly-fixture timeout at
scene_harness.js:434. Artifacts cleaned. Main.js task delta: zero.

## November 16, 2026 — unified art controls and export finishing

The first appearance card now has one representation-aware Material selector and
six complete Art Themes: Bright studio, Electric, Polished metal, Soft studio,
Scientific light and Scientific dark. Common finishes map across all four material
families; glass/wax/gummy/skin are enabled only for surface-only views. Dedicated
materials/impostors retain their rendering contracts and the panel reports exclusions.
Legacy per-representation profiles remain readable as Custom/mixed.

Advanced is initially collapsed and contains exposure, contrast and saturation.
The shared grade is used in preview and tiled still/video export; alpha and
annotation colors are preserved. Themes reset appearance while preserving molecular
colors and output dimensions. Manual edits show Custom; profiles persist the settings.
Modules: `photo_renderer/art_themes.js`, `color_grade.js`, `material_availability.js`,
`ui/photo_art_controls.js`. The studio environment and PBR material choices are live;
the old statements below about their removal describe the July rebuild only.

Compiled presentations now use the active photo frame session (including text and
endpoints), with cleanup on success/failure. Shared WebM encoding scales bitrate
with resolution and frame rate (8–120 Mbps), rather than using 8 Mbps at every size.
No topology or molecular positions are changed by these controls.

## Topic navigation and current boundaries

Reorganized October 17, 2026. Read the retained contracts here, then only the
matching detail below. Dated results and old handoffs are not new verification
or authorization; current user instructions and `CLAUDE.md` take precedence.

> **REPLACED 2026-07-29.** What shipped as "Exp. Photomode" IS photo mode now.
> The old one (`photo_renderer.js` + `photo_mode.js` + `photo_panel.js` +
> `photo_figure_panel.js` + floor/post_processing/style_presets/inscatter) moved
> **verbatim** to `frontend/archive/photo_mode_v1/` — read its README before
> reviving anything. There is ONE photo tab. The v1 history — HDRI, bloom, path
> tracer, floor, mist, style presets, profiles, the export-rep upgrade — moved to
> [project_photo_mode_archive.md](project_photo_mode_archive.md); mine it only for
> a specific past decision.

**2026-09-11 — sidebar stack revision:** Rail clicks append full-height,
independently resizable columns, including shared-state copies. Source controllers
and DOM listeners are shared; other views mirror changed nodes/properties and
retain their own scrolling. Appearance uses an explicit `photo-lighting-enabled`
switch, never panel visibility. Closing a copy or hiding all controls preserves
lighting and playback. Columns have close buttons and subtle type-colored headers;
capacity reserves the right sidebar and 320px of workspace. Layout v3 migrates old
preferences. See `docs/expandable_panels_implementation_plan.md` for the pending
user checkpoint. Detached controls are assessed only in
`docs/detached_controls_feasibility.md`.

Photo mode lives at [frontend/src/scene/photo_mode.js](../frontend/src/scene/photo_mode.js),
UI in [frontend/src/ui/photo_panel.js](../frontend/src/ui/photo_panel.js)
(`data-tab="photo"`, HTML under `#tab-content-photo`), with the shared sub-modules
that SURVIVED v1 under `photo_renderer/`: `figure_pass`, `figure_camera`,
`material_presets`, `lighting_presets`, `shadow_bounds`, `mesh_repr`.
`main.js` carries only an import + factory init + the `TABS` entry (LOC 8074 → 8059
on the merge — the archive removed more wiring than the rename added).

**Why:** publication-grade rendering for figures and animations. Activate/deactivate must restore the live scene exactly (lights, materials, scene.environment, scene.background, **renderer tone mapping**) — the live editor still has to work after exit. **How to apply:** never mutate scene state from photo-mode code outside the saved-state pattern (`_savedMaterials`, `_savedSceneEnv`, `_savedSceneBackground`, `_savedLightState`, `_savedToneMapping`/`_savedExposure`). Adding a new visual feature means adding a save slot and a restore step in `deactivate()`.

## Inherited from v1 — tone mapping is load-bearing, don't drop it

v2 was written from the ground up, but one v1 fix was re-derived into it and must
stay: [photo_mode.js:513](../frontend/src/scene/photo_mode.js#L513) sets
`THREE.ACESFilmicToneMapping` in `activate()` (exposure defaults to `1.0`, adjustable in Advanced), restores both at [:621](../frontend/src/scene/photo_mode.js#L621), and the
offscreen export renderer sets the same at
[:772](../frontend/src/scene/photo_mode.js#L772). **Why it is not cosmetic:** with
`NoToneMapping` (the Three.js default), HDR values hard-clip at 1.0 — that clipping
is what produced v1's screen-filling **yellow/purple wash** (2026-06-18 audit).
Pinned by `photo_mode.test.js` (ACES on activate, `NoToneMapping` on deactivate).
Export parity depends on the offscreen renderer matching the preview.

Most of v1's lighting stack remains archived. Studio IBL has since returned via
RoomEnvironment; the current renderer still has no bloom, no
Sun/preset-rig duality, no fluorophore point-lights, and no *visible* ground plane
(there is now a shadow CATCHER — see below — which is a different thing). So v1's other four
remediations (Sun-sole, PMREM re-bake isolation, Reflector state isolation, the
emissive clamp) have **no live subject matter**; they are recorded in
[project_photo_mode_archive.md](project_photo_mode_archive.md) for anyone reviving
`frontend/archive/photo_mode_v1/`.

**One live orphan.** `FLUORO_EMISSIVE_MAX = 25` +`makeFluorophoreEmissive()` in the
surviving [material_presets.js:163](../frontend/src/scene/photo_renderer/material_presets.js#L163)
have **no caller in `src/`** (only the archived v1 renderer) and no test. Its
comment block is the only in-code record of the pre-tone-map bloom mechanism, and
it points at `photo_renderer.js`, which no longer exists live. Don't delete it
without moving that explanation; don't trust its file pointer.

<a id="camera-pinned-key-shadow--2026-07-28"></a>
- [Camera-pinned key shadow — 2026-07-28](details/project_photo_mode/01-camera-pinned-key-shadow--2026-07-28.md#camera-pinned-key-shadow--2026-07-28)

<a id="video-export--an-animation-rendered-through-photo-mode-2026-08-02"></a>
- [Video export — an animation rendered through photo mode, 2026-08-02](details/project_photo_mode/01-camera-pinned-key-shadow--2026-07-28.md#video-export--an-animation-rendered-through-photo-mode-2026-08-02)

- [Video export — an animation rendered through photo mode, 2026-08-02 — continued detail](details/project_photo_mode/01-camera-pinned-key-shadow--2026-07-28.md)

<a id="shadow-catching-floor--2026-08-01"></a>
- [Shadow-catching floor — 2026-08-01](details/project_photo_mode/02-shadow-catching-floor--2026-08-01.md#shadow-catching-floor--2026-08-01)

- [Shadow-catching floor — 2026-08-01 — continued detail](details/project_photo_mode/02-shadow-catching-floor--2026-08-01.md)

- [Shadow-catching floor — 2026-08-01 — continued detail](details/project_photo_mode/03-shadow-catching-floor--2026-08-01.md)

<a id="simulation-displays-survive-the-photo-tab--2026-07-14"></a>
- [Simulation displays survive the Photo tab — 2026-07-14](details/project_photo_mode/03-shadow-catching-floor--2026-08-01.md#simulation-displays-survive-the-photo-tab--2026-07-14)

<a id="publication--figure-mode--2026-07-14"></a>
- [Publication / figure mode — 2026-07-14](details/project_photo_mode/04-publication--figure-mode--2026-07-14.md#publication--figure-mode--2026-07-14)

<a id="decisions-that-cost-time--dont-re-litigate"></a>
- [Decisions that cost time — don't re-litigate](details/project_photo_mode/04-publication--figure-mode--2026-07-14.md#decisions-that-cost-time--dont-re-litigate)

### Known caveats

- **Zoomed far out, the outline swallows small features — Roberts mode only.** The contour is
  a pixel-space effect; when a bead is 2–3 px across, the crease term fires over the whole
  sphere and the strand renders as black line-art with no fill. At normal framing and at export
  resolution it is correct. The Thickness / Creases sliders are the mitigation. **The exp tab's
  ChimeraX mode is immune** — it reads no normals, so there is no crease term to fire; this was
  the specific reason for porting it.
- The v1 path tracer remains archived; the current live tracer uses separate `path_trace_*` modules.
- GTAO + the figure pre-pass add two full-scene renders per frame; on software GL (headless)
  frames get slow enough that Playwright's element-screenshot stability wait times out — use
  `page.screenshot` there, not `locator.screenshot`.

Verified in-app on the isolated smoke stack (never the user's :8000 — see
[[feedback_no_live_server_mutation_for_verify]]): Publication applies through to every
control, each control toggles independently, the pass disables when both effects are off,
`renderToBlob` produces a real PNG with the outline, exit restores the lens, zero console
errors (i.e. no shader-compile failures). Screenshots confirmed the flat/outlined look.

<a id="exit-on-file-closeopennew-in-session--2026-05-29"></a>
- [Exit on file close/open/new (in-session) — 2026-05-29](details/project_photo_mode/05-exit-on-file-closeopennew-in-session--2026-05-29.md#exit-on-file-closeopennew-in-session--2026-05-29)

<a id="no-design--no-open-sidebar-close-session--2026-08-02"></a>
- [No design ⇒ no open sidebar (Close Session) — 2026-08-02](details/project_photo_mode/05-exit-on-file-closeopennew-in-session--2026-05-29.md#no-design--no-open-sidebar-close-session--2026-08-02)

<a id="exit-on-sidebar-tab-switch--feature-log-default-on-load--2026-06-20"></a>
- [Exit on sidebar-tab switch + feature-log default on load — 2026-06-20](details/project_photo_mode/05-exit-on-file-closeopennew-in-session--2026-05-29.md#exit-on-sidebar-tab-switch--feature-log-default-on-load--2026-06-20)

## RunPod video pilot (2026-11-29 local / November 30 UTC)

`experiments/runpod_video/` and opt-in `frontend/e2e/photo_runpod_video.spec.js`
run a read-only three-frame Plasmonic_test.nadoc / animation 1 comparison.
User selected1920 × 1080. Captured Appearance:16 samples, denoise on, adaptive off,
35-degree lens. Explicit520 nm multipole/parallel Smooth EM uses resolution 33,
minimum 3/glow/opacity 1. Native OptiX is deliberately used on both sides.
Frames45–47 at30 fps are moving, not hold frames. Source hash checks, disabled saves
and isolated temporary workspaces protect the legacy part. Main.js delta0.

Local RTX 2080 SUPER export728.893s, separate EMsolve14.774s, warmmean246.161s.
Hybrid RTX 4090 export326.888s (2.230x), warmmean109.016s (2.258x). GPU reached100%,
about4.7GB VRAM. Matched images RGB RMS0.89–0.94/255 with sparse larger differences;
alpha identical. WebM packet and browser decode checks passed (three distinct 1080p
frames,0.1s). Export timing includes evidence PNG capture. Only two warm frames;
not a long-video throughput guarantee.

User authorized staged work through a4080-class benchmark.4080 variants were not
available;4090 cost$0.89/h before disk. Controller bounds one rental to90 minutes,
$3 cumulative ledger including disk allowance; independent exact-pod watchdog,
SSH-only private HTTP service and provider-confirmed teardown. No automatic rental
retries. Provider/private SSH credentials remain local. Full app packaging includes
shared shader, eager PEG imports and optional MiePy 1.1.0; these were missing in
initial startup attempts and are now included. Hardware cloud Chromium Vulkan
probe passed. Full remote benchmark status/results are in experiment README.

Evidence under `.development-artifacts/runpod-video-*`; controllers and remote
packaging are experimental developer tools. The production submission/progress UI and durable job lifecycle are implemented
below; prebuilt images remain work.
Remote MP4 was not validated in the earlier WebM pilot; see the later production test below. Focused controller/comparison/service tests3 passed;
real hybrid browser flow passed. No broad suite or scientific simulation launched.


Full remote trial completed: export **344.866 s (5.75 min)**, **2.114x** local
speedup; frames **110.805 / 99.329 / 133.910 s**, warm mean **116.619 s (2.111x)**.
Separate EM solve **11.857 s**. Native HTTP **326.637 s (94.7% of export)**;
12 tile requests, first scene build and11 reuses. Full offload was5.5% slower than
hybrid in this small run; the difference is not a statistically established penalty.
Hardware Vulkan browser and native OptiX both used RTX 4090. Geometry, settings,
field sample/cell counts and source hash matched. All3 PNG comparisons completed:
RGB RMS1.71–1.85/255, sparse larger differences (max255), alpha maximum difference1.
First composed PNG visually reviewed; WebM container checks and browser decode
passed with3 distinct1920x1080 frames and0.1s duration. This does not establish
long-video visual/temporal equivalence. Remote MP4 was outside this earlier pilot; see the later production test below.

Evidence: `.development-artifacts/runpod-video-full-4090/`. Full application
benchmark passed in6.2min including server/test startup. Initial deployment fixes
were exercised by the successful trial, not merely static checks. Saved source was
unchanged; test reports, renderer session and temporary workspace were confirmed
removed before teardown. Controller exited successfully; separate provider query
confirmed exact pilot absent and **zero account pods**. Rental lasted22.02min,
including renderer/bootstrap, both cloud trials, fixes and downloads. Estimated
campaign cost **$0.345** includes conservative disk allowance, not a final invoice.

Compact reports, manifests and tiny benchmark WebMs are retained. Disposable source
archives and PNG comparison captures were pruned after analysis; JSON metrics remain.
Timing excludes initial provisioning/deployment and final retrieval. The experiment
shows that full remote production works in a controlled harness, separately from the subsequent durable cloud video integration below.


## Compact NAMD RunPod export (2026-12-02)

NAMD DNA trajectory animation now uploads a lossless compact dependency archive
before remote surface preparation/rendering. Source numbering, atom metadata and
periodic cells are preserved; selected keyframe ranges/stride, interpolation neighbors
and startup frames are retained. No full DCD or solvent trajectory is transferred.
The controller prepares/hashes it before rental, freezes it for recovery and sizes
the worker disk accordingly. Other engines, feature animation and trajectory solvent/EM
remain gated. See `project_animation_all_reprs.md` for exact scope and evidence.
Browser review/submission and real compiled OptiX rendering passed for 2hb_1xT:
three 1920×1080 frames at 128 samples on RTX 4090; dependency upload 2.56 MB versus
1.99 GB of source DCDs; cost $0.1107, pod absence confirmed. Movie is available in
View/Download Videos as job `9e6dcf5c` and evidence under
`.development-artifacts/compact-video-20261202/`.

## Cloud video UI and durable jobs (2026-11-30)

Appearance → **Export through Runpod** opens a review dialog using the simulation
RunPod pricing/status components. It shows account balance/live pods, GPU memory,
availability, hourly prices, estimated time/cost, local disk availability, frame
range, MP4/WebM format and a cumulative spending cap. Cancel closes review without
renting; Submit freezes the reviewed inputs and starts the selected GPU.
The estimator labels its three-frame Smooth EM reference as provisional; matching
completed workload/GPU receipts inform later estimates. No cross-GPU calibration
is claimed. Closing the dialog does not cancel a submitted job.

`backend/video/` owns packaging, remote hardware Chromium + native OptiX capture,
atomic PNG checkpoints, disk-based FFmpeg encoding, frame/dimension/duration and
SHA-256 checks, exact-pod teardown and independent spending/deadline watchdogs.
`routes_video_jobs.py` exposes review/submit/status/cancel/resume/download. Linux
user-systemd ownership survives API restarts; kernel start ticks distinguish live
owners from reused PIDs without wall-clock sensitivity. Simulation orphan cleanup
recognizes video owners. A retained runtime archive pins resumed frame behavior;
corrupt/missing frozen inputs/runtime fail before another rental. The original
budget includes all attempts. Completed jobs remove intermediate PNGs/runtime.

`ui/cloud_video.js` is the stateful UI; its pure gate/progress helpers are separate.
`main.js` gains one thin representation getter (+1 line for this feature). Current
view/camera, Appearance, animation and standalone EM settings are captured. Scene
inputs remain read-only; no molecular authoring or source-file rewrite occurs.

Supported now: part camera animations with Appearance and optional static EM,
including Smooth EM; native OptiX or raster; MP4/H.264 and WebM/VP9. Assemblies need
portable referenced parts; oxDNA trajectories/features need their playback dependencies;
changing configurations with EM need per-frame optical evaluation. These cases
fail review before rental rather than silently changing the animation. Runtime
installation is still cold bootstrap, not a published prebuilt container. PowerPoint
playback remains the user's follow-up check.


Production-flow validation completed on RTX 4090: real Appearance Submit with
520 nm Smooth EM, 1920×1080 frames45–47, MP4/H.264. Explicit Cancel removed its
owned pod; Resume retained the original $2 cumulative cap and reused frame0
byte-for-byte (local/cloud SHA-256 matched). Final FFmpeg probe and browser decode
confirmed three distinct 1080p frames and0.100s duration; retrieved-video SHA-256
matched the worker receipt. RGBA checkpoints are composited over black before
encoding, matching opaque MP4 output. Total test spend estimate **$0.3083** includes
all setup/interruption attempts. Independent provider query confirmed **zero pods**.

Focused verification:52 backend tests (video lifecycle + shared reaper),72 UI tests
(cloud/Appearance/EM), then8 EM-export/cloud tests (four additional EM cases and
four repeated UI cases); real app review/Cancel/selection/Submit flow, paid job
Cancel/Resume/Download, and six `just smoke` app-boot checks passed. No broad suite
was run. Failed initial test-scope launch, orphan-reaper identity collision and a
subsequent unexplained pod disappearance are recorded in local validation evidence;
they are not counted as passes. Successful recovery reused the downloaded frame.

Evidence and the tiny test MP4 remain under
`.development-artifacts/cloud-video-production-test/`; disposable PNGs, runtime
archives, quote copies, browser reports and test credentials were removed. Source
Plasmonic_test.nadoc remained unchanged. PowerPoint and long-video quality remain
unverified; the completed pilot is an end-to-end lifecycle check, not a new matched
performance benchmark. Current local submission requires Linux/WSL user-systemd;
preflight rejects unavailable independent supervision before rental.


## RunPod progress and local recovery (2026-11-30 follow-up)

Cloud jobs now report preparation, provisioning, upload byte counts, unpacking,
individual setup steps, renderer startup, EM calculation, rendering subprogress,
completed-frame downloads, encoding, final download, verification and teardown.
Transfers use the same `on_progress(done,total)` SFTP callback contract as simulation
jobs. Existing persisted-job polling updates the dialog every three seconds.
`backend/video/progress.py` stores distinct per-frame timing receipts and averages
them without double-counting repeated polls. ETA uses that average, partial-frame
progress and an explicitly uncalibrated finishing allowance; setup estimates remain
provisional. Local recovery resets the timing average for the local GPU.

The GPU popup's cumulative cloud cap can be below the full-job estimate, provided
it covers startup/shutdown. The owner reserves90 seconds for shutdown; the worker
also checks the next-frame estimate against the deadline before starting it.
`budget_exceeded` is recoverable only after the pod is confirmed absent. Verified
PNG checkpoints and frozen inputs/runtime remain on disk; partial PNGs never count.

**Finish locally** launches a separate local worker, preserving the frozen scene,
Appearance, EM inputs and frame range. It checks runtime/input hashes, dependency
lock compatibility and saved PNG dimensions, then renders missing indices and
encodes the entire sequence. It never creates a RunPod client or rental. One local
recovery runs at a time; the browser cache, app ports and workspace are isolated.
The local machine needs Node/Chromium, its native OptiX/EM engines when selected,
and FFmpeg/ffprobe (PATH, `NADOC_VIDEO_FFMPEG`/`NADOC_VIDEO_FFPROBE`, or
`~/.local/share/nadoc/engines/video/bin/`). Linux/WSL user-systemd remains required.
Older frozen jobs that predate local-worker support are rejected explicitly; no
silent renderer-version substitution is made.

Rerunning a job on another GPU can change stochastic pixels; input settings and
completed PNGs are retained, not a promise of bit-identical native rendering.
The live editor's document is never loaded/replaced by recovery. `main.js` delta0
for this follow-up.


Follow-up validation passed:13 focused backend cases (12 lifecycle/progress/cap
cases plus cleanup-on-failure),65 frontend cases, the real Appearance review/GPU
selection/Submit flow, and six app-boot smoke checks. Separate real UI recovery
runs used Plasmonic camera frames45–47:320×180 raster and128×72 native OptiX with
520 nm Smooth EM,1 sample, denoise off. Both kept frame0 and rendered only1/2;
final probes confirmed three frames and0.1s. Raster MP4 matched the uninterrupted
baseline SHA-256 exactly. Native recovery completed in the isolated local worker;
its measured missing-frame mean was34.4342s, not a comparative benchmark.

No paid pod was launched for these checks. The budget-exceeded UI state was a
fixture; actual cap-triggered termination/checkpoint retention was tested in the
controller with a provider double. Native baseline development was interrupted by
a source HMR reload after its first frame; that valid checkpoint was recovered
successfully. Initial raster diagnostics, nested dependency and WSL service-display
failures were fixed and rerun; they are not counted as passes. Local dependency
links are lock-checked, Vite caches are private, and graphics environment variables
are forwarded into the independent service. FFmpeg is configured in this user's
local engine directory without requiring system-wide installation.

Receipts/test MP4s are retained under
`.development-artifacts/cloud-video-recovery-test/`. Temporary renderer workspaces,
source archives, PNG checkpoints and browser credentials/captures were cleaned.
Long cloud exports and estimator calibration remain separate validation work.

## RunPod sidebar progress and export controls — November 30, 2026

Successful Submit closes the review dialog. Persisted jobs poll every three
seconds independently of dialog visibility and appear at the bottom of Appearance,
with stage/frames/transfer/ETA, download/recovery and red Cancel controls. Local
image/video exports also expose a temporary red sidebar Cancel wired to their
existing abort signal. Export buttons share the pxr style. The review uses wizard
modal classes and font tokens, an internally scrolling GPU list and fixed action
footer. main.js delta for this change: 0.

ISSUE-280: an isolated test backend terminated the attended A6000 job after 31/35
saved frames because its simulation reaper shared the installation identity but
could not see the original workspace receipt. The user was informed. Simulation
reaping now excludes signed video pods (owned by detached controller/watchdog and
exact-job reconciliation); standard/smoke browser configs disable autoconnect.

Validation: 64 focused frontend tests, 11 reaper tests, the real Appearance
Submit/sidebar/GPU-scroll/remote-cancel/local-cancel flow (rental mocked), and 6
app-boot smoke checks passed. Test workspace/captures/credentials cleaned.
The interrupted attended job recovered successfully using 31 cloud PNGs and only
local indices 31–34. Final MP4 is 2560×1440, 35 decoded frames, 7 s; checksum verified.
Recorded cloud spend stayed $0.07239555; recovery incurred no additional rental.
Evidence: `.development-artifacts/video-recovery-incident/`. The mixed-device
completion is not an uninterrupted cloud benchmark.

## Video library and workload/device calibration — November 30, 2026

Appearance buttons are Render locally, Render on RunPod and View/Download Videos.
The library uses NADOC modal/font/button tokens and includes dates, design/animation,
format/resolution/duration, renderer/EM, thumbnails, inline playback, downloads,
server-folder opening, recovery/cancel, hide and separately confirmed deletion.
Output-directory settings apply to future files; existing videos are not relocated.
Old job outputs remain readable. Native dialog closure releases the playback source.
Only active jobs occupy the sidebar; completed/interrupted jobs live in history.

Local browser MP4/WebM encoding streams bounded chunks with seek offsets to disk,
then checks dimensions/frame count and publishes a unique readable timestamped name.
GIF retains its existing encoder and uploads bounded chunks afterward. Cancellation
removes partial browser output; interrupted browser sessions have no cloud-frame
recovery. All other existing local animation types continue through the same
renderer; optional cloud-compatible spec capture serves calibration only.

Timing records are separated by actual device, renderer and workload. Matching
cloud renders update estimates automatically; paired overlapping frame measurements
show speed relative to the current local GPU. Unmeasured combinations stay explicitly
provisional. Device identity from native diagnostics overrides browser GPU identity
when available. Local recovery never calibrates the originally rented GPU.
Paired benchmark ratios can project to another workload with matching renderer and
EM/denoise/adaptive modes. Projections remain explicitly labelled, use a 3× allowance,
and require a measured workload anchor for absolute timing. Untested GPUs remain
uncalibrated.
Cloud rendering comparisons exclude provisioning/transfers; total time estimates
still include a provisional five-minute setup/finishing allowance. main.js delta0.

Matched no-EM GPU trials completed (four moving 1440p frames, 16 samples): local
RTX 2080 SUPER 6.884s/frame; A5000 10.489; A6000 7.878; RTX 4090 9.539, including the first
frame. Cloud speed ratios 0.66×/0.87×/0.72× are specific to this small workload.
One frozen runtime and byte-identical inputs underpin all comparisons. Total cloud
spend including completion-race retries: $0.203954; provider confirmed zero pods.
Results/calibration provenance: `.development-artifacts/video-gpu-comparison/`.

Validation: 103 focused frontend tests, 20 backend tests and 6 app-boot smoke checks
passed. The real Appearance flow exercised calibrated speed labels, cloud review/
submit/cancel (rental mocked), local cancellation, real local MP4 generation,
history playback at 1280×720 and timestamped download naming. Temporary test
workspaces/reports/credentials were verified removed. Provider trials and verified
MP4s are separate from the mocked UI rental. The ISSUE-281 completion-race fix was
also exercised by successful fresh A5000/4090 trials. Desktop folder launching and
PowerPoint playback remain user-side checks; browser playback passed.


## Longer median GPU benchmark — November 30, 2026

Replaced arithmetic means in completed-job calibration and paired relative speed
with medians. Relative speed uses only overlapping frame indices. Projections use
median anchors; newest paired evidence wins regardless of filesystem enumeration.
The popup explains median timing and the possibility of cached holds lowering it.
Live in-progress ETA continues to use its observed average, as before.

The initial full-animation local probe exposed cached held frames (~0.1s), so the
comparative run uses **25 consecutive moving frames 31–55 at 30 fps**, same frozen
Plasmonic animation 1 input/runtime on every device: 2560×1440, native OptiX,
16 samples, denoise on, adaptive off, **no EM**. Input frames are export artifacts;
no molecular structure was authored or changed. One trial per GPU; not a general
hardware ranking or a pure GPU-kernel measurement.

| Device | Median s/frame | Median excluding first | Speed vs local |
|---|---:|---:|---:|
| NVIDIA GeForce RTX 2080 SUPER | 3.870 | 3.849 | 1.00× |
| NVIDIA RTX A5000 | 6.509 | 6.500 | 0.59× |
| NVIDIA RTX A6000 | 7.018 | 6.992 | 0.55× |
| NVIDIA GeForce RTX 4090 | 5.154 | 5.146 | 0.75× |

Frame measurements include preparation/native calls/tracing/denoise/readback/PNG
encoding. Cloud setup, upload, checkpoint transfers, final encoding and download
are excluded; total-time estimates retain an explicit provisional setup allowance.
Removing the first frame changes all medians by less than 1%. Higher-end cloud
cards still provide no end-to-end frame speedup for this workload. This does not
identify the CPU/GPU bottleneck; stage profiling is needed before attributing it.
Held-frame caching and other camera/scene regions can change full-video estimates.

Four MP4s each verified 25 frames, 2560×1440, 0.833333s and SHA-256 consistency.
Identical inputs/runtime hashes checked. Completed records imported to workspace
calibration. Total cloud cost including the stopped initial probe: $0.2321975,
within $1 cap. Final provider listing: zero pods. Evidence and per-frame values:
`.development-artifacts/video-gpu-median/comparison.json`; original frozen runtime
retained in the prior `video-gpu-comparison` evidence. Current duplicate runtimes,
intermediate frames, local worker workspaces and browser credentials cleaned.

Validation: 10 backend tests, 6 frontend tests, real Appearance popup/render/history
flow and 6 app-boot checks passed. Ruff and scoped whitespace checks passed.
Temporary browser workspaces/captures/bridge files verified removed. main.js delta0.

## RunPod utilization evidence (2026-11-30)

Native profile logs and scripts: `.development-artifacts/video-runpod-profile/`.
New cloud jobs request min16vCPU and default NADOC_OPTIX_THREADS=8 (desktop2).
Real RTX4090 repeated trial: retained 2thread median5.005s/frame vs8thread
4.051/4.175; 16thread5.607/4.257. 1440p16samples noEM, six serial outer tiles,
first two frames excluded. GPU avg5–7%, CPU2–3cores, quota13.6, zero throttling.
~1.8s/frame outside native service for requests/delivery, EXRreadback .36–.40s
at8threads. Not GPU-kernel profiling. Config/diagnostics tests and smoke pass.
CRITICAL ISSUE-284: identical input produces differing native mesh counts/images
across starts (241vs7). Exclude mismatches; no estimate calibration imported.
Compression trial also confounded; no production compression bypass shipped.
Resolve deterministic scene readiness/content verification before new GPU ranks.
Details in experiments/runpod_video/README.md; full compressed telemetry retained.

## Separate compiled live Smooth EM component (2026-11-29)

User chose to develop solver and display stages separately before a dedicated
video renderer. `native/smooth_em/` contains C++ outgoing VSH evaluation and
shared native/WASM tetrahedral preparation. `scripts/build_smooth_em.py` builds
Linux `.so` into the optional EM engine directory and the checked-in browser
WASM asset with source/binary receipts. Native auto/off/required selection is in
`backend/physics/em_native.py`; live CPU solves discover the installed library.
MiePy coupling, qualified convergence probes, pole conventions and shell interior
logic remain intact. Existing CUDA path and GPU GLSL integration remain separate.
Browser warm-load has a JS fallback; copies own output buffers, 256 MiB WASM cap.
No main.js changes (task LOC delta 0), authoring, RunPod jobs or user-design edits.

Ryzen 5 3600/WSL2, Plasmonic_test optical snapshot, 520nm, adaptive33/order10,
41,065 samples: median field grid .893→.302s (2.96×), total solve1.522→.902s
(1.69×). Independent adaptive triangulation2.569s remains dominant. Chromium
one-worker preparation cutoff3:706.4→48.3ms (14.6×), cutoff1:811.9→59.3ms;
full fresh compiled overlay53.3ms excludes GPU upload/draw. No claimed FPS gain.
Intensity maxdiff4.09e-13, independent MiePy complex-vector oracle passes.
Documentation/benchmark procedure: native/smooth_em/README.md and
scripts/benchmark_smooth_em.py. Compact local timings in
.development-artifacts/smooth-em-compiled/{solver,display}.json.

Verification:17 backend tests,12 frontend tests, live API compiled solve, real
Smooth EM panel with WASM asset, depth/crossfade checks and6 app-boot smoke checks
passed. Final browser benchmark rerun with one worker and fresh overlays (avoid
mistaking cached redisplay for full construction). Ruff/scoped whitespace pass.
Temporary11MiB optical fixture, isolated browser workspace/cache/captures and
port credentials removed and verified; installed runtime and deployable WASM
preserved with matching receipt hashes. No dedicated renderer deployment yet.

## Adaptive connectivity reuse and API transport (2026-11-29)

Next live Smooth EM bottleneck addressed in normal snapshot/trajectory API paths.
`backend/rendering/em_interpolation.py` has exact-coordinate-byte LRU, max4 entries
and64MiB retained packed payload, immutable int32 cells, serialized misses. Cache
contains no intensities/masks/poses; coordinate/order changes miss. Existing Qhull
options, degeneracy filtering and full sample retention remain unchanged. Live
snapshot now returns worker-thread orjson Response, avoiding FastAPI recursive
integer encoding on the event loop; trajectory uses the same encoder. New display
metadata reports cache hit and connectivity seconds. Scientific archives untouched.

Plasmonic adaptive33/41065points/241974tets, Ryzen3600 WSL2, 3 alternating measured
pairs after warmup: old cold connectivity2.675s; new cold2.697s (no cold Qhull gain);
reuse14.2ms. Connectivity+JSON old4.014s→newcold2.728s or reused41.5ms. Same ordered
connectivity hash; entry4,857,144bytes. Synthetic scalar values for this isolated
stage benchmark, excludes solver/network/browser. Alternative Qhull/order trials
only modestly faster and changed topology; not shipped. New grids/eviction still
pay cold triangulation. Reproduce with scripts/benchmark_em_connectivity.py;
benchmark_smooth_em.py now clears cache for cold timings and reports reuse separately.

28 focused backend tests passed (cache bounds/eviction/concurrency/immutability,
exact change invalidation, solver/API and trajectory cancellation). Real trajectory
repeat-read assertion added and rerun passed.9 browser checks passed: real API
wavelength change reuses mesh with fresh intensity, particle movement misses;
Smooth EM panel/raster depth/crossfade and6 app-boot checks. Ruff/whitespace clean.
Browser scratch/workspace/cache/captures and port key verified removed; exploratory
profiling scripts removed. Compact timings+validation launcher retained under
.development-artifacts/em-connectivity/. main.js task LOC delta0; no designs/jobs
created or modified. Integration needs no user toggle.

## Simulation Smooth EM → Appearance verification (2026-11-30)

User requested trajectory integration with lighting/path tracing. Found/fixed
ISSUE-282: hasVisibleEM only recognized point clouds, missing Smooth EM in raster
and direct-video palette refresh. It now recognizes visible populated volume
meshes and respects material opacity/visibility and ancestor visibility.
No main.js change (task LOC delta0). Existing export-settle and native volume
update paths required no production changes.

New frontend/e2e/em_trajectory_render.spec.js submits real EM trajectory jobs
using synthetic molecular-player inputs (no authored documents or simulation).
Checks oxDNA moving cores, NAMD fixed-core notice/positions, compact frame cache,
WASM preparation, raster fresh-palette predicate, saved frame → midpoint crossfade
→ next frame local exports, and stale-pose rejection/clearing. WebGL and native
OptiX passed64×64 at2samples, with colored volume output each frame. OptiX receives
56,576 cells for the first field and109,625 for both crossfade endpoints exactly;
weights .5/.5. These are integration checks, not convergence/performance evidence.
Existing cloud simulation portable-dependency guard remains; no RunPod jobs or
WebGPU checks were launched.

57 focused frontend tests,22 backend trajectory/archive/API tests,2 real renderer
browser flows and6 app-boot checks passed. Native diagnostic assertion was added
and the OptiX flow rerun successfully. Initial custom browser harness omitted the
simulation tick; interrupted it, corrected callback wiring, verified cleanup,
then reran. API/native leases/jobs close in finally and server lifespan; isolated
TMPDIR/workspace/cache/captures/port credentials verified removed. Kept compact
results and rerun launcher under .development-artifacts/em-trajectory-render/.
RunPod autoconnect explicitly disabled throughout. Docs and issue/fix logs updated.

## Dedicated renderer EM packaging (2026-11-30)

The initial EM-only package below is now complemented by the local experimental
movie CLI described in `native/dedicated_renderer/README.md`; the current cloud
worker remains browser-driven. Added `backend/rendering/em_package.py` portable derived EM fields
with explicit output-frame endpoint weights, palette/cutoff, SHA-256 assets and
unrounded source archives. `em_native_volume.py` prepares uniform/adaptive cells
through the shared C++ kernel, producing the existing native volume wire format.
Endpoint cache bounded to two fields/64 MiB; working payload preflight 256 MiB.
`scripts/package_em_renderer.py` bundles an explicit browser-free source runtime,
version-pinned numpy/scipy/orjson and build instructions in
`native/smooth_em/RENDERER.md`. MiePy is unnecessary for archived-field preparation.
Current RunPod runtime now includes/builds these sources (ISSUE-283).

12 package tests passed including rebuild/CLI outside checkout and three real
32x32, two-sample OptiX frames (one endpoint, crossfade, disabled), retained scene
and cleanup. This verifies integration/protocol, not camera-overlay visual parity
or performance. Native volumes still provide reflected-ray emission only.
Scene/camera/material packaging, native camera EM compositor, movie scheduling
and encoding/recovery are now in the local experimental CLI. UI integration and
cloud deployment remain separate work. No paid
cloud jobs, user molecular files or frontend main.js changed (task LOC delta0).


## Full camera/trajectory native export (2026-11-30)

ISSUE-289/290: unpinned camera/trajectory animation must not bake feature history.
Plasmonic animation 1 otherwise failed at cursor -1 with HTTP 409 before loading
its trajectory. Shared player now bakes only explicit history pins, restores the
design display before capturing cluster restoration bases, and hands simulation
ownership back on camera segments. Resume preserves the smooth-playback flag and
cached trajectory data. Native capture requests exact settlement; unsmoothed
trajectory pages must finish loading before capture, while smooth interpolation
awaits both endpoints as before.

104 focused frontend tests pass. Real read-only Plasmonic playback reaches 13s;
Stop restores nucleotide positions exactly. Sidebar Native OptiX exports all
390 frames at 720p/30 fps/1 spp, without EM, on RTX 2080 SUPER; full decode and
history metadata checks pass. Source hash unchanged. This is correctness evidence,
not a high-quality benchmark: browser scene preparation remains costly for moving
geometry. See native/dedicated_renderer/README.md for inputs and verification.
No molecular files or main.js changed in this task (LOC delta 0).

## Inline export progress (2026-11-30)

ISSUE-291: local and RunPod exports share the Appearance footer. Live local session
updates overlay persisted job progress; Cancel aborts preparation and the worker.
Settings scroll independently of the visible footer. Transfer ETA works before
any rendered frame. Browser checks cover stages, changing estimates and cancellation
with mocked rental responses; visual checks at 1440×900 and 1440×720 pass,
plus 118 focused unit tests.

## On-demand partial video previews (2026-11-30)

ISSUE-292: history offers Preview so far for saved dedicated/RunPod PNG prefixes.
POST /api/video-jobs/{id}/preview encodes only a newer prefix; GET serves the cached
MP4. Separate preview.json/preview.mp4 avoid worker receipt races. Temporary hard
links retain inputs across renderer cleanup; encoding uses one CPU thread, max
1280×720, with per-job exclusion. Browser-streamed renders have no PNG checkpoints
and are excluded. The UI disables duplicate requests until new saved frames arrive,
and Play preview reuses the cached movie. Original render is never cancelled.

Cancelled video actions (ISSUE-293): Open folder remains available for terminal
unfinished jobs; Download video so far uses the same on-demand encoder with a separate full-resolution cache and a
partial_ MP4 attachment (preview playback retains its 720p cache). No-frame jobs disable partial download. ISSUE-294 remains
open: static EM invalidation at trajectory entry is not replaced by automatic
trajectory EM. Keyframes currently have no persisted EM setting; simulation-panel
EM batch preparation is separate. Do not retain the stale static field as a fix.

## Surface-video preparation optimization (2026-12-02)

oxDNA/NAMD frame-surface requests now use typed binary batches; JSON remains the
default for external callers. Batches retain double decimal-rounded coordinates
for exact skin binding and float RGB for rendered-color parity. Native v2 replay
keeps verified mesh bytes through a capability-negotiated session sidecar, with
base64 fallback for older workers. Blender uses bulk triangle creation and skips
unchanged topology/material/color writes. Spatial nearest-four binding preserves
strand ownership/tie order; bounded C++/WASM binding math and deformation preserve
JS float32 accumulations. Synchronous overlays can adopt WASM after it loads.
No molecular geometry, sampling, metal parameters or bounce limits changed.
See `native/dedicated_renderer/README.md` for rebuild commands, stage benchmarks,
pixel/buffer parity evidence and the distinction from full-movie speedup.

Video submission preserves `surface-detail` in both the frontend request and
`VideoSpec`. The worker waits for document opening to finish before selecting
the representation, waits for geometry, and rejects cancelled/mismatched switches.
Previously, late document geometry cancelled surface construction and reset Full.
Verified six decoded MP4 frames of `2hb_1xT.nadoc` animation 1 at 1280×720,
64 samples, metallic high-detail surface, Native OptiX on RTX 2080 SUPER.
Smooth trajectory deformation still shows stretched surface patches in later
frames; this is separate from the corrected representation fallback.

## Compact 2hb trajectory GPU benchmark — December 2, 2026

Evidence: `.development-artifacts/runpod-benchmark-20261202/comparison.json`,
`input-parity.json`, `verification.json`, `comparison.png`. 24 consecutive moving
2hb_1xT frames120–143,1080p,512-sample budget, adaptive/denoise on, compiled
dedicated OptiX,8 CPU threads both machines. Excluding first frame: local
RTX2080SUPER median5.268s/frame vs RunPod RTX4090 2.620s (**2.01x**). Native render
phase4.493s vs1.376s (**3.26x**; not pure GPU kernels). Renderer totals130.20s vs
68.70s. Whole local worker318.59s; cloud submission through cleanup548.51s.
Cold cloud installation and surface preparation outweigh GPU savings for this
short workload. GPU polling during rendering/checkpointing averaged~22%, peaked95%;
CPU preparation/readback/composition still limit utilization. No long-video estimate
calibration imported from this benchmark.

All120 mesh buffers byte-identical; all96 tile requests match after normalizing
the environment texture reference. Browser depth/environment captures differ, so
these are matched animation inputs, not byte-identical graphics packages. Original
remote-package collection timed out; late download interrupted by successful pod
teardown. Retained complete cloud report/manifest and independently prepared local
graphics; discarded partial tar. Both movies decode24frames; inspected first/middle/
last pairs (foreground RGB MAE2.21–3.83/255). One trial per machine, different host
CPUs/OS, diagnostic telemetry/transfer overhead; no universal hardware ranking.
Cloud job a6724880ce8a45408137e997ff702276 cost$0.14025; exact podrg7kolyb9wo9no
confirmed absent through provider listing. Isolated local browser/runtime workspace
removed, no active children, no molecular authoring/source-design saves.

## RunPod preparation cache failure — December 2, 2026

Job `9977013e4414457bb7f96514f28ee13d` failed at trajectory 79/79, zero rendered
frames. Isolated replay of its saved input and compact archive reproduced it:
prebuild token/epoch still live, initial grid79 replaced by grid77 as mesh sizes
grew, cached cells0/3 evicted by the per-map512MiB ceiling. The final check read
the obsolete grid and raised misleading “Frame preparation was interrupted”.
`oxdna_display.prebuildHeavy` now follows the current grid, prunes obsolete cells,
counts resident cells, and reduces the preview grid if eviction prevents retention.
Every response mesh contributes to the maximum size estimate; missing responses
fail explicitly. Exact exported surfaces are still generated on demand. Cloud
controller retains a bounded worker log on reported failure before pod teardown.

Validation:266 frontend tests across display, MD adapter, preparation cache,
keyframes and shared memory;24 backend video/history tests. Saved-job replay
prepared all76 final cells and exported/decoded3frames at2560x1440,256samples,
compiled OptiX on localRTX2080SUPER; inspected frame1. No new cloud rental/full600
frame rerun. Compact receipts and reproduction script:
`.development-artifacts/runpod-preparation-20261203/`. Both isolated runtimes and
all generated video/graphics files removed. Resume intentionally uses frozen old
runtime; create a NEW export to pick up this fix.

## Local asynchronous preparation/rendering trial — December 3, 2026

Local opt-in `NADOC_VIDEO_STREAMING=1` in the background worker; RunPod now enables
this by default (cloud verification below). Immutable per-frame manifests start one persistent OptiX session
on frame0, with a four-frame queue and backpressure. Validate referenced assets
before commit; verify consumed frame hashes against the final seal before encoding.
Atomic receipt updates preserve producer/consumer fields. Separate producer liveness,
cancellable waits, immediate PNG checkpoints, sealed-prefix resume; incomplete
inner streams require fresh preparation. Portable runtime includes dedicated_stream.

Same frozen 2hb_1xT benchmark inputs, moving outputframes120–131,1920x1080,
512-sample budget, compiled OptiX, RTX2080SUPER,8 native threads. One local run per
mode: serial242.59s vs streaming181.98s; first decoded-render PNG168.28s vs108.49s.
Initial setup varied109.63s vs93.68s, so not all elapsed gain is overlap. After
per-frame preparation starts: export132.95s vs88.30s (~34% shorter), first frame
58.65s vs14.81s. Streaming first PNG finished47.68s before final frame manifest;
first observed rendered frame had only3/12 prepared. Queue never exceeded4.
All48 native tile requests match exactly. Pixel MAE1.1e-6–8.1e-6/255; inspected
first/middle/last pairs, no visible difference. Both MP4s decode12frames.
73 focused tests passed (60 backend,13 frontend);1 optional GPU test skipped,
actual browser+compiled GPU validated separately by the paired export. Evidence:
`.development-artifacts/streaming-video-20261203/comparison.json` and replay script.
Both temporary workspaces, videos, packages and review image removed; compact
receipts/logs retained. That local trial did not rent a pod. Initial trajectory-cache
preparation still precedes the pipeline.

## RunPod streaming verification — December 3, 2026

Cloud workers now default to streaming; receipts include `streaming` and simultaneous
prepare/render counts. Existing controller downloads each completed PNG during
preparation. New exports carry this runtime; resuming an older frozen export does not.
Real cloud-dialog submission `9719f5916c1344c9b8155c361d418205`: 12 moving 2hb_1xT
frames120–131,1080p,512 samples,compiled OptiX RTX4090. First PNG rendered and
downloaded when only2/12 frames were prepared; first completion preceded observed
final preparation by33.94s. Queue observed at most2 (limit4). All12 frames decoded,
downloaded SHA256 matched remote receipt, and first/middle/last video frames visually
inspected. Median native frame1.867s; whole submission through cleanup256.6s,
cost$0.0634. This is an overlap verification, not a paired cloud speedup benchmark.
Cold installation and initial trajectory preparation still delay first GPU rendering;
the GPU can also wait when per-frame preparation is slower than rendering.
Provider query confirmed pod6p6qwilwjbli1w absent after automatic termination.
31 focused backend and13 frontend tests passed. Compact evidence/scripts in
`.development-artifacts/runpod-streaming-20261203/`; managed movie retained in
video library, disposable review image removed, browser closed in finally.

## Streaming time/cost estimator — December 3, 2026

The old unmatched-workload fallback used116.62s at1080p/16samples from an EM pilot
for non-EM dedicated renders too: the2400-frame1440p/256samples export quoted
3317s/frame,$2078.85 before planning margin. Dedicated non-EM now uses the measured
RTX4090 pilot median1.867s at1080p/512samples and provisional3.5s preparation cadence,
scaling by pixels (samples affect rendering only), taking max for streaming overlap.
Other scenes/cards remain explicitly provisional, with3x planning margin.
Matching streaming job receipts (>=20frames, same full workload/GPU, RunPod timing
only) override with observed wall-clock throughput, including preparation waits;
partial runs stay labeled projected,1.5x planning margin. Existing active frozen
workers work via elapsed/count including startup, conservatively plus300s setup
for new quotes. New controllers separately measure steady pipeline cadence from
receipt timestamp/count deltas (>=5frames), persisting it for later calibration.
Live job ETA and total cost now include pipeline throughput rather than GPU time only.
No cap changes or active worker restart. Exact-workload matching remains strict.

Verified real review dialog and live job98a1376cfbf741fab2c10b8df1f78067: quote3.07h,
$2.89/$4.33 planning; live remaining158min, projected total$2.81 at4.5s/frame.
These are changing projections, not completed-run costs.27 backend+12 frontend tests
passed; estimator regression subset rerun after follow-up changes. Browser only
created a review quote, deleted in finally; no submission or new pod. Evidence in
`.development-artifacts/video-estimator-20261203/app-review.json`.

## Offline RunPod completion — December 3, 2026

Video exports now arm a pod-side supervisor plus independent deadline/parent-death
watchdog before reporting `remote_supervisor_ready`. The controller can disappear
without killing healthy rendering after this handoff; the local watchdog still
honors the budget deadline. Reused simulation supervision patterns, but intentionally
do not apply its local-heartbeat-loss kill policy to offline video work. Explicit
cancellation still terminates. Resume upgrades older cancelled jobs to supervision.

The pod uploads the finished movie to the existing RunPod S3 network volume,
reads it back and checks SHA256, then publishes/reads back an identity-bound result
receipt before self-deleting. Uses authenticated boto3: signed upload URLs returned
401 on this volume. Kill key uses simulation launcher preference (dedicated kill key,
account fallback), avoiding historically unreliable pod-injected DELETE credentials.
Keys are transferred via protected mode0600 configuration, never public job receipts.
Storage failure has bounded retries and still terminates by the budget deadline.
Startup background recovery retrieves results without UI polling, validates content,
confirms pod absence and publishes to Videos. Persistent backups currently retained;
existing volume billing continues. Offline spend is conservatively marked estimated.

Paid verification killed the isolated local controller after handoff: 3 frames of
2hb_1xT at1080p/128samples, compiled OptiX RTX4090. Pod8mmn3mbxb51o3w self-terminated
before recovery; local watchdog audit shows no deletion trigger. Recovery downloaded
and verified the movie from S3 alone; all3 frames decoded. Recorded cost about$0.13.
42 focused backend+18 frontend tests passed, plus actual running-app review/status
checks. Test pod confirmed absent, exact test S3 objects removed, temporary quote and
isolated workspace removed. Compact evidence and recovered movie retained under
`.development-artifacts/video-offline-20261203/`. User's cancelled export
98a1376cfbf741fab2c10b8df1f78067 and its resumable files were left untouched.

## Resume capacity rejection — December 3, 2026

Resume of98a1376cfbf741fab2c10b8df1f78067 failed with provider SUPPLY_CONSTRAINT;
no pod existed and1272 saved PNGs remained. Live Secure4090 catalog showed Low
stock at$0.89/hr. Catalog stock does not guarantee a host meeting the requested
32GB RAM/16vCPU/CUDA constraints; video allocation is not volume-region pinned.
VideoRunpodClient now retries only typed, explicit GraphQL SUPPLY_CONSTRAINT
rejections (no allocation data), at most3 attempts20seconds apart. Keeps original
GPU, requirements, expiry, accepted rate and cumulative cap. Unknown/network/auth
failures are never retried by this path; cancellation interrupts the wait. Exhaustion
reports a concise recoverable message instead of raw GraphQL account details.
Shared multi-GPU fallback still recognizes the typed rejection.80 focused tests
passed across provisioning, RunPod API and video jobs; Ruff/diff checks clean.
Read-only provider verification only; no production render launched for this fix.

## Cancelled cloud export completed locally — December 3, 2026

Monitored user-started Finish locally for98a1376cfbf741fab2c10b8df1f78067 through
completion. Reused1272 cloud PNGs, prepared/rendered1128 remaining frames on
RTX2080SUPER using the frozen compiled OptiX runtime at1440p/256samples. This job
uses serial local preparation (about75minutes) before rendering (mean6.213s/frame);
no restart or rendering-code intervention was needed. Local owner published the
final video and cleaned its temporary runtime/private workspace. Original cloud
checkpoint samples remained byte-identical. No pod was rented for this recovery.

Independent FFprobe/full FFmpeg decode verifies2400frames,2560x1440,60fps,40.000s;
71,466,971-byte MP4 SHA25675cd63ce5ec4074d4c5b14490daa00273ecc85cd55b24f78e862cd984967dbcd.
Inspected both sides of the cloud/local join and first/later/final decoded frames:
consistent surface, camera and material appearance, no obvious join discontinuity.
Managed output: `workspace/Videos/NADOC_animation_1_2026-12-03_002755_98a1376c.mp4`.
Compact monitoring/verification receipts and review sheets retained under
`.development-artifacts/local-recovery-20261203/`; disposable review PNGs removed.
Focused backend validation:83 passed across local recovery, video jobs/history,
durable supervision, provisioning retries, compact trajectories, streaming,
estimation and watchdog. Relevant Python Ruff and diff whitespace checks passed.
Focused frontend validation:199 passed across cloud review, dedicated local export,
video history and trajectory display. Running app API reports completed2400/2400
with execution_target=local. Main frontend composition root LOC delta:0.
