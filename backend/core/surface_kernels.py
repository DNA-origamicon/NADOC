"""Lossless integer surface kernels; cached native code, no fast math.

Keep floating-point field evaluation and relaxation in their existing libraries.
These kernels remove scatter temporaries and Python triangle objects without
changing sampling, face order, ownership or relaxation decisions.
"""

import numpy as np
from numba import njit


@njit(cache=True, nogil=True, error_model="numpy")
def face_normals(vertices, faces):
    """Same cross product/norm order, without the (faces, 3, 3) gather."""
    normals = np.empty((len(faces), 3), np.float64)
    areas = np.empty(len(faces), np.float64)
    for i in range(len(faces)):
        a, b, c = faces[i]
        ux = vertices[b, 0] - vertices[a, 0]
        uy = vertices[b, 1] - vertices[a, 1]
        uz = vertices[b, 2] - vertices[a, 2]
        vx = vertices[c, 0] - vertices[a, 0]
        vy = vertices[c, 1] - vertices[a, 1]
        vz = vertices[c, 2] - vertices[a, 2]
        x = uy * vz - uz * vy
        y = uz * vx - ux * vz
        z = ux * vy - uy * vx
        size = np.sqrt((x * x + y * y) + z * z)
        areas[i] = size
        denominator = 1e-30 if size < 1e-30 else size
        normals[i, 0] = x / denominator
        normals[i, 1] = y / denominator
        normals[i, 2] = z / denominator
    return normals, areas


@njit(cache=True, nogil=True)
def stamp_spheres(grid, seeds, offsets):
    nx, ny, nz = grid.shape
    for i in range(len(seeds)):
        for j in range(len(offsets)):
            x = seeds[i, 0] + offsets[j, 0]
            y = seeds[i, 1] + offsets[j, 1]
            z = seeds[i, 2] + offsets[j, 2]
            if 0 <= x < nx and 0 <= y < ny and 0 <= z < nz:
                grid[x, y, z] = True


@njit(cache=True, nogil=True)
def edge_keys(faces, stride):
    count = len(faces)
    keys = np.empty(count * 3, np.int64)
    for side in range(3):
        for i in range(count):
            a = faces[i, side]
            b = faces[i, (side + 1) % 3]
            keys[side * count + i] = min(a, b) * stride + max(a, b)
    return keys


@njit(cache=True, nogil=True)
def edge_connectivity(sorted_keys, order, stride, face_count):
    unique_count = 0
    paired_count = 0
    start = 0
    while start < len(sorted_keys):
        end = start + 1
        while end < len(sorted_keys) and sorted_keys[end] == sorted_keys[start]:
            end += 1
        unique_count += 1
        paired_count += end - start == 2
        start = end
    edges = np.empty((unique_count, 2), np.int64)
    inverse = np.empty((face_count, 3), np.int64)
    paired = np.empty(paired_count, np.int64)
    adjacent = np.empty((paired_count, 2), np.int64)
    start = 0
    edge = 0
    pair = 0
    while start < len(sorted_keys):
        key = sorted_keys[start]
        end = start + 1
        while end < len(sorted_keys) and sorted_keys[end] == key:
            end += 1
        edges[edge, 0] = key // stride
        edges[edge, 1] = key % stride
        for j in range(start, end):
            inverse[order[j] % face_count, order[j] // face_count] = edge
        if end - start == 2:
            paired[pair] = edge
            adjacent[pair, 0] = order[start] % face_count
            adjacent[pair, 1] = order[start + 1] % face_count
            pair += 1
        edge += 1
        start = end
    return edges, inverse, paired, adjacent


@njit(cache=True, nogil=True)
def refine_faces(faces, mids):
    """Unchanged faces first, then red/green splits in original traversal order."""
    unchanged = 0
    total = 0
    for i in range(len(faces)):
        count = int(mids[i, 0] >= 0) + int(mids[i, 1] >= 0) + int(mids[i, 2] >= 0)
        unchanged += count == 0
        total += count + 1
    result = np.empty((total, 3), np.int64)
    fixed_row = 0
    row = unchanged
    for i in range(len(faces)):
        a, b, c = faces[i]
        ab, bc, ca = mids[i]
        count = int(ab >= 0) + int(bc >= 0) + int(ca >= 0)
        if count == 0:
            result[fixed_row] = (a, b, c)
            fixed_row += 1
        elif count == 3:
            result[row] = (a, ab, ca)
            result[row + 1] = (ab, b, bc)
            result[row + 2] = (ca, bc, c)
            result[row + 3] = (ab, bc, ca)
            row += 4
        elif count == 1:
            if bc >= 0:
                a, b, c, ab = b, c, a, bc
            elif ca >= 0:
                a, b, c, ab = c, a, b, ca
            result[row] = (a, ab, c)
            result[row + 1] = (ab, b, c)
            row += 2
        else:
            if ab < 0:
                a, b, c, ab, bc = b, c, a, bc, ca
            elif bc < 0:
                a, b, c, ab, bc = c, a, b, ca, ab
            result[row] = (ab, b, bc)
            result[row + 1] = (a, ab, c)
            result[row + 2] = (ab, bc, c)
            row += 3
    return result
