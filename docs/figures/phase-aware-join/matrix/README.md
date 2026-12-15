# Phase-Aware Join validation

[Current production methods and measurements](../methods/README.md) · [4a09555b0 baseline](production-4a09555b0/README.md) · [Isolated retry comparisons](experimental-retries-4a09555b0/join-retries.pdf)

## Earlier matrix

14 December 2026 · NADOC · Unassigned square and honeycomb T-bars

[Explore individual cases](explore.html) · [Figure PDF](join-matrix.pdf) · [All configurations](cases.csv) · [Exceptions only](exceptions.csv) · [Contact events](events.csv)

**The 8×8 grid cleared 10,191 of 10,360 configurations (98.37%).** Square reached the 99% target on this grid. Honeycomb fell short. The largest unresolved group consisted of contacts between duplexes on opposite arms. Fitting different bridge torsions at unchanged cuts cannot move those atoms.

![Number of attachment phases that failed by angle and depth](join-matrix.png)

Across all six panels there were **12,103 solver requests** at 134 distinct beam angles. Of these, 11,627 finished clean, 232 closed with contacts and 244 failed to place. The panels intentionally oversample difficult cases, including attachment positions near the stock limit. The combined count is useful for debugging. It does not estimate success across user designs.

## What passed

A clean result required placement, unchanged input, topology checks, replay, chemical closure and zero native clashes and ring piercings over the complete occupied model. A closed design with contacts remains an advisory result in NADOC. A request without a placement has no contact score. Each configuration counts once regardless of the number of copies of a motif.

| 8×8 panel | Clean | Closed with contacts | No placement | Clean share |
|---|---:|---:|---:|---:|
| Square, 5° grid | 4,438 / 4,480 | 42 | 0 | 99.06% |
| Honeycomb, 5° grid | 5,753 / 5,880 | 120 | 7 | 97.84% |
| Combined, 5° grid | 10,191 / 10,360 | 162 | 7 | 98.37% |
| Square, sampled midpoints | 133 / 136 | 3 | 0 | 97.79% |
| Honeycomb, sampled midpoints | 261 / 272 | 10 | 1 | 95.96% |

The 162 flagged grid placements included 67 with clashes alone, 62 with piercings alone and 33 with both. Their 437 atom pairs and 508 bond–ring intersections include repeated motifs. Reaching 99% requires 66 more clean cases overall, or 69 more honeycomb cases to reach 99% on that lattice independently while preserving the current successes.

## Where the failures concentrate

All **5,624** grid cases from 45° through 135° passed. Square also passed all 3,200 cases from 30° through 150°. At the two endpoints square cleared 245/256 and honeycomb 277/336. Overall, 159 of the 169 exceptions occurred within 25° of parallel or antiparallel arms. These observations apply only to the sampled configurations. The most affected depth was honeycomb 0.5, with 44 exceptions, 30 of them at the two endpoints.

Each individual angle has 296 cases spanning 128 square and 168 honeycomb depth–phase pairs.

| Acute angle | Exceptions | Obtuse angle | Exceptions | Combined |
|---:|---:|---:|---:|---:|
| 5° | 33 | 175° | 37 | 70 |
| 10° | 8 | 170° | 11 | 19 |
| 15° | 7 | 165° | 8 | 15 |
| 20° | 19 | 160° | 18 | 37 |
| 25° | 7 | 155° | 11 | 18 |
| 30° | 5 | 150° | 3 | 8 |
| 35° | 0 | 145° | 0 | 0 |
| 40° | 1 | 140° | 1 | 2 |

## What needs development

The table groups the **169 grid exceptions** by the atoms involved or the final failed operation. The suggested changes are hypotheses for future testing. No production settings were changed.

