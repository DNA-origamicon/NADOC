# Delta cluster integration

Updated 2026-12-04. Delta uses the shared Alpine password/Duo connection component,
GPU-list renderer and Slurm execution adapters. NAMD also shares its checkpoint
journal and verified downloader.
It has an independent authenticated worker and session; API reloads preserve login.
The fixed NCSA login host is checked against published host-key fingerprints.
Passwords are never saved in profiles or browser storage.

Select **Delta** in any supported engine's Clusters card to reveal its login pane. NAMD and oxDNA
New job wizards offer Delta GPU selection with free/total GPUs, estimated wait
and partition time limit. Selection updates the corresponding Clusters card. The allocation
account is filled automatically when the connected user has one GPU allocation.
Wait estimates use that user's recent Slurm starts; insufficient history displays
unknown. Occupancy is not a start-time guarantee. AMD GPUs are unavailable for CUDA
engines. SNUPI and mrDNA reuse their Alpine resource-review wizard, with Delta
availability, account, partition limits and allocation-default QoS. Part and assembly
hosts use the same launch APIs and preserve the same selected target.

SNUPI/mrDNA save the cluster under `remote.settings.cluster_name`; oxDNA and NAMD
save it at the job's top level. Shared session resolution supports both forms.
SNUPI/mrDNA require absolute paths to an installed remote Python environment;
mrDNA also requires ARBD, exactly as on Alpine. These environments are checked
before submission, never substituted with local execution. Their native Delta
compute-node runs have not yet been qualified.

oxDNA uses the existing stage renderer and patched cluster build. The build API
accepts `cluster_name=delta`, an exact GPU account, a Delta partition and walltime;
Delta defaults use verified `gcc-native/14`, `cuda/12.9`, `cmake/3.31.8` modules and
CUDA architectures 80/86/90. It resolves project storage before staging. Remote
oxDNA jobs use scheduler evidence, cancellation, persisted submission receipts,
and staged result retrieval. Completion requires Slurm exit 0:0, the engine-chain
completion marker and every stage's final configuration. Interrupted cluster oxDNA
runs require a new copied job; they cannot silently launch a desktop resume.

Submission, download, restart and activity text use the saved cluster identity.
Progress also carries the selected destination before Slurm returns its job ID.

NAMD preparation preserves the selected cluster, partition, account and wall time.
Preparation uses desktop RAM when available, otherwise a Delta allocation with an
explicit memory request. Prepared jobs expose Submit to Delta. Submission checks
live account membership, partition access and wall-time limits, stages the native
package, checks `sbatch --test-only`, then submits. Delta uses its allocation's
default QoS, not Alpine's GPU QoS. Work paths resolve from the GPU account's project
code under `/work/nvme/<project>/nadoc/<user>/<job>`; launch requires that writable
project directory. Unsupported site/custom storage layouts fail explicitly.

Saved jobs retain `cluster_name=delta`. The legacy `execution_target=alpine` value
identifies the shared Slurm execution lane internally. Session selection for
submission, polling, cancellation, resume, deletion, preparation recovery, output
downloads and frame refresh follows `cluster_name`, never the active radio button.
NAMD downloads through the authenticated worker are orchestrated by the API and use
the shared checksum/resume machinery. oxDNA retrieves a staged output archive with
path/type checks; SNUPI/mrDNA use their existing solver result collectors. The shared
background supervisor reconciles these engines even with their browser panels closed.

Live NAMD energy, temperature, pressure, volume and step/timing measurements come
from Delta. **Display MD → Refresh** fetches a current checkpoint, exposes its
single-frame trajectory (including minimization), and runs canonical local pairing
analysis on the downloaded frame. Structural metrics are advisory snapshots, not
production-checkpoint qualification. Local runs also expose Refresh. The preparation
popup owns one progress token, so admission updates do not leave an orphan operation.

## Live evidence

The user-requested local job `5651e8dd0039` was stopped; its inputs and outputs were
preserved. A separate native copy `c8a1e9abcb22` was prepared with recorded short test
settings and submitted through `/api/md/jobs/{id}/submit-remote`.

- Slurm `24999854`, `gpuA100x4-interactive`, one GPU, ten-minute cap, node `gpua021`.
- CUDA NAMD 3.0.2 module `namd/3.0.2-singlenode`; finite energies and advancing steps.
- Live metrics included step 1103, total energy −1,974,683.5861 kcal/mol and 0 K
  during minimization (not a dynamics temperature failure).
- Explicit Refresh fetched step 2000 and 472,393 atoms. A display resolver omission
  that excluded minimization was fixed and regression-tested.
- Explicit cancellation confirmed by Slurm after 2m08s. All 13 output files,
  2,819,551,269 bytes, downloaded and verified. The short test intentionally used
  frequent frames; this is not the normal production output cadence.
- Canonical analysis of downloaded output reported C1′ and relative Watson–Crick
  pairing fractions of 1.0, no error, and `blocking=false`.

Evidence is local under `.development-artifacts/delta-integration/`. These checks
establish software execution/transfer behavior, not physical equilibration. Shared
executor restrictions (including unsupported remote declash rebuilds and unqualified
specialized protocols) remain enforced. Full remote preparation under desktop memory
pressure, preemption, every GPU model and long production runs require separate live
qualification; their shared routing and contracts have focused software coverage.

