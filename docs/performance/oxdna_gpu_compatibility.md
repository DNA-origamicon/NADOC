# oxDNA GPU compatibility

The December 7, 2026 policy is permissive: an untested GPU is selectable. The
oxDNA wizard uses RunPod's live catalog rather than the NAMD shortlist. Stock,
pricing, connection requirements and compatibility are separate facts. A failed
allocation does not establish an incompatible GPU.

The native runner queries `nvidia-smi` for the allocated device's compute
capability, then builds the pinned engine for that architecture. Historical
H200/RTX PRO 6000 labels are hints, not eligibility rules. The CLI accepts full
provider GPU IDs as well as `h200` and `rtx6000` aliases. NAMD's binary and sizing
rules are unchanged.

The wizard adapter previously supplied the legacy ANM/CUDA13 patch to the modern
adaptive engine source. It now supplies `tools/oxdna_memory/adaptive-neighbor-lists.patch`,
matching the CLI. Source retrieval fetches only the pinned revision; builds use
separate source directories per architecture and default to eight workers.

## Probe protocol

- Existing, independently replayed native 2×8×16-bp fixture: 512 nucleotides,
  32 strands, one positional trap; the source part and user's Nvidia job are
  unchanged. Only existing simulation exports are copied into the probe inputs.
- 100 CPU Monte Carlo steps, 5,000 CUDA MD relaxation steps and 5,000 CUDA
  equilibration steps, with the anchor retained. Check native completion,
  adaptive CUDA telemetry, 512 output particles and finite output values in
  every stage.
- Pinned source `8028cf33b3cba12992b771156085fa54879f50cd`, adaptive-neighbor-list
  and native thermostat/physics patches, CUDA 12.8.93, generic CPU compilation.
- Temporary secure RunPod pods without a network volume, one at a time, with
  a cumulative $5 compute budget, ten-minute per-attempt limit, provider expiry,
  independent exact-pod watchdog and verified termination. This tests global
  capacity; it does not prove availability beside a particular network volume.
- Raw inputs, source/replay hashes, controller, allocations, build logs,
  checkpoints, native telemetry and spend ledger are retained locally in
  `.development-artifacts/oxdna-gpu-compatibility-20261207/`.

These are small DNA2 execution tests, not full Nvidia-job validation, melting
validation, a performance calibration or certification of other engine models.
Untested cards remain allowed. Setup, capacity and timeout failures must not be
promoted into claims of hardware incompatibility.

## Results — December 7, 2026

| GPU | Compute capability | Outcome |
| --- | --- | --- |
| RTX 4090 | 8.9 | Passed all three stages |
| RTX PRO 4500 Blackwell | 12.0 | Passed all three stages |
| RTX 6000 Ada | 8.9 | Passed all three stages |
| RTX PRO 5000 Blackwell | — | No host available; execution untested |
| A100 80GB PCIe | 8.0 | Passed all three stages |
| RTX PRO 6000 Blackwell Server Edition | 12.0 | Passed all three stages |
| H200 | 9.0 | Passed all three stages |
| A40 | 8.6 | Passed all three stages |

No allocated GPU failed oxDNA execution. Each pass has three complete, finite
512-particle checkpoints; both CUDA stages include adaptive-memory telemetry.
User correction: the picker does not display test-status or per-job qualification
labels. These results remain in this report. All GPU choices remain allowed unless
a specific architecture, driver, hardware or firmware incompatibility is demonstrated.
The tests do not establish results for other GPU models.

Estimated compute spend: **$1.372**. All nine rented test pods,
including two setup restarts, were verified terminated; no pods remained at the
final check. One early attempt was stopped before applying the wrong legacy patch;
another was stopped during startup to raise the build limit from four to eight
workers. Both are retained in the lifecycle evidence and included in spend.

Portable native measurements and output hashes are in
[`oxdna_gpu_smoke.json`](../../backend/core/oxdna_gpu_smoke.json).
Raw test evidence also records the image, source revision, patch and parameter
hashes in `engine-inputs.json`. The user's Nvidia job was not changed or retried.

Focused verification: 82 backend tests and 151 frontend tests passed across the
relevant files; the real wizard/live API showed 47 selectable entries and the
measured evidence labels. Its temporary session was removed and the workspace
file inventory was unchanged. Ruff and whitespace checks passed. Full smoke
suite deferred during HC3; all local checks used the authorized serial, one-worker,
2 GiB coexistence scope. `main.js` LOC delta: 0.
