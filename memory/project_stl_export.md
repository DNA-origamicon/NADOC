# STL export (3D printing) — shipped 2026-05-27

Export the **surface representation** as a binary STL for 3D printing.
Export → 3D Printing → Surface (STL).

## Current print pipeline (December 2026)

Export → 3D Printing offers STL and multi-colour 3MF for the active part
or assembly. Both downloads use `backend/api/routes_export_3dprint.py`.
The client sends `assembly=true` in the assembly host. Part exports use
`_design_for_export`. Assembly exports resolve visible instances with the
display overrides, remove reference strands, transform local atoms into
assembly world space, and scope strand IDs by instance. The print path
does not convert periodic seam strands into extensions. Assembly-level
physical linker domains are projected separately. Virtual scaffold
guides, joint graphics and other annotations are excluded.

For simulations with displayed nucleotide positions the print popup defaults to the view captured
when it opened. Original design selects the existing native path. A POST to
`/design/export/print/{format}/visualized` sends the captured nucleotide
positions and available particle and protein transforms. The server rebuilds
the printable surface on the active part or renderer-owned external design
snapshot without reloading a job.
Complete oxDNA orientations use the oxDNA display builder. Position-only
frames (including typical RMSF averages) use deformed helix centerlines.
This exports a molecular envelope, excluding viewport annotations, solvent,
and sites absent from the displayed design topology. An assembly can use a
simulation when the renderer owns an external job design snapshot. The native
assembly remains available separately.

3MF offers a map when the viewer supplies keyed scalar data and bounds.
The displayed colormap is sampled across equal bands with clamped extremes.
Unmapped material shares filament 1 by default and can be reassigned.
The filament and small-region controls work for scalar and semantic colors.
STL contains the reconstructed surface only.

- `backend/core/print_scene.py` gathers the all-atom model with visible proteins
  and insertion-loop display geometry enabled, including crossover inserts,
  forced-ligation inserts and supported thiol/biotin linkers. Visible gold
  and quantum dot bodies use half the authored diameter. Coating protein
  placements compose the instance, particle and tetramer transforms.
- `print_surface.py` stamps atomic envelopes and uninflated particle bodies
  into a shared volume before morphological closing. Mixed models still
  use a dense grid, so wide bounds and small grid spacing can be expensive.
  `print_particles.py` directly tessellates disjoint bare spheres without
  allocating the space between them. Their exact poles and equators need
  no Taubin smoothing. For a mixed model, track the grid edges that actually
  cross the original spherical core. After smoothing, project those vertices
  onto the authored radius, including both sides of a shared 3MF wall.
  The union stays connected at the attachment without an internal shell.
- The pre-export dialog for either format offers **Thicken ssDNA and other
  thin connections**. It starts unchecked with a 1 mm target. The query
  parameter `min_thickness_mm` defaults to zero and must be smaller than
  `target_mm`. The value describes the full width at final print scale.
  `print_repair.reinforce` estimates local clearance using tiled Euclidean
  distance transforms. It adds material around thin ridges outside the
  thick bulk, pads the grid, preserves its world coordinates and recalculates
  for changes to the fit. General detection is geometric. Independently stamp
  the recorded thiol and biotin linker bonds, including their DNA ends, since
  bulk exclusion near a particle can mask the entire neck. A recorded spacer
  without atomistic chemistry uses its surface site and terminal oxygen as a
  print-only support. Do not bridge failed biotin fits. Use a two-voxel
  minimum stamping radius on these paths when reinforcement is enabled.
  This can exceed the selected width and may fuse nearby features. Direct
  bare spheres stay unchanged. Voxel sampling and smoothing make the width
  approximate.
- Every print uses classic marching cubes to separate diagonal foreground
  contacts at binary saddles. `verify_manifold` checks finite and unique
  output positions, nondegenerate triangles, two opposite incident faces
  per edge and one closed fan per vertex. The exporter retries without
  smoothing if needed and returns HTTP 422 if validation still fails.
  Checks apply to the STL or each individual 3MF material. They do not
  test arbitrary triangle self-intersections or inter-material tolerances.
