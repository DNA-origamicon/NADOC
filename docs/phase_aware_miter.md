# Phase-Aware Miter

Choose **Tools → Corner**. Phase-Aware Miter is the default. Choose **Routed Corner** for the original routing solver. Select the entire straight bundle. For an unassigned or all-T square or honeycomb bundle up to eight rows deep, both **Angle** and **Direction** accept fractional degrees. Each slider advances in 0.01° increments. Type a value for finer precision. The turn limit updates with direction and plane position. See [direction and angle limits](honeycomb_phase_miter.md) and the [illustrated method](figures/phase-aware-miter/README.md). Type an integer plane position in bp to select the offset. The cylinder preview shows the two arms and the terminal duplex cuts. After a pause, the editor checks the sequence and displays the Full preview. Apply reuses the prepared result and checks the current revision again.

The gold **Miter anchor** marks the hinge at the selected bp in both previews. When several axes share the outside face, the marker follows a central axis on that face. A sparse honeycomb bundle at 0° direction can have an unoccupied reference line, so the marker may sit just outside the nearest helix. The callout disappears on Apply or Cancel.

## Square lattice at the calibrated settings

- One native square bundle starting at bp 0. Its footprint may be shifted, hollow, irregular or wider than eight columns. The original table covers any subset spanning up to eight row positions, measured from the minimum to maximum row inclusive. A missing row still counts toward that span. The additional approved TT placements below reach 16 rows.
- One full-length scaffold and one antiparallel staple per helix. Use an unrouted bundle without extensions, insertions, deletions, crossovers, secondary poses or other attached geometry.
- Turn 5°–150° in 5° steps and direction 0°. Set the plane anywhere with enough material for both exact cuts on each helix. The offset is the plane position modulo 32. The moving side turns toward +Y about the outer row, around the negative X axis.
- For up to eight rows, assign complete A/C/G/T scaffold sequences and either leave all staples unassigned or assign their complements. Fully unassigned bundles use native TT display templates and retain empty sequences. Uniform TT, AT, TA, CG and GC and one deterministic mixed control have precomputed rotations. Other supported assignments show **sequence fit**. Mixed assignment status within the scaffold set or within the staple set remains unsupported.

### Coverage by footprint at direction 0°

Depth is the cell row minus the minimum row. The outer row has depth 0. The number of columns along the bend axis does not affect the lookup. These coverage rules apply within the available length of both arms.

| Occupied depths | Turns | Plane offset | Assignment |
| --- | --- | --- | --- |
| Any subset of 0–7 | 5° through 150° in 5° steps | 0–31 | Six controls or a sequence fit |
| Any subset of 0–15 | 5° | 1 | Unassigned or TT |
| Any subset of 0–15 | 90° | 0 | Unassigned or TT |
| Any subset of 0–15 | 150° | 15 | Unassigned or TT |
| Two-helix control and exact subsets | 90° | 1–31 | Unassigned or TT |

For the last row, each column reaching depth 15 may contain only depths 0 and 15, with odd checkerboard parity at depth 15. Other columns must stay within depths 0–7. A two-helix test cannot certify intervening neighbors in the same column. The check covers all occupied cells before Apply. An unsupported combination keeps the construction guide available if the bundle is long enough.

For example, use a 16-row, two-column square bundle of 321 bp, a plane at bp 160 and a 90° turn. Applying the miter creates 64 half-helices and 96 strands. All 32 staples cross the seam and all 32 scaffold gaps stay open.

## What Apply changes

Apply creates one **Corner** feature. It trims both arms, keeps the fixed helix and strand identifiers, and creates a separate moving cluster with deterministic identifiers. Distal bp numbers and retained sequence letters stay in their original order. Each lane has a scaffold tail and a staple tail, each extending from its 3′ end. If a tail reaches the same global bp as the opposite end, both halves retain that index and its base. The popup gives the count before committing.

**Apply connects the staple on each helix and leaves its scaffold gap open.** A bundle of N helices produces 2N half-helices, N continuous staples and 2N scaffold strands. The original staple ID owns both domains and the retained sequence in 5′→3′ order. Forward staples traverse the fixed arm first. Reverse staples traverse the moving arm first. Both lane records identify the two ports. Only a strand actually traversing these ports creates the O3′–P bond. There is no crossover or forced ligation. The full and surface renderers retain the fitted coordinates even when the two ports share an index.

**Check the applied part using the viewport clash and piercing toggle.** Apply requires a valid strand path, enough arm length and a supported placement. Contact warnings are advisory. Apply does not run a whole-part contact screen or a simulation. Check again after any sequence or pose edit. Use the pencil in the feature log to edit the angle or plane. Edits keep the original method, rebuild the corner from its recorded input and replay later features. Undo restores the previous result.

The recorded operation distinguishes open v1 features from v2 features with connected staples. Reopening or replaying v1 preserves the original open staples.

## Apply time

The slider reads the cuts locally. Precomputed placements reconstruct rotations directly. For other supported sequences the editor uses the same cuts and fits the torsions to the actual terminal and bridge bases. The recorded angles allow replay without using the optimizer. Full preview constructs both arms and validates the proposed command without changing the active part. Apply commits that command with an undo state and returns the posed and straight geometry to the editor. The response reports fit, transaction, geometry and encoding times in the HTTP `Server-Timing` header. Compression, transfer, parsing and scene updates follow. The sync listener waits briefly for the originating response before fetching the same revision. A failed request or timeout still allows recovery.

### Sequence-specific correction

