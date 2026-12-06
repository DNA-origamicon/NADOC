# Honeycomb Join: beam-length control

December 5, 2026. Follow-up to the [46-case screen](join_honeycomb_panel.md). The original crossbar was 96 bp and the stem 64 bp. All 20 early-rejected cases were retried with a 222 bp crossbar and 127 bp stem through native Extrude and Join commands. Fourteen original material rejections were also reproduced with a read-only intersection observer.

The crossbar has 63 bp more material on each end relative to the join; attachment bp therefore increases by 63. This preserves each original offset from the beam center. The stem adds 63 bp. Honeycomb repeats its helical phase every 21 bp, so these increments preserve phase. The former terminal stations are now interior stations; this does not claim that a T join can attach at the new free ends.

**Longer-beam results:** 13 applied, 1 geometry-failed, 6 precheck-rejected.

**13/14 former material rejections now solve, Apply and replay.** Of the other six cases, 5 still reject width alignment and 1 still reject directed scaffold/staple matching. More axial material does not repair those cross-section/strand-role constraints.

Successful solve + Apply: **10.11–33.17 s**, median **18.28 s**. Every accepted result has zero detected Join clashes, other contacts and ring piercings, and independently replays. Timings exclude source construction and replay. F6 was not rerun in this length control.

## Was length responsible?

All 14 reproduced material errors arise on the **Crossbar**, where a local corner-plane intersection lies outside its occupied bp0–95 span. These were finite-input-length rejections, not evidence of a general failure at those center-relative offsets. Six additional orientation cases were rejected before local intersections for width alignment or directed scaffold/staple compatibility; their longer-beam outcomes are listed below.

| Original case | Beam angle | Depth | Attachment bp, original → longer | Longer result | Solve + Apply / rejection | Clashes / piercings |
|---|---:|---:|---:|---|---:|---:|
| grid-a90-bp16-d0.5 | 90° | 0.5 | 16 → 79 | applied | 31.96 s | 0 / 0 |
| grid-a90-bp16-d2 | 90° | 2 | 16 → 79 | applied | 21.71 s | 0 / 0 |
| grid-a90-bp80-d0.5 | 90° | 0.5 | 80 → 143 | applied | 25.86 s | 0 / 0 |
| grid-a90-bp80-d2 | 90° | 2 | 80 → 143 | applied | 10.11 s | 0 / 0 |
| grid-a60-bp16-d0.5 | 60° | 0.5 | 16 → 79 | applied | 33.17 s | 0 / 0 |
| grid-a60-bp16-d2 | 60° | 2 | 16 → 79 | applied | 21.26 s | 0 / 0 |
| grid-a60-bp80-d0.5 | 60° | 0.5 | 80 → 143 | applied | 18.28 s | 0 / 0 |
| grid-a60-bp80-d2 | 60° | 2 | 80 → 143 | applied | 15.64 s | 0 / 0 |
| grid-a120-bp16-d0.5 | 120° | 0.5 | 16 → 79 | applied | 10.53 s | 0 / 0 |
| grid-a120-bp16-d2 | 120° | 2 | 16 → 79 | applied | 15.50 s | 0 / 0 |
| grid-a120-bp80-d0.5 | 120° | 0.5 | 80 → 143 | geometry-failed | 72.23 s | 2 / 0 |
| grid-a120-bp80-d2 | 120° | 2 | 80 → 143 | applied | 10.22 s | 0 / 0 |
| terminal-bp0 | 90° | 0.5 | 0 → 63 | applied | 10.89 s | 0 / 0 |
| terminal-bp95 | 90° | 0.5 | 95 → 158 | applied | 25.85 s | 0 / 0 |
| orientation-roll150 | 90° | 0.5 | 48 → 111 | precheck-rejected | 0.09 s | unmeasured |
| orientation-roll210 | 90° | 0.5 | 48 → 111 | precheck-rejected | 0.09 s | unmeasured |
| orientation-roll270 | 90° | 0.5 | 48 → 111 | precheck-rejected | 0.09 s | unmeasured |
| orientation-roll0 | 90° | 0.5 | 48 → 111 | precheck-rejected | 0.10 s | unmeasured |
| orientation-face30-roll30 | 90° | 0.5 | 48 → 111 | precheck-rejected | 0.10 s | unmeasured |
| hex-face30-roll30 | 90° | 0.5 | 48 → 111 | precheck-rejected | 0.03 s | unmeasured |

## Geometry failures exposed after adding material

