"""Browser-free adapter to the same C++ tetrahedron kernel shipped as WASM."""
import ctypes
import numpy as np

from backend.physics.em_native import runtime
from backend.rendering.em_interpolation import with_display_tetrahedra


def prepare_volume(result, minimum=3):
    library = runtime()
    if library is None:
        raise RuntimeError('Dedicated EM preparation requires scripts/build_smooth_em.py.')
    values = np.asarray(result['intensity'], dtype=np.float64).reshape(-1)
    outside = np.asarray(result['outside'], dtype=bool).reshape(-1)
    if outside.shape != values.shape or not np.isfinite(values).all() or np.any(values < 0):
        raise ValueError('Invalid EM intensity or mask')
    if result.get('sampling', {}).get('layout') == 'octree':
        points = np.asarray(result['sample_positions_nm'], dtype=np.float64)
        cells = np.asarray(with_display_tetrahedra(result, arrays=True)['display_tetrahedra'])
    else:
        shape = result['shape']
        if len(shape) != 3 or any(type(n) is not int or not 2 <= n <= 512 for n in shape) or np.prod(shape) != len(values):
            raise ValueError('Invalid uniform EM grid')
        if len(values)*32 + 6*int(np.prod(np.asarray(shape)-1))*128 > 256*1024**2:
            raise ValueError('EM preparation exceeds the 256 MiB working-buffer limit')
        axes = [np.linspace(lo, hi, n) for lo, hi, n in zip(result['lower_nm'], result['upper_nm'], shape)]
        points = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1).reshape(-1, 3)
        nx, ny, nz = shape
        base = np.indices((nx-1, ny-1, nz-1)).reshape(3, -1).T @ np.array([ny*nz, nz, 1])
        offsets = np.array([[0, ny*nz, ny*nz+nz, ny*nz+nz+1], [0, ny*nz+nz, nz, ny*nz+nz+1],
                            [0, nz, nz+1, ny*nz+nz+1], [0, nz+1, 1, ny*nz+nz+1],
                            [0, 1, ny*nz+1, ny*nz+nz+1], [0, ny*nz+1, ny*nz, ny*nz+nz+1]])
        cells = (base[:, None, None] + offsets).reshape(-1, 4)
    if points.shape != (len(values), 3) or not np.isfinite(points).all():
        raise ValueError('Invalid EM sample coordinates')
    pose = np.asarray([*result['origin_nm'], *np.asarray(result['basis']).reshape(-1)], dtype=np.float64)
    if pose.shape != (12,) or not np.isfinite(pose).all() or not np.isfinite(minimum):
        raise ValueError('Invalid EM pose or cutoff')
    if cells.ndim != 2 or cells.shape[1] != 4 or np.any(cells < 0) or np.any(cells >= len(values)) or np.any(cells != np.floor(cells)):
        raise ValueError('Invalid EM tetrahedral indices')
    # Match the browser's bounded allocation contract before creating output.
    if points.nbytes + values.nbytes + len(cells)*128 > 256*1024**2:
        raise ValueError('EM preparation exceeds the 256 MiB working-buffer limit')
    points = np.ascontiguousarray(points)
    values = np.ascontiguousarray(np.where(outside, values, 0))
    cells = np.ascontiguousarray(cells, dtype=np.uint32)
    output = np.empty(len(cells)*28, dtype=np.float32)
    double = ctypes.POINTER(ctypes.c_double)
    integer = ctypes.POINTER(ctypes.c_uint32)
    floating = ctypes.POINTER(ctypes.c_float)
    function = library.smooth_em_prepare
    function.argtypes = [double, double, ctypes.c_uint32, integer, ctypes.c_uint32, double, ctypes.c_double, floating]
    function.restype = ctypes.c_int
    count = function(points.ctypes.data_as(double), values.ctypes.data_as(double), len(points),
                     cells.ctypes.data_as(integer), len(cells), pose.ctypes.data_as(double),
                     float(minimum), output.ctypes.data_as(floating))
    if count < 0:
        raise ValueError('Compiled Smooth EM preparation rejected the field')
    arrays = {}
    for key, stride, offset in [('p0',3,0), ('p1',3,3), ('p2',3,6), ('p3',3,9),
                                ('b0',4,12), ('b1',4,16), ('b2',4,20), ('values',4,24)]:
        arrays[key] = output[offset*len(cells):offset*len(cells)+stride*count].reshape(count, stride).copy()
        if not np.isfinite(arrays[key]).all():
            raise ValueError('EM rendering arrays overflowed float32')
    return arrays
