# Local dedicated movie renderer

The native worker renders a frozen Appearance graphics package without a browser
or HTTP service. It retains one OptiX session across frames and runs the captured
NADOC camera-volume, spatial denoise, ACES tone-map and color-grade shaders through
headless OpenGL. PNG checkpoints feed FFmpeg H.264 MP4 or VP9 WebM encoding.
Appearance → **Render locally** uses this worker for Native OptiX MP4/WebM
movies. The browser prepares the selected frames, then a detached local job owns
rendering and encoding. The CLI remains available for repeatable benchmarks.

## Install and run

From the repository, install the application dependencies and the existing OptiX engine:

```sh
uv sync
uv run python scripts/setup_optix_renderer.py
just validate-safe uv run --extra dedicated-renderer python -m backend.rendering.dedicated_renderer \
  PACKAGE --output NEW_OUTPUT --format mp4
```

On the current WSL workstation the hardware OpenGL path needs these environment
variables (other Linux machines should use their installed GPU EGL driver):

```sh
export GALLIUM_DRIVER=d3d12
export MESA_D3D12_DEFAULT_ADAPTER_NAME=NVIDIA
export LD_LIBRARY_PATH=/usr/lib/wsl/lib
```

The worker refuses a software OpenGL renderer. `NADOC_RENDER_GL_BACKEND` overrides
the default `egl` context backend. Native OptiX uses the existing configured Blender
runtime and `NADOC_OPTIX_THREADS`; runtime setup is not repeated for every frame.
Do not run renderer benchmarks concurrently with other heavy validation.

## Sidebar workflow

Enable Appearance and GPU path tracing, select **Native OptiX** under **Trace
export**, select the saved animation, and choose MP4 or WebM. **Native OptiX video
range** optionally selects a zero-based first frame and frame count; leaving the
count blank renders the remaining animation. Click **Render locally**.

Keep the tab open during graphics preparation. Once the native job starts, it
continues on the machine running NADOC after the tab closes or reloads. Progress
appears at the bottom of Appearance, with stages, saved-frame counts and an ETA
based on measured frame times. Live tracing pauses while a native job is active
to avoid GPU contention. **Cancel** stops preparation or the native render.

Completed movies appear in **View/Download Videos**, with playback, download and
the existing saved-directory controls. A cancelled/interrupted native job with a
complete graphics package offers **Finish locally** there; its verified frames
are reused. Interrupted preparation needs a fresh render. Complete jobs remove
their temporary graphics and PNG checkpoints after publishing the video.

GIF, raster/WebGL/WebGPU exports, annotations, animation text, zoom insets,
figure outlines/depth cueing and point-style EM retain the browser exporter.
The sidebar identifies the selected route. Clear the native frame range before
using a browser-only route. Smooth EM and trajectory-driven scenes are captured
through the existing animation frame/overlay readiness barriers. The native
worker consumes that prepared graphics state; it does not reopen molecular files
or independently solve new trajectory fields. One native/local recovery worker
runs at a time; a busy-worker failure retains the package for **Finish locally**.
No RunPod job is created by **Render locally**. Dedicated timings are stored under
`optix-dedicated`, separately from the older browser/RunPod pipeline.

Camera/trajectory timelines without construction-history pins do not replay the
part's feature history. Camera segments show the design; entering the trajectory
resumes the shared simulation controller and its smooth-playback state. Dedicated
capture awaits exact saved frames for unsmoothed keyframes and the adjacent saved
endpoints for smooth interpolation. All referenced simulation data must remain
accessible until graphics preparation finishes. Once prepared, the native worker
needs only the captured package.

## Capture the matched Plasmonic benchmark

Use the previous pilot's captured Appearance settings or deliberately capture a new
profile. The experiment JSON records the saved source SHA-256, animation ID,
resolution, start frame, Appearance settings and EM solve/display parameters.
The harness refuses a changed source hash. Do not silently reuse older GPU timings
when the source, profile or renderer has changed.

For ordinary preparation, `--capture-only` generates the package without tracing
the movie or generating a baseline video. This uses the same scene snapshot
serializer as native export, retaining molecular geometry across camera changes.
Smooth field buffers are sent once per endpoint; subsequent tiles reference them.
Use `--capture-dedicated` when a matched browser baseline is also required:

```sh
uv run python experiments/runpod_video/run.py EXPERIMENT_JSON \
  --output NEW_PACKAGE --capture-dedicated
just validate-safe uv run --extra dedicated-renderer python -m scripts.benchmark_dedicated_renderer \
  NEW_PACKAGE --output NEW_BENCHMARK
```

