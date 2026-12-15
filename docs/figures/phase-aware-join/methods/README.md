# Phase-Aware Join calculations

[Seven-page vector figure](phase-aware-join-methods.pdf) · [Matrix](07-matrix.png) · [All requests](cases.csv) · [Exceptions](exceptions.csv) · [Contact events](events.csv)

The figure follows a square or honeycomb T-junction from the user's selections to the stored feature. The 8 × 8 primary grid includes one compatible face, end and roll per angle, depth and pivot phase. The additional panels deliberately sample harder geometry. The two totals answer different questions.

![Full atom screen by lattice, depth and angle](07-matrix.png)

## How to follow the calculation

The figure uses θ for the beam angle, b for the selected crossbar bp, b₀ for the oriented stem pivot and +z for increasing host bp. The earlier [anatomy diagram](../README.md) uses β, b₀ and +x for the beam angle, selected bp and increasing host axis. Both conventions measure the angle from increasing host bp toward the outgoing stem. Lengths are in nm unless marked bp. Angles in trigonometric functions are converted to radians.

| Plate | Calculation | Implementation |
|---|---|---|
| [1. T-junction](01-join.png) | Register the two faces and check strand polarity. Partition paired lanes, through helices and the residual stem. | [Registration](../../../../backend/core/phase_join.py), [square](../../../../backend/core/phase_join_sections.py), [honeycomb](../../../../backend/core/phase_join_hex.py) |
| [2. Clearance](02-clearance.png) | Compute signed intersections, round to stations and test finite duplex intervals against retained atoms. | [Beam](../../../../backend/core/phase_join_angle.py), [duplex screen](../../../../backend/core/phase_join_clearance.py) |
| [3. Lookup](03-lookup.png) | Query phase neighbors, estimate both terminal poses and pair independently fitted tails. | [Phase index](../../../../backend/core/phase_miter_continuous.py), [independent fit](../../../../backend/core/phase_join_pairs.py) |
| [4. Inverse kinematics](04-closure.png) | Rotate six axes per nucleotide, solve the closure and wall equations, then verify the stored donor. | [Projection](../../../../native/desktop/phase_miter_continuous.cpp), [signed transfer](../../../../native/desktop/phase_join_pairs.hpp) |
| [5. Paired retries](05-retry.png) | Recenter grazing queries, rank cuts by span and reopen unsolved or contacting lanes. | [Lane fitting](../../../../backend/core/phase_join_fit.py), [retry ranking](../../../../backend/core/phase_join_retry.py) |
| [6. Residual routing](06-recovery.png) | Match stem returns, cut through staples, solve inserts and select clean refinements. | [Routing](../../../../backend/core/phase_join_routing.py), [cuts](../../../../backend/core/phase_join_residual.py), [schedule recovery](../../../../backend/core/phase_join_recovery.py), [insert IK](../../../../backend/core/phase_join_ik.py) |
| [7. Validation](07-matrix.png) | Compare production to the previous frozen requests. Test every occupied atom on each placed design. | [Search](../../../../backend/core/phase_join_search.py), [contact screen](../../../../backend/core/phase_join_contacts.py), [Apply and replay](../../../../backend/api/part_phase_join.py) |

## Decision order and implementation details

The plates group related mathematics. During evaluation, scheduling precedes the clearance test because the duplex screen needs the actual retained endpoints. Every changed registration repeats that test.

