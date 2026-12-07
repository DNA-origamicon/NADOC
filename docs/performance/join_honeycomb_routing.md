# HC End to side: Seamed and Seamless Autoscaffold

**Current production result (December 6, 2026): [41/41 Seamed cases pass with approved guarded corner preservation](join_honeycomb_routing_preserved.md); all eight failures below recover. Seamless remains infeasible for these 41 inputs under its current rules and bounds.**

The remainder of this report preserves the **pre-preservation baseline and containment results**. Its 33/41 count describes that earlier implementation.


**Total native coverage: 41 distinct applied Join configurations. Seamed: 33/41 accepted; 8/41 safely rejected. Seamless: 0/41 accepted.** The main matrix below covers the later 38-case panel; the three earlier samples follow. [The isolated A/B comparison](join_honeycomb_routing_ab.md) tests recovery of the eight piercing failures without promoting replacement geometry.

December 5, 2026. Both public Autoscaffold commands were exercised independently on all 38 applied joins from the original HC panel and longer-beam controls. Each input was rebuilt from its actual recorded native commands and matched its original authoring fingerprint. No native design files were published.

**Seamed: 30/38 accepted; 8/38 atomically rejected after geometry validation.** The old route produced one fully covering scaffold in all 38, but eight reconstructions introduced ring piercings involving existing Join atoms. All baseline routed histories replayed. Topology/replay success alone therefore did not establish geometric validity.

**Seamless: 0/38 accepted.** Every native integer solve reported infeasible, rather than a timeout or exhausted search. This conclusion is limited to the preserved Join bonds, end-only crossover rules and existing one-period end-extension bounds. It does not rule out changed cross-sections, different Join connectivity or a different routing model. Rejections now distinguish proven infeasibility from bounded searches; where possible they identify a forced disconnected end loop using the design’s visible helix labels.

Accepted results have one scaffold, every original occupied nucleotide and helix, unchanged Join ligations and their directed bonds, unchanged staples and cluster poses, correct seam mode, valid domain traversal/occupancy/junctions, at least three-base end-turn clearance, paired interior crossovers, zero screened clashes and ring piercings, and Join bonds no longer than 0.200 nm. Saved-model round-trip and independent native history replay pass.

New HC End to side routing commands record `join_geometry_validation: 1`. The shared API and headless command reject invalid final geometry before history or undo state changes. Older recorded commands keep their original replay behavior. Molecular placement kernels, locked phases and acceptance thresholds are unchanged.

Baseline topology-only routing: 0.822–6.208 s (median 1.740 s). Accepted commands with final atom validation: 3.383–12.263 s (median 5.968 s). Times exclude the separately recorded source rebuild, repeat geometry audit and independent replay. Workers were serial with one numerical thread; these are individual trials.

## All applied Join inputs

`long-` IDs retain the original short-beam station; the actual padded-beam attachment is +63 bp (for example, former bp16 becomes bp79). The CSV uses actual stations.

| Case | Seamed result | API time (s) | Seamless time (s) |
|---|---|---:|---:|
| grid-a90-bp48-d0.5 | Pass | 5.967 | 0.050 |
| grid-a90-bp48-d2 | Pass | 4.958 | 0.049 |
| grid-a90-bp32-d0.5 | Pass | 6.140 | 0.050 |
| grid-a90-bp32-d2 | Pass | 5.435 | 0.157 |
| grid-a90-bp64-d0.5 | Pass | 6.061 | 0.050 |
| grid-a90-bp64-d2 | Pass | 5.177 | 0.053 |
| grid-a60-bp48-d0.5 | Pass | 6.222 | 0.054 |
| grid-a60-bp48-d2 | Pass | 4.990 | 0.049 |
| grid-a60-bp32-d0.5 | Pass | 5.659 | 0.050 |
| grid-a60-bp32-d2 | Pass | 5.927 | 0.051 |
| grid-a60-bp64-d0.5 | Pass | 5.570 | 0.048 |
| grid-a60-bp64-d2 | Pass | 4.696 | 0.048 |
| grid-a120-bp48-d0.5 | Reject: 2 ring piercing(s) | 7.926 | 0.049 |
| grid-a120-bp48-d2 | Pass | 5.878 | 0.049 |
| grid-a120-bp32-d2 | Pass | 5.044 | 0.047 |
| grid-a120-bp64-d0.5 | Pass | 5.689 | 0.050 |
| grid-a120-bp64-d2 | Pass | 4.810 | 0.051 |
| intermediate-a75-d1 | Reject: 1 ring piercing(s) | 5.923 | 0.051 |
| intermediate-a75-d1.5 | Pass | 5.427 | 0.050 |
| intermediate-a105-d1 | Pass | 6.104 | 0.052 |
| intermediate-a105-d1.5 | Pass | 6.012 | 0.148 |
| orientation-opposite-face | Reject: 1 ring piercing(s) | 8.948 | 0.153 |
| hex-face60-roll0 | Pass | 3.383 | 0.061 |
| world-rotation30 | Pass | 6.170 | 0.051 |
| initial-stem-rotation30 | Pass | 5.969 | 0.052 |
| long-grid-a90-bp16-d0.5 | Pass | 11.874 | 0.071 |
| long-grid-a90-bp16-d2 | Reject: 2 ring piercing(s) | 9.353 | 0.069 |
| long-grid-a90-bp80-d0.5 | Pass | 11.576 | 0.072 |
| long-grid-a90-bp80-d2 | Reject: 1 ring piercing(s) | 12.585 | 0.067 |
| long-grid-a60-bp16-d0.5 | Pass | 11.806 | 0.071 |
| long-grid-a60-bp16-d2 | Reject: 1 ring piercing(s) | 10.896 | 0.067 |
| long-grid-a60-bp80-d0.5 | Pass | 12.204 | 0.070 |
| long-grid-a60-bp80-d2 | Reject: 1 ring piercing(s) | 8.954 | 0.067 |
| long-grid-a120-bp16-d0.5 | Pass | 11.582 | 0.071 |
| long-grid-a120-bp16-d2 | Reject: 1 ring piercing(s) | 9.137 | 0.066 |
| long-grid-a120-bp80-d2 | Pass | 11.402 | 0.073 |
| long-terminal-bp0 | Pass | 12.068 | 0.070 |
| long-terminal-bp95 | Pass | 12.263 | 0.071 |

