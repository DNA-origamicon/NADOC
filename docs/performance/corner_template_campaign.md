# Unattended Corner template campaign

Run from the NADOC repository root with its `.venv`. The runner automatically
uses `scripts/validation_guard.sh`: one case worker at a time, followed by a
fresh replay worker. No agent, network access, browser, or model API is needed.
It uses the existing compiled closure objective when available; binaries and
runtime tables are pinned with the Python implementation.

## Start and resume

```sh
.venv/bin/python -m scripts.run_corner_template_campaign init \
  --authorization 'A/B testing authorized'
.venv/bin/python -m scripts.run_corner_template_campaign run
.venv/bin/python -m scripts.run_corner_template_campaign status
```

The authorization argument records an actual scoped user grant; typing it does
not substitute for obtaining one. This session's grant covers these donor
families and isolated transfer/repair. Output defaults to
`.development-artifacts/corner-template-campaign-5deg/`; use `--root PATH` on
**every** command to select another diagnostic destination. No `.nadoc` or
`.nass` candidate is written, and nothing installs results into production.

Defaults enumerate 1,325 cases: 25 angles (30°–150° inclusive, 5° increments)
× (21 honeycomb phases + 32 square phases). The absolute cuts are 84–104 and
100–131 respectively; `phase` is the actual absolute cut modulo 21 or 32.
Each case builds both HC6HB/platform14HB or square2×2/4×4 cross-sections and
includes both reciprocal FORWARD/REVERSE seams. Bend direction is 0°; this is
not an enumeration of arbitrary bend azimuths, sequences or cross-sections.

For a smaller campaign, select angles, families and zero-based offsets **at
initialization**. All choices and solver budgets are immutable within a run.

```sh
.venv/bin/python -m scripts.run_corner_template_campaign init \
  --root .development-artifacts/my-corner-pilot \
  --angles 60 --families square --phase-offsets 14 \
  --authorization 'A/B testing authorized'
.venv/bin/python -m scripts.run_corner_template_campaign run \
  --root .development-artifacts/my-corner-pilot
```

`run --limit 10` processes at most ten outstanding cases; `--only CASE ...`
selects named cases from the manifest. Running again resumes completed work.
An interrupted evaluation restarts deterministically; a sealed evaluation goes
straight to replay. Completed checkpoints are hash-checked before skipping.
`run --retry-failed` explicitly retries worker errors/timeouts, preserving their
old directories under `failed/`. It does not silently repeat exhausted geometric
searches. Change budgets in a **new** campaign to investigate those cases.
`replay` independently reruns all completed cases; `--only`/`--limit` also apply.

## Algorithm and acceptance

1. Save base designs through the existing native history paths. Record each
   Corner operation at its requested angle/cut; reopen and independently replay
   the input histories before building atoms.
2. Audit both native models and each complete reciprocal-strand template.
   Whole-model checks include contacts between templates, neighbouring strands,
   and the surrounding unmodified bundle.
3. For failures, derive the defect interaction graph and identify which fit
   atoms can actually move. Try compatible stored placements on a minimal
   covering set, then a wider implicated set. Endpoint/chemical identities must
   match; fixed anchors are fitted to the existing 1e-6 nm tolerance.
4. If needed, jointly fit both reciprocal strands within connected selected
   groups against all remaining whole-model atoms as fixed obstacles. Try the
   unperturbed start and seeded perturbations, widen the region, and retain
   strictly improving rounds. Recompute the interaction graph after improvement.
5. Mix qualified donor placements into the larger model, repeat the same repair
   algorithm, and export only passing donor contexts. Fresh-process replay must
   reproduce native states, every trial, verdict and numeric table exactly
   before the case enters the verified catalog.

A native cut-plane rejection is recorded per cross-section and independently
reproduced. Other usable cross-sections still run and can contribute templates.
For example, the existing HC platform rejects the 150°/cut98 input because the
plane does not intersect every helix. The loop does not silently lengthen the
bundle or shift the cut to hide this coverage gap.