1. **Bound the angle.** The UI searches each end of 5°–175° independently, using 24 bisections and rounding outward to 0.1°. The number field accepts finer input. The [square bounds](../../../../frontend/src/ui/join_angle.js) use the projected span, residual neighbors' furthest legal returns, both available host lengths and stem stock. The [honeycomb bounds](../../../../frontend/src/ui/join_honeycomb_limits.js) project each occupied half-layer and both signs. Both allow six bases of trim relief. These are necessary stock estimates. Actual placement can still fail.
2. **Register.** Use native unassigned, unrouted bundles of the same lattice. Match port positions and directed 3′ to 5′ ends under the selected quarter turn or allowed automatic rolls. A matched footprint can be irregular or unequal. The square stem pivot starts eight bases beyond its absolute projected setback. Honeycomb uses the most negative setback among the registered planes. The right-angle residual case can align to the first legal turn. A pivot offset changes the stem registration, never the requested crossbar bp.
3. **Schedule.** Form the residual graph in deterministic neighbor order. An edge needs the same lattice frame, opposite polarities, a legal scaffold nick and reciprocal crossover neighbors at one station. Search one repeat starting beyond both projected stations, retaining four bases of end allowance. Use maximum bipartite matching, then order returns by position. For an aligned retry, divide the projected port separation in bp by the signed repeat projection, round and move each directed pair by the smaller permitted nonnegative repeat count. Recheck the station. If alignment leaves no cut or needs more than 16 bases, retry without alignment. Set the receiving honeycomb phosphate using the sign of the 6° turn that maximizes separation after scheduling.
4. **Choose a registration.** For an oblique square join with a 16-base maximum, prefer alignment if it reduces that maximum to at most 12. If an oblique honeycomb schedule exceeds 16 bases, compare offsets 1–20 by maximum and total insert length, stopping early at a maximum of 14 or less. At θ ≤ 15° or θ ≥ 165° with a honeycomb core, also test other registrations within one repeat. Stop at the first clear core, otherwise retain the fewest core contacts. Motion can stop at the first viable preview.
5. **Screen and fit.** The projected cylinders bound the atom search. A hit with another paired lane constrains the cut requiring the smaller departure from nominal, preferring the stem on a tie. A through-axis hit can instead constrain a core return. Once the retained duplexes pass, query both phases. For donor reference k′ and wrap w in {0, 1, −1}, add (k − k′ − w + i, k − k′ − w + j) to its two cuts. Check the joint lengths against both f + m and the available oriented stem range. Use the first eligible independent cut on the ordinary settled path. The coupled projection can supply a closed fallback. A broad retry follows paired failure except for a square right angle. Compaction compares total length, then scaffold length, and never lengthens that tuple.
6. **Close the paired bridges.** Discard zero-radius sites for the wall. The wall activates at 1.12496 nm with 0.0006 nm additional inward correction. The four endpoint rows have damping 10⁻¹⁰ and active wall rows 10⁻⁵. Starting at iteration index 7, reject a trial if the unscaled peak step exceeds 1.5 rad, the endpoint error exceeds 0.15 or the radius exceeds 1.25 nm. Each stored transfer uses one donor with the chosen length pair and separate signed torsions. Rewriting compares only occupied heavy atoms. A failed rewrite discards that proposal without relaxing the 10⁻⁹ nm limit.
7. **Fit residual inserts.** Use the final posed ports, fixed neighboring atoms and already placed inserts. The initial seed is unperturbed. Trial j > 0 uses a normal perturbation with standard deviation min(1.6, 0.3j) and seed 813j + 31n for length n. The [three-stage schedule](../../../../backend/core/phase_join_ik.py) budgets 42, 24 and 40 iterations. Evaluate up to 24 contact rounds, refitting involved inserts in sorted order with up to eight seeds per round. Retain the fewest events. For oblique or honeycomb cases, seeds 192–255 then target individual inserts. A local improvement must remove at least one event without adding another.
8. **Recover a failure.** For obstructed honeycomb returns, advance the original directed pair past the last hit on either member and rank feasible schedules by maximum insert length, sum of lengths, maximum span, pivot and retry flag. For overlength honeycomb inserts, compare the 21 offsets under both alignment modes using minimax cuts and rank by maximum length, total length, pivot and retry flag. In both searches skip lengths over 16 and repeat the physical screen. Other paired failures can use 16 distinct span-ranked cuts per missing lane. Failed initial insert closure gets up to 64 seeds. An unsolved join stays unplaced.
9. **Refine contacts.** The settled seam screen includes both tails and the residual inserts with remapped covalent edges. Retry affected paired lanes first, excluding their old cut pair. For insert-only findings, resume from the selected torsions with seeds 256–383 on the oblique or honeycomb path. Keep a refinement only after the seam screen reports zero findings. Otherwise preserve the original closed placement. The viewport clash and piercing toggle remains the whole-design check.
10. **Record.** A provisional drag preview cannot be applied. Apply checks the settled preview token, revision and table digest. The feature saves the chosen registration, transfers, insert torsions and, where needed, the minimax flag or ordered return-index and station pairs. Replay validates legal stations and does not run donor search or torsion fitting. Versions 1–4 retain split crossbars, 5–8 keep the original axes and 9–12 encode recovered residual schedules.

## Measurements

A/B diagnostic — not an authored design or approved production geometry.

