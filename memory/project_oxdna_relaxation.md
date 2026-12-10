---
type: project
status: active
authority: canonical
review_after: 2026-10-01
---
# oxDNA relaxation and display

Canonical current state for local oxDNA relaxation, health gates, display, surfaces, and
CG-to-atomistic handoff. Historical phases and experiments are in
[the archive](project_oxdna_relaxation_archive.md).

## Current state

- December 7 Nvidia continuation workflow audit: three open v9 documents were
  inspected independently. Two Main loadouts stop at F79; the protected
  `Simulation · Nvidia_v9` loadout reaches F80 `Assign staple sequences` and
  matches job1a3b29e505ca. Main has121 different staple sequences (2,604 changed
  bases), identical lengths and no N bases. Full model comparison otherwise
  differed only in camera poses/loadouts/history after removing presentation;
  geometry and topology are unchanged. This corrects the earlier shorthand
  “unsequenced”: Main is sequenced, with older staple assignments.
  Job warnings now identify the saved loadout and one-based feature entry,
  explicitly noting when that entry is absent from the current history. These
  hints identify the frozen state; feature-id presence alone is not replay proof.
  Production submission refreshes parent metadata rather than trusting list
  polling. Relax/production creation failures propagate into the wizard, which
  scrolls its error into view and supports retry. Isolated real Nvidia checkpoint
  preparation succeeded with16 anchors, queued and never submitted; temporary
  workspace removed.22 backend tests and184 frontend tests pass. Browser evidence
  exercises the real wizard with an injected error, not the vanished original
  failure. Its exact cause remains unconfirmed. Evidence:
  `.development-artifacts/nvidia-wizard-20261207/`.

- December 7 cosmetic staleness fix: v5 of the partial DNA comparison removes
  helix/overhang/extension labels, strand names/notes/colors and subdomain
  names/notes/colors. oxDNA now rehashes frozen snapshots through the current
  projection/schema, like MD, instead of comparing a stored older digest.
  Equality remains incomplete physical-input evidence. Recorded strand recolor,
  name/note edits and helix relabeling stay on protected simulation loadouts;
  molecular edits still request the editable branch. The recording transaction
  verifies the entire before/after model with only explicit presentation paths
  removed and skips topology reconciliation for these cosmetic operations.
  Nvidia's observed current-versus-job difference was sequences, not colors:
  recoloring previously triggered automatic return to the editable loadout with older staple sequences. Do not suppress that genuine sequence mismatch. Focused staleness,
  MD and evidence tests: 62 passed (serial, 2 GiB/no swap). Evidence:
  `.development-artifacts/simulation-cosmetics-20261207/`.

- December 7 result retrieval now inventories and atomically downloads all remote
  job files, including trajectories and custom observables. Incomplete transfers
  propagate errors; remote pre-launch lifecycle/billing metadata is stored under
  `runpod_remote/` to preserve local completion state. Focused download/Runpod/
  lifecycle tests: 42 passed. Evidence: `.development-artifacts/nvidia-results-export-20261207/`.

- December 7 Nvidia v9 RunPod confirmation: native Copy + Settings + Start
  produced completed job `1a3b29e505ca` from failed `477bef961387`. RTX4090
  on existing volume77pnhye88p/EU-RO-1, 1k CPU MC +1M CUDA relax +100k
  CUDA final stage. Frozen design/topology/conf/force files identical;128 trapped
  particles unchanged. All22,378-particle checkpoints finite. Direct exported
  topology:697 over-FENE bonds initially,1 afterMC,0 after bothCUDA stages;
  final max0.929882 units. Final maxanchor displacement0.0241nm. Pod terminated,
  $0.34743 compute. All 36 remote files (1,690,312,007 bytes), including three trajectories, are now
  local with byte-size verification and a download receipt. The trajectory API
  reports 300 frames (100 per stage), ready for playback. Remote originals remain
  under `/workspace/nadoc_oxdna/jobs/1a3b29e505ca/`. No source or engine changes needed.
  Legacy design-keyed health collapses256 insertion-copy keys, reports phantom
  stretches; do not use that diagnostic as readiness evidence for this design.
  Evidence `.development-artifacts/nvidia-runpod-relax-20261207/result.json`.
  Successful execution does not establish equilibrium or melting behavior.

- December 7 Nvidia v9 warning diagnosis: the current editor's 79-feature history
  exactly matches the frozen job's prefix. Its molecular state matches the recorded
  pre-state of the job-copy-only Assign Staple Sequences operation; all121 changed
  strands differ only in sequence. No later molecular edit was found. Warnings
  now describe current-versus-saved input differences without asserting when they
  arose. Preserve the differing input fingerprints; do not rewrite the source or
  frozen job to hide the difference. Job477bef961387 failed at RunPod allocation
  (SUPPLY_CONSTRAINT), before a pod/stage existed. Its PRO6000 request attached
  volume77pnhye88p, pinning it to EU-RO-1; the picker queries global stock. The
  provider did not identify which individual allocation constraint had no match.
  Evidence: `.development-artifacts/oxdna-job-diagnostics-20261207/`.

- December 7 user policy: oxDNA GPU targets are allowed unless incompatibility
  is demonstrated at the architecture/driver/hardware/firmware level. The wizard
  discovers the live RunPod catalog; do not add untested, small-test-passed or
  per-job qualification labels. Test results stay in reports; stock and pricing
  remain separate allocation facts. Native execution probes
  the allocated GPU's compute capability and builds for it; the CLI accepts full
  provider GPU IDs as well as its historical aliases. No NAMD speed or fit gating.
  Capacity, SSH, source/build and engine failures must be distinguished; a provider
  shortage is not evidence of GPU incompatibility. Compatibility evidence lives
  under `.development-artifacts/oxdna-gpu-compatibility-20261207/`.
  Seven 512-nt CPU/CUDA stage chains passed (4090, PRO4500, 6000Ada, A10080,
  PRO6000Server, H200, A40); PRO5000 had no available host, not an engine failure.
  Exact-model smoke evidence is portable in `backend/core/oxdna_gpu_smoke.json`;
  [protocol and limits](../docs/performance/oxdna_gpu_compatibility.md).
  The wizard's RunPod adapter now uses the adaptive-neighbor-list patch, matching
  the supported CLI, instead of the unrelated legacy ANM/CUDA13 patch.

- December 7 VRAM calibration: engine-specific upstream DNA2/mixed CUDA forecast
  uses actual prepared coordinates, periodic cell occupancy and source allocation
  equations.40 bounded probes (512–32,768nt,three shapes,forces on/off,two seeds,
  temperature/salt controls) on RTX3080Ti matched every cell/neighbor capacity;
  sampled process-peak error≤3.7MiB (1.16%). This is not a universal error bound.
  Nvidia477bef961387 forecasts782.5MiB with1,152MiB planning allowance. The user subsequently submitted it; RunPod returned no available
  host before allocation, so it is failed with no pod. Local and cluster/RunPod wizard views label the upstream reference;
  adaptive/DNANM/hybrid models remain explicitly uncalibrated. No NAMD sizing.
  [Method and limits](../docs/performance/oxdna_vram.md); portable measurements
  `backend/core/oxdna_vram_calibration.json`; raw evidence in
  `.development-artifacts/oxdna-vram-calibration-20261207/`.

- December 7 latest Nvidia preparation: job `477bef961387`, originally local/unstarted,
  freezes the user's edited active v9 topology (22,378 nucleotides). Exactly16
  existing8-bp staple domains: two per I and three each for n/V/D/A,128 restrained
  particles verified in both force files across all three relaxation/equil stages.
  Edits left7,797/10,348 complementary pairs; native Assign Staple Sequences in an
  isolated simulation copy restored10,348/10,348. Existing unpaired bases retained.
  User's open v9 is byte-for-byte unchanged on export; temporary copy session removed.
  Job-local anchor-plan.json and anchor-review.png use actual conf.dat positions.
  Evidence: `.development-artifacts/nvidia-v9-staple-anchors-20261207/`.
  Earlier v8 job a3b4c622fd50 is retained, not started or overwritten.

- December 7 user policy: geometry reviews are advisory for job creation,
  preparation, submission and authorized tests. Removed Corner gating from
  oxDNA/NAMD/mrDNA/export and the periodic-image clearance acknowledgment gate.
  Findings are retained; no review pass or candidate promotion is fabricated.
  Nvidia v8 local CUDA relaxation job `a3b4c622fd50` is prepared/unstarted:
  16 scaffold-domain anchors,1,298 static traps present through all three
  preparation stages;22,300 definite bases,10,348 complementary pairs.
  Heating plan25–85C/5C remains the continuation after a relaxed checkpoint;
  the existing managed thermal runner is local-only. Evidence:
  `.development-artifacts/nvidia-job-advisory-20261207/`.

- Delta (2026-12-04): shared Slurm submission now preserves selected cluster/account
  for parts and assemblies; receipts, cancellation and background staged-result
  collection are implemented. No local fallback. Interrupted remote jobs require
  Copy job (new seed), not local checkpoint resume. Native patched build 25000823
  is queued; oxDNA compute-node execution remains unqualified. See
  [Delta integration](../docs/delta_integration.md).

- Stiffness pilots (2026-11-29): five completed normal CUDA jobs on local Castro
  168bp design, visible as Torque2–6:481c8fc9771f/17e8d0e6398a/fe46c6b844f7/
  abf4adf2cc4a/a708adf52e45. Brownian/Andersen-like,296K,average DNA2,0.5M,
  dt0.003,diffusion2.5,Newtonian53; latter parameters are our choices, not
  verified Chhabra inputs. Same frozen recovered55M-step Bussi parent a652feab02ab.
  Three2.2M-step60pNnm pilots fail precision;6.5M±240 pilot gives5.88µm but
  drifts.9.4M confirmation with4M signed holds gives directional Lp6.420µm,
  EI26238pNnm²,conditional200k-block95%CI5.736–7.375µm;41/46 effective
  loaded samples,late-window point sensitivity~6%. Old Bussi signed6.67µm.
  Retain reversal: short unloaded baselines/recovery remain under-sampled.
  No proven minimum/end-to-end speedup;22.5M new steps exclude55M preparation.
  Chhabra6HB-S A1/A2=6.40/5.78µm,lb5.43µm is a different design.
  Evidence/scripts/CSV/report/plots:6hb-stiffness-pilots-20261129/.