Default budgets: 32 stored combinations per round, four fit starts per scope,
three improvement rounds, 800 optimizer iterations per group, seed 20261130.
The combinatorial cover search itself is capped at 4,096 subsets and has a
union fallback. A defect with no movable owner is unresolved, never permission
to move the fixed environment. Chemical-gate failures without a clash/piercing
also trigger fitting. The worker timeout defaults to 1,800 seconds **per stage**
(prepare, evaluation, replay), not a global campaign deadline.

Gates are unchanged: severe contacts below 0.08 nm with existing bonded
exclusions, ring-piercing veto, flexible-backbone length and bridge-angle checks.
Both the isolated templates and complete model must pass. Optimizer convergence
is recorded separately; reaching an iteration limit can yield a screening pass,
but does not establish convergence or physical stability. The fitter retains
its existing objective; ring piercing is an acceptance veto, not a new smooth
energy term. Multistart repair can therefore exhaust its budget.

## Outputs and failure handling

- `summary.json` and `coverage.csv`: one row for every planned case, including
  pending, interrupted, timeout, error, verified-pass and verified-unresolved
  outcomes. Per-cross-section input rejections are separate fields, with the
  original preflight reason. Coverage requires both final native donor models and the mixed
  larger model to pass. `verified` alone means exact replay, **not** clean geometry.
- `catalog.json`: explicit paths to verified per-case numeric tables. Tables
  retain donor grouping, exact endpoint clouds, chemical keys and phase metadata.
  Use `FastLookup(root=table, donors=table/'no-donors')` to avoid implicit donor
  search. Combining individually qualified entries still requires whole-target
  validation; these are not universal angle/phase-only solutions.
- `cases/CASE/report.json`: native/final local and whole audits, exact defect
  atoms/bonds/rings, selected regions, per-junction bond and displacement deltas.
- `trials/`: every attempted replacement/refit, including failed trials and
  optimizer termination details. Sparse coordinates are relative to that
  stage's baseline in `coordinates.npz`; recorded indices identify changed atoms.
- `review.html` in each evaluated case: automatically generated shared-frame
  baseline/final/displacement views and representative piercing close-ups.
- `timings.json`: native builds, lookup builds, repair wall time including
  validation, and individual application/optimization times excluding validation.
  These boundaries differ and must not be summed as independent latency phases.
- `inputs.json`, `evaluated.json`, `replay.json`, `complete.json`: input and output
  hashes and independent replay receipt. Incomplete files are never admitted.
- `manifest.json`, `implementation.tar.gz`, `bases/`: frozen configuration,
  authorization/scope, complete executable source/runtime data, dependency list
  and replayable native inputs. Restore the recorded runtime for exact replay;
  numerical differences on another runtime require a separately qualified run.

Errors and timeouts are recorded and the campaign continues with the next case;
`run` exits nonzero when either remains. Unresolved geometry is a completed
experiment, not an execution error. Ctrl-C preserves completed work. Code/data,
input or checkpoint hash mismatches fail closed; do not edit a manifest to
accept changed implementation. Start a new campaign instead.

Storage preflight defaults to 100 MiB/case plus 2 GiB headroom (about 131.4 GiB
for the full grid), with a 5 GiB free-space check before each case. This is an
estimate, not a quota. Sparse trial storage limits duplication; highly defective
cases can exceed the estimate. Use an explicitly chosen filesystem with enough
capacity. Existing output is never silently removed. No simulation is launched.

## Reuse for other applications

The runner/checkpoint layer is separate from the case generator and repair
engine: `scripts/run_corner_template_campaign.py`, `scripts/corner_template_case.py`,
`experiments/corner_campaign_io.py`, and `experiments/corner_campaign_repair.py`.
A different application supplies its replayable inputs, movable selections,
compatibility matching, objective and acceptance oracle. Preserve the same
record → evaluate → independent replay → admit contract. Geometry gates and
scope must be defined for that application; this script does not certify them.

## Isolated-runtime repair — December 1, 2026

The original archive omitted scaffold sequence text assets, `uv.lock`, and
`backend/data`. Import-only checks missed the latter requirements: native builds
compute a display-provider identity that reads them. The initializer now includes
these assets, `pyproject.toml`, and the validation guard. The existing isolated
retry runtime was completed from bytes independently matching base commit
83621683 and the working files, with hashes in `isolation-receipt.json`. The
previously blocked HC110° cut97 case then evaluated and replayed exactly.
Its launcher now prints a 30-second heartbeat, preserves the shared validation
lock, and aborts repeated runtime-file or implementation-check failures.
Rechecking all historical completion hashes can take minutes on the archive
drive; this is I/O verification, not a solver stall.

