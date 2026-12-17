"""
Molecular surface computation — VdW and Solvent Excluded Surface (SES).

Both surfaces are computed using a grid-based (voxel) approach:

VdW surface
    Union of atomic Van der Waals spheres triangulated via marching cubes on
    the binary occupancy grid.  Each atom type is rasterised by placing its
    centre in the nearest voxel and then binary-dilating by its VdW radius.

Voxel approximation of a solvent-excluded surface (SES)
    Morphological closing of the VdW volume by the probe radius:
        ses_vol = erode(dilate(vdw_vol, r_probe), r_probe)
    This fills in grooves narrower than the probe diameter (2.8 Å for a
    1.4 Å water-probe radius). The result is triangulated via marching cubes
    on the binary closed volume; it is not an analytical Connolly surface.

Grid resolution
    The default 0.20 nm grid spacing gives voxel-resolution staircase
    artefacts of ≤ 2 Å per step, which are invisible at the scale of a DNA
    origami structure (10–100 nm).  Reducing grid_spacing to 0.10 nm halves
    the artefact at ~8× compute cost.

Vertex colours are assigned by nearest-atom KD-tree lookup; the strand
palette matches helix_renderer.js exactly (first-appearance ordering).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.sparse import csr_matrix
from backend.core.spatial_workers import spatial_workers
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

from backend.core.atomistic import Atom, VDW_RADIUS
from backend.core.models import Design
from backend.core.surface_acceleration import close_volume
from backend.core.surface_progress import report, strand_scope


# ── Strand colour palette ─────────────────────────────────────────────────────
# _STAPLE_PALETTE_HEX must equal backend/core/constants.py STAPLE_PALETTE, in
# order (same 12 colours, int form instead of '#rrggbb'). That comment lists
# every copy of the palette in the repo.

_SCAFFOLD_COLOR = (0x29, 0xB6, 0xF6)  # sky blue, normalised below
_STAPLE_PALETTE_HEX = [
    0xFF6B6B,
    0xFFD93D,
    0x6BCB77,
    0xF9844A,
    0xA29BFE,
    0xFF9FF3,
    0x00CEC9,
    0xE17055,
    0x74B9FF,
    0x55EFC4,
    0xFDCB6E,
    0xD63031,
]
_UNASSIGNED_COLOR = (0x44, 0x55, 0x66)

# Convert palette to (R,G,B) tuples in 0-1 range once
_SCAFFOLD_RGB = tuple(c / 255.0 for c in _SCAFFOLD_COLOR)
_PALETTE_RGB = [
    ((h >> 16) / 255.0, ((h >> 8) & 0xFF) / 255.0, (h & 0xFF) / 255.0)
    for h in _STAPLE_PALETTE_HEX
]
_UNASSIGNED_RGB = tuple(c / 255.0 for c in _UNASSIGNED_COLOR)


# ── Result type ───────────────────────────────────────────────────────────────


@dataclass
class SurfaceMesh:
    vertices: np.ndarray  # (N, 3) float32, world coords (nm)
    faces: np.ndarray  # (M, 3) int32, triangle indices
    vertex_strand_ids: list[str]  # length N; empty string = unassigned
    # Length N, "helix_id:bp_index:direction" — the app's canonical nucleotide key.
    # Defaulted so the four external constructors (STL / 3MF exporters and their tests)
    # keep working. WHY it exists: a strand id alone cannot resolve per-cluster colour,
    # because a strand can pass through several clusters and the scaffold passes through
    # nearly all of them — see LESSONS D15. Empty string = unassigned.
    vertex_nuc_ids: list[str] = field(default_factory=list)


# ── Internal helpers ──────────────────────────────────────────────────────────


def _sphere_struct(radius_voxels: float) -> np.ndarray:
    """Spherical binary structuring element with given radius in voxels."""
    r = max(1, int(math.ceil(radius_voxels)))
    x, y, z = np.mgrid[-r : r + 1, -r : r + 1, -r : r + 1]
    return (x**2 + y**2 + z**2) <= radius_voxels**2


def _stamp_spheres(
    grid: np.ndarray, indices: np.ndarray, radius_voxels: float, *, compiled=False
) -> None:
    """Union the exact discrete dilation stencil at occupied seed voxels.

    Avoid scanning a mostly empty volume once per element. Interior seeds use
    bounded NumPy scatter batches (at most 8 MiB of flat indices); boundary
    seeds are clipped in three dimensions, never wrapped across flat rows.
    Tiled high-detail callers opt into native stamping without scatter arrays;
    ordinary surfaces avoid loading the compiler for their small workload.
    This is the same zero-border binary dilation as SciPy, including duplicate
    seeds and sub-voxel radii. The caller's grid origin/rounding is unchanged.
    """
    if not len(indices):
        return
    struct = _sphere_struct(radius_voxels)
    offsets = np.argwhere(struct) - np.asarray(struct.shape) // 2
    if compiled:
        from backend.core.surface_kernels import stamp_spheres

        stamp_spheres(grid, indices, offsets)
        return
    shape = np.asarray(grid.shape)
    strides = np.array([shape[1] * shape[2], shape[2], 1])
    flat = grid.reshape(-1)
    interior = np.all(
        (indices + offsets.min(axis=0) >= 0) & (indices + offsets.max(axis=0) < shape),
        axis=1,
    )
    centers = np.unique(indices[interior] @ strides)
    flat_offsets = offsets @ strides
    budget = 1_048_576
    for start in range(0, len(flat_offsets), budget):
        block = flat_offsets[start : start + budget]
        batch = max(1, budget // len(block))
        for row in range(0, len(centers), batch):
            flat[centers[row : row + batch, None] + block] = True
    boundary = indices[~interior]
    if len(boundary):
        for offset in offsets:
            shifted = boundary + offset
            valid = np.all((shifted >= 0) & (shifted < shape), axis=1)
            flat[shifted[valid] @ strides] = True


def _build_occupancy_grid(
    atoms: list[Atom],
    vdw_override: dict[str, float] | None,
    grid_spacing: float,
    padding: float,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Build a boolean occupancy grid (True = inside a VdW sphere).

    Group atoms by element and stamp the discrete spherical dilation stencil
    at their nearest voxel centres. This preserves the original dense binary
    dilation exactly while avoiding repeated scans of empty volume.
    """
    radii = vdw_override if vdw_override is not None else VDW_RADIUS
    max_r = max(radii.values())

    positions = np.array([[a.x, a.y, a.z] for a in atoms], dtype=np.float64)
    bbox_min = positions.min(axis=0) - (max_r + padding)
    bbox_max = positions.max(axis=0) + (max_r + padding)

    shape = tuple((np.ceil((bbox_max - bbox_min) / grid_spacing)).astype(int) + 1)

    final_grid = np.zeros(shape, dtype=bool)
    elements = np.array([a.element for a in atoms])

    for elem, elem_r in radii.items():
        mask = elements == elem
        if not mask.any():
            continue

        elem_pos = positions[mask]

        # Map atom centres to nearest voxel indices
        idx = np.round((elem_pos - bbox_min) / grid_spacing).astype(int)
        idx = np.clip(idx, 0, np.array(shape) - 1)
        _stamp_spheres(final_grid, idx, elem_r / grid_spacing)

    return final_grid, bbox_min