- Partial length comparison (2026-11-28): read-only504 snapshot121.6M/240M,
  stage5 at25.6/40M;3040frames. Early0/+half/+full apparent Lp168/336/504:
  3.63/6.97/4.06µm; not monotonic,504 incomplete. Signed full±holds168/336:
  6.67/6.21µm, conditional50-frame block95%CI6.06–7.46/4.79–8.99. All
  matched length compliance contrasts include zero.504 late positive hold
  only~7 effective samples and0.0535rad drift; no recovery/reversal yet.
  No resolved length effect; protocol-window bias and sampling dominate.
  Scripts, snapshot limits, CSV/JSON and plot:6hb-castro-20261128/length-review/.
  Managed jobs/watcher untouched; independent seeds still needed.

- Setup force arrows (2026-11-28, ISSUE-288): visible with the Torque axis,
  resolved from current driven backbone sites and first nonzero active protocol
  command. Direction previews only; recorded trajectory vectors take priority,
  including zero loads. Axis/selection/protocol edits refresh.24 focused tests
  and live12-arrow6HB visibility check pass; no simulation changes.

- Welcome job activity (2026-11-28, ISSUE-287): shared active-job endpoint
  normalizes absolute in-workspace source paths (including symlinks) to library
  relative paths. Live336bp Local spinner/ETA polling verified;168bp completed,
  504bp queued. Six focused backend tests pass. No simulation changes.

- Copied torque control mode (2026-11-28, ISSUE-281): enabled protocol no longer
  locks Control mode on unstarted copies. Switching deactivates but preserves
  protocol/channel/units, never converts pNnm to degrees. Actual Copy menu and
  autosave verified for Apply Torque, Maintain torque, mode change.162frontend
  tests pass; disposable job/session removed. No force-model changes. Force
  assessment: arbitrary distributed moments are valid engineering loads but
  differ from tangent-to-arrow drive; should be explicit, not silently conflated
  with maintaining a tangential torque. Evidence torque-copy-edit-20261128/.

- Extreme168bp ramp investigation (2026-11-28): user job4c6e48c703ea completed
  0→500pNnm over2M steps, Maintain torque/Bussi,12+12 grips. Read-only audit of
  200 saved frames: independent6x3N force solve agrees; production CUDA probe on
  21 frames max full moment error1.08e-5pNnm, matching job library hashes. Net
  lab-axis direction does not change. Individual minimum-norm forces are NOT
  constrained tangent to the arrow line: halfway axis-parallel norm fraction48%,
  non-tangent about actual line86%. At1.5M prescribed375 moment projects-355
  along local end tangent: material rotates into fixed axis, substantial axial
  torsion. Driven extent grows~6→20nm; not a rigid grip. No periodic-image changes
  in group/no saved-frame FENE violations; max35 seed proximity pairs lost.
  Need explicit fixed-space moment vs tangential-line vs material-following pure
  bending semantics; no physics changes or new runs made. Local Kabsch swing-twist
  angle unreliable as integrated twist under large folding; do not cite as such.
  Script/CSV/native audit/plot: `.development-artifacts/extreme-bending-20261128/`.

- Short 6HB bending analysis (2026-11-28): 7cfa240dc9bd completed; all1680
  saved frames processed read-only. No FENE violations, max backbone0.819nm,
  peak lost seed proximity pairs10/489, final1/489, clamp excursion<=0.261nm.
  Bussi tau1000/newtonian53/dt0.003; stage kinetic means295.4..297.2K.
  Kabsch paired body sections bp4..12 vs72..80: +5 hold4.47deg, -5 hold3.84deg,
  contrast0.63deg with descriptive five-block SE0.28deg. Middle/final zero holds
  differ0.57deg, so no converged stiffness claim. Tip oscillates near200k steps;
  final zero-hold SD2.12nm, half-period ACF-0.912. Bussi global velocity rescaling
  is a plausible cause of weak solvent damping; causal Langevin comparison still
  needed. Instantaneous anchor reaction SD~1000pNnm cannot establish5pNnm
  transfer. Existing twist_deg is grip projection, not body bending. Evidence,
  full-frame CSV, plot and recipe: `.development-artifacts/6hb-bending-20261128/analysis/`.
  Longer c5c4985f1d2e remained running, stage4 at final check; untouched.

- Bending benchmark runs (2026-11-28): user requested new sequential runs for
  both 6HBs, treating 3bd0825c7f39 as an example only. Native Copy + Settings
  APIs created 84-bp 7cfa240dc9bd and 168-bp c5c4985f1d2e from the completed
  twist runs. Same frozen relaxed seeds (byte-verified), 12 anchored +12 driven
  nucleotides, stiffness20, Maintain torque, nine-stage 16.8M-step ±5 pN nm
  cycle; canonical axis changed to [0,90,0], aligned display verifies +X.
  Both remain associated with local torsion tests designs and normal Jobs list.
  Serial controller nadoc-6hb-bending-20261128 starts short then long through
  normal Run API; manual Stop halts sequence, failure is recorded and advances,
  no automatic retries. At launch short running/long queued; check live status.
  Example job untouched. Receipts/controller status:
  `.development-artifacts/6hb-bending-20261128/`.

- Torque editing in relaxed coordinates (2026-11-28, ISSUE-279): empty driven
  descriptors produce no cyan overlay (legacy all-unanchored force semantics
  unchanged). Axis fields/gizmo use displayed checkpoint coordinates and inverse
  registration when saving; Center on Selection uses displayed helical centerlines
  transported via actual exported particle reference frames. Periodic image is
  selected for the reference bead, never independently for an offset axis center.
  User transverse-axis queued job 3bd0825c7f39 remains unchanged. Focused tests
  189 frontend +16 backend; app copy deleted after verification. Evidence:
  `.development-artifacts/torque-edit-frame-20261128/`. main.js delta 0.
- Torque display and local benchmark library (2026-11-28, ISSUE-277): the two 6HB
  specimens and their native process/audit records now live in local-only
  `torsion tests/`, not Shared Designs. Library relocation recognizes older
  absolute and symlink-resolved job source paths; all four user jobs now refer to
  these local paths. Both 16.8M-step torque jobs completed sequentially.
  View trajectory has an inline Load/Cancel button, hidden until selected;
  selection still does no trajectory I/O. Stage markers carry recorded native
  protocol metadata, identify torque/rotation commands and boundaries, and retain
  thermostat setpoints only as secondary context. Temperature protocols retain
  temperature labels. The completed-job arrow is transported from the fixed
  native fixture through each displayed frame's rigid transform, using a clamped
  site's periodic image reference; it does not fit the deformed beam or change
  saved axis settings. Its visual-size slider remains active. Evidence and focused
  verification: 51 backend + 229 frontend passed; actual app checked both jobs.
  Evidence: `.development-artifacts/torque-display-20261128/`; main.js Δ0.
  Additional smoke: 26 passed, 2 skipped, assembly-setup timeout (ISSUE-278);
  no green broad-gate claim. Test artifacts cleaned with exact ownership inventory.

- Maintain torque (2026-11-28): Torque card now has opt-in `redistribute` mode;
  legacy jobs retain fixed force directions. A native CPU/CUDA controller solves
  the instantaneous driven-group inertia tensor for minimum-norm forces with
  zero resultant and the requested full torque vector at every force evaluation.
  Axis direction stays fixed in the fixture frame; this is not a material-following
  axis. Native controller is MD-only, requires at least three noncollinear sites
  in a compact periodic group, and reports no conservative external potential.
  Existing protocol segment restarts remain; spatial load updates do not restart MD.
  Isolated engine build/receipt and docs: `tools/oxdna_torque/`; ordinary engine
  `current` is unchanged. Local CPU/CUDA only, fail-closed binary/library hash
  preflight; each job records `balanced_torque_engine.json`. Metrics reconstruct
  instantaneous controller forces. UI saves/restores mode, including read-only jobs.
  Native GPU kernel agrees with independent 6x3N constraint solve in 18 cases
  (max site-force error 4.42e-7 native units). Managed 9k-step CPU and CUDA runs
  both completed with zero sampled FENE violations, and were deleted via API.
  Focused validation: 32 backend + 159 frontend tests; actual checkbox/save/reselect,
  axis/gizmo and protocol editor verified on both prepared specimens; main.js Δ0.
  ISSUE-276 fixed regeneration losing legacy `anchor_stiff`; both real fixtures
  read back 20, with 12 anchors and 12 driven sites. Both jobs updated to Maintain
  torque. Serial execution launched through native APIs under user systemd unit
  `nadoc-6hb-torque-20261128`: 84-bp job `5f60bf32fd7e` first, then 168-bp
  `3f26e8b7f5db`. Controller stops on manual Stop, continues to second on failure;
  it never auto-retries jobs. Check live status rather than assuming completion:
  `.development-artifacts/6hb-mechanics-20261128/sequential-status.json`.

- 6HB mechanical benchmark setup (2026-11-28): user clarified exactly six scaffold
  plus six staple nucleotides per end, excluding unpaired scaffold turns, and
  native Seamless Autoscaffold. Local `torsion tests/` contains `6HB seamless gauge 84 bp`
  and `6HB seamless gauge 168 bp`, each three native commands with independent
  saved/reopened replay and clean bond review. Grip planes at bp 0 and 84/168
  are 28.056/56.112 nm apart; body construction has 85/169 paired positions.
  Managed relaxation jobs `e866ecf84591`/`e0b0ed66eec3` completed 1k MC + 1M
  capped MD + 100k standard equilibration. Final geometric pair retention
  95.9%/92.8%, no native backbone bonds over FENE. Long-specimen driven end
  frays: one grip pair separated throughout the 100 sampled equilibration frames,
  three others intermittent; short-specimen grip pairs all remain close. These
  are commissioning seeds, not converged mechanical standards. Editable queued
  torque children `5f60bf32fd7e`/`3f26e8b7f5db` contain identical 16.8M-step,
  nine-segment ±5 pN nm protocols (2M zero holds, 200k ramps, 5M loaded holds),
  10k-step frames and anchor stiffness 20. Initially prepared without starting;
  subsequently updated/launched as described above. Actual app verified both
  jobs, 12+12 selectors, visible axis/gizmo and saved editor segments. No product
  feature was needed for setup. Evidence `.development-artifacts/6hb-mechanics-20261128/`;
  temporary browser/API sessions removed, managed user jobs retained.

