# Edit in assembly context

Right-click an instance in the viewport or parts list and choose **Edit in
assembly context**. NADOC switches to ordinary part tools in place,
with an isolated part document and the resident assembly meshes retained. There
is no page navigation, document close, Welcome screen or assembly reconstruction.
The camera and assembly frame change together to preserve the part's screen
position. The compact banner names the edited part; its tooltip identifies the
assembly, selected occurrence and shared-instance count. The feature sidebar
and cadnano editor belong exclusively to that part document.

The pencil button retains **Edit in separate tab**. The same option appears
immediately below **Edit in assembly context** in the right-click menu. It opens
an isolated ordinary part editor without a faded assembly backdrop, preserving
the source's native feature history. Autosave and Save retain a full native draft
in this browser's IndexedDB without rebuilding the assembly while editing.
**Update all parts**, centered at the top of the assembly viewport, appears only
when existing parts in that assembly have unapplied saved changes. It applies all
pending drafts for this assembly and refreshes the viewport once. Each standalone
draft updates its selected occurrence, preserving the separate-tab workflow's
scope; context mode has the shared-source policy described below.

While the originating assembly tab remains open, closing a part editor also
applies that editor's latest completed autosave and rebuilds the assembly. This
uses the editor window's closed state, not an asynchronous unload save; reloads
and background tabs do not trigger publication. With autosave disabled, Save
must retain the draft first. Edits not yet saved when a tab closes are not claimed
as saved. If the assembly tab is closed too, retained drafts remain available via
Update all parts after reopening the same assembly document in this browser.

Updates validate the assembly identity and original source before publication.
Conflicting source edits or failed requests leave the draft retained for retry;
reopening its part editor restores the pending draft. Applying one saved revision
never discards edits autosaved during the update. Native part histories and the
recorded assembly source replacement remain independently replayable.

Each parts-list entry starts as a compact line with a disclosure arrow, instance
name, and bordered Hide/Show, Edit in separate tab, Duplicate and Remove buttons.
Expand an entry to see its connectors and independent Representation and Coloring
controls. Expansion is remembered per assembly/instance with sidebar preferences.
Coloring defaults to **Follow assembly**; explicit per-instance choices survive
global coloring changes, native save/reopen, and feature-history seeking. Unsupported
color modes are disabled for the selected representation; a retained incompatible
choice uses that representation's normal fallback while displayed.

The part menu includes Full, Beads, Cylinders, Hull Prism, VDW / Space-fill,
Ball & Stick, Stick, Quick Surface and Detailed Surface. mrDNA Coarse, mrDNA Fine
and oxDNA are listed as **part tab only**, matching the existing simulation-input
renderer limitation. Assembly loading preserves saved instance representations
instead of resetting every part to Cylinders. Shared-source copies with different
colors or atomistic/surface families use separate display buffers; geometry and
source-part history remain unchanged.

Assembly selection highlights a part without activating Move/Rotate. Start that
tool explicitly when you want to change a placement.

The selected occurrence anchors the view. Part tools operate in the original
part coordinates; the surrounding assembly is displayed through the inverse
instance placement. **Assembly opacity** changes only the surrounding assembly's
display. Measurements remain in the ordinary Dimensions tools.

**Save** updates the source and every occurrence of that source in the current
assembly. **Save & return** also ends the session. File-backed sources
are saved through ordinary part persistence; embedded sources remain embedded
and all instances of their shared design identity update. Other assemblies retain
their pinned source revisions. Use a separate source part when an occurrence
must differ. Save As is deferred until leaving context to avoid changing source
ownership implicitly.

**Discard** leaves source and assembly unchanged since
the last explicit Save. The isolated draft remains available to the backend's
ordinary document recovery. An ended context cannot write through to the source.
If the server restarts and the context session expires, its stale URL is replaced
with the original document URL and NADOC returns to normal Welcome startup. An
optional **Open draft** notification leads to recovery of any retained draft as a
normal part; it does not guess or recreate a write relationship to the source.
The recovery action does not promise that an in-memory draft survived a restart. Browser reload can resume a still-live context.

## Process and ownership

Every edit uses the normal part authoring and recording commands. Recorded
features carry `assembly_context` provenance: assembly identity/revision,
selected occurrence, source revision hashes, posed transforms and legacy display
overrides of context instances. Changed feature inputs receive the current
context; earlier contexts are retained. These are visual authoring records,
not assembly construction commands or geometric inputs. Ordinary independent
part replay does not require a live assembly. Missing legacy provenance is not
repaired or certified by entering context.

Source updates use one native `assembly-replace-sources` command with the full
ordered target list and edited part content, inside one assembly undo boundary.
The command preserves earlier assembly rows and the complete part history,
and resolves affected mates once after all replacements. Part
undo/redo remains part-specific. Assembly undo restores its references and does
not overwrite the source file. End resizing now participates in connector-change
detection so assembly mate resolution follows changed endpoints.

The context snapshot stays fixed during editing. Source-file and assembly
changes are checked before publication; conflicts retain the draft. Save-and-exit
blocks simultaneous part writes until publication ends, including cadnano writes.
Source and assembly files are separate writes. A failure after partial publication
is reported explicitly; the retained session permits retrying Save. Discard does
not roll back an already completed source write. The retained source history and
assembly history are independently replay-tested.

## Initial scope

No associative “up to this neighbor” references, context-refresh command, or
legacy instance-internal pose migration is introduced. A selected instance with
legacy internal overrides is refused rather than silently baking its displayed
pose into a source definition. File sources must exist inside the workspace and
match the assembly's pinned revision; sources sharing an identity must agree on
the revision. A stale source must be reconciled explicitly before entry.

