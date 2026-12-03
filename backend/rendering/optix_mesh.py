"""Bulk Blender mesh ingestion and content signatures for retained scene updates."""
import hashlib
import numpy as np


def signature(value):
    """Small immutable signatures; never retain whole previous transfer buffers."""
    if isinstance(value, np.ndarray):
        return (value.shape, value.dtype.str, hashlib.sha256(value.tobytes()).digest())
    if isinstance(value, (bytes, bytearray, memoryview)):
        return hashlib.sha256(value).digest()
    if isinstance(value, str) and len(value) > 256:
        return hashlib.sha256(value.encode("ascii")).digest()
    if isinstance(value, dict):
        return tuple((k, signature(v)) for k, v in sorted(value.items()))
    if isinstance(value, list):
        return tuple(signature(v) for v in value)
    return value


def bulk_mesh(mesh, position, indices):
    """Populate triangle connectivity without millions of Python tuples/lists."""
    mesh.vertices.add(len(position))
    mesh.vertices.foreach_set("co", position.ravel())
    mesh.loops.add(indices.size)
    mesh.loops.foreach_set("vertex_index", indices.ravel())
    mesh.polygons.add(len(indices))
    mesh.polygons.foreach_set("loop_start", np.arange(0, indices.size, 3, dtype=np.int32))
    mesh.polygons.foreach_set("loop_total", np.full(len(indices), 3, dtype=np.int32))
    mesh.update(calc_edges=True)
