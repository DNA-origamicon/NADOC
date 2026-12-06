"""Optional pinned TetGen Delaunay path; original samples only, no remeshing.

MeshPy is installed in the isolated EM engine. No quality-refinement, smoothing,
coarsening, or Steiner-point switches are enabled. Reject changed vertex arrays
or incomplete hulls and let the existing Qhull path handle the input instead.
"""
from importlib.metadata import PackageNotFoundError, version
import numpy as np
from scipy.spatial import ConvexHull


def tetrahedra(points):
    try:
        if version('meshpy') != '2026.1.1':
            return None
        from meshpy import tet
    except (ImportError, PackageNotFoundError):
        return None
    try:
        source = tet.MeshInfo()
        source.set_points(points)
        mesh = tet.build(source, options=tet.Options('Q'))
        if not np.array_equal(np.asarray(mesh.points), points):
            return None
        cells = np.asarray(mesh.elements, dtype=np.int32)
        if cells.ndim != 2 or cells.shape[1] != 4 or not len(cells):
            return None
        if cells.min() < 0 or cells.max() >= len(points):
            return None
        vertices = points[cells]
        determinants = np.linalg.det(vertices[:, 1:] - vertices[:, :1])
        cells = cells[np.isfinite(determinants) & (determinants != 0)]
        seen = np.zeros(len(points), dtype=bool)
        seen[cells] = True
        if not seen.all() or not np.isclose(np.abs(determinants).sum()/6, ConvexHull(points).volume, rtol=1e-9, atol=0):
            return None
        return cells
    except (RuntimeError, ValueError):
        return None
