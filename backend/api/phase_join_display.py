"""Short-lived native display reuse. This never supplies construction inputs."""

from collections import OrderedDict
from hashlib import sha256
from threading import Lock
from time import monotonic

import orjson

from backend.api.doc_context import get_current_doc, requested_measured_positioning
from backend.core.display_placement import measured_display_placement

# Serialized copies isolate both API callers and bound retained memory.
_MAX_BYTES = 32 * 1024**2
_entries = OrderedDict()
_lock = Lock()


def _key(design, token):
    # The token already covers the complete source and Join request. Verify
    # the *result* too, after live reconciliation. History IDs and recovery
    # copies differ between a detached preview and the committed transaction.
    geometry = design.model_dump_json(
        exclude={
            "feature_log",
            "feature_log_cursor",
            "feature_log_sub_cursor",
            "document_history",
            "loadouts",
            "metadata",
        }
    )
    measured = measured_display_placement(requested_measured_positioning())
    return get_current_doc(), token, measured, sha256(geometry.encode()).digest()


def _get(key):
    now = monotonic()
    with _lock:
        for k in list(_entries):
            if now - _entries[k][0] > 120:
                del _entries[k]
        value = _entries.get(key)
    return orjson.loads(value[1]) if value else None


def component(candidate, token):
    from backend.api.phase_miter_preview import _component

    key = _key(candidate, token)
    cached = _get(key)
    if cached is not None:
        return cached
    packet = _component(candidate)
    try:
        blob = orjson.dumps(packet, option=orjson.OPT_SERIALIZE_NUMPY)
    except TypeError:
        return packet
    if len(blob) <= _MAX_BYTES:
        with _lock:
            _entries[key] = monotonic(), blob
            _entries.move_to_end(key)
            while (
                len(_entries) > 4
                or sum(len(v[1]) for v in _entries.values()) > _MAX_BYTES
            ):
                _entries.popitem(last=False)
    return packet


def display(updated, token):
    packet = _get(_key(updated, token))
    if packet is not None:
        return {k: packet[k] for k in ("nucleotides_compact", "helix_axes")}