| Failure class | Square | Honeycomb | Evidence and proposed next test |
|---|---:|---:|---|
| Duplex against duplex only | 13 | 82 | All 95 involved opposite arms. In 38 cases the only contacts were between nonbridging phosphate oxygens. Check both duplexes before expensive insert fitting. Rank alternative cuts and stem registrations against both arms. |
| Paired corner | 12 | 24 | A fitted scaffold or staple tail contacted itself, another tail or a duplex. Fourteen were at 5°/175°, 16 at 20°/160° and six at 25°/155°. Trigger a wider trim search on a contacting lane even when it closes. Include adjacent lanes in the score. |
| Residual staple insert | 16 | 13 | In 26 of 29 designs an insert met a duplex, including four with additional insert contacts. Three showed only self-contact or self-piercing. Reconsider the shared cut, legal stem return and neighboring inserts together when torsion fits stall. |
| Multiple groups | 1 | 1 | Both had a duplex–duplex event and a paired-tail event. Validate the combined result after changing either part. |
| Insert length | 0 | 6 | At depth 1 the through staple exceeded the 16-base policy. Revisit the return and cut schedule before changing the length allowance. |
| Insert closure | 0 | 1 | A residual insert failed the chemical test after the paired solution recovered. Try another discrete schedule before spending more iterations on the same end frames. |

**A larger donor table is a lower priority.** Every final failure to place on the 5° grid occurred at the residual interface. The 1,855 maximum-depth cases all closed and 1,839 passed the full screen. New donors may help particular paired contacts. A larger table alone would leave the dominant duplex contacts and failed through staples unresolved. Even clearing all 59 honeycomb exceptions at 5° and 175° would leave ten additional recoveries needed for that lattice to reach 99%.

### How much work did the fallback do?

The first lookup evaluated up to 400 candidates per distinct paired lane in the first attempted plan. A lane can lack any closed candidate or have closed candidates that all make local contacts. A single T-bar may have both kinds of lane. The categories below overlap. “Finished clean” describes the selected whole design after all stages. It does not establish which stage caused the improvement.

| Observed search condition on the grid | Cases | Finished clean |
|---|---:|---:|
| First plan had a lane without a closed candidate | 821 | 750 |
| First plan had a lane with only contacting closed candidates | 780 | 720 |
| Either first-plan lookup problem | 1,272 | 1,155 |
| Shifted trim search attempted | 1,255 | 1,159 |
| Wider search ranked by both backbone spans attempted | 195 | 138 |
| Multiple placement plans attempted | 1,427 | 1,328 |
| Insert closure required another seed | 321 | 290 |
| Residual insert contact refit attempted | 6,282 | 6,148 |
| Final single-insert rescue attempted | 616 | 535 |
| All 21 honeycomb stem registrations scored | 46 | 1 |

Three findings guide the next experiment.

1. **Retry on evidence of contact.** In 24 cases the first lookup found at least one lane with only contacting closed candidates and neither wider trim search ran. All 24 had whole-model contacts, at 20°, 25°, 155° or 160°. The automatic flank search currently starts at 165° unless a retry is already active. Test a contact trigger across the entire range, preserve clean lanes and verify neighbors.
2. **Screen duplexes early.** Of the 46 cases that scored all 21 honeycomb registrations, 44 ended with duplex-only contacts and one had mixed contacts. In 24 of the 836 cases where the selected honeycomb core score was zero, the full model still had contacts, 15 duplex-only and nine paired. The core score covers a subset of the model. Check both interfaces before accepting a zero. Prioritize registrations with an inexpensive conservative test of the rigid arm geometry.
3. **Change discrete choices when torsion retries stall.** Of the 29 grid cases with residual-insert contacts alone, 28 reached the final single-insert rescue. Test neighboring legal returns, through cuts and coupled insert choices. Compare against the same input, attachment tolerance and whole-model screen.

The grid used 15,471 placement attempts. Under mixed concurrency the median successful search took about 1.24 s, the 95th percentile about 11.9 s and the slowest 299 s. Case 5377 tried 42 plans. There were 152 searches over 30 s. These times cover instrumented production search and exclude the independent full-model detector, UI preview and rendering. They are unsuitable for forecasting interactive latency.

## Residual failures without a placement

The six length failures were all honeycomb depth 1. Angle / phase pairs were 30° / 2, 30° / 11, 40° / 9, 140° / 18, 150° / 4 and 150° / 16. The current rule uses one base of slack and 0.55 nm per base, so the 16-base limit corresponds to a scheduled span of at most 8.25 nm. Exceeding this implementation limit leaves physical feasibility open.

