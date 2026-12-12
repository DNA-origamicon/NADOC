"""Finite-capsule arithmetic independent of molecular topology and models.

Capsules conservatively enclose the supplied point balls. This module neither
selects contact exclusions nor assumes that disconnected point samples describe
the unsampled curve between them; those decisions belong to the caller.
"""

import numpy as np

from backend.core.nanoparticle_capsule_placement import Capsule


def _dot(a, b):
    return np.einsum('...i,...i->...', a, b)


def _point_segment_squared(offset, direction, length2):
    fraction = np.divide(_dot(offset, direction), length2,
                         out=np.zeros_like(length2), where=length2 > 0)
    residual = offset - np.clip(fraction, 0, 1)[..., None] * direction
    return _dot(residual, residual)


def _segment_distances(p, q, r, s):
    """Distance minimum is at an interior stationary point or one of four edges."""
    u, v, w = q - p, s - r, p - r
    a, c = _dot(u, u), _dot(v, v)
    normal = np.cross(u, v)
    denominator = _dot(normal, normal)
    # Cross products avoid cancellation in a*c-(u.v)**2 near parallel axes.
    # No length/angle cutoff: short segments and nearly parallel crossings still
    # have interior minima. Exactly parallel/point cases use the boundary terms.
    t = np.divide(_dot(np.cross(v, w), normal), denominator,
                  out=np.zeros_like(denominator), where=denominator > 0)
    z = np.divide(_dot(np.cross(u, w), normal), denominator,
                  out=np.zeros_like(denominator), where=denominator > 0)
    valid = (denominator > 0) & (t >= 0) & (t <= 1) & (z >= 0) & (z <= 1)
    residual = w + np.where(valid, t, 0)[..., None] * u - np.where(valid, z, 0)[..., None] * v
    best = np.where(valid, _dot(residual, residual), np.inf)
    for offset, direction, length2 in ((w, v, c), (w + u, v, c),
                                        (-w, u, a), (v - w, u, a)):
        best = np.minimum(best, _point_segment_squared(offset, direction, length2))
    return np.sqrt(best)


def segment_distances(p, q, r, s):
    """Exact axis distances for broadcastable endpoint arrays ending in size 3.

    Includes crossing, parallel and zero-length segments. A scalar endpoint pair
    returns a scalar; e.g. ``(M, 1, 3)`` and ``(1, N, 3)`` produce ``(M, N)``.
    """
    points = [np.asarray(x, dtype=float) for x in (p, q, r, s)]
    if any(x.ndim == 0 or x.shape[-1] != 3 or not np.isfinite(x).all() for x in points):
        raise ValueError('Capsule endpoints must be finite three-dimensional coordinates')
    return _segment_distances(*np.broadcast_arrays(*points))


def _capsule_arrays(capsules):
    capsules = tuple(capsules)
    starts = np.asarray([c.start for c in capsules], dtype=float)
    ends = np.asarray([c.end for c in capsules], dtype=float)
    radii = np.asarray([c.radius for c in capsules], dtype=float)
    if not capsules:
        return starts.reshape(0, 3), ends.reshape(0, 3), radii
    if starts.shape != (len(capsules), 3) or ends.shape != starts.shape or radii.ndim != 1:
        raise ValueError('Each capsule needs two three-dimensional endpoints and one radius')
    if not (np.isfinite(starts).all() and np.isfinite(ends).all()
            and np.isfinite(radii).all() and (radii >= 0).all()):
        raise ValueError('Capsules require finite endpoints and nonnegative finite radii')
    return starts, ends, radii


def capsule_pair_gaps(moving_capsules, static_capsules):
    """Flattened moving-major signed gaps for every pair of finite capsules.

    ``result[i * len(static_capsules) + j]`` equals the finite-axis distance minus
    both radii. Negative means overlap. Empty collections return an empty array.
    The required output is O(M*N), but temporary vector arrays are chunked; this
    is a memory scheduling choice, not a model size or collision admission limit.
    """
    p, q, moving_radii = _capsule_arrays(moving_capsules)
    r, s, static_radii = _capsule_arrays(static_capsules)
    count = len(p) * len(r)
    result = np.empty(count, dtype=float)
    for begin in range(0, count, 32768):
        end = min(count, begin + 32768)
        pair = np.arange(begin, end)
        i, j = np.divmod(pair, len(r))
        result[begin:end] = (_segment_distances(p[i], q[i], r[j], s[j])
                             - moving_radii[i] - static_radii[j])
    return result


def _bounding_spheres(starts, ends, radii):
    centers = .5 * starts + .5 * ends
    half_lengths = np.maximum(np.linalg.norm(starts - centers, axis=1),
                              np.linalg.norm(ends - centers, axis=1))
    # Pad only the broad phase for coordinate/norm rounding. Exact returned gaps
    # still use the original capsule radii. Large coordinates loosen this bound
    # instead of risking a missed contact at its floating-point boundary.
    scale = np.maximum(np.max(np.abs(starts), axis=1), np.max(np.abs(ends), axis=1))
    slack = 16 * np.finfo(float).eps * (scale + half_lengths + radii + 1.)
    return centers, np.nextafter(half_lengths + radii + slack, np.inf)


