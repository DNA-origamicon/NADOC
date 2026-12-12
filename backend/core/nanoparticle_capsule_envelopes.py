"""Invocation-local, lazily fitted point-cloud capsule envelopes.

The result matches fitting every fine capsule eagerly. Bounds enclose the entire
eventual capsule, not just its source points, so a coarse rejection never loses
a fine-envelope contact. No molecular topology, source identity or global cache
is involved; the caller owns grouping and contact exclusions.
"""

import numpy as np
from scipy.spatial import cKDTree

from backend.core.nanoparticle_capsule_clearance import (
    _bounding_spheres,
    _capsule_arrays,
    _enclose_group,
    _segment_distances,
)


_PAIR_CHUNK = 32768
_QUERY_BATCH = 32


def _candidate_pairs(moving_indices, candidate_lists):
    """Flatten moving-major tree results in bounded reusable pair buffers."""
    capacity = min(_PAIR_CHUNK, sum(map(len, candidate_lists)))
    if not capacity:
        return
    moving = np.empty(capacity, dtype=np.intp)
    static = np.empty(capacity, dtype=np.intp)
    used = 0
    for index, candidates in zip(moving_indices, candidate_lists):
        offset = 0
        while offset < len(candidates):
            count = min(len(candidates) - offset, capacity - used)
            moving[used:used + count] = index
            static[used:used + count] = candidates[offset:offset + count]
            offset += count
            used += count
            if used == capacity:
                yield moving, static
                used = 0
    if used:
        yield moving[:used], static[:used]


class _GroupView:
    """Root-specific exclusions sharing the exact fitted leaves and spatial tree."""

    def __init__(self, index, excluded):
        self.index, self.excluded = index, excluded

    def minimum_gap(self, moving_capsules, ceiling=1., *, _witness=None):
        return self.index.minimum_gap(moving_capsules, ceiling, _excluded=self.excluded, _witness=_witness)


def _partition(points, padding, max_span):
    """Same point assignment as enclosing_capsules, without fitting leaf axes."""
    centered = points - points.mean(axis=0)
    _, _, frame = np.linalg.svd(centered, full_matrices=False)
    axis = frame[0]
    if axis[np.argmax(np.abs(axis))] < 0:
        axis = -axis
    axial = centered @ axis
    order = np.argsort(axial, kind='stable')
    bins = np.floor((axial[order] - axial.min()) / max_span)
    edges = np.r_[0, np.flatnonzero(bins[1:] != bins[:-1]) + 1, len(points)]
    ordered = points[order]
    counts = np.diff(edges)
    centers = np.add.reduceat(ordered, edges[:-1], axis=0) / counts[:, None]
    offsets = ordered - np.repeat(centers, counts, axis=0)
    radii = np.maximum.reduceat(np.linalg.norm(offsets, axis=1), edges[:-1])
    # For mean μ and R=max|p-μ|, PCA endpoints lie within R of μ and
    # the fitted capsule radius is <=R+padding. Thus 2R+padding encloses
    # the WHOLE eventual capsule even if it protrudes beyond a coarse PCA fit.
    scale = np.maximum.reduceat(np.max(np.abs(ordered), axis=1), edges[:-1])
    slack = 32 * np.finfo(float).eps * (scale + radii + padding + 1.)
    bounds = np.nextafter(2 * radii + padding + slack, np.inf)
    ordered.setflags(write=False)
    leaves = [(ordered, int(start), int(end)) for start, end in zip(edges[:-1], edges[1:])]
    return leaves, centers, bounds