- Torque protocol annotations (2026-11-28): Metrics → Generate → Display now
  offers simulation-step or rotation axes, segment boundary/marker toggles,
  segment labels and a separately scaled command timeline. Rotation markers are
  the first measured sample in each editor segment, not an interpolated transition.
  The segment key includes command patterns, exact step bounds and sample counts;
  unsampled segments are labeled explicitly. Command plots are clipped to measured
  time and prefer `protocol_stages` from recorded native specs. Inactive drafts
  never become annotations. Display choices survive popup reopening within the
  session and PNG export includes the chosen annotations plus segment key. CSV
  adds segment labels/types/bounds and command units without mutating raw rows.
  Module: `frontend/src/ui/torque_protocol_plot.js`; `main.js` LOC Δ: 0.
  Validation: 16 focused frontend tests + 9 backend schedule tests passed. Actual
  Metrics-card workflow verified on an owned three-stage, 3,000-step wheel job,
  including both axes, toggles, reopening, annotated PNG and CSV downloads.
  Job, isolated session and downloads removed; source design unchanged; no browser
  errors. Evidence: `.development-artifacts/torque-annotations-20261128/`.

- Executable shared protocols (2026-11-28): the user authorized execution after
  reviewing the draft editor. Torque and thermal-wizard popups now save enabled
  schedules to `run_config.{torsion,thermal_ramp}.protocol_draft`; old drafts stay
  inactive until explicitly enabled/saved. The usual job Run action executes them.
  Protocol durations own the job budget; conflicting single-target/regular-ramp
  controls are disabled. Completed protocols remain inspectable read-only.
  Definitions retain version 1 and add `enabled` and `update_steps` (default
  100,000). The editor previews the actual compiled intervals and their count.
  Limits: 101 editor segments, 2,048 native stages, 10 billion total steps.
  `oxdna_schedule.py` compiles exact holds/linear loading ramps, piecewise-linear
  sine loads (at least 32 intervals/cycle), and endpoint-inclusive temperature
  staircases. The update interval controls discretization; this is **staged native
  MD**, not a continuously steered thermostat. Coordinates and velocities carry
  forward, but each native process reinitializes thermostat state and RNG stream.
  Sampling-resolution studies are needed for quantitative dynamic comparisons.
  Loading retains one frozen axis/anchor/drive reference throughout. Resume offsets
  preserve signed loads and absolute rotation phase. Stage durations, output
  divisors and copied schedules remain exact; geometry-only edits preserve physics.
  Regeneration does not inherit dense output cadence from unrelated old intervals.
  Torque metrics include all stages and archived attempts on a global step axis,
  compute forces from executed commands, and suppress a static transfer ratio for
  a varying late-window command. Protocol late means use the final 20% of sampled
  time with trapezoidal weighting rather than weighting dense intervals equally.
  Native temperature validation exposed a preexisting insertion-copy health bug:
  the design-keyed check collapses loop copies and can invent long bonds (wheel
  seed: 1.614 units/154 apparent violations versus native 0.925/zero; 160 collapsed
  pairs are not exported bonds). Thermal gates now use every native particle bond
  and periodic minimum images, keeping the existing 0.98 safety margin and rejecting
  malformed checkpoints. No molecular coordinates/topology are changed.
  Evidence: `.development-artifacts/protocol-execution-20261128/`. Managed wheel
  checks completed 34 torque stages/52,000 steps with stop/resume and signed
  reversal, three rotation stages/3,000 steps, and temperature protocols at dt
  0.001 and 0.005; no sampled torque/rotation FENE violations. Temporary jobs are
  deleted through the native API; source design hashes remain unchanged.
  Validation: 60 focused backend tests and 210 frontend tests pass. Actual app
  save/reload, normal Run, completed read-only popup (settled and hit-tested), and
  parent-dialog preservation passed without browser errors. Native regenerated
  loading stages also verified distinct recorded seeds and schedule-aware metrics.
  Temporary jobs and isolated sessions removed, source hash unchanged. The early
  context-menu timing/strict-locator failures were cleaned up before retrying.
  `main.js` LOC Δ: 0.

- Torque job selection restores the saved card settings for running and finished
  jobs as well as queued jobs. Non-editable jobs keep the values visible with
  disabled simulation controls. The saved axis arrow remains visible and its size
  slider stays active as a per-job session display preference; completed-job size
  changes never write simulation settings. Axis manipulation remains limited to editable jobs.
  Driven sites reuse the anchor scope picker and halo renderer with cyan instead
  of purple. Highlight-all defaults on; row focus and empty-space reset remain
  display-only and usable on finished jobs. The independent layer follows geometry
  rebuilds and playback. Empty drive sets highlight all unanchored particles.
  Real-app evidence: `.development-artifacts/torque-driven-glow/` (completed job
  and a queued managed copy, deleted after validation).

- Hybrid research closed out (2026-11-21): experimental prototype only, no
  production Tm feature or precision certification. User-authorized cleanup
  removed `.development-artifacts/oxdna-hybrid/` (554,338,810 logical bytes).
  Retained notes/metrics: `docs/benchmarks/oxdna_hybrid/`; status and next-session
  prompt: `docs/oxdna_equilibrium_tm_research.md`. References below to raw hybrid
  artifacts are historical and no longer resolvable. Local prototype source is
  retained uncommitted; native candidates must be rebuilt and revalidated.

- Hybrid longer-training follow-up (2026-11-21): see
  `docs/oxdna_hybrid_training_benchmark.md`. Same v3 engine, four walkers,
  2M production; training 2M/6M/12M gives 1/5/4 q=0↔q>=6 passages in
  4.11/7.95/13.73min. Last-500k bias drift improves 0.623/0.267/0.129 kBT RMS,
  but initial-state gaps remain 0.994/0.227/0.681; no q=0↔q=8 round trips or
  bracketed Tm. Both new campaigns completed; no reliable +/-1 C claim or
  application/default changes. Evidence: `.development-artifacts/oxdna-hybrid/training-duration-20261121/`.

- Hybrid metadynamics/frozen-bias research CLI (2026-11-20):
  `tools/oxdna_hybrid/`, report `docs/oxdna_hybrid_benchmark.md`, evidence
  `.development-artifacts/oxdna-hybrid/`. No wizard/job integration or CPD
  promotion; existing engine symlink and managed jobs unchanged. Persistent oxpy
  GPU walkers learn a shared well-tempered bias, then fresh bound/unbound starts
  run fixed equilibration/production with a hashed frozen bias. Exact native
  temperature-energy reevaluation, concentration correction, autocorrelation,
  state-disagreement checks, raw energies/trajectories and ordered hill replay.
  Isolated native patches repair coordination GPU base-site derivatives/grid
  bounds, radial cutoff smoothing, base-site PBC, and stale CPU step-keyed CV
  caching. Nonlinear force/torque and CPU/CUDA checks pass on final candidate.
  Six 8-bp GPU campaigns, 100.8M MD steps total, ~23min sampling: initial mixed
  coordinate increased q=0/1 crossings to84, but produced0 q=0↔q>=6 passages;
  final-engine narrow/broad trials produced1/0 such passages. All retain severe
  starting-state dependence. No replica Tm bracket in60–80C for evaluated mixed
  trials, no +/-1C claim. Broader contact radius did not help this short pilot.
  Native bias energies avoid four-decimal COM-coordinate rounding errors.
  These are inconclusive sampling pilots, not evidence metadynamics generally
  fails or that additional independent replicas alone would solve the problem.

- Sampling/variability follow-up (2026-11-20): continued the four VMMC replicas
  with unchanged conditions/weights for23.72min, +10M sweeps/replica. Total
  warm-start active time55.10min, production110M (27.5M/replica), all16 new blocks
  passed. Replica Tm70.76/66.68/73.37/71.21C; provisional replica95% half-width
  **±4.45C**, versus±3.87C at17.5M. Long-batch bootstrap remains unresolved;
  transitions24/30/16/18, longest category dwell10.94M. Across correlated prefixes,
  descriptive slope−0.10, recent slope+1.02: no reliable inverse-square convergence
  forecast. Conditional ±1C per-design planning envelope94–543M sweeps/replica,
  ~3–18h/four workers; NOT an approved budget or confidence-bound forecast.
  Original job remains stopped, no benchmark children left. Tools now support
  checked continuation (`--continue-campaign`, identical frozen weights, new seed),
  `sampling_trend`, and native `binding_states` audit. 7,000 original frames matched
  native q exactly; only22/923 q=0 frames had any non-native interstrand HB, so
  widespread off-register binding does not explain q=0 sampling. Frame counts are
  biased, not equilibrium populations. Plots/data in
  `.development-artifacts/vmmc-sampling-trend-extended/`; source native outputs in
  `vmmc-sampling-extension/`, pairing audit in `vmmc-pairing-audit/`. Original warm
  campaign is a retained dependency. Focused5 passed; tools lint/diff passed.

- Bounded VMMC precision benchmark completed (user follow-up 2026-11-20).
  `c795362c46bc` is now **stopped**, not running: API cancellation was explicitly
  authorized when remaining time exceeded one hour (~29h current replica/~190h
  series). Original scientific outputs preserved. Research CLI
  `tools.oxdna_vmmc.benchmark` runs four independent CPU replicas with opposite
  starts, fixed blocks, exact native histogram output and a wall cap; precision
  analysis is `backend/core/oxdna_vmmc_precision.py`. Existing wizard protocols
  are unchanged. Fresh short tuning failed; a warm start with flat-occupancy
  weights learned from the old 569M-sweep histogram produced 70M new production
  sweeps in31.37min; all attempts together48.74min. No old production samples
  were pooled into this estimate. Replica Tm:69.43,67.36,73.17,70.74C; mean70.18C,
  diagnostic Student-t95%66.30–74.05C (±3.87C), pooled69.84C. Only22/18/10/14
  recorded transitions and insufficient long bootstrap batches: **inconclusive**,
  ±0.7C per-design/roughly±1C difference target not reached. Do not claim a
  validated sub-hour ±1C method or CPD support. All native benchmark processes
  ended; ~67MB useful evidence retained under `.development-artifacts/vmmc-precision-hour*`.
  `train_weights` and `report_benchmark` reproduce bias preparation and exports.
  FAST20994 passed/90 skipped, focused5 passed, lint passed; FULL deferred.