## Parallel continuation — December 1, 2026

The prepared `corner-template-campaign-frozen/run-sweep.sh` launcher now runs
four independent cases concurrently through `scripts/run_corner_campaign_parallel.py`.
One coordinator owns the campaign lock and aggregate files; each worker slot runs
prepare → evaluate → fresh-process replay serially for its own case. The existing
8 GiB validation scope still encloses the whole group. Do not start multiple serial
coordinators against the same campaign.

This continuation uses one numerical-library thread per worker. That setting
**can change optimizer trajectories**: three of four historical fits failed
bit-exact replay when only their thread configuration was changed. Keeping the
original numerical thread settings reproduced all four historical cases exactly
in parallel, but oversubscription made that replay-only batch take172.25s.

The selected configuration instead performed fresh evaluation AND independent
same-configuration replay: all four cases passed geometry and exact replay in
117.77s, versus340.76s summed from their earlier serial worker timings (~2.89×
observed batch throughput). This small historical comparison combines scheduling
and numerical-runtime changes; it is not a pure parallel-scaling measurement.
Observed group memory peak during sampling was1.80GB, inside the8GiB cap.
Four focused tests cover thread-environment handling, timeout cleanup, failed
replay exclusion and interrupted-evaluation resume. A subsequent run correctly
skipped all four verified cases. Raw data: [parallel validation](raw/corner-parallel-2026-12-01.json).

Completed historical cases are never overwritten. The launcher passes
`--restart-evaluated`: an unfinished evaluation from a different numerical
configuration is archived before recomputing. An interrupted evaluation from the
same configuration can resume at replay. Every new completion seals an
`execution-context.json` with its exact numerical thread environment and links to
an `orchestrations/` execution record containing coordinator source, hash,
configuration and outcomes. Per-case disposable display caches are removed after
workers stop. Revalidation must use that case's recorded environment; a default
serial replay is not interchangeable across numerical cohorts.

Ctrl+C stops every active worker process group and preserves checkpoints. Re-run
the same launcher to resume. `--workers 2` selects a smaller pool. The coordinator
checks existing completion hashes at startup and new completions on admission;
it avoids an additional full-archive reread at exit. Progress is printed during
startup verification and every30seconds during computation.

## Completed coverage and targeted retries — December 2, 2026

The original sweep passed 1,226/1,325 cases. Explicit follow-up cohorts now
supply passing, exactly replayed results for every remaining angle/phase case:

- 95 HC gaps (14 preparation errors, 14 empty-anchor extraction errors and
  67 large-input plane rejections): native recorded strand resizing adds 84 bp
  below and 126 bp above the original donors, preserving history, cut position,
  angle and phase. Donors become 378 bp (small) and 350 bp (large). The first
  14 retain at least 115 bp per cleared side; the remaining 81 retain at least
  86 bp. All pass using the original fitting budget.
- Four square cases (95°/bp126, 120°/bp126, 125°/bp127, 135°/bp103): unchanged
  donor inputs, 24 starts per scope, six improvement rounds and 1,600 iterations.
  All small/large/mixed checks and independent replays pass.

Combined diagnostic coverage is **1,325/1,325**, with zero final clashes or
piercings under the unchanged acceptance gates. The original campaign is not
rewritten: each selected result records its donor/runtime cohort and evidence
path. These results do not certify arbitrary sequences, bend azimuths,
cross-sections, physical stability or production-table integration.

Portable counts, budgets and timings are in
[the resolution metrics](raw/corner-coverage-resolution-2026-12-02.json).
Local evidence is in `.development-artifacts/corner-remaining-85-20261202/`:
`prepare_remaining.py` records cohort selection and preflight;
`run_remaining.py` executes the frozen workers; `collect_resolution.py` checks
follow-up completion hashes and assembles `combined-coverage.json` and
`combined-coverage.csv`. The prior 14-case cohort remains under
`.development-artifacts/corner-duplex-support-14-20261202/`.

## Continuity workflow (December 2, 2026)

`scripts/run_corner_continuity.py` implements an isolated, resumable workflow:

