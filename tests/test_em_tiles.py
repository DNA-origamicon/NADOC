"""Large field partitioning and exact per-tile samples, no molecular documents."""
import numpy as np
import pytest

from backend.physics.em_tiles import field_tiles, sample_tile, TILE_SAMPLES


def test_hundred_repeat_fine_grid_is_bounded_and_complete():
    # 100 repeats at the saved ten-mer's 42.084 nm pitch; 30 nm spheres + margins.
    lo, hi = np.array([-25., -25., -25.]), np.array([99*42.084 + 25, 25., 25.])
    tiles = list(field_tiles(lo, hi, 49))
    assert len(tiles) > 100
    volume = 0
    evaluated = 0
    for a, b, shape in tiles:
        assert np.prod(shape+1) <= 25**3
        assert np.all((b-a)/shape <= 1 + 1e-12)
        volume += np.prod(b-a)
        # Exercise all >10 million points through the same bounded tile path,
        # using an analytic field oracle rather than a production simulation.
        tile, points = sample_tile(np.zeros((1,3)),np.array([1.]),np.zeros(1),a,b,shape,49,'uniform',
                                   lambda p:(1+p[:,0]**2,np.ones(len(p),dtype=bool)))
        np.testing.assert_array_equal(tile['intensity'],1+points[:,0]**2)
        evaluated += len(points)
    assert evaluated > 10_000_000
    assert volume == pytest.approx(np.prod(hi-lo))
    assert sum(np.prod(n+1) for _, _, n in tiles) > 10_000_000
    # Adjacent intervals meet; no missing or overlapping volume along any axis.
    for axis in range(3):
        intervals = sorted(set((a[axis], b[axis]) for a,b,_ in tiles))
        assert intervals[0][0] == lo[axis]
        assert intervals[-1][1] == hi[axis]
        assert all(x[1] == y[0] for x,y in zip(intervals,intervals[1:]))


@pytest.mark.parametrize('strategy', ['uniform', 'adaptive', 'field_adaptive'])
def test_tile_values_preserve_solver_and_density(strategy):
    centers=np.array([[0.,0.,0.],[42.084,0.,0.]])
    radii=np.array([5.,5.])
    calls=[]
    def sample(points):
        calls.append(len(points))
        return 2 + points[:,0]**2, np.ones(len(points),dtype=bool)
    lo, hi, counts=next(field_tiles([-10.,-8.,-8.],[52.,8.,8.],49))
    result, points=sample_tile(centers,radii,np.zeros(2),lo,hi,counts,49,strategy,sample)
    np.testing.assert_array_equal(result['intensity'],2+points[:,0]**2)
    assert len(points)<=TILE_SAMPLES
    assert max(calls)<=TILE_SAMPLES
    if strategy!='uniform':
        assert result['cell_sizes_nm'].max()<=1+1e-12
        assert np.prod(result['cell_sizes_nm'],axis=1).sum()==pytest.approx(np.prod(hi-lo))


def test_adaptive_tile_faces_share_exact_values_and_fill_smooth_hulls():
    from backend.rendering.em_interpolation import with_display_tetrahedra
    faces=[]
    for offset in (0.,24.):
        lo=np.array([offset,0.,0.]);hi=lo+24
        tile,_=sample_tile(np.array([[24.,12.,12.]]),np.array([5.]),np.zeros(1),lo,hi,
            np.array([24,24,24]),49,'adaptive',lambda p:(1+np.sum(p*p,axis=1),np.ones(len(p),dtype=bool)))
        boundary=tile['interpolation_boundary']
        xyz=np.array(boundary['positions_nm']);values=np.array(boundary['intensity'])
        face=xyz[:,0]==24.
        faces.append((xyz[face],values[face]))
        result=with_display_tetrahedra(tile,arrays=True)
        vertices=result['display_positions_nm'][result['display_tetrahedra']]
        assert np.abs(np.linalg.det(vertices[:,1:]-vertices[:,:1])).sum()/6==pytest.approx(24**3)
    np.testing.assert_array_equal(faces[0][0],faces[1][0])
    np.testing.assert_array_equal(faces[0][1],faces[1][1])