def _nuc_key(a: Atom) -> str:
    """``helix:bp:dir`` for one atom — the app-wide nucleotide key.

    ``direction`` arrives as either the enum or its value depending on the producer
    (same guard oxdna_health._vertex_rmsf uses), so normalise it here.
    """
    scalar_key = str(getattr(a, "scalar_key", "") or "")
    if scalar_key:
        return scalar_key
    if not a.helix_id:
        return ""
    d = a.direction.value if hasattr(a.direction, "value") else a.direction
    key = f"{a.helix_id}:{a.bp_index}:{d}"
    return f"{key}:{a.copy_k}" if getattr(a, "copy_k", None) else key


def _assign_vertex_owners(
    verts: np.ndarray,
    atoms: list[Atom],
) -> tuple[list[str], list[str]]:
    """Nearest-atom KD-tree lookup → per-vertex (strand IDs, nucleotide keys).

    One query serves both: the nucleotide key is on the same Atom the strand id comes
    from, so resolving it costs nothing extra.
    """
    positions = np.array([[a.x, a.y, a.z] for a in atoms], dtype=np.float64)
    tree = cKDTree(positions)
    _, nearest_idx = tree.query(verts, workers=spatial_workers())
    strand_ids = [a.strand_id or "" for a in atoms]
    nuc_ids = [_nuc_key(a) for a in atoms]
    return (
        [strand_ids[int(i)] for i in nearest_idx],
        [nuc_ids[int(i)] for i in nearest_idx],
    )


# ── Public surface computation ────────────────────────────────────────────────


def _marching_cubes_safe(
    grid: np.ndarray,
    level: float,
    grid_spacing: float,
    bbox_min: np.ndarray,
    atoms: list[Atom],
) -> SurfaceMesh:
    """Run marching cubes and return a SurfaceMesh; returns empty mesh if no isosurface found."""
    if grid.max() <= level or grid.min() >= level:
        return SurfaceMesh(
            vertices=np.empty((0, 3), dtype=np.float32),
            faces=np.empty((0, 3), dtype=np.int32),
            vertex_strand_ids=[],
        )
    verts, faces, _, _ = marching_cubes(
        grid.astype(np.float32), level=level, allow_degenerate=False
    )
    verts = (verts * grid_spacing + bbox_min).astype(np.float32)
    faces = faces.astype(np.int32)
    strand_ids, nuc_ids = _assign_vertex_owners(verts, atoms)
    return SurfaceMesh(
        vertices=verts,
        faces=faces,
        vertex_strand_ids=strand_ids,
        vertex_nuc_ids=nuc_ids,
    )


# Voxel budget for the adaptive grid.  At 0.20 nm a 14774-nt VoltronCore rasterises to
# ~12M voxels (~4.6 s for occupancy + morphology + marching cubes) and a ~46 MB mesh;
# capping at 3.5M coarsens it to ~0.31 nm — surface compute ~4.6→~2 s and the mesh ~4×
# smaller — with no visible loss at the 10-100 nm scale these origami live at.
_ADAPTIVE_VOXEL_CAP = 3_500_000


