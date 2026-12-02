# Mobile gold: numerical mechanics and small-system equilibrium

Scope: tasks 1 and 2 of the November 22 review. This qualifies the implemented
permanent direct-thiol/C3 restraint and bare spherical-core mechanics for the
specified toy systems. It does not calibrate linker chemistry, establish an
origami equilibration protocol, or qualify kinetics, coatings, PEG, or quantum dots.
The representative nanoparticle–origami paper will be selected separately by the user.

## Current verdict

- **Task 1: pass.** Current installed CUDA engine passes finite-difference
  force/torque, reciprocity, periodic-image, collision, NVE and restart checks.
- **Task 2: pass within the predeclared bounds after one bounded follow-up.**
  All distribution, kinetic-temperature, stationarity and timestep comparisons
  pass using 128 independent pair histories per timestep. The original six-run
  campaign was inconclusive on one angular stationarity check (0.07117 against
  a 0.060 margin). One additional independent seed at both timesteps reduced
  that bound to 0.04986. Physical parameters and acceptance limits were unchanged;
  the original result is retained alongside the final assessment.

## Authored fixtures and engine identity

Fixtures use public native `nanoparticle-create`, `nanoparticle-patch`,
`nanoparticle-conjugate` and, for the contact case, `nucleotide-transform`
operations, starting from an empty part. All source parts were published through
`scripts.agent_structure_guard.publish`, reopened from disk and independently
replayed. No private diagnostic/import features or atomistic overrides are used.
The ensemble source has 96 recorded commands for 32 separate core/graft pairs.

Topology and configuration are derived through the normal exporter, including
`oxdna_native_seed=True` and `append_mobile_gold` with default parameters.
Runtime receipts preserve the source part hash, exact input hashes, initial
configuration lineage, seeds, timesteps and integration settings. Periodic
wrapping changes only a coordinate representative. Collision velocities and
force-kick velocity resets are explicitly recorded simulation initialization;
they are not inserted into part histories. Core overlap for the contact test
arises from a native collision trajectory, not an overlapping authored seed.

Hardware: local RTX 2080 SUPER. The selected mobile-gold executable resolves to
the mobile-strep build, upstream commit `8028cf33b3cba12992b771156085fa54879f50cd`.
Its gold kernel/header sources match the repository. Executable, loaded shared
library and installed source hashes are recorded in the campaign evidence.
No production engine source, molecular construction, force constant or thermostat
setting was modified by this work.
Final integrity checks verified all 28 native-run input/parent/source receipts
and confirmed the engine/library/source identity was unchanged during the campaign.

## Task 1 measurements

| Check | Observed result |
|---|---:|
| Maximum force component error against scalar-energy finite differences | 5.56 × 10⁻⁵ engine units |
| Maximum torque component error | 8.51 × 10⁻⁵ engine units |
| Maximum net-force reciprocity error | 1.71 × 10⁻⁶ engine units |
| Maximum net total-torque error, including orbital contribution | 7.46 × 10⁻⁵ engine units |
| Maximum change on halving the oracle difference step | 8.53 × 10⁻⁹ |
| NVE full-energy span / mean, dt=0.001 | 2.99 × 10⁻⁵ |
| NVE full-energy span / mean, dt=0.002 | 1.15 × 10⁻⁴ |
| Split/continuous restart maximum component difference | 2.76 × 10⁻⁶ |

Twelve force-kick cases cover identity/arbitrary orientation, float/mixed
precision, edge/non-edge lists, periodic wrapping, independent nucleotide
rotation, DNA/core clearance contact and core/core collision contact. Force and
torque component tolerances are `atol=5e-4, rtol=1e-4`; reciprocity uses `atol=5e-4`.
The scalar potential is independently differentiated with translation and
rotation about each body's centre of mass. Difference steps of 1e-5 and 5e-6
agree. The finite-precision exporter/native configuration boundary limits the
absolute comparison before the scalar oracle's numerical differentiation does.

Both NVE checks use 10,000 steps and include gold exclusion, graft energy and
mass/inertia-weighted kinetic energy. The predeclared relative span limit is
1e-3. Stock host energy, which omits the custom gold interaction, is not used.
The energy span decreases approximately fourfold on halving dt. The 200-step
restart comparison uses the existing `atol=3e-6, rtol=3e-5` tolerance.

## Task 2 protocol and reference

Each system consists of a 10 nm gold sphere with one grafted T nucleotide.
This deliberately isolates the added gold/graft degrees of freedom; it is not
a test of a finite DNA corona or origami. Each native run contains 32 pairs on
a 30 nm grid, with independently initialized core orientations and alternating
5′/3′ attachments. All pairs share the same production physical parameters.
Saved frames are checked for foreign DNA/core contact, nearby DNA pairs,
core/core overlap, physical-core penetration and invalid orientation frames.

- 300 K; Langevin DNA diffusion 2.5; production gold mass, inertia and drag.
- Linker rest length 0.7 nm, stiffness 10 engine units; clearance 0.4 nm,
  exclusion stiffness 100 engine units.
- dt=0.002 for 300,000 steps and dt=0.001 for 600,000 steps: equal duration
  of 600 engine time units, with first-half burn-in and samples every 0.4 units.
- Original seeds: 1701, 2903, 4109. Follow-up seed: 5303, added only after the
  original complete assessment found the single inconclusive stationarity check.

The independent configurational reference integrates

`p(r,c,v) ∝ r² exp[-(k(r-l0)²/2 + K max(R+clearance-d,0)²/2)/kBT]`,

