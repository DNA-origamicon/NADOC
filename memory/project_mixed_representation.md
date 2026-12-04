
# Mixed Representation — per-region representation for a single structure

## Multi-overlay state comparison parity (2026-12-04)

Each overlay layer now has the same read-only loadout, feature-log position and
assembly-instance selectors as multi-view. It uses the existing preview source;
no editor branch or authored geometry is changed. Highlight differences compares
layer 1 against all other layers, using the shared displacement limit, spinner,
cooperative cancellation, residue markers and cached GPU/filter data. Disabling
highlighting removes its controls and overlays; switching sources cancels stale
work. Broadcast capture waits for pending comparisons. The standard viewport
camera/controls remain the camera for every overlay layer.

Highlights render in a final pass above all representation layers, with layer
separation preserved and opacity independent of representation sliders. Source
selectors reset when the document changes, including while overlays are closed.
Initializing the simulation signature on activation avoids an unnecessary second
geometry rebuild when the first comparison control changes. Unselected live
simulation overlays retain their existing refresh behavior; selected histories
and difference previews show authored geometry.

Validation: 20 focused frontend tests passed. The real G-clef browser comparison
reduced 335,501 moved sites to 3,017 at 8.845 nm, and magenta pixels from 4,460 to
456, with no slider-triggered preview requests and an unchanged source hash.
Removing the redundant rebuild reduced initial preparation from 161 to 99 seconds
in isolated headless runs. Final end-to-end filtering took 12 seconds in the
software renderer; initial geometry loading remains expensive. These timings are
not desktop GPU latency promises. Four final browser checks passed (overlay and
multi-view history/assembly, G-clef overlay, existing navigation/interoperability),
as did all 29 isolated smoke tests. Temporary roots and Playwright outputs were
verified removed. Repository lint retains five unrelated existing errors.
`main.js` adds one source-factory wiring line.

## Multi-view displacement limit and cancellable filtering (2026-12-04)

Highlight differences now mounts a **Difference limit** slider (nm, minimum
0.001 nm, range extended to the measured maximum), plus an accessible spinning
calculation indicator. Disabling highlighting removes both controls and overlays.
Slider changes cancel obsolete work and debounce the latest value; source changes,
closing multi-view and disposal also cancel. Prepared comparisons retain canonical
geometry and GPU buffers. Raising the limit changes a shader uniform, with early
vertex clipping; exact atom/landmark counts use binary searches in cached sorted
blocks. Preparation yields between bounded batches. Presentation/export waits for
the active comparison calculation instead of capturing incomplete highlights.

Markers now show the maximum displacement per nucleotide/protein residue, avoiding
hundreds of thousands of overlapping atomic markers while retaining every atomic
measurement in the counts. Added/removed geometry and changed bonds remain visible
at all limits, as stated in the legend. No alignment or molecular changes occur.
Slider changes and toggling back on with unchanged pane states do not refetch
comparison previews. Initial full geometry preparation remains expensive.

Validation: 20 focused frontend tests passed, including cancellation, latest-input
handling, resource disposal, GPU-buffer reuse, residue maxima and exact multi-block
counts. The branch/history/assembly browser flow passed. The real workstation
`G-clef - p8064.nadoc` was read without modification in an isolated browser:
8.845 nm reduced 335,501 changed sites to 3,017 and magenta pixels from 4,365 to
406, with zero extra preview requests. Initial preview/comparison preparation was
76.5 seconds; the final headless end-to-end filter update was 5.6 seconds versus
27.9 seconds before marker/index optimizations. These are software-rendered browser
measurements, not desktop GPU latency promises. The first beads-based run timed
out during geometry loading; the final hull-based check passed and verified the
source file hash unchanged. A test initialization race was also corrected.
Scratch roots and Playwright outputs were removed after each run. Repository lint
still reports five unrelated pre-existing errors. The isolated smoke gate passed
all 29 tests; its workspace/project stores, caches and Playwright output were
removed and verified absent. `main.js` LOC delta: 0.

## Multi-view navigation and geometric differences (2026-12-04)

Multi-view and the standard viewport now share `viewer/navigation_controls.js`:
Multiscale, Trackball and Turntable factories, mouse bindings, sensitivity settings,
Shift acceleration and lens-normalized pan. Panes follow live orbit-mode changes,
copy the viewport lens, update Trackball each frame and resize its screen bounds.
Header controls are outside the navigation surface. Selected historical states
supply their own world-space axis segments to the same Multiscale zoom law.

