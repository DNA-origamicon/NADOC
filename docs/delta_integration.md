# Delta integration preparation

Researched 2026-12-03. Status: offline UI preparation; **Delta execution is not
enabled or validated**. In NAMD → New job → Where it runs, expand “Delta
(NCSA / ACCESS) — setup pending”. The checklist does not select an execution
target, connect, submit, or consume allocation. Existing Alpine controls remain.

## Information needed after allocation approval

- NCSA site username and working NCSA Duo enrollment. The ACCESS identity may
  differ from the site username. Passwords belong in authentication UI, not in
  repository configuration or chat.
- Output of `accounts`: exact GPU Slurm account, local project code, allocation
  entitlement and expiry. Do not infer a Slurm account from an ACCESS award ID.
- Confirmed writable project and work directories and `quota` output; local
  result destination and available space for trajectories.
- An interactive login with the user available for Duo, to inspect modules,
  permissions, scheduler associations and storage. No credentials are needed
  for the offline preparation shipped here.
- An approved small existing simulation package for the first comparison and
  a GPU-hour budget for validation. Preserve its construction provenance and
  use the same package, protocol, seed and software version as Alpine.

## Verified site requirements

SSH uses `login.delta.ncsa.illinois.edu`, NCSA password and NCSA Duo; general
SSH-key login is disabled. Existing keyboard-interactive handling is a reuse
candidate, but its prompts need a live test. See [Delta login](https://docs.ncsa.illinois.edu/systems/delta/en/latest/user_guide/login.html).

Delta uses Slurm. Start with one GPU in `gpuA100x4`; NVIDIA alternatives include
`gpuA40x4`, `gpuA100x8`, and `gpuH200x8`. Published production limits are 48 h;
interactive queues allow 1 h and only one interactive job per user. Queue charge
factors differ. Specify the account explicitly; do not carry Alpine QoS names or
SU rates across. Preemptible queues require checkpoint-aware workflows. Filesystem
dependencies belong in Slurm constraints. See [Running jobs](https://docs.ncsa.illinois.edu/systems/delta/en/latest/user_guide/running_jobs.html).

The current storage table identifies `/projects` for project data and `/work/hdd`
for working I/O. Node-local `/tmp` is removed after the job. Some prose still uses
`/scratch`; confirm resolved paths and filesystem constraint labels on the live
system. Project codes and Slurm account names are distinct inputs. See
[Data management](https://docs.ncsa.illinois.edu/systems/delta/en/latest/user_guide/data_mgmt.html).

Discover software with `module spider`; a compatible GPU-resident NAMD build is
not established by these docs. Verify version, CUDA dependencies, launch flags,
and any NADOC-required build features before molecular execution. Heavy builds
belong in an allocation. See [Installed software](https://docs.ncsa.illinois.edu/systems/delta/en/latest/user_guide/software.html).

## Remaining engineering before enabling execution

| Area | Current code / required change |
| --- | --- |
| Profiles | `backend/core/cluster_config.py` embeds Alpine. Add a validated Delta profile with explicit project/work roots and executable/module settings; no guessed local credentials or paths. |
| Submission | `backend/core/slurm_script.py::_sbatch_directives` always emits QoS and does not emit an account. Add validated account, optional QoS, site filesystem constraints and Delta task/CPU/GPU layout to fresh and resumed submissions. Remove the Alpine CPU `ib` assumption for Delta. |
| UI | `cluster_connection.js`, wizard resources and Slurm preview contain Alpine defaults. Introduce site selection and account configuration throughout; only expose a runnable Delta target once backend support exists. The new preparation panel is intentionally separate from runnable target IDs. |
| Session ownership | The detached worker/session is shared. Bind every remote action to the job's cluster identity and host, including monitor, resume, cancel, download and deletion. An Alpine connection must never operate on a Delta job with a coincident Slurm ID. Persist identity across app/worker restarts and reject mismatches. |
| Scheduling / cost | Scope availability, maintenance, queue caches, recommendations and accounting to the site/account. Do not reuse Alpine measured throughput or SU rates as Delta measurements. Confirm the award's actual charging policy and CPU/memory resource coupling. |
| Engines | First establish NAMD parity. Audit the separate solver/oxDNA cluster paths before advertising Delta support there; an NVIDIA CUDA build does not establish support for AMD MI100 nodes. |

The profile loader accepting arbitrary clusters is not evidence that the full
job lifecycle supports another site. No production profile is installed yet.

## Commissioning sequence and acceptance evidence

1. Read-only login preflight: `hostname -f`, `id -un`, `accounts`, `quota`,
   `module list`, `module spider namd`, `module spider cuda`, `command -v python3`,
   `command -v rsync`, `sinfo`, and the selected partition's `scontrol show partition`.
   Inspect approved associations/QoS if permitted. Resolve directories and check
   write access. Record relevant versions and outputs locally, without secrets.
2. Implement and test profile-aware submission and lifecycle identity checks
   offline. Keep legacy Alpine job compatibility. Preview the exact sbatch script
   before submission; require account, explicit resources and confirmed paths.
3. Submit a short one-GPU environment probe through NADOC. Check scheduler state,
   assigned resources, GPU visibility, software startup and result transfer.
4. Run the agreed small package on Delta and compare with Alpine: input hashes,
   completed steps, finite energies, expected outputs, restart integrity and
   trajectory playback. GPU trajectories need not be bitwise identical; agree
   numerical tolerances for deterministic checks and compare physical observables
   for stochastic runs. Record ns/day, actual allocation charges and transfer time.
5. Exercise queued cancellation, mid-segment timeout/resume, expired Duo session,
   backend/worker restart, interrupted download/retry and wrong-cluster rejection.
   Confirm checkpoints advance and no segment repeats or silently starts fresh.
   Preserve the existing user-triggered resume policy; no automatic resubmission.
6. Enable Delta after lifecycle checks pass and label throughput estimates with
   measured provenance. Recheck Alpine submission/resume/download regressions.

Keep live diagnostic evidence under `.development-artifacts/`, not Shared Designs.
No structures or molecular geometry were created or changed for this preparation.

## Local verification status

JavaScript syntax checks and tracked-diff whitespace checks passed. Focused tests
were requested but stopped while waiting for the resource-safety lock held by an
existing corner campaign; no test pass is claimed. Browser exercise and smoke
checks remain pending for the same reason. `main.js` line-count change: zero.

Run after the validation slot is available:

```bash
just test-frontend frontend/src/ui/md_job_wizard_target.test.js frontend/src/ui/md_job_wizard_target_model.test.js
cd frontend
../scripts/validation_guard.sh npx playwright test e2e/delta_setup.spec.js
```

Browser artifact inventory: the spec only loads an existing example into an
ephemeral `__e2e__delta-setup` document, with session caching disabled. It creates
no authored files or jobs. Standard global teardown removes the port-5175 bridge
credential file in the OS temp directory and `workspace/playwright_tests/__e2e__*`
playback scratch; the cleanup reporter removes Playwright output. Verify those
paths after running, including after failures. No browser artifacts were generated
during this preparation because Playwright was not started.
