# HC2 routing diagnosis — December 6, 2026

The user's current manually completed crossover network is the intended
Autostaple connectivity before final staple-length nicking. It contains 84
additional crossovers, 8 nick operations and 7 ligations after Full Autostaple.
This review explains why the automatic result differs and where its atomistic
errors first appear. It does not change routing or molecular placement.

**Follow-up comparison:** [straight HC controls and Join atom invariance](hc2_extrusion_comparison.md)
reproduce these ordinary-crossover contacts without Join. The actual Join leaves
122,680 shared atoms outside its new linkers unchanged; the worst current contact
and all 79 atoms of its four junction nucleotides reproduce in a straight control
with matching local sequence. Do not infer widespread distortion by Join from
the contact counts below.

Input: `Join Tests/T-shape_HC2.nadoc`, SHA256
`11d3b9d3a56d7775236f4ffe92b5cf76ef8794e3bfd802f56bd21089c0cda73e`.
This supersedes the earlier 108-contact measurement of an older HC2 save.
All 104 recorded commands were independently executed from the native root;
every authoring field matches the saved document. No recovery snapshots were
used to substitute for construction.

| Recorded stage | Scaffold strands | Staple crossovers | Severe atom contacts | Ring-piercing hits |
|---|---:|---:|---:|---:|
| F3: Join 1 | 21 | 20 | 0 | 0 |
| F4: Auto Scaffold 1 | 1 | 20 | 0 | 0 |
| F5: Auto Staple 1 | 1 | 200 | 84 | 2 |
| F6: Fine Routing 1, current user edits | 1 | 284 | 118 | 2 |

These are native heavy-atom screens at 0.08 nm, not relaxation results. The
two piercing hits concern one local interpenetration, not two separate corners.
Current results agree between the independently replayed design and a separate
direct load/build of the saved design. Both reads leave its bytes unchanged.

## Clarification: these are not the Clash-toggle counts

The user's follow-up correctly identifies two different metrics sharing the word
“clash.” On the latest saved HC2 (SHA256
`2641c2fc2afff15f7273100b9ecfc57be2ae44d2b9ec07f42507a0f6d1015740`),
the exact endpoint handler used by the toggle returns **2 backbone clashes and
2 piercing hits**. Applying the diagnostic heavy-atom screen to that endpoint's
**same atomistic display model** returns **118 heavy-atom contacts and 2 piercing
hits**. The independent native model also returns118/2.

The toggle's red highlights use `backend/core/clash.py`: posed O5′ backbone
beads must be closer than0.65nm and farther than2.0nm in the straight reference.
It intentionally excludes designed lattice proximity and does not inspect all
OP1/O5′ atom pairs. The diagnostic uses `corner_seam_clashes.find_clashes`, with
a0.08nm heavy-atom threshold and one-/two-bond neighbor exclusions; it does not
apply the straight-reference exclusion. Changing the representation to atomistic
does not change the toggle's red-highlight criterion. Piercing counts are
calculated separately using atomistic bond/ring intersections.

The earlier118 figure should therefore be called **118 heavy-atom contacts**,
not presented as a number the Clash legend would show. It came from a numerical
atom audit, not118 visible Clash-overlay markers. The saved design and thresholds
were unchanged. [Endpoint comparison receipt](raw/hc2-clash-toggle-2026-12-06.json).

## Why Autostaple misses the crossovers

The actual `_place_auto_crossovers` rejection branches were observed during native
replay, without replacing its rules or results. Every one of the user's 84 added
crossovers was considered and rejected for a specific reason:

| Reason | Missing crossover records | Explanation |
|---|---:|---|
| Whole-staple protection | 78 | Four staples touch forced Join connections. Protection covers all 637 bp of their domains, including long straight sections away from the junction. |
| Scaffold-seam margin | 6 | A blanket 7 bp exclusion around paired scaffold crossovers rejects three pairs accepted by manual crossover placement. |

The six seam-margin exclusions are Helices 0–1 at bp 13/14, 0–5 at bp 62/63,
and 4–9 at bp 83/84. Their lower nick boundaries are respectively 5, 4 and 5 bp
from the nearest scaffold-seam site. These are visible viewer helix labels.

`routes_assign_sequences._locked_and_overhang_staple_ids` locks every staple
touching a forced-ligation endpoint. `part_autostaple_command._build` carries
that protection through precursor linearization, preliminary tick nicks,
crossover placement and growth. `_place_auto_crossovers` expands the lock to
every occupied position of the strand and skips candidate nick boundaries there.
Repeated placement cannot overcome these exclusions: both passes apply the same
lock/margin rules. The missing sites are not a lattice-frame lookup miss, a search
timeout, or a consequence of the final oligo-length limit.

Protecting the existing Join bond is necessary; excluding the entire staple
from weaving is the overbroad part. A correction should preserve those directed
Join edges and inserted bases locally, use the user's current connectivity as a
regression target, and plan final nicks after establishing the desired network.
The seam-neighborhood rule also needs to accommodate the three specified pairs;
its current 7 bp policy is stronger than the manual-placement validity rules.
Existing command histories must keep their recorded routing behavior.

