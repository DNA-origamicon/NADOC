# Plasmonic animation / RunPod rendering pilot

Local and RTX 4090 hybrid benchmarks are complete. This is a development harness,
not a production cloud export feature. The user authorized staged work through a
preliminary 4080-class benchmark. RTX 4080 variants had no stock at launch; a single
RTX 4090 (24GB, $0.89/hour before disk) was selected. The controller imposes a $3
cumulative cap and 90-minute maximum, with an independent exact-pod watchdog.

## Scope and controlled inputs

- Read `workspace/Plasmonic_test.nadoc` without saving or authoring a part; remote staging copies the exact bytes.
  Hash the source before/after. Use a disposable backend workspace and deny saves.
- `animation 1` (saved ID `545304c0-2f7f-4b26-b25b-5c6361b07a06`), 30 fps:
  frames 45, 46, 47, at 1.5, 1.533333, 1.566667 seconds. These are within the
  first moving transition, not the initial hold. Camera follows the real animation
  player, with Appearance's FOV lock just as in the normal Appearance exporter.
- Selected pilot resolution 1920 x 1080; configurable before capture. Three frames
  yield a 0.1-second WebM. This is a performance probe, not a useful presentation
  clip. Retain each composed PNG for visual comparison.
- Preserve captured lighting, materials, grading, samples, denoise and adaptive
  policy. Background preview uses WebGL and is paused to leave the native lease
  exclusively available to export. Enable tracing and override the export backend to Native OptiX on BOTH
  sides. This tests GPU placement, not WebGL-versus-OptiX renderer differences.
- Explicit EM setup: 520 nm, multipole solver, parallel polarization, no shell,
  adaptive field grid at resolution 33; Smooth overlay, glow lighting, minimum 3,
  opacity 1. These are experiment choices, not a claim about current EM controls.
  Solve once per run; the same static nanoparticles/field serve all three frames.
- Hybrid offload: only native tracing runs on RunPod. Scene preparation, EM solve,
  final EM compositing/Appearance grading and WebM encoding stay local. No cloud
  Chromium, display server, EM solver deployment, or remote video encoder needed.
  This does NOT measure a wholly remote export; that is a later experiment.

## Capture and local baseline

Open the source in the connected viewer, turn on Appearance and select the intended
profile. The read-only viewer inspector now includes the actual Appearance values.
Choose a new evidence root on this machine's configured development/result storage.
Do not hardcode a different machine's archive mount; cloud downloads must use the
configured result/archive storage on machines where that restriction applies.

```bash
uv run python experiments/runpod_video/prepare.py --output .development-artifacts/runpod-video-prep
uv run python experiments/runpod_video/run.py .development-artifacts/runpod-video-prep/experiment.json --output .development-artifacts/runpod-video-local
```

On this WSL machine, prefix the run command with
`GALLIUM_DRIVER=d3d12 MESA_D3D12_DEFAULT_ADAPTER_NAME=NVIDIA LD_LIBRARY_PATH=/usr/lib/wsl/lib`.
The harness rejects software browser rendering. Run sequentially to avoid GPU
contention. Do not run against the user's live backend; the harness uses ports
8002/5175 and a temporary workspace. Output folders must be new.

The captured manifest freezes the source hash and Appearance values. Any source
change requires reviewing and recapturing the manifest. An unsaved live design is
not the benchmark source: this experiment always loads the saved file.


## Deployment and lifecycle

`pod_controller.py` uses the existing RunPod client, campaign ledger and independent
watchdog. It stages the allowlisted renderer package, pins the SSH host key and
forwards the loopback rendering service. Only the SSH public key goes to the pod;
provider credentials and private keys remain local. It does not retry rentals.
Create the controller output directory's `finish` sentinel after retrieving results;
its finally block terminates the exact owned pod and verifies provider absence.
The watchdog survives controller failure. Never terminate unrelated pods.

`bootstrap.sh` installs checksum-pinned Blender 4.5.9 and the graphics-only service.
The Ubuntu pod bootstrap and OptiX execution passed; Docker image build remains
unverified. Obtain a fresh stock/rate quote before any subsequent rental.

`package_full.py` stages an allowlisted application snapshot and byte-identical
source. `bootstrap_full.sh` installs Node 24.14.0 with checksum verification, locked
application dependencies, Chromium and MiePy 1.1.0. Shared glyph shader and PEG Python
imports are required by application startup; no PEG simulation is run.
`browser_probe.mjs` checks hardware graphics. Full remote execution uses
`NADOC_VIDEO_LOCATION=runpod`, no tunnel argument, and browser flags:
`["--enable-gpu","--ignore-gpu-blocklist","--use-angle=vulkan","--enable-features=Vulkan","--disable-vulkan-surface"]`.
The probe confirmed NVIDIA RTX 4090 Vulkan, not software rendering.