The sidebar's **Highlight differences** checkbox requests representation-independent
native nucleotide/atom geometry through the read-only preview route. Comparisons
use molecular identities in the common coordinate frame, with a 0.001 nm positional
tolerance; no alignment or molecular edit is performed. Magenta marks moved sites
and displacement lines; cyan marks sites unique to the pane; amber shows absent
counterpart sites and changed atomistic bonds. Sphere extents and protein coating
sites are included. Display representation/color alone does not create differences.
For three/four panes, each is compared with pane 1 (whose overlay combines pairs).
Counts describe sampled geometric sites, including atoms and nucleotide landmarks,
not a count of unique nucleotides. Failed projections report unavailability instead
of claiming equality. Overlays own and dispose their resources separately.

Validation: 33 focused frontend tests and 6 backend tests passed. Both browser
flows passed with real right-drag orbit/wheel zoom, live mode switching, unchanged
left-drag camera, loadout/history differences, identical states in different
representations, toggle cleanup and assembly-instance comparison. No active branch
or assembly changed. Test caches were removed and verified absent. Changed Python
files pass lint; the whole-repository gate still reports the same five unrelated
errors. `main.js` LOC delta for this follow-up: +1 (orbit-mode getter wiring), +3
including the earlier comparison-source wiring. The final isolated smoke gate
passed all 29 tests; its workspace, project revision stores, caches and browser
output were removed and independently checked absent.

## Multi-view branch and history comparisons (2026-12-04)

Each viewport pane now selects a loadout and a feature-log cutoff (current,
latest, before-first, or a named row). Assembly panes can select the assembly log
or a particular instance's part loadout/history. The read-only `/multi-view/options`
and `/multi-view/preview` routes reuse native branch decoding/history navigation;
they never install a branch, advance a revision, write a file, or author a feature.
Private display scenes use the existing assembly visualization renderer, including
an identity rendering adapter for standalone parts. Complete source histories are
retained; missing branches/history fail explicitly. Stale previews are discarded,
failed panes remain blank with an error, and document changes reset selections.
Comparison selection is session-only. Arbitrary feature suppression still belongs
to the ordinary feature editor/loadout workflow; comparison itself is read-only.

Focused validation: 14 frontend tests, 5 backend tests, and both multi-view browser
flows passed (native meshes, before-first empty state, atomistic rendering, loadout
independence, assembly ownership, layout/navigation and overlay interoperability).
The first combined browser run was invalidated by a development reload; the fixed
source rerun passed both tests with isolated caches and one worker. Workspace test
artifacts and temporary browser caches were checked absent after teardown.
`main.js` LOC delta: +2 (import and factory injection). Changed backend files pass
lint; the repository-wide lint gate reports five unrelated pre-existing errors.
The isolated smoke gate passed all 29 tests; its workspace, project stores,
caches and browser output were removed and verified absent.

## Topic navigation and current boundaries

Reorganized October 17, 2026. Read the retained contracts here, then only the
matching detail below. Dated results and old handoffs are not new verification
or authorization; current user instructions and `CLAUDE.md` take precedence.

Status: **SHIPPED — PATH A COMPLETE** (probe-verified 2026-07-28). **Rank: P2 as of 2026-08-01**
(was P1). The renderer coverage holes that made it P1 — deformed/curved cylinders, impostor
beads, binding cylinders — are CLOSED, and the suspected photo-export bug was found and fixed
(photo mode dropped the per-instance alpha patch entirely). What is left is the un-guarded
photo-mode/override interaction, per-region extra bases, a test gap, and in-app verification —
real, but none of them silently wrong geometry.

## Atomistic base contacts (2026-11-14)