- `X-NADOC-Print` reports face-connected voxel components before smoothing
  (or direct sphere count), edge validation, model warnings and a
  spherical-opening thickness screen at the requested width (0.4 mm when
  disabled). Sampling coarser than half the width leaves it unresolved.
  Check the slicer preview for support and wall thickness.
### Multicolour printing

- The 3MF popup queries `GET /design/export/3mf/options` with the same
  assembly selection as export. It derives available categories from the
  actual atom model and visible cores. This adds an atom build when opening
  the dialog. Export rebuilds and checks the assignments against the current
  categories before meshing. No source geometry or strand colours are edited.
- `frontend/src/ui/print_colors.js` compiles Structural, Functional, Material,
  Conjugation, DNA architecture and Custom schemes into a zero-based slot
  map. Functional is suggested for particles or proteins. Other designs
  start with Structural staple map colouring. Four slots are initially
  available. Changing the scheme or filament count regenerates assignments.
  Each colour swatch edits all categories sharing that slot.
- `color_plan` is a JSON query parameter with `slots`, `palette`,
  `staple_sets` and `island_mm3`. Requests without a plan retain the
  original structural grouping. `backend/core/print_colors.py` classifies
  overhangs, extensions, loops, inserts, unpaired and paired strand regions,
  chemical linkers, proteins, coatings, gold and quantum dots. Core labels
  take precedence over nearby atoms. Reinforced voxels follow the nearest
  molecular atom. Each used filament becomes a named 3MF material and
  a closed mesh. Slicer hardware slot mapping remains slicer-dependent.
- Optional cleanup merges small face-connected colour regions below the
  selected printed volume (initially 0.5 mm³) into the material sharing the
  most voxel faces. Air and disconnected islands without a material neighbour
  stay untouched. The estimate uses the combined surface scale before final
  per-colour welded smoothing. Both formats fit the final longest dimension.
- Coverage includes `tests/test_print_colors.py`, `tests/test_print_repair.py`,
  `tests/test_print_surface.py`, the original STL and 3MF tests,
  `print_colors.test.js`, `export_menu.test.js` and `e2e/print_export.spec.js`.

## Original implementation notes (historical)

- New module `backend/core/stl_export.py`:
  - `auto_scale(mesh, target_mm=200.0)` — scale so longest bbox dim = target_mm.
  - `export_stl(mesh, scale, name)` — vectorized binary STL via packed numpy
    structured dtype (itemsize == 50). Per-face normals from winding; global
    signed-volume flip as orientation safety net.
- Route `GET /design/export/stl?grid_spacing&probe_radius&target_mm` in
  `backend/api/crud.py` (right before `export_pdb_file`). 422 if empty surface;
  404 if no design (`_design_for_export`).
- Frontend: `exportSurfaceStl()` in `api/client.js` (blob-download pattern,
  mirrors `exportSequenceCsv`); button in `index.html`; handler in `main.js`
  next to PDB/PSF handlers.

## Decisions
- Auto-fit longest dimension to **200 mm** (consumer printer bed).
- **Monochrome** single STL (standard STL carries no color). Strand colors dropped.
- **Auto-inflate +30% over the displayed surface** (`radius_inflate=1.30` →
  `compute_surface(radius_scale=1.2 × 1.30 = 1.56)`) — thin features fatten and
  fuse into printable solids. Display surface unchanged (`radius_scale=1.2`).
- **Auto-smooth** with Taubin 15 iters (λ=0.5, μ=-0.53) → halves adjacent-face
  facet roughness (~0.177 → 0.088 on a 6HB-42 test). Closedness preserved.
  Lives in `surface.py::smooth_mesh` (general SurfaceMesh op).