For subsequent new movies without a reference render, replace
`--capture-dedicated` with `--capture-only`, then run
`python -m backend.rendering.dedicated_renderer NEW_PACKAGE --output NEW_OUTPUT`.
The benchmark comparison command requires a captured baseline; the renderer itself
does not. Use a fresh output directory for each timed trial so checkpoint reuse
cannot be mistaken for a rendering speed gain.

Capture uses an isolated, read-only NADOC instance. It renders baseline frames
45–47 of animation 1 while freezing the exact native scene, cameras, materials,
environment, EM cells/palettes and per-tile display depth. Shared shader source
travels inside checksummed package assets. Binary assets deduplicate by hash.
This captures derived rendering inputs; it never authors or saves a molecular part.
Source bytes are verified before/after and all scratch/native leases are cleaned.
The `frame_count` experiment property defaults to three and can bound a smaller
smoke test. During capture keep frontend sources fixed; development reloads
invalidate the browser execution context. Per-tile metadata and a failure-path
checkpoint aid diagnosis; incomplete packages are not accepted as benchmarks.

Display depth is deliberately prepared once with NADOC's original raster shaders,
including its impostors and transparent display objects. The native worker then
performs camera Smooth EM integration itself, with those depths clipping rays.
It does not substitute a rendered EM image or video frame. Repeating a benchmark
requires no browser or field solve. A different frame/camera/design needs a new
capture; this version is not an independent `.nadoc` scene evaluator.

The native compositor retains at most two field buffers within a 128 MiB cache
target. A single larger active field may occupy up to 256 MiB; larger fields fail
explicitly. Per-frame textures are released after composition. These limits cover
field payloads, not all GPU memory used by OptiX, textures and driver allocations.

At up to 2048 pixels on each axis, compatible tiles combine into one native frame,
eliminating repeated frame submissions and halo rendering. Larger outputs retain
captured tiles. This changes sample placement compared with separate tile renders;
compare images and retain the same sample budget, not pixel identity expectations.

`report.json` records startup, loading, native preparation/tracing/readback,
composition, encoding and per-frame timings. `comparison.json` includes the
matched baseline, median frame times, and image error over video black. Baseline
frame times subtract measured post-capture work; native-request disk capture is
still included, so treat small speed differences cautiously. Three frames do not
establish long-video performance or temporal quality.

## Recovery and supported scope

Completed frames are individually checksummed in an atomically updated report.
Use `--resume` with the same package and output directory after interruption.
Changed packages/checkpoints and foreign output directories are rejected. Use
Ctrl-C to stop the owned worker, or `--cancel-file PATH` and create that file for
cooperative cancellation; native requests are polled and the owned worker closes.
Partial frames are rerendered; completed frames remain intact.

## Local Plasmonic pilot — November 30, 2026

RTX2080SUPER, Blender4.5.9 OptiX, two CPU threads; animation1 frames45–47,
1920×1080,16 samples, adaptive off, denoise on,520nm Smooth EM with363,348 cells.
The saved Appearance profile is in the local experiment JSON. The connected live
tab was empty, so these are the previously captured settings, not inferred current
tab defaults. Source SHA-256:
`0be3d1e425e94939958657a3504e5c12cd6c2e26a2ce2d483b150a44f0c0a2e3`.

| Source frame | Browser seconds* | Dedicated seconds | Speed ratio |
| --- | ---: | ---: | ---: |
|45|372.04|137.87|2.70×|
|46|376.12|133.81|2.81×|
|47|343.08|231.18|1.48×|

Median372.04→137.87s (2.70×); aggregate frame time1091.24→502.86s (2.17×).
Excluding the first frame gives warm medians359.60→182.49s (1.97×).
Native startup1.426s and MP4 encoding0.461s are separate. Dedicated total504.75s.
The third frame's extra time was inside native rendering (230.31s), not rebuilding:
retained native preparation was1.40/2.53ms for frames46/47. The reason for this
native-time variation is not established by the pilot. No cloud estimate updated.

*Browser times subtract measured depth/cell capture; request instrumentation and
disk capture remain included. Four966×546 halo tiles become one1920×1080 native
submission. This is a combined scheduling/transport/composition improvement, not
evidence that the OptiX kernel itself became2.7× faster. Both retain the same
sample ceiling, scene, lighting and full EM field. Shared native preparation is
already used by both. A separate package-only check prepared these three frames
in16.87s plus8.93s field solve, excluding app/source startup; rerendering an existing
package needs neither step.

Visible RGB RMSE over black is6.97–7.52/255 (99th-percentile error32–35); alpha RMSE
3.05–3.26/255. Combining tiles changes Monte Carlo sample placement, so these
full-size results are not pixel-identical. Images were inspected for alignment.
A separate320×180 same-layout check gave visible RMSE0.135/255 and exact alpha;
an independent constant-field/depth-clipping GPU oracle also passes. These checks
do not establish long-movie temporal quality or noise convergence at16 samples.