Representation Options has a session checkbox for cyan hydrogen-bond and amber
base-stacking dashed overlays. The common atomistic renderer automatically shows
contacts involving a single selected base in Ball & Stick / Stick. Clearing or
broadening selection restores the checkbox preference. Geometry detection is a
separate pure module; it reads named standard-base atoms, live instance positions,
and visibility, without molecular edits. Coordinate updates recompute contacts;
unchanged state reuses the overlay. See [criteria and limits](../docs/base_interactions.md).
Cross-renderer contacts and the assembly shared GPU batch are not covered by this
common-renderer overlay. `main.js` LOC delta 0.
Validation: 10,628 frontend tests passed (one skipped); 97 final focused tests
passed; the read-only sequenced-duplex browser regression passed and its Stick
close-up was inspected. Lint passed. Smoke: 22 passed, two skipped, two failures
matching ISSUE-180 (Honeycomb/Square request capture). Test-owned workspace files,
project stores, credentials and Playwright output were removed and checked after
teardown. The pre-existing legacy fixture project history (f16cfa15…) was preserved;
the smoke fixture load updated its history, so it is not disposable test scratch.
Evidence: `.development-artifacts/base-interactions-{vitest,focused,browser,smoke,lint}.log`
and `.development-artifacts/base-interactions-review.png`. MV-69 retains the
real-pointer/subjective dense-view review debt.


## Strand-layer Close Session correction (2026-11-12)

Visibility-controller subscribers run before the independent display owner.
On document clear they request a repaint with `currentDesign === null`, while
strand layers still exist. `paint` previously dereferenced that cleared design,
throwing before the display cleanup subscriber and remaining session reset ran.
It now skips repainting without a document; the same synchronous store update
then disposes the layers and their motion hooks. Regression coverage reproduces
this subscriber ordering and exercises F7 → F4 → Close Session on the existing
`workspace/2hb_1xT.nadoc`, intercepting saves and checking unchanged source bytes.

## Strand Full view-motion correction (2026-11-12)

The independent strand Full/Beads layer now follows the native live instance
transforms before scene buffer upload. The F7 → F4 round trip previously left
that layer at its construction positions during expanded-spacing and unfold
animation, while hidden native beads and selection glow moved correctly.
`strand_display_motion.js` binds by nucleotide/copy and crossover identity,
retains local colors/alpha, copies slab and connector transforms as well as
beads, and rebinds on a native renderer rebuild. Shared scene hooks are released
when the local layer is removed. No topology or saved molecular coordinates change.
Regression: `frontend/e2e/strand_representation_motion.spec.js` reads the existing
2hb example without saving, exercises X/U in both directions and F7/F4 while
unfolded, compares live bead/slab matrices, checks local recoloring and restoration,
and verifies that the source file is unchanged. The pre-fix expansion mismatch was
1.190785 nm; the fixed test passes at a 1e-5 matrix-element tolerance. Expanded
viewport pixels were also inspected. No production view/camera defaults changed.
Validation: both real-browser strand regressions passed; the full frontend suite
passed 10,383 tests (one skipped, 925 files). `main.js` LOC delta 0.
Smoke: 22 passed, two skipped; the previously failing Square-lattice request
capture check still fails. Lint passed; browser/test-workspace cleanup verified.
Evidence: `.development-artifacts/strand-motion-validation.json`.

## Strand-local hotkeys (2026-11-11)

Selected-strand View/sidebar representation actions and F-keys now persist `strand_ids`
plus local `coloring` instead of expanding the selection into duplex-column
segments. Independent display layers use the selected strand's nucleotides;
complementary strands and shared domain axes retain their display. Repeated
F-key presses serialize saves and cycle the selected strands' supported colors,
including when the global representation already matches. Local atom colors
remain visible under strand selection; finer selection highlights still apply.
Existing explicit domain/cluster segment overrides retain duplex semantics.
Global representation changes without a selection still clear all overrides.
The oxDNA owned-archive schema retains these display-only fields unchanged.
Browser regression: `frontend/e2e/strand_representation_hotkeys.spec.js` verifies
local F7 coloring, native partner visibility and an unchanged source file.
Frontend full run: 10,379 passed, one skipped; final affected checks: 270 passed.
Backend affected checks: 158 passed. Final FAST run: 20,763 passed, 90 skipped,
one capture-timeout failure (four tests in that file passed on isolated retry).
The aggregate 199 s runtime guard remains over its 90 s backstop, with zero
per-test violators; no guards or classifications changed. FULL remains deferred.
Smoke: 22 passed, two skipped; Square-lattice request-capture check also fails
alone. Cleanup verified. Logs: `.development-artifacts/strand-representation-*`.
`main.js` LOC delta 0.

## Zoom volume entry list (2026-11-10)

