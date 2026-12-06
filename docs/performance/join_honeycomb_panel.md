# Honeycomb Join angle, orientation and position screen

December 5, 2026. Native 4×4 HC crossbar (96 bp) and stem (64 bp), plus two six-helix hexagonal controls. Algorithm 6, maximum eight unpaired bases per seam. Both beams are created by native Extrude operations, renamed, and joined through the same headless command routes as the UI. Source, accepted Join and selected F6 histories were independently replayed. No molecular placement rules or acceptance thresholds changed.

**46 cases: 25 applied/replayed; 20 pre-geometry rejections; one geometry failure.** Every applied result has zero detected join clashes, other contacts and ring piercings. All five selected Seamed F6 checks produced one scaffold covering all 32 helices, preserved corner bonds and replayed. No worker errors or timeouts occurred.

Successful solve + Apply: **2.70–36.16 s**, median **10.24 s**. This is a single-run screen in fresh serial workers, not a paired optimization study or UI-frame measurement. Source creation, replay and F6 are timed separately. The two-second target remains unmet.

## Angle and attachment-position grid

The beam angle is measured from the side beam’s forward axis to the outgoing stem; its two corner turns are complementary. Positions are bp along the side beam (occupied range 0–95), using bp48 as the center reference. Standard side face `hc-0`, end cap `end`, axial end roll180°. Depth0.5 has four corners and twelve short-connected stem helices; depth2 has sixteen corners.

| Angle | Depth | bp16 | bp32 | bp48 | bp64 | bp80 |
|---:|---:|---:|---:|---:|---:|---:|
| 60° | 0.5 | Material reject · 0.62 s | 8.77 s | 22.92 s | 14.24 s | Material reject · 0.71 s |
| 60° | 2 | Material reject · 0.61 s | 5.60 s | 8.37 s | 5.48 s | Material reject · 0.77 s |
| 90° | 0.5 | Material reject · 0.61 s | 27.14 s | 22.92 s | 22.91 s | Material reject · 0.82 s |
| 90° | 2 | Material reject · 0.62 s | 8.07 s | 5.61 s | 5.89 s | Material reject · 0.94 s |
| 120° | 0.5 | Material reject · 0.61 s | **Clash failure · 40.42 s** | 14.17 s | 36.16 s | Material reject · 0.86 s |
| 120° | 2 | Material reject · 0.61 s | 5.79 s | 5.75 s | 8.03 s | Material reject · 1.08 s |

All twelve bp16/bp80 grid cases, plus bp0/bp95 controls, reject because a local corner plane falls outside the 96 bp crossbar. These are finite-input-length rejections, not evidence of angle or center-relative position incompatibility. See the [longer-beam retries](join_honeycomb_length.md) for the subsequent control with added material. All main-grid bp32/48/64 combinations pass except 120°/bp32/depth0.5.

## Domains to address

1. **Neighbor clearance around non-corner helices.** At 120°/bp32/depth0.5, all nine short-connection offsets (0, −1, +1, −2, +2, −3, +3, −4, +4) retain the same two clashes. The best rejected candidate has zero ring piercings and a maximum seam bond of 0.1834 nm; rejection takes 40.42 s. Conflicting native helices are Crossbar cells (0,1)/(0,3) and Stem cells (10,0)/(10,2), all outside the four canonical corner pairs. The short connections target different, deeper Crossbar cells (1,0)/(1,2). The local cap uses its selected target’s plane; it does not account for every shallower neighboring retained HC helix. This is the leading construction issue to investigate. Depth2 at this station passes.

2. **Short-connection retry cost.** The slowest accepted case is 120°/bp64/depth0.5: 36.16 s, eight short-offset attempts, finally −4 bp. Canonical corner choices stay unchanged throughout. The 90°/bp32/depth0.5 case takes 27.14 s and six offsets. These trials repeatedly encounter linker ring piercings; the final accepted models have none. Better short-connection starting positions are a more direct next target than expanding the corner-library search.

3. **Sensitivity to global coordinates.** The ordinary 90°/bp48/depth0.5 control takes five attempts and accepts +2 bp; rotating both beams together by 30° takes six attempts and accepts −3 bp. Canonical templates, offsets and counts are identical. Both results pass all Join gates and replay, but the non-corner fitting/search is not strictly invariant under a rigid scene rotation. Rotating only the initial stem by30° and translating it before selection still solves, confirming that Join handles the initial placement; its rejected trials also differ. Test a common local coordinate frame before relaxing any geometry criterion.

