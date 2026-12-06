# Corner cold-load performance — November 27, 2026

**The requested five-second cold-generation target remains unmet.** Exact
optimizations reduce the measured full posed-plus-straight calculation from
43.94 seconds to 20.6–22.3 seconds serially; bounded parallel projection reduces
it further to **13.40 seconds**. The subsequent compiled stamping/exclusion/
bookkeeping pass measures **13.21 seconds** from the isolated staged source
(14.24 seconds including imports and setup). This small timing difference is
within plausible run-to-run variation; it is not evidence of a large additional
end-to-end speedup.
A subsequent shared-worktree run measured 15.26 s (16.31 s including setup),
underscoring that these single-run timings vary with runtime/system conditions.
These are backend measurements, not complete
browser-open times. No iteration limit, tolerance, phase constant, approved
geometry fixture, feature history, or saved design was changed.

## Persistent display reuse — November 28, 2026

Ordinary full `/design/geometry` responses and full embedded mutation responses
now persist their exact derived display payloads in the local NADOC cache
(`display-results.sqlite3`). The first completed calculation writes automatically;
Save is not required. Later identical requests, including after a server restart,
return those results without axes generation, nucleotide reconstruction or Corner
workers. Posed and straight results are retained together where the response
contains both. Partial updates retain their existing scoped calculation path.

The key includes request options, current design inputs and Corner seam ownership.
Document identity, title, recovery history and loadout bookkeeping do not force
recalculation. Physical references and presentation state remain conservatively
included. Core source, bundled data, API providers and the dependency lock file
version the cache automatically across server restarts. Changed geometry or
providers require a new calculation; newly copied clusters are new inputs.

This is disposable local display data, not a portable `.nadoc` field, saved
molecular override, construction command or verification certificate. It does not
change design serialization, independent process replay, publication gates,
export or simulation providers. Validation and source audits remain uncached.
It does not introduce background molecular recomputation or automatic repairs.
Copying a part to another computer requires its first local calculation there.

Storage is limited to 256 entries / 512 MiB of compressed payloads, with a 64 MiB
uncompressed limit per response. SQLite reuses evicted pages. Entries use JSON,
bounded decompression and payload checksums; a missing, obsolete, corrupt,
oversize or unavailable cache falls back to canonical calculation. Results are
returned as independent objects. `NADOC_DISPLAY_CACHE_DIR` overrides local storage;
pytest disables persistence unless a test explicitly supplies isolated storage.
`X-NADOC-Display-Cache` exposes hit/stored/partial/disabled status on geometry GETs.

Verification: 11 focused backend tests pass, including exact real-Corner output,
fresh-interpreter retrieval, input/provider invalidation, partial-response
isolation, cache corruption/storage limits and native-load position preservation.
The isolated browser reopen test passes with identical displayed geometry/axes:
`corner_test.nadoc` first open 48.53 s, cached open 10.70 s. These are complete
client import/synchronization timings in software-rendered Chromium, not a
subsecond claim. No Corner reconstruction occurs on the hit; remaining loading,
transport and renderer costs are not individually profiled by this test. All
browser scratch artifacts were removed and absence verified. Production
`main.js` task delta is zero. No simulation or broad regression suite ran.

## Reproduction and scope

December 5 cache audit: a real exclusive SQLite writer reproduces initialization
failure after the existing 100 ms wait. Failed initialization now closes its
connection before propagating to the native-display fallback. A regression retains
the failed handle to verify closure, then releases the writer and verifies fresh
initialization succeeds. This fixes resource cleanup, not all concurrent-cache
contention; ISSUE-311 remains open. Eight non-slow cache checks pass, including
fresh-process reuse, invalidation, partial requests and corrupt/read-only fallback.
No timeout, geometry provider, stored design or cache-authority boundary changed.

```bash
just validate-safe .venv/bin/python -m scripts.benchmark_corner_load workspace/corner_test.nadoc
just validate-safe .venv/bin/python -m scripts.benchmark_corner_load workspace/corner_test.nadoc --parallel
just validate-safe .venv/bin/python -m scripts.benchmark_corner_load workspace/corner_test.nadoc --iteration-study
```

The benchmark reads an existing part, retains its complete authoring state,
generates derived display data in memory, verifies source immutability, and
writes only measurements to stdout. Each invocation is a fresh process with
empty geometry, atomistic, projection, numerical-fit, and dependency caches.
Numba's machine-code disk cache is permitted. First-ever compilation costs are
additional and are included if those binaries are absent; they are not covered
by a sub-five-second claim. Application imports are measured separately.

Measured source SHA-256:
`b792593239464371350a354b0ce79b6b4d98feafb6bbb3733e3153dfd45bb34c`.
It contains 6,276 routed nucleotides, 36 Corner seams, and 100 inserted bases.
The file-opening client waits for geometry after the initial import, while its
popup still describes reading/migration/validation. The geometry route generates
both posed and straight views.

| Stage | Original, unprofiled | Optimized, unprofiled |
| --- | ---: | ---: |
| Posed | 26.02 s | 13.07 s |
| Straight | 17.93 s | 9.21 s |
| Combined | 43.94 s | 22.28 s |

A separate paired equivalence check measured the optimized calculation at
20.59 seconds and the captured original closure/placement at 38.42 seconds.
That original-side check retained the separately verified seed batching, so it
is an equality oracle, not a second untouched performance baseline. Both complete
display outputs compared exactly. Timings are individual runs on the development
machine, not a cross-platform latency guarantee.

## Implemented optimizations

- File-load geometry now prepares posed and straight Corner projections in two
  disposable processes, each with one numerical thread. The existing display
  providers consume those exact projections. Cold display requests serialize
  their worker pairs; warm requests spawn nothing. Transport/time-budget failures
  fall back to the local provider. Partial and physical-reference paths retain
  their existing behavior.
- Vectorize clash spatial-cell calculation, preserving atom order, cell ranks,
  exclusions, exact distances and capped report order.
- Compile duplex template stamping for Corner builds while retaining each
  original matrix-vector product. Cache immutable local template arrays, rather
  than allocating one array per atom. Atom objects and full environmental
  geometry remain present; this does not substitute a sparse molecular model.
- Check one/two-bond exclusions only for spatial clash candidates using a compact
  compiled adjacency index, instead of constructing every exclusion in Python.
- Compile query-bound accumulation, candidate-list skin checks and local
  topological pair selection. Seed objectives now calculate only residuals,
  avoiding analytic-gradient arrays that the finite-difference solver discards.

- Compile closure arithmetic without fast math, preserving scalar powers,
  reduction order, rigid-coordinate transforms, and repeated-index scatter.
- Use an expanding local tree and reusable candidate lists for the environment.
  Each query can move freely. A 0.125 nm per-axis skin triggers reconstruction
  before any atom outside the list could enter the original 0.20 nm interaction
  radius. Retain full ordered environment coordinates for exact cache proofs.
- Batch seed-bridge cost evaluations through SciPy's worker-map interface.
  SciPy still owns finite-difference steps, iteration limits, evaluation counts,
  and stopping conditions. Other bridge consumers retain their existing path.
- Index seam membership once, preserving original atom/bond ordering, and build
  topological pair exclusions with Boolean adjacency arrays.

These changes preserve the same search domain and the two ordered closure passes.
They reduce work per evaluation, rather than approving different molecular poses.

## Smaller iteration budgets