def adaptive_grid_spacing(
    atoms: list[Atom],
    requested: float,
    cap_voxels: int = _ADAPTIVE_VOXEL_CAP,
    max_spacing: float = 0.40,
) -> float:
    """Coarsen the surface grid for LARGE structures so the voxel count stays bounded.

    Returns ``requested`` (the finest allowed — default 0.20 nm) for small designs; a big
    one is coarsened just enough to keep the grid under ``cap_voxels`` (never coarser than
    ``max_spacing``).  Marching-cubes cost + mesh size scale with the voxel count, so this
    halves both on large origami without a visible change at their 10-100 nm scale."""
    if not atoms:
        return requested
    positions = np.asarray([[a.x, a.y, a.z] for a in atoms], dtype=np.float64)
    return adaptive_grid_spacing_arr(positions, requested, cap_voxels, max_spacing)


def adaptive_grid_spacing_arr(
    positions: np.ndarray,
    requested: float,
    cap_voxels: int = _ADAPTIVE_VOXEL_CAP,
    max_spacing: float = 0.40,
) -> float:
    """:func:`adaptive_grid_spacing` for a raw ``(N,3)`` positions array (the point-cloud
    fast path) — same voxel-cap coarsening, no ``Atom`` objects."""
    positions = np.asarray(positions, dtype=np.float64)
    if positions.shape[0] == 0:
        return requested
    span = (
        np.maximum(positions.max(axis=0) - positions.min(axis=0), 1e-6) + 2.0
    )  # + padding slack
    gs_cap = float(np.prod(span) / max(cap_voxels, 1)) ** (1.0 / 3.0)
    return float(min(max_spacing, max(requested, gs_cap)))


def compute_surface(
    atoms: list[Atom],
    grid_spacing: float = 0.20,
    probe_radius: float = 0.28,
    radius_scale: float = 1.2,
    continuous_field: bool = False,
) -> SurfaceMesh:
    """
    Unified molecular surface via morphological closing on scaled VdW spheres.

    Atom radii are expanded by ``radius_scale`` (default 1.2×) before
    rasterisation; the probe radius then controls the degree of groove-filling.
    Increasing ``radius_scale`` inflates the whole envelope outward — useful for
    3D printing, where a fatter surface fuses thin features into robust solids.

      probe_radius = 0   → tight surface hugging the expanded VdW spheres
      probe_radius = 0.28 (default) → smooth envelope with grooves ≤ 0.56 nm
                                       filled in (≈ 2× water molecule radius)

    Algorithm:
        scaled_vdw = build_occupancy_grid(atoms, radii × 1.2)
        surface_vol = erode(dilate(scaled_vdw, probe_radius), probe_radius)
        marching_cubes(surface_vol, level=0.5)

    Parameters
    ----------
    atoms :
        All-atom model atoms (from build_atomistic_model).
    grid_spacing :
        Voxel size in nm.  Default 0.20 nm.
    probe_radius :
        Controls smoothness.  0 = tight VdW-like; larger = smoother envelope.
        Default 0.28 nm.
    radius_scale :
        Multiplier applied to each atom's VdW radius before rasterisation.
        Default 1.2× matches ChimeraX/VMD molecular surfaces.  For 3D-print
        export, pass a larger value (e.g. 1.56 ≈ 1.2 × 1.3) to inflate the
        envelope by ~30% so thin features print robustly.
    """
    report("Extracting surface")
    if continuous_field:
        from backend.core.surface_tiled import continuous_cloud_surface

        return continuous_cloud_surface(
            [[a.x, a.y, a.z] for a in atoms],
            [VDW_RADIUS.get(a.element, VDW_RADIUS["C"]) * radius_scale for a in atoms],
            [a.strand_id or "" for a in atoms],
            grid_spacing=grid_spacing,
            probe_radius=probe_radius,
            nuc_ids=[_nuc_key(a) for a in atoms],
        )

    scaled_radii = {elem: r * radius_scale for elem, r in VDW_RADIUS.items()}
    grid, bbox_min = _build_occupancy_grid(
        atoms, scaled_radii, grid_spacing, padding=0.5 + probe_radius
    )

    if probe_radius > 0:
        probe_vox = probe_radius / grid_spacing
        struct = _sphere_struct(probe_vox)
        grid = close_volume(grid, struct)

    return _marching_cubes_safe(grid, 0.5, grid_spacing, bbox_min, atoms)


# ── Fast coarse (CG-bead) surface ─────────────────────────────────────────────
# The all-atom rebuild (~300k Atom objects) DOMINATES the surface time and is largely
# wasted: at the display grid (~0.3 nm) individual atoms aren't resolved.  Rasterising
# ~2 spheres per nucleotide (backbone + base, from the CG geometry / relaxed frame) skips
# the rebuild entirely and lands within ~2.8 Å of the full-atom envelope (< the grid's own
# spacing).  This is the ChimeraX-style low-resolution surface; the full-atom path stays
# retained internally for exact all-atom callers.
CG_BEAD_RADIUS_NM = (
    0.50  # per-nucleotide sphere radius (nm) ≈ a nucleotide's atomic extent
)