Canonical local inputs/results:
`.development-artifacts/dedicated-render-local/experiment.json`,
`benchmark-package/`, `benchmark-native/{report,comparison}.json` and
`benchmark-native/video.mp4`. Preliminary raw diagnostic packages were pruned;
their compact receipts and the cleanup ledger remain in the same directory.

The benchmark supports the captured Appearance profile: native-supported solid
materials, lighting/environment/floor, camera motion, Smooth EM, spatial denoise,
grading and transparent PNGs. The capture rejects figure outlines/depth cueing;
the benchmark also rejects annotations and zoom insets. Those effects use the browser sidebar route. Original-field recomputation inside
the worker and deployment of this dedicated worker to RunPod remain separate
integration work.

## Portable runtime

```sh
uv run python -m scripts.package_dedicated_renderer dedicated-runtime.tar.gz
```

Extract into a new directory, install Python 3.12 dependencies from
`native/dedicated_renderer/requirements.txt`, and configure/install OptiX.
The allowlisted source bundle contains no browser, user workspace or credentials.
Its manifest hashes sources; graphics packages separately hash their own assets.
The Smooth EM C++ sources and build script are included for archive preparation.
The captured Three.js shader portions retain their MIT notice in
`THREE_LICENSE.txt`; keep that notice with redistributed runtime/packages.

## Sidebar integration verification

The opt-in `frontend/e2e/dedicated_sidebar.spec.js` drives the actual Appearance
controls against a read-only Plasmonic source and a real local OptiX worker. It
cancels preparation, renders a two-frame Smooth EM package, cancels after the
first checkpoint, resumes from video history, reloads the browser, and checks
playback/download. Run it only with an isolated `NADOC_WORKSPACE`, owned native
scratch and failure-safe detached-worker cleanup (the local validation launcher
is `.development-artifacts/dedicated-sidebar/check_ui.py`). Source hashes are
checked before and after. This is a focused integration check, not a full-length
movie performance or PowerPoint compatibility certification.

Verified November 30, 2026: the real sidebar rendered animation 1 frames 45–46
at 1280×720, 30 fps, 16 samples with the 520 nm Smooth field on the RTX 2080 SUPER.
Preparation cancellation, native cancellation after one saved frame, Finish
locally, page reload, MP4 playback through its end and browser download all pass.
The first checkpoint's complete report row is identical after resume. Browser
page errors are empty. A separate browser check verifies history/playback with
lighting off before and after reload. The Plasmonic source hash is unchanged.
The retained verification clip and receipts are under
`.development-artifacts/dedicated-sidebar/`; test workspaces, jobs, PNG checkpoints,
native scratch and browser credentials are removed. These recovery runs include
intentional restarts and are not fresh speed benchmarks.


### Complete camera/trajectory animation verification

November 30, 2026: `plasmonic_trajectory_video.spec.js` verifies the updated
Plasmonic animation 1 (source SHA-256
`69f2d5fa52f0a1446eb7065dabdf5e24e9173b22b6177ebf69858b36de07c4d2`).
Four camera keyframes are followed by the saved 500-frame oxDNA job
`3d340d630c1b`, smoothly sampled over the final transition. Ordinary playback
reaches 13 seconds, endpoint seeks settle, and Stop restores the measured
nucleotide coordinates exactly. The actual Appearance sidebar exports all 390
frames to H.264 MP4 at 1280×720/30 fps on an RTX 2080 SUPER. Every encoded frame
is decoded before publication; video history opens the 13-second movie.
This functional test uses one sample per pixel, without EM, not final-quality
rendering or a fresh EM performance comparison.

The opt-in spec needs `NADOC_TRAJECTORY_VIDEO_TEST=1`; additionally set
`NADOC_TRAJECTORY_NATIVE_TEST=1` for the complete movie. Use the isolated smoke
configuration and resource guard, a disposable workspace with an archive-index
reference to the existing job, and detached-worker cleanup. Source files remain
read-only. Disable bulk Playwright traces for this test: retaining scene uploads
caused multi-gigabyte test-process growth and resource throttling. The local
launcher is `.development-artifacts/trajectory-video/check.py`. Compact receipts
are retained there; temporary graphics, movie and extracted images are removed
after review. This run took about 46 minutes from export submission, including
about 15 minutes in the native frame loop; changing geometry still requires
expensive browser preparation and native scene reconstruction.

Local exports report preparation and native frame progress in the same Appearance
footer as RunPod, without a separate modal. The footer stays visible while settings
scroll; Cancel stops preparation and requests worker cancellation.
`video_progress_layout.spec.js` checks both flows and changing estimates with
staged backend receipts (no rental), at 900px and 720px window heights. This UI
check supplements the real native movie check above.
