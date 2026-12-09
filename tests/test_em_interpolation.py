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


def test_tile_boundary_samples_close_hull_without_changing_cell_values():
    boundary=[[x,y,z] for x in (0.,1.) for y in (0.,1.) for z in (0.,1.)]
    source={'sampling':{'layout':'octree'},'sample_positions_nm':[[.5,.5,.5]],'intensity':[42.], 'outside':[True],
            'interpolation_boundary':{'positions_nm':boundary,'intensity':[1.]*8,'outside':[True]*8}}
    result=with_display_tetrahedra(source,arrays=True)
    assert result['intensity']==[42.]
    assert len(result['display_positions_nm'])==9
    assert result['display_intensity'][0]==42.
    vertices=result['display_positions_nm'][result['display_tetrahedra']]
    volume=np.abs(np.linalg.det(vertices[:,1:]-vertices[:,:1])).sum()/6
    assert volume==pytest.approx(1.)


def test_smooth_cutoff_only_culls_cells_that_cannot_contribute(monkeypatch):
    source = field()
    full = with_display_tetrahedra(source, arrays=True)
    filtered = with_display_tetrahedra(source, arrays=True, minimum=3)
    np.testing.assert_array_equal(filtered['display_tetrahedra'], full['display_tetrahedra'])
    # A masked hotspot cannot contribute. No triangulation is needed for an
    # entirely dark tile, but the original intensity/mask remain available.
    source['outside'][0] = False
    monkeypatch.setattr(interpolation._connectivity, 'get', lambda _: pytest.fail('dark tile triangulated'))
    dark = with_display_tetrahedra(source, arrays=True, minimum=3)
    assert dark['display_tetrahedra'].shape == (0, 4)
    assert dark['intensity'] == [100, 1, 1, 1]
    assert dark['outside'] == [False, True, True, True]


def test_cutoff_keeps_exact_boundary_hotspot_and_rechecks_changed_threshold():
    source = dict(sampling={'layout': 'octree'}, sample_positions_nm=[[.5, .5, .5]],
        intensity=[1.], outside=[True], interpolation_boundary={
            'positions_nm': [[x,y,z] for x in (0.,1.) for y in (0.,1.) for z in (0.,1.)],
            'intensity': [20.] + [1.]*7, 'outside': [True]*8})
    full = with_display_tetrahedra(source, arrays=True)
    bright = with_display_tetrahedra(source, arrays=True, minimum=3)
    expected = full['display_tetrahedra'][np.any(full['display_tetrahedra'] == 1, axis=1)]
    np.testing.assert_array_equal(bright['display_tetrahedra'], expected)
    assert len(bright['display_tetrahedra']) > 0
    assert not len(with_display_tetrahedra(source, arrays=True, minimum=20)['display_tetrahedra'])
    np.testing.assert_array_equal(with_display_tetrahedra(source, arrays=True)['display_tetrahedra'], full['display_tetrahedra'])


def test_large_lattice_connectivity_preserves_hull_nodes_and_affine_fields():
    axis = np.linspace(-3., 5., 12)
    points = np.stack(np.meshgrid(axis, axis, axis, indexing='ij'), axis=-1).reshape(-1, 3)
    cells = interpolation._triangulate(points)
    vertices = points[cells]
    determinant = np.linalg.det(vertices[:, 1:] - vertices[:, :1])
    assert np.all(np.isfinite(determinant) & (determinant != 0))
    assert set(cells.ravel()) == set(range(len(points)))
    assert np.abs(determinant).sum()/6 == pytest.approx(8**3, rel=1e-10)
    values = 3 + points @ np.array([2., -1., .5])
    # Every cell reproduces an independent affine field throughout its interior.
    weights = np.array([.1, .2, .3, .4])
    np.testing.assert_allclose(values[cells] @ weights,
                               3 + np.einsum('i,nij->nj', weights, vertices) @ [2., -1., .5], atol=1e-12)


def test_prepared_connectivity_reuses_mesh_but_not_previous_cutoff(monkeypatch):
    source = field()
    cells = with_display_tetrahedra(source, arrays=True)['display_tetrahedra']
    monkeypatch.setattr(interpolation._connectivity, 'get', lambda _: pytest.fail('prepared mesh rebuilt'))
    assert len(with_display_tetrahedra(source, arrays=True, minimum=3, connectivity=cells)['display_tetrahedra']) == 1
    assert not len(with_display_tetrahedra(source, arrays=True, minimum=100, connectivity=cells)['display_tetrahedra'])
    assert len(with_display_tetrahedra(source, arrays=True, minimum=3, connectivity=cells)['display_tetrahedra']) == 1
