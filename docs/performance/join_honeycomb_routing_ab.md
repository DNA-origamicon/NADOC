# HC Autoscaffold: isolated corner-preservation A/B comparison

**Retained A/B diagnostic evidence — not an authored design.** The demonstrated preservation method was subsequently approved; see [production integration and validation](join_honeycomb_routing_preserved.md). Original diagnostic coordinate files retain their original isolation labels.

The user authorized “A/B testing authorized for this HC Autoscaffold plan”: the 38 applied HC Join inputs, focusing on eight post-Autoscaffold piercing failures, comparing stable fitting order and reuse of the original corner where its anchors and surroundings permit.

**Original-corner reuse: 38/38 pass the scoped atom screen; 8/8 original piercing failures clear.** All 38 inputs and candidate states independently regenerate within 1e-9 nm. At the time of this isolated comparison, production retained the existing provider and rejection gate. The subsequently approved integration is documented separately.

**Stable order: 2/10 sampled states are clear.** This comparison covers all eight failed inputs plus two clean controls. It sorts local atom identities, local bonds and environment coordinates, retaining the same native optimizer. Reuse is tested on all 38; sorting is not claimed qualified on all 38. At long-beam 120°/bp79/depth2 (former short-beam bp16), sorting adds one clash and increases the piercing count from one to two.

## Observed root cause

Read-only tracing found seed bridges whose atom identities/order are unchanged and whose input coordinates differ only by floating-point roundoff. In the 120° example, a 3.27e-15 nm input difference becomes a 0.222 nm seed-placement difference; at 75°, 3.56e-15 nm becomes 0.189 nm. The later component closure can amplify those changed seeds further. This demonstrates sensitivity in the existing finite-difference seed fitter; it is not evidence of a real change in the rigid corner anchors. [Exact traced inputs and outputs](raw/join-honeycomb-routing-seeds-2026-12-05.json).

## What changes

Current is the normal native atom rebuild after recorded Seamed Autoscaffold. The donor is the clean native geometry immediately after Join. Both come from the original feature commands: Extrude, Rename Cluster, Extrude, Rename Cluster, Join, then Autoscaffold; pose-control cases also retain their actual Move/Rotate commands. Candidate copies only Corner-owned insert atoms and flexible endpoint phosphate atoms from the donor, requiring every rigid endpoint anchor to agree within 1e-9 nm. There is no fitted alignment, rounding of coordinates, change of bases, strand-role swap or connectivity change.

Maximum measured rigid-anchor discrepancy: 2.13e-14 nm. Largest Corner-associated bond after reuse: 0.1952 nm. All candidate atoms outside the defined Corner selection remain exactly equal to the current routed model. The complete candidate is screened against the routed environment, including new crossovers. The saved native documents/history, sequence, atom identities and bond graph are unchanged by each candidate provider.

![Current, original-corner candidate, displacement and full-model context](figures/join_honeycomb_routing_ab.png)

The first row follows the sugar ring moved across the helix 3/bp40 C6–N1 bond. The second follows the helix 2/bp27 insert O5′–C5′ bond through the helix 30/bp49 base ring. Current and Candidate use exactly the same local frame and scale. The source Join geometry already avoided these contacts; preserving it removes the newly introduced piercings.

## Every tested input

`long-` case names retain the original short-beam station. Their actual padded-beam attachment is 63 bp higher, preserving the center-relative position; the native case CSV records the actual station.

