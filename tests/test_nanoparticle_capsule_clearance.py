"""Geometry-only oracles; these fixtures do not author molecular structures."""

import numpy as np
import pytest

from backend.core.nanoparticle_capsule_clearance import (
    CapsuleIndex,
    capsule_pair_gaps,
    enclosing_capsules,
    segment_distances,
)
from backend.core.nanoparticle_capsule_placement import Capsule


def _point_distance(point, start, end):
    direction = end - start
    length2 = direction @ direction
    t = np.clip((point - start) @ direction / length2, 0, 1) if length2 else 0
    return np.linalg.norm(point - start - t * direction)


def _scalar_distance(p, q, r, s):
    """Independent constrained quadratic oracle using scalar boundary minima."""
    u, v, w = q - p, s - r, p - r
    distances = [_point_distance(p, r, s), _point_distance(q, r, s),
                 _point_distance(r, p, q), _point_distance(s, p, q)]
    matrix = np.array([[u @ u, -u @ v], [-u @ v, v @ v]])
    if abs(np.linalg.det(matrix)) > 1e-12:
        a, b = np.linalg.solve(matrix, [-u @ w, v @ w])
        if 0 <= a <= 1 and 0 <= b <= 1:
            distances.append(np.linalg.norm(w + a * u - b * v))
    return min(distances)


@pytest.mark.parametrize('p,q,r,s,expected', [
    ([0, 0, 0], [2, 0, 0], [1, -1, 0], [1, 1, 0], 0),
    ([0, 0, 0], [2, 0, 0], [1, 3, 0], [3, 3, 0], 3),
    ([0, 0, 0], [2, 0, 0], [3, 0, 0], [1, 0, 0], 0),
    ([0, 0, 0], [1, 0, 0], [2, 1, 0], [2, 2, 0], np.sqrt(2)),
    ([0, 0, 0], [0, 0, 0], [0, 3, 4], [0, 3, 4], 5),
    ([1, 1, 0], [1, 1, 0], [0, 0, 0], [2, 0, 0], 1),
    ([0, 0, 0], [2, 0, 0], [1, -1, 3], [1, 1, 3], 3),
])
def test_segment_boundaries_and_degenerate_spheres(p, q, r, s, expected):
    np.testing.assert_allclose(segment_distances(p, q, r, s), expected, atol=1e-14)
    np.testing.assert_allclose(segment_distances(s, r, q, p), expected, atol=1e-14)


def test_near_parallel_interior_crossing_and_very_short_segments():
    p = np.array([[0, 0, 0], [0, 0, 0]], dtype=float)
    q = np.array([[100, 0, 0], [1e-10, 0, 0]])
    r = np.array([[0, -5e-11, 1e-13], [5e-11, -1e-10, 2e-12]])
    s = np.array([[100, 5e-11, 1e-13], [5e-11, 1e-10, 2e-12]])
    np.testing.assert_allclose(segment_distances(p, q, r, s), [1e-13, 2e-12],
                               rtol=1e-12, atol=1e-24)


def test_vectorized_distances_match_independent_scalar_oracle():
    rng = np.random.default_rng(16042)
    endpoints = rng.normal(size=(4, 300, 3)) * 5
    expected = [_scalar_distance(*pair) for pair in zip(*endpoints)]
    np.testing.assert_allclose(segment_distances(*endpoints), expected, atol=1e-12)
    np.testing.assert_allclose(segment_distances(*endpoints[::-1]), expected, atol=1e-12)


def test_endpoint_broadcasting():
    p = np.array([[0., 0., 0.], [0., 2., 0.]])[:, None, :]
    r = np.array([[0., 0., 1.], [0., 0., 3.], [0., 0., 5.]])[None, :, :]
    expected = np.sqrt(np.array([0., 2.])[:, None] ** 2 + np.array([1., 3., 5.]) ** 2)
    np.testing.assert_allclose(segment_distances(p, p + [1., 0., 0.], r,
                                                r + [1., 0., 0.]), expected)


