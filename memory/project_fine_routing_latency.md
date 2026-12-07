---
name: Fine routing latency
description: Cadnano nick/ligation/crossover performance beside HC Join geometry, fixed refresh accumulation and remaining latency limits.
type: project
---

# Fine routing — December 6, 2026

Native topology/history mutations are fast on the tested T-shape HC Join and
seamless 6HB. The 3D sibling previously launched concurrent full geometry reads
for every edit; `app/design_refresh_queue.js` now coalesces them without losing
helix invalidation. Cadnano broadcasts deferred scopes, partial Corner geometry
has the merge flag, and the background poller recognizes corner-style Join
features. Pending preserved-corner projections use the existing bounded worker
with the same native atom provider and exact-coordinate regression coverage.

The 200 ms ceiling is not guaranteed: full-heap collection and full-view update
spikes remain. Cold HC geometry is much slower than a cadnano topology edit.
Do not equate command timing with final all-atom validation or hardware paint.

Benchmark: `scripts/benchmark_fine_routing.py` prepares native, independently
replayed processes; `scripts/run_fine_routing_e2e.py --inputs … --output …`
executes real UI API actions. Source files stay unchanged. The browser uses the
native same-document readiness handoff so Welcome cannot conceal the 3D model.
Receipts are buffered in memory and fetched after measurements; synchronous
per-request file logging severely perturbs this benchmark. Detached Alpine clients
also need an explicitly private directory, not only a temporary workspace.

Current evidence and exclusions: [report](../docs/performance/fine_routing_latency.md).
ISSUE-336 remains open for the residual stalls. Neither main.js changed in this task.
