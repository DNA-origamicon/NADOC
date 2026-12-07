# HC2 versus straight honeycomb extrusion — December 6, 2026

**Interpretation corrected after the user's follow-up:** the requested test is
fully crossover-routed designs with and without Join. The shared-atom test below
used bare pre-Join extrusions and does not answer that entire question. The user
identifies ordinary native crossover geometry as an already accepted NAMD/oxDNA
baseline. The earlier conclusion that its raw close-contact count establishes a
placement defect requiring correction is withdrawn. These counts remain
descriptive evidence, not a new simulation failure criterion. See
[the binding baseline correction](../../memory/feedback_join_validation_preserve_baseline.md).

The completed [fully routed comparison](hc2_routed_baseline_comparison.md)
matches all 284 staple crossovers and all 118 reported contact pairs without
Join. Use that comparison for the current conclusion.

The severe ordinary-crossover contacts reproduce in straight HC beams without
Join. In this saved design, the Join operation leaves every shared atom outside
its newly created linkers unchanged after accounting for the end cluster's rigid
movement. The earlier contact counts alone did not establish that Join distorted
ordinary crossover geometry; that causal interpretation is not supported.

![Measured contact map and atom overlay](figures/hc2_extrusion_comparison.png)

Source: `Join Tests/T-shape_HC2.nadoc`, SHA256
`2641c2fc2afff15f7273100b9ecfc57be2ae44d2b9ec07f42507a0f6d1015740`.
The source bytes were unchanged. All calculations use current production atoms;
no alternate placement, candidate molecular geometry or relaxation was applied.
[Numeric evidence and recorded control commands](raw/hc2-extrusion-comparison-2026-12-06.json).

## Where the contacts are

The current model has 118 nonbonded heavy-atom pairs below 0.08 nm, with the
native one-/two-bond exclusions. All are ordinary reciprocal staple-crossover
OP1–O5′ contacts, not Corner insert contacts. There are 64 in the side beam
(bp 6–133) and 54 in the end beam (bp 6–84). Panel A plots their actual spatial
locations over occupied helix-axis segments, using an orthographic camera
slightly off the Join plane to expose the layers. Each magenta dot is a contact
midpoint; overlapping projections can hide dots. They are not 118 Clash-toggle
markers: that toggle uses a different, backbone-based metric.

The minimum separation is **0.0596275579109147 nm**:

| Atom | Visible helix label | bp | Residue |
|---|---:|---:|---|
| O5′ | 22 | 49 | A |
| OP1 | 23 | 48 | T |

This reciprocal pair is recorded in the user's Fine Routing operations at
bp 49 and 48. The two ring-piercing hits previously identified at the Corner
connection H27 bp 79 → H10 bp 59 are a separate defect; this contact comparison
does not clear them.

## What Join actually changed

Replayed the source's recorded F1: Extrude 1, F2: Extrude 2 and F3: Join 1
commands from the native recipe root. Built production atoms at F2 and F3 and
matched ordinary atoms by helix, bp, direction, atom name and chemical residue.
Removed the recorded cluster rigid transforms numerically for comparison;
no stored geometry or authored state was changed.

| Measurement, immediately before versus after Join | Result |
|---|---:|
| Shared atoms with matching chemistry | 122,920 |
| Shared atoms outside the new linkers | 122,680 |
| Changed atoms outside those linkers, tolerance 1e-8 nm | 0 |
| Maximum displacement outside those linkers | 8.93e-15 nm |
| Changed linker atoms | 240 |
| Names of changed atoms | 48 each of O3′, P, O5′, OP1, OP2 |
| Maximum linker-atom displacement | 0.437384 nm |
| Severe heavy-atom contacts before / after Join | 0 / 0 |
| Crossover records before / after Join | 0 / 20 |

All 240 changes belong to the outgoing O3′ or incoming phosphate/O5′ group
of the 48 connections Join creates. This is the intended local construction
of those new connections. No shared ribose/base atoms or distant linker atoms
changed. The pre-Join extrusions contain no crossover records, so they cannot
serve as an unchanged, already-routed crossover control. Atoms introduced or
removed by the Join are not included in the shared-atom invariance count.

## Straight HC controls