def test_capsule_pair_order_radii_and_rigid_motion():
    moving = [Capsule(np.array([0., 0., 0.]), np.array([2., 0., 0.]), .5),
              Capsule(np.array([2., 3., 0.]), np.array([2., 3., 0.]), 1.)]
    static = [Capsule(np.array([1., -1., 0.]), np.array([1., 1., 0.]), .25),
              Capsule(np.array([0., 0., 3.]), np.array([2., 0., 3.]), .75)]
    expected = [_scalar_distance(a.start, a.end, b.start, b.end) - a.radius - b.radius
                for a in moving for b in static]
    np.testing.assert_allclose(capsule_pair_gaps(moving, static), expected)
    rotation, _ = np.linalg.qr(np.random.default_rng(42).normal(size=(3, 3)))
    def transform(c):
        return Capsule(c.start @ rotation + [11, -20, 3],
                       c.end @ rotation + [11, -20, 3], c.radius)
    np.testing.assert_allclose(capsule_pair_gaps(list(map(transform, moving)),
                                               list(map(transform, static))), expected,
                               atol=1e-12)
    assert capsule_pair_gaps([], static).shape == (0,)
    assert capsule_pair_gaps(moving, []).shape == (0,)


def test_pair_chunks_preserve_all_pairs_and_order():
    # Cross the temporary-work chunk boundary without a large geometry fixture.
    centers = np.column_stack([np.arange(190), np.zeros((190, 2))])
    spheres = [Capsule(p, p, .2) for p in centers]
    expected = np.abs(np.arange(190)[:, None] - np.arange(190)[None, :]) - .4
    np.testing.assert_allclose(capsule_pair_gaps(spheres, spheres), expected.ravel())


@pytest.mark.parametrize('ceiling', [1., 0., -.4, 20., np.inf])
def test_prepared_index_matches_all_pair_oracle(ceiling):
    rng = np.random.default_rng(7105)
    def capsules(count):
        starts = rng.normal(size=(count, 3)) * 20
        ends = starts + rng.normal(size=(count, 3)) * 3
        ends[::7] = starts[::7]
        return [Capsule(a, b, radius) for a, b, radius in
                zip(starts, ends, rng.uniform(0, 2, count))]
    static = capsules(140)
    index = CapsuleIndex(static)
    for _ in range(15):
        moving = capsules(9)
        expected = min(ceiling, capsule_pair_gaps(moving, static).min())
        assert index.minimum_gap(moving, ceiling) == pytest.approx(expected, abs=1e-12)


def test_prepared_bounds_include_capsule_ends_and_touching_spheres():
    static = [Capsule(np.array([0., 0., 0.]), np.array([200., 0., 0.]), .4)]
    index = CapsuleIndex(static)
    for center, radius, ceiling in [([200., 0., 0.], .2, 1.),
                                     ([200.7, 0., 0.], .3, 0.),
                                     ([200.7 + 1e-13, 0., 0.], .3, 0.),
                                     ([200.7 - 1e-13, 0., 0.], .3, 0.),
                                     ([201.7, 0., 0.], .3, 1.)]:
        sphere = Capsule(np.array(center), np.array(center), radius)
        expected = min(ceiling, capsule_pair_gaps([sphere], static).min())
        assert index.minimum_gap([sphere], ceiling) == pytest.approx(expected, abs=1e-14)


def test_index_culls_distant_pairs_and_keeps_exact_ceiling_ties(monkeypatch):
    import backend.core.nanoparticle_capsule_clearance as clearance
    point = np.zeros(3)
    moving = [Capsule(point, point, .5)]
    distant = [Capsule(point + [100 + i, 0, 0], point + [101 + i, 0, 0], .5)
               for i in range(100)]
    original = clearance._segment_distances
    calls = []
    def observed(p, q, r, s):
        calls.append(len(p))
        return original(p, q, r, s)
    monkeypatch.setattr(clearance, '_segment_distances', observed)
    assert CapsuleIndex(distant).minimum_gap(moving) == 1.
    assert calls == []
    at_ceiling = Capsule(np.array([2., 0., 0.]), np.array([2., 0., 0.]), .5)
    assert CapsuleIndex([*distant, at_ceiling]).minimum_gap(moving) == 1.
    assert calls == [1]


