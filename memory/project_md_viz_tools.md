---
type: project
status: active
authority: canonical
review_after: 2026-10-01
---

# MD visualization tools

## Topic navigation and current boundaries

Reorganized October 17, 2026. Read the retained contracts here, then only the
matching detail below. Dated results and old handoffs are not new verification
or authorization; current user instructions and `CLAUDE.md` take precedence.

Open work: consolidate duplicate trajectory/display mappings only when a concrete caller is touched, with integration coverage. Keep one shared display affine, frozen job topology, explicit atomistic mapping errors and job-owned visualization. Current-state details below include the October 12 periodic-image correction and September renderer/analysis work.

Canonical state for Display MD, trajectory playback, RMSF/flexibility maps, solvent/ion/box
overlays, alignment, and atomistic/surface representations. Detailed incident history is in
[the archive](project_md_viz_tools_archive.md).

## Current state

- Gerling extra-T loading stall (2026-12-09): `_dcd_first_step` used
  `DCDReader(...)[0].time` to sort every segment, despite its header-only contract.
  The reader eagerly loads coordinates at construction and again at indexing.
  Repeated requests for this 7,561,135-atom relaxation performed gigabytes of
  unnecessary I/O on the API event loop, delaying trajectory and Display MD.
  Normal fixed-record DCDs now use `read_layout().first_ps`; compact packages and
  unsupported-format fallbacks retain their prior behavior. Real metadata request
  completed in 10 ms; 630 raw / 42 interval-20 frames unchanged. Fourteen focused
  segment tests pass, including no-coordinate-read and fallback regressions.
  `gerling_md_loading.spec.js` passed against the actual archived job `3ec95fb07c6b`
  in Full: 42 frames / 21 stages, Display MD frame 30/30 with 17,115 positions,
  no page errors. First cold Display MD topology parsing remains expensive (~80 s
  in the browser check); this does not replace its Universe loader. Browser check
  used `NADOC_PRECOMPUTE_WORKER=1` to suppress unrelated background analyses.
  No authored design or simulation output was changed.

- Nanopore ion controls (2026-12-03): paths/vector switches retain their pending
  shared request, including switches during average-representation application.
  Progress accepts the shared flex reader's `backfill` stage instead of appearing
  stalled while averaging. Saved trajectories and analysis sampling are unchanged.
  Regression coverage: `md_ion_paths_controls.test.js`,
  `md_ion_paths_progress.test.js`, and `namd_ion_controls.spec.js`.

- UV analysis acceleration and frame settings (2026-11-30): streaming PSF
  metadata + raw reactive-prefix reads/cache replace solvent-wide loading for
  PSF/DCD jobs; original geometry and per-frame SQLite commits remain unchanged.
  Construct4 P1 final 200 frames: cold full-reader reference 17.94 s, prefix 3.70 s,
  compact cache 0.562 s; all sites/pair statistics exactly match. Shared flex-popup
  gear selects production Start/End/Interval, preserving the all-production default;
  selections key results/cursors/progress separately, full range reuses old caches.
  18 backend and nine frontend tests pass; UV browser flow includes the popup,
  cancellation, request selection and narrow viewport. See
  `docs/performance/construct4_uv_2026-11-30.md` and `docs/uv_crosslinking_analysis.md`.

- Persistent raw MD prefix cache (2026-11-30): normal playback contexts now cache
  exact float32 DCD prefixes/float64 boxes under each job's `analysis_cache/dna_prefix`.
  Partial blocks ≤32 frames/8 MiB, disk cap 512 MiB, atomic merges, source identity
  invalidation and corruption/space fallback; existing background preparation fills
  it opportunistically. Flex uses bounded read-ahead with same-frame reuse.
  Construct4 P1 final 200 frames: cold full worker 3.427 → 0.301 s after cache
  creation (3.483 s once); warm 0.264 → 0.280 s. Python outputs are exactly equal.
  Forty focused tests pass. No full-trajectory scan or native-worker activation.
  See `docs/performance/construct4_flex_io_2026-11-30.md` for methodology/limits.

