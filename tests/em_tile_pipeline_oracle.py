"""Read-only coupled-sphere oracle for concurrent tiles and smooth sidecars."""
import numpy as np
from backend.physics.em_analysis import solve
from backend.rendering.em_interpolation import with_display_tetrahedra
from backend.rendering.em_connectivity_pool import connectivity_workers


def main():
    payload = dict(particles=[dict(id=str(i), center_nm=[150*i,0,0], diameter_nm=5) for i in range(4)],
                   resolution=25, sampling='uniform', shell={'model':'none'})
    serial, parallel = {}, {}
    a = solve(payload, arrays=True, tile_sink=lambda tile, i: serial.update({i:tile}))
    b = solve(payload, arrays=True, tile_workers=4, tile_sink=lambda tile, i: parallel.update({i:tile}))
    assert b['tile_workers'] == 4 and len(serial) >= 4
    assert a['multipole_order'] == b['multipole_order']
    assert a['peak_intensity'] == b['peak_intensity']
    for i in serial:
        left, right = serial[i], parallel[i]
        np.testing.assert_array_equal(left['intensity'], right['intensity'])
        np.testing.assert_array_equal(left['outside'], right['outside'])
    points = np.stack(np.meshgrid(*[np.linspace(0,1,12)]*3, indexing='ij'), axis=-1).reshape(-1,3)
    tile = dict(sampling={'layout':'octree'}, sample_positions_nm=points,
                intensity=np.ones(len(points)), outside=np.ones(len(points),bool))
    expected = with_display_tetrahedra(tile, arrays=True, cache=False)['display_tetrahedra']
    with connectivity_workers(2) as triangulate:
        actual = with_display_tetrahedra(tile, arrays=True, cache=False, triangulate=triangulate)['display_tetrahedra']
    np.testing.assert_array_equal(actual, expected)
    print('Concurrent coupled fields and process-prepared connectivity match serial results exactly.')


if __name__ == '__main__':
    main()
