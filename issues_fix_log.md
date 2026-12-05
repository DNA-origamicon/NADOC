# Issues fix log

## ISSUE-303 — [x] Welcome activity lost Delta identity (2026-12-04)

The activity summary omitted cluster_name, resolved GPUs only against Alpine, and
hardcoded oxDNA as local. Preserve top-level/nested saved cluster identity and
actual execution target; display Delta GPU/scheduler badges for part and assembly
rows. Regression coverage includes API, rendering and completion clearing.
Read-only native evidence also confirms skip acceleration on Delta Slurm 25000605:
four plateau bridges bypassed 13 relaxation chunks; completed 0:0 in 34m14s.

## ISSUE-302 — [x] Reuse cluster adapters and label Delta correctly

Removed Delta login-only gates in solver and oxDNA launch paths. Reused Alpine
resource review, allocation scripts, environment checks and result collection with
saved Delta session identity. Added oxDNA receipt/reconciliation safety and generic
background polling. Browser tests cover part/assembly solver launches and assembly
oxDNA selection; focused tests cover labels, lifecycle and resource contracts.
Native oxDNA build remains queued; remote solver environments remain prerequisites.

## ISSUE-301 — [x] Wire Delta NAMD execution end to end

The selected GPU now determines the saved cluster and submission session. Shared
Alpine paths handle Delta preparation, submit, polling, cancellation, resume,
downloads and display refresh using explicit cluster identity. Live Slurm 24999854
advanced NAMD steps on gpua021; a 472,393-atom checkpoint was fetched, cancellation
confirmed and all 13 output files verified. Structural snapshot analysis succeeded.
Progress updates now update one operation token instead of incrementing the popup's
operation count. Focused tests and browser evidence are recorded in Delta docs.


## ISSUE-300 — [ ] Diagnose oxDNA start/resume test timing

Five focused start/resume assertions fail identically against HEAD's unchanged
panel and the Delta-enabled panel (142 pass). Recorded baseline comparison;
no production behavior or test expectations changed for this unrelated issue.

## ISSUE-299 — [x] Rebind scaffold sequencing after Sweep edits

Geometry edits can move the scaffold nick and replace its generated strand ID.
Bind downstream sequence selections from independent source replay only when
directed-helix ownership identifies one replacement; store that ID in the new
history and keep ordinary replay strict. Two targeted regressions, eight recipe
edit tests, and the new-loadout UI Apply/save/reopen test pass. Test scratch
cleanup verified; no user design/loadout migration.

## ISSUE-301 — [x] Scope beveled Join method selector

Select `Method` within the `Joining method` fieldset. The imported test previously
matched two controls. Isolated Corner-style Join preview and Apply pass; cleanup
verified. Product geometry and controls are unchanged.