- Compiled flex benchmark (2026-11-30): isolated C++/LAPACK pose-first PBC
  executable in `native/trajectory_flex/`, not enabled in application dispatch.
  Construct4 Alpine P1 `d115818897b3`, final 200/10,000 frames: cached full
  worker 269 → 197 ms (1.36×), RMSF difference ≤1.29e-13 nm. Initial observed
  read was 93% disk I/O; warm timings must not be called cold-loading speedups.
  Ten focused tests pass. See `docs/performance/construct4_native_flex_2026-11-30.md`.

- Flex-map admission and settings (2026-11-28): interactive MD analysis advertises
  foreground demand before waiting for the exclusive activity slot, allowing
  unattended trajectory precomputation to yield. Previously a request could wait
  indefinitely while its demand lease was only created inside the unstarted worker.
  Queue status now explains the wait instead of displaying generic 0% loading.
  The frame settings popup uses shared modal/input/button classes and design tokens.
  Construct4_Ext[1-1]_2xT production (November 23, 13:39 MST) was observed queued
  behind 24hb_2xT background metrics, not reading its own trajectory. Default
  selection remains the final 200 of 10,000 frames; molecular inputs are unchanged.
  Actual API calculation completed in 64.7 s (104 mapped bases), cached repeat
  in 8 ms. Twenty backend and eleven frontend focused tests pass. Isolated app
  browser review covers shared styling, centering at 1280×900 and 360×480, Apply,
  Cancel and Escape; backend calls were blocked during the popup review. Evidence:
  `.development-artifacts/flex-map-20261128/`.

- Shared oxDNA periodic display reconstruction (2026-11-27): verify covalent
  image continuity before Kabsch/translation alignment. Designed WC contact
  cycles that tear a strand trigger covalent-component placement, preserving
  explicit gold grafts, insertion keys and real strain. This covers final/live
  display, trajectory, atomistic/surface and analysis callers; raw simulation
  coordinates and topology are unchanged. Cache version 3 invalidates derived
  positions from the former traversal. Torque 3 (`b88ff63099af`) audit: 50/600
  torn frames before, 0/600 after, 13,598 bonds matched to native topology.
  93 focused tests pass; exact-frame playback and completed-job display verified
  in the app, with source unchanged and temporary session cleaned. Evidence: `.development-artifacts/torsion-wrapping-20261127/`.
  `main.js` LOC Δ: 0.

- oxDNA visualization setup (2026-11-27): strain settings are hidden until Strain
  map is selected. A single View trajectory reveals interval, Load job chain
  (off by default), and Load/Cancel. Selection and setting changes never fetch
  frames; explicit Load applies the interval to either scope. Cancellation aborts
  metadata and coordinate requests, clears progress and ignores late results.
  Shared LAMMPS controls retain explicit loading; temperature jobs retain selected
  thermal stages by default and honor an explicit chain request. Focused UI,
  display, transport and VR-adapter tests pass. Real completed-job checks cover
  no implicit loads, cancellation of both in-flight requests, retry, job/chain
  interval loading and option visibility. Evidence:
  `.development-artifacts/trajectory-options-20261127/`. `main.js` LOC Δ: 0.

- Torque metrics Display (2026-11-27) opens a shared modal with a larger plot,
  failure indicators, stiffness fit and Export. Generate/Export remain in the
  sidebar; changing jobs closes the previous popup. Nine focused torque UI tests
  pass; actual completed-job display, dismissal, CSV export and selection changes
  verified in the app, including PNG export of the selected trace. Evidence: `.development-artifacts/tangential-wheel-20261127/`.
  `main.js` LOC Δ: 0.

- oxDNA strain maps (2026-11-27): insertion copies now retain their actual bonds,
  coordinates and scalar values. Raw minimum-image site distances supply strain;
  covalent-only unwrapping recovers display frames torn by assumed WC edges.
  Over time → Auto selects sampled signed peak magnitude for torsion jobs and
  signed mean for ordinary runs. Both use mean display geometry; the legend,
  status and export title identify aggregation. Flexible segment beads, slabs and
  tubes share the active per-nucleotide scalar map instead of remaining magenta;
  unmeasured/filter-excluded sites retain native colors. See [definitions](../docs/oxdna_strain_maps.md).

- Occupancy clouds archived (2026-11-22): removed from both engine cards, startup,
  saved-scope handling and API registration. Historical algorithms and tests remain
  archived; see [archive record](../docs/archived/occupancy_clouds.md).