# ── Figure-quality display parameters (legacy CHIMERAX API names) ──────────────
# True VdW radii, a shared 0.5 Å continuous-field grid, and independent DNA strand
# shells. Shells may overlap; this does not establish solvent accessibility.
CHIMERAX_GRID_SPACING = 0.05  # nm (0.5 Å — ChimeraX default gridSpacing)
CHIMERAX_PROBE_RADIUS = 0.06  # nm (Figure quality display default)
CHIMERAX_RADIUS_SCALE = 1.0  # true VdW radii (no display 1.2× inflation)
CHIMERAX_VOXEL_CAP = 36_000_000  # preserve fine triangulation on useful-size assemblies
CHIMERAX_MAX_SPACING = 0.12  # nm (1.2 Å) — never fall back to coarse display polygons
CHIMERAX_SMOOTH = 4  # light de-faceting; retain major/minor grooves from the fine grid
_SPLIT_VOXEL_BUDGET = 180_000_000  # sequential per-strand grids; budget controls detail


def make_cg_bead(
    x,
    y,
    z,
    strand_id: str = "",
    helix_id: str = "",
    bp_index: int = 0,
    direction: str = "FORWARD",
) -> Atom:
    """One coarse per-nucleotide sphere as an element-'C' Atom (radius set by cg_surface_mesh
    via radius_scale); carries strand/helix/bp/dir for colouring + RMSF lookup."""
    return Atom(
        serial=0,
        name="CG",
        element="C",
        residue="DT",
        chain_id="A",
        seq_num=0,
        x=float(x),
        y=float(y),
        z=float(z),
        strand_id=strand_id,
        helix_id=helix_id,
        bp_index=int(bp_index),
        direction=direction,
    )


def compute_surface_from_cloud(
    positions: np.ndarray,
    radii: np.ndarray,
    strand_ids: list,
    grid_spacing: float = 0.20,
    probe_radius: float = 0.28,
    radius_scale: float = 1.2,
    nuc_ids: list | None = None,
    continuous_field: bool = False,
) -> SurfaceMesh:
    """Molecular surface from a raw point cloud (positions + per-atom VdW radius + per-atom
    strand id) instead of ``Atom`` objects — the fast fine-surface path fed by
    ``atomistic.surface_atom_cloud``.  Same morphological-closing algorithm as
    :func:`compute_surface` (scaled VdW spheres → dilate/erode by the probe → marching cubes),
    but the occupancy grid is built by grouping the FEW distinct radii rather than by element,
    and vertex strand ids come from a nearest-cloud-point KD-tree.

    ``nuc_ids`` is the parallel per-point ``helix:bp:direction`` key. Supplying it makes the
    mesh carry a per-vertex NUCLEOTIDE identity, which is what lets per-cluster colouring
    resolve a strand that spans several clusters (LESSONS D15). One KD-tree query serves both."""
    report("Extracting surface")
    if continuous_field:
        from backend.core.surface_tiled import continuous_cloud_surface

        return continuous_cloud_surface(
            positions,
            np.asarray(radii) * radius_scale,
            strand_ids,
            grid_spacing=grid_spacing,
            probe_radius=probe_radius,
            nuc_ids=nuc_ids,
        )

    positions = np.asarray(positions, dtype=np.float64)
    radii = np.asarray(radii, dtype=np.float64) * radius_scale
    if positions.shape[0] == 0:
        return SurfaceMesh(
            vertices=np.empty((0, 3), np.float32),
            faces=np.empty((0, 3), np.int32),
            vertex_strand_ids=[],
        )

    # Pad the bbox by the SAME max radius _build_occupancy_grid uses — the max over the WHOLE
    # VDW_RADIUS table (not just the elements present) — so this grid's origin aligns voxel-for-
    # voxel with compute_surface's; a different pad shifts bbox_min and offsets the whole mesh
    # by the sub-voxel remainder (~1 Å).  Per-atom dilation still uses each atom's own radius.
    max_r = max(VDW_RADIUS.values()) * radius_scale
    padding = 0.5 + probe_radius
    bbox_min = positions.min(axis=0) - (max_r + padding)
    bbox_max = positions.max(axis=0) + (max_r + padding)
    shape = tuple((np.ceil((bbox_max - bbox_min) / grid_spacing)).astype(int) + 1)

    grid = np.zeros(shape, dtype=bool)
    idx_all = np.clip(
        np.round((positions - bbox_min) / grid_spacing).astype(int),
        0,
        np.array(shape) - 1,
    )
    # Group by the handful of distinct radii (P/C/N/O × scale) → one dilation each.
    rounded_radii = np.round(radii, 6)
    uniq = np.unique(rounded_radii)
    for r in uniq:
        mask = rounded_radii == r
        gi = idx_all[mask]
        _stamp_spheres(grid, gi, r / grid_spacing)

    if probe_radius > 0:
        struct = _sphere_struct(probe_radius / grid_spacing)
        grid = close_volume(grid, struct)

    if grid.max() <= 0.5 or grid.min() >= 0.5:
        return SurfaceMesh(
            vertices=np.empty((0, 3), np.float32),
            faces=np.empty((0, 3), np.int32),
            vertex_strand_ids=[],
        )
    verts, faces, _, _ = marching_cubes(
        grid.astype(np.float32), level=0.5, allow_degenerate=False
    )
    verts = (verts * grid_spacing + bbox_min).astype(np.float32)
    _, nn = cKDTree(positions).query(verts, workers=spatial_workers())
    vsids = [strand_ids[int(i)] if strand_ids else "" for i in nn]
    vnucs = [nuc_ids[int(i)] if nuc_ids else "" for i in nn]
    return SurfaceMesh(
        vertices=verts,
        faces=faces.astype(np.int32),
        vertex_strand_ids=vsids,
        vertex_nuc_ids=vnucs,
    )


