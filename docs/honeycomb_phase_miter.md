# Honeycomb Phase-Aware Miter

Open **Tools → Corner**, choose **Phase-Aware Miter** and select the straight bundle. NADOC reads the lattice from the part. For honeycomb, the position arrows move seven bp at a time. Type an integer to select any of the 21 pivot phases. The angle slider and numeric field use 5° steps from 5° to 150°. Direction is fixed at 0°.

The construction guide updates while the Full preview is being prepared. **Apply** becomes available once the current preview is ready. It commits that preview, connects the scaffold and staple across every trimmed track, and records one Corner entry in the feature log. Changing the inputs invalidates the previous preview. Use the viewport clash and piercing toggle to inspect the result, especially after routing or assigning bases.

## Feature log

- **Edit** opens the original input bundle. Change the plane or angle to preview the updated corner, including later operations. Apply replaces the same entry and retains the identities of the moving arm and its helices. Cancel leaves the part unchanged.
- **Revert** restores the part immediately before Corner and removes that entry and everything after it.
- **Delete** removes Corner and replays independent later entries. If a later action requires the removed geometry, the editor asks how to handle the dependent entries before making changes.
- **Undo** restores the previous state after any of these changes.

## Supported inputs

Use a single untransformed native cluster with one uninterrupted scaffold and staple per helix, before routing. The footprint can span up to eight honeycomb rows. Missing cells retain their original spacing. The outer reference plane follows the even site in the first row even if that site is vacant. Larger angles require longer arms. If a trim would remove an attachment point or overlap a loop or skip at a port, shift the plane or reduce the angle.

The calibrated choices are unassigned bases, TT, AT, TA, CG, GC and the specific mixed complementary test template. The first letter denotes scaffold and the second staple. Arbitrary mixed inputs do not select the calibrated mixed template. For other sequences use **Routed Corner** where available, or apply the miter before assigning sequences and check contacts afterward. Later sequence assignments retain the recorded linkage placement.

## Replay and regression checks

The connected Corner command uses proof version 3. Its table digest selects the lattice and is checked against the original part during replay. Honeycomb half-helices use lane version 3, reference bp 315–335, and translations that preserve both parity and the 21-bp repeat. Square lanes keep their existing versions, data and 32-bp repeat.

The reviewed production bank is `backend/core/data/phase_miter_hc_v1.bin`. It begins with the eight bytes `NADHC001`. Its little-endian sections are

| Section | Type | Shape |
|---|---|---|
| Fixed and moving setbacks, scaffold and staple counts | uint16 | 630 × 8 × 2 × 4 |
| Native phase frames | float64 | 2 × 2 × 21 × 4 × 22 × 3 |
| Start index in the rotation array | int32 | 630 × 128 × 6 |
| Absolute joint rotations in radians | float64 | Six per bridge residue |

The lookup index is `21 * (angle / 5 - 1) + pivot % 21`. Each row has two staggered depths. For uniform sequences each matching depth and role shares one placement across columns. The mixed template retains independent rotations per path. Both lattices use the same native rigid residue bodies. Only trim counts are embedded in the browser bundle. Long setbacks require both bytes.

The production evaluator was compared with 3,780 reviewed inputs across all 30 angles, 21 offsets and six templates. The maximum coordinate difference was below 7 × 10⁻¹² nm. The focused integration test in `tests/test_honeycomb_phase_miter.py` independently reopens and replays the 8 × 8, 673-bp, 150° case at offset 11, checks every connected bond and screens the 970,960-atom model. This coverage does not establish performance on arbitrary sequences or mechanical stability after relaxation.
