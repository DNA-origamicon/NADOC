"""Lazy primitive envelopes compared with eager independent pair traversal."""

import numpy as np
import pytest

from backend.core.nanoparticle_capsule_clearance import capsule_pair_gaps, enclosing_capsules
from backend.core.nanoparticle_capsule_envelopes import LazyCapsuleIndex
from backend.core.nanoparticle_capsule_placement import Capsule


def _eager(groups, padding=.25, span=.5):
    return [c for points in groups for c in enclosing_capsules(points, padding, span)]


def _minimum(moving, static, ceiling):
    gaps = capsule_pair_gaps(moving, static)
    return min(ceiling, gaps.min()) if len(gaps) else ceiling


@pytest.mark.parametrize('ceiling', [1., 0., -.3, 12., np.inf])
def test_lazy_queries_match_eager_fine_envelopes(ceiling):
    rng = np.random.default_rng(6149)
    groups = [rng.normal(size=(90, 3)) * [7, .4, .2] + [0, shift, 0]
              for shift in (-5., 0., 5.)]
    groups += [np.empty((0, 3)), np.array([[3., 2., 1.]]), np.ones((5, 3))]
    index = LazyCapsuleIndex(groups)
    eager = _eager(groups)
    assert len(index) == len(eager)
    assert index.materialized_count == 0
    for _ in range(12):
        starts = rng.normal(size=(7, 3)) * [8, 5, 1]
        moving = [Capsule(p, p + d, float(radius)) for p, d, radius in
                  zip(starts, rng.normal(size=(7, 3)), rng.uniform(0, 1, 7))]
        assert index.minimum_gap(moving, ceiling) == pytest.approx(
            _minimum(moving, eager, ceiling), abs=1e-12)


def test_bounds_enclose_entire_eventual_capsules_not_just_cloud_points():
    rng = np.random.default_rng(6150)
    points = rng.normal(size=(300, 3)) * [8, 2, .3]
    index = LazyCapsuleIndex([points])
    eager = _eager([points])
    for c, center, bound in zip(eager, index.centers, index.bounding_radii):
        furthest = max(np.linalg.norm(c.start - center), np.linalg.norm(c.end - center)) + c.radius
        assert furthest <= bound + 1e-12
    # A zero-radius moving point exactly on each fine capsule's outer surface
    # must reach its lazy fit; it cannot be discarded by point-only bounds.
    for c in eager[::7]:
        direction = np.array([0., 0., 1.])
        point = c.start + c.radius * direction
        moving = [Capsule(point, point, 0.)]
        assert index.minimum_gap(moving, 0.) == pytest.approx(
            _minimum(moving, eager, 0.), abs=1e-12)


def test_distant_groups_remain_unfitted_and_repeat_query_reuses_local_fit():
    groups = [np.array([[x, 0., 0.], [x + .1, .05, 0.]]) for x in range(0, 200, 10)]
    index = LazyCapsuleIndex(groups)
    far = np.array([0., 1000., 0.])
    assert index.minimum_gap([Capsule(far, far, 1.)]) == 1.
    assert index.materialized_count == 0
    point = np.zeros(3)
    moving = [Capsule(point, point, .25)]
    gap = index.minimum_gap(moving)
    assert gap == pytest.approx(_minimum(moving, _eager(groups), 1.), abs=1e-12)
    assert index.materialized_count == 1
    assert index.minimum_gap(moving) == gap
    assert index.materialized_count == 1


def test_input_ownership_empty_groups_and_invalid_values():
    points = np.array([[0., 0., 0.], [.1, .1, 0.]])
    eager = _eager([points])
    index = LazyCapsuleIndex([points])
    points[:] += 1000
    moving = [Capsule(np.zeros(3), np.zeros(3), .25)]
    assert index.minimum_gap(moving) == pytest.approx(_minimum(moving, eager, 1.))
    assert not index.centers.flags.writeable
    assert LazyCapsuleIndex([]).minimum_gap(moving, .4) == .4
    assert LazyCapsuleIndex([np.empty((0, 3))]).minimum_gap(moving, .4) == .4
    assert index.minimum_gap([], ceiling=-.1) == -.1
    assert index.minimum_gap(moving, ceiling=-np.inf) == -np.inf
    with pytest.raises(ValueError):
        index.minimum_gap(moving, ceiling=np.nan)
    with pytest.raises(ValueError):
        LazyCapsuleIndex([[[np.nan, 0, 0]]])
    with pytest.raises(ValueError):
        LazyCapsuleIndex([points], max_span=0)
    with pytest.raises(ValueError):
        LazyCapsuleIndex([points], padding=-1)