def compute_split_surfaces_from_cloud(
    positions: np.ndarray,
    radii: np.ndarray,
    strand_ids: list,
    grid_spacing: float = CHIMERAX_GRID_SPACING,
    probe_radius: float = CHIMERAX_PROBE_RADIUS,
    radius_scale: float = CHIMERAX_RADIUS_SCALE,
    smooth: int = CHIMERAX_SMOOTH,
    cap_voxels: int = CHIMERAX_VOXEL_CAP,
    max_spacing: float = CHIMERAX_MAX_SPACING,
    nuc_ids: list | None = None,
    continuous_field: bool = False,
    local_remesh: bool = False,
    temporal_positions=None,
) -> SurfaceMesh:
    """Per-STRAND independent solvent-excluded surfaces, concatenated into ONE mesh.

    Inspired by ChimeraX's per-chain default, this retains independently generated
    strand shells instead of one fused envelope. Independent shells can overlap;
    they do not establish physical solvent accessibility or guarantee a gap. This builds
    each strand's atoms on their OWN cropped occupancy grid → dilate/erode by the probe →
    marching cubes → Taubin smooth, then concatenates the parts (offsetting face indices).
    Every vertex belongs unambiguously to one strand, so the per-vertex colours are already
    solid (no crisp-zone flattening needed) and the separation is GEOMETRIC.

    Legacy binary mode crops/coarsens each strand by the voxel cap. Figure quality
    continuous-field mode instead preserves the requested spacing on a shared
    world lattice, with halo tiles bounding working-grid memory. Final mesh size
    still scales with surface area."""
    positions = np.asarray(positions, dtype=np.float64)
    radii = np.asarray(radii, dtype=np.float64)
    # One grouping pass, retaining first-appearance strand order AND atom order
    # within each strand (KD-tree tie ownership must not change).
    groups: dict[str, list[int]] = {}
    for i, sid in enumerate(strand_ids):
        groups.setdefault(sid or "", []).append(i)

    # Legacy binary extraction divides a global voxel budget across strands.
    # Continuous Figure quality instead preserves resolution with bounded halo tiles.
    eff_cap = int(
        min(cap_voxels, max(2_000_000, _SPLIT_VOXEL_BUDGET // max(1, len(groups))))
    )

    parts_v: list[np.ndarray] = []
    parts_f: list[np.ndarray] = []
    parts_sid: list[str] = []
    parts_nuc: list[str] = []
    voff = 0
    for strand_index, (s, rows) in enumerate(groups.items(), 1):
        with strand_scope(strand_index, len(groups)):
            sub_pos = positions[rows]
            if sub_pos.shape[0] < 4:
                continue
            sub_r = radii[rows]
            gs = (
                grid_spacing
                if continuous_field
                else adaptive_grid_spacing_arr(
                    sub_pos, grid_spacing, cap_voxels=eff_cap, max_spacing=max_spacing
                )
            )
            sub_nuc = [nuc_ids[i] for i in rows] if nuc_ids else None
            if temporal_positions is not None:
                from backend.core.surface_temporal import interpolated_field
                from backend.core.surface_tiled import continuous_cloud_surface
                first, last, fraction = temporal_positions
                sampler = interpolated_field(sub_pos, first[rows], last[rows],
                                             sub_r * radius_scale, fraction, gs, probe_radius)
                m = continuous_cloud_surface(sub_pos, sub_r * radius_scale,
                    grid_spacing=gs, probe_radius=probe_radius, nuc_ids=sub_nuc,
                    field_sampler=sampler)
            else:
                m = compute_surface_from_cloud(
                    sub_pos,
                    sub_r,
                    None,
                    grid_spacing=gs,
                    probe_radius=probe_radius,
                    radius_scale=radius_scale,
                    nuc_ids=sub_nuc,
                    **({"continuous_field": True} if continuous_field else {}),
                )
            if m.vertices.shape[0] == 0:
                continue
            m = smooth_mesh(m, iterations=smooth)
            if local_remesh:
                from backend.core.surface_remesh import remesh_sharp_patches

                m = remesh_sharp_patches(m)
            parts_v.append(m.vertices)
            parts_f.append(m.faces + voff)
            parts_sid.extend([s] * m.vertices.shape[0])
            parts_nuc.extend(m.vertex_nuc_ids or [""] * m.vertices.shape[0])
            voff += m.vertices.shape[0]

    if not parts_v:
        return SurfaceMesh(np.empty((0, 3), np.float32), np.empty((0, 3), np.int32), [])
    return SurfaceMesh(
        vertices=np.concatenate(parts_v, axis=0),
        faces=np.concatenate(parts_f, axis=0),
        vertex_strand_ids=parts_sid,
        vertex_nuc_ids=parts_nuc,
    )


def cg_surface_mesh(
    bead_atoms: list,
    grid_spacing: float = 0.20,
    probe_radius: float = 0.28,
    smooth: int = 15,
    bead_radius: float = CG_BEAD_RADIUS_NM,
) -> SurfaceMesh:
    """FAST approximate molecular surface from coarse per-nucleotide spheres — skips the
    all-atom rebuild (the bottleneck).  ~3× faster than the full-atom path; envelope within
    ~2.8 Å of it (< the grid spacing).  ``bead_radius`` (nm) sets the sphere size; the grid
    is coarsened adaptively for large structures."""
    rs = bead_radius / VDW_RADIUS["C"]
    gs = adaptive_grid_spacing(bead_atoms, grid_spacing)
    mesh = compute_surface(
        bead_atoms, grid_spacing=gs, probe_radius=probe_radius, radius_scale=rs
    )
    return smooth_mesh(mesh, iterations=smooth)


# ── Mesh smoothing ────────────────────────────────────────────────────────────


def smooth_mesh(
    mesh: SurfaceMesh,
    iterations: int = 15,
    lamb: float = 0.5,
    mu: float = -0.53,
) -> SurfaceMesh:
    """
    Taubin (λ|μ) smoothing — relaxes marching-cubes voxel-staircase faceting
    without the volumetric shrinkage of a plain Laplacian filter.

    Each iteration applies a positive Laplacian step (``+λ·L``) followed by a
    negative one (``+μ·L`` with ``μ<-λ``), which acts as a low-pass band that
    removes high-frequency facets while preserving overall shape.  Topology
    (faces) is unchanged, so a closed input mesh stays closed/watertight.

    Defaults are the canonical Taubin values: ``λ=0.5``, ``μ=-0.53``, 15
    iterations — visibly de-faceted with negligible feature loss.
    """
    n = mesh.vertices.shape[0]
    if iterations <= 0 or n == 0:
        return mesh

    V = mesh.vertices.astype(np.float64)
    F = mesh.faces

    # Symmetric edge list from triangles → row-normalised binary adjacency W.
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.vstack([e, e[:, ::-1]])
    A = csr_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n))
    del e
    A.data[:] = 1.0  # binarise (dedupe duplicate edges)
    deg = np.asarray(A.sum(axis=1)).ravel()
    deg[deg == 0] = 1.0
    Dinv = csr_matrix((1.0 / deg, (np.arange(n), np.arange(n))), shape=(n, n))
    W = Dinv @ A  # neighbour-averaging operator
    del A, Dinv, deg

    report("Smoothing mesh", 0, iterations)
    for iteration in range(iterations):
        V += lamb * (W @ V - V)
        V += mu * (W @ V - V)
        report("Smoothing mesh", iteration + 1, iterations)

    return SurfaceMesh(
        vertices=V.astype(np.float32),
        faces=F,
        vertex_strand_ids=mesh.vertex_strand_ids,
        vertex_nuc_ids=mesh.vertex_nuc_ids,
    )