4. **Relative orientation compatibility.** Five rectangular orientation controls reject width alignment; the 30° hexagonal control rejects directed scaffold/staple compatibility. Rejections take 0.019–0.040 s and do not run atom validation. The opposite rectangular side and the 60° hexagonal face control both solve. These are pairing constraints under the current opposed coplanar construction, not generic oblique-angle failures.

Suggested next bounded tests: native neighbor-aware non-corner cap candidates around the failed 120°/bp32 case; rigid-frame covariance of identical endpoint problems; then short-connector offset seeds on the two slowest accepted cases. Any changed molecular placement needs its separate concrete A/B evidence and authorization. No such change or A/B geometry experiment is part of this benchmark.

## Remaining controls

| Case | Beam angle | bp | Depth | Side face / end roll | Result | Time |
|---|---:|---:|---:|---|---|---:|
| intermediate-a75-d1 | 75° | 48 | 1 | hc-0 / 180° | applied | 8.81 s |
| intermediate-a75-d1.5 | 75° | 48 | 1.5 | hc-0 / 180° | applied | 11.29 s |
| intermediate-a105-d1 | 105° | 48 | 1 | hc-0 / 180° | applied | 13.57 s |
| intermediate-a105-d1.5 | 105° | 48 | 1.5 | hc-0 / 180° | applied | 14.12 s |
| orientation-roll150 | 90° | 48 | 0.5 | hc-0 / 150° | width-mismatch | 0.04 s |
| orientation-roll210 | 90° | 48 | 0.5 | hc-0 / 210° | width-mismatch | 0.04 s |
| orientation-roll270 | 90° | 48 | 0.5 | hc-0 / 270° | width-mismatch | 0.04 s |
| orientation-roll0 | 90° | 48 | 0.5 | hc-0 / 0° | width-mismatch | 0.04 s |
| orientation-face30-roll30 | 90° | 48 | 0.5 | hc-1 / 30° | width-mismatch | 0.04 s |
| orientation-opposite-face | 90° | 48 | 0.5 | hc-6 / 0° | applied | 10.24 s |
| hex-face30-roll30 | 90° | 48 | 0.5 | hc-1 / 30° | strand-direction-mismatch | 0.02 s |
| hex-face60-roll0 | 90° | 48 | 0.5 | hc-2 / 0° | applied | 2.70 s |
| world-rotation30 | 90° | 48 | 0.5 | hc-0 / 180° | applied | 26.93 s |
| initial-stem-rotation30 | 90° | 48 | 0.5 | hc-0 / 180° | applied | 22.71 s |
| terminal-bp0 | 90° | 0 | 0.5 | hc-0 / 180° | intersection-outside-material | 0.61 s |
| terminal-bp95 | 90° | 95 | 0.5 | hc-0 / 180° | intersection-outside-material | 0.81 s |

## Reproduction and scope

Run `bash scripts/validation_guard.sh .venv/bin/python scripts/benchmark_join_honeycomb.py --output .development-artifacts/join-honeycomb-panel-new`. `--list` lists the fixed46 cases; `--only CASE…` runs selected controls. The 180-second worker bound includes source construction, Join, replay and optional F6. Native Join search remains bounded to64 attempts. Workers run serially with numerical threads set to1 and an owned scratch directory removed after every case. Runtime source hashes are pinned; a source edit stops new admissions.

Full native construction histories, source hashes, per-attempt checks and timings remain under `.development-artifacts/join-honeycomb-panel/`. This report delivers no new `.nadoc` part. Precheck and construction rejections have **unmeasured** atomic geometry, not zero errors. Rejected geometry metrics describe the best candidate; failed intermediate trials of successful cases are retained in the raw data. F6 validation covers routing/coverage/replay only, not a second atomic screen after F6. Counts do not prove full coverage of all depths, lattice sizes, offsets or orientations.

[Raw JSON](raw/join-honeycomb-panel-2026-12-05.json) · [CSV](raw/join-honeycomb-panel-2026-12-05.csv)

The additional read-only native preview inspection identified these retained atom pairs (same coordinates in all nine offset trials):

| First atom | Second atom | Distance |
|---|---|---:|
| h_XY_10_0 · bp47 · REVERSE · OP2 | h_XY_0_1 · bp32 · REVERSE · OP1 | 0.0719 nm |
| h_XY_10_2 · bp47 · REVERSE · OP2 | h_XY_0_3 · bp32 · REVERSE · OP1 | 0.0719 nm |

Neither atom in these pairs belongs to a linker/crossover. The cutoff is 0.08 nm. This inspection observes the unchanged native preview and retains each inspected candidate’s native process; it does not publish a failed model or modify its atoms.
