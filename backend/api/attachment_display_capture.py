"""Retain already-emitted native records for an exact live attachment revision.

Only fresh canonical display emission populates this process-local cache. Disk
display packets, browser coordinates and physical overlays cannot populate it.
No geometry or serialization is prepaid during display; a miss recomputes in
the attachment worker. Limits evict optional entries, never reject a design.
"""
from collections import OrderedDict
from dataclasses import dataclass
from weakref import ref

from backend.api import state
from backend.api.doc_context import get_current_doc

MAX_RECORDS = 100_000
MAX_ENTRIES = 2
_entries = OrderedDict()


@dataclass(frozen=True)
class Capture:
    key: tuple
    source: object
    records: list


def _stamp(source):
    # Caller holds state._lock. In-place sanctioned edits also advance revision.
    session = state._session()
    if session.design is not source:
        return None
    return get_current_doc(), session.identity, session.revision


def native_display_geometry(source, *, helix_ids=None, **options):
    """Thin display adapter: preserve native output and retain it by ownership."""
    from backend.core.design_geometry import _geometry_for_helices

    from backend.api.geometry_transfer import requested
    if requested.get():
        options['reuse_arrays'] = True
    if helix_ids is not None:
        return _geometry_for_helices(source, helix_ids, **options)

    canonical = (bool(source.nanoparticles) and options.get('measured_positioning', True)
                 and options.get('junction_balance', True) and not options.get('include_linker_helices', False)
                 and not options.get('compact_skips', False) and options.get('extension_slabs', True)
                 and options.get('_corner_seams', True))
    if not canonical:
        return _geometry_for_helices(source, **options)
    with state._lock:
        stamp = _stamp(source)
        # Do not keep a previous record graph alive while emitting its
        # replacement. Retaining both makes unrelated display allocations pay
        # for scanning an obsolete graph during cyclic collection.
        if stamp is not None:
            _entries.pop(stamp[:2], None)
    records = _geometry_for_helices(source, **options)
    if stamp is not None:
        remember(source, records, stamp)
    return records


def remember(source, records, stamp):
    """Retain a completed fresh emission only if its owner has not changed."""
    with state._lock:
        if stamp != _stamp(source):
            return
        owner = stamp[:2]
        _entries.pop(owner, None)
        if len(records) > MAX_RECORDS or MAX_ENTRIES < 1:
            return
        _entries[owner] = Capture(stamp, ref(source), records)
        while len(_entries) > MAX_ENTRIES:
            _entries.popitem(last=False)


def for_preparation(source, key):
    """Consume once; the prepared worker owns reuse after this transfer.

    Caller holds state._lock; key includes document/session/revision/NP.
    """
    entry = _entries.pop(key[:2], None)
    if entry is None:
        return None
    if entry.key != key[:3] or entry.source() is not source or _stamp(source) != key[:3]:
        return None
    return entry.records