# ── Per-colour closed sub-surfaces (manifold multi-material export) ────────────


def _weld_smooth_parts(
    parts: list[tuple[np.ndarray, np.ndarray] | None],
    iterations: int,
    weld_round: int = 4,
) -> list[tuple[np.ndarray, np.ndarray] | None]:
    """Taubin-smooth several meshes as one welded complex, then redistribute.

    Vertices that coincide across parts (the shared interface walls, extracted at
    identical voxel mid-planes) are welded to a single vertex before smoothing,
    so they move identically and the walls stay coincident — each part remains
    closed.  ``parts`` is a list of ``(vertices, faces)`` (or ``None``); the same
    structure is returned with smoothed vertices.
    """
    metas: list[tuple[int, int] | None] = []
    chunks_v: list[np.ndarray] = []
    chunks_f: list[np.ndarray] = []
    voff = 0
    for p in parts:
        if p is None:
            metas.append(None)
            continue
        v, f = p
        metas.append((voff, v.shape[0]))
        chunks_v.append(v)
        chunks_f.append(f + voff)
        voff += v.shape[0]

    if not chunks_v:
        return parts

    V = np.concatenate(chunks_v, axis=0)
    F = np.concatenate(chunks_f, axis=0)

    # Weld coincident vertices by rounded position (1e-4 nm ⇒ sub-picometre).
    _, inv = np.unique(np.round(V, weld_round), axis=0, return_inverse=True)
    inv = inv.ravel()
    welded = SurfaceMesh(
        vertices=np.unique(np.round(V, weld_round), axis=0).astype(np.float32),
        faces=inv[F].astype(np.int32),
        vertex_strand_ids=[],
    )
    smoothed = smooth_mesh(welded, iterations=iterations)
    V_new = smoothed.vertices.astype(np.float64)[inv]  # back to per-part order

    out: list[tuple[np.ndarray, np.ndarray] | None] = []
    for p, meta in zip(parts, metas):
        if p is None or meta is None:
            out.append(None)
            continue
        start, count = meta
        out.append((V_new[start : start + count], p[1]))
    return out


