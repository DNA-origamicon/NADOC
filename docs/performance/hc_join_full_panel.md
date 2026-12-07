# HC Join full angle/phase panel

Started December 6, 2026. **Sweep and diagnostic qualification complete; unresolved issues remain. No production geometry promotion.**

The isolated HC2 comparison has removed both ring hits, with exact independent
regeneration. The requested 1,050-case angle/phase sweep has finished. Native
controls and the 22-case diagnostic qualification have also finished;
no production geometry has been promoted.

## Subsequent solved-geometry preservation implementation

After the campaign, the user explicitly requested that later operations not
move solved geometry. The native Corner/Join preservation path now uses the
owning operation's replayed construction prefix. It matches authored endpoint
frames rather than chemistry-dependent atom coordinates, retains Corner
backbone positions, transports substituted bases into the preserved sugar frame,
and applies individual nucleotide moves afterward. A later whole-model conflict
does not authorize falling back to refitted old coordinates. This is a separate
implementation from promotion of the campaign's multistart/canonical repairs;
those repair candidates remain unpromoted.

The published 120° example was read unchanged and replayed independently before
and after Full Autostaple, clearing both molecular and donor caches. All **1,507
Corner backbone atoms**, including endpoints, have **exactly zero displacement**.
Whole-model ring hits are **0 before and 0 after**. Diagnostic atoms, bonds,
shared-frame comparison figure, immutable implementation copies, input hash and
execution recipe are in `.development-artifacts/solved-corner-stability/`.
No new authored structure or hidden atomistic reference was written.

Nine preservation tests pass, including a native 6HB Corner → Autoscaffold →
Full Autostaple replay, subsequent scaffold nick/ligation, and an explicit insert
Move that changes only the selected residue once. Twenty-one existing nucleotide
transform, Corner projection, and placement-scope tests pass. One separate frozen
HC coordinate fixture fails; its preservation source is absent, and disabling
preservation produces identical coordinates (0nm difference). Its existing
reference discrepancy is0.426236nm; the golden was not changed. The other three
frozen-coordinate parametrizations were not run after that failure.

This implementation does not establish simultaneous all-base/all-base-pair
fitting or coverage of unrelated specialized placement providers. Initial Corner
fitting still needs that broader chemistry qualification. The original campaign
results above remain immutable evidence of the earlier implementation.

## Subsequent user-authorized atomistic Clash toggle

The user subsequently requested atomistic proximity with a fallback below 25%
of published B-DNA bond lengths. `/design/clashes` now checks the actual display
atom model at **distance <0.037 nm**, excluding directly bonded and 1–3 pairs.
Markers identify actual atoms, including inserts and extensions. Ring-piercing
checks retain their existing criteria and use the same model. No synthetic
straightened reference is built, and this change does not move geometry.