class LazyCapsuleIndex:
    """Exact fine-envelope minimum; fit only leaves that might define it.

    ``point_groups`` are independent point clouds. Every point's padding sphere
    is enclosed, without claiming that an unsampled curve between points is
    covered. Each group is partitioned identically to ``enclosing_capsules`` at
    ``max_span``; local PCA fits are cached within this index only. Construction
    owns its point arrays, so mutations of caller arrays cannot stale the cache.
    """

    def __init__(self, point_groups, padding=.25, max_span=.5):
        if not np.isfinite(padding) or padding < 0 or not np.isfinite(max_span) or max_span <= 0:
            raise ValueError('Capsule padding must be nonnegative and max_span positive and finite')
        self.padding = float(padding)
        self._leaves = []
        centers, bounds, group_ids = [], [], []
        for group_id, group in enumerate(point_groups):
            points = np.array(group, dtype=float, copy=True).reshape(-1, 3)
            if not np.isfinite(points).all():
                raise ValueError('Capsule point clouds must contain finite coordinates')
            if len(points):
                leaves, group_centers, group_bounds = _partition(points, padding, max_span)
                self._leaves.extend(leaves)
                group_ids.append(np.full(len(leaves), group_id, dtype=np.intp))
                centers.append(group_centers)
                bounds.append(group_bounds)
        self.centers = np.concatenate(centers) if centers else np.empty((0, 3))
        self.bounding_radii = np.concatenate(bounds) if bounds else np.empty(0)
        self._group_ids = np.concatenate(group_ids) if group_ids else np.empty(0, dtype=np.intp)
        self.centers.setflags(write=False)
        self.bounding_radii.setflags(write=False)
        self._tree = cKDTree(self.centers)
        self._maximum_bound = float(self.bounding_radii.max()) if len(self) else 0.
        self._starts = np.empty((len(self), 3))
        self._ends = np.empty((len(self), 3))
        self._radii = np.empty(len(self))
        self._fitted = np.zeros(len(self), dtype=bool)
        self.materialized_count = 0

    def __len__(self):
        return len(self._leaves)

    def excluding_groups(self, group_ids):
        """Keep all original envelopes except the named input point groups.

        A caller may supply separately refitted replacement groups when a
        contact exemption removes some points; unchanged groups share one fit.
        """
        excluded = np.isin(self._group_ids, tuple(group_ids))
        excluded.setflags(write=False)
        return _GroupView(self, excluded)

    def _materialize(self, indices):
        for index in np.unique(indices[~self._fitted[indices]]):
            points, begin, end = self._leaves[index]
            capsule = _enclose_group(points[begin:end], self.padding)
            self._starts[index], self._ends[index] = capsule.start, capsule.end
            self._radii[index] = capsule.radius
            self._fitted[index] = True
            self.materialized_count += 1

    def _pair_minimum(self, p, q, radii, moving_indices, static_indices, ceiling, witness=None):
        self._materialize(static_indices)
        gaps = (_segment_distances(p[moving_indices], q[moving_indices],
                                   self._starts[static_indices], self._ends[static_indices])
                - radii[moving_indices] - self._radii[static_indices])
        if witness is not None and gaps.min() < ceiling:
            closest = int(gaps.argmin())
            index = int(static_indices[closest])
            witness[:] = [(int(moving_indices[closest]), index, self._starts[index].copy(),
                           self._ends[index].copy(), self._radii[index])]
        return min(ceiling, float(gaps.min()))

    def minimum_gap(self, moving_capsules, ceiling=1., *, _excluded=None, _witness=None):
        """Return min(ceiling, exact fine-capsule gaps); empty pairs→ceiling.

        A spatial tree returns only centers whose enclosing spheres might reach
        the ceiling. The largest static bound makes this query conservative for
        variable capsule lengths/radii; each returned pair gets its tighter
        bound check before exact fitting. Bound ties are retained. Tree requests
        batch a bounded number of moving capsules; pair-vector buffers remain
        chunked even for dense neighborhoods, without a model-size admission limit.
        """
        best = float(ceiling)
        if np.isnan(best):
            raise ValueError('Capsule clearance ceiling cannot be NaN')
        p, q, radii = _capsule_arrays(moving_capsules)
        if not len(p) or not len(self) or best == -np.inf:
            return best
        centers, bounds = _bounding_spheres(p, q, radii)
        pending_i, pending_j, pending_count = [], [], 0
        moving_start = 0
        while moving_start < len(p):
            # Infinite ceilings need no tree/list allocation. Once an exact
            # chunk establishes a finite minimum, later queries use the tree.
            if np.isinf(best):
                indices, candidates = [moving_start], [range(len(self))]
                moving_start += 1
            else:
                moving_end = min(moving_start + _QUERY_BATCH, len(p))
                indices = np.arange(moving_start, moving_end)
                radius = np.nextafter(bounds[indices] + self._maximum_bound + best, np.inf)
                indices, radius = indices[radius >= 0], radius[radius >= 0]
                candidates = self._tree.query_ball_point(
                    centers[indices], radius, eps=0., return_sorted=False)
                moving_start = moving_end
            for i, j in _candidate_pairs(indices, candidates):
                if _excluded is not None:
                    keep = ~_excluded[j]
                    i, j = i[keep], j[keep]
                distances = np.linalg.norm(centers[i] - self.centers[j], axis=1)
                threshold = bounds[i] + self.bounding_radii[j] + best
                keep = distances <= np.nextafter(threshold, np.inf)
                i, j = i[keep], j[keep]
                offset = 0
                while offset < len(j):
                    count = min(len(j) - offset, _PAIR_CHUNK - pending_count)
                    pending_i.append(i[offset:offset + count])
                    pending_j.append(j[offset:offset + count])
                    pending_count += count
                    offset += count
                    if pending_count == _PAIR_CHUNK:
                        best = self._pair_minimum(p, q, radii, np.concatenate(pending_i),
                                                  np.concatenate(pending_j), best, _witness)
                        pending_i, pending_j, pending_count = [], [], 0
        if pending_count:
            best = self._pair_minimum(p, q, radii, np.concatenate(pending_i),
                                      np.concatenate(pending_j), best, _witness)
        return best
