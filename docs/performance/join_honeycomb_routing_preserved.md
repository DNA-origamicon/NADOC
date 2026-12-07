# Guarded HC Autoscaffold corner preservation

Production validation: December 6, 2026.

**41/41 Seamed cases pass; all eight previous piercing failures recover.** All accepted models have one scaffold covering every original occupied site and helix, preserve the directed Join bonds, staples and cluster poses, and independently replay after serialization. Whole-model screens report zero atom clashes and zero ring piercings.

**Seamless remains infeasible for all 41 inputs under the existing retained-bond, end-only crossover and one-period extension rules.** Each rejection leaves the original design unchanged and provides a specific reason. This is a result for this candidate graph and tested inputs, not a claim that all honeycomb designs lack Seamless routes.

The user approved the [demonstrated A/B method](join_honeycomb_routing_ab.md) on December 5, 2026. New public UI and headless HC Autoscaffold commands record `join_corner_preservation: 1` and `join_geometry_validation: 1`. Only original Corner-owned movable atoms are copied, with identical link records, atom identities and rigid endpoint anchors within 1e-9 nm. The complete resulting model must pass the existing clash/piercing checks and every bond touching a restored atom must be at most 0.200 nm. Unsafe reuse falls back to native fitting, which still must pass the final command gate before commit.

Sources are regenerated from the actual preceding feature commands and original recipe root, never from saved atom coordinates or recovery snapshots. New and legacy placement have separate in-memory and persistent cache identities. The background worker validates this same native result; it never sends preserved HC models through the general Corner library replacement/repair path. Pending Full display already uses the preserved landmarks. Old commands without the new version retain the legacy behavior. Full-view landmarks and partial atom builds use the guarded coordinates; physical coordinate overrides retain their own authority.

Public Seamed command time, including routing and geometry acceptance: **4.536–18.422 s; median 9.540 s**. These are single serial trials with one numerical thread; initial Join reconstruction, separate geometry audit and independent replay are excluded. This integration establishes validity, not a two-second performance result.

The unchanged native ordinary crossover interpolation still contains bonds above 0.200 nm, as documented in the A/B report. The preservation method does not modify those atoms. Passing these geometry screens is not an equilibrated molecular model.

## All applied Join configurations

Long-case IDs preserve their original short-beam station; the actual attachment bp below includes the +63 bp padding. The three `initial-` rows are earlier native samples absent from the later 38-case panel.

