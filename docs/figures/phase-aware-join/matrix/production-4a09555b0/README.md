# Phase-Aware Join production matrix

14 December 2026 · NADOC revision 4a09555b04d8ba8045d6db3185047709d98bdac4

A/B diagnostic — not an authored design or approved production geometry.

The full rerun used the same 12,103 frozen requests as the previous matrix. The 10,360 primary cases combine 35 angles at 5° increments with 4 depths and 32 phases for square, and 8 half-layer depths and 21 phases for honeycomb. There is one compatible registration per case. Supplementary panels deliberately concentrate on challenging inputs. Pooled coverage does not estimate a design population.

## Reading the results

The grid gained 77 clean cases and lost 30, a net gain of 47. Reaching 99% takes 10,257 clean cases, 19 above the observed 10,238. Of 162 previously flagged cases, 76 became clean, 55 became unplaced and 31 still have contacts. One previously unplaced case became clean. All 5,624 cases from 45° to 135° passed. The two endpoints account for 70 of the remaining 122 grid exceptions.

The solver now rejects 48 grid configurations for duplex interference. It rejected 31 more grid cases while converting independently fitted bridges to a common donor record, including all 30 grid regressions. One additional shared-donor rejection occurred in the boundary panel. All 32 failed on square staples. The maximum heavy-atom differences for this transfer were about 1.02 to 4.47 times the 1e-9 nm cutoff. This check occurs before a placement exists. It does not test the O3′–P length or establish that a relaxed cutoff would yield a clean result. Of the 31 placed grid cases with contacts, 28 involve residual staple inserts and three involve paired tails. The 29 clashes and 91 piercings count events. An individual case can have several events.

Case 11960 moved from eight clashes and 32 piercings to clean. Case 4619 moved from four clashes and four piercings to a clearance rejection. Neither count includes tests on rejected geometry.

## Files and units

- **cases.csv** contains all requests and prior outcomes matched by case number. **exceptions.csv** is the subset with contacts or no placement. A blank event count indicates no placement. The change field describes changes of outcome class. A change in atom coordinates or issue type alone does not change that field.
- **summary.csv** gives per-panel and per-lattice counts. **grid.csv** contains all 420 angle and depth cells. Angle and roll are in degrees. Phase is the attachment bp modulo 32 or 21. Corner depth is in layers.
- **events.csv** identifies each clash pair or piercing bond and ring with local atom serials. Distances are in nm. Insert numbering begins at one. Coordinates and detailed execution records remain in the local diagnostic archive.
- **registration.csv** covers 896 independent eligibility checks at 90°, bp 48 and 97 bp per arm. All statuses matched the earlier screen. These checks are separate from the molecular totals.
- **transfer.csv** records the production exception frame for each failed shared-donor conversion. Fixed and moving identify the two cuts, and seed and shared_donor identify library entries. No tolerances or placements were changed.

## Checks

Native unassigned, unrouted inputs came from Create Bundle, Extrude with adjacent ligation off and Make Cluster. The run used the settled Phase-Aware Join search and its recorded choices. All outcomes reproduced in a fresh process. Checks included source immutability, topology, exact replay and matching coordinate digests for all placed cases. The largest absolute O3′–P length error among 7,008,476 edges touching fitted residues was 1.95e-10 nm or less, measured against 0.1607 nm. Native contact criteria used the full occupied heavy-atom model, the 0.037 nm proximity threshold with bonded exclusions, and bond–ring piercing tests. The replay pass repeated 167 contact screens including every flagged placement. Seven additional reference checks used an independent clash candidate search and the unpruned ring scan.

The results cover the specified unassigned inputs. Other sequences, angle and registration combinations outside the sample, downstream routing and mechanical stability remain open. Timings are mixed-concurrency diagnostics. No simulations or production changes were made.