class CapsuleIndex:
    """Prepared static capsule bounds for capped minimum-clearance queries.

    Sphere separation is a lower bound on capsule separation. Only pairs whose
    lower bound could reach the current minimum need exact finite-axis distance.
    The broad phase remains O(M*N); this lightweight index avoids repeated static
    preparation and most exact tests, without relying on global caches or model
    identities. All static arrays are owned, and source edits need a new index.
    """

    def __init__(self, capsules):
        self.starts, self.ends, self.radii = _capsule_arrays(capsules)
        if len(self.radii):
            self.centers, self.bounding_radii = _bounding_spheres(
                self.starts, self.ends, self.radii)
        else:
            self.centers = np.empty((0, 3))
            self.bounding_radii = np.empty(0)
        for array in (self.starts, self.ends, self.radii, self.centers, self.bounding_radii):
            array.setflags(write=False)

    def minimum_gap(self, moving_capsules, ceiling=1., *, _witness=None):
        """Return min(ceiling, every exact gap); empty pairs return ceiling.

        Broad-phase ties are retained, including touching/penetrating capsules.
        A finite negative ceiling is supported; +inf requests the exact global
        minimum. Chunking bounds temporary memory without limiting model size.
        """
        best = float(ceiling)
        if np.isnan(best):
            raise ValueError('Capsule clearance ceiling cannot be NaN')
        p, q, radii = _capsule_arrays(moving_capsules)
        if not len(p) or not len(self.starts) or best == -np.inf:
            return best
        centers, bounds = _bounding_spheres(p, q, radii)
        moving_step = max(1, 32768 // min(len(self.starts), 32768))
        for moving_start in range(0, len(p), moving_step):
            moving_end = min(moving_start + moving_step, len(p))
            mc = centers[moving_start:moving_end]
            mb = bounds[moving_start:moving_end]
            static_step = max(1, 32768 // len(mc))
            for static_start in range(0, len(self.starts), static_step):
                static_end = min(static_start + static_step, len(self.starts))
                offset = mc[:, None, :] - self.centers[None, static_start:static_end, :]
                distances = np.linalg.norm(offset, axis=2)
                threshold = mb[:, None] + self.bounding_radii[None, static_start:static_end] + best
                # Round the threshold outward after addition as well. A tie is
                # evaluated exactly rather than silently discarded as clearance.
                i, j = np.nonzero(distances <= np.nextafter(threshold, np.inf))
                if len(i):
                    i, j = i + moving_start, j + static_start
                    gaps = (_segment_distances(p[i], q[i], self.starts[j], self.ends[j])
                            - radii[i] - self.radii[j])
                    if _witness is not None and gaps.min() < best:
                        closest = int(gaps.argmin())
                        index = int(j[closest])
                        _witness[:] = [(int(i[closest]), index, self.starts[index],
                                       self.ends[index], self.radii[index])]
                    best = min(best, float(gaps.min()))
        return best


def _enclose_group(points, padding):
    middle = points.mean(axis=0)
    centered = points - middle
    _, _, frame = np.linalg.svd(centered, full_matrices=False)
    axis = frame[0]
    axial = centered @ axis
    start, end = middle + axial.min() * axis, middle + axial.max() * axis
    delta = end - start
    # Recheck the rounded endpoints actually returned, not only the PCA residual.
    distances = _point_segment_squared(points - start, delta,
                                       np.full(len(points), delta @ delta))
    radius = np.nextafter(float(np.sqrt(distances.max()) + padding), np.inf)
    return Capsule(start, end, radius)


def enclosing_capsules(points, padding=.25, max_span=3.):
    """Enclose point balls with short, individually fitted capsules.

    Sort on the cloud's principal axis, partition its coordinates into intervals
    of width ``max_span``, then fit a capsule to each occupied interval. Every
    supplied point plus its ``padding`` sphere lies inside at least one capsule.
    Each interval gets its own principal axis for a tighter curved-cloud fit;
    ``max_span`` bounds the partition width, not the final local axis length.
    Empty clouds return [], and one/repeated points become a sphere. The inputs
    are untouched. Construction costs O(P log P); retain/reuse the result when
    its source geometry has not changed.
    """
    if not np.isfinite(padding) or padding < 0 or not np.isfinite(max_span) or max_span <= 0:
        raise ValueError('Capsule padding must be nonnegative and max_span positive and finite')
    points = np.asarray(points, dtype=float).reshape(-1, 3)
    if not np.isfinite(points).all():
        raise ValueError('Capsule point clouds must contain finite coordinates')
    if not len(points):
        return []
    centered = points - points.mean(axis=0)
    _, _, frame = np.linalg.svd(centered, full_matrices=False)
    axis = frame[0]
    # Fix the arbitrary SVD sign so the grouping/order does not flip with it.
    if axis[np.argmax(np.abs(axis))] < 0:
        axis = -axis
    axial = centered @ axis
    order = np.argsort(axial, kind='stable')
    bins = np.floor((axial[order] - axial.min()) / max_span)
    boundaries = np.flatnonzero(bins[1:] != bins[:-1]) + 1
    return [_enclose_group(points[group], padding) for group in np.split(order, boundaries)]