1. Rank neighboring configurations and split candidate branches at topology/key
   changes, flagged discontinuities, missing edges, or donor-cohort changes.
2. Refit each flagged edge from either neighboring solution. Require the unchanged
   isolated-template and whole-model clash, piercing, backbone and angle gates,
   exact outside coordinates/topology, and at least 0.02 nm improvement toward
   the donor. Each direction is a separate trial; do not apply reciprocal results
   simultaneously. The next-stage donor selector keeps independent proposals.
3. Withhold middle solutions in compatible three-point intervals. Replace **all**
   withheld fit coordinates with a neighbor before constructing the closure
   reference. Interpolate inserted-residue poses with SLERP and free phosphate
   coordinates linearly. Test both direct realization and local projection.
   Acceptance additionally requires RMSD <= 0.05 nm and maximum displacement
   <= 0.2 nm against the withheld reference. These are reconstruction tolerances,
   not a physical-stability claim.
4. Independently repeat each trial in another process. Qualify interpolation-only
   removals in every recorded alias context, retain every donor knot, and reject
   recipe cycles. Package a portable decoder and recipes without withheld movable
   coordinates. Count metadata and decoder overhead as well as numeric arrays.
   Keep projected solutions as stored conformations. Recommend the existing exact
   package whenever recipe overhead outweighs savings.

The numerical solver uses the pinned compiled runtime from the earlier campaign.
Inputs, scripts and dependencies are hashed. Workers cap numerical libraries at
one thread; at most four processes run inside the serialized validation scope.
Ctrl-C terminates child process groups. Repeating `run` verifies and skips sealed
cases, then restarts incomplete cases. A failed case produces a nonzero exit code.
The donor selection is frozen once interpolation starts. Use a new root to change
budgets, thresholds or code; existing manifests are immutable execution recipes.

```bash
# Balanced qualification panel (48 cases by default).
.venv/bin/python scripts/run_corner_continuity.py init \
  --root .development-artifacts/corner-continuity-new
.venv/bin/python scripts/run_corner_continuity.py run \
  --root .development-artifacts/corner-continuity-new --workers 4

# Full eligible queue; use a distinct root.
.venv/bin/python scripts/run_corner_continuity.py init \
  --root .development-artifacts/corner-continuity-full-new --all
.venv/bin/python scripts/run_corner_continuity.py run \
  --root .development-artifacts/corner-continuity-full-new --workers 4
.venv/bin/python scripts/run_corner_continuity.py status \
  --root .development-artifacts/corner-continuity-full-new

# Optional offline A/B review from the saved evidence.
.venv/bin/python scripts/report_corner_continuity.py \
  --root .development-artifacts/corner-continuity-new
```

The prepared full queue contains 4,453 trials (2,348 directional refits and 2,105
withheld reconstructions), not 4,453 certified solutions. Dependency-safe holdout
selection retains donors and avoids overlapping target models. The 32,036 branch
segments are candidate partitions; their interiors are not certified continuous
geometry. Fractional bp/angle positions still need whole-model screening. The
current data covers 30–150 degrees only.

Initial qualification: `.development-artifacts/corner-continuity-workflow-20261202`.
All 48 trials replayed exactly. All 24 refits passed, with median distance to the
unchanged donor falling from 1.1878 to 0.1462 nm (median per-trial reduction 88.0%).
These are independent alternatives, not proof that simultaneously replacing all
library entries improves the entire graph. Of 24 withheld solutions, five passed
without projection, two passed after projection, and 17 retained their originals.
All five direct successes were smooth angle intervals; each had one recorded
alias, so this panel does not demonstrate transfer to a different environment.
All-context qualification and portable decoding replay passed for those five.

Stored conformers fell from 34,506 to 34,501 in the diagnostic recipe package, but
combined package size increased from 144,782,536 to 144,808,836 bytes (+26,300,
including decoder/recipe overhead). **Keep the existing exact compact library.**
The workflow supports measuring whether a larger set amortizes this overhead; it
has not yet established additional net compression or real-time preview speed.
No production lookup, source design, topology, or geometry lock was changed.

## Shared representatives at fixed configuration (December 3, 2026)