**120° / former bp80 → bp143 / depth0.5:** all local intersections now lie inside the beams, but the native search fails after 72.23 s and 9 short-offset trials. Every trial retains at least 2 clashes involving the same non-corner helices; the best candidate has 0 ring piercings and a maximum seam bond of 0.1700 nm. Apply remains blocked. This is a separate neighboring-helix clearance problem exposed by removing the length restriction, not a remaining insufficient-length rejection. No new atom-pair inspection or production fix was performed in this follow-up.


## Original intersection evidence

The observer calls the unchanged native intersection function and records its result or error. It never replaces a station, model or verdict. The first out-of-span intersection for each short-beam control was:

| Case | Beam | Required station (bp) | Available span (bp) |
|---|---|---:|---:|
| grid-a90-bp16-d0.5 | Crossbar | -0.841 | 0–95 |
| grid-a90-bp16-d2 | Crossbar | -0.841 | 0–95 |
| grid-a90-bp80-d0.5 | Crossbar | 96.841 | 0–95 |
| grid-a90-bp80-d2 | Crossbar | 96.841 | 0–95 |
| grid-a60-bp16-d0.5 | Crossbar | -5.391 | 0–95 |
| grid-a60-bp16-d2 | Crossbar | -5.391 | 0–95 |
| grid-a60-bp80-d0.5 | Crossbar | 97.502 | 0–95 |
| grid-a60-bp80-d2 | Crossbar | 97.502 | 0–95 |
| grid-a120-bp16-d0.5 | Crossbar | -1.502 | 0–95 |
| grid-a120-bp16-d2 | Crossbar | -1.502 | 0–95 |
| grid-a120-bp80-d0.5 | Crossbar | 101.391 | 0–95 |
| grid-a120-bp80-d2 | Crossbar | 101.391 | 0–95 |
| terminal-bp0 | Crossbar | -16.841 | 0–95 |
| terminal-bp95 | Crossbar | 111.841 | 0–95 |

## Reproduction and scope

Run `bash scripts/validation_guard.sh .venv/bin/python scripts/benchmark_join_honeycomb_length.py --output .development-artifacts/join-honeycomb-length-new`. The fixed 34-case plan includes 14 short controls followed by all 20 padded retries. Native source hashes are pinned; all backend sources match the original 46-case screen. Numerical threads are limited to one; workers run serially with a 240-second bound per case, including replay. The solver and acceptance thresholds were unchanged.

Native construction histories, intersection observations and detailed per-attempt evidence remain under `.development-artifacts/join-honeycomb-length/`. All owned scratch directories were verified absent after completion. No `.nadoc` or `.nass` files are delivered by this benchmark.

[Raw JSON](raw/join-honeycomb-length-2026-12-05.json) · [CSV](raw/join-honeycomb-length-2026-12-05.csv)


## Native-model summary figure

![Native geometry of the seven remaining rejections](figures/join_honeycomb_rejections.png)

[PDF figure](figures/join_honeycomb_rejections.pdf) · [Measured rows, directed pairings, atom contacts and provenance](figures/join_honeycomb_rejections.json)

The four rectangular settings Side1/roll150°, Side1/roll210°, Side1/roll270° and Side2/roll30° have side:left-end:right-end selected-row counts 2:1:2, 2:2:1, 2:4:4 and 2:1:2. Side1/roll0° has 2:2:2, but both end rows are displaced 1.9486 nm from the side row along the common width. These are limits of the current centered coplanar row pairing; added axial length cannot remove them. Alternative lateral registration or different pairings would require separate validation.

The six-helix hexagonal Side2/roll30° control aligns its selected row widths exactly. Its left arm swaps scaffold/staple roles: for example, side Helix0 scaffold 3′ would meet end Helix6 staple 5′, and the reciprocal rail also swaps roles. The right arm preserves both roles. Thus the failure is strand-role continuity, not merely an incorrect 3′/5′ end combination.

The native offset-zero candidate for the 120°/bp143/depth0.5 failure reproduces the benchmark geometry. Its two contacts are Stem Helix26 bp110 FORWARD OP1 ↔ Crossbar Helix1 bp143 REVERSE O5′ (0.0702 nm), and Stem Helix26 bp110 FORWARD O5′ ↔ Crossbar Helix1 bp143 REVERSE OP1 (0.0762 nm). Both are below the 0.08 nm clash cutoff, outside the canonical corner pairs. The figure uses actual native backbone/atom coordinates. Pose illustrations use recorded Move commands, and all 14 source/pose/candidate histories independently replay. No failed Join was applied or part published.