The optional study evaluates numerical vectors at caps of 25, 50, and 100 for
the first seam of each insert count in each view. It always returns the ordinary
production result; no candidate is published or supplied to simulation.

At 100 iterations, the five sampled posed cases differed from the ordinary
solution by up to 0.120 nm per atom; none converged at that cap. At 25 iterations,
the maximum sampled posed displacement was 0.308 nm, and the maximum O3′–P
length difference was 0.0261 nm. These are comparison deltas, not independent
chemical-validity verdicts. Even the original 400-iteration fit reaches its cap
for several examples; the approved model is not a convergence certificate.

The optimized profile still spends substantial time constructing whole atomistic
models, performing phosphate clearance, and fitting seed bridges. Merely capping
closure iterations cannot eliminate those costs. Further work toward five seconds
needs a broader change to model construction or a separately qualified placement
model; the present measurements do not prove that the target is impossible.

## Remaining bottlenecks and hardware

The machine exposes a Ryzen 5 3600 (six cores, twelve threads, AVX2) and an
RTX 2080 SUPER with 8 GiB VRAM. The preceding serial CPU profile measured:

| Work | Profiled cumulative time, both views |
| --- | ---: |
| 144 seam closure calls | 11.23 s |
| Reciprocal phosphate clearance, including clash search | 3.95 s |
| Extra-base atom construction, including seed optimization | 3.34 s |
| Whole atomistic build, including the above | 24.97 s |

These are overlapping cumulative measurements with profiler overhead, not
additive unprofiled timings. There were 32,968 closure objective calls. Individual
seams observe previously updated atoms, so naive parallel seam fitting changes
the numerical problem. The two complete views have independent inputs.

The initial existing-preview-worker trial took 16.30 s versus 21.39 s locally,
with exact complete display equality. Avoiding preview DTO construction and
transport in the file-load worker reduced the subsequent fresh-process benchmark
to 13.40 s; its 12.85 s projection stage includes process startup and transport.
No geometry results were warmed before that measurement.
A second fresh-process paired check measured 13.48 s with the file-load worker
and 20.73 s locally, asserting exact equality of both complete outputs for
`corner_test.nadoc` and an unchanged source hash.

The follow-up implements compiled stamping, topology/exclusion indexing and
several repeated objective bookkeeping operations. Remaining candidates are
array-based atom storage (avoiding Python atom objects where only display
landmarks are required) and reducing the remaining Python/solver boundary.
Any sparse construction must retain all environmental atoms that can affect
clearance and the ordered report cap. Eliminating apparently distant atoms
without that dependency proof is not an equivalent optimization.

GPU acceleration was not implemented or benchmarked. Engineering inference:
moving each small, dependent CPU optimizer callback to CUDA is unlikely to be
the first useful target; a larger resident batch or resident solver would be
needed to amortize transfers and launches, with separate exactness validation.
NVIDIA's [CUDA best-practices guide](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html)
recommends minimizing host/device transfers and batching small transfers.
The existing CPU kernels already use compiled arithmetic without fast math.

## MagicDNA evidence

