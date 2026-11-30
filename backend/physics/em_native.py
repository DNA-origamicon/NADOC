"""Optional compiled EM kernels; no dependency on Blender, CUDA or document state."""
import ctypes
from functools import lru_cache
from math import factorial
import os
from pathlib import Path

import numpy as np


@lru_cache(maxsize=4)
def _load(path):
    lib = ctypes.CDLL(path)
    if lib.smooth_em_abi() != 1:
        raise RuntimeError('Unsupported Smooth EM native ABI; rebuild the component.')
    pointer = ctypes.POINTER(ctypes.c_double)
    lib.smooth_em_exterior.argtypes = [pointer, ctypes.c_int, pointer, ctypes.c_int, ctypes.c_int,
                                      ctypes.c_double, pointer, pointer, pointer, pointer]
    lib.smooth_em_exterior.restype = ctypes.c_int
    return lib


def runtime():
    mode = os.environ.get('NADOC_EM_NATIVE', 'auto')
    if mode == 'off':
        return None
    if mode not in ('auto', 'required'):
        raise ValueError('NADOC_EM_NATIVE must be auto, off or required')
    data = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share'))
    path = Path(os.environ.get('NADOC_EM_NATIVE_LIBRARY', data / 'nadoc/engines/em/native/libsmooth_em.so'))
    if not path.is_file():
        if mode == 'required' or 'NADOC_EM_NATIVE_LIBRARY' in os.environ:
            raise RuntimeError('Smooth EM native library missing; run scripts/build_smooth_em.py.')
        return None
    return _load(str(path.resolve()))


@lru_cache(maxsize=12)
def factors(order):
    from miepy.cpp.vsh_functions import Emn
    pref = np.array([1j * Emn(m, n) for n in range(1, order + 1) for m in range(-n, n + 1)], np.complex128)
    neg = np.array([(-1.)**m * factorial(n-m) / factorial(n+m) if m <= n else 0.
                    for n in range(order+1) for m in range(order+1)], np.float64)
    return pref, neg


def exterior(cluster, points, reference):
    """Return compiled exterior fields, or None for an unsupported/uninstalled path.

    Poles retain the qualified MiePy convention. No coefficient pruning, altered
    truncation order or reduction in precision. Coefficients are read on each call
    so a reused cluster can never retain stale scattering data.
    """
    lib = runtime()
    k = complex(cluster.material_data.k_b)
    if lib is None or cluster.interface is not None or not 1 <= cluster.lmax <= 12 or k.imag or k.real <= 0:
        return None
    points = np.ascontiguousarray(points, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError('EM field points must be finite N by 3 coordinates.')
    result = np.empty((3, len(points)), np.complex128)
    if not len(points):
        return result
    centers = np.ascontiguousarray(cluster.position, dtype=np.float64)
    delta = points[:, None, :] - centers[None, :, :]
    radius = np.linalg.norm(delta, axis=2)
    pole = np.any((radius == 0) | (np.linalg.norm(delta[:, :, :2], axis=2) < 1.000001e-5 * radius), axis=1)
    regular = np.ascontiguousarray(points[~pole])
    if len(regular):
        output = np.empty((len(regular), 3), np.complex128)
        coeff = np.ascontiguousarray(cluster.p_scat, dtype=np.complex128)
        pref, neg = factors(cluster.lmax)
        def ptr(a):
            return a.ctypes.data_as(ctypes.POINTER(ctypes.c_double))
        code = lib.smooth_em_exterior(ptr(regular), len(regular), ptr(centers), len(centers),
                                     cluster.lmax, k.real, ptr(coeff), ptr(pref), ptr(neg), ptr(output))
        if code:
            raise RuntimeError(f'Smooth EM native field evaluation failed ({code}).')
        result[:, ~pole] = output.T + cluster.E_source(*regular.T, far=False, spherical=False)
    if np.any(pole):
        result[:, pole] = reference(cluster, points[pole])
    return result
