"""Reuse source admission only within one isolated attachment's read phase.

The native evaluator consumes this memo before construction begins. Replay and
all callers without the owned scope perform normal validation on every call.
No source, validity claim or command authority survives the invocation.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass


_MISSING = object()


@dataclass
class _Scope:
    source: object
    nanoparticle_id: str
    result: object = _MISSING
    enabled: bool = True


_active = ContextVar('attachment_source_validation', default=None)


@contextmanager
def source_validation_scope(source, nanoparticle_id):
    """The live append owner promises read-only preparation of this capture."""
    token = _active.set(_Scope(source, nanoparticle_id))
    try:
        yield
    finally:
        _active.reset(token)


def validated_source(source, nanoparticle_id, validate):
    scope = _active.get()
    if (scope is None or not scope.enabled or scope.source is not source
            or scope.nanoparticle_id != nanoparticle_id):
        return validate(source, nanoparticle_id)
    if scope.result is _MISSING:
        scope.result = validate(source, nanoparticle_id)
    return scope.result


def consume_source_validation(source):
    """Drop read-phase evidence before native construction can change state."""
    scope = _active.get()
    if scope is not None and scope.source is source:
        scope.result = _MISSING
        scope.enabled = False