- 2-base maps (2026-11-22): the bottom of the NAMD Metrics card captures the current
  or next single-base selection in two slots. Generate measures all selected-job
  production frames with a percentage bar; Show offers four dropdown-selected
  maps in a 2×2 grid (two position/two rotation defaults) from all 15 pairs of
  x/y/z displacement and rotation-
  vector components in base 1’s ring-centroid frame. Help lives in tooltips.
  Inline Generate/Show/Export use the standard PNG/CSV export dialog; PNG follows
  the current four maps, CSV includes all six measured coordinates.
  Export-aware mapping and triclinic minimum-image geometry are read-only; complete
  results are fingerprint-cached with the job. See [definitions](../docs/two_base_maps.md).

- UV crosslinking analysis (2026-11-22): the NAMD card replaces the separate
  photoproduct and designed-weld options with one native-position false-color map.
  Intra/interstrand filters default on; T–T-only defaults off. All canonical DNA
  pyrimidines share an explicitly exploratory geometry-window occupancy, not a
  calibrated CT/TC/CC KIMMDY rate. Each base uses its strongest visible pair;
  filtering does not renormalize the scale or reread trajectories. The flex scale
  controls palette/range, preserved through representation changes. Job-owned
  SQLite checkpoints commit each frame and its sufficient statistics atomically;
  interrupted requests resume and complete caches avoid PSF/DCD parsing. Export
  residue threading fixes the old terminal-extension offset. See
  [the contract](../docs/uv_crosslinking_analysis.md). UV browser checks cover
  native positions, filters, scales, cancellation and reload; unit checks cover
  persistence, resume, PBC, chemistry, mapping and request ownership. Explanations
  are hover tooltips on the UV option and Metrics header; the compact UV view
  omits candidate counts and pair details.

- Display MD measured slabs (2026-11-13): live WebSocket frames now reuse
  `md_base_frames` for ring centroids, plane normals, and named in-plane directions,
  including crossover inserts and O5'-anchored termini. `md_panel` preserves the
  `measured_base` marker; missing rings retain coarse fallback. Reset the cached ring
  layout on each load. Atomistic and Full use the same active design alignment
  reference (generated-model P sites had introduced a small representation-dependent
  offset). This is display-only; no design atoms or saved simulation inputs change.
  Read-only R1 local check: 2hb_2xT, August 5 2026 18:52 MDT, final available MGHH p50
  frame 29, all 98 centers within 9.2e-9 nm and plane normals within 7.5e-6 degrees
  of the real atomistic WebSocket reply. Browser replay verifies all 98 rendered
  slab centers one-to-one within 1e-5 nm and plane angles within .01 degrees.
  Evidence/reproduction scripts: `.development-artifacts/slab-audit/`; optional
  local app audit: `NADOC_SLAB_AUDIT=1` with `playwright.md-slab.config.js` (provide
  a temporary SCRYWRITE_TEST_WORKSPACE and clean it up after the run).
  Inspected `app/.../r1-base-closeup.png`; first overview retained separately because
  its bases were too small for visual review. Browser run uses real backend-recorded
  transport replies, not a live user session. Source file hash unchanged, temporary
  workspace removed and port5293 bridge credentials absent after both app runs.
  Checks: 5 measured-frame tests, 28 final WebSocket tests, 10,463 frontend tests
  (one skipped), lint; initial `test-smart` FAST passed 20,847 (90 skipped), FULL
  deferred because no test-dedicated session was open. The alignment-reference
  follow-up was checked by the final focused WebSocket run and real-run audit.

- Multi-overlay simulation refresh (2026-11-12): layers rebuild together on physical
  coordinate/scalar changes and retain the previous complete scenes while loading.
  Representation switching awaits job-owned heavy coordinates and Display MD's
  applied frame, including atom-to-CG wire reloads. Beads and Surface are enabled
  during simulation; Hull/Cylinders remain reference-only and temporarily use Full
  in existing overlay layers. Surface uses exact job meshes when available and
  the existing nucleotide-frame skinning for displays without a surface endpoint.
  Camera/separation follow display positions without resetting the camera on frames.
  `multi_overlay_simulation.spec.js` covers all nine supported styles, oxDNA live/
  relaxed/trajectory, Display MD, frame changes and Off restoration using intercepted
  simulation responses and a read-only duplex. Screenshots were inspected under
  `.development-artifacts/multi-overlay-app/`; the source hash stayed unchanged and
  temporary workspaces were removed. Full frontend suite: 10,462 passed, one skipped;
  final focused checks: 90 passed. Earlier browser attempts retained separately
  document binary-fixture and pre-navigation WebSocket-interception corrections.

