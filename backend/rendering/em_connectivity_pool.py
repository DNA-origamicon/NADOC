"""Bounded Delaunay processes for isolated map workers on POSIX.

Each tile thread waits for its own mesh: field + connectivity work together use
at most the tile-worker count. The API owns their process group for cancellation.
Other platforms retain in-process preparation and cannot leave child workers.
"""
from contextlib import contextmanager
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import os

from backend.rendering.em_interpolation import _triangulate


@contextmanager
def connectivity_workers(workers):
    if workers <= 1 or os.name != 'posix':
        yield _triangulate
        return
    with ProcessPoolExecutor(max_workers=workers, mp_context=get_context('spawn')) as pool:
        yield lambda points: pool.submit(_triangulate, points).result()