- **Display surface uses the same defaults** (2026-05-27 follow-up): the three
  display routes — `/design/surface`, `/design/features/surface-batch` (animation
  pre-bake), `/assembly/instances/{id}/surface-geometry` — now default to
  `radius_inflate=1.30, smooth=15`, so the on-screen surface visually matches the
  STL export and the marching-cubes faceting that motivated this work is gone.
  `compute_surface`'s library default stays `radius_scale=1.2` (no change to the
  low-level API); the new defaults live at the route layer only. Cost: surface
  compute +17-19% wall time (one-time, cached client-side): +40 ms on a 6HB-42
  (~250 ms total), +525 ms on a 24HB-126 (~3.6 s total). Triangle count +7-12%
  → negligible render impact. Pass `radius_inflate=1.0&smooth=0` on any of those
  routes to recover the raw molecular surface.

## Historical surface tests
The shared display surface can have four-face saddle edges. The December
print pipeline resolves these at extraction and checks each output mesh.

## Tests
`tests/test_stl_export.py` — binary layout, unit normals, closedness (no holes,
junctions bounded), auto_scale fit, empty-mesh → 84-byte 0-triangle STL.

## Multi-color 3MF export — shipped 2026-06-02
File menu → "Export Surface 3MF (multi-color print)", alongside the STL item.
**4 groups: scaffold + 3 map-colored staple sets** (see coloring section below).
- New module `backend/core/threemf_export.py`:
  - `scaffold_staple_colored_groups(mesh, design, n_staple_colors=3)` →
    `(face_group, names, colors, stats)`. THIS is what the route uses. Group 0 =
    scaffold; groups 1..k = staple sets A..C. Colors: #29B6F6 scaffold, then
    #FF6B6B / #6BCB77 / #FFD93D (red/green/yellow). `stats` = n_staples,
    conflicts, per-set counts. `n_staple_colors` clamped to 1..3.
  - `scaffold_staple_groups(mesh, design)` → simple 2-group (scaffold/staples)
    by per-face majority vote. KEPT as a building block / unit-tested, but the
    route no longer calls it.
  - `export_3mf(mesh, face_group, names, colors, scale, name)` → zipped 3MF.
    Handles an arbitrary number of groups (loops `len(names)`; emits only
    non-empty groups).
  - Reuses `auto_scale` + `_signed_volume` from `stl_export` (same nm→mm fit +
    global orientation flip).

### Staple map-coloring (the "no two nearby staples share a color" feature)
- **Adjacency = surface-region border, not 3D proximity.** Two staples are
  adjacent iff some surface **mesh edge** joins a vertex of one to a vertex of
  the other — i.e. their colored regions *touch on the printed part*.
  `_staple_adjacency(faces, vert_code)` builds the unique staple-index pairs
  (vert_code: -1 scaffold, -2 unassigned, ≥0 staple index).
- **Coloring** = `_color_staples(n, pairs, k=3)`: largest-degree-first greedy,
  each node takes the color used by the fewest already-colored neighbors, ties
  → globally least-used color (keeps the 3 sets balanced). Returns
  `(color_per_staple, conflicts)`.
- **3 colors can't always succeed** (four-color theorem: a map on a surface can
  need 4). `conflicts` counts the unavoidable same-color borders that remain;
  reported in response header `X-NADOC-Coloring` and surfaced in the success
  toast. 6hb_test (8 staples) → 1 conflict, which is expected, not a bug.
- Unassigned vertices (empty strand id) are lumped into staple set A.
- `compute_staple_coloring(mesh, design, k)` → `(strand_to_group, names, colors,
  stats)`. Colors ALL staple strands in the design (group 1..k); scaffold = 0.
  Adjacency from surface edges; staples never on the surface are isolated nodes
  that just balance the sets. THIS is what the manifold route uses.
- `scaffold_staple_colored_groups` is now a thin wrapper over
  `compute_staple_coloring` that builds a per-FACE group label (used by the old
  single-mesh split path + tests, not the route).
