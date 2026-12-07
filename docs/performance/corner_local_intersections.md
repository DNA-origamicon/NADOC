# Corner local-intersection coverage audit — 2026-12-03

The local intersection lookup did **not** recover the six missing seams in
`corner_sq_testing`, F2 (80°, direction 0°, global BP 96). This is a measured
coverage gap, not evidence that per-helix libraries cannot generalize.

| Lookup criterion | Covered helix pairs | Additional exact solutions |
| --- | ---: | ---: |
| Current ordered endpoint/chemistry match | 12 / 18 | — |
| Continuous incoming intersection phase modulo 32, then exact endpoints | 12 / 18 | 0 |
| Floored incoming intersection phase modulo 32 (candidate retrieval only) | 18 / 18 | 0 |

The audit examined 1,152 original template entries from 64 donor cases: all
32 global BP phases of the existing square 2×2 and 4×4 donors at 80°/direction
0°. It replayed the native commands before Corner to obtain each source's
continuous incoming and outgoing guide intersections. Target endpoint atoms
came from the exact current runtime cache, opened read-only; no solver ran.
Endpoint comparison used ordered atom identities, identical fitted chemistry,
proper rigid alignment, and the existing 0.000001 nm acceptance tolerance.

Missing visible helices are **0, 5, 6, 11, 12, and 17**. Their incoming/outgoing
intersection phases are approximately 14.131543 / 17.868457 BP or the reverse.
No donor has the exact incoming phase. The closest donor incoming phase is
0.042148 BP away, while its outgoing phase is 1.957852 BP away. Rounding hides
that mismatch; it does not supply a valid placement.

Among all donors with compatible ordered chemistry, the nearest rigid endpoint
residuals are 0.521 nm for helices 0 and 12, 0.393 nm for helix 6, and 0.197 nm
for helix 11. Helices 5 and 17 have no compatible ordered fitted-atom layout in
this shard. These are candidate-retrieval measurements, not new solved or
clash/piercing-validated geometries.

## Interpretation and next coverage work

Local intersection indexing remains useful for organizing a per-helix library,
but reindexing the existing samples does not add these configurations. The
campaign's global integer-BP sweep covered only the local intersection phases
produced by its particular donor offsets. It did not exhaust arbitrary local
intersections across wider cross-sections.

The next experiment should add the missing two-sided intersection configurations,
retain the direction/polarity and actual terminal chemistry, and solve/validate
the six seams in their full 3×6 context. After that, test transfer to different
cross-sections and measure whether incoming phase alone uniquely predicts the
other endpoint. This audit has **not** established that one incoming BP/angle/
direction key is sufficient or insufficient in general: the missing exact keys
were absent, so no same-key comparison for those cases was possible. Integer
matches should remain candidates for fitting, not validated substitutions.

## Reproduction

```bash
scripts/validation_guard.sh uv run python -m scripts.audit_corner_local_intersections
just test-focused tests/test_corner_local_intersections.py
```

Detailed input hashes, per-helix candidates and results are retained in
`.development-artifacts/corner-local-intersection-audit/report.json`.
The audit requires the existing local donor campaign and exact cached target
model; it fails rather than launching a solve if that model is unavailable.
It writes numeric reports only, never authored designs or modified coordinates.
Native prefix replay is used to obtain cuts; this is not a new certification of
complete source histories. Production lookup and geometry remain unchanged.
