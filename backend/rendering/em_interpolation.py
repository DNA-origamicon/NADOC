"""Derived display connectivity; solver values and scientific archives stay untouched."""
from collections import OrderedDict
from threading import Lock
from time import perf_counter

import numpy as np
import orjson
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


def with_display_tetrahedra(result, *, arrays=False):
    """Interpolate adaptive point values without volume weighting or resampling.

    Masked vertices remain in the mesh so interpolation cannot bridge masked regions.
    Reject incomplete connectivity instead of silently dropping a sampled hotspot.
    """
    if result.get('sampling', {}).get('layout') != 'octree':
        return result
    started = perf_counter()
    points = np.asarray(result['sample_positions_nm'], dtype=np.float64)
    if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError('Smooth EM interpolation requires finite N by 3 coordinates')
    if len(points) < 4:
        raise ValueError('Smooth EM interpolation requires four noncoplanar samples')
    cells, hit = _connectivity.get(points)
    display = cells if arrays else cells.tolist()
    return {**result, 'display_tetrahedra': display,
            'display_connectivity': {'cache_hit': hit, 'sample_count': len(points),
                                     'tetrahedron_count': len(cells), 'method': 'qhull-exact-coordinate-cache-v1'},
            'timing_seconds': {**result.get('timing_seconds', {}),
                               'display_connectivity': perf_counter() - started}}


def encode_display_result(result):
    """Serialize in the worker thread, avoiding FastAPI's per-integer event-loop walk.

    JSON shape stays unchanged: clients still receive an array of four indices per
    tetrahedron. This also avoids expanding a cached packed array into Python ints.
    """
    return orjson.dumps(with_display_tetrahedra(result, arrays=True), option=orjson.OPT_SERIALIZE_NUMPY)


def _triangulate(points):
    for options in (None, 'QJ Qbb Qc Q12'):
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
