"""Motion-compensated interpolation of solved, strand-local surface fields.

Endpoint SES fields use the same 0.05 nm lattice/closing/filter as still surfaces.
Inverse atom displacement transports both fields to the sampled atom pose before
blending. Extracting a new isosurface permits contacts to split without stretching
old triangles. Only display geometry is affected. Endpoint tiles share a bounded
cache; neither full trajectory grids nor a fixed mesh topology are retained.
"""
from collections import OrderedDict
import hashlib
import math

import numpy as np
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree

from backend.core.surface_field import CONTINUOUS_SIGMA_NM, continuous_surface_field
from backend.core.memory_budget import register_reclaimer
from backend.core.spatial_workers import spatial_workers

_CACHE = OrderedDict()
_CACHE_BYTES = 128 * 1024**2
_TILE = 64


def clear_cache():
    _CACHE.clear()


register_reclaimer('temporal_surface_fields', clear_cache)


class SolvedField:
    def __init__(self, positions, radii, spacing, probe):
        self.spacing = spacing
        self.seeds = np.rint(positions / spacing).astype(np.int64)
        self.radii = np.round(radii, 6)
        self.tree = cKDTree(self.seeds)
        self.max_atom = int(math.ceil(float(radii.max()) / spacing))
        self.probe = probe
        self.halo = 2 * int(math.ceil(probe / spacing)) + int(3 * CONTINUOUS_SIGMA_NM / spacing + .5) + 1
        self.key = hashlib.sha256(self.seeds.tobytes() + self.radii.tobytes()
                                  + np.asarray([spacing, probe]).tobytes()).digest()

    def tile(self, corner):
        key = (self.key, tuple(corner))
        if key in _CACHE:
            _CACHE.move_to_end(key)
            return _CACHE[key]
        from backend.core.surface import _stamp_spheres, _sphere_struct
        from backend.core.surface_acceleration import close_volume
        low = corner * _TILE - self.halo
        shape = _TILE + 2 * self.halo + 1
        rows = self.tree.query_ball_point(low + (shape - 1) / 2,
                                         (shape - 1) / 2 + self.max_atom, p=np.inf)
        grid = np.zeros((shape,) * 3, dtype=bool)
        rows = np.asarray(rows, dtype=int)
        for radius in np.unique(self.radii[rows]):
            ids = rows[self.radii[rows] == radius]
            _stamp_spheres(grid, self.seeds[ids] - low, radius / self.spacing, compiled=True)
        if self.probe:
            grid = close_volume(grid, _sphere_struct(self.probe / self.spacing))
        field = continuous_surface_field(grid, grid_spacing=self.spacing)
        h = self.halo
        field = field[h:h+_TILE+1, h:h+_TILE+1, h:h+_TILE+1].copy()
        while _CACHE and sum(v.nbytes for v in _CACHE.values()) + field.nbytes > _CACHE_BYTES:
            _CACHE.popitem(last=False)
        _CACHE[key] = field
        return field

    def sample(self, points):
        voxels = points / self.spacing
        corners = np.floor(voxels / _TILE).astype(np.int64)
        minimum = corners.min(axis=0)
        shape = corners.max(axis=0) - minimum + 1
        codes = np.ravel_multi_index((corners - minimum).T, tuple(shape))
        _, first, inverse = np.unique(codes, return_index=True, return_inverse=True)
        unique = corners[first]
        result = np.empty(len(points), dtype=np.float32)
        for i, corner in enumerate(unique):
            rows = np.flatnonzero(inverse == i)
            result[rows] = map_coordinates(self.tile(corner), (voxels[rows] - corner * _TILE).T,
                                          order=1, prefilter=False, mode='nearest')
        return result


def interpolated_field(current, first, last, radii, fraction, spacing, probe):
    """Sampler on the world lattice; atom rows must have identical identities."""
    current, first, last = (np.asarray(p, dtype=np.float64) for p in (current, first, last))
    if current.shape != first.shape or first.shape != last.shape:
        raise ValueError('Surface field interpolation requires matching atom rows')
    sources = [SolvedField(p, radii, spacing, probe) for p in (first, last)]
    tree = cKDTree(current)
    displacement = [p - current for p in (first, last)]
    # The atoms supply the motion. Ease only the residual field blend so its
    # derivative vanishes at solved knots and does not add a velocity jump.
    blend = fraction * fraction * (3 - 2 * fraction)

    def sample(low, high):
        shape = high - low + 1
        count = int(np.prod(shape))
        result = np.zeros(count, dtype=np.float32)
        from backend.core.surface import _stamp_spheres
        # Only evaluate near the current atom envelope. This conservative halo
        # includes the radii, closing and filter support plus lattice rounding;
        # its boundary is outside the visible shell, not a coarser surface grid.
        support = float(np.max(radii)) + 2*probe + 3*CONTINUOUS_SIGMA_NM + 2*spacing
        mask = np.zeros(tuple(shape), dtype=bool)
        _stamp_spheres(mask, np.rint(current/spacing).astype(np.int64)-low,
                       support/spacing, compiled=True)
        selected = np.flatnonzero(mask)
        for start in range(0, len(selected), 32768):
            rows = selected[start:start+32768]
            points = (np.column_stack(np.unravel_index(rows, shape)) + low) * spacing
            distances, ids = tree.query(points, k=min(4, len(current)), workers=spatial_workers())
            if distances.ndim == 1:
                distances, ids = distances[:, None], ids[:, None]
            weights = 1 / np.maximum(distances, 1e-8)**2
            weights /= weights.sum(axis=1, keepdims=True)
            values = []
            for source, delta in zip(sources, displacement):
                warped = points + np.einsum('ij,ijk->ik', weights, delta[ids])
                values.append(source.sample(warped))
            result[rows] = values[0] + blend * (values[1] - values[0])
        return result.reshape(tuple(shape))
    return sample