def test_chunked_queries_reach_later_leaves_and_keep_ceiling_ties():
    groups = [np.array([[float(x), 0., 0.]]) for x in range(190)]
    index = LazyCapsuleIndex(groups)
    moving = [Capsule(np.array([float(x), 0., 0.]), np.array([float(x), 0., 0.]),
                      .5 if x == 189 else 0.) for x in range(190)]
    assert index.minimum_gap(moving) == pytest.approx(-.75)
    point = np.array([1.5, 0., 0.])
    tied = LazyCapsuleIndex([[[0., 0., 0.]]], padding=.25)
    assert tied.minimum_gap([Capsule(point, point, .25)], ceiling=1.) == 1.
    assert tied.materialized_count == 1


def test_spatial_bounds_keep_long_capsules_and_varying_radii():
    groups = [np.array([[0., 0., 0.], [200., 0., 0.]]),
              np.array([[0., 4., 0.]]), np.array([[0., 8., 0.]])]
    index = LazyCapsuleIndex(groups, max_span=500.)
    eager = _eager(groups, span=500.)
    # The long capsule's center is distant, but its end is in contact. A query
    # using just the capsule thickness (rather than its enclosing radius) loses it.
    for center in ([0., -.2, 0.], [200.5, 0., 0.], [0., 4.2, 0.]):
        moving = [Capsule(np.asarray(center), np.asarray(center), .3)]
        for ceiling in (1., 0., -.4, np.inf):
            assert index.minimum_gap(moving, ceiling) == pytest.approx(
                _minimum(moving, eager, ceiling), abs=1e-12)


def test_spatial_queries_handle_point_ties_and_negative_reach():
    point = np.zeros(3)
    point_index = LazyCapsuleIndex([[point]], padding=0.)
    # The eager fitter rounds zero radius outward by one subnormal ULP.
    point_capsule = [Capsule(point, point, 0.)]
    assert point_index.minimum_gap(point_capsule, ceiling=0.) == _minimum(
        point_capsule, _eager([[point]], padding=0.), 0.)
    assert point_index.materialized_count == 1
    index = LazyCapsuleIndex([[point]], padding=.25)
    moving = [Capsule(point, point, .25)]
    assert index.minimum_gap(moving, ceiling=-2.) == -2.
    assert index.materialized_count == 0
    assert index.minimum_gap(moving, ceiling=-.499999999) == -.5
    assert index.materialized_count == 1


def test_spatial_candidates_keep_exact_vector_buffers_bounded(monkeypatch):
    import backend.core.nanoparticle_capsule_envelopes as envelopes
    monkeypatch.setattr(envelopes, '_PAIR_CHUNK', 5)
    groups = [np.array([[float(x), 0., 0.]]) for x in range(20)]
    eager = _eager(groups)
    index = LazyCapsuleIndex(groups)
    moving = [Capsule(np.zeros(3), np.zeros(3), 50.),
              Capsule(np.array([19., 0., 0.]), np.array([19., 0., 0.]), 51.)]
    original = envelopes._segment_distances
    sizes = []
    def observed(p, q, r, s):
        sizes.append(len(p))
        return original(p, q, r, s)
    monkeypatch.setattr(envelopes, '_segment_distances', observed)
    assert index.minimum_gap(moving, np.inf) == pytest.approx(_minimum(moving, eager, np.inf))
    assert len(sizes) > 1
    assert max(sizes) <= 5


