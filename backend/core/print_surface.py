"""One solid union for monochrome and multi-material printing."""

from dataclasses import dataclass

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

from backend.core.atomistic import VDW_RADIUS
from backend.core.spatial_workers import spatial_workers
from backend.core.surface import (
    SurfaceMesh,
    _sphere_struct,
    _stamp_spheres,
    meshes_from_labels,
    smooth_mesh,
)
from backend.core.surface_acceleration import close_volume
from backend.core.threemf_export import color_print_strands


def _stamp_core(grid, center, radius, value=True):
    """Exact sphere test at voxel centres, with only one temporary plane."""
    lo = np.maximum(np.ceil(center - radius).astype(int), 0)
    hi = np.minimum(np.floor(center + radius).astype(int) + 1, grid.shape)
    yz = (np.arange(lo[1], hi[1])[:, None] - center[1]) ** 2 + (
        np.arange(lo[2], hi[2]) - center[2]
    ) ** 2
    hit = False
    for x in range(lo[0], hi[0]):
        plane = yz <= radius**2 - (x - center[0]) ** 2
        grid[x, lo[1] : hi[1], lo[2] : hi[2]][plane] = value
        hit |= bool(plane.any())
    if not hit:
        grid[tuple(np.rint(center).astype(int))] = value


@dataclass
class PrintVolume:
    grid: np.ndarray
    origin: np.ndarray
    spacing: float
    cores: list
    tree: cKDTree | None
    owners: list[str]
    conjugations: np.ndarray | None = None

    def project_cores(self, raw, vertices):
        """Restore only edges that crossed a particle surface before smoothing."""
        # Marching cubes places vertices at grid-edge midpoints. Checking
        # both endpoints keeps nearby DNA and the collar off the projection.
        points = np.rint(2 * (raw - self.origin) / self.spacing) * 0.5
        tree = cKDTree(points) if len(self.cores) > 1 else None
        for center, radius in self.cores:
            if tree is None:
                rows = np.arange(len(points))
            else:
                rows = np.asarray(
                    tree.query_ball_point(center, radius + 0.51), dtype=int
                )
            sites = points[rows]
            inside = np.sum((np.floor(sites) - center) ** 2, axis=1) <= radius**2
            other = np.sum((np.ceil(sites) - center) ** 2, axis=1) <= radius**2
            rows = rows[inside != other]
            world = self.origin + center * self.spacing
            radial = vertices[rows] - world
            lengths = np.linalg.norm(radial, axis=1)
            valid = lengths > 0
            vertices[rows[valid]] = world + radial[valid] * (
                radius * self.spacing / lengths[valid, None]
            )

    def surface(self, smooth):
        # Binary saddle ties in Lewiner can emit four faces on one edge.
        # Classic cases separate diagonal foreground samples consistently.
        v, f, _, _ = marching_cubes(
            self.grid, level=0.5, allow_degenerate=False, method="lorensen"
        )
        v = (v * self.spacing + self.origin).astype(np.float32)
        ids = [""] * len(v)
        if self.tree is not None:
            _, nearest = self.tree.query(v, workers=spatial_workers())
            ids = [self.owners[i] for i in nearest]
        mesh = smooth_mesh(SurfaceMesh(v, f, ids), iterations=smooth)
        if self.cores:
            self.project_cores(v, mesh.vertices)
        return mesh

    def colored(self, mesh, strands, staple_colors, smooth):
        groups, names, colors, stats = color_print_strands(mesh, strands, staple_colors)
        # Reuse filament 0 for non-DNA solids. Never colour a whole gold
        # sphere after the nearest strand tethered to one side of it.
        if self.cores or any(s not in strands for s in self.owners):
            names[0] = "scaffold and attachments"
        if not any(groups.values()):
            return [(mesh, names[0], colors[0])], stats, 0
        group = np.array([groups.get(s, 0) for s in self.owners], dtype=np.int8)
        labels = self.material_labels(group, [0] * len(self.cores))
        return self.parts(labels, names, colors, smooth, stats)

    def material_labels(self, group, core_slots):
        labels = np.full(self.grid.shape, -1, dtype=np.int8)
        for (center, radius), slot in zip(self.cores, core_slots, strict=True):
            _stamp_core(labels, center, radius, slot)
        molecular = self.grid & (labels < 0)
        if self.tree is None:
            # Closing can fill the gap between bare particles.
            if molecular.any():
                points = np.argwhere(molecular)
                distances = np.full(len(points), np.inf)
                for (center, radius), slot in zip(self.cores, core_slots, strict=True):
                    d = np.linalg.norm(points - center, axis=1) - radius
                    closer = d < distances
                    labels[tuple(points[closer].T)] = slot
                    distances[closer] = d[closer]
        else:
            # Bound nearest-neighbour scratch space even on a large assembly.
            step = max(1, 262144 // (labels.shape[1] * labels.shape[2]))
            for start in range(0, len(labels), step):
                ijk = np.argwhere(molecular[start : start + step])
                if not len(ijk):
                    continue
                ijk[:, 0] += start
                _, nearest = self.tree.query(
                    ijk * self.spacing + self.origin, workers=spatial_workers()
                )
                labels[tuple(ijk.T)] = group[nearest]
        return labels

    def planned_parts(self, mesh, scene, plan, smooth, scale):
        from backend.core.print_colors import simplify_islands

        slots = sorted(set(plan.slots.values()))
        if len(slots) == 1:
            i = slots[0]
            return [(mesh, plan.label(i), plan.palette[i])], 0
        group = plan.assignments(scene, mesh)
        labels = self.material_labels(
            group, [plan.slots[k] for k in scene.core_categories]
        )
        merged = simplify_islands(
            labels, slots, plan.island_mm3 / (scale * self.spacing) ** 3
        )
        parts, _, _ = self.parts(
            labels,
            [plan.label(i) for i in range(len(plan.palette))],
            plan.palette,
            smooth,
            {},
        )
        return parts, merged

    def parts(self, labels, names, colors, smooth, stats):
        parts = meshes_from_labels(
            labels,
            len(names),
            self.spacing,
            self.origin,
            smooth,
            method="lorensen",
            project=self.project_cores if self.cores else None,
        )
        return (
            [(p, n, c) for p, n, c in zip(parts, names, colors) if p is not None],
            stats,
            sum(p is not None for p in parts[1:]),
        )


def rasterize(scene, spacing, probe, radius_scale, *, color=False):
    """Inflate atom radii only. Particle diameters are already physical envelopes."""
    if not scene.positions and not scene.cores:
        raise ValueError("No visible printable geometry.")
    positions = np.concatenate(scene.positions) if scene.positions else np.empty((0, 3))
    low, high = [], []
    if len(positions):
        r = max(VDW_RADIUS.values()) * radius_scale
        low.append(positions.min(0) - r)
        high.append(positions.max(0) + r)
    for center, radius in scene.cores:
        low.append(center - radius)
        high.append(center + radius)
    pad = max(0.5, 2 * spacing) + probe
    origin = np.min(low, axis=0) - pad
    shape = np.ceil((np.max(high, axis=0) + pad - origin) / spacing).astype(int) + 1
    grid = np.zeros(shape, dtype=bool)
    if len(positions):
        indices = np.rint((positions - origin) / spacing).astype(int)
        radii = np.concatenate(scene.radii)
        for r in np.unique(radii):
            _stamp_spheres(grid, indices[radii == r], r * radius_scale / spacing)
    cores = [((c - origin) / spacing, r / spacing) for c, r in scene.cores]
    for center, radius in cores:
        _stamp_core(grid, center, radius)
    if probe >= spacing:
        grid = close_volume(grid, _sphere_struct(probe / spacing))
    tree = cKDTree(positions) if color and len(positions) else None
    paths = np.concatenate(scene.conjugations) if scene.conjugations else None
    return PrintVolume(grid, origin, spacing, cores, tree, scene.owners, paths)


def _thin_features(grid, radius):
    """Test a spherical opening in tiles, with both distance dependencies in the halo."""
    from itertools import product

    if radius < 1:
        return "unresolved"
    if radius > min(grid.shape):
        return "possible"
    # A square corner sits sqrt(3)*r from the nearest inscribed ball
    # centre. Do not flag the eight corners of a thick block as thin walls.
    reach = max(radius + 1, np.sqrt(3) * radius)
    halo = int(np.ceil(radius + reach + 1))
    shape = np.array(grid.shape)
    for start in product(*(range(0, n, 96) for n in shape)):
        lo = np.maximum(0, np.array(start) - halo)
        end = np.minimum(shape, np.array(start) + 96)
        region = tuple(map(slice, lo, end + halo))
        inside = tuple(map(slice, np.array(start) - lo, end - lo))
        block = grid[region]
        mask = block[inside]
        if not mask.any():
            continue
        interior = ndimage.distance_transform_edt(block) > radius
        if not interior.any() or np.any(
            ndimage.distance_transform_edt(~interior)[inside][mask] > reach
        ):
            return "possible"
    return "none detected"


def print_report(
    volume, meshes, scale, warning_count, *, isolated=(), width=0, added=0
):
    """Voxel connectivity before smoothing and edge incidence on actual output parts."""
    from backend.core.print_repair import verify_manifold

    for mesh in meshes:
        verify_manifold(mesh, scale)
    threshold = width or 0.4
    change = ""
    if width:
        change = f", {width:g} mm target " + ("reinforced" if added else "no growth")
    if isolated:
        components = len(isolated)
        thin = (
            "possible"
            if any(2 * r * scale < threshold for _, r in isolated)
            else "none detected"
        )
        sampling = "direct spheres"
    else:
        components = ndimage.label(volume.grid)[1]
        pitch = volume.spacing * scale
        thin = _thin_features(volume.grid, threshold / (2 * pitch))
        sampling = f"{pitch:.3g} mm/voxel"
    return (
        f"{components} solid component{'s' if components != 1 else ''}, 0 boundary edges, "
        f"0 non-manifold edges, sub-{threshold:g} mm features {thin} "
        f"({sampling}), {warning_count} model warnings{change}"
    )