ISSUE-23's completed whole-instance playback remains intact. Part-owned named
states and their assembly-animation playback contract remain follow-up work;
this editing mode alone does not implement those animation channels.

## Validation

Focused backend tests cover shared-source publication, conflicts, discard,
concurrent-write exclusion, undo, serialization and independent replay.
Frontend tests cover transformed view coordinates, retained scene buffers and
shader hooks, stable sidebar widths, passive selection, document isolation,
entry failures and save routing. `assembly_edit_context.spec.js` exercises the
real two-step extrusion editor, a cadnano edit, shared-instance update and return.
Run that browser flow with the isolated launcher:

```sh
NADOC_HISTORY_E2E_CONTEXT=1 just validate-safe uv run python scripts/run_deformation_history_e2e.py
```

The continuity regression checks unchanged resident mesh identities, no document
reset or Welcome display, and the selected point's screen position. On the local
headless test run, entry took 0.84 s for the rotated-part workflow and 0.52–0.68 s
for three entries with four cylinder instances of a 20-helix × 210-bp part.
A Full-detail stress variant submitted 6.7 million triangles/frame and exceeded
two seconds in software rendering; these bounded measurements do not guarantee
the target for every representation, machine or assembly size.

Save & Return keeps Library listing and disk-accounting refreshes in their local
loading indicators; neither opens the global Working popup. Shared-source changes
now use one recorded batch replacement and one atomic publication,
without encoding unused HTTP responses for each occurrence. Regression coverage holds
a Library scan open while a resized part saves and both instances update (0.35 s).
A four-cylinder-instance, 20-helix × 210-bp source returned in 1.46 s after a strand
name edit and 0.33–0.35 s without further edits, measured through rendered readiness.
Production files, slower storage, and larger or more complex edits need separate
qualification; a fast UI return never substitutes for confirmed source publication.


Initial BigO qualification (December 5, 2026), before optimization, did **not**
meet the original two-second target.
With cylinder display and a native strand-name edit, two monomers took 7.28 s
(2.67 s save request), ten took 35.62 s (19.93 s save request), and thirty did
not finish the edited save before the run was stopped after more than four minutes.
The unedited thirty-monomer return alone took 36.21 s: 7.87 s saving and 18.79 s
fetching the assembly. These are headless single-trial observations, not percentiles;
rendering varied substantially. The 30-monomer input is 137.28 MB, including
134.39 MB of feature JSON and thirty prior source replacements; the 2/10 inputs
are 10/37 KB with two features. Instance count and history size are confounded.
That implementation copied/recorded the assembly per shared occurrence and
serialized/fetched the full history on return. These measurements are retained
as the pre-optimization baseline.

Reproduce one size per fresh server/revision store (2, 10 or 30):

```sh
NADOC_HISTORY_E2E_BIGO_CONTEXT=1 NADOC_BIGO_CONTEXT_COUNT=10 just validate-safe uv run python scripts/run_deformation_history_e2e.py
```

The benchmark copies existing inputs byte-for-byte into launcher-owned scratch,
uses native display/edit/save routes, checks original hashes, and cleans scratch
in the launcher finally. Reusing a server while restoring the source file causes
branch divergence, so the harness requires a single size per run. Local compact
results and timing logs are under `.development-artifacts/bigo-context-benchmark/`.

## Optimized Save & Return

The revised target is **10 seconds for the 30-mer**. The optimized browser run
completed its recorded strand-name edit in **7.39 seconds**, including **4.22
seconds** for the save request. Unchanged return took **4.67 seconds**, and
unchanged return after the edit took **4.48 seconds**. These are individual
headless cylinder-display measurements on the same existing 137 MB input; they
do not establish a percentile or guarantee all geometry edits within ten seconds.

Publication builds one native batch history entry, reuses the independently
captured parent, checks for conflicts again at publication, and saves the complete
assembly atomically. The return payload carries only appended history rows; the
browser reattaches its exact resident prefix. No authoring history is discarded.
Shared pinned sources and connector keys are reused within their valid scope.
Inactive volume/animation panels avoid hashing the entire assembly history.

The part editor can hand its existing local geometry back to the assembly when
the backend confirms the exact draft revision being saved. Document/source
changes invalidate the cache; instance pose overrides, reference strands, or an
unconfirmed revision use the normal geometry request. Name-only acknowledgements
advance the browser revision only when they follow its current revision directly.
Saving remains synchronous with publication; the faster return does not defer
a source or assembly write.

The optimized size comparison used a fresh isolated server for each input:

| Monomers | Edited return | Save request | First unchanged return | Unchanged after edit |
|---|---:|---:|---:|---:|
| 2 | 2.66 s | 1.80 s | 7.84 s | 1.13 s |
| 10 | 4.15 s | 2.35 s | 9.28 s | 2.18 s |
| 30 | 7.39 s | 4.22 s | 4.67 s | 4.48 s |

Initial unchanged returns show additional browser/display work and do not scale
monotonically with instance count. The 2/10 inputs also begin with legacy file
references, whereas the 30-mer already has pinned revisions and much larger
history. Do not treat this as a controlled count-only scaling curve. Exact
requests, input hashes, and all three modes are retained in
`.development-artifacts/bigo-context-benchmark/optimized-results.json`.

Final optimization validation: 42 focused backend tests, 37 frontend tests,
three context browser regressions, all three BigO size benchmarks, and 29 smoke
checks passed. Native resize/cadnano return completed in 0.59 s in the small
rotated-instance fixture. Original BigO input hashes remained unchanged and
owned scratch directories were removed. Lint retains five unrelated pre-existing
findings, with no new findings. This optimization leaves `main.js` unchanged.