Zoom Volumes now owns a scrollable list of independent entries. Add captures the
current part or assembly selection; each row can rename, replace its selected
entities, change representation/coloring/opacity, toggle its inset and outline,
or delete itself. Inset options retain position, size, connector lines and nearby
structure/transparency controls. Master power/eye controls affect all entries.
View and zoom volume rows share icons, list bounds, input styling and control layout.
After integrating upstream `84227195`, every inset also owns its +/− camera zoom
(1.25× steps, clamped to ±8). Zoom survives representation rebuilds and does not
change other insets, the main camera, or selection bounds. Submodel-box events
create/update one dedicated entry; they never retarget the entire list. Upstream
trajectory synchronization is retained inside each entry.
One lazy WebGL renderer serves separate entry canvases; deleting an entry aborts
its build and removes its scene helpers and frame callback.
Zoom definitions now persist as display-only `zoom_volumes` in parts and assemblies,
including stable IDs, targets, inset settings and `zoom_step`. Serial compact metadata
writes retain the newest edit across stale full-document responses. Document switching
restores saved definitions. Keyframe selectors continue to reference stable volume IDs;
preview/playback visibility overrides do not change the saved lens or working visibility.
Insets live under the viewport so fullscreen presentation includes them. Editor GIF/WebM
and photo frame sessions composite fresh inset renders after awaiting builds, using the
same saved magnification and live trajectory geometry. This adds no authoring features.
Persistence/export validation: 10,290 frontend tests passed, one skipped (904 files);
85 focused backend checks passed. The backend selector chose FULL for shared models;
that broad sweep remains deferred. Browser preview/presentation/export-composition
and independent-entry/rapid-zoom workflows passed. Smoke: 22 passed, two skipped,
known assembly scaffold-mesh setup timeout. Cleanup verified; `main.js` LOC delta 0.
Evidence: `.development-artifacts/zoom-volume-persistence/validation.json`.

Validation after the pull: 10,261 frontend tests passed, one skipped; 15 focused
checks and the real-browser multi-entry workflow passed, including rendered
magnification, limits, all four corners and independent zoom settings. Lint passed.
Smoke repeated the two pre-pull setup/progress failures (21 passed, two skipped).
Cleanup and compact results: `.development-artifacts/zoom-volume-pull/validation.json`.

Zoom interaction follow-up (2026-11-14): each card has a persistent **Highlight
selected elements** toggle. Its cyan overlay follows live positions independently
of the editing selection and is disposed with the entry. The size slider is replaced
by eight inset edge/corner handles; width and height persist separately, with legacy
`size` restored as a square. Opposite edges stay anchored, dimensions are bounded
to the viewport, and focused handles support arrow keys (Shift for larger steps).
Export composition uses the rectangular dimensions too. No molecular state changes.
Validation: 14 focused tests, 10,496 frontend tests passed (one skipped), and the
real-browser highlight/independent edge-and-corner resize workflow passed twice.
Inspected the rendered rectangular inset; main-view pixels change with the highlight.
Smoke: 22 passed, two skipped, existing Honeycomb/Square New Part request checks
failed. Lint passed; `main.js` LOC delta 0. Evidence logs:
`.development-artifacts/zoom-interaction-*`.

## Explicit presentation checkpoints (2026-11-06)

**Save to feature log** at the top of View Volumes records the complete volume list,
including bounds, rotation, representation, coloring, opacity, enablement and outline
visibility. Ordinary edits retain their existing autosave behavior. Parts and assemblies
use `view-volumes-state`; the **Annotations and view volumes** history filter defaults
off. Seeking and animation pins restore the latest saved volume configuration, empty
before its first checkpoint. Playback overrides are transient and restore on stop.
The matching annotation action records its own channel independently.

## Multi-view / multi-overlay crash (2026-11-09)

Reproduced on existing `workspace/duplex.nadoc`: recursive scene cloning left
`Box3Helper.box` undefined, so framing and rendering threw `isEmpty` and stopped
the animation loop. The shared comparison copier now copies box state, excludes
TransformControls before cloning, and retains helper-owned child references
without duplicating ArrowHelper geometry. Geometry/material copies remain isolated.
Split-view fitting now accounts for the narrowest pane's aspect/FOV; both modes
pass CSS-pixel viewport/scissor dimensions to Three.js (which applies pixel ratio).

Read-only browser regression: `frontend/e2e/duplex_comparison.spec.js`; verified
2/3/4 panes, overlay switching, Full selection and closing at 2x display scaling,
with no page errors. Inspected screenshots show the entire duplex in both split
panes and aligned overlay layers. Optional `NADOC_COMPARISON_REVIEW=1` holds
temporary screenshots for inspection; the standard reporter removes them.
No saved structures were created or changed. Verified cleanup of reports,
test credentials, playback scratch and session artifacts. Focused unit tests: 19 passed.
Final `just test-frontend`: 881 files passed; 10,170 tests passed, 1 skipped.

