"""Experimental: rasterize an adaptive tetrahedral EM field onto a dense grid.

The exact native path renders each tetrahedron as an instanced volume cell and
interpolates intensity barycentrically. This module samples that same piecewise
linear field at voxel centres: a voxel centre inside a cell receives exactly the
barycentric interpolation the cell shader would evaluate there; voxels outside
every cell are zero (no field, no emission). The renderer then interpolates the
grid trilinearly, which is the approximation this option introduces. Display
only; the solved field and every document stay unchanged.
"""
from __future__ import annotations

import math

import numpy as np

DEFAULT_DIM = 256
DIM_BOUNDS = (32, 512)
_CHUNK = 4_000_000   # candidate voxel samples per vectorized batch
_EPS = 1e-6


def grid_shape(lo, hi, max_dim):
    extent = np.maximum(np.asarray(hi, float) - np.asarray(lo, float), 1e-9)
    h = float(extent.max()) / max_dim
    shape = np.maximum(1, np.ceil(extent / h).astype(int))
    return h, tuple(int(v) for v in shape)


def voxelize(points, values, max_dim=DEFAULT_DIM):
    """Return ``(grid[x, y, z] float32, origin, voxel)``; voxel centres are at
    ``origin + voxel * (index + 0.5)``."""
    if not DIM_BOUNDS[0] <= max_dim <= DIM_BOUNDS[1]:
        raise ValueError('Voxel resolution out of range')
    p = np.stack([np.asarray(x, np.float64).reshape(-1, 3) for x in points], axis=1)   # N,4,3
    v = np.asarray(values, np.float64).reshape(-1, 4)
    if len(p) != len(v):
        raise ValueError('Cell positions and values disagree')
    lo, hi = p.reshape(-1, 3).min(0), p.reshape(-1, 3).max(0)
    h, shape = grid_shape(lo, hi, max_dim)
    grid = np.zeros(shape, np.float32)
    if not len(p):
        return grid, lo, h
    t = np.transpose(p[:, :3] - p[:, 3:4], (0, 2, 1))          # columns p_i - p3
    det = np.linalg.det(t)
    keep = np.abs(det) > 1e-18
    p, v, t = p[keep], v[keep], t[keep]
    inverse = np.linalg.inv(t)
    shape_arr = np.asarray(shape)
    first = np.clip(np.ceil((p.min(1) - lo) / h - .5).astype(np.int64), 0, shape_arr - 1)
    last = np.clip(np.floor((p.max(1) - lo) / h - .5).astype(np.int64), 0, shape_arr - 1)
    span = np.maximum(last - first + 1, 0)
    span[(p.max(1) - lo) / h - .5 < first] = 0       # cell smaller than one voxel spacing
    counts = span.prod(1)
    order = np.cumsum(counts)
    hit = np.zeros(len(p), bool)
    start = 0
    while start < len(p):
        stop = int(np.searchsorted(order, (order[start - 1] if start else 0) + _CHUNK, side='right'))
        stop = max(stop, start + 1)
        sel = slice(start, stop)
        n = counts[sel]
        total = int(n.sum())
        if total:
            cell = np.repeat(np.arange(start, stop), n)
            local = np.arange(total) - np.repeat(np.cumsum(n) - n, n)
            sx, sy = span[cell, 0], span[cell, 1]
            offset = np.stack([local % sx, (local // sx) % sy, local // (sx * sy)], 1)
            index = first[cell] + offset
            centre = lo + h * (index + .5)
            lam = np.einsum('nij,nj->ni', inverse[cell], centre - p[cell, 3])
            lam4 = 1 - lam.sum(1)
            inside = (lam >= -_EPS).all(1) & (lam4 >= -_EPS)
            if inside.any():
                c, l, l4, idx = cell[inside], lam[inside], lam4[inside], index[inside]
                value = (l * v[c, :3]).sum(1) + l4 * v[c, 3]
                grid[idx[:, 0], idx[:, 1], idx[:, 2]] = value
                hit[c] = True
        start = stop
    # Cells smaller than the voxel spacing may contain no voxel centre. Keep
    # them visible: deposit the centroid value in the nearest voxel (max).
    miss = ~hit
    if miss.any():
        centroid = p[miss].mean(1)
        index = np.clip(np.floor((centroid - lo) / h).astype(np.int64), 0, shape_arr - 1)
        np.maximum.at(grid, (index[:, 0], index[:, 1], index[:, 2]), v[miss].mean(1).astype(np.float32))
    return grid, lo, h


def voxel_dim(spec) -> int:
    dim = spec.get('voxel_dim', DEFAULT_DIM)
    if type(dim) is not int or not DIM_BOUNDS[0] <= dim <= DIM_BOUNDS[1]:
        raise ValueError('Invalid EM voxel resolution')
    return dim


def grid_bytes(shape) -> int:
    return 4 * math.prod(shape)