- Smooth EM integration (2026-11-25): the display exposes its actual interpolation
  endpoints, fraction and coordinates to EM. A detachable field-readiness hook
  participates in saved-frame and interpolation preparation and invalidates the
  player's preparation key. With EM attached, smooth segments last 500 ms; other
  playback retains its existing rate. The shared oxDNA/NAMD player holds saved
  endpoints until the next calculated field pair is ready, without catch-up.

- EM scope (2026-11-24): trajectory readiness means playable, not all coordinate
  pages resident. EM confirmation uses the stable selected trajectory length;
  its reader ensures missing pages without changing the displayed frame or
  reconstructing DNA meshes. Only optical particle inputs accumulate. The
  100-frame sparse-loader test verifies reading frame 50 leaves display at zero
  and issues no extra atomistic reconstruction. Scope/stride remain respected.

- Trajectory load reuse (2026-11-24): streamed first-frame preparation now warms
  the bounded heavy-frame cache once, paints CG without a second heavy launch,
  then applies the cached exact frame. Playback preparation reuses it. Interactive
  previews copy resident six-value or nine-value oxDNA frames into their existing
  six-value preview layout and request only missing samples; owned copies do not
  retain coordinate pages. Twelve-value NAMD layouts retain the existing fallback.
  Focused coverage: 193 frontend tests; initial-frame request counts, loop-boundary
  reuse, both coordinate layouts, memory ownership and missing-page behavior.
  The real-backend EM/trajectory browser flow passes with current nine-value
  pages and asserts zero extra preview-download requests for its loaded frames.
  This removes duplicate work; no hardware-independent load-time claim is made.

- Plasmonic mobile-gold startup (2026-11-22): direct CUDA MD from the CAD seed
  diverged on both `Plasmonic_test` and the existing two-attached-particle part.
  The MC replacement now uses a 10k-step overdamped startup (dt 1e-5,
  diffusion 1e-4); subsequent MD retains diffusion 2.5 and dt ≤ .002.
  Model configuration preserves explicit diffusion on repeated calls. Consecutive
  MD relaxation stages defer the FENE handoff gate until the last stage; retries
  target the latest relaxation and cannot increase an already smaller timestep.
  Managed job `3171c01b5e56` on `Plasmonic_two_NPs_attached.nadoc` completed
  1M relaxation steps with 96.58% geometric pair retention, maximum FENE distance
  .935713 units and no retries. The 100k unrestrained equilibration also passed.
  Its 5M-step uncapped production was launched and checked at 150k steps:
  96.47% geometric pair retention, all four attachment duplexes 10/10 paired,
  zero over-limit backbone bonds and positive DNA/core clearance. Production was
  still running at handoff; this is not a completed-production/convergence claim.
  Focused validation: 14 passed / 1 skipped across three commands.
  Evidence: `.development-artifacts/plasmonic-oxdna/validation.json`.
  Existing source geometry/history is unchanged. A fresh complete document audit
  timed out at its unchanged 180-second limit; no new part was published.

- New thermal ramps default to native-HB melt termination at 100% unpaired DNA bases: complete the current fixed dwell, then skip later temperatures after any sampled crossing. Saved legacy ramps remain unchanged; evidence and pruning persist across restart. See `oxdna_melt_stop.py`.

- Thermal ramps default to 100,000,000 fixed steps per temperature (2026-11-18); explicit values and saved jobs retain their recorded steps.

- DNA concentration (2026-11-18): wizard temperature/salt section accepts µM
  total DNA strands (not nucleotides or complexes). Explicit values resize only
  the configuration box; blank retains auto/inherited sizing. Actual exported
  strand count and volume persist as `box_conditions`; copies/ramps preserve
  the box. Geometry-fit/boundary checks reject unsafe resizing without scaling
  coordinates. See `docs/oxdna_setup.md` for convention and literature links.

- Manual thermal skip (2026-11-17, ISSUE-210): parent and child context menus
  target the current plateau, with expected-stage guard. Detached controller stops
  the old owner, validates/recovers its checkpoint, persists `skipped`, then
  transfers the idle lease to a fresh worker generation. Never inherits the old
  stop signal or skips a newly advanced temperature. Later Stop cancels pending
  skip. Raw samples and prior gate decisions remain; final temperature disabled.
  Local running/stopped/failed ramps only. No actual user stage skipped for testing.

- Energy metrics card (2026-11-17): Potential energy Generate/Display/Export reads
  full production/field energy histories without loading geometry. Live snapshots
  refresh on Generate. PNG and display annotate thermostat setpoints at stage
  boundaries; CSV preserves per-sample temperature/stage/job identity. Separate
  oxDNA-unit metadata prevents NAMD kcal/mol labels leaking into oxDNA plots.
  `oxdna_energy_series.py` owns read-only assembly; shared graph/card own rendering.

- Fixed-duration ramps (2026-11-17, ISSUE-211) supersede the earlier adaptive
  behavior. Subsequent literature preset (ISSUE-237) sets new ramps to 2B steps,
  sequence-dependent DNA2, Brownian/100 steps, dt .005, diffusion 2.5; salt inherits the continued stage (ISSUE-242).
  uniform physics edits are available in the wizard. Legacy specs stay unchanged.
  Wizard exposes
  only start/end/increment and Steps per temperature. No gating, automatic
  extension, exponential fitting or stationarity pass is used during execution
  or manual skip. Complete energies and descriptive statistics are saved;
  protocol v4 reports `not_assessed`. Legacy adaptive fields are accepted for
  reading but omitted on new serialization and cannot enable gating. Retired
  extension requests reject without changing a plan. Existing workers and saved
  durations are not silently restarted/resized. Historical fits remain available
  through the explicit offline analysis script only.

- Historical fixed-dwell reporting (ISSUE-207, superseded by v4): computed
  stability; `gate_enabled: false` advances after numerical health checks even
  when `stability_status` is `not_demonstrated`. Never substitute a fake stability
  pass for gate-off mode. Real cis-anti GPU job 60694a597e17 completed 13 × 5M-step
  plateaus, 25–85°C, with zero numerical retries. Only 60°C passed its energy
  diagnostic; 83% endpoint pair retention at 85°C means no observed bulk melt.
  Event-driven stage/failure/stall monitor: `scripts/watch_oxdna_ramp.py`.
  Evidence: `.development-artifacts/cpd-melt-ramp-20261117/fixed-dwell/`.

- CPD CUDA execution (2026-11-16, ISSUE-206): custom DNA2 CUDA kernels preserve
  the fitted CPD springs, retain adjacent backbone FENE, replace reacted-pair
  interactions, and evaluate nonadjacent welds independently of neighbor lists.
  Stable-ID mapping survives sorting; edge strand-end charges refresh after sorting.
  MC remains CPU; MD/production/thermal plateaus retain selected CUDA. Frozen
  packages carry separately checked CUDA plugin/build hashes. Legacy CPU parents
  can seed GPU production; idle CPD jobs can change remaining stages through
  `/cpd-backend` with checkpoint/gate preservation and recorded old specifications.
  The wizard exposes production backend selection. See `docs/oxdna_cpd.md`.

- Historical thermal gate recovery (ISSUE-205, superseded by v4): fixed-tail checks previously
  discarded accumulated evidence on every extension. Version 2 grows trailing
  windows with completed blocks (bounded at 1,000 samples/window), preserving
  drift/mean/ESS thresholds and resetting old-version pass streaks. Explicit
  `POST /start` body `thermal_max_steps` extends only an exhausted gate, records
  the prior verdict/cap and resumes the next block without resetting outputs.