I evaluated the existing cut and return cost at all 21 stem offsets in both normal and retry mode for each failure. All 252 evaluations are in the [span inventory](insert-lengths.csv). The best maximum span in each case was between 8.3083 and 8.5565 nm, exceeding the budget by 0.0583–0.3065 nm. Every case needed at least four inserts over the cap, with a best maximum of 17 bases. Four cases had an untried offset that reduced the maximum span, but none fit inside 16. The retry mode can reuse the original schedule, so these are 42 evaluations per case, not necessarily 42 distinct schedules.

Try a joint search over both through-staple cuts and legal stem returns that explicitly minimizes the maximum span above 8.25 nm. Use the current 16-base closure and full contact checks on any newly feasible schedule. If the discrete choices are exhausted, a 17-base pilot would test whether the extra base can close and clear its neighbors. The span calculation alone cannot establish that.

At 175°, depth 0.5, phase 17 (case 5381), the initial attempt failed at the paired corner. Its retry passed that stage and stopped at residual staple closure. At the midpoint 162.5°, depth 1, phase 9 (case 6088), the first attempt exceeded the insert limit and its retry stopped at residual closure. The failed inserts were 11 and 14 bases respectively. Each exhausted all eight initial torsion seeds. Both are shorter than the 16-base cap, so lifting the cap alone would leave this problem open.

## Additional panels

Across all panels the 232 closed designs with contacts comprised 106 duplex-only, 80 paired, 41 insert and five mixed cases. The 244 requests without placements comprised 72 explicit stock rejections, 164 paired closure failures on short stock, six insert length failures and two insert closure failures.

**A strong candidate for the next fix** is the contact trigger. Across all panels, 66 first plans reported a lane with only contacting closed candidates and never ran either wider trim search. Two of these requests failed to produce a placement. All 64 that closed retained contacts, 60 involving paired tails alone, three mixed and one duplex-only. This association does not guarantee success after widening the search.

The supplemental requests deliberately stress different conditions. Their clean shares describe their own samples. Pooling them would give extra weight to near-limit inputs.

| Panel | Lattice | Clean | Contacts | No placement | Clean share |
|---|---|---:|---:|---:|---:|
| 2×2 controls | Square | 32/32 | 0 | 0 | 100.00% |
| 2×2 controls | Honeycomb | 42/42 | 0 | 0 | 100.00% |
| Unequal | Square | 63/64 | 1 | 0 | 98.44% |
| Unequal | Honeycomb | 80/84 | 4 | 0 | 95.24% |
| Perforated | Square | 64/64 | 0 | 0 | 100.00% |
| Perforated | Honeycomb | 82/84 | 2 | 0 | 97.62% |
| Size sweep | Square | 85/87 | 2 | 0 | 97.70% |
| Size sweep | Honeycomb | 161/174 | 13 | 0 | 92.53% |
| Angle transition | Square | 54/58 | 4 | 0 | 93.10% |
| Angle transition | Honeycomb | 43/58 | 15 | 0 | 74.14% |
| Short arms | Square | 176/196 | 3 | 17 | 89.80% |
| Short arms | Honeycomb | 160/392 | 13 | 219 | 40.82% |

The footprint panel spans every attachment phase at each tested depth with the angle and compatible registration varying. Unequal bundles use a 6×8 crossbar and 4×6 stem. Perforated bundles use two 4×6 bounding boxes with columns 2 and 3 removed. The size sweep covers square footprints of side 6, 10, 12, 14 and 16 on both lattices at 23.3°, 90° and 156.7°, varying phase and registration across depths.