- P1 local unpaired-base imaging correction (2026-12-02): job `0d96d961b549`,
  raw indices2100–2150, especially2126. `snap_mask` previously restored two
  unpaired phosphate rows after the rest of their strands moved one cell,
  creating up to4.975nm backbone steps. Eligible anchors now vote for one integer
  lattice shift per connected strand; all its rows follow it, including unpaired
  bases. Entirely unanchored strands remain unchanged. Python/C++ implementations
  agree; all51 recorded frames retain the intact assembly and every intra-strand
  vector, maximum step0.780nm. Derived trajectory cache version5 invalidates old
  displayed/analysis positions; already-loaded browser playback needs reloading.
  Real-coordinate regression fixture: `md_p1_local_unpaired_images.json`.
  Validation:116 focused backend/native/cache tests and real-job Full playback
  (94 displayed backbone positions match committed raw frame2126 within0.0001nm).
  Browser checks must dispatch slider change/release after input: input alone
  intentionally leaves drag-preview geometry visible.
  Evidence: `.development-artifacts/p1-wrapping-20261202/`; source DCD/topology
  unchanged, no authored structures. This also corrects the older comments that
  described preserving unpaired rows independently of their connected strand.

- P1 RunPod periodic-image correction (2026-10-12): shared reassembly includes
  the intact, sequentially unwrapped assembly as a scored candidate and rounds
  strand-median lattice indices before scaling. Previously the circular-centroid
  pose could split an already intact 2HB across images; even-length ties could
  move strands by half a cell. Analysis/playback contexts now pass exact PSF
  segment IDs, including cached lightweight tables (version 5). On all 1,226
  frames of `7d5937e569c6`, mean phosphate RMSF is 1.038 → 0.288 nm and maximum
  design RMSD 2.886 → 0.870 nm. Integer shifts and within-strand displacements
  compare exactly; source data/topology unchanged. Reload/regenerate browser
  results computed before this fix. See `docs/audits/vr_palette_pbc_20261012.md`.

- Figure quality probe control (2026-09-26): the temporary eight-iteration
  comparison has been removed. Figure quality starts at 0.14 nm with an enabled
  probe slider; standard and figure presets remember independent radius values.
  Figure-quality regeneration happens on slider release. Native JSON/binary and
  simulation figure surfaces honor the chosen probe. Four smoothing iterations
  remain the default; grid resolution and atom geometry are unchanged.

- Active audit completed (2026-09-26, final batch): solvent matrices use the exact
  shared direct writers and upload only active instances; periodic images upload
  only changed Float32 position/color channels. Ball-and-stick water updates
  measured 2.05–2.73× faster (20k/100k waters). Unchanged protein trace refreshes
  reuse geometry while refreshing picking/centroid metadata; primitive snapshots
  detect in-place edits. Both part and assembly renderers share this factory.
  Trace-only synthetic refreshes measured 91–114× faster; cheap box/ovoid rebuilds
  remain unchanged after measurement rejected their cache. No particle sampling,
  tessellation or surface fidelity reduction. Evidence:
  `docs/audits/remaining_visualization_20260926/README.md`.

- Surface generation (2026-09-26, batch 4): object/cloud occupancy stamps the
  exact discrete spherical stencil with bounded NumPy scatter batches, avoiding
  full-volume scans per radius. Split surfaces group atoms once without changing
  strand/atom order; object-path nucleotide keys are resolved once per atom.
  Grid origins, radii, probe closing, marching cubes, smoothing and ownership
  remain unchanged. CUDA stencil closing is enabled by default when CUDA-enabled
  PyTorch is installed. Backend lifespan awaits a synthetic closing warm-up before
  accepting requests (import/context/convolution startup). Small workloads, memory
  limits and CUDA errors retain SciPy fallback; `NADOC_SURFACE_GPU=0` is a diagnostic
  CPU override. No enable flag is needed.
  The standard preset is a CG envelope; the beautiful design
  preset uses independent atomistic strand shells, while beautiful simulation
  frames currently use a fused shell. Neither is an analytical Connolly surface,
  and independent shells do not guarantee physical solvent gaps.
  Paired real-design checks preserve every vertex/face/identity: beautiful CPU
  generation improves 4.3–5.0×; warm CUDA reaches 7.2–8.7× versus the
  original path. Standard mode improves 1.17–1.25×. App preset toggles and original
  binary payload parity passed; all 28 new tests passed in the FULL suite (9,747 passed overall, 13 baseline
  failures unchanged). Default-on startup and app checks also passed.
  See [surface generation audit and external-method comparison](../docs/audits/surface_generation_20260926/README.md).

