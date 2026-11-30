# HC 6HB corner motifs

Native 168 bp honeycomb 6HB; cut at bp 84; direction 0°; angles 45–90° in 5° steps. Open the `.nadoc` files in this folder through Library → This computer → Shared Designs. Each part has native Extrude, Make Cluster and Corner history, guarded publication, and saved/reopened independent replay.

All ten native models pass the severe-contact, ring-piercing, covalent-bond and bridge-angle screens. All Full-view backbone edges are measured, with none above 1.2 nm. Twelve intentional forced seam connections join the two six-helix arms in every design. See the exact-design receipts and complete junction census in `review/ANGLE/`. No physical relaxation, sequence design or scaffold/staple routing qualification is implied.

| Angle | Native fit (s) | Changed seam pairs since previous angle | Closest within-angle anchor mismatch (nm) |
|---:|---:|---:|---:|
| 45° | 3.32 | — | 0.136 |
| 50° | 2.27 | 3/6 | 0.132 |
| 55° | 2.39 | 3/6 | 0.175 |
| 60° | 2.68 | 3/6 | 0.217 |
| 65° | 2.54 | 5/6 | 0.438 |
| 70° | 2.74 | 3/6 | 0.342 |
| 75° | 2.91 | 4/6 | 0.145 |
| 80° | 3.21 | 2/6 | 0.154 |
| 85° | 2.92 | 2/6 | 0.165 |
| 90° | 3.20 | 4/6 | 0.190 |

Timings measure synchronous native atomistic construction in one sequential study process, excluding import, screening, publication and UI rendering. They are not cold-start completion benchmarks.

The largest discrete transition is 60→65°: five of six reciprocal seam pairs change endpoint cuts or insert lengths. Every 5° interval changes at least two pairs. Insert length alone is insufficient to identify interchangeable motifs: no within-angle pair has exact endpoint equivalence under the existing direction-preserving, chemical-identity matcher (1e-6 nm tolerance). The closest mismatch ranges from 0.132 to 0.438 nm. This is not a proof against equivalence under strand/side permutations or alternative cuts, which have not been searched here.

Initial motif families should retain both terminal frames, endpoint bp/phase, strand direction, insert sequences and neighboring environment. At 45° the visible seam pairs 0–6 and 1–7 share 1/3-base insert counts, 2–8 and 5–11 share 3/3, and 3–9 and 4–10 share 3/2. Their equal counts do not establish geometrically reusable placements. Further HC lookup work should test phase/side permutations and endpoint retreats before proposing common seeds. The square lookup was not used to build these HC models.

Construction/review script: `scripts/study_honeycomb_corner_series.py`. Detailed numerical observations: `analysis.json`. Saved/reopened proof receipts: `publication.json`.
