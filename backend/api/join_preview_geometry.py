"""Exact Corner lookup and bounded, source-owned native Join handoff.

Preview executes and independently replays the native command. Apply publishes
that exact proposal through ordinary feature recording. Display coordinates
remain derived data, never authored geometry or a substitute for command inputs.
"""
from collections import OrderedDict
from threading import Lock
from time import monotonic

import orjson
from fastapi import HTTPException

from backend.api import state
from backend.api.doc_context import get_current_doc
from backend.library import corner_runtime_store as cache

_entries = OrderedDict()
_lock = Lock()
_lookup_slot = Lock()
MAX_BYTES = 96 * 1024**2
MAX_ENTRIES = 4
TTL_SECONDS = 300


def lookup(design, body):
    """Use the Corner worker's exact library and its complete validation gates."""
    from backend.api.corner_library_worker import evaluate
    from backend.library.corner_validated_result import geometry_for_apply

    def current():
        if state.get_or_404().id != body.expected_design_id or state.revision() != body.expected_revision:
            raise HTTPException(409, detail='Join source changed while solving; preview again.')

    current()
    if geometry_for_apply(design) is not None:
        value = cache.load(cache.key_for(design)) or {}
        return dict(status='verified', reused_cache=True, **value.get('provenance', {}))
    # Join's native routing already chose its cuts/inserts. A table miss must
    # retain those choices, not silently run diagnostic topology repairs.
    if not _lookup_slot.acquire(blocking=False):
        return dict(status='unverified', fallback_reason='library-worker-busy')
    try:
        result = evaluate(design, 90., current, lambda event: None, timeout=30, allow_repair=False)
    except (OSError, ValueError) as error:
        result = dict(status='unverified', fallback_reason='library-worker-unavailable',
                      issues=[{'detail': str(error)[:300]}])
    finally:
        _lookup_slot.release()
    current()
    return {key: result[key] for key in ('status', 'fallback_reason', 'provider', 'matched', 'total', 'timings', 'issues') if key in result}


def component(design, library):
    from backend.api.corner_preview_projection import project_corner_preview, display_topology
    from backend.api.corner_background_geometry import geometry
    from backend.library.corner_validated_result import geometry_for_apply

    certified = geometry_for_apply(design)
    if certified is not None:
        packet = dict(certified, display_topology=display_topology(design), seam_inserts=[],
            component_kind='corner-preview-dna', component_version=1, representation='native-full-v1', units='nm')
        source = 'corner-validated-cache'
    else:
        packet = project_corner_preview(design, include_straight=False)
        # The undeformed view is an ordinary display anchor, not another posed
        # seam solve. This is the same anchor path as the Corner tool's handoff.
        anchors = geometry(design)
        packet.update({key: anchors[key] for key in ('straight_positions_by_helix', 'straight_helix_axes')})
        source = 'native-fallback'
    return dict(packet, placement_source=source, geometry_validated=True, provisional=False,
                validation_scope='seams-and-whole-v1' if certified is not None else 'join-native-v1',
                corner_library=library)


def remember(token, design_id, revision, candidate, packet, *, native_result=None, report=None):
    value = dict(geometry=packet)
    if native_result is not None:
        value.update(native_result=native_result.model_dump(mode='json'),
                     native_key=cache.key_for(native_result), report=report)
    encoded = orjson.dumps(value, option=orjson.OPT_SERIALIZE_NUMPY)
    if len(encoded) > MAX_BYTES:
        return False
    key = (get_current_doc(), token)
    now = monotonic()
    fingerprint = cache.key_for(candidate)
    with _lock:
        for old in list(_entries):
            if _entries[old][0] < now or old == key:
                del _entries[old]
        while _entries and (len(_entries) >= MAX_ENTRIES or
                           sum(len(row[-1]) for row in _entries.values()) + len(encoded) > MAX_BYTES):
            _entries.popitem(last=False)
        _entries[key] = (now + TTL_SECONDS, design_id, revision, fingerprint, encoded)
    return True


def resolve(token, design_id, revision, candidate):
    row = _owned(token, design_id, revision)
    if row is None:
        return None
    if row[3] != cache.key_for(candidate):
        raise HTTPException(409, detail='Join geometry or provider changed; preview again.')
    return orjson.loads(row[-1])['geometry']


def _owned(token, design_id, revision):
    with _lock:
        row = _entries.get((get_current_doc(), token))
    if row is None or row[0] < monotonic():
        return None
    if row[1:3] != (design_id, revision):
        raise HTTPException(409, detail='Join source changed; preview again.')
    return row


def prepared(token, design_id, revision):
    """Called inside the native mutation, after its complete source/input guard."""
    from backend.core.models import Design

    row = _owned(token, design_id, revision)
    if row is None:
        return None
    value = orjson.loads(row[-1])
    if 'native_result' not in value:
        return None
    candidate = Design.model_validate(value['native_result'])
    if value['native_key'] != cache.key_for(candidate):
        raise HTTPException(409, detail='Join geometry or provider changed; preview again.')
    return candidate, value['report'], value['geometry']


def solved_preview(token, design_id, revision):
    """Reuse only a checked result for identical source content and settings.

    The caller recomputes the token from the full source and request, after its
    revision guard. Ownership, expiry, placement-provider identity and the
    separate commit certificate must all still hold. Returned JSON is detached.
    """
    from backend.api import part_join_preview
    try:
        checked = part_join_preview.resolve(token, design_id, revision)
        ready = prepared(token, design_id, revision)
    except HTTPException:
        return None
    if ready is None:
        return None
    _, report, geometry = ready
    if not report.get('valid') or checked.get('corner_geometry') != report.get('geometry'):
        return None
    return dict(report, native_preview=geometry, prepared_geometry=True,
                reused_native_solution=True)


def forget(token):
    with _lock:
        _entries.pop((get_current_doc(), token), None)
