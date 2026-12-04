"""Rebind whole-scaffold selections after a geometry edit reroutes their nick.

Evidence comes from independent source execution, never recovery snapshots.
Ambiguous, split, merged or removed footprints retain the original selector and
therefore the ordinary missing-reference error. This is edit-time binding only;
independent replay still requires the exact saved strand identity.
"""
from backend.core.models import StrandType


def _footprint(strand):
    return frozenset((d.helix_id, d.direction) for d in strand.domains)


def _scaffolds(design):
    return [s for s in design.strands
            if s.strand_type == StrandType.SCAFFOLD and not s.is_reference]


class SequenceEditBinding:
    def __init__(self):
        self.targets = {}

    def observe(self, kind, design, params):
        if kind != 'assign-scaffold-sequence' or not params.get('strand_id'):
            return
        identity = params['strand_id']
        target = design.find_strand(identity)
        if target is None or target not in _scaffolds(design):
            return
        footprint = _footprint(target)
        touching = [s for s in _scaffolds(design) if _footprint(s) & footprint]
        resolved = footprint if footprint and len(touching) == 1 else None
        if identity in self.targets and self.targets[identity] != resolved:
            resolved = None
        self.targets[identity] = resolved

    def bind(self, entry, design):
        if getattr(entry, 'op_kind', None) != 'assign-scaffold-sequence':
            return entry
        identity = entry.params.get('strand_id')
        if not identity or design.find_strand(identity) is not None:
            return entry
        footprint = self.targets.get(identity)
        matches = [s for s in _scaffolds(design) if _footprint(s) == footprint]
        # A second scaffold touching the footprint indicates changed ownership,
        # even when only one of the new scaffolds spans every original helix.
        touching = [s for s in _scaffolds(design) if _footprint(s) & (footprint or set())]
        if len(matches) != 1 or len(touching) != 1:
            return entry
        return entry.model_copy(update={'params': {**entry.params, 'strand_id': matches[0].id}})
