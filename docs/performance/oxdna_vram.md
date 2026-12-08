# oxDNA CUDA VRAM forecast — December 7, 2026

Nvidia job `477bef961387` has 22,378 particles. Its frozen starting configuration,
DNA2/mixed CUDA,296K,0.5M,edge lists and restraints produce a forecast of
**782.5 MiB (0.76 GiB)** process VRAM and a **1,152 MiB (1.125 GiB)** planning
allowance for the upstream allocation model. The job was not started or changed.
An adaptive remote build can allocate very differently; this is an explicitly
labeled upstream reference, not certification of a target GPU/build.

## Published evidence

The [official CUDA input documentation](https://lorenzo-rovigatti.github.io/oxDNA/input.html)
identifies cell optimization,neighbor-list settings and local-density multipliers
as memory determinants. The [maintainer's response to a reported CUDA OOM](https://sourceforge.net/p/oxdna/discussion/general/thread/26a4bd36d4/)
connects unexpectedly high memory use to a large simulation box. These support a
geometry-aware estimate; they do not provide a reusable whole-process VRAM curve.
The [oxDNA.org paper](https://academic.oup.com/nar/article/49/W1/W491/6261791)
reports runtimes and hardware, not a VRAM calibration suitable for this build.

The allocation equations come from the pinned
[upstream Verlet implementation](https://github.com/lorenzo-rovigatti/oxDNA/blob/8028cf33b3cba12992b771156085fa54879f50cd/src/CUDA/Lists/CUDASimpleVerletList.cu).
NADOC's existing adaptive-memory measurements in `tools/oxdna_memory/README.md`
use different builds and a different GPU; they are not mixed into this fit.

## New measurements

40 serial probes on RTX3080Ti,12GiB,driver580.196.07,using the currently selected
upstream physics-v3/VMMC-v1 binary (oxDNA8028cf33).Nine native square-lattice
fixtures cover512–32,768nt and different aspect ratios. Every fixture was built
through Create Design,Extrude Segment and sequence commands,then published through
`agent_structure_guard.publish`; saved histories independently replayed with no
recovery snapshots. They remain local development evidence,not shared user parts.

Each shape ran5,000 steps at dt0.00001,twice with different seeds,with external
forces disabled/enabled. Enabling one positional trap exercises the engine's
system-wide external-force buffer. Four additional probes test358.15K at0.5M and
296K at0.15M. These short runs measure allocations; they do not establish folding,
melting,convergence or sustained runtime. PID-specific `nvidia-smi` samples record
process memory in MiB; display memory is excluded. Sampling can miss transient
spikes. Raw input,engine log,samples,hashes and native process receipts are retained.

Representative sampled process peaks (restraints enabled):

| Nucleotides | Fixture | VRAM MiB |
|---:|---|---:|
|512|2×8×16bp|258|
|1,024|2×8×32bp|268|
|2,048|2×8×64bp|278|
|4,096|2×8×128bp|296|
|8,192|2×8×256bp|376|
|16,384|2×8×512bp long bundle|730|
|16,384|8×8×128bp compact bundle|396|
|16,384|2×32×128bp sheet|412|
|32,768|2×16×512bp held-out bundle|828|

## Model and validation

Count particles in the same periodic float32 cells as the upstream CUDA code.
With `C` cells,maximum occupancy `o`,and `N` particles:

- cell capacity `m=max(5,3o)`,clamped to `N+1` when it exceeds `N`;
- neighbor capacity `k=min(floor(4πm/3),N−1)`;
- cells: `4C(1+m)` bytes;
- neighbor/edge arrays: `12Nk+8N+4` bytes;
- other buffers: conservative256bytes/particle;
- enabled external forces:1,200bytes/particle;
- sampled process/context overhead:256MiB,established by the2,048nt pilot.

The largest32,768nt case and other shapes were held out from the pilot overhead
choice; coefficients were not optimized against them. All40 logged cell/neighbor
capacities matched exactly. Maximum error against sampled process peaks was
**3.7MiB (maximum relative error1.16%)**. This is in-sample/held-out validation on
one GPU/build,not an uncertainty bound for every system or device.

The planning allowance adds25% and128MiB,rounds up to64MiB,minimum512MiB. All40
samples fall below it. This is explicit engineering headroom,not a confidence
interval. Changing salt,temperature,box,shape or external forces changes the
allocation estimate. Particle count alone is demonstrably insufficient.

Supported forecast: prepared pure-DNA DNA2,mixed precision,edge lists,automatic
cells,skin0.20,density multiplier3,no Hilbert sorting. Other interaction models
or explicitly selected adaptive/DNANM builds remain unavailable. Auto-selected
remote builds receive an upstream-reference label. No GPU-fit or submission gate
is inferred from this reference. Counts outside512–32,768 are marked extrapolated;
interactive configuration analysis is bounded to250,000particles. Later structural
changes,reallocation,build differences and driver overhead remain limitations.

Portable measurements: `backend/core/oxdna_vram_calibration.json`.
Reproduction: `scripts/benchmark_oxdna_vram.py --output <local evidence directory>`
inside the normal validation resource guard (or an explicitly authorized bounded
coexistence scope). Script refuses stale cached input/binary evidence and applies
90s per-process deadlines. Local raw data,report generator and plot:
`.development-artifacts/oxdna-vram-calibration-20261207/`.