[MolProbity](https://pmc.ncbi.nlm.nih.gov/articles/PMC2803126/) defines serious
clashes by >0.4 Å van der Waals overlap, not a universal center distance or a
simulation-failure boundary. The fallback derives from
[Premilat & Albiser (1983), Figure 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC325843/?page=6):
the computed median of the 13 published backbone/glycosidic bond lengths is
1.48 Å, whose quarter is 0.37 Å. This is a median computed from reference bond
types, not a published population median over all DNA bonds. The transcribed
values are in `backend/core/atomistic_clash_display.py`.

This is a severe near-coincidence screen, not comprehensive steric validation
or a prediction of NAMD/oxDNA relaxation outcomes. No simulation calibration
was run. Historical campaign clash counts below retain their original meaning;
they have not been recomputed or relabeled under the new criterion. Legacy
`backend/core/clash.py` remains available to existing diagnostic callers.

## Atomistic re-evaluation campaign (December 6)

User requested re-evaluation with the new Clash toggle and maximum parallelism
if longer than five minutes. Results are isolated under
`.development-artifacts/hc-join-full-panel-20261206-v3/atomistic-clash-reevaluation-v1/`.
Original campaign records remain unchanged.

The exact-coordinate qualification remeasurement is complete: all 22 archived
cases, for each of baseline/canonical/multistart, have **zero atomistic clash
pairs below 0.037 nm**. These reuse the stored atom identities, coordinates and
bonds; old ring-piercing findings remain unchanged: **114 / 5 / 0** respectively.
This does not authorize promotion of a repair candidate. Per-case atom reports,
input hashes and summary are in `frozen-qualification/`.

The user subsequently **terminated this re-evaluation** to investigate the
post-Autostaple defects. The runner, watcher and workers were stopped; per-worker
scratch directories were verified removed. Routing retries are deferred, not
automatically resumed. Targeted diagnostic evidence is in `autostaple-root-cause/`.

The main panel did not retain atom coordinates. Its **1,244 available applied
histories** were scheduled for incremental replay through Join, seamed Autoscaffold,
and Full Autostaple with the current production display provider. The **856
records without an applied Join** retain their historical rejection; no new
search success/failure is inferred. Topology summaries at each stage and final
authoring fingerprints are checked against the original results. Geometry
changes can include the subsequently implemented preservation rule, so these
measurements are not labeled a detector-only comparison.

Solo pilot `expanded/a120-bp111-d1`: **44.54 s**, **853.55 MiB peak RSS**;
all three stages have zero clashes and zero piercings. Original stage counts
were 4/4/2 coarse clashes and 0/0/1 piercings. All topology checks and final
archived authoring fingerprint match. An initial pilot harness mismatch was
JSON boolean dictionary-key normalization in the topology summary, not a
molecular topology discrepancy; the failed observation is retained.

The run uses a 32-worker ceiling, adaptive measured memory admission, a 22 GiB
admission budget, 24 GiB emergency bound and 4 GiB host reserve, one numerical
thread per process, the shared validation lock, and disposable per-worker
workspaces/caches. Expected milestone and terminal-event wakes are armed by
the existing campaign watcher; delivery is not claimed until acknowledged.
Python sources are archived and hashed; a source change drains the campaign
instead of silently mixing implementations. Timings under concurrency are not
solo UI latency. Read `parallel/status.json` and `reevaluation-summary.json`
for subsequent progress/completion; this paragraph records launch state only.

## Post-Autostaple root cause: sequence-only controls

After user termination, three recorded cases were replayed cold with current
native display atoms: 30°/bp110/depth1, 30°/bp107/depth0.5, and
35°/bp105/depth0.5. Separate native Assign scaffold sequence (M13mp18) and
Assign staple sequences operations were applied to each post-Autoscaffold
state, without adding staple routing. Their complete diagnostic histories,
source hashes, atom-level comparisons and script are in
`.development-artifacts/hc-join-full-panel-20261206-v3/autostaple-root-cause/`.

| Case | Post-Autoscaffold clashes/piercings | Sequence only | Full Autostaple |
|---|---:|---:|---:|
| 30°, bp110, depth1 | 0/0 | 1/5 | 1/5 |
| 30°, bp107, depth0.5 | 0/0 | 2/0 | 2/0 |
| 35°, bp105, depth0.5 | 0/0 | 0/1 | 0/1 |

Holding chemistry fixed, Full Autostaple moved **zero of 360,939 scaffold atoms**
and **zero of 10,304 Corner-component atoms** across the three controls. Every
atom in the reported defects has exactly the same position in the sequence-only
and fully routed models. The **5,621 Corner backbone atoms** also remain exactly
fixed when sequence is assigned. New staple connections do adjust ordinary
staple atoms outside these components; those changes do not cause these defects.

The source is explicit: unspecified `N` uses the DT atom template in
`backend/core/atomistic.py`; Full Autostaple assigns scaffold sequence before
routing and complementary staple sequences afterward. Initial unsequenced
fitting in these cases cleared only thymine placeholders. Substitution realizes
larger/different base-ring and exocyclic-group geometry in the fixed sugar frame.
In the depth1 case, an adenine N1 is 0.0296979nm from a stationary corner-insert
thymine C6. Four piercings involve adenine ring bonds, and one involves the newly
present guanine C2–N2 bond; sequence-only assignment reproduces all five.

This establishes the cause for these three cases, not an exhaustive causal
classification of every interrupted sweep result. Initial fitting still needs
all supported single-base and base-pair chemistry qualification. Preservation
alone does not establish chemistry-independent clearance. A separate limitation
also remains: outside preserved Corner components, ordinary chemistry-specific
backbone templates change on sequence assignment (up to 0.0666043nm in the
primary case). Do not describe every atom in the entire structure as immutable.
No production geometry or repair candidate was changed/promoted in this diagnosis.
The large sweep and its automatic routing retries remain stopped/deferred.

## Qualification complete: evidence and limits

### Requested simulation-aware Clash replacement

The campaign-era Clash toggle measured O5 bead distances (<0.65nm), excluding pairs
close in an artificial straight reference (<=2nm). It is not an atomistic
nonbonded-force evaluation. The separate0.08nm heavy-atom screen is also not a
validated universal NAMD/oxDNA failure threshold and must not become one merely
because it is more detailed.

A replacement needs separate native-model evidence: NAMD's prepared PSF/PDB,
CHARMM atom types and actual exclusion/1-4 settings; oxDNA's exported interaction
sites and topology. oxDNA is coarse-grained, so atomistic separations cannot be
substituted for its site potentials. Keep ring interpenetrations separately
identified. Neither model's documentation establishes a universal distance
beyond which relaxation is impossible. The existing oxDNA site-based FENE check
does provide a specific uncapped-potential domain constraint; capped relaxation
has a different potential and must not inherit an unconditional rejection.

Primary sources: [oxDNA relaxation](https://lorenzo-rovigatti.github.io/oxDNA/relaxation.html),
[NAMD minimization](https://www.ks.uiuc.edu/Research/namd/3.0.1/ug/node36.html),
[NAMD nonbonded interactions](https://www.ks.uiuc.edu/Research/namd/3.0.1/ug/node25.html).
The proposed bounded calibration uses a fully routed native6HB, HC2, HC120, and
the ordinary30° control, serially under existing resource limits with a30-minute
total wall budget. Input hashes, construction requirements, measurements and
failure classifications are in `.development-artifacts/simulation-clash-calibration/plan.json`.
Native simulation authorization was requested separately; no simulations or
detector-threshold changes have been performed for this proposal. A timeout or
failed bounded relaxation will be reported as unresolved or protocol-specific
failure, never proof of geometric impossibility. Accepted native crossovers
remain baseline controls, not newly invented geometry failures.

The terminal event with token `22abda035ebc44d1bcb6df79f09d0ce8` was received and
acknowledged in `qualification/context-v1/watcher-ack-terminal-complete.json`.
All 22 baseline/candidate comparisons independently regenerate exactly; 21 have
complete routing, with the previously reported 80° scaffold timeout remaining.
Completion and reproducibility do not mean that every geometry check passes.

All six ordinary-Corner controls completed both routers. At 30°/bp90 and both
90° locations, native baseline and candidates have zero piercings and zero
Clash-toggle markers. At 30°/bp84 there are zero piercings but the native Clash
check remains unavailable because of the synthetic-reference failure. At
150°/bp84 both repair methods clear four ring hits, retaining one Clash marker.
At 150°/bp90 there are no ring hits and one unchanged Clash marker. All six
controls have zero diagnostic atomic contacts. The unchanged markers remain
unresolved; zero ring hits are not an all-clear verdict.

The native-multistart candidate clears ring hits in every sampled context;
canonical guidance retains the five hits in the eight-base donor-coverage gap.
Multistart's added Clash marker at 90°/depth0.5/bp120 still requires review.
These are representative diagnostic contexts, not repairs of all 1,050 panel
cases. No result demonstrates the new requirement to preserve solved geometry
under later sequence assignment and routing. That implementation and the
all-base/all-base-pair fitting requirement remain pending, along with the
straight-reference defect and routing/Join rejection investigations.

The six-control continuation took80.087s; the18-minute scheduling estimate was
conservative. There is no remaining qualification worker to poll. Complete
snapshot and review: `qualification/context-v1/checkpoint-terminal-complete.json`
and `watcher-review-terminal-complete.json`. Earlier failed-control evidence and
all versioned recipes remain retained.

## Terminal failure acknowledgment and diagnostic continuation

The terminal failure event was received with token
`e05c707c5736437b896e3f7d0d4d3a26` and acknowledged in
`qualification/context-v1/watcher-ack-terminal-failed.json`. Adapter v5 resumes
the six ordinary controls, retaining all sixteen verified comparisons and
archiving the failed control. It records the known native Clash measurement
exception with `count: null`, `status: unavailable`, and its traceback, allowing
the independent posed-coordinate regeneration and piercing checks to finish.
`native_clash_measurement_complete: false` explicitly distinguishes this from
complete geometry qualification. Other exceptions still stop the run. No fitting,
detector, production placement, or acceptance thresholds changed. Syntax and an
AST comparison confirm that only measurement handling, its completeness field,
and remaining-case timer estimation changed. Launch receipt: `launch-process-v8.json`;
six remaining controls receive an estimated 18-minute event schedule. The
straight-reference defect remains unresolved, not bypassed as a clean result.

## Repair qualification: 75-percent delivery and ordinary-control failure

By delivery inspection the run had advanced to 17 attempted cases: all 16 Join
contexts verified, then the first ordinary Corner control failed during measurement.
Five further Join contexts independently regenerate exactly:

| Context | Baseline ring hits | Canonical remaining / repair seconds | Multistart remaining / repair seconds |
|---|---:|---:|---:|
| 120°, depth0.5, bp113 | 10 | 0 / 19.397 | 0 / 18.890 |
| 120°, depth1, bp124 | 6 | 0 / 19.296 | 0 / 18.578 |
| 140°, depth0.5, bp117 | 22 | 0 / 52.131 | 0 / 48.034 |
| 150°, depth0.5, bp119 | 8 | 0 / 18.782 | 0 / 18.488 |
| 150°, depth1, bp116 | 8 | 0 / 22.861 | 0 / 22.696 |

The worst sampled piercing context (140°) clears with both variants, but exceeds
the performance target substantially. These remain post-hoc repairs, not proof
of stability under later routing/sequence changes. Production remains unchanged.

Ordinary `corner-a30-bp84` completed both routing commands and its five-command
authoring audit. Its saved baseline and both candidate coordinate arrays are
finite. Measurement then fails in `clash_report` while rebuilding the synthetic
straight reference: `atomistic_helpers.py` normalizes a degenerate frame, and
Corner fitting rejects the resulting nonfinite environment. The worker traceback
locates the failure in the straight-reference path, not the saved posed model.
No geometry verdict or independent candidate regeneration is available for this
control. The coordinator correctly stopped; five further controls are unattempted.
Do not restart unchanged or report this as an unsolvable ordinary Corner.

Evidence is frozen in `qualification/context-v1/checkpoint-75pct.json`, with
delivery acknowledgment and finite-array review in the corresponding
`watcher-ack-expected-75-percent.json` and `watcher-review-expected-75-percent.json`.
Pending work includes isolating the straight-reference degeneracy and resuming
controls, the 80° routing timeout, donor coverage, the added multistart Clash
marker, and implementing the user's solved-geometry stability requirement.

## Repair qualification: 50-percent timer checkpoint

Eleven of 22 comparisons are complete; ten fully routed and one reproducible
scaffold timeout. Four newly completed contexts independently regenerate exactly:

| Context | Baseline ring hits | Canonical remaining / repair seconds | Multistart remaining / repair seconds |
|---|---:|---:|---:|
| 60°, depth0.5, bp108 | 4 | 0 / 20.113 | 0 / 38.922 |
| 60°, depth1, bp105 | 9 | 0 / 28.514 | 0 / 28.512 |
| 90°, depth0.5, bp120 | 10 | 0 / 29.186 | 0 / 32.943 |
| 90°, depth1, bp121 | 7 | 0 / 24.125 | 0 / 25.722 |

Both variants preserve all atoms outside the allowed Corner selection and the
bond graph; no new atomic contacts or ring identities occur. However, native
Clash-toggle markers increase **4→5 for multistart at 90°/depth0.5/bp120**, while
canonical remains at 4. This result requires marker-level review; the repair
routine's atomic-contact acceptance does not certify native Clash-toggle
non-regression. Neither unchanged baseline markers nor this new marker may be
silently dismissed. At 90°/depth1, both variants reduce markers2→1; at 60° both
retain7. Canonical reduces trials6 versus16 at 60°/depth0.5, yielding a useful
case-specific timing improvement, not a general performance guarantee.

These remain post-hoc diagnostic repairs. They do **not** establish the user's
new solved-geometry stability rule or accommodation for all base identities.
The immutable existing campaign continues; prevention of scaffold displacement
under sequence assignment and later staple routing remains separate pending work.
No production geometry has changed. Snapshot: `qualification/context-v1/checkpoint-50pct.json`;
delivery acknowledgment and review: `watcher-ack-expected-50-percent.json` and
`watcher-review-expected-50-percent.json` in that folder.

## Repair qualification: 25-percent timer checkpoint

Seven of 22 comparisons are complete at this event, all independently regenerated
with zero coordinate differences. Three additional fully routed cases clear all
piercings with both isolated repair methods:

| Context | Baseline hits | Canonical remaining / repair seconds | Multistart remaining / repair seconds |
|---|---:|---:|---:|
| 30°, depth1, bp117 | 4 | 0 / 18.849 | 0 / 20.193 |
| 35°, depth0.5, bp105 | 6 | 0 / 19.210 | 0 / 18.788 |
| 35°, depth1, bp125 | 9 | 0 / 28.210 | 0 / 27.675 |

These are full diagnostic repair times, not total authoring or routing times.
Both methods preserve the bond graph and every atom outside the allowed Corner
selection exactly, with no new piercing identities or atomic contacts. Native
Clash-toggle counts are unchanged at 15 and 9 for the depth1 cases; the
35°/depth0.5 count falls from 5 to 4. Remaining markers are not cleared by these
repair results. Canonical donors provide accepted starting guesses; this is
fitted geometry, not lookup-only placement, and does not demonstrate a consistent
speed advantage over multistart. Some accepted fits reach the iteration budget;
acceptance refers to geometry checks, not optimizer convergence.

Across the seven completed comparisons, six are fully routed; the previously
reported 80° scaffold timeout remains unresolved. The eight-base donor coverage
gap also remains. Evidence is frozen in `qualification/context-v1/checkpoint-25pct.json`,
with delivery acknowledgment and review in the corresponding
`watcher-ack-expected-25-percent.json` and `watcher-review-expected-25-percent.json`.
The remaining comparisons continue through the existing event watcher.
Production geometry remains unchanged.

## Repair qualification: first timed checkpoint

The first qualification wake was received and acknowledged in
`qualification/context-v1/watcher-ack-expected-10-percent.json` with token
`e05c707c5736437b896e3f7d0d4d3a26`. Four of 22 comparisons have completed and
independently regenerated with exactly zero coordinate differences:

| Context | Fully routed | Baseline ring hits | Canonical-guided | Native multistart |
|---|---|---:|---:|---:|
| HC2, saved routing | Yes | 2 | 0 | 0 |
| HC1, Join then both routers | Yes | 0 | 0 | 0 |
| 80°, depth1, bp108 serial retry | **No: timeout persists** | 0 | 0 | 0 |
| 30°, depth0.5, bp123 | Yes | 5 | 5 | 0 |

The 80° retry again reaches the native optimizer's time limit (HiGHS status13),
with 38.089s total scaffold-command time. Its original joined state was retained
and staples were attempted afterward. Its reproducibility verification is not
a successful single-scaffold route. Serial execution rules out concurrent load
as a sufficient explanation; routing-search diagnosis remains outstanding.

HC2 accepts its first canonical starting guess after the unchanged native
start fails: template `hc-a120-REVERSE-in15-out20`, anchor residual 0.031171nm.
Full repair time was 6.440s versus 6.828s for native multistart; these are one-case
observations, not a general speed claim. Both preserve all atoms outside the
65-atom allowed selection exactly, preserve the bond graph, introduce no new
contacts or piercing identities, and retain the original 118 atomic contacts.
The accepted fitting trials reached their 800-iteration budget, while passing
the declared geometry checks; numerical optimizer convergence is not claimed.

The 30°/depth0.5/bp123 comparison exposes a **donor-coverage gap**: the implicated
linker has eight inserted bases (indices0–7). The pinned 30° canonical shard
has insert lengths1–3 and the supplementary150° shard has lengths1–5. Thus no
canonical donor was tried; its five-hit result is the unchanged native start,
not evidence that a matching donor failed. Native multistart clears all five
hits on its first perturbed start, with fixed atoms exact, no new contacts,
and maximum changed bond0.167815nm. Whole-model contacts decrease151→150.
Its full repair took10.136s. Longer-link donor coverage or the demonstrated
native fallback remains necessary for this domain.

HC2's reference-only audit isolates its two raw Clash markers. With posed
coordinates and the0.65nm/2nm predicate unchanged, suppressing Corner refitting
only in the artificial straight reference changes the marker count2→0.
For H24bp90/91 and H16bp90/91, native straight-reference separations were
2.924391/2.924945nm; without that refit both are0.601265nm. Posed separations
remain0.582240/0.634677nm. This supports a reference-construction artifact for
these two markers; it does not clear every marker in the full panel. Production
counts and geometry remain unchanged.

The frozen checkpoint is `qualification/context-v1/checkpoint-10pct.json`.
Remaining representative cases and ordinary-Corner controls continue under the
existing event timers. No candidate has been promoted.

## Main campaign complete

The requested inspection example is now published in the active workspace as
`Join Tests/T-shape_HC_120deg_pierce.nadoc`. It reproduces the 120°/depth1/bp111
case with zero piercing hits after Join and scaffold, then one after staples.
Publication and saved/reopened independent replay verified all seven commands;
the welcome/library API lists the file. Its 28 intentional Corner seam records
explain the 20.3358% forced-interhelix bond fraction; complete inspection found
no backbone edge above the existing 1.2-nm screening limit. The exact-design
review explicitly retains the known piercing for inspection, not simulation
approval. Review, native 3D evidence and publication proof are under
`.development-artifacts/hc120-piercing-example/`.

The first qualification result, HC2, is verified: both canonical-guided and
native-multistart variants reduce two ring hits to zero, retaining the existing
118 atomic contacts and two raw Clash-toggle markers. Both variants and baseline
independently regenerate with exactly zero coordinate difference. This result
is retained across the publication-priority interruption. Qualification adapter
v4 resumes identical verified cases and archives interrupted attempts before
retry; the remaining contexts are running, starting with HC1. No candidate
geometry has been promoted into production.

Terminal completion was received and acknowledged in
`acceleration-v2/watcher-ack-terminal-complete.json` with token
`63c4e7802353484d9927dad345ba1c57`. All 2,100 records are present: the 1,050
expanded cases, 210 supported native controls and 840 cheap native unsupported-angle
preflight records. The final scientific outcomes are **1,243 routed, 16 Join
rejections and one earlier routing timeout** across the 1,260 attempted cases.
The primary 1,050-case results and unresolved short-connector domains are unchanged.

All **210/210 supported native controls routed**. Every control matches its
expanded counterpart's raw Clash-toggle and piercing counts at each of the three
stages. The controls have zero piercing hits after Join and scaffold, then 215
hits in 70 cases after staples. Their raw Clash-toggle totals are 1,216 after
Join/scaffold and 1,185 after staples. This is complete count-level agreement;
it does not substitute for a same-frame coordinate comparison or approve the
remaining post-staple geometry. Exact comparisons and source hashes are retained
in `acceleration-v2/native-controls-complete.json`.

The accelerated revision completed its remaining **622 cases in 85.55 minutes**
(approximately 7.27 cases/minute), with a peak of 18 concurrent workers.
The original 16 construction rejections and one timeout are the only unresolved
pipeline outcomes; resource-failed attempts from v1 were retained and rerun
successfully. Scientific worker and geometry rules remained unchanged.

The requested native 120°/depth1/bp111 workspace example is next through the
shared validation lock, followed automatically by the queued 22-context isolated
repair qualification. HC2's demonstrated local repair, canonical starting-point
comparison, ordinary-Corner controls, straight-reference audit and the serial
routing retry remain pending review. The 11 short-connector construction errors
still need their underlying exception causes traced. Main campaign completion
does not close that follow-up work.

[Final expanded results](raw/hc-join-full-panel-checkpoint-terminal-complete.json)
and [final expanded case table](raw/hc-join-full-panel-checkpoint-terminal-complete.csv).

## Expanded sweep complete; native controls continuing

The accelerated 50%-time wake was received and acknowledged with token
`63c4e7802353484d9927dad345ba1c57`. Its sealed expanded-branch result covers
**all 1,050 requested combinations**: angles 30°–150° by 5°, all 21 attachment
phases and both depths. **1,033 applied and completed both routers; 16 Join
attempts were rejected; one applied case retains the earlier Autoscaffold
timeout.** All 1,034 applied states have independently verified authoring
histories. Every angle from 40° through 150° routed all 42 combinations except
the existing 80°/depth1/bp108 timeout. The 16 rejections remain the previously
documented 30°/35° short-connector cases, with no geometric impossibility claim.

![Complete expanded angle/phase map](figures/hc_join_expanded_panel_complete.png)

All 1,033 routed cases have zero piercing hits after Join and after Autoscaffold.
After Autostaple, **388 cases have 1,242 piercing hits** at Corner inserts or
the recorded seam neighborhood; no hit list is truncated. The remaining 645
routed cases have no piercing hits. Native raw Clash-toggle totals are 5,941
after Join/scaffold and 5,674 after staples. The pending straight-reference
audit remains necessary before interpreting the adjacent-base markers as new
physical defects; no detector definitions changed.

The supported native controls are still running. A separate, finite capture
contains **36/210 completed controls, all routed**, with identical clash and
piercing counts to their corresponding expanded-branch cases at each stage.
This is a summary-count comparison of independently recorded constructions,
not a coordinate-equivalence proof. Their current post-staple totals are 51
hits in 18 cases, and zero hits after Join or scaffold. The other 840 native
records are explicit unsupported-angle preflight rejections, not physical tests.

At wake delivery the revised run had completed 443 cases in 61.40 minutes,
approximately 7.2 cases/minute including startup. Seventeen workers were active,
the observed maximum was 18, and full memory PSI remained zero. The 412
completed expanded cases from v2 have median Join solve 18.882s, Apply 0.124s,
Autoscaffold 29.725s, Autostaple 0.309s, independent replay 28.796s and complete
worker wall time 131.641s. Median allocation wait is zero; maximum 20.024s.
These concurrent measurements remain separate from solo/four-worker timings.

The largest post-staple hit count is **22 at 140°, depth0.5, bp117 (phase12)**.
That context was absent from the original six-angle qualification sample, so
the queued selection now includes the global worst case at each depth,
deduplicated against the existing cases. The depth1 maximum (nine hits at
35°/bp125) was already selected. This adds exactly one case, for **22 total
qualification contexts**, retaining HC1/HC2, six ordinary-Corner controls and
the serial 80° routing retry. Frozen adapter v3 changes only selection; every
nonselection function body is AST-identical to v2. The original recipe and
adapter are retained. The new waiter is recorded in
`qualification/context-v1/launch-process-v5.json`; no active numerical worker
was interrupted. Fitting, geometry acceptance and production paths are unchanged.

The main sweep watcher remains armed for later deadlines and completion. The
repair qualification starts after the native controls release the shared lock;
HC2's demonstrated isolated repair remains unpromoted. Short-connector exception
tracing remains a separate pending diagnosis for the 11 construction rejections.

[Complete expanded results and timing groups](raw/hc-join-full-panel-checkpoint-acceleration-v2-50pct.json)
and [all 1,050 case rows](raw/hc-join-full-panel-checkpoint-acceleration-v2-50pct.csv).
Native-control comparison evidence is retained in
`acceleration-v2/native-controls-50pct.json`.

## Accelerated run: second timed checkpoint

The 25%-time wake was received and acknowledged under `acceleration-v2/` with
token `63c4e7802353484d9927dad345ba1c57`. The sealed snapshot contains
**851/1,050 combinations: 834 routed, the same 16 Join rejections and one
earlier routing timeout**. All 42 combinations at 115°, 120° and 125° have
now applied and routed; 130° is in progress. Native unsupported-angle records
are excluded from this count. The 835 applied states, including the earlier
routing-timeout case, have verified authoring histories.

All **213 completed v2 cases routed**; there are no new worker, memory-admission
or routing failures. At notification, 211 completions in 30.67 minutes give
approximately 6.9 cases/minute including startup. Sixteen workers were active,
the observed maximum was 17, and memory full PSI remained zero. V2 medians:
Join solve 17.353s, Apply 0.112s, Autoscaffold 29.311s, Autostaple 0.310s,
independent replay 28.032s, complete worker 126.223s. Median allocation wait
was 1.002s; the maximum remained 20.024s. These are concurrent timings.

The stage distinction persists across all 834 routed cases: **zero piercing
hits after Join or Autoscaffold; 879 hits in 299 cases after Autostaple**.
All reported hits are at Corner inserts or the recorded seam neighborhood,
and no list is truncated. Native raw Clash-toggle totals are 5,238 after Join
and scaffold, and 5,036 after staples; the pending straight-reference audit
still applies. These totals accumulate markers across different designs.

Read-only review of the 16 saved rejection previews gives a more specific
failure split. Eleven 30°/depth0.5 cases reject short-connector construction at
all nine attachment offsets from −4 through +4 bp. The exception handler
collapses coverage, polarity and contour-length failures into one message;
its exact underlying cause still requires diagnostic tracing. The other five
cases reach geometry validation, and **every implicated seam is a short
connector**, rather than a miter Corner seam. Their selected states have zero
native join atom-contact hits and pass the existing 0.2-nm covalent limit:

| Angle | Depth | Attachment bp | Remaining piercing hits | Maximum seam bond, nm |
|---|---:|---:|---:|---:|
| 30° | 0.5 | 112 | 4 | 0.192111 |
| 30° | 0.5 | 116 | 2 | 0.177226 |
| 30° | 0.5 | 117 | 3 | 0.163935 |
| 30° | 0.5 | 122 | 1 | 0.179939 |
| 35° | 0.5 | 111 | 3 | 0.170709 |

The native search stopped after 9–11 attempts because the configured short
offset/insert search was exhausted, not because it reached its 64-trial cap.
None of these records proves geometric impossibility. Exact implicated seams,
endpoints, source hashes and search stop reasons are retained in
`acceleration-v2/rejection-detail-25pct.json`. The rejection domain therefore
needs short-connector diagnosis alongside the post-routing Corner fitting work.
No construction, solver, detector or production geometry was changed in this review.

The main supervisor and watcher were verified alive once. The existing isolated
HC2/canonical/ordinary-Corner qualification remains queued on the shared lock;
the 50/75/100%-time events remain armed. HC2's demonstrated local repair remains
unpromoted.

[Sealed results and timing groups](raw/hc-join-full-panel-checkpoint-acceleration-v2-25pct.json)
and [all 851 case rows](raw/hc-join-full-panel-checkpoint-acceleration-v2-25pct.csv).

## Accelerated run: first timed checkpoint

The delivered 10%-time notification for `acceleration-v2` was acknowledged with
token `63c4e7802353484d9927dad345ba1c57` in its
`watcher-ack-expected-10-percent.json`. The finite evidence capture shortly
after delivery contains **721/1,050 requested combinations: 704 routed,
16 Join rejections and the same one earlier routing timeout**. This excludes
the 840 native unsupported-angle preflight records. All 42 combinations at
each angle from 40° through 110° routed, except the existing 80°/depth1/bp108
timeout; 115° is still in progress. Applied cases retain independently verified
authoring histories.

All **83 completed v2 cases routed**, with no new worker, resource-admission
or routing failures. At notification time, 80 cases had completed in 12.22
minutes, approximately 6.55 cases/minute including the startup ramp. Sixteen
workers remained active, memory full PSI was zero, and admission retained
the configured host reserve. Median v2 times across 83 completed cases:
Join solve 17.084s, Apply 0.112s, Autoscaffold 30.246s, Autostaple 0.307s,
independent replay 28.667s and complete worker wall time 127.592s.
Median allocation wait was 2.003s, maximum 20.024s. These loaded timings
are grouped separately from the four-worker and solo records; the case sets
differ, so they are not a controlled per-case speed comparison.

Among the 704 routed cases, Join and Autoscaffold each have **zero ring hits**.
After Autostaple, **244 cases have 707 ring hits**, all at Corner inserts or
within the recorded seam neighborhood; no ring list is truncated. Native raw
Clash-toggle totals across these cases are 4,598 after Join and after scaffold,
and 4,432 after staples. These are accumulated markers across designs, not
unique physical defects; the already queued straight-reference audit remains
necessary for the adjacent-base markers. Detector definitions are unchanged.

The supervisor and event watcher were confirmed alive once, and the existing
Corner qualification wrapper was confirmed waiting on the shared lock.
HC2's isolated two-hit repair remains unpromoted; canonical/ordinary-Corner
qualification is still queued. The next existing
25/50/75/100%-time events remain armed without periodic model polling.

[Saved checkpoint and grouped timings](raw/hc-join-full-panel-checkpoint-acceleration-v2-10pct.json)
and [all 721 case rows](raw/hc-join-full-panel-checkpoint-acceleration-v2-10pct.csv).

## User-authorized concurrency increase

The December 6 request to use the available machine capacity supersedes the
four-worker execution cap for this campaign. The host has 16 physical cores,
32 hardware threads and about 30.5 GiB RAM. Finished workers peaked at
1,034.4 MiB RSS. The initial four-worker supervisor was drained gracefully:
all four active cases finished, their scratch was removed, and all 1,446 existing
result records were hashed and retained. Its administrative `failed` status
records the intentional coordinator interruption, not a failed scientific case.

The resumed run uses `scripts/run_hc_join_panel_adaptive.py`, pinned as an
additional execution adapter in the frozen runtime. It starts eight workers,
raises its ceiling by four every 30 seconds up to 32, and admits only what
the measured memory headroom permits. Each active worker reserves its remaining
growth toward at least 1,152 MiB; observed larger completed peaks raise that
reservation. Admission retains 4 GiB host headroom, stays below a 22 GiB scope
budget, and pauses when full memory PSI avg10 reaches 1%. The separate scope
has a 24 GiB emergency maximum and 512 MiB swap allowance. The shared validation
lock and ordinary test limits are unchanged. Each case still has one numerical
thread; case concurrency provides the parallelism.

`acceleration-v1/` retains the initial resource plan, before/after result hashes,
per-case concurrency metadata and resource telemetry. Its first ramp reached
16 workers and exposed native memory-admission contention: concurrent atomistic
builds each forecast approximately 1.5 GiB of additional memory. The interactive
guard rejects immediately if those simultaneous reservations leave insufficient
room. Fourteen attempts encountered this resource rejection, including some
failures in the post-command geometry audit rather than in routing itself.
Their complete evidence is retained under `acceleration-v1/resource-retries/`;
these are not molecular rejection verdicts.

The active revision is **`acceleration-v2/`**. Its isolated worker adapter waits
for the unchanged native atomistic reservation to succeed, with a 900-second
upper wait bound. Rejected acquisitions hold no lease. Registry errors and other
guard failures still fail immediately; neither reservation amounts nor memory
thresholds are bypassed. Waiting time is recorded per case. All 14 affected
cases were queued for full-pipeline rerun with links to their archived attempts.
All 1,446 pre-acceleration results remain byte-identical. The scheduling checks
passed: four admission tests in 1.52 seconds and three waiting tests in 1.55 seconds.

Startup verification of v2: **16 completed, all routed**, including all 14
resource-failed retries. Thirteen completed cases waited for allocation admission,
89.1 seconds combined; none failed on resource admission. Sixteen case workers
were active, consuming about 14 CPU cores in a one-second sample. Host RAM use
was 19.46 GiB with 11.05 GiB available, and the scope recorded no memory-limit
hits or OOM events. `acceleration-v2/verification.json` retains the individual
retry outcomes, waits, resource sample and original-result hash check. Routing
completion still does not imply absence of post-Autostaple ring hits.

The frozen scientific worker, native command pipeline, solver limits and
geometry checks are unchanged. Timings from this
revision must be labeled separately from solo and four-worker measurements;
load-related routing timeouts remain candidates for the queued serial retry.

The former timer was superseded with a new event watcher for the remaining
622 cases, including the resource retries. Its initial estimate is 2.05 hours
from the second adaptive restart, using
the prior successful case p75, 14 workers and a 1.5 contention allowance.
New 10/25/50/75/100% timer deadlines refer to this remaining-work estimate;
the original checkpoint records remain intact. The Corner/canonical comparison
was requeued behind the resumed panel's shared lock. Its scientific scope and
pending HC2 repair qualification are unchanged.

## Second timed checkpoint: 474 decisions

At the expected 25%-time checkpoint (December 6, approximately 17:34 Denver),
**474/1,050 requested combinations are decided: 457 routed, 16 Join rejections,
and one routing timeout.** All applied states have independently verified
histories. All 42 combinations at each angle from40° through75° applied and
completed both routing commands. This is routing success, not a clean geometry
verdict: **171/457 routed cases have494 post-Autostaple ring hits**, all attributed
to Corner inserts or their endpoint neighborhood. None had ring hits after Join
or after Autoscaffold. The original16 Join rejections remain unchanged.

The new failure is80°, depth1, attachmentbp108 (phase3). Join applied, but
Autoscaffold's native optimizer reached its wall-time limit (HiGHS status13).
The command took38.429s including setup and retained the original joined design.
The subsequent staple command was attempted, but21 scaffold fragments remain;
this is explicitly excluded from fully routed geometry statistics. A serial
retry is queued; neither physical infeasibility nor a geometry defect is proved
by this timeout.

Concurrent-worker medians for the453 completed non-pilot cases: Join solve13.249s,
Apply0.071s, Autoscaffold24.607s, Autostaple0.273s. Separate independent replay
median23.792s. Slowest Join solve remains112.551s.

![Angle and phase checkpoint](figures/hc_join_phase_checkpoint_25pct.png)

[All474 case rows](raw/hc-join-full-panel-checkpoint-25pct.csv) and
[sealed checkpoint summary](raw/hc-join-full-panel-checkpoint-25pct.json).

The post-sweep comparison is queued behind the same validation lock at
`qualification/context-v1/`. It will retry routing failures serially, audit
HC2's straight-reference Corner re-fitting, and compare native starts with
canonical1HB sugar-frame starts and bounded multistart. The selected contexts
are HC1/HC2; the most pierced completed case at each depth for30/35/60/90/120/150°;
and six ordinary-Corner controls at30/90/150°, planes84/90, routed afterward.
Target chemistry, topology, bonds and rigid atoms remain fixed during fitting.
No new atom contacts or ring identities are allowed; independent regeneration
clears native caches and donor caches first. This batch has not run yet and is
not a production promotion. Its own progress/terminal watcher arms on start.

## First timed checkpoint: 195 decisions

At the expected 10%-time checkpoint (December 6, approximately 15:36 Denver),
195 of the requested 1,050 expanded-angle combinations had completed: **179
applied and routed; 16 rejected**. All 179 routed structures independently
replayed. No routing-command failure or worker exception occurred in this
snapshot. The 840 unsupported native-angle records are excluded from these
progress figures. Four workers remain active; timers and the original estimate
remain in place.

| Angle | Decided / 42 | Applied and routed | Rejected | Routed cases with post-staple ring hits |
|---|---:|---:|---:|---:|
| 30° | 42 | 27 | 15 | 9 |
| 35° | 42 | 41 | 1 | 28 |
| 40° | 42 | 42 | 0 | 14 |
| 45° | 42 | 42 | 0 | 15 |
| 50° | 24 | 24 | 0 | 13 |
| 90° pilot | 1 | 1 | 0 | 0 |
| 120° pilot | 1 | 1 | 0 | 1 |
| 150° pilot | 1 | 1 | 0 | 1 |

Every routed case had zero detected rings after Join and after Autoscaffold.
After Full Autostaple, **81/179 cases have 245 ring hits**, all attributed to
Corner inserts or their immediate endpoint neighborhood. Thus the post-sequence
and post-staple context, not just Join construction, needs qualification.

All 16 rejections are depth0.5. Eleven 30° cases report no compatible short
connection under the current 8-insert/±4-bp search; the catch combines polarity,
coverage and connector errors, so the precise lower-level cause remains to be
traced. Four more 30° cases and one 35° case reach geometry evaluation but retain
ring hits and, in some attempts, native Join atom contacts. These are bounded
search outcomes, not proofs of geometric impossibility or short-beam failures.

The 1,368 raw post-staple Clash markers include 947 pairs of adjacent bases on
one helix in the same direction. Both remaining HC2 markers likewise involve
bp90/91, reverse direction, on Helices24 and16 (0.582240/0.634677nm). HC2 has no
local deformation or nucleotide pose. A rigid cluster pose cannot alter these
intrahelix distances; the straight-reference path nevertheless re-executes
Corner projection. This is a specific reference-calculation concern to measure,
not authorization to suppress markers or change thresholds.

Concurrent-worker median command times (175 non-pilot cases): Join solve13.950s,
Apply0.071s, Autoscaffold24.366s, Autostaple0.244s. The slowest solve was112.551s.
Separate independent replay median23.413s; it is not included in command times.

[All 195 case rows](raw/hc-join-full-panel-checkpoint-10pct.csv) and
[sealed checkpoint summary](raw/hc-join-full-panel-checkpoint-10pct.json).
An isolated canonical-seed provider has been drafted to align existing 1HB
sugar frames as starting guesses while keeping the target chemistry and fixed
atoms. It has syntax validation only; fitting and ordinary-Corner qualification
are pending and will be serialized with the current campaign.

The user authorized isolated A/B tests for the expanded HC Join/Corner panel.
The execution record and frozen inputs are in
`.development-artifacts/hc-join-full-panel-20261206-v3/recipe.json`.
The exact dirty source, data and dependency versions are retained in `runtime/`
and `implementation.json`; `parallel-adapter.json` identifies the additional
bounded campaign supervisor. No authored part or assembly is published.

## Requested grid and construction

1,050 combinations: 25 beam intersection angles (30–150°, every 5°), 21
attachment stations (bp 105–125, all phases modulo 21), and depths 0.5/1.
Both beams use HC2's 14-helix cross-section, side face `hc-6`, end cap `end`,
and roll 0°. The crossbar is 224 bp and the stem 189 bp. Both lengths add
84 bp to HC2, preserving the 21-bp phase while providing more material at
acute intersections. This panel does not enumerate other cross-sections or
axial rolls.

Every geometrically admitted case follows the recorded public workflow:

1. Create the crossbar and extrude the separate stem; rename both clusters.
2. Select side cluster/face and end cluster/end, angle, depth, attachment bp.
3. Select the first compatible arrangement, solve, and apply Join.
4. Attempt seamed Autoscaffold.
5. Attempt Full Autostaple, including scaffold sequence assignment and nicks.
6. Reopen serialized authoring state and independently replay its actual history.

Clash-toggle and ring reports are retained after steps 3, 4 and 5. A failed
Join is a rejection before routing, not a successfully tested routed structure.
Routing failures, exceptions and unapplied cases remain explicit. Successful
Autostaple command completion does not prove every valid crossover was placed:
a separate replay observes its actual site-rejection branches without
instrumenting benchmark timings.

## Baseline and expanded construction tables

Native Join exposes 60°, 75°, 90°, 105° and 120°. Its other 840 combinations
receive explicit native request/lookup rejection records, not geometric
impossibility verdicts. The native supported 210 combinations are controls.

The isolated expanded branch exposes the existing complete canonical 1HB HC
construction library at all 25 angles. Its offsets, insert counts and fixed
anchors feed the unchanged native Join construction/fitting and validation.
All five existing angle shards are byte-identical to their production versions
(`existing-angle-table-equivalence.json` in the preparatory pilot). This is an
isolated command-provider experiment; recorded histories must replay under that
same provider. It is not authorization to install new production angle support.

Different construction trials may choose different native cuts/connectivity.
They are not mislabeled as same-topology atom comparisons. The separate HC2
piercing experiment fixes topology, chemistry, bonds, duplex anchors and every
atom outside native Corner movable membership.

## Defect definitions and timing

The historical reported clash count uses the campaign-era Clash toggle: posed O5′ bead distance
below 0.65 nm and straight-reference separation above 2 nm. Ring hits use the
same atomistic display model and intersection detector as the toggle. Counts
truncated at the display cap are marked. Exact sites/atoms/rings and viewer
helix labels accompany the numeric summaries.

Existing ordinary crossover heavy-atom contacts are accepted baseline geometry;
the diagnostic 0.08-nm contact count is not a new failure criterion. Local Corner
repair comparisons permit no newly introduced such contacts, but do not require
removing baseline contacts. No bond-angle quality cutoff is imposed.

Solo pilot timings are retained separately. The full campaign admits at most
four independent, single-numerical-thread workers under the shared validation
lock and existing 8-GiB scope. Admission reserves 1.5 GiB per worker, caps projected
usage at 6 GiB, and checks host headroom. Campaign timings are explicitly
concurrent and must not be presented as isolated UI latency.

The watcher uses filesystem/process events and estimated 10%, 25%, 50%, 75%,
100% deadlines, with one overdue event and immediate terminal notification.
`watcher.json` records arming/queue receipts. Queue acceptance alone is not
verified delivery; the originating agent must retain a matching acknowledgment.
Slow workers are not automatically killed.

## Pilot correction

The v2 pilot unnecessarily traced routing branches while measuring Autoscaffold;
this inflated its timing. Its completed results remain diagnostic observations,
and its partial run is explicitly superseded. The v3 worker measures normal
commands first, then traces a separate recorded Autostaple replay. The failed
v1 preparation attempted to use compact preview metadata, which omits original
construction receipts; no candidate was evaluated there. The successful
preparation pins the complete canonical 1HB construction library instead.

## Initial solo pilots

All four pilots used attachment bp 111 (phase 6), applied Join first, and completed
both public routing commands and independent process replay. Times below measure
the commands, excluding separate geometry audits, observation replay and history
replay. Final columns are the unchanged Clash-toggle measurements after staples.

| Angle | Depth | Solve + apply, s | Autoscaffold, s | Autostaple, s | Raw clashes | Ring hits |
|---|---:|---:|---:|---:|---:|---:|
| 30° | 1 | 35.886 | 24.865 | 0.309 | 4 | 0 |
| 90° | 0.5 | 11.081 | 23.921 | 0.273 | 10 | 0 |
| 120° | 1 | 12.161 | 24.281 | 0.298 | 2 | 1 |
| 150° | 1 | 12.802 | 18.973 | 0.260 | 7 | 3 |

The 120°/150° pilots had zero ring hits after Join and after scaffold routing;
their hits appeared after Full Autostaple. Some raw clash markers involve
adjacent bases on one helix. Their straight-reference calculation needs audit
before interpreting them as newly introduced steric defects. No detector or
threshold was changed to suppress these results.

The first full-campaign estimate is 13.04 hours, including supported native
controls and replay/audits. Initial timer deadlines, America/Denver:
10% December 6 15:35; 25% 17:33; 50% 20:48; 75% December 7 00:04;
100% 03:19. These are predictions, not measured completion promises.

## HC2 isolated piercing repair

The exact saved HC2 input was independently reconstructed twice through all
104 actual commands, including Join before Autoscaffold before Autostaple and
the subsequent manual routing. Source bytes and final authoring state match.

A deterministic multistart of the existing Corner component objective cleared
the two hits on its third trial (initial native start plus two perturbed starts).
Only the 65 native Corner-owned movable atoms were permitted to move; every
other atom stayed exactly fixed. Topology, sequence, atom identities and bond
graph were unchanged. Maximum displacement is 0.639234 nm and the largest
bond touching this moving component is 0.160002 nm. Whole-model ring hits
fall from 2 to 0. The existing 118 diagnostic ordinary atomic contacts remain
118, with no newly introduced contacts. Raw Clash-toggle markers remain 2.
Independent baseline and candidate coordinate differences are both exactly
0.0 nm, against the declared 1e-9-nm tolerance.

![HC2 current, candidate and displacement](figures/hc2_piercing_candidate.png)

The report retains every trial, exact atoms/bonds/rings, shared-frame coordinates
and the frozen implementation under `hc2-piercing/`. This establishes a local
repair candidate. Ordinary-Corner controls, reuse as a canonical starting
conformation, the other panel defect contexts and the straight-reference audit
remain necessary before proposing production promotion.