| Case | Current piercings | Sorted piercings | Reuse piercings | Reuse clashes | Max corner bond (nm) |
|---|---:|---:|---:|---:|---:|
| grid-a90-bp48-d0.5 | 0 | 0 | 0 | 0 | 0.1787 |
| grid-a90-bp48-d2 | 0 | — | 0 | 0 | 0.1689 |
| grid-a90-bp32-d0.5 | 0 | — | 0 | 0 | 0.1909 |
| grid-a90-bp32-d2 | 0 | — | 0 | 0 | 0.1952 |
| grid-a90-bp64-d0.5 | 0 | — | 0 | 0 | 0.1638 |
| grid-a90-bp64-d2 | 0 | — | 0 | 0 | 0.1930 |
| grid-a60-bp48-d0.5 | 0 | — | 0 | 0 | 0.1682 |
| grid-a60-bp48-d2 | 0 | — | 0 | 0 | 0.1921 |
| grid-a60-bp32-d0.5 | 0 | — | 0 | 0 | 0.1709 |
| grid-a60-bp32-d2 | 0 | — | 0 | 0 | 0.1634 |
| grid-a60-bp64-d0.5 | 0 | — | 0 | 0 | 0.1848 |
| grid-a60-bp64-d2 | 0 | — | 0 | 0 | 0.1640 |
| grid-a120-bp48-d0.5 | 2 | 2 | 0 | 0 | 0.1724 |
| grid-a120-bp48-d2 | 0 | — | 0 | 0 | 0.1797 |
| grid-a120-bp32-d2 | 0 | — | 0 | 0 | 0.1631 |
| grid-a120-bp64-d0.5 | 0 | — | 0 | 0 | 0.1743 |
| grid-a120-bp64-d2 | 0 | — | 0 | 0 | 0.1648 |
| intermediate-a75-d1 | 1 | 1 | 0 | 0 | 0.1709 |
| intermediate-a75-d1.5 | 0 | — | 0 | 0 | 0.1937 |
| intermediate-a105-d1 | 0 | — | 0 | 0 | 0.1715 |
| intermediate-a105-d1.5 | 0 | — | 0 | 0 | 0.1739 |
| orientation-opposite-face | 1 | 1 | 0 | 0 | 0.1709 |
| hex-face60-roll0 | 0 | 0 | 0 | 0 | 0.1700 |
| world-rotation30 | 0 | — | 0 | 0 | 0.1627 |
| initial-stem-rotation30 | 0 | — | 0 | 0 | 0.1787 |
| long-grid-a90-bp16-d0.5 | 0 | — | 0 | 0 | 0.1700 |
| long-grid-a90-bp16-d2 | 2 | 2 | 0 | 0 | 0.1681 |
| long-grid-a90-bp80-d0.5 | 0 | — | 0 | 0 | 0.1760 |
| long-grid-a90-bp80-d2 | 1 | 1 | 0 | 0 | 0.1661 |
| long-grid-a60-bp16-d0.5 | 0 | — | 0 | 0 | 0.1742 |
| long-grid-a60-bp16-d2 | 1 | 1 | 0 | 0 | 0.1922 |
| long-grid-a60-bp80-d0.5 | 0 | — | 0 | 0 | 0.1694 |
| long-grid-a60-bp80-d2 | 1 | 1 | 0 | 0 | 0.1866 |
| long-grid-a120-bp16-d0.5 | 0 | — | 0 | 0 | 0.1918 |
| long-grid-a120-bp16-d2 | 1 | 2 | 0 | 0 | 0.1770 |
| long-grid-a120-bp80-d2 | 0 | — | 0 | 0 | 0.1754 |
| long-terminal-bp0 | 0 | — | 0 | 0 | 0.1834 |
| long-terminal-bp95 | 0 | — | 0 | 0 | 0.1766 |

## Bonds and limits

Ordinary native crossover interpolation already produces bonds over 0.200 nm after F6, including C3′–O3′, P–O5′, O5′–C5′ and O3′–P. The report retains their whole-model counts rather than treating every bond as a Corner bond. Reuse is checked for additional long bonds, and the per-junction data checks all bonds touching movable Corner atoms. This is routing/placement evidence, not a statement that every ordinary interpolated chemical bond is at equilibrium or a simulation-readiness certificate.

Seamless feasibility is unchanged: these same 38 inputs have no end-only route under the current retained-bond and extension constraints. Placement reuse cannot connect separate topological loops. Other phase/sequence/cross-section combinations and repeated editing workflows are not exhaustively qualified by this finite panel. In aggregate, the tested 3′ and 5′ endpoints cover 21 and 21 of the 21 bp phase stations respectively; this is not an exhaustive angle × phase-pair sweep.

Diagnostic transfer alone takes 0.110–1.498 s (median 0.648 s). This excludes donor generation, current model generation, whole-model checking and independent regeneration; it is not an end-to-end speedup claim.

## Reproduction and approval boundary

The complete comparison record, immutable native process inputs, implementation archive, canonical-table archive and package versions are retained in `.development-artifacts/join-honeycomb-routing-ab/`. Extract the implementation and data archives only into an isolated checkout. Run `bash scripts/validation_guard.sh .venv/bin/python scripts/study_hc_scaffold_geometry.py --replay-inputs .development-artifacts/join-honeycomb-routing-ab --output .development-artifacts/join-honeycomb-routing-ab-new` to use only the frozen inputs. All workers are serial with one numerical thread and a 300-second bound. Original sources/histories are replayed before both generations. Owned scratch directories are removed after every case. A further fresh-process replay using only the frozen 120° input reproduces donor, current, sorted and reuse coordinates bit for bit; its receipt is in `.development-artifacts/join-honeycomb-routing-ab-frozen-replay/`. The three earlier native samples, outside this 38-case A/B grant, also pass Seamed without replacement geometry; see the [41-case native audit](join_honeycomb_routing.md).

The isolated comparison changed no normal display/export/simulation provider, regenerated no geometry lock and published no candidate design. After reviewing this evidence, the user explicitly approved **“Approve guarded corner preservation”** (conversation reply `call_1ada32bb4cdb4fc688af3a60007e15d3`, item 0). Production integration records `join_corner_preservation: 1` on new HC Autoscaffold commands, preserves matching rigid anchors and requires whole-model checks before commit. Its production verification is reported separately in [guarded preservation validation](join_honeycomb_routing_preserved.md). The earlier A/B grant alone did not authorize promotion.

[Detailed measurements and per-junction deltas](raw/join-honeycomb-routing-ab-2026-12-05.json) · [Case CSV](raw/join-honeycomb-routing-ab-2026-12-05.csv) · [Exact illustrated contacts](raw/join-honeycomb-routing-ab-contacts-2026-12-05.json) · [Figure PDF](figures/join_honeycomb_routing_ab.pdf)