The full continuity sweep completed all 4,453 trial evaluations and their case
replays: 2,287/2,348 refits passed and 294/2,105 withheld reconstructions passed
(62 direct, 232 projected). The interpolation package removed 62 conformers but
increased lookup-package size by 274,940 bytes. Its final package-replay receipt
is absent; the replay log reaches all 62 candidates but does not record successful
completion. Do not promote that package or treat it as independently certified.
The original exact library remains the baseline for representative consolidation.

`consolidate_corner_library.py` tests a different reduction: at each fixed
family/angle/phase, use fewer stored conformations within each **identical ordered
endpoint/chemistry class**. Candidate representatives include both existing
conformations and replayed accepted refits. Test one representative first; when
that fails for a class containing three or more conformations, try assignments
with two through n−1 representatives, ordered by increasing count, with a bound
of 500 assignments. This is a bounded search, not a global minimum proof.

Each configuration is a separate worker. All aliases of a class are substituted
together in their recorded contexts. Later class substitutions are tested against
the already consolidated models. Unchanged clash, piercing, backbone and angle
gates apply to the entire models and isolated reciprocal templates. Every changed
context is audited again at the end; outside coordinates and bonds remain exact.
Failed substitutions restore the previous context. A fresh process repeats the
full sequence and compares reports/coordinates exactly before packaging.

The numeric package uses the existing exact-library format; no interpolation
runtime is necessary. Preserve every alias, all endpoint anchors, and every
untested original conformation. Replacement provenance identifies the tested
representative. Two workers are the default because multiple whole contexts
are retained per configuration. Input/code hashes, locking, child-process
cancellation and sealed-case resume support unattended execution.

```bash
# Four-configuration diagnostic panel.
.venv/bin/python scripts/consolidate_corner_library.py prepare \
  --root .development-artifacts/corner-representatives-new
.venv/bin/python scripts/consolidate_corner_library.py run \
  --root .development-artifacts/corner-representatives-new --workers 2

# All configurations with redundant conformations; separate output root.
.venv/bin/python scripts/consolidate_corner_library.py prepare \
  --root .development-artifacts/corner-representatives-full-new --all
.venv/bin/python scripts/consolidate_corner_library.py run \
  --root .development-artifacts/corner-representatives-full-new --workers 2
```

Repeat the same `run` command after interruption. Original libraries, authored
structures and production lookup remain unchanged. This validates only recorded
contexts, not generalization to unseen cross-sections. The full exact-coordinate
library contains 34,506 conformations in 22,718 endpoint classes; reaching one per
class everywhere would remove 11,788 conformations (34.2%), but this is only a
ceiling for this representation, not an achieved reduction or a fundamental bound
on other parameterized representations.

The independently replayed four-configuration panel is at
`.development-artifacts/corner-representative-pilot-20261203-v3/`:

| Configuration | Stored before | Stored after | Endpoint classes |
|---|---:|---:|---:|
| HC, 35°, bp 87 | 24 | 18 | 18 |
| HC, 35°, bp 96 | 23 | 17 | 17 |
| Square, 115°, bp 119 | 30 | 16 | 15 |
| Square, 115°, bp 107 | 33 | 19 | 19 |
| Total | 110 | 70 | 69 |

All 12 recorded contexts pass after joint substitution, with zero severe clashes
or piercings; outside coordinates/bonds remain exact. Sixty-eight classes retain
one conformation; one class retains two. At square 115°, bp 119, helices 5↔21 and
13↔29 share an endpoint class. None of its three original shapes passes as the
sole representative in the already consolidated contexts. A two-shape assignment
passes: one shape covers three aliases, the other covers the remaining native
placement. The search accepted this assignment after testing 21 candidates/
assignments including the three singleton attempts. This is a conditional result
for the recorded contexts and preceding choices, not proof that every possible
joint refit would require two shapes.

Eighteen refit candidates were included, but all selected representatives were
existing library conformations. Thus this panel demonstrates the benefit of
context-validated consolidation, not an additional compression benefit from the
new refits. The full package preserves all untested entries: 34,506→34,466 stored
conformations, 144,782,536→144,671,253 bytes including metadata (**111,283 bytes
saved**). No runtime interpolation/projection is required for these replacements.