def compute_colored_surfaces(
    atoms: list[Atom],
    strand_to_group: dict[str, int],
    n_groups: int,
    grid_spacing: float = 0.20,
    probe_radius: float = 0.28,
    radius_scale: float = 1.2,
    smooth: int = 15,
) -> list[SurfaceMesh | None]:
    """Per-group CLOSED (watertight) molecular sub-surfaces with shared walls.

    The SES volume is built exactly as :func:`compute_surface`, then every
    occupied voxel is labelled with the group of its nearest atom (via
    ``strand_to_group``; default group 0).  Marching cubes runs separately on
    each group's voxel mask, so every returned part is a closed surface.  The
    masks partition one grid, so the internal wall between two groups is the same
    voxel mid-plane for both — the walls coincide.  All parts are welded and
    Taubin-smoothed together (:func:`_weld_smooth_parts`) so shared walls move in
    lock-step while each part stays watertight.

    Returns a list of length ``n_groups``; entry ``g`` is the closed SurfaceMesh
    for group ``g`` (vertices in nm), or ``None`` if that group has no voxels.
    """
    scaled_radii = {elem: r * radius_scale for elem, r in VDW_RADIUS.items()}
    grid, bbox_min = _build_occupancy_grid(
        atoms, scaled_radii, grid_spacing, padding=0.5 + probe_radius
    )
    if probe_radius > 0:
        struct = _sphere_struct(probe_radius / grid_spacing)
        grid = close_volume(grid, struct)

    if not grid.any():
        return [None] * n_groups

    # Label occupied voxels by nearest-atom group.
    positions = np.array([[a.x, a.y, a.z] for a in atoms], dtype=np.float64)
    atom_group = np.fromiter(
        (strand_to_group.get(a.strand_id or "", 0) for a in atoms),
        dtype=np.int64,
        count=len(atoms),
    )
    tree = cKDTree(positions)
    occ = np.argwhere(grid)  # (K, 3) voxel indices
    _, nn = tree.query(occ * grid_spacing + bbox_min, workers=spatial_workers())
    label = np.full(grid.shape, -1, dtype=np.int64)
    label[occ[:, 0], occ[:, 1], occ[:, 2]] = atom_group[nn]

    return meshes_from_labels(label, n_groups, grid_spacing, bbox_min, smooth)


def meshes_from_labels(
    label, n_groups, grid_spacing, bbox_min, smooth, *, method="lewiner", project=None
):
    """Extract closed colour parts from a shared grid (-1 denotes air)."""
    shape = np.array(label.shape)
    raw: list[tuple[np.ndarray, np.ndarray] | None] = []
    for g in range(n_groups):
        mask = label == g
        if not mask.any():
            raw.append(None)
            continue
        # Avoid a 3-column coordinate array for every voxel in a solid core.
        axes = [np.flatnonzero(mask.any(axis=pair)) for pair in ((1, 2), (0, 2), (0, 1))]
        lo = np.maximum(np.array([a[0] for a in axes]) - 1, 0)
        hi = np.minimum(np.array([a[-1] for a in axes]) + 2, shape)
        sub = mask[lo[0] : hi[0], lo[1] : hi[1], lo[2] : hi[2]].astype(np.float32)
        sub = np.pad(sub, 1, mode="constant", constant_values=0.0)
        v, f, _, _ = marching_cubes(sub, level=0.5, allow_degenerate=False, method=method)
        # Undo the +1 pad and the crop origin (lo), then voxel → world (nm).
        v = (v - 1.0 + lo) * grid_spacing + bbox_min
        raw.append((v.astype(np.float64), f.astype(np.int64)))

    original = raw if project is not None else None
    if smooth > 0:
        raw = _weld_smooth_parts(raw, smooth)
    if project is not None:
        # Apply identical boundary constraints on either side of welded walls.
        for source, result in zip(original, raw, strict=True):
            if result is not None:
                project(source[0], result[0])

    return [
        None
        if p is None
        else SurfaceMesh(
            vertices=p[0].astype(np.float32),
            faces=p[1].astype(np.int32),
            vertex_strand_ids=[],
        )
        for p in raw
    ]


# ── JSON serialisation ────────────────────────────────────────────────────────


def vertex_index_tables(mesh: SurfaceMesh, *, arrays=False) -> dict:
    """Per-vertex identity as ``(unique table, per-vertex index)`` pairs — the compact
    wire form of ``vertex_strand_ids`` / ``vertex_nuc_ids``.

    Shared by :func:`surface_to_json` (the DESIGN surface) and
    ``oxdna_health.frame_surface_json`` (the SIMULATION-frame surface) so both carry the
    identity a client needs to colour and fade by cluster. The sim path built its payload
    by hand and so shipped no identity at all, which is why a simulated surface ignored
    cluster colour and opacity entirely.

    The nucleotide pair is omitted when the mesh has none (older producers, the welded
    multi-material path); clients fall back to the strand pair.
    """

    def _dedupe(ids: list[str]):
        if arrays:
            table = list(dict.fromkeys(ids))
            lookup = {value: i for i, value in enumerate(table)}
            return table, np.fromiter(
                map(lookup.__getitem__, ids), dtype=np.uint32, count=len(ids)
            )
        table: list[str] = []
        index: dict[str, int] = {}
        out: list[int] = []
        for v in ids:
            i = index.get(v)
            if i is None:
                i = len(table)
                index[v] = i
                table.append(v)
            out.append(i)
        return table, out

    sid_table, sid_index = _dedupe(mesh.vertex_strand_ids)
    tables = {"vertex_strand_index_table": sid_table, "vertex_strand_index": sid_index}
    nuc_ids = mesh.vertex_nuc_ids or []
    if len(nuc_ids) == len(mesh.vertex_strand_ids) and any(nuc_ids):
        nuc_table, nuc_index = _dedupe(nuc_ids)
        tables["vertex_nuc_index_table"] = nuc_table
        tables["vertex_nuc_index"] = nuc_index
    return tables