| Case | Angle | Actual bp | Depth | Seamed seconds | Clash / piercing | Replay | Seamless |
|---|---:|---:|---:|---:|---|---|---|
| grid-a90-bp48-d0.5 | 90° | 48 | 0.5 | 9.532 | 0 / 0 | Verified | Infeasible |
| grid-a90-bp48-d2 | 90° | 48 | 2 | 7.745 | 0 / 0 | Verified | Infeasible |
| grid-a90-bp32-d0.5 | 90° | 32 | 0.5 | 9.779 | 0 / 0 | Verified | Infeasible |
| grid-a90-bp32-d2 | 90° | 32 | 2 | 8.420 | 0 / 0 | Verified | Infeasible |
| grid-a90-bp64-d0.5 | 90° | 64 | 0.5 | 9.748 | 0 / 0 | Verified | Infeasible |
| grid-a90-bp64-d2 | 90° | 64 | 2 | 8.227 | 0 / 0 | Verified | Infeasible |
| grid-a60-bp48-d0.5 | 60° | 48 | 0.5 | 9.635 | 0 / 0 | Verified | Infeasible |
| grid-a60-bp48-d2 | 60° | 48 | 2 | 8.281 | 0 / 0 | Verified | Infeasible |
| grid-a60-bp32-d0.5 | 60° | 32 | 0.5 | 9.173 | 0 / 0 | Verified | Infeasible |
| grid-a60-bp32-d2 | 60° | 32 | 2 | 8.754 | 0 / 0 | Verified | Infeasible |
| grid-a60-bp64-d0.5 | 60° | 64 | 0.5 | 8.990 | 0 / 0 | Verified | Infeasible |
| grid-a60-bp64-d2 | 60° | 64 | 2 | 7.673 | 0 / 0 | Verified | Infeasible |
| grid-a120-bp48-d0.5 | 120° | 48 | 0.5 | 11.471 | 0 / 0 | Verified | Infeasible |
| grid-a120-bp48-d2 | 120° | 48 | 2 | 8.821 | 0 / 0 | Verified | Infeasible |
| grid-a120-bp32-d2 | 120° | 32 | 2 | 8.004 | 0 / 0 | Verified | Infeasible |
| grid-a120-bp64-d0.5 | 120° | 64 | 0.5 | 9.210 | 0 / 0 | Verified | Infeasible |
| grid-a120-bp64-d2 | 120° | 64 | 2 | 7.755 | 0 / 0 | Verified | Infeasible |
| intermediate-a75-d1 | 75° | 48 | 1 | 9.444 | 0 / 0 | Verified | Infeasible |
| intermediate-a75-d1.5 | 75° | 48 | 1.5 | 8.383 | 0 / 0 | Verified | Infeasible |
| intermediate-a105-d1 | 105° | 48 | 1 | 9.631 | 0 / 0 | Verified | Infeasible |
| intermediate-a105-d1.5 | 105° | 48 | 1.5 | 8.878 | 0 / 0 | Verified | Infeasible |
| orientation-opposite-face | 90° | 48 | 0.5 | 12.668 | 0 / 0 | Verified | Infeasible |
| hex-face60-roll0 | 90° | 48 | 0.5 | 4.536 | 0 / 0 | Verified | Infeasible |
| world-rotation30 | 90° | 48 | 0.5 | 9.592 | 0 / 0 | Verified | Infeasible |
| initial-stem-rotation30 | 90° | 48 | 0.5 | 9.540 | 0 / 0 | Verified | Infeasible |
| long-grid-a90-bp16-d0.5 | 90° | 79 | 0.5 | 17.780 | 0 / 0 | Verified | Infeasible |
| long-grid-a90-bp16-d2 | 90° | 79 | 2 | 14.833 | 0 / 0 | Verified | Infeasible |
| long-grid-a90-bp80-d0.5 | 90° | 143 | 0.5 | 17.529 | 0 / 0 | Verified | Infeasible |
| long-grid-a90-bp80-d2 | 90° | 143 | 2 | 17.905 | 0 / 0 | Verified | Infeasible |
| long-grid-a60-bp16-d0.5 | 60° | 79 | 0.5 | 18.016 | 0 / 0 | Verified | Infeasible |
| long-grid-a60-bp16-d2 | 60° | 79 | 2 | 16.224 | 0 / 0 | Verified | Infeasible |
| long-grid-a60-bp80-d0.5 | 60° | 143 | 0.5 | 18.422 | 0 / 0 | Verified | Infeasible |
| long-grid-a60-bp80-d2 | 60° | 143 | 2 | 14.245 | 0 / 0 | Verified | Infeasible |
| long-grid-a120-bp16-d0.5 | 120° | 79 | 0.5 | 17.359 | 0 / 0 | Verified | Infeasible |
| long-grid-a120-bp16-d2 | 120° | 79 | 2 | 14.539 | 0 / 0 | Verified | Infeasible |
| long-grid-a120-bp80-d2 | 120° | 143 | 2 | 16.576 | 0 / 0 | Verified | Infeasible |
| long-terminal-bp0 | 90° | 63 | 0.5 | 18.320 | 0 / 0 | Verified | Infeasible |
| long-terminal-bp95 | 90° | 158 | 0.5 | 18.239 | 0 / 0 | Verified | Infeasible |
| initial-a90-d1-world0 | 90° | 48 | 1 | 9.373 | 0 / 0 | Verified | Infeasible |
| initial-a90-d1.5-world0 | 90° | 48 | 1.5 | 8.657 | 0 / 0 | Verified | Infeasible |
| initial-a90-d1-world30 | 90° | 48 | 1 | 9.408 | 0 / 0 | Verified | Infeasible |

## Validation and limits

Each case uses its unchanged original native construction process, verifies the input authoring fingerprint, runs both public commands independently, checks routing coverage/occupancy/junctions/end clearance and whole-model geometry, serializes/reopens the accepted result and independently executes its history with the donor cache cleared. All 41 owned scratch directories were removed and their absence verified. No authored design was published.

The matrix timings precede the final persistent-cache/background-display wiring; the 120° regression verifies exact cached and uncached coordinates after that wiring. The 38-case matrix preceded additional guards for inactive history cursors, physical-reference donors, missing rigid anchors and atomic refusal of routing from a historical cursor; those guards do not change the ordinary native inputs in the matrix. They were checked with focused regressions, the cold-reopen A/B oracle, and the subsequent three earlier samples. Both source revisions are bound in the run metadata.

App validation exposed a false “provider changed” rejection: the server imported files through `frontend/../backend`, while spawned workers used canonical paths. Dependency hashes now normalize paths; content checks remain strict. A separate concurrent SQLite WAL startup race now retries BUSY/LOCKED within its existing 100 ms bound. The validation receipt retains the failed app attempts and the focused baseline comparison; neither fix changes molecular coordinates.

The focused native regression keeps the 120° legacy piercing as a failing control and requires exact equality with the approved A/B oracle, cold-reopen equality, matching Full/partial-view atoms, mismatched-anchor refusal, and atomic rejection of an injected bad donor. New HC routing requests from a historical cursor are refused atomically: the existing recorder leaves such edits unverified, so the user must return to Latest. The existing square Join, native Corner, cache and history tests cover shared consumers. Browser verification and the focused test results are recorded in the [validation receipt](raw/join-honeycomb-routing-preservation-validation-2026-12-06.json). Frontend main.js LOC delta for this task: 0.

The other 28 beam configurations rejected by Join have no applied Join to route; their specific reasons remain in the [original routing audit](join_honeycomb_routing.md). This finite panel does not qualify every sequence, cross-section, phase-pair combination or later editing workflow. Numerical seed sensitivity remains in the legacy fitter; guarded preservation avoids rebuilding matching solved corners into a different solution.

[Detailed results](raw/join-honeycomb-routing-preserved-2026-12-06.json) · [CSV with rejection reasons](raw/join-honeycomb-routing-preserved-2026-12-06.csv)
