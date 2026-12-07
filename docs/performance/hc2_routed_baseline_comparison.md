# HC2: fully routed native baseline comparison — December 6, 2026

**The earlier diagnosis is corrected.** All 284 ordinary staple crossovers in
the saved HC2 model reproduce with the same local atomic geometry in fully
routed HC beams that have never been joined. All 118 previously reported close
atom pairs reproduce at the same positions and separations. They are baseline
measurements, not Join regressions or evidence authorizing a change to accepted
molecular placement.

The user identifies the existing native crossover geometry as already validated
for the NAMD/oxDNA workflows. The earlier inference that a raw count below a
diagnostic cutoff requires a molecular fix was unjustified and is withdrawn.
No production placement was changed and no new simulation was run.

Input: `Join Tests/T-shape_HC2.nadoc`, SHA256
`2641c2fc2afff15f7273100b9ecfc57be2ae44d2b9ec07f42507a0f6d1015740`.
[Numeric results, complete control commands and replay proof](raw/hc2-routed-baseline-2026-12-06.json).

## Fully routed comparison

Constructed two unjoined beams using HC2's exact original cell selections and
140/105 bp extrusion lengths, through the normal native command handlers:

1. Extrude both beams into separate clusters.
2. Seamed Autoscaffold, giving one scaffold per disconnected beam.
3. Assign M13mp18 to each scaffold, then run Full Autostaple.
4. Match HC2's ordinary staple sites: add eight missing user-recorded Crossover
   operations and 26 other missing current staple sites. For those 26, use the
   existing cadnano sprite rule and native site's arc direction, with native
   validation. No inferred geometry, forced ligations, or overridden checks.
5. Match local chemical identity through recorded Strand Sequence edits,
   using the saved HC2 base at each corresponding site. Sites absent from HC2
   remain N. This removes different scaffold routes/sequences as a confound.

The resulting control has 412 ordinary crossovers and two scaffolds. The saved
joined HC2 has 323 ordinary crossovers plus 28 Corner connections. These global
graphs differ intentionally at the Join, ends and scaffold route; counts alone
are not the comparison. Match directed junctions by both helix/bp/direction
endpoints and insertion count, require the same residue identities, and compare
their atoms after removing only the recorded rigid cluster pose.

| Matched measurement | Result |
|---|---:|
| Ordinary staple connections compared | **284 / 284** |
| Additional matching scaffold connections | 2 |
| Total shared connections | 286 |
| Distinct endpoint atoms compared | 11,708 |
| Maximum atom displacement | 1.63e-14 nm |
| Endpoint atoms differing by more than 1e-8 nm | **0** |
| Previously reported HC2 contact pairs compared | **118 / 118** |
| Maximum displacement of either contacting atom | 1.42e-14 nm |
| Contacting atoms differing by more than 1e-8 nm | **0 / 236** |

The differences are numerical roundoff from rigid coordinate transforms. The
worst pair remains H22 bp 49 O5′–H23 bp 48 OP1 at approximately 0.05963 nm in
both states. The control's different overall routing gives 157 raw contact
pairs versus 118 in HC2; every one of HC2's 118 has its identical baseline
counterpart. The 37 differently routed scaffold crossovers and new Corner
connections are not included in the equivalence claim.

An intermediate control matched only the user-recorded missing sites and still
lacked 26 other current staple crossovers. It matched 105 contact pairs; the
other 13 were absent-junction comparisons, not atom movement at equivalent
junctions. Completing the native site selection resolves all 13 differences.

## Threshold history and the invalid inference

Git history places the ordinary straight linker interpolation in commit
`910133d5d9` (May 10, 2026). The 0.08 nm contact diagnostic was introduced in
`68be4d4017` (June 21, 2026) for oxDNA-to-atomistic display reconstruction.
The End-to-side Join implementation arrived later (`dd9895acd`, December 5).
The number was not invented in this investigation, but its age does not justify
reinterpreting it as a new absolute-zero acceptance requirement on the user's
approved native geometry before relaxation.

The corrected criterion is whether Join changes an established junction or
introduces new geometry outside the accepted baseline. The measured ordinary
staple junctions do neither. Do not alter their phosphate positions to make this
count zero, or use these unchanged baseline pairs as a new simulation rejection.
The whole-model guards that currently reject any such pair remain overbroad;
their baseline treatment is a validation-policy issue, not evidence requiring
new molecular placement. This investigation changed documentation and diagnostic
comparison code only; those production guards were not changed here.

The two previously measured Corner ring-piercing hits are separate and are not
cleared by this ordinary-crossover comparison. The fully routed unjoined control
has zero ring-piercing hits. Continue examining new Corner geometry and sequence
handling independently of the unchanged ordinary crossover baseline.

## Literal route-first, then Join attempt

Also tested the literal command order requested: Extrude both beams → seamed
Autoscaffold → sequence both scaffolds → Full Autostaple → Join using HC2's
120°, depth 1, bp 69, side-face and arrangement settings.

The pre-Join state has 378 crossover records, two scaffold strands and 138 raw
baseline contact pairs. Join rejects in construction after 1.17 seconds:
`canonical-angle-candidates-exhausted`, zero candidates for the H2/H19 corner,
87 connector-contour and 127 endpoint-atom-layout exclusions. The native report
says `geometry_evaluated=false` and `proves_geometric_impossibility=false`.
The atom-contact screen did not cause this rejection. No gate was bypassed and
no rejected Join model was published. This is a separate limitation of joining
already-routed input, not a completed before/after application test. The exact
equivalence results above compare the fully routed unjoined control with the
user's actual fully routed joined HC2.

## Reproducibility and limits

The final unjoined control has 107 native recorded commands and passed
`scripts.agent_structure_guard.publish` with independent replay status
`verified`. The saved control was reopened before the geometry measurement.
Its commands include the exact sequences and selections. The source file stayed
unchanged; all temporary control parts, workspace state and caches were removed.
Code hashes, publication proof and the failed literal Join attempt are retained
in the receipt. No molecular candidate, phase change, relaxation, or production
behavior change is part of this comparison.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
bash scripts/validation_guard.sh .venv/bin/python -m scripts.compare_hc_routed_join \
  '.nadoc-workspace/Join Tests/T-shape_HC2.nadoc' \
  --match-current-routing \
  --output .development-artifacts/hc2-routed-baseline-new.json
```

Omit `--match-current-routing` to reproduce the separate literal route-first
Join attempt. Use a fresh output path. The native runs and scoped Ruff check
cover this diagnostic change; no new physical simulation validation is claimed.
