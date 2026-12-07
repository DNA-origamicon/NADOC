---
name: Join validation must preserve the accepted routed geometry baseline
description: Compare fully crossover-routed native designs; do not turn baseline contacts into new failures or unauthorized molecular changes
type: feedback
authority: canonical
status: active
---

# Compare fully routed designs, not bare extrusions

User correction, December 6, 2026: the requested Join comparison is between
**fully crossover-routed** designs with and without Join. A bare extrusion has
no equivalent junction geometry and cannot establish a routing regression.

The user states that established crossover geometry has already been validated
as adequate for the NAMD/oxDNA workflows. Where Join reproduces that geometry,
preserve its accepted status. Do not invent or repurpose a diagnostic cutoff
as a new simulation rejection criterion, call baseline contacts a new molecular
defect, or recommend changing approved placement merely to make a screen pass.
An existing diagnostic threshold is not, by itself, evidence authorizing such
a new acceptance decision.

- Match actual crossover connectivity and local chemical sequence, then remove
  only the recorded rigid cluster pose for an atom-for-atom comparison.
- Separate absent/differently routed junctions from changed geometry at the same
  junction. Fully routed global controls can still have different individual sites.
- Report unchanged ordinary-crossover contacts as baseline measurements, not
  Join failures or proof that accepted simulation preparation is inadequate.
- Investigate new Join-local geometry, changed bonds/rings, and incremental
  contacts separately. Do not use this correction to exempt genuinely new issues.
- Preserve production molecular placement. Demonstrated authorization and native
  construction-history requirements still apply.

The earlier HC2 reports improperly called ordinary paired-staple contacts a
general placement defect requiring a fix. That conclusion is withdrawn. The
0.08 nm diagnostic itself predates Join (June 21, 2026); the inappropriate step
was treating its raw result on the accepted native baseline as a new validity
requirement. No new simulation was run to establish that requirement.