def test_prepared_index_owns_arrays_and_handles_empty_and_chunked_queries():
    centers = np.column_stack([np.arange(190), np.zeros((190, 2))]).astype(float)
    spheres = [Capsule(p, p, .2) for p in centers]
    index = CapsuleIndex(spheres)
    centers[:] += 1000
    moving = [Capsule(np.array([2., 0., 0.]), np.array([2., 0., 0.]), .3)]
    assert index.minimum_gap(moving) == pytest.approx(-.5)
    assert not index.starts.flags.writeable
    assert index.minimum_gap([]) == 1.
    assert CapsuleIndex([]).minimum_gap(moving, ceiling=.2) == .2
    assert index.minimum_gap(moving, ceiling=-np.inf) == -np.inf
    # 190*190 exceeds one temporary chunk; the closest pair is in the last block.
    moving = [Capsule(np.array([float(i), 0., 0.]), np.array([float(i), 0., 0.]),
                      .3 if i == 189 else .1) for i in range(190)]
    assert index.minimum_gap(moving) == pytest.approx(-.5)
    with pytest.raises(ValueError):
        index.minimum_gap(moving, ceiling=np.nan)


@pytest.mark.parametrize('cloud', [
    np.empty((0, 3)), np.array([[2., 3., 4.]]), np.full((8, 3), 4.),
    np.column_stack([np.linspace(-10, 10, 100), np.zeros((100, 2))]),
    np.random.default_rng(33).normal(size=(200, 3)) * [10, 1, .3],
    np.column_stack([np.linspace(-8, 8, 150),
                     np.sin(np.linspace(-8, 8, 150)), np.zeros(150)]),
])
def test_segmented_capsules_contain_every_point_with_padding(cloud):
    capsules = enclosing_capsules(cloud, padding=.3, max_span=2.)
    if not len(cloud):
        assert capsules == []
        return
    for point in cloud:
        # A point plus a radius-padding ball must fit wholly inside one capsule.
        assert min(_point_distance(point, c.start, c.end) - c.radius
                   for c in capsules) <= -.3 + 1e-12
    assert len(capsules) <= len(cloud)


def test_segmentation_is_tighter_than_one_capsule_for_a_curved_cloud():
    x = np.linspace(-10, 10, 101)
    cloud = np.column_stack([x, .05 * x ** 2, np.zeros_like(x)])
    capsules = enclosing_capsules(cloud, padding=.2, max_span=2.)
    assert len(capsules) > 1
    assert max(c.radius for c in capsules) < .25
    assert Capsule.enclosing(cloud, padding=.2).radius > 2
    line = enclosing_capsules(np.column_stack([x, np.zeros((len(x), 2))]),
                              padding=.2, max_span=2.)
    assert max(np.linalg.norm(c.end - c.start) for c in line) <= 2 + 1e-12
    np.testing.assert_allclose([c.radius for c in line], .2)


@pytest.mark.parametrize('kwargs', [{'padding': -1}, {'padding': np.nan},
                                   {'max_span': 0}, {'max_span': np.inf}])
def test_invalid_enclosure_parameters_are_rejected(kwargs):
    with pytest.raises(ValueError):
        enclosing_capsules([[0, 0, 0]], **kwargs)


def test_invalid_primitive_geometry_is_rejected():
    with pytest.raises(ValueError):
        enclosing_capsules([[np.nan, 0, 0]])
    with pytest.raises(ValueError):
        segment_distances([np.inf, 0, 0], [0, 0, 0], [0, 0, 0], [1, 0, 0])
    with pytest.raises(ValueError):
        capsule_pair_gaps([Capsule(np.zeros(3), np.zeros(3), -1)],
                          [Capsule(np.zeros(3), np.zeros(3), 1)])
    with pytest.raises(ValueError):
        capsule_pair_gaps([Capsule(np.zeros((2, 3)), np.zeros((2, 3)), 1)], [])
