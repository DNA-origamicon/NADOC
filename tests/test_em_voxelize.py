"""Experimental voxel-grid EM reflections: exact sampling of the tetrahedral field."""
import numpy as np
import pytest

from backend.rendering.em_voxelize import voxelize, voxel_dim


def linear(x):
    return 3 + 2 * x[..., 0] - x[..., 1] + .5 * x[..., 2]


def test_interior_voxels_sample_the_exact_barycentric_field_and_exterior_is_zero():
    tet = np.array([[10., 0, 0], [0, 10, 0], [0, 0, 10], [0, 0, 0]])
    points = [tet[i][None] for i in range(4)]
    values = linear(tet)[None]
    grid, origin, h = voxelize(points, values, 64)
    idx = np.indices(grid.shape).reshape(3, -1).T
    centre = origin + h * (idx + .5)
    inside = (centre >= -1e-9).all(1) & (centre.sum(1) <= 10 + 1e-9)
    flat = grid.reshape(-1)
    assert np.allclose(flat[inside], linear(centre[inside]), rtol=1e-6)
    assert (flat[~inside] == 0).all()
    assert inside.sum() > 1000


def test_sub_voxel_hot_cells_are_retained_and_bounds_validated():
    big = np.array([[0., 0, 0], [40, 0, 0], [0, 40, 0], [0, 0, 40]])
    tiny = np.array([[20., 20, 20], [20.01, 20, 20], [20, 20.01, 20], [20, 20, 20.01]])
    points = [np.stack([big[i], tiny[i]]) for i in range(4)]
    values = np.array([[1, 1, 1, 1], [500, 500, 500, 500]], float)
    grid, _, _ = voxelize(points, values, 32)
    assert grid.max() == pytest.approx(500)
    with pytest.raises(ValueError):
        voxelize(points, values, 8)
    assert voxel_dim({}) == 256
    with pytest.raises(ValueError):
        voxel_dim({'voxel_dim': 1024})