where `c` is the graft-vector/outward-normal cosine, `v` is the cosine between
the nucleotide's backbone-offset vector and its core-to-backbone vector,
`w²=|site|²+r²+2|site|rc`, and `d²=w²+|backbone_offset|²-2w|backbone_offset|v`.
The model's asymmetric backbone offset is (-0.34, 0.3408, 0) in its body frame.
The radial Jacobian and orientational/steric measures are retained; the linker
distribution is not incorrectly treated as a Gaussian centred at its rest length.
Gauss–Legendre orders 160 and 240 must agree within 1e-5 on moments and 0.003
on the CDF. A separate no-exclusion analytic integration checks the radial
Jacobian and uniform angular limits.

The reference predicts mean graft distance 0.72926 nm, mean `c` ≈0.61197 and
mean `v` ≈−0.35590. The linker mean differs from its 0.7 nm rest length because
of configurational measure and surface exclusion.

Uncertainty uses one full production time-series mean per independent pair,
not individual frames. This retains temporal correlation within each statistical
unit. Student-t intervals are computed across these independent pair histories.
Paired half-window differences test stationarity; paired same-seed/same-pair
differences test timestep equivalence. Marginal CDF comparisons use simultaneous
Bonferroni 95% bands across 31 points for each marginal separately.

Acceptance requires absolute discrepancy **plus** its uncertainty to fit within
the margin; a wide interval overlapping the target cannot establish equivalence.
Margins: 0.02 engine length units for mean `r` (0.0170 nm), 0.06 for mean `c`
and `v`, 0.04 for `r²`, 0.06 for `c²` and `v²`, 0.15 for kinetic temperature
ratios, and 0.08 for each marginal CDF. Stationarity and timestep comparisons use
the same corresponding mean/moment margins. These are practical numerical
qualification bounds, not experimental accuracy claims. The adaptive follow-up
is disclosed; nominal confidence intervals are not a sequential-testing certificate.

## Final equilibrium measurements

Uncertainties below are 95% confidence half-widths across 128 independent pair
histories per timestep. They measure numerical sampling uncertainty, not model
error relative to chemistry or experiment.

| Observable | Boltzmann target | dt=0.002 | dt=0.001 |
|---|---:|---:|---:|
| Mean graft–backbone distance, nm | 0.72926 | 0.72910 ± 0.00107 | 0.72877 ± 0.00102 |
| Mean graft-normal cosine `c` | 0.61197 | 0.61131 ± 0.00520 | 0.61369 ± 0.00602 |
| Mean backbone-orientation cosine `v` | −0.35590 | −0.36020 ± 0.01555 | −0.35204 ± 0.01745 |
| DNA translational temperature / target | 1 | 0.9962 ± 0.0346 | 0.9842 ± 0.0323 |
| DNA rotational temperature / target | 1 | 0.9450 ± 0.0397 | 1.0037 ± 0.0562 |
| Gold translational temperature / target | 1 | 0.9999 ± 0.0451 | 0.9772 ± 0.0512 |
| Gold rotational temperature / target | 1 | 0.9986 ± 0.0262 | 1.0242 ± 0.0286 |

The largest marginal-CDF discrepancy plus simultaneous confidence bound is
0.03182, below the 0.08 margin. All first/second moments, half-window differences
and timestep differences pass their corresponding equivalence bounds. No physical
core penetration was observed in the equilibrium samples; all saved frames remain
well outside foreign-pair interaction ranges and have valid orientation frames.

The coarse-timestep DNA rotational-temperature estimate is approximately 5.5%
low and its nominal interval does not contain 1; it still passes the deliberately
modest 15% equivalence criterion. This report does not claim an exact thermostat
or resolve that small discrepancy into finite-sampling versus integration error.
The structural distributions and half-timestep comparison pass without changing
the thermostat or fitting its parameters.

![Boltzmann distributions and kinetic temperatures](oxdna_mobile_gold_equilibrium_2026-11-22.svg)

Machine-readable measurements, including the original inconclusive campaign,
are in [the JSON record](oxdna_mobile_gold_2026-11-22.json).

## Reproduction and retained evidence

Native campaigns require explicit scientific authorization and a CUDA gold
engine. These standalone commands refuse existing output directories:

```bash
.venv/bin/python -m experiments.mobile_gold.qualification_mechanics --output .development-artifacts/gold-mechanics-new
.venv/bin/python -m experiments.mobile_gold.qualification_equilibrium --output .development-artifacts/gold-equilibrium-new
just test-focused tests/test_mobile_gold_qualification.py
```

The equilibrium command reproduces the complete four-seed protocol, including
the bounded follow-up. It exits nonzero if any required gate is not satisfied.
Software-only tests exercise the analytic radial limit, steric reference,
quadrature convergence, uncertainty-aware acceptance, coated-model refusal and
truncated-frame refusal. Five focused tests passed; Ruff checks passed.

Campaign evidence is under `.development-artifacts/gold-qualification-20261122/`:
guarded source parts and replay receipts, run inputs/receipts, `engine.json`,
`protocol.json`, `followup_protocol.json`, mechanics results, original six-run
results and per-pair statistics, and the final equilibrium assessment.

Cleanup verified after native processes completed: removed 219,087,052 bytes
(208.94 MiB) of bulk ensemble/pilot trajectories and disposable render/progress
files after checking for open handles. Approximately 4.33 MiB of source/input,
replay, compact statistics and mechanics evidence remains, plus the cleanup
manifest. `cleanup.json` records every removed path, size and hash. Bulk trajectory
analysis requires regeneration; confidence intervals and marginal CDFs can still
be audited from `equilibrium_pair_statistics.json`. No user workspace designs,
managed jobs, historical campaigns or installed engine files were removed.

Linker physical calibration remains outstanding (`parameters_qualified=False`).
These checks do not establish absolute diffusion, complete global-core rotational
decorrelation, reactive chemistry, dense-corona sampling, or representative origami
health. The failed origami retention result from September is not cleared here.
