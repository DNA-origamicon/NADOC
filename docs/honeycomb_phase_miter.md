# Honeycomb Phase-Aware Miter

Open **Tools → Corner**, choose **Phase-Aware Miter** and select the straight bundle. NADOC reads the lattice from the part. For honeycomb, the position arrows move seven bp at a time. Type an integer to select any of the 21 pivot phases.

Unassigned or all-T square and honeycomb bundles spanning up to eight rows support continuous turns starting at 5°. The slider moves in 0.01° steps. Use the number field for finer angles. The red portion is unavailable. Moving the plane toward the middle of the bundle usually increases the upper bound. Other supported assignments and deeper square bundles retain the calibrated 5° steps through 150° at direction 0°.

Use **Direction** to rotate the turn around the bundle axis. The slider covers 0° through 359.99° in 0.01° steps. The number field preserves finer fractional directions. Typing −0.25° selects 359.75° and 360° wraps to 0°. A direction of 0° turns toward +Y, 90° toward −X, 180° toward −Y and 270° toward +X. The **Angle** limit updates immediately. If the new direction makes the previous turn too large, NADOC lowers it to the new upper bound and prepares a new Full preview. A typed angle above the limit disables Apply until corrected.

The guide displays opaque mitered cylinders until the Full preview is ready. Blue marks the fixed arm, orange the moving arm and green the transition. The guide estimates the transition where exact cuts are pending. Full uses the fitted ports. Cancel and Apply restore the previous representation, with Detail Surface returning to Full. See the [annotated example](figures/phase-aware-miter/README.md). **Apply** becomes available once the current preview is ready. It commits that preview, connects the scaffold and staple across every trimmed track, and records one Corner entry in the feature log. Changing the inputs invalidates the previous preview. Use the viewport clash and piercing toggle to inspect the result, especially after routing or assigning bases.

## How the upper bound works

For each occupied site let `a` be the plane index and `b = length_bp − 1 − a`. Let `r` be the row relative to the outermost occupied row and `p` the parity of the original row plus column. At direction 0° the centerline depth `d` in nm is `2.25r` on square and `3.375r + 1.125p` on honeycomb. Missing sites contribute no constraint. A gap between rows still counts toward depth.

For a nonzero direction α, project the occupied axes into the bend frame. A site at (x, y) has projection `q = −x sin α + y cos α` and depth `d = q − min(q)`. Compute the minimum across the actual footprint, including honeycomb staggering. The projected diagonal can exceed the width of eight rows without affecting eligibility. The original row count determines which fits are supported.

At turn angle θ the miter intersects each axis at a setback of `d tan(θ/2)`. The shorter arm provides `0.334 min(a,b)` nm. The lookup also needs room for the bridge. Its rounded reference station is `round((d + 1) tan(θ/2) / 0.334)`. The most favorable combination of recorded setbacks, adjacent phase images and one-base retries gives the following bound on that station.

| Site | Largest possible station K |
|---|---|
| Honeycomb | C = max(min(a + 4, b + 5), min(a + 5, b + 4)) |
| Square, even | max(C, min(a + 2, b + 6)) |
| Square, odd | max(C, min(a + 6, b + 2)) |

Take the smallest of both angles below over all sites, convert to degrees and round down to a hundredth for the slider.

```text
axis limit    = 2 atan2(0.334 min(a,b), d)
lookup limit  = 2 atan2(0.334 (K + 0.5), d + 1)
```

For a complete 8 × 8 bundle 673 bp long at plane 336, the resulting bounds vary with direction.

| Direction | Square | Honeycomb |
|---|---:|---:|
| 0° | 163.24° | 154.48° |
| 25° | 158.17° | 151.98° |
| 32.5° | 157.37° | 152.09° |
| 45° | 156.86° | 152.95° |
| 90° | 163.24° | 165.32° |

The square diagonal is widest at 45°. The honeycomb footprint reaches its greatest sampled depth at 25° because of its different row and column spacing.

These are necessary bounds for this construction. A given phase can still lack a chemically closed bridge below the bound. If that happens, shift the plane or lower the angle. A closed bridge with a local contact remains available with a warning. The local screen does not cover every pair of atoms in the design.

### High-angle checks

The 8 × 8 unassigned test used extended periodic arms to isolate bridge feasibility from arm length. Each cell gives the number of pivot phases with **no local warning / a contact warning / no closed fit found**. All closed fits passed independent endpoint reconstruction. Square has 32 phases and honeycomb has 21.