| Other footprints | Clean | Contacts | No placement |
|---|---:|---|---|
| Square 2×2 | 32/32 | — | — |
| Square unequal | 63/64 | 1 paired | — |
| Square perforated | 64/64 | — | — |
| Square 6x6 | 9/9 | — | — |
| Square 10x10 | 15/15 | — | — |
| Square 12x12 | 18/18 | — | — |
| Square 14x14 | 20/21 | 1 insert | — |
| Square 16x16 | 23/24 | 1 insert | — |
| Honeycomb 2×2 | 42/42 | — | — |
| Honeycomb unequal | 80/84 | 3 duplex, 1 paired | — |
| Honeycomb perforated | 82/84 | 2 paired | — |
| Honeycomb 6x6 | 18/18 | — | — |
| Honeycomb 10x10 | 27/30 | 1 duplex, 2 insert | — |
| Honeycomb 12x12 | 32/36 | 3 insert, 1 paired | — |
| Honeycomb 14x14 | 42/42 | — | — |
| Honeycomb 16x16 | 42/48 | 1 insert, 1 duplex, 4 paired | — |

Even the central angle range needs independent footprint checks. At 90° two large square inputs retained insert contacts, cases 10974 and 10998. The unequal honeycomb inputs had duplex contacts at 60° and 90.1°, cases 11384 and 11387. A clean 8×8 input cannot certify a different cross-section.

### Quarter-degree transition

These 8×8 requests hold both arms at depth 4, attach the start of the stem at roll 0° and phase 7, and sample 14°–21° and 159°–166° in 0.25° steps. The table lists the sampled angles with contacts. A range includes its endpoints at this sampling interval.

| Lattice | Angles with contacts |
|---|---|
| Square | 16.25, 19.5, 160.5, 164.5 |
| Honeycomb | 15.5, 16, 17.25, 18.5–18.75, 20.5–20.75, 159.25, 161.25–161.5, 162.75, 163.25, 163.75–164, 164.5 |

All 116 transition probes closed. The 19 remaining contacts were paired-corner cases where the initial search had a contacting lane and the wider trim routines never ran. At 16.25° on square, the adjacent 16° and 16.5° probes were both clean. This is a reason to check the exact requested angle.

### Short-arm boundaries

Both bundles have 97 bp. The requested bp runs from 24 to 72 inclusive at 90°, using the start of the stem, roll 0° and row+ or hc-0. These are direct solver probes of all positions meeting the basic 24-bp margin, including requests that a tighter geometric slider may exclude. The table records observed results on this stock. Disjoint intervals indicate that clearance can change with phase.

| Lattice | Depth | Clean bp | Contacts at bp | Insufficient stock at bp | No closed paired lane at bp |
|---|---:|---|---|---|---|
| Square | 1 | 27–70 | — | 24–25, 71–72 | 26 |
| Square | 2 | 27–70 | — | — | 24–26, 71–72 |
| Square | 3 | 27–70 | 71 | — | 24–26, 72 |
| Square | 4 | 27–70 | 26, 71 | — | 24–25, 72 |
| Honeycomb | 0.5 | 39–57 | — | 24–38, 58–72 | — |
| Honeycomb | 1 | 38–58 | — | 24–35, 61–72 | 36–37, 59–60 |
| Honeycomb | 1.5 | 38, 40–58 | 39, 59 | 24–28, 68–72 | 29–37, 60–67 |
| Honeycomb | 2 | 38–39, 41–58 | 37, 40 | 24–25, 71–72 | 26–36, 59–70 |
| Honeycomb | 2.5 | 38–56, 58 | 57, 59 | — | 24–37, 60–72 |
| Honeycomb | 3 | 38, 40–57 | 39, 58 | — | 24–37, 59–72 |
| Honeycomb | 3.5 | 39–58 | 37–38, 59 | — | 24–36, 60–72 |
| Honeycomb | 4 | 37, 39–58 | 38, 59 | — | 24–36, 60–72 |

For this 97-bp example, the intersection of all clean depth ranges is bp 27–70 for square and bp 41–56 for honeycomb. The basic attachment margin alone cannot predict clean closure. A useful next check would first bound all surviving arm lengths, then check for a closed donor at the selected bp and finally run a contact screen. Keep the stock, closure and contact results separate in the UI.

## Test design and scope