The earlier one-representative-only panel (`...-v2`) removed 39 conformations;
`...-v3` independently replayed the additional two-representative search and
reused the other three sealed cases with explicit source/seal/worker hashes.
The full 1,230-configuration queue is prepared separately under
`.development-artifacts/corner-representative-full-20261203/`; it has not run.

[Portable results](raw/corner-representatives-2026-12-03.json).


## Completed representative consolidation and interactive review — December 3

All1,230 queued configurations completed and independently replayed. Conformations:
34,506→22,736 (11,770 removed,34.1%). Combined numeric/metadata storage:
144,782,536→110,543,106 bytes (23.6% smaller). All3,512 changed whole-model contexts
pass; independent package verification and8-case native-auditor spot checks pass.
22,700 endpoint/chemistry classes use one representative;18 retain two.

Joint refitting of these18 square-lattice classes is **deferred future development**
by user request. Existing singleton choices caused clashes in18 classes and piercing
in12; no dedicated refit candidates existed for them. This is not an infeasibility
proof. Future searches should optimize jointly against all recorded contexts and
retain existing geometry checks, fixed endpoints and independent replay.

The experimental Help viewer is available at **Help → Experimental → Corner
solutions · bp transitions**. Select HC6/14 or square4/16, angle, and helix pair.
Play/step through phases, scrub compatible transitions, and compare the previous
case ghost and C1′ displacement lines. Hover atoms for visible helix/base labels.
Only seam terminal/insert bases and intra-residue bonds are shown; the rest of the
whole model was checked upstream. Original donor world coordinates stay fixed.
Morphing uses matching seam roles, not persistent nucleotide identity; changes in
insert topology switch discretely. Intermediate animation is not solved geometry.

Prepare local review packets from the verified package:

```bash
.venv/bin/python -m scripts.export_corner_phase_viewer --root .development-artifacts/corner-representative-full-20261203
```

The100 angle/cross-section packets live under that root's `viewer/`. To use another
local copy, set `NADOC_CORNER_PHASE_VIEWER` to its viewer directory. Packets contain
source aliases, endpoint-class mappings, exact diagnostic coordinates and hashes;
they are not authored designs. Results remain outside production Corner geometry.


### Bundle context and BP-location scrubbing

The Help viewer now defaults to **HC 6HB · bundle**, with **Square 2×3 · bundle
window** as the second choice. The latter filters six paired helices from each
verified4×4 donor; it is not a new, independently solved2×3 structure. Original
visible helix labels, molecular coordinates and saved seam choices are preserved.
No new fitting, structure authoring or production geometry is introduced.

Both views provide25 angles from30–150°,21/32 recorded bp cases, fractional
BP-location scrubbing, playback, and8/16/32bp or whole-arm context. Duplex
backbone/base-pair guides use recorded C1′ coordinates. Arm tips are independently
checked against the verified seam endpoints to1e-6nm during export. Matching
context atoms use visible helix label, polarity and terminal-relative bp offset
so duplex tips remain attached to the interpolated seam; changed seam
topology snaps the associated arms as well. Intermediate frames remain unsolved
visual aids. The camera stays fixed while scrubbing or playing; Fit case and Fit
all bp are explicit controls. Earlier seam-only views remain available.

After the original packet export, add bundle context with:

```bash
.venv/bin/python -m scripts.export_corner_bundle_context --viewer .development-artifacts/corner-representative-full-20261203/viewer
```

The command uses two bounded workers under the validation guard. It records exact
source input/atom hashes, its implementation, output hashes, square selection rule,
and endpoint agreement; no arbitrary source path is exposed by the Help API.

## Runtime preview integration (December 3)

The compact representative library is now packaged in
`backend/library/corner_tables/representatives-v1` and used by Corner preview.
`export_corner_preview_library.py` verifies the full package receipt and exports
50 family/angle shards without changing coordinates. Numeric placement happens
only in a disposable worker, followed by the original individual-template and
whole-model audits. Failed gates/misses invoke the bounded local repair workflow;
geometry is never accepted from coverage alone. Existing authoring and Apply
paths remain intact. No new library consolidation/refinement campaign was run.

See [the master metrics](operations.md#compact-library-in-corner-preview--december-3-2026)
for timings, reproducible commands, remaining latency and generalization limits.