Every Seamless row is an infeasible end-only route; exact per-case reasons are in the CSV/JSON.

## Atom-level failure evidence

![Measured native atoms before and after Autoscaffold](figures/join_honeycomb_routing_piercings.png)

The 120°/bp48/depth0.5 example moves an existing insert sugar ring through the C6–N1 bond of helix 3, bp40. The 75°/bp48/depth1 example moves the existing corner O5′–C5′ bond (helix 2, bp27 insert) through a base ring on helix 30, bp49. These are native before/after Autoscaffold results, not experimental replacement placements. The user separately authorized isolated A/B tests of stable fitting order and reuse of previously solved corners. That authorization does not promote a replacement molecular placement.

## Prior Join rejections

The other 28 distinct beam configurations already failed Join precheck, finite material construction or the Join atom screen. They have no valid applied Join on which to run F6. The 14 repeated short-beam controls in the length study are counted once. Those outcomes are retained prior evidence, not new Autoscaffold failures. The raw report includes every reason.

## Validation

Fifteen focused backend tests pass: four graph/error contracts, three native HC acceptance/atomic-refusal/legacy-replay cases, two unjoined HC six-helix positive controls, two square Join regressions and four HC Corner routing/replay controls. Both modes work on the unjoined HC controls; each independent beam receives one scaffold.

The isolated Chromium Join/F6 flow passes: native hull selection, Full preview, Join Apply and replay, Seamless rejection with unchanged input, Seamed success and replay, and the 120° piercing refusal with unchanged history. The routed structure was visually inspected. Owned workspace/revision/cache/profile/credential artifacts and the review screenshot were removed and absence verified. This is focused validation, not a broad regression or simulation-readiness certificate.

## Three earlier samples outside the later panel

The initial nine-sample handoff includes three additional parameter combinations: 90°/depth1, 90°/depth1.5 and 90°/depth1 with a 30° whole-design rotation. Both routing modes were also tested on these original recorded processes. This brings native routing coverage to 41 distinct applied Join configurations. These three are outside the separately authorized 38-case A/B comparison.

| Earlier case | Mode | Result | Time (s) |
|---|---|---|---:|
| initial-a90-d1-world0 | seamed | Pass | 5.918 |
| initial-a90-d1-world0 | seamless | Routing rejected; original design retained: No complete scaffold route preserving every Corner bond was found. Seamless end-only routing is infeasible with the retained bonds and current one-period end-extension bounds. End turns force a separate scaffold loop through helices 0, 1, 28, 29; it cannot reach the remaining tracks without an interior seam. Use Seamed or change the cross-section/Join arrangement. | 0.050 |
| initial-a90-d1.5-world0 | seamed | Pass | 5.443 |
| initial-a90-d1.5-world0 | seamless | Routing rejected; original design retained: No complete scaffold route preserving every Corner bond was found. Seamless end-only routing is infeasible with the retained bonds and current one-period end-extension bounds. End turns force a separate scaffold loop through helices 0, 1, 28, 29; it cannot reach the remaining tracks without an interior seam. Use Seamed or change the cross-section/Join arrangement. | 0.048 |
| initial-a90-d1-world30 | seamed | Pass | 6.112 |
| initial-a90-d1-world30 | seamless | Routing rejected; original design retained: No complete scaffold route preserving every Corner bond was found. Seamless end-only routing is infeasible with the retained bonds and current one-period end-extension bounds. End turns force a separate scaffold loop through helices 0, 1, 28, 29; it cannot reach the remaining tracks without an interior seam. Use Seamed or change the cross-section/Join arrangement. | 0.132 |

Reproducer: `bash scripts/validation_guard.sh .venv/bin/python scripts/benchmark_hc_routing_initial_samples.py`. The embedded final command state supplies only the original replay fingerprint; construction executes every actual feature row from its recorded empty root. [Raw results](raw/join-honeycomb-routing-initial-2026-12-05.json).

## Reproduction

First reproduce the original panel and length-control native processes using `scripts/benchmark_join_honeycomb.py` and `scripts/benchmark_join_honeycomb_length.py`. Then run `bash scripts/validation_guard.sh .venv/bin/python scripts/benchmark_join_honeycomb_routing.py --output .development-artifacts/join-honeycomb-routing-new`. The 38-case plan can be listed with `--list` or narrowed with `--only CASE…`. The worker bound is 300 seconds, including all atom checks and independent replays. Source changes stop new admissions.

Native feature logs, exact input hashes, solver verdicts and per-stage timing remain in `.development-artifacts/join-honeycomb-routing-baseline/` and `.development-artifacts/join-honeycomb-routing-guarded/`. Owned scratch directories were removed after every case. The detailed solver and geometry results do not certify physical relaxation, arbitrary HC shapes, or alternate Join arrangements.

[Raw JSON](raw/join-honeycomb-routing-2026-12-05.json) · [CSV](raw/join-honeycomb-routing-2026-12-05.csv) · [Exact native figure atoms](raw/join-honeycomb-routing-native-contacts-2026-12-05.json) · [Native atom figure PDF](figures/join_honeycomb_routing_piercings.pdf)