MagicDNA 2.0's **extrude** algorithm connects wedge-shaped bundles using a
vertex model calibrated against oxDNA simulations of four cross sections. The
reported effective interhelical spacing near vertices is **3.2 nm**; this is a
vertex-design calibration, not a general DNA helix diameter. The simulations
and experimental validation support its angle/edge-gradient relationship.
[Paper](https://doi.org/10.1126/sciadv.adi0697).

Supplementary Fig. S1 shows simulated vertex examples. Retrieved Data S1 contains
`adi0697_Data_S1.xlsx`, identified as staple sequences. The linked OSF root listed
gel, TEM, and AFM image folders. No reusable relaxed-joint coordinate library was
identified in those retrieved materials.
[Supplementary materials](https://www.science.org/doi/suppl/10.1126/sciadv.adi0697/suppl_file/sciadv.adi0697_sm.pdf),
[OSF](https://osf.io/n284u/), [software](https://github.com/cmhuang2011/MagicDNA).

Engineering inference: use the published vertex calibration and simulations as
reference targets for a new placement model. Applying them to NADOC would require
matching routing, cross section, linker lengths and poses, then an isolated
molecular comparison and validation. No MagicDNA spacing or placement was copied
into production, and no physical simulation was launched.

## Verification

21 focused tests passed: exact local-search cost/gradients; compiled coordinates
and objective against the independent NumPy implementation; unchanged seed
optimizer steps, counters and coordinates; frozen approved atoms; ordinary
junction/physical-reference isolation; Full/compact projection consistency; and
fit/deletion cache proofs. Ruff and whitespace checks passed. No broad suite ran.

The parallel/vectorization follow-up passed 12 focused tests, including frozen
approved atoms, native clash ordering/caps, complete worker/local equality,
warm-cache worker avoidance, transport fallback and cancellation cleanup.

The final CPU pass passed **30 focused tests** in the shared worktree and again
against an isolated archive of the staged source (without unrelated edits).
Additional checks cover exact template matrix-vector products, sparse pair
ordering including empty cases, and cost-only residuals including degenerate
arms. The staged-source benchmark used fresh geometry/fit/projection caches.
The temporary source archive and its compiler caches were removed afterward.
The final full-file comparison also matched both complete display outputs
exactly against the captured original closure/placement and original per-atom
stamping. It measured 20.10 s serially versus 40.08 s for that reference (which
retains separately verified seed batching), with the saved part hash unchanged.

Local diagnostic scripts, timing JSON, iteration results and the captured
pre-change numerical reference are in
`.development-artifacts/corner-cold-performance/`. No new `.nadoc` or `.nass`
was created. A read-only request to the running application's geometry endpoint
for the user's open `corner_test` document returned HTTP 200, 6,276 nucleotides,
and 36 straight-view helices in 24.47 s. Its server timings were 12.27 s for
posed nucleotides and 11.90 s for straight positions; live cache state was not
forced or certified cold. Complete browser-open/render latency was not measured.
After the parallel change, the same read-only endpoint check returned HTTP 200
in **14.08 s**, with all 6,276 nucleotides and 36 straight-view helices. Its paired
projection stage took 13.23 s, followed by 0.29 s posed and 0.25 s straight display
assembly. This live request likewise does not certify cold cache state.
Disposable trial programs, their compiler caches and the verbose profile tail
were removed (2,434,786 bytes); compact evidence and numerical reference source
remain. The original part's hash is unchanged.

## Faster-fitting candidate — November 28, 2026

The requested five-second **complete cold-operation** target is still unmet.
`experiments/corner_fast_fit.py` implements an isolated candidate; no production
Corner provider imports it. It uses a deterministic three-dimensional bridge seed
in the terminal residue frame, an analytic bridge gradient, and closure checks
every eight iterations. Closure stops only after all local bridge lengths are
0.10–0.20 nm, bridge angles are within 20 degrees of the existing canonical
angles, and the existing 0.08 nm severe-contact screen passes internally and
against the surrounding model. Otherwise it retains the 400-iteration solve.
These proposed thresholds are not a NAMD-readiness or stability certificate.
Both ordered seam sweeps, topology, insertion counts and rigid duplex atoms remain
in the comparison. Whole-model contacts and ring piercings are checked separately.

Numerical-only trials on `workspace/corner_test.nadoc` returned the production
solution every time and never applied trial coordinates. Across 230 bridge fits,
the nonplanar analytic candidate took 0.285 s versus 1.888 s for the production
fits; the largest objective difference was 4.4e-10. A preceding planar seed was
rejected because 89 fits reached worse stationary points. A simple 60-iteration
closure cap was also not promoted: it is not equivalent to the adaptive screen,
and neither trial nor baseline universally satisfied the bond envelope.

Initial coupled posed-model comparisons measured:

| Source | Current atom build | Candidate atom build | Severe contacts / ring piercings |
| --- | ---: | ---: | --- |
| Native 2HB honeycomb review | 1.92 s | 0.45 s | 0 / 0 in both |
| Native 6HB review | 3.73 s | 1.24 s | 0 / 0 in both |

These are single-run **atom-build** timings: candidate follows baseline in the
same subprocess, and they exclude source proof, the straight view, transport,
and browser rendering. They must not be quoted as cold-operation speedups.
The 6HB maximum measured flexible covalent bond changed from 0.191827 to
0.193968 nm. Equal objective values do not mean identical coordinates.

### Reproducible, isolated review

Open a recorded Corner part, then use **Help → geometry Review → Review Corner
Placement — faster fitting (current part)**. This public read-only command runs
in a disposable subprocess. It independently verifies native construction,
retains the complete source history, and records its actual command, source hash,
implementation hash and geometry hash in a separate review journal. It never
inserts a diagnostic operation or physical reference into a part feature log.

For a saved native part, the same public command can produce a local review:

```bash
just validate-safe .venv/bin/python -m scripts.review_corner_fast_fit \
  PATH.nadoc .development-artifacts/corner-fast-fit/review.json.gz
```

The CLI saves and reopens a pending journal, independently executes its recorded
review, then atomically publishes the verified artifact. Output is a review document, not a `.nadoc`
part, simulation seed or export. Source histories that cannot replay are refused
with `AGENT_PROCESS_REQUIRED`. Review payloads are bounded to 64 MiB; the larger
`corner_test` comparison exceeded that limit and was not published. This limit
is about review transport, not the production display cache.

`just validate-safe .venv/bin/python -m scripts.qualify_corner_fast_fit` runs the
21 honeycomb and 32 square phase classes serially through native Extrude, Make
Cluster and Corner commands. It retains failures instead of counting them as
clean geometry. The production straight view already produces nonfinite insert
coordinates in at least one phase (64 bp honeycomb); a posed-only success cannot
clear that failure. Full-phase evidence is local under
`.development-artifacts/corner-fast-fit/screened-phases/` (the earlier unguarded
campaign is superseded).

Production promotion remains subject to the explicit molecular-placement review
in `memory/feedback_geometry_change_authorization.md`; no geometry goldens have
been regenerated. The browser check verifies the actual review command, four
panels, junction focusing, atom representation, and unchanged open-part state.

The unguarded adaptive profile subsequently produced new ring piercings at HC
73 and 75 bp. Its phase campaign was stopped and that profile is **rejected for
production**. The default review command is now `screened-closure-v1`: after the
trial completes it independently checks finite coordinates, whole-model severe
contacts, ring piercings and all flexible-backbone bond lengths. A failed trial
retains the exact Current reconstruction. The review's timing charges the
Current build on fallback even though the A/B command already owns that result.
This guards final geometry; it does not make every operation faster or prove
physical stability. The local screen alone must never be used for promotion.

Screened qualification is separate under
`.development-artifacts/corner-fast-fit/screened-phases/`. Prepared local reviews
can be opened at `?geometryReview=corner-fast-fit-6hb` and
`?geometryReview=corner-fast-fit-hc2`; the latter illustrates fallback. The
rejected unscreened trial is separately labeled
`?geometryReview=corner-fast-fit-rejected`. Prepared evidence is refused if its
source, coordinates or provider digest has changed. Phase summaries are shown
only when complete and pinned to the same provider and selected profile.

### Completed screened phase sweep (2026-11-28)

All 53 posed cases independently replay: 21 honeycomb and 32 square phases,
90° Corner, 15° direction, native 2HB construction. Final candidate results have
zero severe contacts, zero ring piercings and a maximum checked flexible-backbone
bond of 0.199524 nm. **10/53 trials require exact Current fallback.** The faster
local screen alone is insufficient. **16 native operations fail constructing the
straight display**; these are retained explicitly in the summary and are not
cleared by successful posed reconstruction. This is not an all-operations pass.

The campaign can resume only after validating saved source, implementation and
geometry digests and the existing independent-replay receipts. All evidence stays
local; no part, export or simulation input receives candidate coordinates.
The five-second cold-operation target remains open, and no NAMD qualification
has been performed.

Latest screened 6HB review: Current posed atom build 3.079 s, candidate including
whole-model screen 2.131 s; maximum measured flexible covalent bond
0.191827 → 0.193968 nm, zero severe contacts and ring piercings in both. The
prepared HC73 fallback costs 2.048 s versus Current 1.324 s. These single-run,
baseline-first measurements demonstrate why the screened proposal cannot promise
a speedup for every operation. The separate rejected HC73 trial has two ring
piercings and is shown solely to make the veto inspectable.

Across the 53 posed phase runs, median atom-build time is 1.579 s Current versus
0.820 s screened candidate; maxima are 2.074 s and 2.804 s. Exactly the ten
fallback cases are slower. These are baseline-first review measurements, not
cold-operation benchmarks; they exclude straight-display failures and all other
operation stages.

Validation completed: 13 focused backend tests, 11 frontend tests, the isolated
Corner review app flow and all 29 smoke checks pass. The three prepared examples
were visually inspected; the browser verifies four panels, focusing,
representation switching and unchanged open-part state. `just lint` and focused
candidate/script Ruff checks pass. Both isolated browser scratch roots were
verified absent after cleanup. Task main.js LOC delta: 0. Broad regression and
physical simulation qualification are not claimed.


## Corner_test cross-section benchmark — November 28, 2026

Requested baseline measurement; production placement was not changed. The source
`workspace/corner_test.nadoc` starts with a 2×9 honeycomb Extrude (18 helices),
203 bp, followed by Corner 90° at 101 bp / direction 0°, Bevel 45° at 23 bp,
and Linear pattern with two instances. Its 72 final helix records represent
split arms and repetition, not a 72-helix cross-section.

Measured the actual backend Preview stream through ready, followed by Apply
with its prepared token and response serialization. Fresh process and private
empty persistent display cache per run; 3 runs per case, alternating size order.
Bundle setup, Python imports, independent process proof, HTTP transport and
browser rendering are outside operation timings. Existing compiled-code disk
caches remain. AMD Ryzen 5 3600, WSL2, one numerical thread per worker; the native
preview computes posed and straight views with two workers.

| Cross-section | Helices | Median Preview → Apply | Min–max | Median Apply alone |
| --- | ---: | ---: | ---: | ---: |
| 2x3 | 6 | 6.06 s | 5.91–6.63 s | 0.019 s |
| 2x6 | 12 | 9.32 s | 9.26–9.77 s | 0.044 s |
| 2x9 | 18 | 13.53 s | 13.12–14.04 s | 0.072 s |
| 2x12 | 24 | 17.77 s | 17.10–18.36 s | 0.089 s |
| 2x18 | 36 | 27.78 s | 27.59–32.37 s | 0.154 s |
| 4x9 | 36 | 28.03 s | 27.54–28.14 s | 0.150 s |

Doubling 18 to 36 helices costs 2.05–2.07×; tripling 6 to 18 costs 2.23×.
The descriptive 2×N fit is T ≈ 0.89 + 0.729 N seconds (R² 0.994) over 6–36
helices only. This is approximately linear empirical scaling, not a guarantee
for different angles, lengths, routing, hardware or arbitrarily large designs.
The two 36-helix shapes have nearly equal medians; these samples do not establish
a shape penalty. About 95–97% of operation time is the geometry phase between
recorded construction and Full preview ready. Apply reuses evaluated geometry.
Python import time alone adds roughly 1.4–1.5 s if server startup is included.

Separate cold *full mutation-response reconstruction* of the unchanged saved
Corner_test: median 44.98 s (44.77–45.52 s). This is not a measurement of the file
Open UI or of the optimized geometry GET route. The file contains 72 seam links /
200 inserted bases, but only the original 36 links / 100 bases are recognized by
`corner_insert_links`; patterned copies have remapped IDs and take the generic
insert path. Thus this saved-file timing is not a clean cross-section control.
Track the dispatch discrepancy as CORNER-PATTERN-FIT-20261128; no fix or geometry
promotion was performed.

All 21 constructions/source histories independently replay. No new parts were
published; the source file hash and geometry provider hash are unchanged. Every
owned temporary workspace/cache was removed and checked absent. The benchmark
script passes Ruff. Main.js LOC delta: 0.

Reproduce: `just validate-safe .venv/bin/python -m scripts.benchmark_corner_cross_section`.
Raw samples, provider/machine metadata, numerical summary and PNG/SVG plot are in
`.development-artifacts/corner-scaling/`. The direct-create pilot is recorded
separately in `pilot.json` and is not mixed into Preview → Apply statistics.

## Square 2×2 template study — November 28, 2026

Two native 16-helix square bundles (203 bp, Corner 90°, cut at bp100) are in
`workspace/Shared Designs/Corner Studies/`. Both retain Extrude → Make Cluster →
Corner histories and were published through the structure guard. The second
file, suffixed `along hinge`, transposes the 2×8 cross-section while keeping
Corner direction 0°. Thus both use the same phase/cut and angle, with the four
2×2 units arranged either through miter depth or along the hinge. This is a
geometric bundle study, not a routed origami or simulation qualification.

`experiments/square_corner_units.py` observes the approved two-pass solver and
compares corresponding seams after proper rigid alignment of **all fixed anchor
atoms**. Each 2×2 block has eight directed seams. Only numerical optimizer
vectors are trialed; the function always returns the original production solve.
No trial coordinates enter a saved part, display, export or simulation. An
additional completed-template run verifies exact equality of all returned
production atom coordinates with an independent baseline run.

| Measurement | Units through depth | Units along hinge |
| --- | ---: | ---: |
| Fixed-anchor RMSD after alignment | 0.239–0.678 nm | <5.5×10⁻¹⁵ nm |
| Compatible seam atom/insert inventories, blocks 2–4 | 7/24 | 24/24 |
| Independent native solution RMSD (compatible seams) | 0.353–1.079 nm | 0.006–0.098 nm |
| Native direct-create response, one sample | 18.30 s | 19.93 s |

Through depth, the cut endpoints and helical phase change, with different insert
counts. One rigidly repeated 2×2 solution cannot satisfy those different fixed
boundaries. All 14 compatible local warm trials (seven seams, two passes) reach
400 iterations, with worse objectives; combined optimizer time increases from
0.889 to 1.122 s. Do not interpret mere matching insert counts as template
compatibility.

Along the hinge, matching anchors and insert inventories support a reusable
**family of eight seam templates**. Independently fitted solutions do not
converge to identical coordinates. Templates from block 1's corresponding pass
reduce measured optimizer time for the 48 target solves from 2.091 to 1.381 s
(34%). Using block 1's **completed second-pass** templates for both target passes
improves this to 2.272 → 1.268 s (44%, separate run). In the first pass, 12/24
seams finish in 1–2 iterations, while 12/24 still hit 400; all second-pass warm
trials finish in 1–2 iterations. The common seeds realize their intended geometry
to <3×10⁻¹⁴ nm and have chain bond lengths 0.1429998–0.1600007 nm.

These are local solve timings, not end-to-end speedups. The optimizer includes a
restraint relative to each pass's original coordinates and a local environment;
a small objective or fast termination does not prove a unique precise solution.
The warm solutions sometimes have higher objectives. In particular, second-pass
baseline costs can be nearly zero, making cost ratios misleading. The numeric
trials hold the *native* neighboring seams fixed; they do not validate an assembly
in which all seams have simultaneously been replaced by the common templates.

Both delivered **native** designs have complete displayed-backbone measurement,
zero edges above 1.2 nm, zero detected contacts below 0.08 nm, and zero ring
piercings. The forced-junction fraction is 100%, entirely explained by the 32
intentional Corner seam records in each design; exact-design reviews retain the
raw counts, images and complete junction census beside the parts. This does not
certify simulation readiness or approve trial geometry.

Next useful implementation direction: cache canonical endpoint/insert classes,
including phase, handedness, angle and local environment checks; use completed
solutions as starts. A universal template indexed only by “2×2, 90°” is not
supported. No production geometry changes or lookup table were introduced here.
The current local results do not achieve the five-second end-to-end target.

Known native display failure: direction 0° at bp101 and direction 90° at bp100
and bp101 fail while constructing Straight projection geometry, with non-finite
Corner environment coordinates. Failed trials were not published. Both delivered
files use the successful direction-0°, bp100 construction.

Reproduction: `scripts/study_square_corner_units.py` (default and `--along-hinge`)
requires an inspected exact-design receipt before publication; it does not
create receipts automatically. `scripts/analyze_square_corner_templates.py`
reads the delivered hinge-oriented part and performs only numeric trials.
Evidence: `.development-artifacts/square-corner-units/`. Focused numeric transform
and seed round-trip tests: `tests/test_square_corner_units.py` (2 passed).

App verification: the isolated `square_corner_units.spec.js` browser flow opened
both saved files, checked their native feature sequence and Full geometry, and
saved only prefixed test documents in its temporary workspace (2 passed).
Both screenshots were visually inspected with the feature log visible. The
launcher verified its entire workspace/cache/browser/output root absent after
completion. Python Ruff and JavaScript syntax checks passed. Original study
construction times above exclude this browser validation and are not UI timings.

## Phase/endpoint matching with paired-tip search — November 28, 2026

Implemented an experimental, read-only planner in
`experiments/corner_endpoint_templates.py`. Before template matching, it searches
integer retreats of both duplex tips, with a default bound of 8 bp per tip and a
hard maximum of 32. Both complementary strand endpoints move together. It
retains at least two stations in each existing terminal domain and refuses
ambiguous/staggered ownership, overhang domains, removed/ambiguous atom sites,
and edits crossing existing connections or loop/skip marks. It does **not**
extend duplex material into the removed wedge; that would require pre-Corner
rigid-tip support and native rerouting, not an extrapolated endpoint.

The search compares every fixed anchor atom of both reciprocal seams in a proper
rigid frame. Atom identity, nucleotide identity, strand direction and endpoint
side must agree. Fixed sugar-triad orientation independently measures phase;
matching a nominal bp phase alone is insufficient. The current experimental
categories are exact (<1e-6 nm maximum anchor residual) and potential refinement
seed (≤0.05 nm maximum residual and ≤5° phase residual). These thresholds are
classification parameters, **not** molecular acceptance criteria. Preference is
exact match, then seed, then least total retreat. With no admissible match the
planner returns no selection, plus a clearly marked closest diagnostic. Its
output records visible helix labels, signed bp offsets, absolute proposed tip
positions and removed duplex nucleotide counts.

`search_corner_endpoint_templates.py` reads the two guarded native square parts
without modifying them. It builds catalogs from their completed native solutions
and records source/provider/implementation hashes. It compares held-out pairs
against each first 2×2 unit, cross-transfers hinge templates to the depth design,
and tests all 32 existing duplex-pair solutions with the target's own solution
excluded. Catalog coordinates are derived from the actual native model; the
output stores provenance and numeric match metrics, not a new structure or
candidate atomic override. Input file and in-memory design immutability are
asserted; implementation/provider changes during evaluation invalidate the run.

The 8 bp pilot and 16 bp search found the same match counts:

| Library → target | Duplex pairs tested | Existing matches | Additional matches after tip retreat |
| --- | ---: | ---: | ---: |
| First hinge 2×2 → remaining hinge units | 12 | 12 | 0 |
| First depth 2×2 → remaining depth units | 12 | 0 | 0 |
| First hinge 2×2 → all depth units | 16 | 4 | 0 |
| All solved pairs, excluding self → depth units (16 bp run) | 16 | 4 | 0 |

Several endpoint retreats reduce the mismatch, but do not meet the matching
limits. This is a negative result for this small existing library, not proof that
endpoint adjustment cannot help a richer phase/angle library. Do not silently
loosen the limits or present the closest failed proposal as a reusable solution.
A larger native phase catalog is the next experiment; unmatched cases retain the
ordinary solve. Applying altered endpoints requires a versioned public Corner
construction path and recorded rerouting; assembled template placement also
requires demonstrated geometry review. Neither operation was introduced here.

Batched proper rigid alignments reduce matching overhead substantially relative
to the scalar pilot. Search timings exclude native model/catalog construction,
rendering and all downstream fitting or validation; they are not five-second
cold-operation claims. Full results are in
`.development-artifacts/corner-endpoint-templates/retreat-16.json`; reproduce with
`OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 just validate-safe .venv/bin/python -m scripts.search_corner_endpoint_templates --max-retreat 16`.

Seven focused tests pass: frame invariance/reflection rejection, minimum-edit
selection, no-match behavior, identity/phase rejection, paired-tip bounds and
protected routing, scalar/batched numerical equivalence, invalid/degenerate
inputs, and input immutability. Ruff passes. No normal UI, geometry provider,
authored structure, saved history or simulation path changes. Task main.js LOC Δ: 0.

Final run with all input-frame validation enabled: 1.236 s hinge holdout,
1.256 s depth holdout, 1.584 s hinge-to-depth, and 4.026 s pooled leave-self-out
search. The pooled case examines 4,624 endpoint choices and 143,344 template
comparisons. Its unmatched targets have best maximum anchor residuals of
0.182–0.343 nm, with 8.8–22.9° phase residuals: these are not borderline exact
matches. Native model construction separately took 9.829 s (depth) and 7.743 s
(hinge). These are single-run backend timings, not UI or cold-operation budgets.

## Native angle catalog and solution clustering — November 28, 2026

Generated six additional square 2×8 parts at **45°, 60°, and 75°**, each in depth
and along-hinge orientation. Together with the two existing 90° controls, the
catalog contains eight parts in `workspace/Shared Designs/Corner Studies/`.
All use 203 bp starting helices, Corner position bp100 and direction 0°; the
along-hinge case transposes the occupied cross section. These are angle-specific
native Corner designs, not rotated copies of the 90° seam. Each new part retains
actual Extrude → Make Cluster → Corner history, passes guarded publication and
saved/reopened independent replay (three commands, no recovery snapshots).
Exact-design bond-review receipts and their portable evidence are beside the
parts under `review/angle-*/`.

All six new parts have complete measured backbone geometry, no Full-view O5′
separations above 1.2 nm, no detected nonbonded contacts below 0.08 nm and no
ring piercings. Maximum backbone separations span 0.764–0.783 nm. Each contains
32 native reciprocal Corner records, accounting for every forced interhelix
edge; the 100% forced interhelix fraction is reviewed as intentional Corner
construction, not hidden by the 1.71–1.86% whole-backbone fraction. Native
initial rotations, full junction censuses and native seam views were inspected.
These screens do not establish NAMD readiness or optimizer convergence.

`python -m scripts.cluster_corner_angles` compares **128 duplex pairs** (two
reciprocal strand seams per pair). Alignment uses all fixed endpoint atoms and
proper rigid rotations; sugar-triad orientations measure phase independently.
Flexible terminal and inserted atoms are compared only when atom identities,
polarity, residue identity and insert topology match. Complete-link clustering
requires every member pair to satisfy every limit, avoiding transitive merging
of incompatible endpoints. Records retain source part hashes, visible helix
labels, 2×2 block membership, representative medoids and implementation/provider
hashes. Saved inputs and in-memory design immutability are checked.

| Clustering profile | Limits: anchor max / phase / flexible-atom RMSD / atom max | Classes | Classes spanning angles |
| --- | --- | ---: | ---: |
| Exact endpoints | 1e-6 nm / — / — / — | 64 | 0 |
| Strict seed similarity | 0.05 nm / 5° / 0.10 nm / 0.30 nm | 75 | 0 |
| Exploratory family | 0.25 nm / 15° / 0.25 nm / 0.50 nm | 54 | 7 |

Exact endpoint classes ignore inserted topology and fitted coordinates, so they
are not necessarily subsets of the solution classes. The strict and exploratory
limits are study criteria, not molecular acceptance thresholds.

| Angle | Depth: exact / strict classes (16 pairs) | Along hinge: exact / strict classes (16 pairs) |
| --- | ---: | ---: |
| 45° | 16 / 16 | 4 / 7 |
| 60° | 16 / 16 | 4 / 8 |
| 75° | 16 / 16 | 4 / 5 |
| 90° | 16 / 16 | 4 / 5 |

Every along-hinge design has four exact endpoint classes repeated across its
four 2×2 blocks. Each class also matches one duplex pair in the corresponding
depth design. No exact or strict class crosses angles. Seven broader families
span neighboring angles (three 45↔60, three 60↔75, one 75↔90), covering 29 of
128 pairs. Within those families, maximum anchor residuals are 0.085–0.212 nm,
phase residuals 8.09–10.02°, fitted-atom RMSDs 0.093–0.169 nm, and maximum atom
residuals 0.171–0.376 nm. They are candidates for refinement starts; direct
replacement or interpolation has not been tested.

Matching endpoints do not force independently fitted atoms to coincide. Among
same-endpoint hinge repeats, maximum pairwise flexible-atom RMSD is 0.187 nm at
45°, 0.392 nm at 60°, 0.113 nm at 75°, and 0.102 nm at 90°. The 60° case reaches
0.978 nm for an individual atom. Native solves can therefore split one endpoint
class into several fitted conformations; environment effects and incomplete
numerical convergence still need investigation. Across the six new designs,
26–35 of 64 observed local solves reach the 400-iteration cap. Do not present
these completed native solutions as proven global optima or already-consistent
lookup entries.

The next supported experiment is to refine shared starts within each exact
endpoint/topology class, prioritizing the 60° hinge variation, and then benchmark
neighbor-angle family medoids as starts. Full assembled geometry review remains
necessary before adopting any changed atom placement. No endpoint adjustment,
production template substitution, interpolation or solver change was applied.
New native Corner command timings were 20.3–26.3 s in this study; these are single
backend observations, not cold end-to-end benchmarks or a five-second claim.

Evidence: `.development-artifacts/corner-angle-clusters/clusters.json`,
`distances.npz`, `solution-clusters.png`; per-design evidence lives under
`.development-artifacts/square-corner-units/angle-*/`. Reproduce generation with
`just validate-safe .venv/bin/python -m scripts.study_square_corner_units --angle 45`
(and `--along-hinge`; substitute 60 or 75). Existing outputs are deliberately
not overwritten. Clustering runs through `just validate-safe` with one BLAS
thread. Nine focused endpoint/clustering tests and Ruff pass. Task main.js LOC Δ: 0.

Representative app validation: both the 45° depth and 75° along-hinge parts
opened in Full view with native three-command history and saved status visible.
Both isolated Chromium checks passed (3.8 min total); screenshots were visually
inspected during the run. The launcher removed its owned workspace, revisions,
caches, profiles, logs and screenshots; root absence was independently checked.
All eight published source hashes remained unchanged.

## Five-degree native angle scan — November 28, 2026

`python -m scripts.scan_corner_angle_steps` evaluated **20 cases**, 45–90° in
5° steps, in both depth and along-hinge orientations. All use the same square
2×8 starting bundle, 203 bp length, bp100 Corner position and direction 0°.
The eight published controls were read unchanged; intermediate angles were
constructed in an isolated workspace through native Extrude/Cluster/Corner
commands, retaining the real in-memory feature log. This is a numerical study:
no additional part or candidate atom placement was published. The temporary
workspace and display cache were removed on exit. Source/feature-log digests,
implementation/provider hashes, numeric atom identities, anchor/fitted clouds,
per-pair transitions and screening results are retained under
`.development-artifacts/corner-angle-5deg/`.

Corresponding duplex pairs are compared across adjacent angles. Tip choices and
insert sequences are ordered by endpoint side, independent of random IDs or
ligation-list order. Flexible atom RMSD uses proper alignment of fixed endpoint
atoms; it is reported only for identical atom topology. Incompatible insert
lengths produce missing RMSD, not zero. Consequently, RMSD summaries have varying
denominators and must not be used to rank whole-design changes alone.

| Interval | Depth: tip/insert choice changed (of 16 pairs) | Hinge: tip/insert choice changed (of 16 pairs) | Hinge median fitted RMSD, nm (comparable pairs) |
| --- | ---: | ---: | ---: |
| 45→50° | 13 | 4 | 0.080 (12) |
| 50→55° | 12 | 4 | 0.074 (12) |
| 55→60° | 14 | 12 | 0.352 (12) |
| 60→65° | 11 | 0 | 0.091 (16) |
| 65→70° | 14 | 8 | 0.235 (8) |
| 70→75° | 12 | 4 | 0.070 (12) |
| 75→80° | 14 | 8 | 0.286 (16) |
| 80→85° | 15 | 12 | 0.273 (8) |
| 85→90° | 11 | 4 | 0.091 (12) |

There is no single high-angle onset across both orientations. Depth routing
already changes broadly in 45–50° and changes 11–15 pairs at every subsequent
5° interval. Hinge routing changes one of four repeated duplex-pair types in
45–50° and 50–55°; its first broad transition is **55–60°**, changing three of
four types (12/16 pairs). Further intervals affecting at least half the pairs
are **65–70°, 75–80°, and 80–85°**. This descriptive “broad” criterion is at least
8 of 16 pairs; using a 25% threshold instead detects changes already in 45–50°
for both orientations. The scan brackets transitions, not their exact angles.
These boundaries are conditional on bp100 phase and this native routing policy.

For the first hinge 2×2 motif in 55–60°, visible pair 0↔16 keeps tips 99/101
but increases the reverse seam insert from 3 to 4 bases. Pair 1↔17 moves its
original-arm tip from bp96 to bp95. Pair 3↔19 changes tips 96/103 to 95/104.
Each change repeats across four 2×2 units. The native routing therefore switches
discrete choices even when the macroscopic angle changes smoothly.

Same-angle hinge repeats have identical tips/inserts and endpoint residuals
below 1.4e-14 nm throughout the scan. Their median fitted RMSD is 0.036–0.066 nm;
maxima reach 0.392 nm at 60° and 0.215 nm at 65°. The 60–65° interval has no
discrete change but a maximum fitted RMSD of 0.425 nm: this should not be called
an angular transition from that outlier alone. By comparison, the major hinge
intervals have median RMSDs of 0.235–0.352 nm over topology-comparable pairs.
Those values describe native fitted-coordinate change, not a demonstrated
physical instability, global optimum or validated interpolation domain.

All 20 cases constructed successfully and had finite coordinates with no
nonbonded contacts below 0.08 nm detected. **The 85° depth model triggered two
ring-piercing flags**, so it must remain diagnostic and is not an accepted seed.
Other sampled cases had no ring-piercing flags. This study does not perform
complete simulation qualification or publish new parts under a review receipt.

The evidence supports a lookup organized by **tip/phase and insert topology**,
with angle refinement inside each compatible branch. It does not support
blind interpolation through routing transitions. The next targeted sampling
interval is 55–60° for hinge behavior, followed by the other broad intervals;
phase sweeps remain necessary before generalizing a transition angle. No normal
provider, endpoint, saved part or simulation path was changed. Nine focused
comparison/endpoint tests passed, including rigid-pose invariance and rejection
of RMSD comparisons across changed atom topology. Task main.js LOC Δ: 0.

A separate native rebuild reproduced both 85° depth ring flags. Inspection of
`85-depth-ring-flags.png` and its atom-level JSON identifies (1) the O5′–C5′
bond at helix 15, bp75, reverse strand, passing through a pyrimidine ring in
insert residue index 2 associated with helix 31, bp124; and (2) the C5′–C4′
bond in insert residue index 0 associated with helix 23, bp124, passing through
the reverse-strand sugar ring at helix 23, bp125. These are zero-based insert
indices. No repair, publication or reuse approval was attempted. Numeric
comparison plots are in `angle-transitions.png`; full results are in `scan.json`.

## Exact lookup candidate — November 28, 2026

### Additional 2×3 / 3×6 holdouts

`just validate-safe .venv/bin/python -m scripts.benchmark_corner_lookup --subunits
--output subunits-2x3-3x6.json` tested all ten angles, 45–90° in 5° steps,
203 bp source helices, cut bp100, direction 0°. Evidence is under
`.development-artifacts/corner-lookup/subunits-2x3-3x6.{json,csv,log}`.
The benchmark now preserves partial match events and missing visible-label pairs.
All 20 native construction histories independently replayed; the provider digest
was unchanged throughout. Scratch `/tmp/nadoc-lookup-benchmark-4dp1ezk6` was removed
and its absence verified. No parts or candidate geometry were published.

| Cross-section | Exact duplex-pair coverage at every angle | Complete assembled lookup screen |
|---|---:|---|
| 2×3 | 2/6 | Incomplete at all ten angles |
| 3×6 | 18/18 | Pass at nine angles; severe contact at 85° |

For 2×3, visible-label pairs 1↔7 and 4↔10 match; pairs 0↔6, 2↔8,
3↔9 and 5↔11 miss. Partial hits are not a complete screened candidate.
For 3×6, repeated template identities confirm reuse across the bundle; maximum
endpoint residual over all matched pairs in this campaign was 2.17e-14 nm.
All complete lookup transfers pass the backbone and bridge-angle envelopes and
have no ring piercing. The 85° transfer nevertheless has a severe contact below
0.08 nm; its native baseline was clean in this run. Thus complete local coverage
does not remove the assembled-environment veto.

Native baselines separately showed ring piercing at 50° and 60° for 3×6 and
80° for 2×3. The complete 3×6 lookup transfers at 50° and 60° pass. These are
individual numerical runs, not optimizer reproducibility or physical validation.

Median 3×6 times were 10.97 s native atom build, 5.18 s reference lookup,
3.28 s accelerated lookup, and 6.26 s full screening. All ten accelerated builds
were exactly equal to reference atoms and bonds. Geometry caches were cleared;
Python/JIT were warm, and these timings exclude source authoring, startup and UI.
The end-to-end five-second objective remains unmet. No table entries, production
geometry, oxDNA validation status or simulation inputs changed.

### Odd-depth extension and alternative solutions — November 28, 2026

The versioned experimental archive `corner-lookup/table-subunits/` and its
`sources-subunits.json` catalog add ten 2×3 donors (45–90°, step 5°) and two
3×6 donors (50°/60°). Paths are relative to `.development-artifacts/`.
All twelve donors use native construction plus the public, independently
replayed `repair-piercing-v1` review command. The archive has 276 placements
and 220 endpoint buckets: 40 new endpoint classes and additional alternatives
for existing classes. Original table files and preferred entries are retained.
There are no oxDNA receipts and no production geometry promotion.

| Direct donor repair | Initial piercings | Final piercings | Trials |
|---|---:|---:|---:|
| 2×3, 80° | 2 | 0 | 2 |
| 3×6, 50° | 4 | 0 | 4 |
| 3×6, 60° | 1 | 0 | 2 |

All three final donors also pass contacts, backbone bonds and bridge angles.
The other nine new 2×3 donors required no repair. Detailed A/B atoms, defect
identities, native histories, trial events and replay receipts are retained in
`corner-lookup/donors-subunits/*.json.gz`. Numeric repair summary:
`corner-lookup/repair-subunits-summary.json`.

The first expanded table reconstructs all six 2×3 duplex pairs at every tested
angle, but only nine of ten assembled screens pass: 55° mixes older center
placements with new outer placements and introduces both a contact and piercing.
The complete 55° donor is clean. Unseen 3×3 holdouts
at 50°/60°/80° match all nine pairs and pass. 2×5 matches six of ten pairs at
each of those angles; the outer four remain new endpoint classes, so these
are incomplete candidates, not passes. Explicitly preferring 3×6-derived
alternatives produces clean 2×6 and 3×6 assemblies at both 50° and 60°.
Explicitly preferring the 2×3 donors at 80° also passes on 2×3 and 3×3,
including selection of the repaired donor pair. Across the four qualification
campaigns, 18 complete reconstructions pass, one fails and three 2×5 cases are incomplete.
Thus alternative solutions generalize across the hinge direction, but changing
depth can still require new endpoint classes. The earlier 85° 3×6 contact is
not repaired by this work; whole-environment screening remains mandatory.

The recommended archive is **`table-subunits-preferred/`**, with catalog
`sources-subunits-preferred.json`. It contains exactly the same 276 placements,
but prefers the coherent 2×3 donor family over the old isolated center placements.
This resolves the 55° mixing failure without a solve. The clean-archive rerun
passes all ten 2×3 angles and 3×3 holdouts at 50°/55°/60°/80°.
Its explicit preference is recorded in the manifest;
it is not an unconditional guarantee for other environments.

The first qualification campaign accidentally appended the original 180 donors
again when loading a nondefault archive (456 runtime entries). Every selected
placement belonged to the compiled 276-entry archive; duplicates were unused.
The benchmark now disables implicit donor loading for explicit archives. Final
preferred-table qualification uses exactly 276 entries. Historical reports retain
their truthful runtime inventories and the failed 55° result.

Reproduce preparation with `scripts.prepare_corner_lookup_donors --subunits`
and qualification with `scripts.qualify_corner_subunit_extension`, both via
`just validate-safe .venv/bin/python -m …`. Qualification outputs are
`qualified-2x3.json`, `odd-depth-transfer.json`, `repaired-alternatives.json`
and `repaired-80-transfer.json` under `corner-lookup/`. The compiler preserves
inherited donor hashes and rejects changed donor evidence. The benchmark records
its explicit source-preference policy, all matches/misses, source replay proofs,
and reference/accelerated atom-and-bond equality. All results use cut bp100,
direction 0°, 203 bp source helices; they are not physical validation.

### Original table and qualification details

`experiments/corner_lookup.py` implements an isolated, zero-minimizer reconstruction
for square Corner seams. Its unit is one cut duplex with both reciprocal strand
seams, rather than a whole 2×2 block. Matching requires identical fixed endpoint
atom identities, inserted-residue topology and a proper rigid alignment with at
most 1e-6 nm endpoint residual. A rounded distance fingerprint accelerates the
search; a full identity-bucket fallback prevents bin-boundary false misses.
Reflections, changed phase and changed chemistry cannot be silently snapped to a
stored solution. Whole-model contacts, ring piercings, backbone bonds and bridge
angles still require independent screening after transfer.

The public **Review Corner Placement** command now has isolated exact-lookup and
ring-repair profiles. It retains the complete native Extrude → Make Cluster →
Corner source, records code/input/output hashes and independently replays saved
review journals. No candidate becomes a part, atomistic reference, normal display,
export or simulation input. Normal Corner placement remains unchanged pending the
molecular-geometry authorization gate.

The repair profile uses fixed duplex rings and rigid inserted-ring bodies, seed
8512026, up to 24 multistarts per implicated seam and 800 closure iterations per
trial. It accepts a trial only when ring-piercing count decreases without a severe
contact, backbone-envelope or bridge-angle failure. The 85° depth comparison
removed both piercings in five trials and independently replayed; the final
screened maximum backbone bond was 0.192071 nm and maximum bridge-angle deviation
was 1.902454°. This is geometric screening, not NAMD qualification.

The final table compiler admits only donors with complete native source histories
and independently replayed public review journals. Exploratory scan coordinates
are not the publication source. `scripts/prepare_corner_lookup_donors.py` prepares
the donors; `scripts/compile_corner_lookup.py` produces and losslessly reopens the
numeric archive under `.development-artifacts/corner-lookup/table/`.
`scripts/qualify_corner_lookup.py` serializes cross-section, phase, direction,
fresh-process and A/B review checks through the desktop resource guard.

The completed archive contains **180 entries / 180 endpoint buckets** (5.39 MB),
from 20 independently replayed donors: 2×8 depth and 2×1 controls at each of
45–90° in 5° steps. This is not coverage of arbitrary angles, honeycomb, sequence
variants or arbitrary cut phases. A hit uses no optimizer; a missing endpoint
class raises `LOOKUP_MISS`, and a failed assembled screen raises `LOOKUP_INVALID`.

| Qualification campaign | Cases | Valid hits | Misses | Invalid hits |
|---|---:|---:|---:|---:|
| 1×2, 2×1, 2×2, 2×4, 4×2, 4×4; all ten angles | 60 | 59 | 0 | 1 |
| 2×8, 8×2, 4×8, 4×1, 2×3, 3×3; 45/85/90° | 18 | 11 | 6 | 1 |
| 1×2, 90°, cut bp84–115 | 32 | 1 | 31 | 0 |
| 2×2, 45/90°, directions 0/90/180/270° | 8 | 2 | 6 | 0 |

The significant transfer failures are **85° 4×4 and 4×8 severe contacts** below
0.08 nm, despite exact endpoint matches and no lookup ring piercings. The native
4×4 baseline was clean in this run. Thus a valid isolated seam is insufficient
to guarantee validity in a wider environment. The separately replayed 4×4 A/B
review exposes three candidate contacts. Both odd-width shapes missed at all
three tested angles. Only bp100 matched in the phase sweep; all six nonzero
direction cases missed. Native display construction independently failed in
seven phase cases (84, 87, 97, 98, 101, 108, 109) and three direction cases
(45°/270°, 90°/90°, 90°/180°). These native failures are retained separately from
lookup misses; recorded sources still passed independent history assessment.
Native optimizer outcomes can vary between independently constructed sources.

Median elapsed seconds, cold geometry caches but warm Python/JIT, 203 bp source
helices; authoring, startup and UI are excluded:

| Starting cross-section | Native atom build | Lookup atom build | Full screen |
|---|---:|---:|---:|
| 1×2 | 1.01 | 0.56 | 0.53 |
| 2×2 | 2.06 | 0.97 | 1.31 |
| 2×4 | 4.38 | 1.92 | 2.62 |
| 2×8 | 9.92 | 4.50 | 5.53 |
| 4×4 | 9.05 | 4.06 | 5.33 |
| 4×8 | 21.37 | 9.45 | 10.74 |

An additional isolated `FastLookup` experiment skips initialization subsequently
overwritten by the stored coordinates. Every atom field and bond equals the
reference lookup in tested builds. Median placement falls to 3.01 s for 2×8,
2.88 s for 8×2 and 6.68 s for 4×8; screening remains additional. This experiment
is not the public review provider or production provider.

Three fresh-process reference trials each measured median process wall times
of **2.63 s for 2HB** and **10.61 s for 16HB**. Timed import/decode/table/build/
screen portions were 2.23 and 9.95 s respectively. OS and Numba disk caches may
be warm; source authoring and UI are excluded. The under-five-second goal for
complete larger operations is **not achieved**, even after eliminating solving.

Machine-readable evidence is in `.development-artifacts/corner-lookup/`:
`summary.json`, `scaling.csv`, `scaling.png`, `qualified.json`, `large.json`,
`phase-sweep.json`, `directions.json`, and `lookup-*.json-cold.json`. Donor and
prepared review journals are compressed JSON in that folder and `donors/`.
No new part was published, and normal Corner placement remains unchanged.

Validation: 11 focused backend tests and nine frontend tests pass. Both Chromium
app contracts pass: current-part/prepared lookup and repair reviews preserve the
open part, and the rejected 4×4 contact review opens directly and exposes its
junction. The 2HB, repair and contact views were visually inspected. An initial
combined browser run timed out during its optional inspection pause; separating
the direct-link contract completed successfully. A subsequent focused capture
scrolls back to the molecular panels after selecting a junction. Test workspaces,
browser profiles, screenshots and caches live under launcher-owned temporary
roots and are removed with explicit absence checks. Task main.js LOC delta: 0.

Review entry points in a running local app:
`http://localhost:5173/?geometryReview=corner-lookup-85-repair` and
`http://localhost:5173/?geometryReview=corner-lookup-85-contact`.
These are read-only derived comparisons, not newly authored parts.

## Apply progress and future validation sources — November 28, 2026

Apply can now be clicked while its matching preview is being prepared. It locks
parameters, follows the actual preview stream, then commits that prepared token
once. The popup stays open through native routing/fitting, prepared-result reuse,
server commit and display refresh. A document reset invalidates pending work;
errors leave an explicit message instead of presenting success. Commit progress
uses observed preparation work for 0–80%, then commit/display milestones for
80–100%, so it does not run backwards during Apply. These are stage weights,
not an elapsed-time prediction; approximate fit-time estimates remain separate.

Preparation reports whether both posed/straight native projections have exact
cached placements. On a miss it explains that individual fits may require search
and new angles/phases/cross-sections can take longer. This is an observed native
cache result, **not a claim that the experimental 180-entry table is enabled in
normal Corner placement**. No fitter or molecular policy changed.

`backend/library/corner_lookup_sources.py` defines a versioned sidecar catalog
supporting multiple numeric source tables. Each placement binds endpoint atom
identities, chemistry, anchors and full-precision coordinates to a SHA-256
subject; it retains the source construction identity and hashed process artifact.
Validation receipts record engine/version, verdict, protocol, scope, conditions,
criteria, reviewer/date and evidence. oxDNA receipts require topology, starting
configuration, input, trajectory, report and atomistic-mapping artifacts. Hashing
streams large evidence files; paths must remain under the portable evidence root.

Validation of one subject does not validate a whole table, another sequence or a
transferred cross-section. Conflicting/incomplete receipts do not satisfy a
passing-engine filter. Coarse-grained entries cannot supply atomistic lookup;
oxDNA-relaxed atomistic sources additionally require a recorded conversion.
This metadata infrastructure verifies evidence identity, not the scientific
adequacy of a protocol or an automatic authorization to promote its coordinates.
Exact endpoint matching, full assembled screening, replay and geometry approval
remain required. No simulations were launched and none of the current entries
has oxDNA validation.

Create or verify the separate catalog without rewriting the qualified archive:

```bash
just validate-safe .venv/bin/python -m scripts.catalog_corner_lookup
```

The default output is `.development-artifacts/corner-lookup/sources.json`.
Existing catalogs are verified, never overwritten. `load_catalog(path, root=...)`
verifies archive/evidence hashes and bindings. The isolated
`experiments.corner_lookup_catalog.load_libraries(path, root=..., engine='oxDNA')`
admits only atomistic entries with passing oxDNA receipts and the current provider
identity; it returns no eligible libraries for the current unvalidated catalog.
Without an engine filter it exposes the existing candidate entries, still subject
to `Lookup.build_validated` and its whole-model veto. This optional adapter leaves
the previously replayed numeric tables and journals unchanged.

Verification: 14 distinct focused backend tests pass across the native prepared
commit/history and catalog/progress runs; 20 frontend tests pass. The actual app
was exercised by clicking Apply before completion: controls froze, native
preparation completed, exactly one Corner was recorded, and commit/display stages
advanced monotonically to 100% with no console errors. The popup was visually
inspected during its uncached search. All 29 `just smoke` checks pass. Earlier app
attempts encountered a closed popup during development and an unsuitable
fieldset-disabled test matcher; the final stable run checks the disabled input
and passes. All owned browser roots were explicitly verified absent after cleanup.
The real source catalog reopens with 180 candidate entries and zero oxDNA-eligible
libraries. Task main.js LOC delta: 0.
