---
name: project_autoscaffold_single_strand
description: ISSUE-8 autoscaffold single-strand rework — why crossover-merging fails and the validated decompose+2-opt-splice approach
metadata: 
  node_type: memory
  type: project
  originSessionId: e8eafa48-297e-4c65-8397-7de37a254477
---

# Single-scaffold routing

## Joined full Revolute — 2026-12-17

Seamed commands with a full ring and additional helices record connection
routing version 5. Disconnected clusters have independent end matching.
For an attached, integral lattice turn, periodic scaffold steps follow each
rim helix across the cut in its own polarity. The fitted bend stays fixed.
The reduced solver contracts actual directed intervals, matches free ends,
then merges cycles using reciprocal seams and verifies nucleotide constraints.
See `backend/core/revolute_track_router.py`, `docs/revolute.md` and
`tests/test_joined_revolute_scaffold.py`. Versions 1–4 retain the original
independent-ring requirement.

## Seamed Brace circles — 2026-12-15

Seamed commands on Brace parts with extra miter ports use connection routing
version 4. Versions 1–3 keep their original candidate graphs. When the usual
14 bp HC or 16 bp square margin isolates a closed track, the router can add
reciprocal seam candidates beyond the fitted intervals plus 3 bp. It uses
authored connections and ordinary tracks so manual crossover edits do not
hide a ring. End turns keep their full margins. Both 4×4 A examples and the
edited HC example route to one strand. See `tests/test_circular_scaffolds.py`.

## Phase-Aware honeycomb T joins — 2026-12-15

New Seamed commands on honeycomb designs with two miter ports on one
crossbar helix record `connection_routing: 3`. Versions 1 and 2 replay
unchanged. The track solver contracts ordinary runs and authored miter
connections, keeping the two crossbar arms separate. It chooses directed
end turns and reciprocal pairs, removes detached cycles, and retries
with a second pair per track only after the preferred model proves
infeasible. The expanded route must pass the nucleotide constraints.
An inconclusive search falls back to the original solver.

HC4 at 66.5°, bp 121, depth 2 reached the 30-second Seamed limit.
It now routes 42 tracks as one 11,047-nt scaffold with 20 reciprocal
pairs and 42 turns. Depths 0.5 and 1.5 retain all 11 and 3 prescribed
returns respectively. Seamless is infeasible at these three depths under
the existing end bounds. Depth 1 fails during Join because at most six
of seven required return pairs fit. See `tests/test_phase_join_track_router.py`.

## Connection-based scaffold graph — 2026-12-07

New Seamed/Seamless commands record `connection_routing: 1`. The solver pins both
explicit forced ligations and realized longitudinal backbone continuations from
`scaffold_connections`, protects their attachment ends, and counts actual free
track ends. Routing no longer needs a Corner/Join operation name to activate this
connected graph. Ordinary crossovers remain reroutable; touching coordinates alone
never create connectivity. Existing commands without this flag retain their prior
behavior and replay. Native history entry points, independent replay and final
connection/coverage invariants remain in use.

Nvidia n's former failure came from eight omitted ordinary backbone connections:
the Corner router ran before continuation routing and included only its eight
forced ligations. Both Seamed and Seamless now yield one covering scaffold while
retaining all16 connections. Native straight2×8 controls also pass both modes.
Focused checks:40 passed,2 local-fixture skips; one separate existing HC background
fixture fails on NumPy scalar JSON serialization without executing routing.
Evidence: `.development-artifacts/nvidia-connections-routing-20261207/`.
Published base Workspace `Nvidia v9.nadoc`: n is one Seamed scaffold, all16
connections retained, no occupied sites lost, all other strand contents unchanged.
Native end turns add204 scaffold sites (randomly filled only where undefined);
original positions agree within7.11e-15nm. Independent publication replay verifies
223 commands, one loadout, and physical references without recovery snapshots.
D remains eight scaffolds; the earlier unstarted v8 simulation is unchanged.
The older n/D refusal below is historical; it does not establish unroutability.

## Reference-scoped routing and Corner/Sweep continuity — 2026-12-07

Native Seamed/Seamless routing can operate on selected letters by temporarily
marking other complete strands as reference, then restoring all references.
The safety guard now checks exact reference-strand preservation and recognizes
forced bonds on unchanged references. Active bonds retain the same protection.
Attached Sweep continuity survives replacement of its path by a native Corner:
recognition requires both recorded operations, an actual incoming Corner frame,
matching source tracks, and an existing adjacent strand-domain transition. It
creates no junctions and changes no molecular positions.

Focused regression: `tests/test_corner_sweep_continuations.py`,
`tests/test_backbone_continuations.py`, `tests/test_routing_integrity.py`, and
`tests/test_reference_geometry.py`: 75 passed. NVIDIA v6 routing probes reduce
both I letters, V and A to one scaffold each. Native bounded Seamed/Seamless
attempts for n and D still refuse complete routes under retained-bond constraints.
These fixes do not imply arbitrary Corner networks are fully routable.