## Why the atom clashes appear

**Corrected interpretation:** these are diagnostic contact counts in the accepted
native crossover baseline, not evidence that its molecular placement needs a
fix. The fully routed comparison in
[the corrected review](hc2_routed_baseline_comparison.md) reproduces all 118
contacts and all 284 ordinary staple crossovers without Join.

All 84 contacts immediately after Autostaple involve ordinary staple phosphate
linkers: 79 OP1–O5′ and 5 OP1–OP1. All 118 contacts in the current manually completed
network are OP1–O5′, between the two sides of ordinary reciprocal staple crossover
pairs; none involve a Corner insert. Distances in the current model range from
approximately 0.0596 nm to just below 0.0800 nm (the stored report rounds distances).

The ordinary native builder calls `_interpolate_backbone_bridge`: O3′, P and O5′
lie on the C3′–C5′ chord, and OP1/OP2 translate with P. Each bridge is placed
without a clearance solve against the opposing staple bridge. NADOC already has
paired phosphate bowing in `_scaffold_holliday_bridge_bows`, but it explicitly
filters to scaffold strands. This describes the established provider; it does
not establish that staples should receive a new placement rule.

The earlier recommendation to generalize paired-linker placement is withdrawn.
An existing numerical cutoff does not authorize changing accepted geometry
or making its unchanged native contacts a new simulation rejection criterion.

## Why the corner pierces after sequence assignment

Autoscaffold's preserved result is clean before sequence assignment. Full
Autostaple assigns scaffold and complementary staple sequences as well as routing.
The Corner donor is rebuilt from the pre-Autoscaffold Join history, whose strands
had no assigned sequence. Preservation includes the atom name and residue identity
in its match. After sequence assignment, 24 of 28 Corner insert components fail
the chemistry-identity match; only 4 retain matching anchors/atoms.

The native reconstruction after Autostaple has an interpenetration at the Join
connection **Helix 27 bp 79 → Helix 10 bp 59**, with three unspecified inserted
bases (`NNN`, currently modeled as T residues). The third insert's sugar ring
and Helix 10 bp 59's cytosine ring overlap. The detector reports the cytosine
N3–C4 bond through the sugar ring and the sugar C3′–C2′ bond through the cytosine
ring. Both hits persist after the user's routing edits. This is an atomic
placement defect; it was not introduced by those manual crossovers.

There is a second interaction: the four still-matching components temporarily
restore 260 atoms, then the existing whole-model guard fails and rolls them back.
The unrelated ordinary staple contacts are already sufficient to fail that
guard. That absolute-zero use is overbroad for an accepted, matching baseline;
it does not establish that those native crossovers are invalid.
The observation wraps the native functions transparently; it does not
disable the guard or force donor coordinates into the model.

Matching chemistry remains essential: old base atoms must not be copied over a
new sequence. The needed follow-up is sequence-aware Corner reconstruction,
retaining valid poses only where anchors and chemical identity permit, followed
by complete contact/piercing/bond checks. Sequence changes require requalification;
the previous unsequenced Autoscaffold preservation evidence is insufficient.

![Measured native phosphate contact and corner ring interpenetration](figures/hc2_routing_defects.png)

The figure shows actual current atom centers and covalent bonds. The magenta
segment on the left is the 0.0596 nm contact between Helix 22 bp 49 O5′ and
Helix 23 bp 48 OP1. On the right the translucent red polygon is the inserted
sugar ring, and the magenta crossing marks the cytosine bond passing through it.
Coordinates are recentered for viewing only; no atoms are fitted or moved.

## Scope and next work

The remaining routing/Corner work concerns local Join-edge protection in
Autostaple and sequence-aware Corner handling. The recommendation to change
ordinary staple-phosphate placement is withdrawn. Validation must distinguish
accepted baseline contacts from new Join-specific changes.
The current background message says “Autoscaffold would leave invalid…” even
when auditing a later routed/stapled document; that attribution is misleading.
The stage measurements above show that F4 itself passes.

No production routing, molecular placement, phase constant, acceptance threshold,
user design, or simulation was changed in this investigation. Molecular candidate
comparisons require a scoped A/B review under the repository's existing geometry
policy; no such candidate was generated here. No native engine relaxation was run.

[Portable numeric evidence](raw/hc2-routing-diagnosis-2026-12-06.json) includes the
input hash, ordered command records, exact missing-site reasons, all current
contact/piercing identities, local figure coordinates, preservation observations
and code hashes. `scripts/inspect_hc_join_routing.py` reproduces the read-only
diagnosis. `scripts/render_hc_routing_diagnosis.py` renders that receipt. Both
scripts pass scoped Ruff; native history replay and a separate saved-file rebuild
agree. Owned scratch/caches were removed. Only compact measurements and the
summary figure remain. Both main.js task LOC deltas are zero.