Early full deployment attempts identified missing PEG imports, the shared shader
and optional EM engine. These startup failures produced no benchmark frames and
are included in rental/setup cost. The package/bootstrap now include those inputs.

## Measurements

Captured profile:16 samples, denoise on, adaptive off,35-degree lens, metallic
materials, exposure1.15, saturation1.1, studio intensity1.2, complete lighting and
floor values in the frozen manifest. Export selector is overridden to Native OptiX
on both sides. WebM discards alpha as the existing exporter does.

Local RTX 2080 SUPER export:728.893s; separate EM solve14.774s; frames235.748,
211.346,280.975s. Native HTTP occupied709.664s (~97.4%). First tile built the scene;
11 subsequent tile requests reused it. Uploaded102,018,119bytes and returned
101,271,520bytes. Host wall times are authoritative; native worker phase clocks
differ between Windows local Blender and Linux remote Blender.

Hybrid RTX 4090 export:326.888s (**2.230x** speedup); frames108.097,93.946,124.086s.
Warm mean109.016s versus246.161s local (**2.258x** speedup). GPU reached100% with
about4.7GB VRAM. All three composed image pairs were compared: RGB RMS differences
0.89–0.94 out of255, sparse larger differences, alpha identical. Not pixel-identical.
WebM checks confirmed1920 × 1080,3packets,0.1s (nominal30 fps, millisecond rounding).

`compare.py` rejects mismatched inputs/settings/frame times. `compare_images.py`
compares composed PNGs. `inspect_video.mjs` validates container packets and duration.
Export duration includes PNG evidence capture. Report first frame separately from
two warm frames; three frames cannot establish long-video scaling or temporal
quality. Do not treat provisioning/setup/download time as rendering speedup.

Evidence roots: `.development-artifacts/runpod-video-prep/`, `runpod-video-local/`,
`runpod-video-hybrid-4090/` and `runpod-video-pod-1/` under the same parent.
Source hashes and finally cleanup protect the saved design and temporary workspace.
No main.js change. Focused controller/comparison/service tests passed (3 tests),
as did the real hybrid browser flow and static Python/JS/shell checks.

The November 30 production integration adds submission, checkpoints, resume,
cancellation and progress/download UI (see below). Prebuilt images remain work.
Remote MP4 and PowerPoint playback are outside this WebM pilot.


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
portable referenced parts; trajectories/features need their playback dependencies;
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

## November 30 matched GPU comparison and video library

The same four moving frames 6–9 of animation 1 were rendered at 2560×1440, 5 fps,
Native OptiX, 16 samples, denoise on, adaptive off, **without EM** (the latest
user-render settings). Inputs and frozen runtime are identical across all trials.

| Device | Mean s/frame, including first frame | Warm mean s/frame | Speed vs local |
|---|---:|---:|---:|
| Local RTX 2080 SUPER |6.884|3.347|1.00×|
| RTX A5000 |10.489|6.229|0.66×|
| RTX A6000 |7.878|4.264|0.87×|
| RTX 4090 |9.539|6.970|0.72×|

Each is a single four-frame trial; setup/transfer time is excluded from frame
measurements. These results are not a general hardware ranking or an EM benchmark.
Two initial trials exposed ISSUE-281 (completion polling race), were terminated,
and were rerun on fresh identical frames after the fix. Total estimated billed
cost including those attempts: $0.203954, against the announced combined $1 cap.
Separate provider listing confirmed zero remaining pods. Four final MP4s passed
frame/dimension/duration and checksum verification; no long-video equivalence claim.

Evidence: `.development-artifacts/video-gpu-comparison/comparison.json`, with input
manifest, one frozen runtime, compact receipts and MP4s beside it. Duplicate
runtimes/intermediate PNGs/caches were removed after controller/provider teardown.
Measured calibration records were imported into this workspace's
`.video_calibration` folder, retaining the actual local and rented GPU identities.