V7's complete history also exceeded the Corner workers' 16 MiB raw pickle
transfer limit (17,390,368 bytes). `corner_worker_payload` now uses lossless
compression for both projection and background workers. The wire cap is now
32 MiB (Nvidia v8 retained 26.2 MiB of compressed full history); serialization
and decompression remain independently bounded to 64 MiB. No history is stripped.
The exact v7 capture round-trips unchanged in 12,835,342 wire bytes. No history
is removed and no geometry algorithm changes. Nineteen focused codec and real
worker tests pass, including exact worker/local projection equality, malformed
frames, expansion limits, and cancellation cleanup.

## HC Join guarded preservation — 2026-12-06

Explicit approval after the A/B review promoted matching-anchor Corner reuse.
New native Seamed/Seamless HC Join commands record join_corner_preservation1 and
join_geometry_validation1. Sources rebuild from actual upstream commands; only
Corner-owned movable atoms can copy, with unchanged identities/links and rigid
anchors <=1e-9nm. Whole-model clashes/piercings and restored-atom bonds <=0.2nm
are checked before commit. Physical-reference donors are refused. Older commands
retain their original placement. Full/partial views use the same guarded atoms.
Historical-cursor routing is refused until Latest; unsafe requests retain exact
history and undo state. No geometry lock or phase constant changed.

All41 applied HC cases pass Seamed with one covering scaffold and independently
replayed histories; all8 former piercing failures recover. Seamless41/41 proves
infeasible under retained bonds/end-only turns/one-period bounds; errors identify
forced loops when possible. Unjoined HC6 beams remain positive controls for both
modes. Median Seamed command9.540s,max18.422s. Ordinary crossover long bonds and
legacy fitter roundoff sensitivity remain; no equilibrated-geometry claim.
See docs/performance/join_honeycomb_routing_preserved.md and its A/B review link.

## End-turn boundaries after oblique Join — 2026-12-05

New native Autoscaffold commands record corner_routing7. An end turn classified
against original material must remain at the final occupied boundary: choosing
it forbids farther occupied sites on either directed arm. This fixes105°/bp15/
depth1 T-shape3, where original end turns at98/101 became unpaired interior
crossovers after extension to103. Do not waive final reciprocal-pair/seam-cap
checks. Keep the constraint in preference-relaxation fallback too. Versions0–6
retain their original replay path. Seamed and seamless native commands on the
reproduced case give one scaffold on all32 helices, preserve every Join seam and
replay. Regression: tests/test_scaffold_end_turn_bounds.py and test_join_oblique.py;
ISSUE-331. No changes to molecular placement or phase constants.

## End to side after extrusion — 2026-12-05

Autoscaffold runs after Join. Native Corner-style Join seams are now discovered
from the recorded bridge seed, then pinned as directed connections by the
existing Corner-aware router. Both seamed and seamless modes must preserve
all occupied sites, forced records, staple paths and poses while producing one
scaffold across the connected beams. Old commands keep their explicit recorded
connection selection. T-shape3 was rebuilt with two automatic named extrusion
clusters, Join-owned placement, then one seamless scaffold through all 32
helices. See `tests/test_join_after_extrusion.py` and `docs/cluster_join.md`.

## Full Revolute spans — 2026-12-02

Revolute creates unrouted precursors and geometry only. Recorded Autoscaffold
commands carry `revolute_periodic: 1`: after the existing seamed/matched router,
`revolute_scaffold.bind_scaffold_caps` checks equal lattice-periodic scaffold
spans on each full Revolute and binds its scoped Bend window/curvature to those
caps. The radius adjustment is previewed before mutation in the shared NADOC Cancel/Proceed dialog (3D and cadnano). Proceed is pinned to the preview revision and routing seed; Cancel leaves history unchanged. Autostaple separately offers Yes/No seam staples, recording an independent `route-for-polymerization` row scoped with `revolute_only: true`.
Staple strands and loop/skip marks remain unchanged. Before connection routing v5, full rings required an
independent routing group and matched ends; seamless routing is refused for
that intent. Partial arcs and ordinary designs retain existing behavior.
Full Autostaple, Route for Polymerization and Add Loops/Skips remain separate
recorded operations with unchanged algorithms. Older scaffold commands without
the flag retain their original deformation behavior. See `docs/revolute.md`
and `tests/test_revolute_routing.py`, including independent replay and history seek.

## Topic navigation and current boundaries

Reorganized October 17, 2026. Read the retained contracts here, then only the
matching detail below. Dated results and old handoffs are not new verification
or authorization; current user instructions and `CLAUDE.md` take precedence.

## End-turn staple clearance — 2026-11-03

