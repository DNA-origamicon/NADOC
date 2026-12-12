"""Invocation-local reuse of exact atom-builder inputs; never persisted."""
from contextvars import ContextVar
from functools import wraps
import struct

_cache = ContextVar('overhang_root_cache', default=None)


def root_cache_scope(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        if _cache.get() is not None:
            return function(*args, **kwargs)
        token = _cache.set({})
        try:
            return function(*args, **kwargs)
        finally:
            _cache.reset(token)
    return wrapped


def cached_bridge(function):
    @wraps(function)
    def wrapped(atoms, source, destination, *, cost_fn=None, cost_batch_fn=None):
        cache = _cache.get()
        if cache is None or cost_fn is not None or cost_batch_fn is not None:
            return function(atoms, source, destination, cost_fn=cost_fn, cost_batch_fn=cost_batch_fn)
        ids = list(dict.fromkeys([*source.values(), *destination.values()]))
        indices = {serial: i for i, serial in enumerate(ids)}
        membership = tuple(tuple((name, indices[serial]) for name, serial in sorted(row.items()))
                           for row in (source, destination))
        coordinates = [value for i in ids for value in (atoms[i].x, atoms[i].y, atoms[i].z)]
        # Byte-exact keys distinguish signed zero as well as nearby coordinates.
        key = function, membership, struct.pack(f'{len(coordinates)}d', *coordinates)
        if key not in cache:
            function(atoms, source, destination)
            if len(cache) >= 128:
                cache.clear()
            cache[key] = tuple((atoms[i].x, atoms[i].y, atoms[i].z) for i in ids)
        else:
            for serial, xyz in zip(ids, cache[key]):
                atoms[serial].x, atoms[serial].y, atoms[serial].z = xyz
    return wrapped