- **Encoding decision (important):** uses the Materials & Properties extension —
  one `<object>` per color group, each with a default `<base>` material,
  gathered as `<component>`s of one assembly object (shared coordinate frame).
  Read by ALL slicers. Did NOT use per-triangle `mmu_segmentation`/`paint_color`
  — slicer-specific and PrusaSlicer ignores them on import (opens as plain STL).

### MANIFOLD FIX — closed sub-solids (2026-06-02, replaces open-shell split)
**Bug:** the first cut split the single closed surface into per-color shells via
`export_3mf` + `face_group`. Each shell was OPEN along the color seams →
slicers reported **thousands of boundary/"non-manifold" edges** (measured ~4300
on 6hb_test: scaffold 1864 + A 1116 + B 482 + C 872; zero true >2-tri edges).
The 3MF spec REQUIRES watertight meshes, so open shells are spec-violating.
**Fix (chosen by user; targets Bambu AMS):** re-surface each color as its own
**closed solid** instead of cutting one shell.
- `surface.compute_colored_surfaces(atoms, strand_to_group, n_groups, ...)`:
  rebuilds the SES voxel volume exactly as `compute_surface`, labels each
  occupied voxel by its nearest atom's group (KD-tree), then runs marching cubes
  **per group's voxel mask** (cropped to bbox + 1-pad). Each part is closed.
  Adjacent groups' interface walls are the same voxel mid-plane for both → they
  coincide. `_weld_smooth_parts` welds all parts by rounded position (1e-4 nm),
  Taubin-smooths the welded complex once, then redistributes — shared walls move
  in lock-step so they stay coincident while each part stays watertight.
- `threemf_export.export_3mf_parts(parts, scale, name)`: writes each closed part
  mesh as its own `<object>` + base material (parts = list of
  `(SurfaceMesh|None, name, hex)`). Per-part `_signed_volume` orientation flip.
- Result on 6hb_test live: 4 parts, **boundary edges = 0 on every part** (was
  ~4300). Residual ~6-9 marching-cubes junction edges (4-tri, where lobes touch)
  remain — IDENTICAL kind/count to the STL the user already prints; Bambu
  auto-repaired them on import. Superseded by the validated print pipeline above.
- Cost: route now computes the single surface (for coloring) PLUS one marching
  cubes per color (~Ngroups×). Acceptable for an export action; not interactive.
- Tests added (`tests/test_threemf_export.py`, now 17): parts-are-closed
  (no odd-count edges), walls-coincide (shared vertices > 0),
  export_3mf_parts manifold-objects. Live: 366 KB, header "3 staple colors,
  8 staples, 0 adjacent same-color".
- Route `GET /design/export/3mf`: STL query params + `staple_colors` (1-3).
  Pipeline = compute_surface→smooth → compute_staple_coloring →
  compute_colored_surfaces → export_3mf_parts. `X-NADOC-Coloring` header +
  toast unchanged. `_zip_store` hand-rolled deflate zip (no deps).

## Large-strand-count export repair — 2026-10-05

The 3,062-strand DNA Benchy exposed an atomistic chain-label limit: the old
two-letter encoder raised `IndexError` at strand index 702, before surface
construction. `backend/core/chain_ids.py` now supplies shared, unbounded
alphabetic labels (`A`…`ZZ`, `AAA`…), preserving every existing label. PDB chain
cycling and NAMD export/playback mappings use the same encoding. This changes
identity bookkeeping only; geometry, topology, and surface settings are unchanged.
`tests/test_chain_ids.py` covers the boundaries and a real 3,062-strand atomistic
build.

## TODO if revisited
- Per-instance and per-cluster assignments beyond category-level grouping.
- Optional explicit-scale dialog (currently `target_mm` param only).
- Per-color-solid extraction triple-junction lines (g/h/empty) can leave tiny
  sub-voxel mismatches between parts (each part still closed). Not observed to
  matter for Bambu AMS; revisit only if interface seams print poorly.