Appearance now offers Render locally, Render on RunPod and View/Download Videos.
The history popup unifies local browser and cloud renders, playback/downloads,
readable timestamped filenames, configurable server output directory, recovery,
separate hide and delete actions. Browser MP4/WebM writes are bounded and seekable;
GIF keeps its existing encoder. Relative-speed labels distinguish exact-workload
measurements from projected paired-device ratios. A matching completed render
anchors absolute time; unknown devices remain uncalibrated. Cross-workload
projections require matching renderer and EM/denoise/adaptive modes and retain
provisional cost margins. A partial local recovery is never labelled cloud timing.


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

## Native utilization profiling (2026-11-30)

Evidence: `.development-artifacts/video-runpod-profile/` (thread campaign) and
`transfer/` (compression experiment). Each retains its compressed full logs,
input/runtime hashes, provider termination receipts, per-frame/tile timing and
analysis script. GPU activity/power/clocks/VRAM sampled every 250 ms; process CPU,
thread counts, RSS, I/O, cgroup quota/throttling every 500 ms, from setup through
encoding. These are utilization samples, not Nsight kernel occupancy/call stacks.

Six 12-frame trials on one RTX 4090, CPU thread order 2/8/16/2/8/16, same frozen
1440p/16-sample/no-EM animation input. Exclude first two frames of every trial.
**Additional validity gate:** first startup rendered 241 native meshes, subsequent
trials 7. Images differ; first trial is excluded from matched comparisons.
ISSUE-284 tracks the unresolved scene reproducibility defect. Matching mesh count
is a useful check, not proof of identical scene contents. Do not promote these
campaigns into hardware-ranking calibration or treat earlier GPU rankings as
controlled scene-equivalence results until that issue is resolved.

| Native CPU threads | Warm median seconds/frame, retained trials |
|---|---:|
| 2 | 5.005 |
| 8 | 4.051, 4.175 |
| 16 | 5.607, 4.257 |

Eight threads reduced frame time by 16.6–19.1% against the retained two-thread
trial. Preliminary workload-specific result; not a claim of universal scaling.
At eight threads, mean frame costs: Cycles render 1.41–1.57 s, EXR readback
0.36–0.40 s, native pipe/service overhead about 0.10 s, request/delivery outside
the service about 1.80 s, remaining browser preparation/composition/PNG about
0.35 s. Six sequential outer tiles/frame. Cycles includes CPU synchronization,
not just GPU kernels. All warm tiles reuse the native scene.

Average GPU activity 5–7%, about 85 W against a 450 W power limit, stable 2520 MHz
SM clock; average total process CPU use roughly 2–3 cores. Provider request was
16 vCPUs but effective cgroup quota was 13.6 cores. No throttled periods observed.
More rented cores alone are not supported as the main remedy by this evidence.

Production change: new cloud pods request minimum 16 vCPUs; bootstrap defaults
`NADOC_OPTIX_THREADS=8`. The setting is validated (1–64) and forwarded to Blender
CLI, OpenMP and scene render threads. Desktop default remains 2. Profiling is
opt-in: `NADOC_VIDEO_PROFILE=1`; native stdout via `NADOC_OPTIX_PROFILE_DIR`.
`NADOC_VIDEO_PROFILE_IDENTITY=1` is an experimental browser HTTP compression
bypass only when profiling. Compression behavior is not changed in production.
The transfer experiment is confounded by scene differences and cannot establish
an end-to-end compression speedup. Next priorities: deterministic scene readiness,
then matched transfer/readback tests and fewer serial tile handoffs.

Verification: 16 native-service tests, 13 video-controller tests, 142 affected
frontend tests, six app-boot smoke checks, real remote completed MP4 frame counts,
dimensions/checksums and actual CPU-thread diagnostics. Scoped Ruff checks pass;
main.js task delta 0. No authored molecular structures were created.

Transfer experiment (another RTX 4090 host, all 8 threads): gzip trials used
241 meshes and identity trials 7, confirming the confound beyond first startup.
Observed request/delivery outside native service: gzip 2.15/2.31 s versus identity
0.79/0.71 s; this motivates a controlled follow-up, not a claimed speedup.
HTTP body read itself averaged 0.56–0.68 s in both modes; most of the apparent
transfer saving occurred before response headers. Native rendering also changed
with scene content. All four MP4s passed count/dimension/checksum checks.

All ten trials completed (120 frames total). Total billed estimate including disk:
$0.3875701; both owned pods confirmed absent, final provider listing empty.
Compressed full telemetry archives retained (40 MB + 27 MB), plus measured JSON,
charts, scripts and profiling-source snapshots. Extracted duplicate logs, full
runtime duplicates, temporary screenshots and browser artifacts removed.
