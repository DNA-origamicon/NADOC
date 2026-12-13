"""Collect attachment temporaries before the isolated worker reports completion.

No server/browser process-wide GC changes. Nested transport/evaluation scopes
share one collection; exceptions restore the incoming GC state in finally.
Terminated jobs are reaped by the existing supervisor, never recycled.
"""
from contextlib import contextmanager
import gc
import multiprocessing

_depth = 0


@contextmanager
def allocation_scope(*, enabled=True):
    global _depth
    if (not enabled or multiprocessing.current_process().name not in
            {'nadoc-attachment-worker', 'nadoc-gold-fitting'}):
        yield
        return
    outer = _depth == 0
    was_enabled = gc.isenabled()
    if outer:
        gc.disable()
    _depth += 1
    try:
        yield
    finally:
        _depth -= 1
        if outer:
            try:
                gc.collect()
            finally:
                if was_enabled:
                    gc.enable()
                else:
                    gc.disable()
