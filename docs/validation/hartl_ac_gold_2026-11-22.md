# Hartl AC gold origami validation

Hartl et al.'s AC block with A15/C6–T19 and A9/C6–T8 connections is the selected
first experimental benchmark for mobile gold in oxDNA. The user selected these
two conditions on 22 November 2026. The intended validation is agreement of mean
gold-center distances within a few nanometers and recovery of the linker-length
effect, with explicit particle-size and graft uncertainty. It does not require
atomically resolved attachment sites or exact kinetic agreement.

**Status: C6 implementation, T8/T19 export tests and bounded native numerical
qualification pass. Chemical parameters remain provisional. AC block simulations have not started: the executable scaffold routing and attachment
assignments have not yet been verified. No experimental agreement is claimed.**

## Why this system

[Hartl et al., Nano Letters 18, 2609–2615 (2018)](https://doi.org/10.1021/acs.nanolett.8b00412)
measure nanoparticle separations in solution using SAXS and supply multiple
connector conditions on the same three-layer block. AC offers a substantial
length-dependent shift without the additional lateral neighbor geometry of AB.
Particle size dispersion is measured rather than assumed monodisperse.

The alternatives reviewed were Zhang et al.'s 84-bp gold dimers
([14 individual maps](https://www.ebi.ac.uk/emdb/EMD-2948), negative stain and PEG
coating), Ding et al.'s DNA/gold ptychography
([raw diffraction data](https://zenodo.org/records/6819332), air-dried specimens),
and Thacker et al.'s 40-nm gold/origami dimers
([paper](https://doi.org/10.1038/ncomms4448), microscopy and optical readout).
They do not provide a simpler public solution-state benchmark for the selected
observables. Single-object imaging can condition on size and conformation but
does not determine every chemical graft site.

## Published inputs and observables

The [downloadable supplement](https://ndownloader.figshare.com/files/10664101)
is the numerical source, particularly Tables S1 and S2 on page S8. Its SHA-256 is
`27ea861a54798cac0620f66a658e6f907a419a939c40c3bf07aba92f34c51f8e`.
The user-provided Windows Downloads copy has the same hash. It contains no
embedded design files. Figure S6 is a raster image (1031 × 1144 pixels), not an
editable caDNAno topology. It supplies the block layout and modified sequences;
exact routing reconstruction and A/C identity checks remain prerequisites.

The original block's higher-resolution raster routing diagram and full staple
list are reproduced in
[Schüller's thesis](https://edoc.ub.uni-muenchen.de/15717/1/Schueller_Verena_J.pdf),
PDF page 95 and pages 99–101 respectively (Stein et al. supplementary material).
This is an additional reconstruction source, not proof that its original staples
and attachment sites are identical to Hartl's modified block. The Schreiber
2014 supplement was also checked; it provides no editable block topology.

| Quantity | T19 | T8 |
|---|---:|---:|
| Origami 3′ extension | A15 | A9 |
| Gold strand | 5′ HS–C6–T19 | 5′ HS–C6–T8 |
| Mean core radius, nm | 4.24 | 4.22 |
| Relative radius SD | 0.094 | 0.097 |
| Extended-model SAXS center distance, nm | 26.22 ± 0.08 | 20.84 ± 0.05 |
| Simple-model SAXS center distance, nm | 26.98 ± 0.09 | 21.29 ± 0.05 |
| GIFT PDDF peak, nm | 26.9 | 21.8 |
| GNOM PDDF peak, nm | 26.8 | 21.6 |
| Deposited TEM distance, nm | 25 ± 1, N=31 | 20 ± 1, N=71 |

SAXS ± values are reported fit uncertainties, not population widths or complete
systematic uncertainty. TEM ± values are retained as reported; they are not
converted to standard errors. GIFT/GNOM peaks describe a scattering pair-density
function, not a histogram of core-center separations. Do not compare the width of
that function directly with simulated center-distance fluctuations. The primary
extended-model length change is 5.38 nm.

The buffer is 1× TAE with 11 mM MgCl2. The supplement does not state an exact SAXS
temperature. The scaffold is p8064. Three extended staples form each attachment
site. Approximately 77 strands per particle were measured in bulk, but separate
T19/T8 loading distributions are not supplied. The nominal 10-nm commercial
diameter must not replace the measured approximately 8.5-nm diameter. Exact random
graft locations are unknown; individual core radii and fixed graft arrangements
must vary across modeled particles. C6 chemistry is explicit in Note S1.

Machine-readable transcription:
[`hartl_ac_reference.json`](../../experiments/mobile_gold/hartl_ac_reference.json).
The associated plotter accepts verified AC results when available; without them
it labels its output **published reference data only**.

## NanoBase search and reconstruction evidence (22 November follow-up)

The user requested a NanoBase search followed by a reconstruction attempt if no
matching design was available. The live public API reported 112 entries; all 112
unique records were retrieved and reviewed, rather than relying on search-engine
indexing. No Hartl block or Stein/Schreiber precursor was identified by title,
author, description or paper DOI. The Hartl author match is a different
[tensegrity-triangle deposit](https://nanobase.org/structures/102); the Stein
substring match is Woehrstein in an unrelated qPAINT entry.

The closest gold-conjugation deposit was
[NanoBase 292](https://nanobase.org/structures/292), Gür et al.'s 2016
six-helix-bundle system. Its actual `6HB_fng_Final.json` was downloaded and
inspected: six scaffold-occupied helices plus four empty virtual-helix records.
It cannot supply the 42-helix block topology. These findings concern the currently
accessible public catalogue, not historical or private deposits. API responses,
source URLs, file hashes and negative-search scope are retained in
`.development-artifacts/hartl-ac-c6-20261122/nanobase/search_audit.json`.

A reconstruction has substantially more constraints than the 3D rendering alone:

- Hartl Fig. S6 supplies the numbered 42-helix cross-section and routing image;
  Fig. S4 supplies an enlarged attachment-site example.
- Stein's higher-resolution routing raster supplies nucleotide-level visual
  evidence, while its Tables S2/S3 yield 165 unique base sequences: 157 unmodified
  entries plus 8 unique sequences after removing the optional dye labels from
  9 entries. Dye-label removal here is only a string-comparison operation.
- All 18 Hartl S14 protrusion sequences have a uniquely identifiable precursor
  sequence when comparing the prefix through the final non-A base. This is a
  sequence correspondence, not yet proof of helix position, nick or crossover.
- Staple bodies are not interchangeable between all connector variants. For
  example, S14 rows 4 and 10 match precursor Table S3 row 153 beginning at offsets
  13 and 7 respectively (zero-based). Do not construct the short-connector system
  by globally shortening the tails of the long-connector system.

**User-resolved sequence discrepancy:** Note S1 says A9 for the T8 partners, but
S14 rows 16–17 append exactly eight adenines to the same binding bodies used in
rows 1–2. The user explicitly chose **the literal S14 sequences**. Preserve those
sequences and report their difference from the nominal A9 description. Native
terminal adenines must not be counted as added tail bases merely because they
join the same homopolymer run. Published-data plots retain the paper's nominal
condition label; future reconstructed simulation manifests must retain the
actual complete sequences.

The source transcription and all 18 correspondences are retained in
`nanobase/reconstruction_sequence_evidence.json` under the evidence directory.
No molecular structure or inferred connectivity was authored by this extraction.
Reconstruction must establish scaffold direction/register, each crossover and
nick, deletions, the added CCCC end staples, and the A/C site assignments against
these independent sources before native authoring and guarded publication.
The 3D renderings constrain envelope and exposed sites; they cannot uniquely
resolve hidden strand connectivity. A visually similar block alone would not
establish the published topology.

## C6 representation

`backend/physics/oxdna_gold_linkers.py` defines the explicit, opt-in
`C6Thiol` profile. Existing generic `alkyl_thiol` authoring does not identify a
carbon count, so every C6 conjugation must be assigned explicitly at export.
Unassigned alkyl and PEG remain refused. Existing direct-thiol/C3 behavior is
unchanged. The assignment, parameters, authored seed spacer and qualification
status are retained per graft in `mobile_gold.json`.

The permanent graft uses the existing native interaction:

`U = k/2 (|b − (R + Qs)| − l0)^2`.

Here `b` is the oxDNA backbone site and `s` is the fixed mathematical gold-surface
site. Translation and rotation of both bodies receive reciprocal forces and
torques. No new native particle type, artificial DNA bases or fictitious backbone
bonds are introduced. Au–S, alkyl and terminal phosphate geometry is lumped into
the surface-to-backbone distance; atoms in the authoring representation are not
changed by the simulation profile.

Initial **assumptions**, not experimental calibration: `l0=1.0 nm`, `k=3` oxDNA
energy/length² units (about 171 pN/nm). The unconstrained harmonic radial scale at
300 K is approximately 0.156 nm; steric and Jacobian effects change the actual
distribution. The central length is an order-nanometer geometric approximation
for a short six-carbon linkage, not a fitted mean or a measured contour length.
The model lacks alkyl torsions, a finite contour limit, adsorption and exchange.
The chemical identity is supported by Hartl's supplement and the
[C6 modifier structure](https://www.glenresearch.com/thiol-modifiers/thiol-modifier-c6-s-s10-1936.html);
neither source establishes these effective spring parameters.

Predeclared sensitivity: lengths 0.7/1.0/1.3 nm at k=3, and k=1/3/10 at
l0=1.0 nm. These are modeling alternatives, not a confidence interval. Do not tune
them to these two dimer distances and report the resulting fit as validation.
`parameters_qualified=False` remains appropriate even after numerical checks.

## Minimum experimental comparison protocol

1. Verify the published topology, A/C staple selections and terminal polarity;
   construct through recorded editor operations, publish through the structure
   guard and independently replay the saved/reopened history. A surrogate block
   cannot be labeled the published AC system.
2. Run a matched DNA-only block control. Require finite coordinates, retained
   scaffold/staple pairing and stable block dimensions before interpreting gold
   position. Check the six connector duplexes separately, without assuming
   homopolymer register is uniquely known.
3. Sample the measured core-radius distribution and multiple fixed graft layouts.
   Start from the reported approximate 77-strand loading, treating its unresolved
   variation as a sensitivity question rather than an exact per-particle count.
   Preserve native DNA interactions and include the corona; do not replace the
   experimental corona with only the six bound strands without labeling that
   as a reduced-model pilot.
4. The planned baseline is 300 K and 0.5 M oxDNA monovalent screening, with
   0.15 and 1.0 M screening checks. These are modeling assumptions: oxDNA's
   monovalent screening parameter cannot be equated directly to 11 mM MgCl2,
   and the experiment does not establish an exact 300 K temperature. Do not
   fit screening to the gold separations. Report these choices with results.
5. Compare mean center separation and T19−T8 shift across independent realizations.
   The initial practical bounds are 3 nm for either mean and 2 nm for the shift:
   absolute discrepancy **plus** a 95% simulation mean CI must be inside the bound.
   These are our preregistered practical thresholds, not Hartl's experimental
   uncertainties. Report per-realization variation separately from uncertainty
   of the mean; never count correlated trajectory frames as independent objects.
6. Check stationarity and timestep sensitivity before calling a trajectory
   equilibrated. A short healthy pilot can start the comparison but must remain
   labeled a pilot. Use TEM only as a separate deposition/projection comparison.

## Numerical results and limits

Ten focused C6 tests pass, including independently replayed, guarded T8 and T19
exports at both 5′ and 3′ termini, explicit parameter provenance, rejection of
ambiguous chemistry and preservation of the C3 defaults. These are export tests,
not T8/T19 duplex or AC-block sampling.

All six native reciprocal force/torque checks pass, including arbitrary body
orientation and periodic wrapping. Maximum component errors against independent
energy differentiation are 4.85×10⁻⁶ for force and 1.18×10⁻⁵ for torque in oxDNA
units; maximum force/torque balance residuals are 3.31×10⁻⁷ and 6.56×10⁻⁶.

The initial four-seed campaign completed all eight runs. Boltzmann moments and
CDFs, kinetic temperatures and timestep equivalence pass. One angular stationarity
criterion was inconclusive: at dt=0.002, the half-to-half difference for `v` was
−0.02610 ± 0.03641 (95% CI), giving |difference|+CI=0.062514 against the 0.060
bound. This initial result is retained as **not qualified**. One additional seed
(6509) was declared at both timesteps, with unchanged parameters, run length,
burn-in and thresholds. No further seeds will be added to chase this gate.
Because this extension was chosen after inspection, its confidence intervals are
nominal; they do not provide a sequential-testing confidence guarantee.

The bounded five-seed result **passes** all declared numerical criteria, using
160 independent pair histories per timestep. The formerly inconclusive angular
stationarity check is −0.01770 ± 0.03242, giving 0.05012 < 0.060. The radial means
are 1.06142 ± 0.00212 nm (dt=0.002) and 1.06115 ± 0.00193 nm (dt=0.001), against
the Boltzmann mean 1.06158 nm. All radial/angular CDF, moment, temperature,
stationarity and timestep checks pass. This qualifies numerical behavior at the
default parameters, not the chemistry, corona, T8/T19 duplexes or origami.

The 7 existing mobile-gold export/job tests and 5 equilibrium-reference/analysis
tests also pass (22 focused software tests total). Ruff and `git diff --check`
pass. All 16 native run receipts match their input/source hashes; the installed
engine, linked library and native source identity are unchanged. The three
numerical source parts have verified saved/reopened feature replay.

Figures and machine-readable results:

- [Published AC distances and T19−T8 shift (SVG)](hartl_ac_published_2026-11-22.svg),
  [PDF](hartl_ac_published_2026-11-22.pdf). **Published data only; AC MD pending.**
- [C6 MD versus Boltzmann reference (SVG)](c6_gold_equilibrium_2026-11-22.svg),
  [PDF](c6_gold_equilibrium_2026-11-22.pdf). Five-seed result after the bounded,
  post-hoc continuation described above; not a comparison to experimental C6 data.
- [Numerical results, initial verdict and continuation provenance (JSON)](c6_gold_numerical_2026-11-22.json).

The selected next route is a source-constrained reconstruction with Hartl's exact
A/C selections; the user no longer needs to locate an editable file before that
attempt can proceed.
`CLAUDE.md` requires clarification rather than implementation when scaffold
routing or strand polarity is uncertain. A raster diagram alone has not resolved
that uncertainty here; no guessed block or invented experimental comparison was
created.

## Reproduction and evidence

The C6 software checks are `tests/test_oxdna_gold_linkers.py`; native checks use
`experiments/mobile_gold/c6_qualification.py`. The latter records native sources,
saved/reopened replay, parameters, binary/library/source hashes and input hashes.
It compares reciprocal forces/torques to independent energy differentiation and
samples 32 independent single-nucleotide/gold pairs (5-nm core radius, a numerical
fixture rather than the Hartl size distribution) with four initial seeds at dt=0.002 and 0.001,
600 time units per run and 50% burn-in. Its analytic reference includes the full
radial Jacobian, free rotations and core exclusion. This is numerical testing of
the approximation, not an experimental C6 benchmark.

```bash
just test-focused tests/test_oxdna_gold_linkers.py
just validate-safe .venv/bin/python -m experiments.mobile_gold.c6_qualification \
  --output .development-artifacts/hartl-ac-c6-20261122/c6
.venv/bin/python -m experiments.mobile_gold.hartl_ac_plot \
  docs/validation/hartl_ac_published_2026-11-22.svg
```

The bounded continuation is:

```bash
just validate-safe .venv/bin/python -m experiments.mobile_gold.c6_qualification \
  --output .development-artifacts/hartl-ac-c6-20261122/c6 --follow-up-seed 6509
```

Native output directories must be fresh; use a new destination for a rerun.
Evidence is under `.development-artifacts/hartl-ac-c6-20261122/`. The original
Windows download is read-only and remains in place. Full precursor sources were
relocated from temporary storage into `literature/` under that evidence directory;
2,781,514 bytes of disposable extractions/previews were removed after checking
for active readers. Numerical trajectories, run receipts, guarded sources and
statistics are retained for reproducible analysis. `temporary_cleanup.json`
records exact paths, sizes and hashes.
