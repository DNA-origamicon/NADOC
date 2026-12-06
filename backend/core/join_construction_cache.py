"""Request-owned reuse of identical, read-only Join cutting inputs.

This never caches a routed candidate or a validation verdict. Every candidate
still runs the native command, independent command comparison, seam fitting and
whole-design checks. Full serialized inputs key one uncut atom model; no rounded
coordinates, symmetry assumptions or reuse across requests are allowed.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256

_current = ContextVar('join_construction_inputs', default=None)
MAX_BYTES = 256 * 1024**2


@contextmanager
def construction_cache():
    token = _current.set({})
    try:
        yield
    finally:
        _current.reset(token)


def cutting_model(design):
    """Return the read-only native model and this exact input's corner ranks."""
    from backend.core.atomistic import build_atomistic_model

    cache = _current.get()
    if cache is None:
        return build_atomistic_model(design), None
    key = sha256(design.model_dump_json().encode()).digest()
    if cache.get('key') == key:
        return cache['model'], cache['ranks']
    model = build_atomistic_model(design)
    # Conservative object/coordinate allowance. Keep only one model per request;
    # large designs use the ordinary path without retaining an additional model.
    cache.clear()
    if len(model.atoms) * 1024 + len(model.bonds) * 128 <= MAX_BYTES:
        cache.update(key=key, model=model, ranks={})
        return model, cache['ranks']
    return model, None
