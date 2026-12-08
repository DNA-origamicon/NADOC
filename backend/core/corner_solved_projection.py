"""Reuse solved landmarks by their authoring owner and actual endpoint frames.

This stores derived placement only, never whole-design validation or topology.
Routing/sequence changes cannot refit it. Relative endpoint geometry, connection
changes, physical references, or a different authoring owner refuse reuse.
"""
from collections import OrderedDict
from threading import RLock
from copy import deepcopy
from hashlib import sha256

import orjson


_keys = OrderedDict()
_lock = RLock()

def key_for(design):
    from backend.core.scaffold_corner_preservation import owner_key, _landmarks
    from backend.core.corner_seam_placement import corner_insert_links, _endpoints
    from backend.library.corner_runtime_store import runtime_version
    from backend.api.display_result_cache import provider_version
    if design.atomistic_reference is not None:
        return None
    owner = owner_key(design)
    links = corner_insert_links(design)
    if owner is None or not links:
        return None
    # Polling the unchanged design must not rebuild its endpoint geometry.
    # This fingerprint includes routing/sequence too: only exact repeated
    # requests skip the dependency check; changed designs still check frames.
    from backend.core.corner_seam_projection import _projection_key
    exact = (owner, _projection_key(design), provider_version(), runtime_version())
    with _lock:
        if exact in _keys:
            _keys.move_to_end(exact)
            return _keys[exact]
    landmarks = _landmarks(design)
    sites = sorted({site for link in links for site in _endpoints(link)})
    if any(site not in landmarks for site in sites):
        return None
    # Explicit insert edits retain their normal materialization path. Ordinary
    # scaffold/staple sequence assignment does not change these link records.
    data = [provider_version(), runtime_version(), owner,
            [link.model_dump(mode='json') for link in links],
            # Below the existing 1e-9 nm rigid-landmark tolerance; array-size
            # changes must not turn floating-point roundoff into a geometry edit.
            [[site, landmarks[site].round(10).tolist()] for site in sites]]
    key = 'solved-projection-v1:' + sha256(orjson.dumps(data, option=orjson.OPT_SORT_KEYS)).hexdigest()
    with _lock:
        _keys[exact] = key
        while len(_keys) > 16:
            _keys.popitem(last=False)
    return key


def remember(design, projection):
    from backend.library.corner_runtime_store import key_for as whole_key, save
    key = key_for(design)
    if key is None:
        return
    endpoints, inserts = projection
    save(key, {'status': 'placement', 'review_key': whole_key(design),
               'endpoints': [[list(site), point] for site, point in endpoints.items()],
               'inserts': inserts})


def lookup(design):
    from backend.library.corner_runtime_store import load
    key = key_for(design)
    value = load(key) if key is not None else None
    if value is None or value.get('status') != 'placement':
        return None
    return ({tuple(site): deepcopy(point) for site, point in value['endpoints']},
            deepcopy(value['inserts'])), value['review_key']


def reuse_status(design, current_key):
    """No inherited validation certificate, and no removal of old findings."""
    from backend.library.corner_runtime_store import load
    found = lookup(design)
    if found is None:
        return None
    _, previous_key = found
    if previous_key == current_key:
        return None  # This design's first independent review still runs normally.
    previous = load(previous_key) or {}
    unresolved = previous.get('status') == 'issues'
    return {'status': 'issues' if unresolved else 'complete', 'retryable': False,
            'validation_scope': 'preserved-placement-only-v1',
            'detail': 'Solved Corner/Join placement retained without recalculation. ' + (
                'Existing geometry-review findings remain unresolved. ' + previous.get('detail', '')
                if unresolved else 'Whole-design validation is separate and has not been inherited.')}