A second native copy, `5c6c2ef5fd0a`, used recorded `minimize=2000` and
100-step relaxation-stage overrides with sparse frames. Slurm **24999997** completed
with exit **0:0** in **2m20s** on `gpua001`; all 22 stage logs contain NAMD's end-of-program
marker. Startup confirms NAMD 3.0.2 multicore-CUDA on NVIDIA A100-SXM4-40GB. A refresh
during NPT dynamics retrieved step 100 of the active stage and produced advisory
C1′/relative-WC pairing fractions of 1.0; measured temperature was 290.2369 K.
Submission deliberately omitted `cluster_name` to verify saved Delta routing. NADOC
finished local processing and marked the job completed after verifying all 222 files
(1,253,939,188 bytes). Both disposable jobs were removed through the native delete
API after retaining compact evidence; the original stopped user job is unchanged.

Focused validation covers connection/discovery, allocation directives and time caps,
shared execution and checkpoint/frame helpers, preparation, job controls and popup
ownership. Browser tests cover all four connection-card radios, wizard selection and
local Refresh, plus saved Delta card resources/status. Browser backends set
`NADOC_DISABLE_MD_SUPERVISOR=1` so their shared workspace cannot cause them to
adopt live user jobs or process real deletion receipts. Six isolated App boot
smoke checks pass.

## Additional engine validation — 2026-12-04

Part and assembly browser tests exercise SNUPI/mrDNA Delta resource review and
assert the actual submission payload (cluster, allocation, partition and empty
allocation-default QoS). A separate assembly oxDNA wizard test confirms Delta GPU
selection updates its card and submits the correct target. Remote launch calls are
intercepted in these browser tests; they establish UI/API contracts, not native
solver execution. Construction fixtures use native recorded commands and independent
replay, then are removed by test teardown.

The patched oxDNA installation build **25000823** remains PENDING (Priority) on
`gpuA100x4-preempt,gpuA40x4-preempt`, with one GPU, 8 CPUs, 32 GiB and a 20-minute
execution cap. Persistent installation target:
`/projects/bkhc/nadoc/jjohnson14/nadoc_builds/oxdna-adaptive/install/bin/oxDNA`.
Neither build success nor an oxDNA compute-node run is claimed. SNUPI/mrDNA still
need installed remote Python/ARBD environments before native Delta qualification.
Custom NAMD build endpoints also accept Delta allocations; the live NAMD validation
above uses the site's installed module, not a custom build.

Focused backend checks cover receipts, cancellation, terminal result validation,
background collection, build directives and session isolation. Focused frontend
checks cover destination labels, solver resources and queued/retry controls.
The five pre-existing oxDNA panel timing assertions were resolved in ISSUE-300
on December 5 (148 panel tests pass); unrelated repository Ruff errors remain
outside the Delta change. See local validation
logs under `.development-artifacts/delta-integration/`.

## Site references

[Login](https://docs.ncsa.illinois.edu/systems/delta/en/latest/user_guide/login.html),
[running jobs and charge factors](https://docs.ncsa.illinois.edu/systems/delta/en/latest/user_guide/running_jobs.html),
[data management](https://docs.ncsa.illinois.edu/systems/delta/en/latest/user_guide/data_mgmt.html).
Partition charge factors are site-specific; rates are not copied from Alpine.

## Skip acceleration and welcome activity — 2026-12-04

Read-only inspection of the user's completed NAMD job `181711cd66d7` (Slurm
25000605) confirms skip acceleration ran on Delta. Slurm reports COMPLETED, exit
0:0, elapsed 34m14s. The native log records bridges after k=0.5 p25 (3 chunks),
k=0.1 p25 (3), k=0.01 p10 (4), and MGHH-only p25 (3): 13 later relaxation chunks
bypassed. This is evidence of accelerator operation, not independent physical
convergence certification. No simulation was restarted or altered for this check.
The shared DNA accelerator still requires energy AND Watson–Crick plateau evidence;
missing health evidence holds the stage. Production segments are ineligible.
Remote selection is fixed at submission; changing a local toggle cannot alter a
submitted Delta script. Delta-specific staging/generation and browser-control
regressions cover this contract.

Welcome activity now includes saved cluster identity for NAMD, oxDNA, SNUPI and
mrDNA, resolves GPUs from the selected cluster profile, and preserves remote oxDNA's
execution target. Part and assembly rows display Delta GPU badges and scheduler
information while active; badges clear after completion. The endpoint continues to
list running/preparing jobs, not idle prepared jobs. Job 25000605 has completed and
therefore correctly does not appear as currently running.

Validation for the skip/welcome update: 8 active-job API tests, 109 executor tests,
56 Slurm-script tests and 3 toggle-target tests pass; 85 activity/library frontend
tests pass. Browser checks verify Delta control labeling, part/assembly welcome
badges and badge removal after completion. The accelerator's scientific thresholds
and geometry are unchanged. `main.js` LOC delta for this update: 0.
All six isolated App boot checks pass; test artifact inventory is empty.