def surface_to_json(
    mesh: SurfaceMesh,
    design: Design,
    color_mode: str = "strand",
    t_ms: float = 0.0,
    *,
    array_payload: bool = False,
    color_decimals: int | None = None,
) -> dict:
    """
    Serialise a SurfaceMesh to a JSON-safe dict for the frontend.

    Vertex data is flattened for compact transmission:
        vertices: [x0,y0,z0, x1,y1,z1, ...]   (float, nm)
        faces:    [i0,j0,k0, i1,j1,k1, ...]   (int)
        vertex_colors: [r0,g0,b0, ...]         (float 0-1) or null for uniform

    Parameters
    ----------
    color_mode : 'strand' | 'uniform'
    t_ms : computation time in milliseconds (informational).
    array_payload : internal binary transport only; retain typed arrays instead
        of building Python number lists. The default remains JSON-safe.
    """
    report("Packing surface attributes")
    # Build strand → RGB lookup (first-appearance order, matching helix_renderer.js)
    strand_rgb: dict[str, tuple[float, float, float]] = {}
    palette_idx = 0
    for strand in design.strands:
        if not strand.id:
            continue
        if strand.is_scaffold:
            strand_rgb[strand.id] = _SCAFFOLD_RGB
        elif strand.color:
            # Custom colour saved in design (#RRGGBB)
            h = int(strand.color.lstrip("#"), 16)
            strand_rgb[strand.id] = (
                (h >> 16) / 255.0,
                ((h >> 8) & 0xFF) / 255.0,
                (h & 0xFF) / 255.0,
            )
        else:
            strand_rgb[strand.id] = _PALETTE_RGB[palette_idx % len(_PALETTE_RGB)]
            palette_idx += 1

    tables = vertex_index_tables(mesh, arrays=array_payload)
    verts_flat = (
        mesh.vertices.ravel() if array_payload else mesh.vertices.flatten().tolist()
    )
    faces_flat = mesh.faces.ravel() if array_payload else mesh.faces.flatten().tolist()

    if color_mode == "strand" and array_payload:
        palette = np.asarray(
            [
                tuple(round(float(c), color_decimals) for c in strand_rgb.get(sid, _UNASSIGNED_RGB))
                if color_decimals is not None else strand_rgb.get(sid, _UNASSIGNED_RGB)
                for sid in tables["vertex_strand_index_table"]
            ],
            dtype=np.float32,
        ).reshape(-1, 3)
        vertex_colors = palette[tables["vertex_strand_index"]].ravel()
    elif color_mode == "strand":
        colors: list[float] = []
        for sid in mesh.vertex_strand_ids:
            rgb = strand_rgb.get(sid, _UNASSIGNED_RGB)
            colors.extend(rgb)
        vertex_colors = colors
    else:
        vertex_colors = None

    # Compact per-vertex strand-id table so the frontend can recolour the
    # surface client-side using the same palette/group/cluster overrides as
    # the bead view.  Sent as (unique_id_list, index_per_vertex) to keep the
    # payload small for large meshes.
    out = {
        "vertices": verts_flat,
        "faces": faces_flat,
        "vertex_colors": vertex_colors,
        "vertex_strand_index_table": tables["vertex_strand_index_table"],
        "vertex_strand_index": tables["vertex_strand_index"],
        "stats": {
            "n_verts": len(mesh.vertices),
            "n_faces": len(mesh.faces),
            "compute_ms": round(t_ms, 1),
        },
    }
    if "vertex_nuc_index_table" in tables:
        out["vertex_nuc_index_table"] = tables["vertex_nuc_index_table"]
        out["vertex_nuc_index"] = tables["vertex_nuc_index"]
    return out


def figure_surface_from_atoms(atoms, probe_radius=0.06, *, local_remesh=True, temporal_positions=None):
    """Figure-quality strand shells from actual simulated atom coordinates."""
    from backend.core.atomistic import VDW_RADIUS

    return compute_split_surfaces_from_cloud(
        np.asarray([[a.x, a.y, a.z] for a in atoms], dtype=float).reshape(-1, 3),
        np.asarray([VDW_RADIUS.get(a.element, VDW_RADIUS["C"]) for a in atoms]),
        [a.strand_id or "" for a in atoms],
        nuc_ids=[_nuc_key(a) for a in atoms],
        probe_radius=probe_radius,
        continuous_field=True,
        local_remesh=local_remesh,
        temporal_positions=temporal_positions,
    )
