"""Display interpolation must retain point values even in tiny adaptive cells."""
import copy
import numpy as np
import pytest
from backend.rendering.em_interpolation import with_display_tetrahedra
from backend.rendering import em_interpolation as interpolation


@pytest.fixture(autouse=True)
def isolated_cache():
    interpolation._connectivity.clear()
    yield
    interpolation._connectivity.clear()


def test_adaptive_connectivity_keeps_tiny_hotspot_and_source_values():
    points = [[x, y, z] for x in (-10, 10) for y in (-10, 10) for z in (-10, 10)]
    points += [[0, 0, 0], [.001, 0, 0], [0, .001, 0], [0, 0, .001]]
    source = dict(sampling={'layout': 'octree'}, sample_positions_nm=points,
                  intensity=[1]*8+[100, 1, 1, 1], outside=[True]*12)
    before = copy.deepcopy(source)
    result = with_display_tetrahedra(source)
    assert source == before
    assert result['intensity'] is source['intensity']
    cells = np.asarray(result['display_tetrahedra'])
    assert set(cells.ravel()) == set(range(12))
    vertices = np.asarray(points)[cells]
    assert np.all(np.linalg.det(vertices[:, 1:] - vertices[:, :1]) != 0)
    # Barycentric interpolation at each original vertex reproduces its value.
    for cell in cells:
        p = np.asarray(points)[cell]
        weights = np.linalg.solve(np.vstack((p.T, np.ones(4))), np.r_[points[cell[0]], 1])
        assert np.isclose(weights @ np.asarray(source['intensity'])[cell], source['intensity'][cell[0]])


def test_uniform_result_is_unchanged():
    source = {'sampling': {'layout': 'uniform'}}
    assert with_display_tetrahedra(source) is source


def test_trajectory_response_adds_connectivity_without_mutating_archive(monkeypatch):
    import json
    from backend.api import em_trajectory_jobs
    source = dict(sampling={'layout': 'octree'}, sample_positions_nm=np.array(
        [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=float),
        intensity=np.array([100., 1., 1., 1.]), outside=np.ones(4, dtype=bool))
    monkeypatch.setattr(em_trajectory_jobs, 'read_frame', lambda path, ordinal: source)
    result = json.loads(em_trajectory_jobs.encode_frame('unused', 0))
    assert sorted(result['display_tetrahedra'][0]) == [0, 1, 2, 3]
    assert result['intensity'] == [100., 1., 1., 1.]
    assert 'display_tetrahedra' not in source


def field():
    return dict(sampling={'layout': 'octree'}, sample_positions_nm=np.eye(4, 3),
                intensity=[100, 1, 1, 1], outside=[True]*4,
                timing_seconds={'field_grid': .2})


def test_reuse_only_connectivity_not_values_mask_pose_or_timings():
    source = field()
    first = with_display_tetrahedra(source)
    assert not first['display_connectivity']['cache_hit']
    source.update(intensity=[1, 90, 1, 1], outside=[False, True, True, True],
                  origin_nm=[10, 20, 30], basis=[[0, 1, 0], [1, 0, 0], [0, 0, 1]])
    second = with_display_tetrahedra(source)
    assert second['display_connectivity']['cache_hit']
    assert first['display_tetrahedra'] == second['display_tetrahedra']
    assert second['intensity'] == [1, 90, 1, 1]
    assert second['outside'][0] is False
    assert second['origin_nm'] == [10, 20, 30]
    assert source['timing_seconds'] == {'field_grid': .2}
    assert second['timing_seconds']['field_grid'] == .2
    first['display_tetrahedra'][0][0] = 999
    assert 999 not in with_display_tetrahedra(source)['display_tetrahedra'][0]


def test_coordinate_changes_order_and_invalid_inputs_cannot_reuse_stale_cells():
    source = field()
    with_display_tetrahedra(source)
    source['sample_positions_nm'][0, 0] += 1e-12
    assert not with_display_tetrahedra(source)['display_connectivity']['cache_hit']
    source['sample_positions_nm'] = source['sample_positions_nm'][::-1]
    assert not with_display_tetrahedra(source)['display_connectivity']['cache_hit']
    for points in ([[1, 2]], [[np.nan, 0, 0]]*4, [[0, 0, 0]]*4):
        with pytest.raises(ValueError):
            with_display_tetrahedra({**source, 'sample_positions_nm': points})


def test_cache_memory_lru_and_immutable_packed_buffers():
    points = field()['sample_positions_nm']
    cache = interpolation.ConnectivityCache(max_bytes=240, max_entries=2)
    a, hit = cache.get(points)
    assert not hit
    with pytest.raises(ValueError):
        a.setflags(write=True)
    cache.get(points*2)
    assert cache.get(points)[1]
    cache.get(points*3)
    assert cache.bytes <= 240 and len(cache.entries) == 2
    assert not cache.get(points*2)[1]  # least recently used was evicted
    tiny = interpolation.ConnectivityCache(max_bytes=1)
    assert not tiny.get(points)[1] and not tiny.get(points)[1]
    assert tiny.bytes == 0
    cache.clear()
    assert cache.bytes == 0 and not cache.entries


def test_simultaneous_misses_build_once(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import time
    original = interpolation._triangulate
    calls = []
    def triangulate(points):
        calls.append(1)
        time.sleep(.02)
        return original(points)
    monkeypatch.setattr(interpolation, '_triangulate', triangulate)
    cache = interpolation.ConnectivityCache()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: cache.get(field()['sample_positions_nm']), range(4)))
    assert len(calls) == 1
    assert sum(hit for _, hit in results) == 3


def test_packed_json_preserves_schema_precision_and_cache():
    import json
    source = field()
    source['intensity'] = np.array([100.123456789123, 1., 1., 1.])
    source['outside'] = np.ones(4, dtype=bool)
    first = json.loads(interpolation.encode_display_result(source))
    second = json.loads(interpolation.encode_display_result(source))
    assert first['display_tetrahedra'] == second['display_tetrahedra']
    assert first['intensity'][0] == source['intensity'][0]
    assert second['display_connectivity']['cache_hit']
    assert isinstance(second['display_tetrahedra'][0], list)
    assert second['outside'] == [True]*4


def test_cold_connectivity_matches_existing_qhull_and_fallback(monkeypatch):
    from scipy.spatial import Delaunay, QhullError
    points = np.random.default_rng(42).normal(size=(80, 3))
    expected = Delaunay(points).simplices
    np.testing.assert_array_equal(interpolation._triangulate(points), expected)
    calls = []
    def fallback(points, qhull_options):
        calls.append(qhull_options)
        if qhull_options is None:
            raise QhullError('exercise existing fallback')
        return Delaunay(points, qhull_options=qhull_options)
    monkeypatch.setattr(interpolation, 'Delaunay', fallback)
    cells = interpolation._triangulate(points)
    assert set(cells.ravel()) == set(range(80))
    assert calls == [None, 'QJ Qbb Qc Q12']
