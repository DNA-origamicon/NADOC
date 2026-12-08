"""Disposable exact atoms from the recorded placement-owner replay.

Only scaffold_corner_preservation's native source replay writes these rows.
They are not a captured authoring root or a whole-design validation result.
Eviction returns to that same recorded construction, never a changed environment.
"""
from hashlib import sha256

import numpy as np
import orjson


def _key(owner):
    from backend.api.display_result_cache import provider_version
    from backend.library.corner_runtime_store import runtime_version
    return 'corner-donor-v1:' + sha256(orjson.dumps(
        [provider_version(), runtime_version(), owner])).hexdigest()


def load(owner):
    from backend.library.corner_runtime_store import load as read
    from backend.core.models import ForcedLigation
    value = read(_key(owner))
    if value is None or value.get('status') != 'placement-donor':
        return None
    return {link['id']: (ForcedLigation.model_validate(link),
            {tuple(identity): tuple(xyz) for identity, xyz in points},
            {tuple(identity) for identity in movable}, np.asarray(landmarks))
            for link, points, movable, landmarks in value['rows']}


def save(owner, rows):
    from backend.library.corner_runtime_store import save as write
    value = {'status': 'placement-donor', 'rows': [
        [link.model_dump(mode='json'), [[list(k), list(p)] for k, p in points.items()],
         [list(k) for k in sorted(movable, key=repr)], landmarks.tolist()]
        for link, points, movable, landmarks in rows.values()]}
    if len(orjson.dumps(value, option=orjson.OPT_SERIALIZE_NUMPY)) <= 16 * 1024**2:
        write(_key(owner), value)