@pytest.mark.parametrize('ceiling', [1., -.3, np.inf])
def test_shared_index_group_exclusions_match_rebuilt_root_obstacles(ceiling):
    rng = np.random.default_rng(6151)
    groups = [rng.normal(size=(70, 3)) * [5, .4, .2] + [0, y, 0]
              for y in (-4., 0., 4.)]
    index = LazyCapsuleIndex(groups)
    # A root contact exemption removes only nearby points in one host group.
    replacement = groups[1][np.linalg.norm(groups[1], axis=1) > 2.]
    root_index = index.excluding_groups([1])
    replacement_index = LazyCapsuleIndex([replacement])
    eager = _eager([groups[0], replacement, groups[2]])
    for _ in range(8):
        starts = rng.normal(size=(5, 3)) * [5, 3, 1]
        moving = [Capsule(p, p + d, .3) for p, d in zip(starts, rng.normal(size=(5, 3)))]
        observed = min(root_index.minimum_gap(moving, ceiling),
                       replacement_index.minimum_gap(moving, ceiling))
        assert observed == pytest.approx(_minimum(moving, eager, ceiling), abs=1e-12)
        # A root-specific view must not remove contacts from the base index.
        assert index.minimum_gap(moving, ceiling) == pytest.approx(
            _minimum(moving, _eager(groups), ceiling), abs=1e-12)


def test_group_views_share_fitted_leaves_without_changing_other_views():
    index = LazyCapsuleIndex([[[0., 0., 0.]], [], [[3., 0., 0.]]])
    point = np.zeros(3)
    moving = [Capsule(point, point, .25)]
    assert index.excluding_groups([0]).minimum_gap(moving) == 1.
    assert index.materialized_count == 0
    assert index.excluding_groups([2]).minimum_gap(moving) == -.5
    assert index.materialized_count == 1
    assert index.minimum_gap(moving) == -.5
    assert index.materialized_count == 1
    assert index.excluding_groups([0, 1, 2]).minimum_gap(moving, np.inf) == np.inf


def test_batched_queries_preserve_late_contacts_masks_and_exact_witness(monkeypatch):
    import backend.core.nanoparticle_capsule_envelopes as envelopes
    monkeypatch.setattr(envelopes, '_QUERY_BATCH', 3)
    monkeypatch.setattr(envelopes, '_PAIR_CHUNK', 5)
    groups = [np.array([[3. * x, 0., 0.]]) for x in range(11)]
    index = LazyCapsuleIndex(groups)
    original_tree = index._tree
    requests = []

    class ObservedTree:
        def query_ball_point(self, centers, radii, **kwargs):
            requests.append(len(centers))
            assert centers.shape == (len(radii), 3)
            return original_tree.query_ball_point(centers, radii, **kwargs)

    index._tree = ObservedTree()
    moving = [Capsule(np.array([3. * x, .8, 0.]), np.array([3. * x, .8, 0.]), .2)
              for x in range(11)]
    # The first exact overlap is excluded; the valid deepest contact is in the
    # last moving batch and must survive both pair-buffer boundaries and masks.
    moving[0] = Capsule(np.zeros(3), np.zeros(3), 1.)
    point = np.array([30., .1, 0.])
    moving[-1] = Capsule(point, point, .2)
    witness = []
    gap = index.excluding_groups([0]).minimum_gap(moving, _witness=witness)
    assert gap == pytest.approx(_minimum(moving, _eager(groups[1:]), 1.), abs=1e-12)
    assert requests == [3, 3, 3, 2]
    i, j, p, q, radius = witness[0]
    assert i == 10 and j == 10
    assert gap == pytest.approx(capsule_pair_gaps([moving[i]], [Capsule(p, q, radius)])[0])


def test_batched_dense_candidate_filters_keep_exact_buffers_bounded(monkeypatch):
    import backend.core.nanoparticle_capsule_envelopes as envelopes
    monkeypatch.setattr(envelopes, '_QUERY_BATCH', 3)
    monkeypatch.setattr(envelopes, '_PAIR_CHUNK', 7)
    groups = [np.array([[.01 * x, 0., 0.]]) for x in range(40)]
    index = LazyCapsuleIndex(groups)
    moving = [Capsule(np.array([.02 * x, .3, 0.]), np.array([.02 * x, .3, 0.]), .2)
              for x in range(7)]
    original = envelopes._segment_distances
    sizes = []

    def observed(p, q, r, s):
        sizes.append(len(p))
        return original(p, q, r, s)

    monkeypatch.setattr(envelopes, '_segment_distances', observed)
    assert index.minimum_gap(moving) == pytest.approx(_minimum(moving, _eager(groups), 1.))
    assert len(sizes) > 1 and max(sizes) <= 7