Presentation follow-up: `frontend/e2e/duplex_overlay_share.spec.js` passed against
a real loopback presentation host and separate guest browser. Verified Full +
Cylinder layers, opacity/separation, guest orbit, live change to three layers
(including mrDNA Fine), and disabling overlay on the same invitation. Guest pixels
were inspected; no page errors. Sharing-focused unit tests: 32 passed. This checks
local presentation transport/rendering, not external DNS/Funnel connectivity.
Build `frontend/dist` before this test: the bridge replaces hosts whose viewer
build differs. Wait for Start to finish before opening the guest invitation.
The first setup attempts exposed that build mismatch, an initial `/scene` observer
filter that missed requests without queries, and an early invitation-open race;
the final regression corrects those test setup issues. No production sharing
code changes were needed. Test host, credentials, captures and temporary build
were cleaned; no design files were authored or modified.

## Crossover extras in view volumes (2026-10-16)

Full and Beads volume layers now build the shared crossover-extra meshes alongside
helix geometry (`view_volume_extras.js`). Previously the native extras yielded to
the volume's column mask, while its independent CG layer omitted their replacement.
The same layer builder serves assembly volumes. Full shows beads, slabs and rods;
Beads shows the backbone beads/connectors. Both endpoints must belong to the layer,
matching the existing crossover visibility policy. Local colors, opacity, cluster
alpha and hidden/reference endpoints are applied to the independent meshes.
Cylinders still omit individual residues by design. VDW, Ball & Stick, Stick and
Surface already retain extra atoms via their source-column metadata.
Validation: 52 focused tests pass. Full frontend suite: 7,961 passed, 1 skipped,
6 failures in unchanged viewer disposal (`_savedInner` is undefined). The browser
regression is retained in `frontend/e2e/view_volume_extras.spec.js`, but its run
was blocked before rendering by the persistent placement-integrity review gate.
**Not verified in app**; pixel/representation-matrix assertions have not executed.
Logs: `.development-artifacts/volume-extras/`. This change covers spatial view
volumes; legacy per-domain overrides and physical headset verification are separate.

## Independent volume display (2026-09-24)

Each volume persists its own `coloring` scheme (legacy records default to strand).
The card offers schemes supported by the selected representation. Dedicated CG,
atomistic and surface layers preserve independent coloring/opacity even when
volumes overlap; global coloring changes do not override them. Native CG yields
inside their column footprint. Membership falls back to current display geometry
when coarse global LOD has no backbone instances.
Skipped columns have no nucleotide positions, but domain cylinders still span
them. Volume membership supplies display-only samples interpolated from the
surrounding live column centers, preventing one-bp cylinder remnants inside heavy
volumes (reproduced on `3x6SQ_norm_skips`, h_XY_0_1:38, h_XY_2_1:29, h_XY_2_0:27).

Hull Prism opens the enabled volume's projected box/hexagonal outline along the
camera ray, so even an entirely enclosed volume remains visible. The mask follows
rotation, works in shared snapshots (package v6 / `hull-cutouts-v1`), and disappears
when the volume is disabled. Multi-overlay starts with the current representation;
additional default layers use cylinders. Validation and limitations are recorded
in `docs/audits/view_volume_display_20260924.md`.