| Turn | Square | Honeycomb |
|---|---|---|
| 150.1°, 151°, 152.5°, 155° (each) | 32 / 0 / 0 | 21 / 0 / 0 |
| 157.5°, 160° (each) | 32 / 0 / 0 | 20 / 1 / 0 |
| 165° | 28 / 4 / 0 | 6 / 13 / 2 |
| 170° | 5 / 18 / 9 | 8 / 13 / 0 |
| 175° | 0 / 0 / 32 | 0 / 0 / 21 |

For example, two honeycomb phases failed at 165° and closed at 170°. Using the first failed fit as a slider ceiling would hide those options. The search is finite, so its failure at 175° does not establish a physical limit.

## Feature log

- **Edit** opens the original input bundle. Change the plane or angle to preview the updated corner, including later operations. Apply replaces the same entry and retains the identities of the moving arm and its helices. Cancel leaves the part unchanged.
- **Revert** restores the part immediately before Corner and removes that entry and everything after it.
- **Delete** removes Corner and replays independent later entries. If a later action requires the removed geometry, the editor asks how to handle the dependent entries before making changes.
- **Undo** restores the previous state after any of these changes.

## Supported inputs

Use a single untransformed native cluster with one uninterrupted scaffold and staple per helix, before routing. The footprint can span up to eight honeycomb rows. Missing cells retain their original spacing. At direction 0° the outer reference plane follows the even site in the first row even if that site is vacant. Larger angles require longer arms. If a trim would remove an attachment point or overlap a loop or skip at a port, shift the plane or reduce the angle.

The calibrated choices are unassigned bases, TT, AT, TA, CG, GC and the specific mixed complementary test template. The first letter denotes scaffold and the second staple. Arbitrary mixed inputs do not select the calibrated mixed template. For other sequences use **Routed Corner** where available, or apply the miter before assigning sequences and check contacts afterward. Later sequence assignments retain the recorded linkage placement.

## Replay and regression checks

The calibrated connected Corner command uses proof version 3. Its table digest selects the lattice and is checked against the original part during replay. Honeycomb half-helices use lane version 3, reference bp 315–335, and translations that preserve both parity and the 21-bp repeat. Square lanes keep their existing versions, data and 32-bp repeat.

Between grid points and above 150°, proof version 4 records the donor, both setbacks and joint rotations for each occupied row and parity. The solver ranks phase-compatible donors and adjusts the bridge torsions at the requested angle. The duplex arms retain their rigid transforms. Preparing a new fit requires `backend/core/_phase_miter_continuous.so` or a C++17 compiler on the backend. Reopening and replaying a saved fit uses the recorded values without compiling or rerunning the search. See `tests/test_continuous_phase_miter.py` for the bound, replay and attachment checks.

For nonzero directions, proof version 5 records each original helix ID, projected depth, direction, donor, setbacks and torsion adjustments. The original bp indices and strand parities are preserved. A phase shift of `−α / twist` registers the cyclic lookup with the bend frame. The editor reconstructs the bridges in this frame, transforms them back and applies the moving arm pose once. Editing the direction to 0° uses the corresponding calibrated or continuous path. See the [azimuth pilot](phase_miter_azimuth_pilot.md) for coverage and limitations.

The reviewed production bank is `backend/core/data/phase_miter_hc_v1.bin`. It begins with the eight bytes `NADHC001`. Its little-endian sections are

| Section | Type | Shape |
|---|---|---|
| Fixed and moving setbacks, scaffold and staple counts | uint16 | 630 × 8 × 2 × 4 |
| Native phase frames | float64 | 2 × 2 × 21 × 4 × 22 × 3 |
| Start index in the rotation array | int32 | 630 × 128 × 6 |
| Absolute joint rotations in radians | float64 | Six per bridge residue |

The lookup index is `21 * (angle / 5 - 1) + pivot % 21`. Each row has two staggered depths. For uniform sequences each matching depth and role shares one placement across columns. The mixed template retains independent rotations per path. Both lattices use the same native rigid residue bodies. Only trim counts are embedded in the browser bundle. Long setbacks require both bytes.

The production evaluator was compared with 3,780 reviewed inputs across all 30 angles, 21 offsets and six templates. The maximum coordinate difference was below 7 × 10⁻¹² nm. The focused integration test in `tests/test_honeycomb_phase_miter.py` independently reopens and replays the 8 × 8, 673-bp, 150° case at offset 11, checks every connected bond and screens the 970,960-atom model. This coverage does not establish performance on arbitrary sequences or mechanical stability after relaxation.