Continuation follow-up: editing `test.nadoc`'s last Sweep point to `(8,38,36)`
shortens its tracks from 232 to 221 bp. Automatic matched ends demanded 22–26 bp
of far extension on eight tracks, exceeding the existing 21-bp honeycomb window.
Automatic seamed routing now retries the existing closed local end-turn route
from fresh input when its first candidate exceeds that window. Explicit matched
requests still refuse; all continuity, single-scaffold, junction, seam, clearance
and window checks remain. Windows are measured against the existing structural
reset, so prior route caps cannot ratchet the allowance on repeated routing.
Regression: `tests/test_scaffold_continuation_fallback.py` includes new-loadout
history edit, unchanged Main, guarded publication/reopen/replay, explicit matched
refusal and idempotence. Implementation is in the November3 integration worktree.

Seamed/matched candidate selection checks the final normalized crossover site on
both helices against `MIN_SSDNA_MARGIN`. A near candidate that moves too close
when normalized to bow-right is skipped for the next outward legal site. Far-end
translation reserves clearance after the existing left-partner adjustment and
advances the common repeat period if a pair is still obstructed. Local/bounded
searches likewise filter by staple clearance within their existing end windows.
Crossover tables, nick rules, continuation bounds and transaction guards remain
unchanged. Regression: `tests/test_scaffold_end_clearance.py` (recorded same-cell
extrusion/Sweep, independent replay, and far-face alignment cases).

## Continued helices — 2026-10-08

User-confirmed contract: Sweep from a blunt end preserves the existing duplex
backbone across the segment boundary. In `Sweep_test` all six source tracks
continue through bp 62/63; only the four added tracks have ends there. Both modes
must route one scaffold while retaining all twelve scaffold/staple interface
bonds, including bonds explicitly recorded as forced ligations. See
[`docs/scaffold_routing.md`](../docs/scaffold_routing.md).

`backbone_continuations.py` recognizes authored connections from strand order and
sweep attachment/forced-ligation provenance. The loader no longer invents forced
ligations for ordinary sweep joins. `scaffold_continuations.py` contracts connected
segments into a temporary routing view, then restores the original helix IDs,
frames, deformations, staple strands and forced-ligation records. Reroute/reset
operates on that view, so it cannot drop the internal connections. A nick on the
scaffold does not erase track continuity established by the complementary strand.

Heterogeneous tracks use `scaffold_face_paths.py`: seamed end-turn pairs share both
free faces; seamless traversal pairs the actual outgoing free face. Seamed routing
uses local end turns rather than applying one matched translation to unequal
lengths. The adapter rejects lost connections, fragmentation, excessive extension,
invalid junctions, missing buried closure, or seams in a seamless result.
Nonconsecutive or inserted-base forced junctions are not flattened into ordinary
backbone. Integration coverage: `tests/test_scaffold_continuations.py`.

## Routing integrity update — 2026-09-22

R1–R9 regressions are covered by `tests/test_routing_integrity.py`. Public seamed,
bounded, matched, and seamless routes are transactional: an occupied extension or
invalid direction rejects the candidate without changing the design or feature history.
Reset now acts only when an automatic-route marker exists, preserves disjoint scaffold
coverage, and declines to rebuild mixed stapled/unstapled paths or explicitly manual
scaffold crossovers. Forced ligations still bypass reset; routing additionally protects
their directed backbone edges and original records, including extra bases and periodic
seam metadata. Assigned scaffold sequence follows nucleotide identity through reset and
routing (including insertions/deletions); newly added material receives `N`.
The older “staples are the design” statement below is limited by these protections.
See `docs/audits/topology_conversion_20260922/routing_resolution.md` for verification
and the remaining conversion findings, which were not changed in this work.

<a id="-issue-9-fixed-2026-07-13--autoscaffold-is-now-idempotent-backendcorescaffold_resetpy"></a>
- [✅ ISSUE-9 FIXED 2026-07-13 — autoscaffold is now idempotent (`backend/core/scaffold_reset.py`)](details/project_autoscaffold_single_strand/01-issue-9-fixed-2026-07-13--autoscaffold-is-now-idempotent-backend.md#-issue-9-fixed-2026-07-13--autoscaffold-is-now-idempotent-backendcorescaffold_resetpy)

- [✅ ISSUE-9 FIXED 2026-07-13 — autoscaffold is now idempotent (`backend/core/scaffold_reset.py`) — continued detail](details/project_autoscaffold_single_strand/02-issue-9-fixed-2026-07-13--autoscaffold-is-now-idempotent-backend.md)

- [✅ ISSUE-9 FIXED 2026-07-13 — autoscaffold is now idempotent (`backend/core/scaffold_reset.py`) — continued detail](details/project_autoscaffold_single_strand/03-issue-9-fixed-2026-07-13--autoscaffold-is-now-idempotent-backend.md)

Nvidia v9 actual-app check: face-on cylinder view visible; empty/offscreen/restored
controls pass, one n scaffold in live state, no JS errors, source bytes unchanged.
Temporary review session removed and absence verified. Full-view attempt ended
early; detailed representation is not claimed as verified by this check.
