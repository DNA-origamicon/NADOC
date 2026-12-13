"""Target-independent, process-local attachment geometry for one captured source.

The worker owns source/revision admission. This object additionally requires the
same isolated source object and particle when activated. It cannot certify old
history or authorize a commit. Unsupported geometry differences use native full
emission and fresh indices; no cache limit rejects an authoring operation.
"""

from contextlib import contextmanager
from contextvars import ContextVar

from backend.core.design_geometry import fitting_geometry
from backend.core.nanoparticle_capsule_envelopes import LazyCapsuleIndex
from backend.core.nanoparticle_capsule_placement import Capsule
from backend.core.nanoparticle_geometry_reuse import scoped_attachment_geometry

_active = ContextVar('native_attachment_geometry_preparation', default=None)


def _key(record):
    return record.get('strand_id'), record.get('helix_id'), record.get('overhang_id')


class _StaticView:
    """Current groups backed by unchanged source leaves and new native groups."""

    def __init__(self, prepared, grouped, changed):
        self.prepared, self.grouped = prepared, grouped
        self.base_groups, self.new_groups = {}, {}
        fresh = []
        self.coarse = []
        for index, (key, points) in enumerate(grouped.items()):
            if key in prepared.group_ids and key[1] not in changed:
                self.base_groups[index] = prepared.group_ids[key]
                self.coarse.append(prepared.coarse[key])
            else:
                self.new_groups[index] = len(fresh)
                fresh.append(points)
                self.coarse.append(Capsule.enclosing(points))
        self.fresh = LazyCapsuleIndex(fresh)
        self.base_excluded = set(range(len(prepared.group_ids))) - set(self.base_groups.values())
        self.default = self.excluding_groups(())

    def excluding_groups(self, group_ids):
        from backend.core.nanoparticle_primitive_placement import _UnionIndex

        group_ids = tuple(group_ids)
        base = self.base_excluded | {self.base_groups[i] for i in group_ids if i in self.base_groups}
        new = {self.new_groups[i] for i in group_ids if i in self.new_groups}
        return _UnionIndex(self.prepared.index.excluding_groups(base), self.fresh.excluding_groups(new))

    def minimum_gap(self, moving, ceiling=1., *, _witness=None):
        return self.default.minimum_gap(moving, ceiling=ceiling, _witness=_witness)


class PreparedAttachment:
    def __init__(self, source, nanoparticle_id, *, native_records=None):
        from backend.core.nanoparticle_primitive_placement import _grouped

        if not any(p.id == nanoparticle_id for p in source.nanoparticles):
            raise ValueError('Attachment preparation requires an existing nanoparticle')
        self.source, self.nanoparticle_id = source, nanoparticle_id
        # Supplied only by the private worker capture, bound by the host to
        # the exact document/session/revision. Not a display or HTTP input.
        self.geometry_reused = native_records is not None
        self.records = native_records if self.geometry_reused else fitting_geometry(source)
        owned = {r.strand_id for owner in source.nanoparticle_conjugations
                 if owner.nanoparticle_id == nanoparticle_id for r in owner.surface_strands}
        self.grouped = _grouped([n for n in self.records if n.get('strand_id') not in owned])
        self.group_ids = {key: index for index, key in enumerate(self.grouped)}
        self.index = LazyCapsuleIndex(self.grouped.values())
        self.coarse = {key: Capsule.enclosing(points) for key, points in self.grouped.items()}

    def geometry(self, design):
        if design is self.source:
            return self.records, frozenset()
        return scoped_attachment_geometry(self.source, design, self.records)

    def static(self, geometry, owned, targets, changed):
        from backend.core.nanoparticle_primitive_placement import _grouped

        records = [n for n in geometry if n.get('strand_id') not in owned
                   and n.get('overhang_id') not in targets]
        keys = dict.fromkeys(_key(n) for n in records)
        renewed = _grouped([n for n in records
                            if n['helix_id'] in changed or _key(n) not in self.grouped])
        grouped = {key: renewed[key] if key in renewed else self.grouped[key] for key in keys}
        return _StaticView(self, grouped, changed)


def prepare_attachment(source, nanoparticle_id, *, native_records=None):
    """Prepare native bounds, optionally reusing the host's exact source records."""
    return PreparedAttachment(source, nanoparticle_id, native_records=native_records)


@contextmanager
def use_attachment_preparation(prepared, source, nanoparticle_id):
    """Activate only the exact isolated capture; stale/mismatched caches miss."""
    valid = (isinstance(prepared, PreparedAttachment) and prepared.source is source
             and prepared.nanoparticle_id == nanoparticle_id)
    token = _active.set(prepared if valid else None)
    try:
        yield
    finally:
        _active.reset(token)


def prepared_geometry(design, nanoparticle_id):
    """Private solve hook; the worker controls the enclosing exact-source scope."""
    prepared = _active.get()
    if prepared is None or prepared.nanoparticle_id != nanoparticle_id:
        return None
    result = prepared.geometry(design)
    return (prepared, *result) if result is not None else None
