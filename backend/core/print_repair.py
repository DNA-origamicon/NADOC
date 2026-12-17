"""Local, additive print reinforcement and closed two-manifold checks."""

from itertools import product

import numpy as np
from scipy import ndimage


def _thin_centres(block, radius):
    """Find ridges of the interior distance field outside the thick bulk.

    The voxel boundary sits halfway between an occupied and an empty sample.
    A peak across one axis covers a sheet, two axes a filament. Retain saddle
    points on necks where clearance increases towards both larger ends.
    """
    distance = ndimage.distance_transform_edt(block)
    bulk = distance >= radius + 0.5
    candidates = block & ~bulk
    if bulk.any():
        # Ignore surface roughness and corners already backed by a thick body.
        candidates &= ndimage.distance_transform_edt(~bulk) > radius
    peaks = np.zeros(block.shape, dtype=np.uint8)
    for axis in range(3):
        a = np.roll(distance, 1, axis)
        b = np.roll(distance, -1, axis)
        peaks += (distance >= a) & (distance >= b) & ((distance > a) | (distance > b))
    local_max = distance == ndimage.maximum_filter(distance, size=3)
    return candidates & (((peaks >= 2) & (distance > 1)) | ((peaks > 0) & local_max))


def _grow(grid, radius):
    """Union equal-radius balls on thin centre lines/sheets, with room at every end."""
    pad = int(np.ceil(radius + 0.5)) + 2
    source = np.pad(grid, pad)
    result = source.copy()
    shape = np.array(source.shape)
    # One radius each for interior distances, bulk exclusion and ball stamping.
    halo = 3 * pad
    step = max(96, 2 * pad)
    for start in product(*(range(0, n, step) for n in shape)):
        lo = np.maximum(0, np.array(start) - halo)
        end = np.minimum(shape, np.array(start) + step)
        block = source[tuple(map(slice, lo, end + halo))]
        inside = tuple(map(slice, np.array(start) - lo, end - lo))
        if not block.any() or block[inside].all():
            continue
        seeds = _thin_centres(block, radius)
        if seeds.any():
            result[tuple(map(slice, start, end))] |= (
                ndimage.distance_transform_edt(~seeds)[inside] <= radius + 0.5
            )
    return result, pad


def _span(grid):
    widths = []
    for pair in ((1, 2), (0, 2), (0, 1)):
        indices = np.flatnonzero(grid.any(axis=pair))
        widths.append(indices[-1] - indices[0] + 1)
    return max(widths)


def reinforce(volume, width_mm, target_mm):
    """Set the target in final print units. Re-evaluate if growth changes auto-fit."""
    if not width_mm:
        return 0
    span = _span(volume.grid)
    radius = 0.5 * width_mm * span / target_mm
    links = None
    if volume.conjugations is not None:
        # The bulk exclusion around a sphere can mask the entire tether.
        # Seed every bond at half-pitch intervals, including both endpoints.
        from backend.core.surface import _stamp_spheres

        segments = (volume.conjugations - volume.origin) / volume.spacing
        steps = np.maximum(
            1,
            np.ceil(2 * np.linalg.norm(segments[:, 1] - segments[:, 0], axis=1)).astype(
                int
            ),
        )
        links = np.unique(
            np.rint(
                np.concatenate(
                    [
                        np.linspace(a, b, n + 1)
                        for (a, b), n in zip(segments, steps, strict=True)
                    ]
                )
            ).astype(int),
            axis=0,
        )
    elif radius <= 0.5:
        return 0  # below a single occupied sample
    original = volume.grid
    # Rebuild from the same input, never dilate a previously reinforced edge.
    for _ in range(3):
        if radius > 0.5:
            grown, pad = _grow(original, radius)
        else:
            pad = 3
            grown = np.pad(original, pad)
        if links is not None:
            # A two-sample radius keeps a solid collar through the particle
            # contact even when the selected width is below grid resolution.
            _stamp_spheres(grown, links + pad, max(2.0, radius + 0.5))
        revised = 0.5 * width_mm * _span(grown) / target_mm
        if revised <= radius + 0.05:
            break
        radius = revised
    added = int(grown.sum() - original.sum())
    if added:
        volume.grid = grown
        volume.origin = volume.origin - pad * volume.spacing
        volume.cores = [(center + pad, r) for center, r in volume.cores]
    return added


def verify_manifold(mesh, scale):
    """Check the output triangle soup, including pinched vertices and winding.

    Pair each oriented half-edge with its reverse. Rotating through these
    pairs must visit every corner incident on a vertex in one closed fan.
    """
    xyz = np.ascontiguousarray(
        mesh.vertices.astype(np.float64) * scale, dtype=np.float32
    )
    if not np.isfinite(xyz).all():
        raise ValueError("Non-finite print coordinates.")
    xyz[xyz == 0] = 0  # canonicalize negative zero before bytewise comparison
    n = len(xyz)
    if len(np.unique(xyz.view("V12"))) != n:
        raise ValueError("Coincident print vertices at output precision.")
    faces = mesh.faces
    for start in range(0, len(faces), 131072):
        tri = xyz[faces[start : start + 131072]].astype(np.float64)
        normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        if np.any(~normal.any(axis=1)):
            raise ValueError("Degenerate triangle in print surface.")
    a = faces.ravel()
    b = np.roll(faces, -1, axis=1).ravel()
    keys = np.minimum(a, b).astype(np.int64) * n + np.maximum(a, b)
    order = np.argsort(keys, kind="stable")
    if (
        len(order) % 2
        or np.any(keys[order[::2]] != keys[order[1::2]])
        or np.any(keys[order[1:-1:2]] == keys[order[2::2]])
    ):
        raise ValueError("Open or non-manifold edge in print surface.")
    del keys
    if np.any(a[order[::2]] != b[order[1::2]]):
        raise ValueError("Inconsistent winding in print surface.")
    del b
    index_type = np.int32 if len(a) < 2**31 else np.int64
    twin = np.empty(len(a), dtype=index_type)
    twin[order[::2]] = order[1::2]
    twin[order[1::2]] = order[::2]
    del order
    first = np.empty(n, dtype=index_type)
    first[a] = np.arange(len(a), dtype=index_type)
    degree = np.bincount(a, minlength=n)
    if np.any(degree < 3):
        raise ValueError("Invalid print vertex degree.")
    current = first.copy()
    for step in range(1, int(degree.max()) + 1):
        other = twin[current]
        current = other + 1 - 3 * (other % 3 == 2)
        if np.any((current == first) != (degree == step)):
            raise ValueError("Pinched vertex in print surface.")
        if step >= 3:
            # Keep only unfinished fans: a high-valence sphere pole should
            # not require a full scan of the other vertices on every turn.
            keep = degree > step
            current, first, degree = current[keep], first[keep], degree[keep]