<a id="assembly-visualization-2026-09-27"></a>
- [Assembly visualization (2026-09-27)](details/project_mixed_representation/01-assembly-visualization-2026-09-27.md#assembly-visualization-2026-09-27)

## Presentation surface policy and cancellation (2026-10-01)

Detail Surface is unavailable while the editor presents; Quick Surface remains
available. The menu/sidebar and surface transports enforce the ephemeral sharing
state. Leaving a heavy representation cancels outstanding surface transports and
cooperatively cancels backend work at a surface checkpoint. Cancel is exposed in
the surface progress popup and cancels the pending surface batch. Generation checks
prevent old heavy responses from restoring an obsolete selection, including
assembly instance responses; unneeded global atom downloads abort on switch-off.
Pinned region/volume atom consumers retain their shared load. See
`project_public_sharing.md` for validation and the native-call cancellation limit.

<a id="sharing-display-state-2026-09-24"></a>
- [Sharing display state (2026-09-24)](details/project_mixed_representation/02-sharing-display-state-2026-09-24.md#sharing-display-state-2026-09-24)

<a id="spatial-view-volumes-path-b-shipped-2026-09-01"></a>
- [Spatial View Volumes (Path B, shipped 2026-09-01)](details/project_mixed_representation/02-sharing-display-state-2026-09-24.md#spatial-view-volumes-path-b-shipped-2026-09-01)

<a id="bug-global-cylinders--region-override-2026-06-02--fixed"></a>
- [BUG: global-cylinders + region override (2026-06-02) — fixed](details/project_mixed_representation/02-sharing-display-state-2026-09-24.md#bug-global-cylinders--region-override-2026-06-02--fixed)

<a id="overhang--bridge-as-independent-per-region-reps-2026-06-02"></a>
- [Overhang + bridge as independent per-region reps (2026-06-02)](details/project_mixed_representation/02-sharing-display-state-2026-09-24.md#overhang--bridge-as-independent-per-region-reps-2026-06-02)

<a id="linker-bridge-cylinder-selectable-2026-06-02"></a>
- [Linker bridge cylinder selectable (2026-06-02)](details/project_mixed_representation/02-sharing-display-state-2026-09-24.md#linker-bridge-cylinder-selectable-2026-06-02)

<a id="region-selection-unified-through-_handlebeadhit-2026-06-02"></a>
- [Region selection unified through _handleBeadHit (2026-06-02)](details/project_mixed_representation/03-region-selection-unified-through-_handlebeadhit-2026-06-02.md#region-selection-unified-through-_handlebeadhit-2026-06-02)

<a id="rep-menu-flyout-submenu--non-standard-elements-2026-06-02"></a>
- [Rep menu: flyout submenu + non-standard elements (2026-06-02)](details/project_mixed_representation/03-region-selection-unified-through-_handlebeadhit-2026-06-02.md#rep-menu-flyout-submenu--non-standard-elements-2026-06-02)

<a id="surface--atomistic-as-per-region-reps-2026-06-02"></a>
- [Surface + atomistic as per-region reps (2026-06-02)](details/project_mixed_representation/03-region-selection-unified-through-_handlebeadhit-2026-06-02.md#surface--atomistic-as-per-region-reps-2026-06-02)

<a id="per-domain-cylinder-conversion--cylinder-aware-selection-2026-06-02"></a>
- [Per-domain cylinder conversion + cylinder-aware selection (2026-06-02)](details/project_mixed_representation/03-region-selection-unified-through-_handlebeadhit-2026-06-02.md#per-domain-cylinder-conversion--cylinder-aware-selection-2026-06-02)

<a id="pivot-to-column-based-resolution-2026-06-02--fixes-two-bugs"></a>
- [PIVOT to column-based resolution (2026-06-02) — fixes two bugs](details/project_mixed_representation/03-region-selection-unified-through-_handlebeadhit-2026-06-02.md#pivot-to-column-based-resolution-2026-06-02--fixes-two-bugs)

<a id="progress-2026-06-02"></a>
- [Progress (2026-06-02)](details/project_mixed_representation/04-progress-2026-06-02.md#progress-2026-06-02)

<a id="original-plan-below"></a>
- [Original plan below](details/project_mixed_representation/04-progress-2026-06-02.md#original-plan-below)

<a id="goal--use-case"></a>
- [Goal / use case](details/project_mixed_representation/04-progress-2026-06-02.md#goal--use-case)

## Decisions locked (2026-06-02, with user)

- A selectors: **strand(s)** and **cluster(s)**. (Not helix/domain in first cut.)
- Override rep palette: **cylinders** and **full beads+slabs** only. (No hull/atomistic/surface
  in overrides yet — those stay global-only for now.)
- Base layer = the existing global representation. Overrides sit on top.
- A before B, but **the keystone below is mandatory in A** so B drops in.

<a id="todays-constraint-why-this-is-new-capability"></a>
- [Today's constraint (why this is new capability)](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#todays-constraint-why-this-is-new-capability)

<a id="keystone-the-decision-that-makes-b-free"></a>
- [KEYSTONE (the decision that makes B free)](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#keystone-the-decision-that-makes-b-free)

<a id="architecture"></a>
- [Architecture](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#architecture)

<a id="1-data-model-saved-display-state-never-mutates-topology"></a>
- [1. Data model (saved display state, never mutates topology)](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#1-data-model-saved-display-state-never-mutates-topology)

<a id="2-resolution-pure-function-the-reusable-core"></a>
- [2. Resolution (pure function, the reusable core)](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#2-resolution-pure-function-the-reusable-core)

<a id="3-segmentation"></a>
- [3. Segmentation](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#3-segmentation)

<a id="4-rendering"></a>
- [4. Rendering](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#4-rendering)

<a id="5-ui"></a>
- [5. UI](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#5-ui)

<a id="required-touch-point--photo-mode"></a>
- [Required touch point — photo mode](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#required-touch-point--photo-mode)

<a id="suggested-implementation-order"></a>
- [Suggested implementation order](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#suggested-implementation-order)

<a id="test-points"></a>
- [Test points](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#test-points)

<a id="open-questions--gotchas"></a>
- [Open questions / gotchas](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#open-questions--gotchas)

<a id="related"></a>
- [Related](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#related)

<a id="per-region-axis-lines--crossover-arcs-follow-the-rep-shipped-2026-06-02"></a>
- [Per-region AXIS LINES + CROSSOVER ARCS follow the rep (shipped 2026-06-02)](details/project_mixed_representation/05-todays-constraint-why-this-is-new-capability.md#per-region-axis-lines--crossover-arcs-follow-the-rep-shipped-2026-06-02)

## Open items (rewritten 2026-07-28 against a codebase probe — this is the live list)

**Rank: P1.** Feature ships; these are the holes. Ordered worst-first.

> **2026-08-01 — item 6 (extra-base beads) is now half-closed.** They are still not *per-region*,
> but they are no longer invisible to the alpha/colour channel: `design_renderer` gained
> `_applyXoverClusterAlpha()` (lazy `installInstanceAlpha` on the three xover meshes) and a
> `'cluster'` branch in `_applyXoverColoring`. Wiring per-*region* overrides through the same two
> functions is now a small job rather than a new mechanism.
>
> **2026-08-01 — items 3, 4 and 5 are DONE.** They were fixed alongside per-cluster opacity,
> which rides the same `instanceAlpha` channel, so one fix served both features:
> - **3 (deformed/curved cylinders)** — the deform cross-fade owned `material.opacity`
>   absolutely, so any per-domain factor was clobbered on the next lerp frame. It is now a
>   compositor (`_fadeCurvedTube` stores the cross-fade base, `_refreshCurvedAlpha` re-applies
>   it against the current factors). `_curvedDomainCylData` / `_curvedOvhgCylData` and the tube
>   meshes' `userData` gained `domainIndex` + `bp_lo`/`bp_hi`, and `_effCol`/`_cylRepVis` were
>   hoisted to closure scope so the curved path uses the SAME column test as the straight one.
>   **Per-region overrides now reach deformed geometry.**
> - **4 (impostor beads)** — `iSpheres`/`iFluoros` are no longer skipped. The alpha patch is
>   composed inside `makeImpostorPhongMaterial` rather than assigned over it (an assignment
>   would have wiped the billboard patch); opt-in via `enableImpostorInstanceAlpha`.
> - **5 (`iLinkerBindingCylinders`)** — had no instance→domain array at all; `_bindingCylData`
>   now exists and the mesh is installed + written. Still not *column*-driven ("dsDNA only for
>   now" stands), but it fades with its cluster.
>
> The three absolute writers were also collapsed into one compositor: reference ghosting ×
> override visibility × cluster opacity multiply into one attribute, so a fourth factor is a new
> term rather than a fourth sweep that clobbers the other three. See `.claude/rules/rendering.md`
> for the full contract. **Remaining: items 2, 6, 7, 8** — photo mode still does not read
> `representation_overrides` (2), extra bases are not per-region though they now take cluster
> colour/alpha (6), `representation_overrides.js` still has no direct vitest (7), and no
> real-mouse-click verification (8).

- [Open items (rewritten 2026-07-28 against a codebase probe — this is the live list) — continued detail](details/project_mixed_representation/06-open-items-rewritten-2026-07-28-against-a-codebase-probe--this-is.md)

<a id="view-volume-interaction-contract-2026-09-01"></a>
- [View volume interaction contract (2026-09-01)](details/project_mixed_representation/06-open-items-rewritten-2026-07-28-against-a-codebase-probe--this-is.md#view-volume-interaction-contract-2026-09-01)