- **Primary grid** used unassigned, unrouted 8×8 crossbars and stems with adjacent ligation off. Each of 35 angles from 5° to 175° had all four square depths and 32 square phases, plus all eight honeycomb half-layer depths and 21 honeycomb phases. Phase is the absolute attachment bp modulo the lattice repeat. Stock varied by angle to provide room at both ends, from 253 to 1,009 bp per bundle. There is one compatible registration per angle, depth and phase combination.
- **Registration** varied across the grid. Each of eight square roll/end combinations appears 560 times using row+ or column+. Each of four honeycomb combinations appears 1,470 times using hc-0 or hc-6. A separate 90° registration screen on 97-bp 8×8 stock at bp 48 tested every face, quarter turn, end and depth. It accepted 64/128 square requests and 32/768 honeycomb requests. Square rejections were polarity conflicts. Honeycomb rejections failed the combined plane, polarity and pairing requirements. This screen checks geometric eligibility only. See [all registration outcomes](registration.csv).
- **Midpoints** tested 7.5° through 172.5° at 5° intervals with one rotating phase per depth. All 216 midpoint cases inside 45°–135° passed. These samples and the primary grid cannot guarantee the intervening continuum, all arm lengths, all irregular layouts, every rotation at every phase, assigned sequences, later routing, simulation stability or laboratory behavior.
- **Construction** used the native Create Bundle, Extrude and Make Cluster operations, followed by production Phase-Aware Join search. The crossbar was fixed. Native unassigned thymine templates, actual paired transfers, insert torsions and the existing honeycomb receiving-phosphate adjustment were used. No new placement model, relaxation or simulation was used.
- **Checks** included topology occupancy and junction integrity, exact replay, bridge closure and the native 0.037 nm proximity threshold with one- and two-bond exclusions. The detector used the complete heavy-atom graph with conservative spatial pruning and the native ring-intersection test. Slight van der Waals overlap can still be present. Maximum measured bridge O3′–P error on the primary grid was 6.62 × 10⁻¹¹ nm relative to 0.1607 nm. The acceptance tolerance was 10⁻⁸ nm.

**Independent verification.** A separate process reopened the recorded inputs and reproduced all 11,859 placed configurations from the saved choices. It compared complete coordinate arrays by hash, rechecked topology and attachment distances, and reproduced all 244 rejected requests and their search traces. Of 355 repeated contact screens, all 232 flagged placements were included. A second candidate-discovery method using a spatial tree and unpruned native ring scan agreed on 7 controls. The validation refers to the production command and its replay. No new part or assembly was published.

## Reading the data

[Cases](cases.csv) contains one row per request. [Exceptions](exceptions.csv) filters that table to every non-clean request. [Summary](summary.csv) groups by panel, lattice and one parameter at a time. [Attempts](attempts.csv) records every tried plan, including rejected ones. [Events](events.csv) lists the involved atoms, bond and ring for each final contact. The [interactive explorer](explore.html) works offline with embedded data.

- **case** is the common identifier. **phase** and **bp** distinguish periodic attachment from absolute position. Length applies to both starting bundles. Roll is in degrees. **stem_offset** measures a registration change in bp. **rank_max** is the largest one-based rank selected in an initial lane query across all attempts, prior to widened searches.
- **fallback** denotes any recorded search difficulty, alternate registration, retry plan or additional insert fitting. **stages** lists overlapping observations across attempts. **retry** identifies the selected plan's retry setting. A preferred shorter return may invoke it on the first attempt. **selected_core_score** is blank when the restricted honeycomb core check did not run. A blank contact count indicates no placement.
- **attachments** counts O3′–P edges touching fitted residues, including internal bridge edges. **max_error_nm** is their largest absolute bond-length error. In the event table the first two atoms give the clash pair or piercing bond. **ring** lists the pierced ring atoms. Each duplex or paired atom label gives its arm, source lattice coordinates, strand, bp, region and atom name. Insert ordinal and insert base count from 1. Atom serials are zero-based within the diagnostic array.
- In the attempt table the invalid, unclosed and contacting candidate counts describe only lanes lacking a clear initial fit. Counts of locally clear, contacting or unclosed alternatives refer to widened searches. IK counts are grouped by seed 0, seeds 1–7, seeds 8–191 and seeds 192–255. An unselected plan is not an independent design.
