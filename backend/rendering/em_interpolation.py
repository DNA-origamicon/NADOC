"""Derived display connectivity; solver values and scientific archives stay untouched."""
from collections import OrderedDict
from threading import Lock
from time import perf_counter

import numpy as np
from scipy.spatial import Delaunay, QhullError


class ConnectivityCache:
    """Process-local, exact-coordinate LRU; bounded even across long trajectories.

    Store immutable packed arrays, never Python integer lists or field values.
    Serialize misses to avoid duplicate Qhull work and unbounded concurrent scratch.
    The key contains the actual coordinate bytes, so there are no digest collisions
    or assumptions about frame IDs, wavelengths, geometry IDs or sampling modes.
    """
    def __init__(self, max_bytes=64 * 1024**2, max_entries=4):
        self.max_bytes, self.max_entries = max_bytes, max_entries
        self.entries = OrderedDict()
        self.bytes = 0
        self.lock = Lock()

    def clear(self):
        with self.lock:
            self.entries.clear()
            self.bytes = 0

    def get(self, points):
        key = points.tobytes()
        with self.lock:
            if key in self.entries:
                self.entries.move_to_end(key)
                return self.entries[key], True
            # Reconstruct from immutable bytes so neither caller mutation nor
            # another thread can change the coordinates underlying this key.
            cells = _triangulate(np.frombuffer(key, dtype=np.float64).reshape(-1, 3))
            cells = np.frombuffer(cells.astype(np.int32, copy=False).tobytes(), dtype=np.int32).reshape(-1, 4)
            size = len(key) + cells.nbytes
            if size <= self.max_bytes and self.max_entries > 0:
                while self.entries and (self.bytes + size > self.max_bytes or len(self.entries) >= self.max_entries):
                    old_key, old_cells = self.entries.popitem(last=False)
                    self.bytes -= len(old_key) + old_cells.nbytes
                self.entries[key] = cells
                self.bytes += size
            return cells, False


_connectivity = ConnectivityCache()


def with_display_tetrahedra(result, *, arrays=False, minimum=None, connectivity=None, cache=True, triangulate=None):
    """Interpolate adaptive point values without volume weighting or resampling.

    Masked vertices remain in the mesh so interpolation cannot bridge masked regions.
    Reject incomplete connectivity instead of silently dropping a sampled hotspot.
    """
    if result.get('sampling', {}).get('layout') != 'octree':
        return result
    started = perf_counter()
    points = np.asarray(result['sample_positions_nm'], dtype=np.float64)
    extra = {}
    boundary = result.get('interpolation_boundary')
    if boundary:
        points = np.concatenate([points, np.asarray(boundary['positions_nm'], dtype=np.float64)])
        extra = {'display_positions_nm': points,
                 'display_intensity': np.r_[result['intensity'], boundary['intensity']],
                 'display_outside': np.r_[result['outside'], boundary['outside']]}
        if not arrays:
            extra = {key: value.tolist() for key, value in extra.items()}
    if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError('Smooth EM interpolation requires finite N by 3 coordinates')
    if len(points) < 4:
        raise ValueError('Smooth EM interpolation requires four noncoplanar samples')
    # Linear interpolation is bounded by its vertex values. Cells entirely at
    # or below the display cutoff cannot contribute to the smooth renderer.
    # Filter only the derived connectivity; retain the lossless scientific data.
    values = np.asarray(extra.get('display_intensity', result['intensity']))
    outside = np.asarray(extra.get('display_outside', result['outside']), dtype=bool)
    visible = None
    if minimum is not None:
        if not np.isfinite(minimum) or minimum < 0:
            raise ValueError('Smooth EM cutoff must be finite and nonnegative')
        visible = outside & (values > max(1., minimum))
    if visible is not None and not visible.any():
        cells, hit = np.empty((0, 4), dtype=np.int32), False
    else:
        if connectivity is not None:
            cells, hit = connectivity, True
        elif cache:
            cells, hit = _connectivity.get(points)
        else:
            cells, hit = (triangulate or _triangulate)(points), False
        if visible is not None:
            cells = cells[np.any(visible[cells], axis=1)]
    display = cells if arrays else cells.tolist()
    return {**{key: value for key, value in result.items() if key != 'interpolation_boundary'}, **extra, 'display_tetrahedra': display,
            'display_connectivity': {'cache_hit': hit, 'sample_count': len(points),
                                     'tetrahedron_count': len(cells), 'minimum': minimum, 'method': 'exact-coordinate-delaunay-cache-v2'},
            'timing_seconds': {**result.get('timing_seconds', {}),
                               'display_connectivity': perf_counter() - started}}


def encode_display_result(result, *, minimum=None, connectivity=None):
    """Serialize in the worker thread, avoiding FastAPI's per-integer event-loop walk.

    JSON shape stays unchanged: clients still receive an array of four indices per
    tetrahedron. This also avoids expanding a cached packed array into Python ints.
    """
    import orjson
    return orjson.dumps(with_display_tetrahedra(result, arrays=True, minimum=minimum, connectivity=connectivity), option=orjson.OPT_SERIALIZE_NUMPY)


def _triangulate(points):
    if len(points) >= 1024:
        from backend.rendering.em_fast_connectivity import tetrahedra
        cells = tetrahedra(points)
        if cells is not None:
            return cells
    # Large octree lattices contain many cospherical vertices. Qhull's
    # degeneracy tie-break avoids expensive facet merging on these grids.
    # Use original coordinates below and in the renderer, never joggled values.
    options_order = ('QJ Qbb Qc Q12', None) if len(points) >= 1024 else (None, 'QJ Qbb Qc Q12')
    for options in options_order:
        try:
            mesh = Delaunay(points, qhull_options=options)
        except QhullError:
            continue
        cells = mesh.simplices
        vertices = points[cells]
        determinants = np.linalg.det(vertices[:, 1:] - vertices[:, :1])
        cells = cells[np.isfinite(determinants) & (determinants != 0)]
        seen = np.zeros(len(points), dtype=bool)
        seen[cells] = True
        if seen.all():
            return cells
    raise ValueError('Smooth EM interpolation could not retain every adaptive sample')