The earlier [production matrix](../matrix/production-4a09555b0/README.md) measured 10,238 clean primary cases. The [isolated comparisons](../matrix/experimental-retries-4a09555b0/join-retries.pdf) identified 115 recoveries on that grid. The integrated production rerun reproduced the recovered coordinates in all 149 gains across all panels. All 11,729 previously clean cases retained the same coordinate digest. No placement used a relaxed donor tolerance.

| Panel | Tested | Clean | Placed with contacts | Unplaced | Clean share |
|---|---:|---:|---:|---:|---:|
| 8 × 8 grid · Square | 4,480 | 4,476 | 0 | 4 | 99.91% |
| 8 × 8 grid · Honeycomb | 5,880 | 5,877 | 2 | 1 | 99.95% |
| 8 × 8 grid | 10,360 | 10,353 | 2 | 5 | 99.93% |
| Midpoints | 408 | 407 | 1 | 0 | 99.75% |
| Other footprints | 370 | 370 | 0 | 0 | 100.00% |
| Scale | 261 | 260 | 1 | 0 | 99.62% |
| Short arms | 588 | 372 | 0 | 216 | 63.27% |
| Boundaries | 116 | 116 | 0 | 0 | 100.00% |
| All panels | 12,103 | 11,878 | 4 | 221 | 98.14% |

The grid tests 35 angles from 5° through 175° in 5° steps. Square covers 32 phases and depths 1–4. Honeycomb covers 21 phases and depths 0.5–4 in half-layer steps. The integrated result is 99.93% on that grid. Pooled coverage includes deliberately shortened arms and is lower. These measurements do not establish performance for assigned sequences, arbitrary topology, every registration, the full angle continuum or mechanical stability.

### Seven remaining grid exceptions

| Case | Lattice | Angle | Depth | Pivot phase | bp | Face / end / roll | Outcome |
|---:|---|---:|---:|---:|---:|---|---|
| 1117 | Square | 170° | 1 | 28 | 252 | row+ / start / 0° | No closed paired bridge |
| 2299 | Square | 175° | 2 | 23 | 407 | column+ / end / 270° | No closed paired bridge |
| 2303 | Square | 175° | 2 | 27 | 411 | column+ / end / 90° | No closed paired bridge |
| 2309 | Square | 5° | 3 | 1 | 385 | row+ / start / 180° | No closed paired bridge |
| 5308 | Honeycomb | 160° | 0.5 | 10 | 178 | hc-0 / start / 0° | 4 clashes, 0 piercings |
| 6051 | Honeycomb | 155° | 1 | 6 | 153 | hc-6 / start / 180° | 1 clash, 1 piercing |
| 10736 | Honeycomb | 170° | 4 | 11 | 284 | hc-6 / start / 180° | No closed paired bridge |

### What the screen verifies

Native inputs used Create Bundle, Extrude with adjacent ligation off, and Make Cluster. The two-arm lengths, face, end, depth, angle, roll, pivot phase and attachment bp are given for each request. A clean case passed the topology and attachment checks and had neither a nonbonded clash below 0.037 nm nor a bond piercing a ring in the full occupied heavy-atom model. An unplaced case has blank event counts.

Every request was checked again in an independent process. Placed cases used recorded choices and exact coordinate hashes. Rejections reproduced the error and attempt sequence. The largest absolute error in 7,068,956 O3′–P lengths touching fitted residues was 1.973e-10 nm against 0.1607 nm. There were 129 repeated contact screens including every flagged placement and 7 separate checks using independent clash candidates and unpruned ring scans. The 896 [eligibility checks](registration.csv) matched the earlier classifications. They are separate from placement counts. No simulations were run.

[Panel counts](summary.csv) · [Angle and depth cells](grid.csv) · [Source and CSV digests](verification.json) · [Render the figure](render.py)

The case file uses the earlier production revision as its baseline. The field `recovered_by` identifies the isolated method that reproduced a gain. The values `skip`, `trim`, `ports`, `minimax` and `extras` mean failed-transfer skipping, advanced returns, alternate paired cuts, minimax cuts and additional torsion seeds. The field `same_atoms` compares the complete coordinate arrays when both designs placed. The `chosen_plan` column identifies the first successful attempt with the selected pivot and retry setting. The `recovery` field distinguishes residual schedules. Search and total times are mixed-concurrency diagnostics in seconds, unsuitable for interactive latency comparisons.

To regenerate the PDF and PNGs, run `python render.py` from this directory with NumPy, Matplotlib, Liberation Sans and DejaVu Sans available. The renderer reads the measured CSVs and checks the headline totals before saving the matrix page.