- Thermal ramps (2026-11-16): Production wizard toggle and copied-job editor;
  local full-system heating/cooling with a fixed step count per temperature.
  Runner resumes checkpoints; copies/retries reset evidence and
  reconciliation retains numerical health checks. `backend/core/oxdna_thermal_ramp.py` owns
  schedule/decisions; per-attempt seeds prevent repeated noise across blocks.
  Native CPD gated heating and fixed-dwell cooling completed. See [workflow and limitations](../docs/oxdna_setup.md#temperature-ramps-and-fixed-stage-duration).
  Stability is not thermodynamic equilibration; CPD Tm ranking remains unvalidated.
  Job lists label ramps `Tm Run N` (production numbering per design). The shared
  `oxdna_thermal_job` model/renderer expands real temperature stages with live
  completed/running/queued and interruption states; expansion survives polling.
  ISSUE-204 fixes dropped thermal settings at wizard submission. Selectable
  `25C - Run N` children use `thermal:<stage>` scope; the parent uses `thermal`
  scope, excluding ancestors. All metadata, preview and streamed-frame requests
  share that selection. Previously created ordinary jobs need editing/recreation.
  Playback markers carry recorded target temperatures and inclusive displayed-frame
  ranges in both oxDNA and animation scrubbers. `oxdna_temperature_markers.py`
  reads executed inputs; resumed attempts preserve `input.rN.txt`. Unknown legacy
  archives and the design seed remain unlabeled. Metadata and sampled payload
  boundaries are tested together; tooltips support hover and keyboard focus.
  ISSUE-286: track ticks are pointer-transparent; hover caps above the thumb
  expose annotations without blocking drag.75focused tests,2pointer-browser
  cases and live168bp trajectory drag verified; evidence scrubber-markers-20261128.

- Fixed-shell production startup (2026-11-10): job 52d968f5e2cc inherited an
  immutable 1.037145-unit bond (native 129–130, source 720–721) from capped relax;
  uncapped FENE rejected it. Installer v2 adds SubmodelDNA2: omit fixed–fixed
  backbone-spring energy only, preserving topology and every mobile-involving
  force/validation. MD/MC/DNAnalysis use the same plugin. Exact user input now
  completes a managed 10k-step check (50% mobile pair retention); negative control
  with endpoint mobile still fails. MD/MC particle rows exactly unchanged in
  matched controls. Error-log API reports the actual adapter, with pre-launch
  binary/plugin receipts. Original failed job is available for user retry; no
  five-million-step rerun was launched. Validation: 13 focused passed; FAST
  20,673 passed/90 skipped, one pre-existing CPD failure; FULL deferred.
  Evidence: docs/simulation_submodel.md and
  .development-artifacts/oxdna-submodel-fixed-bond-20261110/.

- Managed CPU submodels (2026-11-10): normal Run now crops native inputs, freezes
  shell particles and projects frames into full source order for visualization.
  Production inherits the frozen mask; existing full relaxations can seed cropped
  children. Local DNA2 + Brownian MD only; adapter installer:
  `uv run python -m scripts.build_oxdna_submodel`. See docs/simulation_submodel.md.
  Matched 3×20k-step benchmark: 182/1134 particles, 6.94× speedup versus fully
  mobile full model, 10× versus same-mask full model, ~21% less native RSS.
  Box card reports counts, reference CPU MD ETA, conservative host budget and
  zero simulation VRAM; display/context memory remains source-sized.
  Browser: all seven visualization modes active; native stop/resume preserves
  velocities and mask (2k + 198k steps). Final frontend 10,185 passed; focused
  backend 282 passed. FAST has two unrelated part-transform failures after the
  submodel fixture correction; FULL deferred. Original source/job hashes intact.
  Current managed planner uses actual displayed backbone sites (104 mobile/182 retained
  on specimen; pilot benchmark mask was 102). Earlier bullets below are historical.


- Submodel_tests verification (2026-11-10 UTC): source job 093c7b60f98e,
  saved 2 nm shell selects 102 mobile + 80 fixed / 1,134 source nts.
  Shared btn/btn--sm styling now used for Define/Edit submodel and Retry save.
  Isolated cropped native runs complete, but pairing is not preserved:
  downhill→100k MD: 18→2 mobile-touching pairs; 1M restrained MD ends at 7,
  then 100k unrestrained (backbone-capped) MD ends at 6. Fixed poses/momenta
  remain unchanged. At that earlier pilot stage Run ignored submodels; full-order display
  readers reject 182-particle topology against 1,134 source nts. All visual
  controls exist, but cropped jobs need managed execution and index mapping
  before claiming display/trajectory/RMSF/strain/occupancy support.
  Evidence: .development-artifacts/oxdna-submodel-specimen-20261110/.

- Submodel fixed-shell UI (2026-11-09): both engines persist radius, default 3 nm;
  oxDNA has Show box and shell; NAMD uses box/solvent visibility. Before managed integration Run did not apply submodels. Experimental export-only cropping removes particles
  outside the shell, retaining direct mobile backbone neighbours at radius zero.
  Existing-relaxation duplex pilot: 0 nm = 32 particles / 4 fixed, ~3.1× faster;
  3 nm = 69 / 41 fixed, smallest tested radius matching full-model mobile forces
  and torques at six-significant-digit precision across 11 poses. Two 100k-step
  runs/radius; not general shell convergence. See docs/simulation_submodel.md and
  .development-artifacts/oxdna-submodel-shell-20261109/summary.json.

- Live oxDNA has an upper-left Smooth checkbox (off by default). Four queued
  snapshots fill/refill a jitter buffer; one future knot remains reserved for the
  same Catmull–Rom interpolation as trajectories. The queue caps at eight frames
  and coalesces overflow while preserving upcoming knots. Arrival cadence is
  low-pass filtered; polling runs start-to-start without overlapping requests.
  Packed snapshots are reused and the next curve is prepared on receipt rather
  than at a renderer boundary. Live display ownership cleanup runs once on entry.
  The popup's Timing details distinguish request, simulation burst, capture,
  source age, curve preparation, scene update, render gaps and buffer stalls.
  Frame IDs, burst counts and coordinates are published atomically (ISSUE-179),
  preventing a reader from labeling old positions as a new frame. Live holds the
  existing foreground-work lease so resumable background trajectory-cache work
  yields until Live ends. Stop cancels
  interpolation and rejects responses from older sessions. This remains a CG
  display preview; no topology or stored trajectory is changed.

- Copy Job retains the job-owned sequence-parameter file byte-for-byte (ISSUE-95).
  Missing legacy files remain absent; this is not complete physical provenance.

- The local upstream physics-v3 builder adapts thermostat rigidity masks to upstream's
  packed particle IDs (2026-10-02); adaptive-memory builds retain their explicit ID buffer.
  The managed CUDA engine and project oxpy were rebuilt. Native John/Langevin checks
  preserve point-versus-rigid identity through sorting; lifecycle, fixed-gold force-response
  and live-steering checks pass. This is software validation, not convergence qualification.
- Managed jobs persist their topology, initial configuration, design snapshot, stage plan,
  progress, health, and final display state.
- Relaxation uses staged minimization/MD with base-pair retention, backbone stretch, and energy
  convergence checks. Headless production defaults must be scientifically scaled, not mock-sized.
- Absolute-coordinate forces such as surfaces and anchors require `fix_diffusion = false`.
- The NAMD seed is a pure function of oxDNA coordinates and orientation; design transforms must not
  be applied a second time. Unpaired ssDNA is rigid-stamped during backmapping. Synthetic crossover
  inserts must be read with `include_extra_bases=True` and flow through the same
  `_frame_atomistic_overrides` used by the atomistic display, so their simulated CM/a1/a3 pose
  replaces the native placement. The seed's final global recenter preserves relative coordinates.
- Atomistic display uses vectorized stamping and compact binary transport. Fine molecular surfaces
  are generated per strand to preserve geometric separation rather than only coloring one fused mesh.
- Detailed surface optimization (2026-12-01): cached Numba kernels handle tiled voxel stamping,
  edge connectivity, triangle refinement and face normals without fast math. Ordinary surface
  stamping retains NumPy to avoid compiler-loading overhead. Tile assembly, smoothing-buffer
  lifetime and binary packing avoid redundant copies. The reproducible read-only benchmark is
  `scripts/benchmark_surface_compiled.py`; local before/after evidence is under
  `.development-artifacts/surface-compiled/`. Resolution, shell ownership and wire bytes are preserved.
- Detail Surface display lifecycle (2026-12-02): browser mesh installation has its own
  progress stage after transfer. Loading preserves the ordinary model; decode, empty-mesh,
  and renderer failures restore it with an error. The unchanged `24hb_0xT.nadoc` produced
  6,998,271 vertices. Follow-up inspection of the user's live Firefox session found the
  actual blank-viewport cause: its 42,018,990-index draw exceeds Firefox's 30,000,000 limit.
  `viewer/bounded_mesh_draws.js` splits ordinary mesh submissions at 24,000,000 indices,
  retaining all triangles, shared buffers, materials and the original draw range. The
  same live Firefox mesh became visible without changing the camera or geometry.
  Focused tests cover range/group intersections, wireframe expansion and failure cleanup;
  the browser test now enforces Firefox's limit as well as checking visible pixels.
  Compact evidence: `.development-artifacts/detail-surface/verification.json`.
- The three-tab job wizard has a pure validation oracle and a reusable Playwright driver. Regression
  coverage traverses every engine variant plus Local, Alpine, and RunPod UI paths using a disposable
  two-helix design. Local and remote targets now use native oxDNA preparation and
  submission/lifecycle adapters; remote targets no longer stop at a frontend-only
  selection boundary. RunPod GPU discovery and measured smoke evidence are described above.
- Alpine adaptive-memory oxDNA was built and compute-node verified on 2026-08-27 (SLURM
  `31744722`, CUDA architectures 80/90). Remote submission should use
  `/projects/jojo6687/nadoc_jobs/nadoc_builds/oxdna-adaptive/install/bin/oxDNA` and set
  `LD_LIBRARY_PATH=/projects/jojo6687/nadoc_jobs/nadoc_builds/oxdna-adaptive/install/lib`.
  `DNAnalysis` is installed beside `oxDNA`; both binaries were verified against the bundled GCC
  runtime on an Alpine `acpu` compute node.
- RunPod validation on 2026-08-27 established both capability and correctness for the adaptive
  CUDA lists. Upstream allocated 140,997.86 MB and completed no step in 373 seconds for the
  451,584-nt nonuniform BigO assembly, while adaptive initialized at about 219 MB and ran at
  2.56054 ms/step. On a 597-nt control that forced capacity growth from 8 to 110, one-step
  energies/positions/orientations matched upstream exactly and velocity differences were at
  mixed-precision scale (maximum `2.98e-8`). Both completed a deterministic 10,000-step smoke
  test with about 1.7% adaptive overhead. The isolated validation spent $1.14834 of a $2 cap.

## Binding invariants

- Relaxed physical coordinates are display/simulation state and never write back to topology.
- Preserve the frozen job design for every downstream map, metric, export, and child job.
- Inserted/extra nucleotides need a disambiguating copy/index convention; a bare
  `(helix, bp, direction)` key is insufficient.
- Surface and field coordinates are absolute; do not enable diffusion removal for those runs.
- CUDA availability and WSL driver/toolkit problems are environment findings, not reasons to alter
  the scientific protocol silently.

## Open work

- The high-quality surface path is shipped; further ChimeraX matching would require a deliberate
  solvent-excluded/Connolly or adaptive-mesh project, not another coarse-bead tuning pass.
- Verify any remaining live/headless default disparity before using relaxation quantitatively.
- Keep oxDNA and NAMD child-package artifact propagation in parity.

## Verification

Use fast unit/integration tests for protocol rendering, health, mapping, and binary formats. Exercise
display changes in the running app. Run the wizard path regression with
`cd frontend && npx playwright test e2e/oxdna_job_wizard_paths.spec.js --reporter=list`; it intercepts
job creation and paid-provider calls and removes its generated design. Real oxDNA simulation tests are
heavy and test-session-only.

## Shared surface / PEG handoff update (2026-09-11)

Hard-wall and PEG setup, run and Live writers accept explicit `plane_point_nm`
and `tangent_u` descriptors through `physics/oxdna_surface_geometry.py`; oblique
planes no longer use a dominant-axis position approximation. Offset-only deposition
walls are frozen before moving the probe. Shared rigid transforms retain surface,
pore, graft and coating registration through seed recentering and graphene clearance.

`POST /api/oxdna/peg/namd-seed` is a read-only checkpoint inventory with explicit
DNA/PEG identities, graft references, source hashes and periodic make-whole handling.
Normal NAMD seeding rejects PEG until its target chemistry, mapping and assets are
provided; it must not silently yield DNA-only input. The unwrapped configuration
reader now accepts `n_trailing_extra` to keep DNA indexing correct. Rotated
orthorhombic graphene cells have an explicit geometry adapter; stock solvated-job
creation does not silently rotate a user's existing cell or external fields.
Implementation and remaining scientific/test-session prerequisites are tracked in
[shared surface transforms](../docs/surface_transforms.md).

## Submodel selection UI (2026-11-09)

oxDNA Box and NAMD Box and solvent now offer a job-owned oriented region through
the shared View Volumes editor. Draft selections transfer on normal relaxation /
production creation; later edits persist in `submodel_selection.json` alongside
the job. This is selection-only: Run does not yet apply a mobile/frozen partition.
Native boundary/production experiments are recorded below and in
[simulation_submodel](../docs/simulation_submodel.md); ordinary Run remains whole-model.

### 2026-11-09 — native submodel pilot

User authorized testing central 14 bp of existing `duplex.nadoc`. Reusable isolated
pilot: `experiments/oxdna_submodel/{prepare,build_plugins,run,analyze,check_visual}.py`;
results and reproduction in `docs/simulation_submodel.md`. Headless actual job-sidecar
PUT/GET and real-app box restore/raycast verified. CPU MC2 plugins restrict both
translation and rotation IDs while retaining complete duplex interactions; no engine
installation changes. Downhill-only relaxation preserved 42/42 pairs, mobile RMS
0.1429 nm, exact zero fixed position/orientation drift. Thermal MC retained only 4/14
mobile pairs, so sampling remains unresolved. Ordinary Run remains whole-model.
Old document receipts needed schema-default compatibility (folding_order=None): raw
receipt hashes plus independently replayed structural equality, never snapshot authoring.
The thermal continuation after downhill relaxation retained 8/14 mobile pairs rather
than 4/14 from the seed; still inadequate and not a convergence result. Native evidence
is under `.development-artifacts/oxdna-submodel-duplex-20261109/`. Phase validation:
20,650 FAST tests passed, 90 skipped, existing CPD display-contract failure persisted;
FULL deferred. Browser check and lint passed; no per-test timing violators.

### 2026-11-09 — submodel MD production

Two 1,000,000-step CPU MD continuations completed: local downhill endpoint and
existing duplex job c49058f52282/3_equil. Actual parent now has a persisted oriented
box selecting bp 14–27 in aligned relaxed display coordinates. Its 41 earlier files
are byte-identical. Isolated executable masks both Verlet half-steps and supplies only
28 mobile particles to Brownian thermostat; all 56 fixed poses and momenta remain
exactly invariant. All-mobile control reproduces stock engine exactly with matched
compiler flags. Existing full-relaxation start retained 13–14/14 mobile pairs (final14,
RMS displacement0.185nm); local-start transiently dropped to3 then recovered14 (final
RMS0.638nm). Single-seed exploratory results, not convergence. Outputs/source linkage:
.development-artifacts/oxdna-submodel-production-20261109/. Scripts: build_md.py,
production.py, analyze_md.py under experiments/oxdna_submodel. Normal Run integration
and managed production-child display are still pending; do not imply these experimental
outputs are ordinary managed jobs. Focused4 tests, real-app headless review and lint
passed; source snapshots independently replay. See docs/simulation_submodel.md.

- 2026-11-18: Local CPU VMMC duplex workflow in `oxdna_vmmc.py` / `oxdna_vmmc_runner.py`; wizard toggle mutually exclusive with ramp. Native-pair umbrella tuning → frozen-weight independent replicas → finite-size-corrected histogram analysis, CSV/JSON and explicit inconclusive diagnostics. Scope undamaged complementary linear DNA duplex only; no CPD VMMC validation. Interrupted stages replay whole-stage inputs/seeds; completed stages retained. Native browser/API validation of existing duplex completed all 8 short stages; not a convergence study. See `docs/oxdna_setup.md` and `.development-artifacts/vmmc-development/validation.json`.

- VMMC guide alignment: new production defaults 2e9 steps/replica, output 1e6 trajectory/1e5 energy, moves 0.1/0.2. RNA-specific weights/temperatures are not DNA defaults; short tuning remains unvalidated. Unified and legacy job menus both expose View results. Results include replica curves/conditions/transition counts and new analyses persist pair-count distributions. Old analyses display available fields without migration.

- VMMC compact-box root cause c795362c46bc: earlier maxclust=12 / preserve_topology=true
  mitigation failed again at 22,655,761 sweeps (first failure 8,637,171). Native fresh-pair
  audit reproduced an accepted rotation changing an internal Debye–Hückel energy at
  sweep 1,056,435 because the minimum-image pair vector changed by one box length.
  `tools/oxdna_vmmc/periodic-clusters.patch` rejects image-inconsistent rotations with
  a symmetric geometric predicate; absolute energy discrepancy check retains 1e-4
  tolerance/every10 sweeps. Build installs `-vmmc-v1`; controller requires native
  signature and revisions stage receipts. Incompatible completed stages and suffix
  rerun with old outputs/analysis archived, never mixed. maxclust12 retained;
  preserve_topology=false removes the ineffective displacement mitigation. No changes
  to concentration, salt or force field. Details/reproduction in tools/oxdna_vmmc/README.md
  and .development-artifacts/vmmc-root-cause/. Numerical correctness is not convergence.
  Validation: three independent 2M-sweep fresh-pair native audits passed at 1e-8;
  actual installed engine completed all14 short workflow stages, correctly
  inconclusive. Two compiled predicate tests passed; FAST20,986 passed/90skipped,
  FULL deferred (no dedicated session), lint passed. Corrected user job restarted
  from tuning, first5 stages completed; production still running, not certified
  complete/converged. Event-driven30M observer: .development-artifacts/vmmc-root-cause/watch_production.py;
  check production_validation.json for actual milestone evidence, never assume it exists.

- 2026-11-19 GPU umbrella investigation: experimental CLI `tools/oxdna_umbrella/`
  uses fixed periodic COM-distance MD windows and unbinned WHAM/MBAR at one T,
  with overlap/correlation/block-bootstrap diagnostics. Not integrated into the
  managed wizard; no Tm or CPD validation claimed. Native LTCOMTrap CUDA ignored
  PBC; `gpu-com-periodic.patch` corrects the minimum image and zero-distance guard.
  Candidate engine suffix `-umbrella-v1` remains isolated while benchmarking;
  build script reproduces it and writes a checked library-hash receipt. One-step
  boundary-frame CPU/GPU max velocity error fell from 5.96e-4 to 4.49e-8.
  Two-sided restraint reports double energy: analysis correctly uses one pair
  potential. Compact cells need max_density_multiplier10. MPS helper owns/cleans
  its service; copied source structures are existing native exports only.
  Short bound/unbound-start pilots disagree severely; do not treat their narrow
  bootstrap intervals as convergence. Extended fixed-budget trials and size
  benchmarks are under .development-artifacts/gpu-umbrella/. User authorized
  canceling VMMC c795362c46bc only if a credible improvement is demonstrated.
  Completed evidence: two 12-window pilots (100k equil +500k production/window)
  and two continued campaigns (1M equil +2M production/window). Extended72M MD
  steps finished in433s combined under MPS, but p(bound) at70C was0.817 vs0.107
  for bound/unbound starts (VMMC reference0.709). No credible sampling improvement;
  VMMC remains running. Native MD GPU/CPU loop speedups:16nt0.45x,100nt2.60x,
  404nt20.15x,504nt39.99x. Existing30849-particle DNANM surface job91.90x,
  preserving all original parameters/forces; not a controlled pure-DNA N series.
  The32768-nt upstream DNA1 example failed DNA2 preparation and was excluded.
  `scaling.py` defaults to the four working DNA cases; `scaling_job.py` handles
  existing completed MD jobs. All experimental processes/MPS/scratch directories
  cleaned; retained compact provenance and data under gpu-umbrella/ (summary.json).
  FAST20989 passed/90skipped; focused4 passed; lint and native parity passed;
  FULL deferred because no dedicated session. Current engine symlink unchanged.


### Tangential force law and arrows (2026-11-28)
New/edited Torque setups use `force_law: tangential`, with the separate native
`tangential-drive-v2` CPU/CUDA engine (see tools/oxdna_torque/README.md).
Maintain torque preserves the axial moment only; all forces stay tangent and
net force/transverse moments are not cancelled. Rotation uses projected springs.
Legacy fixtures missing force_law retain their actual historical physics.
Per-frame cyan arrows reconstruct recorded actuator forces; length ratios are
within-frame, not across time. Synthetic records never become molecular updates.
Evidence: .development-artifacts/tangential-drive-20261128/final-app.json and
new-tangent-axis-view.png. New setup radial/axial fractions <2e-16; old extreme
job4c6e48c703ea really had radial fractions0.35–0.85 halfway through its run.
Preview camera was aimed along the axis only in the disposable test session.
73 backend/188 frontend focused checks, CPU probe,36 native CUDA cases pass.
No new production simulation or source structure was created; copies cleaned.

Torque card follow-up: Maintain torque shares the inline checkbox style. The
standalone scalar load/rotation input is retired; edited legacy values become
matching active hold/ramp protocols. UI Run requires an active matching protocol;
`target` remains backend compatibility metadata, not a visible fallback. Historical
single-value jobs are not rewritten. Same-job autosave refresh no longer closes
an open protocol editor. ISSUE-283,165 frontend checks and managed copy app flow.


### 168bp tangential ramp analysis (2026-11-28)
Completed user job b025bea72b88 (20M steps,0→500pNnm,296K,Bussi tau1000,dt.003)
has2000 saved frames. Full-frame read-only analysis is reproducible under
.development-artifacts/6hb-bending-20261128/{analyze.py,report.py,summary.json}.
Anchor particles stay within0.317nm of restraints; large body rotation starts
~380–400pNnm,90deg at391.5. Final rotation7.8 turns; end bp0–20 pairing proxy falls
~98%→60% while interior21–147 stays98.4%. This is end-localized damage/compliance,
not harmonic anchor restraints switching off. Fixed oxDNA topology does not sever
covalent bonds. Pairing uses0.8nm base-site distance, not hbond-energy classification.
Interior centerline moment–curvature response, projected in3D and excluding grip
regions, gives apparent EI~24.1k pNnm² (25–300pNnm fit); window sensitivity19.5–24.1k.
Equivalent persistence5.9µm at296K; Xin2022 simulations5.322/6.558µm are comparable
in scale, not identical designs/conditions. Continuous ramp does NOT establish
rate-independent equilibrium EI, yield strength, or elastic recovery. Need low-load
holds/unloading, repeats/slower ramps and a multi-cross-section grip before using
as an optimization material target. Use centerline curvature, not grip twist,
for bending. No new simulations or authored structures created in this analysis.
Frame-count UI now reads metadata only; per-stage ceil sampling matches lineage.

### Castro comparison campaign (2026-11-28)
- User requested longer seamless 6HB bending tests against local Downloads/Mechanical design of DNA nanostructures.pdf (Castro et al., Nanoscale 2015 DOI10.1039/c4nr07153k). Fig1b/p5914 measured bending Lp1.4µm is primary; cited6HB1.6/1.88µm context. Do not substitute torsional530nm or simulated Xin values. Prior b025 apparent5.904µm is4.22×primary, not a validated equilibrium measurement.
- Native3-command, reopened/replayed, bond-reviewed parts `torsion tests/6HB Castro bending {168,336,504} bp.nadoc`; evidence `.development-artifacts/6hb-castro-20261128/`. 252 anchors (both strands,6helices,bp0..20),12 driven bases atfarend; anchors active inrelax andload, stiffness20. Transversepose throughmeanhelicalaxis atbp20; remember seamless routing extends helices tonegativebp, so axis_start.z isNOTbp0.
- Relax IDs168=`9ee2d7ad407f`,336=`e10025becce0`,504=`07a9ae5b420e`; torque IDs168=`a652feab02ab`,336=`24912005264e`,504=`5dee611caa10`. Allrelaxationscompleted;168torquerunning,othersqueuedatdelivery. Controller user-service `nadoc-castro-6hb-20261128` runs relaxations then torquejobs sequentially throughnormalAPI; stops onfailure/manualstop. Existing unrelatedqueuedjobs untouched. Check status.json/servicebeforeanynewlaunch.
- Protocol0,+half,+full,0,-full,0: peak60/28.1013/18.3471pNnm, ramps2/4/8M, loadedholds10/20/40M, zero holds5/10/20M; total55/110/220M,5500frames each. Bussi1000,296K,dt.003,salt.5M,tangential-onlyMaintainTorque. Longer holdsareinitialsamplingbudgets, NOT proofequilibration. Results pending; analysis plan inexperiment-notes.txt (actualspatialmoment,3Dcurvature,lateholds,drift/autocorrelation,recovery,pairing,excludegrip/transition/tip).
- Browser audit exposed valid snake_case anchorrefs inrelax manifests deduping acrosshelices; efield_math.dedupeAnchors nowcanonicalizesAPIaliasesbeforekeys/glow. Focused162tests pass; appreview verified252anchorsfor allthree specimens. Do not rewrite completedscientificjobinputs fordisplayfixes.

- Automatic read-only analysis service `nadoc-castro-analysis-20261128` waits for these managed jobs and writes `analysis-{bp}/frames.csv`, `summary.json`, `comparison.png`, aggregate `hold-results.json`, and normal Metrics-card results. No results yet atsetup; check `analysis-status.json`. Treat all fits as provisional and review convergence/recovery before accepting numerical closeness.

- First Castro torque (`a652feab02ab`) completed and reviewed: `.development-artifacts/6hb-castro-20261128/analysis-168/review.json`/`review.png`. 5500frames; maxanchor0.277nm, rootpairproximity100%; mature interior99.2%. Initialzero curvature0.0112rad vs laterzero0.0446/0.0442rad, with early pairing change95.9→99.2%; possible ongoing annealing, not proof of cause. Mature ±60pNnm response±0.039rad around latebaseline, latezero recovery difference−0.000359rad. Maturehold apparentEI27251pNnm²,Lp6.668µm; conditional50frameblockbootstrap95%6.075–7.431µm. Previous ramp reanalyzed SAMEbp41–147 gives6.478µm (original5.904 usedbp21–147). Do not claim significant stiffening; both remain~4.8×Castro1.4µm. Holds/window sensitivity and bootstrap exclude model/fixture uncertainty.
- User authorized assessing/updating remaining runs after first result.336bp (`24912005264e`) alreadyrunning, retained.504bp (`5dee611caa10`) queued initialzero hold extended20→40M throughnormalPUT/settings; total240M/6000frames, remainingsegments/load/thermostat unchanged. Frozenconf/design/topology SHAverified unchanged, receipt `baseline-adjustment.json`; jobs.json updated forcontroller. More unloadedsettling is conservative; load-assistedannealing remainsalternative explanation. Bothserialrun andanalysis triggersremainactive.

- Literature review2026-11-28: `.development-artifacts/oxdna-comparison-research-20261128/sources.json` and`assessment.txt`. Chhabra2020 DOI10.1021/acs.jctc.0c00661 identifies idealassembly and oxDNA2duplexstretch~2700pN vs~1200pNexperimental aspossiblebundlebendingbiases. Xin2022 DOI10.1002/smll.202107393 directlyreports6HBoxDNA5.322/6.558µm vsAFM0.49–0.55µm, discussesdefects/surfaceand2D/3Dfactor2—not acompletevalidatedcorrection. Kaufhold/Pfeifer/Castro/DiMichele2022 DOI10.1021/acsnano.1c08999 obtainsgoodcompliantjointangleagreementusingMetaD andmatchedobservable. Kruegeretal2026PNAS DOI10.1073/pnas.2508255123 fitsduplexmechanicaltargetstoexperiment throughdifferentiablereweighting; doesNOTestablishuniversal6HBtransferabilityorupdatedinstalledparameters. Next:matchpassive/loadestimators,exactexperimentaldesign/assay,thencontrolleddefect/calibrationbenchmarks. Noengineparametersorscientificjobsmodifiedforthisresearch.

### Nvidia melting setup (2026-12-07; preparation blocked)

Published base Workspace `Nvidia v8.nadoc` with seed-20261207 random undefined
scaffolds and same-length Corner/Join inserts, plus complementary staples.
22,300 definite bases;10,348/10,348 designed pairs complementary. Native guard
replayed219 commands,5 document operations,1 loadout; topology/poses unchanged.
16 whole scaffold-domain anchors (3 n/V/D/A;2 each I),1,298 particles,default
stiffness1000. Review/request JSON and face-on anchor image are local under
`.development-artifacts/nvidia-melting-setup-20261207/`. Requested thermal
schedule25–85C in5C plateaus; app-default100M steps/plateau,50k frame interval,
0.5M salt inherited from relaxation. User explicitly chose random simulation
sequences instead of fabrication scaffolds. No run started and no job created:
native preparation returned409; completed Corner check reports
`HC Autoscaffold corner atoms need geometry review.` Retain this gate.
Current thermal continuation requires a relaxed parent and the local managed
runner; changing only the execution target does not enable cluster ramps.
Sixteen anchors restrain the selected scaffold regions, not every fragment after
complete dissociation. Source part v7 was not overwritten.

### Simulation loadout discovery and warning synchronization (2026-12-07)
- `core/simulation_loadouts.py` discovers current-project oxDNA/NAMD frozen inputs (local/archive metadata; child jobs may inherit ancestor snapshots). `/design/loadouts/simulations` is read-only and does not reconcile jobs or parse geometry. The Feature Log dropdown adds job-backed options, deduplicated against existing native protected loadouts. Selection materializes through the existing protected branch path.
- Loadout select returns compact geometry, reset/partial feature history, and backend `simulation_freshness` together. Job panels apply receipts when geometry is installed; an epoch rejects stale in-flight job lists. Full feature recovery backfills off the critical path, guarded against branch changes. The complete server/saved construction history remains intact.
- Exact Corner display results now use the persistent display cache, including the compact variant. Cache read timestamps update at most once/minute. Branch gzip level 1 and overlapped outgoing compression/incoming decoding reduce switching cost; publication still uses the existing revision CAS. HTTP select uses direct JSON bytes.
- Legacy frozen wrappers can lack a complete document-operation lineage. Branch selection extracts their explicit metadata transitions without pretending to certify/repair that lineage; `replay`/`verify_document` still reject incomplete provenance.
- Evidence: `.development-artifacts/loadout-fast-switch-20261207/`. Live Nvidia v9 discovery: 3 oxDNA jobs in 89 ms. Final isolated warm full-response timings: Main 0.54 s, protected 0.93–1.11 s; process-first warm-cache switch 1.76 s. Cold native Corner display after provider-cache invalidation remains ~73 s. Strict subsecond end-to-end goal is **not met**. Do not claim full Nvidia viewer validation: UI modules were visibly checked with intercepted transport (36 ms warning removal), while native Nvidia switching was measured separately under 2 GiB/one numerical thread. Full surface rendering was deliberately not requested after the prior OOM.

### Empty-site skips and reported undefined-base warning (2026-12-07)
- User requires every skip to have at least one scaffold or staple domain. `core/skip_occupancy.py` checks inclusive domain intervals (either direction), excluding reference/linker strands. Do NOT test realized nucleotide presence: the skip itself removes that nucleotide.
- Enforced in the common loop/skip applicator, state mutation gate, native candidate/replay occupancy gate, structural admission, validation report, and agent publication audit. Legacy reads/navigation remain possible but do not pass validation. Removal of the last domain while retaining a skip is rejected atomically; explicit orphan removal can still be recorded.
- Read-only inspection of all three open Nvidia v9 Main sessions found the same 18 orphan skips on helices 96–111. Exact oxDNA nucleotide walk reports 0 undefined / 22,378 total bases. Therefore the reported wizard warning is not reproduced by the current models and must not be attributed to those marks without further evidence. No saved/live model or sequence was repaired in this task.
- Regression groups: 109 and 116 tests passed (overlapping selections), including manual/generated insertion rejection, reverse/inclusive/single-track coverage, reference/linker exclusion, domain gaps, transactional rollback, HTTP 422, generic native replay output rejection, publication rejection, and explicit recorded removal. Evidence: `.development-artifacts/skip-occupancy-20261207/`.

### Orphan skip origin and producer correction (2026-12-08)
- Replayed Nvidia v9's native inputs: F26 ends with zero orphan skips; F27 (`corner`, 90° at bp 292, operation `d3abcb15428c4f99b8681db834d3a157`) creates exactly the 18 reported orphan sites. Corner copied the complete input helix skip list to both incoming and outgoing helices after splitting the strand domains. The valid periodic marks came from the preceding Sweep, not empty-site clicks.
- `corner_build.build_corner` now removes negative marks outside resultant domain coverage on just the selected/output helices before acceptance. `part_bevel_commands.build` does likewise after cutting strands. `skip_occupancy.prune_cut_skips` never cleans unrelated invalid helices. General invariant gates remain active.
- Correction to the prior coverage rule: reference scaffold/staple DNA still has displayed strand domains and therefore owns its skip sites. Excluding it made the existing `strands-reference` routing-isolation workflow fail during replay. Linkers still do not count as scaffold/staple coverage; actual empty intervals still fail.
- Full corrected replay: 229 native commands, 79 feature rows; zero orphan skips at every accepted step; 0 undefined of 22,378 bases. Construction-field differences from current v9 are only the removed 18 helix skip marks (presentation fields excluded); strands, sequences, axes, deformations and connections match.
- 50 focused tests pass: new cut/ownership tests plus existing Corner/Bevel tests. Both Bevel cut directions retain occupied nucleotide positions exactly (1e-9 tolerance); saved/reopened test parts independently replay. No topology/phase constants changed.
- New v10 attempt via native `part_recipe_edit.regenerate` stopped at command 102 because recovery encoding exceeded the existing 8,000,000-byte cumulative allowance. This is separate from process replay (which succeeds). No guard was changed, no v10 file was written, and the user's v9/live sessions remain unchanged. Evidence: `.development-artifacts/skip-origin-20261208/` (origin trace, full replay, regression log, blocked publication attempt).


### Nvidia recovery-cache blocker resolved (2026-12-08)
Native history regeneration now completes all 229 commands / 79 rows with zero
orphan skips: optional checkpoints occupy 5.13 MB, rather than exhausting an
8 MB cumulative serialization allowance. Backend reopened-tip restore measured
52 ms; independent small-model replay and zero-cache browser navigation tested.
Existing Nvidia v9 and jobs were not changed; v10 publication has not been
retried. Policy/evidence: `docs/performance/recovery_checkpoints.md` and
`.development-artifacts/recovery-checkpoints-20261208/`.

### Nvidia V10 undefined diagnosis (2026-12-08)
Read-only live inspection: session d6b18183d23d4e639da12366c3a1f5ea has
78 features and 204 literal N bases on one 2,389-base strand after deletion of
F78 Assign scaffold sequence. Exact oxDNA walk counts 204/22,378 undefined.
Three other open V10 sessions have zero undefined bases. No source was changed.
Actual Undefined toggle clicks in a fresh browser show red markers in Full;
restored camera is tightly cropped. Fitted face-on view locates them on n.
Switching the renderer to cylinder LOD and toggling again reproduces zero glows:
362 candidate entries, zero visible candidates. createGlowLayer filters by
isVisibleInstance(backbone mesh); hidden Full beads suppress diagnostic markers
even while cylinders show the molecule. Surface/atom views use the same hidden
backbone dependency but were not separately exercised. A second defect in
computeUndefinedEntries keys ordinary N positions by helix:bp only, highlighting
the assigned opposite strand too (362 candidates for 204 actual unknowns).
These are diagnosed, not repaired. Evidence/screenshots/scripts under
`.development-artifacts/nvidia-v10-undefined-20261208/`. Browser requests blocked
all design writes, autosave disabled; temporary browser profiles cleaned on close.

### Nvidia V10 wizard audit (2026-12-09)
Current six V10 sessions report complete scaffold/staple sequences. The saved
source exactly matches job fa86ee2221b1's captured design: 60 feature entries,
22,058 nucleotides in its prepared topology, 329 strands. Its RTX 4090 RunPod
allocation failed before any of three stages started; no pod id was recorded.
The older 204-undefined-base diagnosis is historical, not this attempt's cause.
Global stock is not checked against selected volume location; remote Create job
also submits immediately. Capacity exceptions become failed/read-only jobs,
preventing hardware edits despite no execution. Preparation failures separately
return truthy failed records that the wizard treats as success. See ISSUE-349 in
issues_ledger.md. Audit made no molecular/job/provider changes. Focused tests
remained blocked on HC3's shared validation lock.

### oxDNA create/submit workflow correction (2026-12-09; validation pending)
UI creation always prepares without starting. Remote prepared jobs use Submit to
RunPod/Alpine/Delta; local jobs use Run. Failed preparation records stay in the
wizard with their error and retry. Remote allocation failure returns to queued
with a visible error; old RunPod no-host failures are editable before any receipt
or stage start. RunPod Stop cancels its remote task. Execution receipts freeze
inputs. Availability uses provider per-datacenter stock for the selected volume
and container CUDA versions; Submit refreshes capacity and checks the saved price.
Creation remains possible while capacity is unavailable. Production creation no
longer prompts about concurrent execution or stops Live; remote submits do not
check local GPU concurrency. Explicit API autostart remains supported; default is
false. ISSUE-349 remains unverified: static checks passed, but HC3 holds the shared
validation lock. No live jobs or structures changed in this correction.

Explicit Recheck bypasses the shared stock cache. Creation and submission carry
distinct markers so cluster polling does not interrupt creation. Provider
allocation uncertainty stays frozen with a visible message; known capacity
refusal clears uncertainty and permits retry. Backend focused test invocation
also timed out waiting for the same lock before execution. Final focused Ruff,
JavaScript syntax and diff checks passed; browser/smoke remain unrun.

### Submission interruption follow-up (2026-12-09)
User job b6b3f6e1c9c3's generic interruption error masked a recorded Alpine
physics-corrections=v3 check failure (16:14:50 local operation log). Installer
and check both require v3. Remote update remains outstanding. Submission now
registers ownership before preparing is saved; keys resolve workspace aliases;
orphan detection reloads under the registration lock before changing status,
preserving newer worker errors and scheduler receipts. Engine checks precede
upload. Focused race/error tests added; Ruff/diff checks passed, suite blocked
by HC3 lock. No source/job mutation or remote build/submission performed.

## oxDNA engine maintenance — December 9, 2026

User authorized all configured oxDNA installations. Alpine build `37357724`
and Delta build `25145974` completed with physics v3, rigid-body Bussi v1 and
CUDA RNG v1; oxDNA and DNAnalysis startup checks passed. Existing
`oxdna-adaptive/install` paths now point to isolated `oxdna-physics-v3-20261209`
installs; Alpine's old install is retained as `install.pre-20261209`.
Delta CUDA 12.9 failed in CCCL headers (also with explicit C++17); CUDA 13.2
succeeded. Delta oxDNA build/submission defaults now use CUDA 13.2; its A100
driver 595.71.05 passed cudaGetDeviceCount. Local managed oxDNA and RunPod's
cached sm89 build already carry the required fixes. RunPod inspected via S3,
without renting a pod; no new runtime check there. No simulation submitted.
Evidence: `.development-artifacts/engine-updates-20261209/` (logs, checksums,
receipts, source revision and patch hashes). Ruff/diff checks passed; focused
pytest blocked by the HC3 validation lock. The earlier missing-Alpine-engine
blocker is resolved; wizard/submission regression debt remains separate.

## Nvidia v10 Alpine submission — December 9, 2026

Fixed oxDNA scheduler scripts to request `--nodes=1 --ntasks=1` and preserve
the saved GPU/MIG `gres_type` when resolving resources. Retry clears obsolete
submission errors before publishing its new preparing state. The UI now
distinguishes prepared, submitting and scheduler-confirmed queued jobs, and
refreshes the cluster receipt without requiring reselection.

User explicitly authorized bounded browser/focused-test coexistence with HC3;
checks used 2 GiB systemd scopes. Final focused results: 21 backend lifecycle
tests and 7 frontend workflow tests passed; Ruff and diff checks passed.
Through the live app, clicked Submit to Alpine for existing Nvidia v10 job
`b6b3f6e1c9c3`. Scheduler receipt `37361462` was confirmed independently by
`squeue` and `scontrol`: initially PENDING (Priority), then RUNNING on
`c3gpu-e5-u13`, stage `1_mc_relax`. Request: ah200, one node/task, four CPU
cores, 16 GB RAM, `gpu:h200_3g.71gb:1`, two-hour limit.

Inspected the actual browser screenshot: running job, Stop Run, selected MIG
and Slurm 37361462 visible; prior error absent. Evidence is retained in
`.development-artifacts/nvidia-v10-alpine-submit-20261209/`. No new document
IDs or session directories were created; browser closed. The authorized real
job remains running. This verifies submission/start, not simulation completion.

## Submission regression coverage and publication — December 9, 2026

Reviewed all scheduler writers: NAMD and remote engine/preparation builders
already request nodes explicitly; the oxDNA fix is shared by all cluster jobs.
Added preflight rejection and lost-receipt regressions: rejected allocations
remain editable, uncertain receipts forbid duplicate submission. Final focused
checks passed: 70 backend tests, 84 frontend tests, two isolated Chromium wizard
progress/retry checks. The latter loads production modules/styles without app
startup and writes no documents, structures or jobs. Live Alpine submission and
receipt were already verified in-app. No additional simulation was submitted.