The optimizer fits in blocks of up to eight columns. Each tail has six torsion variables per base, with a separate rotation for its base ring. The surrounding duplexes stay fixed. The local screen includes the other tails, both ports, sixteen additional duplex residues along each arm of each path, and the new staple bond. It uses the native 0.037 nm proximity threshold with one- and two-bond exclusions and the native ring intersection test. A bounded retry targets implicated tails. The last projection prioritizes attachment over contact and cylinder penalties. If a fit cannot close its chemical attachments, the command stops before mutation.

Only sequence-specific authoring uses the C++17 optimizer. On Linux, deploy a prebuilt `backend/core/_phase_miter_native.so` from `native/desktop/phase_miter.cpp`, or provide `c++` on the server path. Without a prebuilt library the first fit compiles the bundled source once per process in a temporary directory. Lookup, undo and replay need no compiler. A sequence edit after Apply retains the existing backbone. To refit for a different sequence, return to the source, change the assignment and apply again.

### Coverage check

The regression uses a different seeded 8×8 sequence per angle and offset. Each case tests complementary staples and unassigned staples separately. All 1,920 production fits closed their attachments. The screen of contacts involving the fitted tails found the following results.

| Inputs | Clear local screens | Clashes | Piercings |
| --- | ---: | ---: | ---: |
| Complementary staples | 957 / 960 | 0 | 5 |
| Unassigned staples | 960 / 960 | 0 | 0 |

The remaining piercings occurred at 145° and offset 2 (two), 145° and offset 13 (one), and 150° and offset 4 (two). In a 389-bp 8×8 part at bp 194, the native whole-part detector confirmed the two piercings at 145° offset 2 after save and replay. The 99.84% result measures these local screens. It does not estimate the success rate across arbitrary user parts or certify simulation stability.

Reproduce the first failure with `just validate-safe .venv/bin/python -m scripts.check_phase_miter_coverage`. Add `--full` for all 1,920 cases. The full command runs serially and reports a failure if fewer than 99% of its cases clear the screen. The precomputed grid separately passed a ring check of the added staple segments across 30 angles, 32 offsets and six assignments.

## Using the 8×8 table on other footprints

Let R be the minimum row, (r, c) an occupied cell, and K the chosen plane in bp. Use reference row `r − R`, reference column `(c + R) mod 8` and reference plane `256 + (K mod 32)`. Translate the reference tail by the differences in column, row and plane multiplied by 2.25, 2.25 and 0.334 nm respectively. Move the pivot to Y = 2.25 R nm. This preserves scaffold parity and phase. The mixed control uses the same translation for sequence indices.

The rotation preserves X. Across all 5,760 reference combinations the greatest absolute X excursion from a helix axis was 1.051369 nm for a duplex atom and 0.984443 nm for a tail atom. Thus adjacent columns retain at least 0.14726 nm of separation, above the native 0.037 nm threshold. Bonds and ring faces remain inside their column because each is a convex combination of points there. Removing a whole independent helix cannot introduce an interaction.

Depth behaves differently. The miter intersection moves by `2.25 × tan(turn / 2)` nm per row along each arm. Wrapping the row index would break endpoint registration. Apply requires an exact entry at every occupied depth and enough length for both cuts. A guide without a matching entry cannot be committed.

For depths 8–15 the reference is one of two columns chosen to match absolute checkerboard parity. Each entry in `backend/core/data/phase_miter_depth_v1.json` is keyed by angle, offset, depth and parity. It stores four cut and length values, the donor angle, plane, row and column, and the scaffold and staple torsion corrections. The donor is registered to the local terminal sugar. The corrections rotate downstream atoms about their own linkage axes. The engine checks the final O3′–P distance before committing. These are 79 precomputed entries, with no interpolation or live optimization.

## Reproduction

The recorded command stores the source cluster, plane, turn, direction, assignment, operation identifier, proof version and table SHA-256. Each half-helix carries its source lane and placement parameters. The feature reconstructs its coordinates on replay without a captured atomistic reference.

The production table at `backend/core/data/phase_miter_v1.bin` contains little-endian binary64 numbers. Retain v1 for old features when adding a table version. The six header values are magic 812631, version, word count, rise, row pitch and attachment cosine. Subsequent blocks are laid out in C order.

| Block | Shape | Meaning |
| --- | --- | --- |
| Native sites | 2 × 2 × 32 × 4 × 22 × 3 | parity, direction, phase, base, atom, xyz |
| Link bodies | 2 × 4 × 22 × 3 | direction, base, atom, xyz |
| Counts | 4 | atom counts in TACG order |
| Cuts | 960 × 8 × 2 × 4 | turn/offset, row, parity, then fixed setback, moving setback, scaffold length and staple length |
| Indices | 960 × 128 × 6 | reference torsion offset followed by corrections for AT, TA, CG, GC and mixed. Negative offsets omit the correction |
| Torsions | remaining words | six joint angles in radians per nucleotide |

The table key is `32 × (angle / 5 − 1) + offset`. Path order is `16 × row + 2 × column + role`, where scaffold is 0 and staple is 1. For the mixed control compute `x = (bp + 17 × row + 43 × column + 1237) × 0x7feb352d`. The TACG index is `((x XOR (x >> 15)) AND 3) XOR role`. Apply verifies the terminal O3′ target on every path before committing. Only the cut counts ship to the slider.

Run `just test-focused tests/test_phase_miter.py` to exercise the lookup, stale-input rejection, recorded Apply and independent replay.
