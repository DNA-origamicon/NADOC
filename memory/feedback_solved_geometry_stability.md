---
name: Solved geometry survives subsequent unrelated operations
description: Corners and Joins must accommodate base chemistry and retain their solved placement until explicitly edited
type: feedback
authority: canonical
status: active
---

# Solved geometry is owned by its originating operation

User instruction, December 6, 2026, following the HC120 post-Autostaple
scaffold piercing investigation:

> the solutions must accomodate all bases where single stranded and all base
> pairs where double stranded

> later operations cannot impact the solutions from previous operations

This applies to Join, Corner, and other tools that solve positions. Their solved
placements remain fixed until an operation explicitly changes the affected
geometry, such as a selected-base Move/Rotate or a custom forced ligation.

- Fit single-stranded regions with accommodation for A/C/G/T chemistry and
  double-stranded regions with accommodation for the supported complementary
  base-pair identities. An unspecified sequence is not permission to certify
  only a placeholder residue. Use actual native atom templates and existing
  accepted geometry criteria; do not invent inflated clash thresholds.
- Sequence assignment may change base identity and its atom inventory. It must
  retain the solved nucleotide frames and backbone placement, rather than
  silently refit the existing Corner or Join. Shared atoms are compared by
  stable identity; different atom inventories cannot be compared by serial.
- Staple routing, scaffold routing, nicks, ligations unrelated to the solved
  junction, representation changes, cache eviction, and save/reopen must not
  silently change an existing solution. A new connection solves its own affected
  geometry against the fixed earlier geometry.
- Explicit geometry edits affect only their recorded target/dependency scope.
  A rigid move carries a solution rigidly; it is not a reason to refit it.
  Deleting an owned connection removes that connection, not unrelated solutions.
- If new work is incompatible with fixed existing geometry, report the conflict
  or reject the new solution. Do not silently repair it by moving old geometry.
- Record reproducible solution ownership and construction inputs through native
  authoring commands. Caches are disposable acceleration, not the authority for
  the solution. Never use physical atomistic references or fabricated history to
  make persistence appear complete. Independent cold replay must agree.

Implementation update: native recorded Corner/Join solutions now replay their
own upstream construction prefix as placement authority. Authored nucleotide
frames distinguish rigid movement from sequence-dependent atomic-template
differences. Preserve the solved backbone; transport substituted base atoms in
the preserved sugar frame. Later whole-model conflicts no longer silently
discard the old placement. Apply authored individual nucleotide transforms
after preservation, including partial/display builds. Physical references remain
excluded. The 120° example cold replay retains all 1,507 Corner backbone atoms
exactly across Full Autostaple, with zero ring hits before and after.

This does not implement simultaneous all-base/all-base-pair fitting, nor certify
every other specialized placement provider. Current initial fitting checks one
chemistry/environment. The completed HC qualification remains useful diagnostic
evidence, but post-hoc repair success does not establish this stability contract.
Keep that campaign immutable. Test sequence assignment separately from routing,
then both together, including paired/unpaired contexts and explicit-edit controls.
Existing scoped A/B authorization and production-review requirements continue to
apply to candidate fitting; this instruction does not certify an unseen candidate.


December 6 sequence-only diagnosis: three HC Join cases (30° bp110 d1,
30° bp107 d0.5, 35° bp105 d0.5) reproduce respectively 1/5, 2/0 and 0/1
clashes/piercings with native scaffold+staple sequence assignment alone. Full
Autostaple with identical chemistry moves zero scaffold and Corner atoms;
all defect-atom positions are identical. The initial fit used unspecified-N→DT
placeholders, so later purine/base-group realization can violate clearance in
an otherwise preserved sugar frame. The all-base/all-base-pair qualification
requirement remains outstanding. Ordinary non-Corner sugar/backbone templates
can also change with chemistry (0.0666043nm maximum in the primary case);
do not claim all global atom coordinates are fixed. See the root-cause section
of `docs/performance/hc_join_full_panel.md` and its diagnostic evidence.