- [Current state — continued detail](details/project_md_viz_tools/01-current-state.md)

- [Current state — continued detail](details/project_md_viz_tools/01-current-state.md)

## Binding invariants

- Simulation-job selection and visualization ownership are separate. Deselecting leaves the active
  visualization intact. In the NAMD tab, selecting a different job retargets Display MD to that
  job's latest frame and recomputes an active flexibility map for that job; an
  active trajectory is instead turned Off because scrub/playback state must never cross job identity.
  Other queued/terminal-job inspection does not implicitly replace visualization run controls.
- The display affine is computed once by the coordinate path and handed to every overlay; never
  re-derive alignment independently for solvent or the box.
- Analyze the job's frozen topology, not whichever design is currently open.
- A binary header must describe exactly the blocks written. Test every on/off combination.
- Frame-varying solvent membership is capacity-allocated and snapped, never interpolated by index.
- The ion legend and renderer must describe the same species source.
- Atomistic mapping failures return the specific missing-artifact/mismatch reason.

## Open work

- Continue consolidating duplicated trajectory/display mapping paths when a concrete caller is
  touched, with an integration test through that caller.

## Verification

Run focused frontend/backend tests and exercise the affected representation in the app. Solvent,
alignment, and overlay changes require visual comparison on a representative completed job.

<a id="p5-loading-performance-audit-2026-09-15"></a>
- [P5 loading performance audit (2026-09-15)](details/project_md_viz_tools/02-p5-loading-performance-audit-2026-09-15.md#p5-loading-performance-audit-2026-09-15)

- 2026-11-28 ISSUE-280: unattended trajectory precompute explicitly diagnoses
  missing `load_segid_chain_map` before DNA RMSF. Source-stamped
  `analysis_cache/unavailable.json` suppresses repeated scheduling/worker calls;
  changed inputs invalidate it, a repaired mapping resumes normally. PEG-only
  qualification94d4b96fd8d7 was retrying every60s with missing-map tracebacks.
  No fake mapping or raw job edits; other exceptions still surface. 37 focused
  tests + actual affected-job double-prepare/reschedule verified. Evidence:
  `.development-artifacts/precompute-mapping-20261128/verification.json`.

- 2026-11-29 startup/welcome error flood: six valid NAMD submodels repeatedly
  failed full-design residue coverage during idle trajectory precompute. Playback
  now restricts the residue identity map using the frozen package `submodel.json`
  receipt, validates complete source coverage and exact retained PSF identities,
  and keys both playback and persistent analysis caches on the mapping receipts.
  It never uses the mutable UI selection or changes the saved design/PSF.
  `ResidueMappingError` diagnoses incompatible inputs once via the existing
  source-stamped unavailable marker; unrelated exceptions remain visible.
  All six real packages passed table construction. Live welcome check reported
  no browser errors, failed requests or mutations. Compact evidence:
  `.development-artifacts/startup-errors/`.

- 2026-11-29 follow-up audit: shared `md_package_mapping.py` now governs
  playback, live Universe display, fast/legacy metrics and NAMD visibility.
  Removed the membership atomistic-rebuild fallback; invalid retained topology
  cannot fall through to PDB mapping. Live reference cache keys include segment
  mappings. Differential metrics restrict the analytic reference to retained
  residues and reject single-helix bundle metrics. Submodel-only cache coverage
  revision upgrades old results without invalidating full-model preparation.
  Six real packages (including two production children) passed exact membership,
  playback/metrics order agreement and two-frame RMSF, with design/PSF/PDB/receipt
  hashes unchanged; three live membership endpoints returned HTTP 200.
  Evidence: `.development-artifacts/submodel-contract-audit/results.json`.
