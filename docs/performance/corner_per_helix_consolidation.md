# Per-helix Corner consolidation: 80° pilot

The square 80° / direction 0° / global BP96 pilot closes all six missing
seams in `corner_sq_testing`. It adds **five conformations** extracted from the
existing solver's independently regenerated, validated result. The templates
also transfer successfully to independent 2×6 and 4×6 cross-sections.

| Context | Original exact coverage | Expanded exact coverage | Expanded whole-model result |
| --- | ---: | ---: | --- |
| Original 3×6 target | 12/18 | 18/18 | Pass, no fitting |
| Independent 2×6 | 8/12 | 12/12 | Pass, no fitting |
| Independent 4×6 | 16/24 | 24/24 | Pass, no fitting |
| Wider 3×8 | 12/24 | 18/24 | Fallback still required |
| Existing 2×2 donor | 4/4 | 4/4 | Pass, no fitting |
| Existing 4×4 donor | 16/16 | 16/16 | Pass, no fitting |

All passing rows have zero isolated-template or whole-model clashes/piercings
and pass the existing strict bond/angle checks. The wider 3×8 row retains six
uncovered seams, six clashes and one piercing in its **unrepaired lookup
candidate**. These are rejected candidates, not approved display geometry.
The legacy donors were tested at BP128, equivalent to BP96 modulo 32.

## Timing

On this workstation, the unchanged pipeline took **24.06 s** to build, validate
and locally repair the original target. The minimal extension took **1.30 s**
to load/build plus **3.40 s** to audit: **4.70 s total**, about **5.1× faster**,
with no fitting. These are backend diagnostic measurements, not browser
latencies or a broad benchmark distribution. Validation is now the largest
measured cost for this case. The independently repeated full pilot produced
identical coordinates; minimal-package regeneration also matched exactly.

## Consolidated representation

Each entry contains both strand directions for one joined helix pair, ordered
fixed endpoint atom identities, fitted atom identities, canonical endpoint and
fitted coordinates, retained tip phases, connector lengths, and source-context
aliases. Canonicalization removes only a proper rigid transform using a fixed
sugar triad. BP phases are descriptive metadata; the existing exact geometry
and chemistry gate remains authoritative at 1e-6 nm.

The initial extraction produced 18 aliases and 13 distinct fitted conformations.
Removing classes already covered by the base library leaves six aliases and
five additions. Old entries and alternate conformations are preserved. Exact
geometry matching, rather than cross-section identity, enables transfer.

This establishes coverage expansion, **not completeness across all BP pairs,
angles, directions or arbitrary cross-sections**. The 3×8 check deliberately
shows the next coverage gap. Future sweeps can reuse the extraction,
canonicalization, consolidation and shard-export module with more solved inputs.

## Repeatable workflow

```bash
uv run python -m scripts.run_corner_per_helix --root .development-artifacts/corner-per-helix-80-new
```

The command serializes through the validation guard, prepares native recorded
inputs, solves the target, creates candidate shards, audits transfer, independently
repeats the solve and transfer, and validates the minimal extension. Completion
hashes permit restarting at stage boundaries. A partially completed stage reruns;
changed inputs or implementation require a new output root. No production cache,
source design, runtime package or authored `.nadoc` file is written.

The reusable numeric implementation is `experiments/corner_per_helix_package.py`.
The pilot orchestration is intentionally bounded to the above 80° case; this
command does not silently launch the full angular or phase sweep.

## Evidence and verification

- `.development-artifacts/corner-per-helix-80/manifest.json`: input hashes,
  complete native histories/proofs, frozen implementation and ordered recipe.
- `report.json`, `replay.json`, `coordinates.npz`: initial qualification and
  independent coordinate replay, including failed candidates.
- `extension-only/`: portable candidate shard with five added conformations.
- `finalization.json`: independent, cache-disabled minimal-package qualification.
- `*-audit.json`: exact affected atoms, bonds and rings and per-context verdicts.
- `comparison.png`, `displacements.json`: shared-frame comparison against the
  existing validated fallback solution; fixed atoms remain identical.
- `docs/performance/raw/corner-per-helix-2026-12-03.json`: compact measurements.

An initial finalization attempt accidentally reused the target's persisted
full-model cache. Its inconsistent zero-seam count exposed the bypass. Attempts
1/2 and their logs are retained as superseded evidence; only the corrected
`finalization.json` is authoritative. The corrected path disables persisted
model reuse locally and asserts that every seam is counted. It reproduces the
previously qualified package coordinates exactly, including the target.

The package remains isolated diagnostic evidence. Enabling new geometry in
normal preview/rebuild paths is a separate promotion step under the molecular
geometry authorization rule; the default library and fallback are unchanged.

Five focused tests pass, covering rigid invariance, preservation of distinct
conformations, portable overlay loading, cache-bypass detection, atomic input
preparation, and stage-resume tamper checks. Scoped Ruff checks pass. The
shared-frame plot was visually inspected. Comparing the original validated
fallback to minimal-library reuse preserves all atom identities, bonds and
134,100 fixed-atom coordinates exactly; the largest flexible-atom displacement
is 0.155 nm. Both geometries pass the stated checks. Full per-junction bond and
defect comparisons are in `comparison-details.json`.

`promotion-files/` contains the prepared replacement 80° shard and full-library
manifest. It is not itself a complete runtime library and has not been installed.
The other 49 angle/family shards would remain byte-identical.
