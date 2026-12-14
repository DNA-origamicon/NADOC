# Phase-Aware Miter azimuth pilot

This isolated pilot covers the 72 directions from 0° through 355° in 5° steps for unassigned 8 × 8 square and honeycomb bundles. The [production Corner tool](honeycomb_phase_miter.md) now supports these directions for eligible bundles.

## Registration

Let α be the direction about the original +Z helix axis and θ the turn. At α = 0° the bundle turns toward +Y. At α = 90° it turns toward −X. Use the orthonormal basis

```text
lateral = ( cos α, sin α, 0)
inward  = (−sin α, cos α, 0)
forward = (     0,     0, 1)
```

For an axis at **x**, its depth is **x** · inward minus the smallest such projection of an occupied site. This support convention keeps an outside helix at zero setback. Each projected depth d contributes a setback d tan(θ/2) and the usual effective lookup station (d + 1 nm) tan(θ/2) / 0.334 nm. Keep the original lattice parity and chemical traversal direction. The [upper bound](honeycomb_phase_miter.md#how-the-upper-bound-works) uses these projected depths in place of row depths.

The cyclic lookup offset becomes **pivot offset − α / twist**, with twist 33.75°/bp on square and 720°/21 bp on honeycomb. Use this fractional offset only to query the two port phases. Keep integer bp indices and rotate the actual duplex frames by −α. Transfer the donor in its original frame, then project its torsions against the registered duplex endpoints. Transform both arms and the solution back through the inverse basis. Inverse registration recovered unchanged duplex atoms to within 1.5 × 10⁻¹⁴ nm.

Grouping by projected depth and original parity gives 15–64 groups per 8 × 8 bundle. At 0° there are 16 groups. At most directions all 64 helices need distinct fits. A whole-bp phase shift alone can align the phase at multiples of 45° on square and 120° on honeycomb. Depth and stagger still matter. Across the entire footprint, exact grid keys were available at 0°, 90°, 180° and 270° on square and 0° and 120° on honeycomb with the occupied-axis convention.

## Integer trim audit

Run `python -m scripts.phase_miter_azimuth > directions.csv` from the repository root. The script checks angle, phase, residue counts and available lengths without generating molecular geometry. It uses 673 bp axes, square pivots 256–287, honeycomb pivots 315–335 and turns 5°–150° in 5° steps. A case counts only if all 64 sites meet the stated criterion.

| Criterion | Square | Honeycomb |
|---|---:|---:|
| Cases | 69,120 | 45,360 |
| Exact donor keys at every site | 3,840 | 1,260 |
| Nearest donor has legal integer trims | 69,060 | 45,258 |
| Up to 400 nearest donors | 69,108 | 45,360 |
| Also try asymmetric one-base shifts | 69,118 | 45,360 |
| Also filter the whole bank by arm length before ranking | 69,120 | 45,360 |

The last two cases are square at plane 256 bp, turn 150° and directions 45° and 225°. Feasibility filtering finds integer setbacks even there. A valid pair of integers does not establish chemical reachability. The audit uses a separate search to measure arithmetic coverage. Its counts do not predict contact-free molecular coverage.

## Molecular pilot

**A/B diagnostic — not an authored design or approved production geometry.**

All 72 directions were tested on both lattices for each of three turn and offset pairs. Both A and B use identical final trim positions, residue counts and duplex atoms. A transfers the selected donor rigidly. B corrects only bridge torsions. A pass requires both strand attachments within 10⁻⁷ nm and 10⁻⁷ degrees, lane containment within 1.125 nm, and zero native proximity clashes and ring piercings in the seam window.

| Turn | Offset | Square A → B passes | Honeycomb A → B passes |
|---|---:|---:|---:|
| 30° | 0 | 4 → 72 | 2 → 72 |
| 90° | 11 | 4 → 72 | 2 → 72 |
| 137.5° | 0 | 0 → 72 | 0 → 72 |

All 55,296 corrected bridges passed. Three honeycomb directions needed a broader search for one depth each at 137.5° (70°, 335°, 350°). Independent regeneration reproduced both sets of coordinates and per-site measurements exactly. The native checks include both ports and 16 flanking residues on each arm, across all 64 tracks. Distant parts of the arms, other sequences, additional pivot phases and mechanical relaxation remain untested.

Median warm registration, lookup and fit times were 6.14 ms on square and 5.50 ms on honeycomb. The 95th percentiles were 10.25 ms and 11.01 ms. These measurements exclude the independent contact screen, viewport rendering and document updates.

Local diagnostic evidence lives in `.development-artifacts/miter-direction-pilot-20261213/`. Open `report.html` to inspect each case. The `sweep/plan.json` record identifies immutable source inputs, the grant, pinned code, residue and atom identities, transformations, thresholds and replay commands. The experiment used isolated diagnostic windows. The subsequent production integration records directed corners using proof version 5.

## Production verification

The production solver chose the same donors and trim pairs in all 426 nonzero-direction pilot cases. After transforming the reconstructed atoms back into the comparison frame, the largest displacement from the pilot was 4.74 × 10⁻⁸ nm or less. A separate check at a 90° turn toward 35° covered all 32 square and 21 honeycomb pivot phases. All passed the corrected seam checks, with production coordinates within 2 × 10⁻⁹ nm of the diagnostic coordinates.

The integration tests use the native Create Bundle command. At a 90° turn toward 35° and pivot offset 11, the complete 8 × 8 atomistic models on both lattices had all 128 attachments and no detected clashes or piercings. The browser checks use a centered plane at bp 336, turn 90° toward 45°, then edit the same feature to bp 327 and turn 87.625° toward 125°. The production tests also reopen and independently replay the saved feature on sparse footprints. These checks sample the supported range. The upper bound and the contact toggle serve different purposes.
