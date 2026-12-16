# Scaffold routing across continued helices

Sweep from a selected blunt end extends the existing scaffold and staple chains
in each occupied footprint cell. The new segment has its own helix record and
lattice frame, but the bond joining consecutive bases is an ordinary backbone
connection. The renderer shows the same direction cone as within either segment.
Saving and loading the design must preserve this connection without introducing
a forced-ligation record. Newly added footprint cells have free strand ends at
the attachment plane.

Seamed and seamless autoscaffold operate on connected strand topology. A boundary
between helix records is not a free end when a strand continues across it. Both
routers must preserve those existing connections, including connections recorded
as forced ligations. Forced ligations keep their explicit junction records and
arc presentation; that presentation does not make their endpoints available for
new end turns.

For the `Sweep_test` 6→10 example, the six original duplexes cover bp 0–62 and
continue into six of the ten swept duplexes at bp 63. All twelve existing
scaffold/staple backbone bonds across 62/63 remain intact. Only the four new
duplexes have free ends there. Each routing mode should produce one scaffold
through the entire structure while leaving the staple strands unchanged.

Seamed routing uses interior double crossovers and local end turns. Seamless
routing uses only end turns and closes the path with one buried nick; it must not
introduce an interior double crossover to work around unequal track lengths.
Neither mode may extend or cap a segment's internal attachment boundary. A failed
attempt must retain the original design rather than apply a fragmented or damaged
route. Inserted-base or nonconsecutive forced junctions cannot be collapsed into
ordinary adjacent-base connections.

Continuity is established from authored strand-domain order and attachment or
junction records. Spatial proximity, a shared lattice coordinate, and visible
overlap alone do not create a connection. Routing and rendering must retain this
distinction when geometry is deformed or the design is reloaded.

Regression coverage includes backend continuation, loader, and routing checks;
frontend cone-versus-arc checks; and `frontend/e2e/sweep_scaffold.spec.js`, which
recreates the 6→10 example through the public API, runs both routing modes from
the menu, and checks the topology and rendered bonds before and after reload.

Seamed and matched end turns require at least 3 bp clearance from staple domains
on both helices. The router checks the final crossover position after applying
its existing bow convention and skips crowded sites in the outward search.
Matched far ends retain a common repeat translation; the translation advances
when necessary to keep the final left-side sites clear. Existing local extension
limits and rejection of occupied scaffold extensions still apply.

For continued tracks, automatic seamed routing tries closed local end turns if
its preferred matched-end candidate exceeds the local extension window. It
restarts from the structural seed and applies the same continuity, clearance,
closure and window checks to the fallback. An explicit matched-end request still
requires matched ends. Repeated routing measures the window from structural
ends, not previously extended scaffold caps. The Sweep/loadout regression is
covered by `tests/test_scaffold_continuation_fallback.py` and
`frontend/e2e/sweep_history.spec.js`.

## Closed scaffolds

An A-style Brace can close several paths at once. The Brace preview shows
the count. After Apply, an amber ⚠ marks each circular scaffold at its
sequence origin in the 3D viewport and the caDNAno path view. Markers can
overlap when viewed along a lattice axis. Rotate the model or zoom in to
inspect them. A staple that would close gets a nick at the brace midpoint.

**AutoScaffold → Seamed** can incorporate a circle into the main route.
If the usual miter clearance leaves a closed track disconnected, the router
considers reciprocal crossover pairs closer to the corners, starting with
the greatest available clearance. Both halves must clear the fitted ports
by more than three bp. End turns keep the usual clearance. AutoScaffold may
choose different sites from manual crossovers. A circle with no available
connection stays intact and marked. AutoStaple preserves scaffold topology.

To open a circle, use **Nick** on an ordinary backbone bond away from
the junctions. This produces one linear strand. The sequence rotates to
start at the new 5′ end and each base keeps its assignment. **Ligate** at
the same nick closes the scaffold again.

Native parts store an explicit `circular` flag on a closed scaffold. Its
domain order gives the sequence origin. The last and first bases share
an ordinary backbone bond on one helix. Adjacent ends on a linear strand
remain a nick. Brace history versions 1–3 replay their original midpoint
nicks. Version 4 records the closed scaffold IDs and staple nicks separately.