Created each control through native, recorded authoring commands in isolated
documents. Both have the same 14-cell cross-section and original extrusion
length as their corresponding HC2 beam. Their construction is:

1. Extrude the exact recorded cell list, both strands, adjacent ligation enabled.
2. Run seamed Autoscaffold.
3. Run Full Autostaple with M13mp18.

| Control | Bare extrusion contacts | Routed/stapled contacts | Ring-piercing hits after routing |
|---|---:|---:|---:|
| Side cross-section, 140 bp input extrusion | 0 | 83 | 0 |
| End cross-section, 105 bp input extrusion | 0 | 59 | 0 |

The ordinary routing operations may adjust free ends, as in HC2. These controls
have different global scaffold paths and sequence assignments, so 83 + 59 is
not an expected total for the joined model. At 101 matching current-contact
sites with crossovers present in the straight controls, atom positions can
differ by up to 0.06549 nm because the junction chemistry differs. Matching just
the two contacting residues is insufficient: placement also depends on the
other endpoint nucleotides' C3′/C5′ anchors.

## Exact local control

To remove that confound, constructed a third straight 14-helix, 105 bp extrusion:

1. Native Extrude at the end beam's original cells.
2. Native Crossover placement using the user's recorded H23 ↔ H22 bp 49
   half-sites and nick positions.
3. Native Crossover placement using the recorded reciprocal bp 48 operation.
4. Two native Strand Sequence edits copy the actual HC2 site chemistry along
   the participating staples; sites absent from HC2 remain unspecified N.

No Join, Move, Autoscaffold, alternative placement or molecular adjustment is
used in this control. The four junction nucleotides have identical chemistry.
The visible helix labels in this isolated control are 8/9, corresponding to
HC2's 22/23; panel C uses HC2's labels for the comparison.

| Measurement | Current HC2 | Straight matched control |
|---|---:|---:|
| O5′–OP1 separation | 0.0596275579109147 nm | 0.0596275579109151 nm |
| Atoms in the four junction nucleotides | 79 | 79 |
| Maximum corresponding atom displacement after removing rigid pose | — | 7.35e-15 nm |

Panel C overlays their covalent neighborhoods in the same unposed frame:
blue outlines/lines are the straight control, orange centers/dashes are HC2.
Their atom positions coincide to numerical precision. The magenta segment
marks the nonbonded contact, not a covalent bond. The plot shows the local
three-bond neighborhood; the numeric comparison covers all 79 atoms.

## Placement mechanism and limits

`backend/core/atomistic_minimisers.py::_interpolate_backbone_bridge` leaves
C3′ and C5′ anchored, interpolates O3′/P/O5′ along their chord, and translates
OP1/OP2 with P. The two reciprocal staple bridges are not jointly cleared
against each other. The separate `_scaffold_holliday_bridge_bows` treatment
selects scaffold strands, and its predicted contact set does not include O5′.
That explains why a normal, permitted reciprocal staple crossover can produce
the same measured contact in both straight and joined HC beams. This does not
establish a simulation defect or justify changing accepted native placement.

This investigation does not claim all 118 sites were independently reconstructed
with exactly matching local sequence. The exact atom-for-atom control covers the
worst site; the two full straight controls demonstrate the broader failure mode,
and the historical comparison independently tests the actual Join operation.
The separate Corner sequence/preservation issue remains open.

## Verification and reproduction

All three controls passed `scripts.agent_structure_guard.publish` with verified
independent native construction replay. Their temporary saved files were
reopened and used for the measurements. Exact commands, sequences, publication
receipts, code hashes and coordinates are retained in the numeric evidence.
Temporary controls, isolated caches and scratch workspace were removed.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
bash scripts/validation_guard.sh .venv/bin/python -m scripts.compare_hc_join_extrusion \
  '.nadoc-workspace/Join Tests/T-shape_HC2.nadoc' \
  --output .development-artifacts/hc2-extrusion-comparison-new.json

.venv/bin/python -m scripts.render_hc_extrusion_comparison \
  docs/performance/raw/hc2-extrusion-comparison-2026-12-06.json \
  --output docs/performance/figures/hc2_extrusion_comparison.png
```

Scoped Ruff checks passed for both scripts. The figure was rendered and visually
inspected. Production code and the user's design were not modified.
