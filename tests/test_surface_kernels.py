"""Exact integer-kernel contracts, independent of field/geometry arithmetic."""

import numpy as np
import pytest

from backend.core.surface_kernels import refine_faces
from backend.core.surface_remesh import _edge_table


def test_compiled_normals_exactly_match_numpy_including_degenerate_faces():
    from backend.core.surface_remesh import _normals

    rng = np.random.default_rng(107)
    vertices = rng.normal(size=(1000, 3))
    faces = rng.integers(0, len(vertices), (10000, 3))
    faces[:3] = [[0, 0, 0], [0, 0, 1], [0, 1, 1]]
    tri = vertices[faces]
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = np.linalg.norm(cross, axis=1)
    expected = cross / np.maximum(area[:, None], 1e-30)
    normals, actual_area = _normals(vertices, faces)
    np.testing.assert_array_equal(actual_area, area)
    np.testing.assert_array_equal(normals, expected)


@pytest.mark.parametrize(
    "mids,expected",
    [
        ((-1, -1, -1), [(0, 1, 2)]),
        ((3, -1, -1), [(0, 3, 2), (3, 1, 2)]),
        ((-1, 4, -1), [(1, 4, 0), (4, 2, 0)]),
        ((-1, -1, 5), [(2, 5, 1), (5, 0, 1)]),
        ((3, 4, -1), [(3, 1, 4), (0, 3, 2), (3, 4, 2)]),
        ((-1, 4, 5), [(4, 2, 5), (1, 4, 0), (4, 5, 0)]),
        ((3, -1, 5), [(5, 0, 3), (2, 5, 1), (5, 3, 1)]),
        ((3, 4, 5), [(0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5)]),
    ],
)
def test_refinement_winding_and_order(mids, expected):
    # Unchanged faces must precede refined faces even when interleaved in input.
    faces = np.array([[0, 1, 2], [6, 7, 8]], dtype=np.int64)
    midpoints = np.array([mids, [-1, -1, -1]], dtype=np.int64)
    original = faces.copy()
    actual = refine_faces(faces, midpoints)
    want = expected + [(6, 7, 8)] if mids == (-1, -1, -1) else [(6, 7, 8)] + expected
    np.testing.assert_array_equal(actual, want)
    np.testing.assert_array_equal(faces, original)


def test_edge_keys_do_not_overflow_int32_and_keep_stable_owners():
    faces = np.array([[100000, 1, 2], [2, 1, 99999], [2, 1, 4]], dtype=np.int32)
    owners = {}
    for a, b in ((0, 1), (1, 2), (2, 0)):
        for i, face in enumerate(faces):
            owners.setdefault(tuple(sorted((int(face[a]), int(face[b])))), []).append(i)
    edges = sorted(owners)
    lookup = {edge: i for i, edge in enumerate(edges)}
    inverse = [
        [
            lookup[tuple(sorted((int(f[a]), int(f[b]))))]
            for a, b in ((0, 1), (1, 2), (2, 0))
        ]
        for f in faces
    ]
    paired = [i for i, edge in enumerate(edges) if len(owners[edge]) == 2]
    expected = (
        np.array(edges),
        np.array(inverse),
        np.array(paired),
        np.array([owners[edges[i]] for i in paired]).reshape(-1, 2),
    )
    for actual, want in zip(_edge_table(faces), expected):
        np.testing.assert_array_equal(actual, want)


def test_refine_empty():
    assert refine_faces(
        np.empty((0, 3), np.int64), np.empty((0, 3), np.int64)
    ).shape == (0, 3)
