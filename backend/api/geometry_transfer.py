"""Lossless row reuse for part and assembly display packets.

The cache is a private compression dictionary. Never read an edited scene,
infer a pose from topology, or drop updated metadata, ownership or axes.
Each response describes the entire destination inventory, in destination order.
"""
from collections import OrderedDict
from contextvars import ContextVar
from threading import Lock
from uuid import uuid4

import numpy as np

from backend.api.doc_context import get_current_doc

requested = ContextVar('geometry_dictionary', default=None)
_LIMIT = 192 * 1024**2
_lock = Lock()
_snapshots = OrderedDict()
_FIELDS = ('bb', 'bs', 'bn', 'at', 'sp', 'sq')
_SITES = ('ap', 'rh', 'az', 'go')


def _snapshot(token):
    with _lock:
        return _snapshots.get((get_current_doc(), token), ({}, 0))[0]


def _remember(rows):
    size = sum(bp.nbytes + matrix.nbytes for bp, matrix in rows.values())
    if not size or size > _LIMIT:
        return None
    token = uuid4().hex
    with _lock:
        _snapshots[get_current_doc(), token] = rows, size
        while len(_snapshots) > 16 or sum(s for _, s in _snapshots.values()) > _LIMIT:
            _snapshots.popitem(last=False)
    return token


def _columns(bucket):
    # Nonstandard providers (e.g. slabless modifications) keep their full
    # original columns. Do not coerce missing values or metadata into floats.
    bp = np.asarray(bucket['bp'])
    if bp.ndim != 1 or len(bp) < 8 or bp.dtype.kind not in 'iu':
        return None
    fields = _FIELDS + _SITES if 'ap' in bucket else _FIELDS
    parts = []
    for field in fields:
        data = np.asarray(bucket.get(field))
        width = 4 if field == 'sq' else 1 if field in ('az', 'go') else 3
        if data.dtype != np.float64 or data.shape != ((len(bp),) if width == 1 else (len(bp), width)):
            return None
        parts.append(data)
    rows = np.column_stack(parts)
    if not np.isfinite(rows).all():
        return None
    return fields, bp.copy(), rows


def _matches(previous, bp, rows):
    """Map to exact previous rows. Copy ordinal is local to a repeated bp."""
    if previous is None or previous[1].shape[1] != rows.shape[1]:
        return None
    old, original = previous
    if np.array_equal(bp, old):
        if rows.tobytes() == original.tobytes():
            return 'all'
        indices = np.arange(len(bp), dtype=np.int32)
        source = original
    else:
        if (bp[1:] < bp[:-1]).any() or (old[1:] < old[:-1]).any():
            return None
        ordinal = np.arange(len(bp)) - np.searchsorted(bp, bp)
        indices = np.searchsorted(old, bp) + ordinal
        np.minimum(indices, len(old) - 1, out=indices)
        source = original[indices]
        indices[old[indices] != bp] = -1
    # uint64 also distinguishes +0.0 from -0.0.
    indices[np.any(rows.view(np.uint64) != source.view(np.uint64), axis=1)] = -1
    return indices if (indices >= 0).any() else None


def encode(payload):
    token = requested.get()
    if token is None or payload.get('partial_geometry') or payload.get('geometry_delta') or 'geometry_rows' in payload:
        return payload
    sources = payload.get('sources', {'': payload})
    if not isinstance(sources, dict):
        return payload
    old, fresh, saved = _snapshot(token), {}, 0
    result = dict(payload)
    if 'sources' in payload:
        result['sources'] = dict(payload['sources'])
    for name, source in sources.items():
        if not isinstance(source, dict):
            continue
        dest = result
        if 'sources' in payload:
            dest = result['sources'][name] = dict(source)
        for field in ('nucleotides_compact', 'straight_positions_by_helix', 'positions_by_helix'):
            if not isinstance(source.get(field), dict) or not source[field]:
                continue
            if not all(isinstance(dirs, dict) for dirs in source[field].values()):
                continue
            compact = dest[field] = {}
            for hid, directions in source[field].items():
                compact[hid] = dict(directions)
                for direction, bucket in directions.items():
                    try:
                        arrays = _columns(bucket)
                    except (TypeError, ValueError, KeyError):
                        continue
                    if arrays is None:
                        continue
                    fields, bp, rows = arrays
                    key = name, field, hid, direction
                    fresh[key] = bp, rows
                    indices = _matches(old.get(key), bp, rows)
                    if isinstance(indices, str):
                        saved += len(bp)
                        changes = rows[:0]
                    elif indices is None:
                        changes = rows
                    else:
                        changes = rows[indices < 0]
                        saved += len(bp) - len(changes)
                    data = changes.ravel()
                    out = {k: v for k, v in bucket.items() if k not in fields}
                    out['pose_rows'] = dict(width=rows.shape[1], copy=indices,
                                            values=data)
                    compact[hid][direction] = out
    next_token = _remember(fresh)
    if not next_token:
        return payload
    result['geometry_rows'] = {'version': 1, 'token': next_token, 'base': token if saved else None,
                               'reused': saved, 'count': sum(len(v[0]) for v in fresh.values())}
    return result
