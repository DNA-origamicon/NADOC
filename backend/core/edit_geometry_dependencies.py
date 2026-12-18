"""Exact display invalidation for local DNA routing and appearance changes.

History edges describe command ordering. This second graph describes the display
resources those commands actually changed. Unknown fields retain the full path.
"""
from dataclasses import dataclass

from backend.core.part_history_contract import FIELD_ROLES
from backend.core.render_diff import _local_changed_helices, _strand_occupancy


@dataclass(frozen=True)
class GeometryImpact:
    helices: frozenset[str] = frozenset()
    appearance_only: bool = False
    sequence_changed: bool = False


def geometry_impact(before, after):
    if set(type(after).model_fields) - FIELD_ROLES.keys():
        return None
    if before.id != after.id or before.atomistic_reference != after.atomistic_reference:
        return None
    # Geometry/pose changes outside the reviewed routing contract are explicit
    # barriers. In particular, no Corner/Join ownership is inferred from labels.
    allowed = {'strands', 'crossovers'}
    if any(getattr(before, name) != getattr(after, name)
           for name, role in FIELD_ROLES.items() if role == 'authoring' and name not in allowed):
        return None
    from backend.core.scaffold_corner_preservation import owner_key
    if owner_key(before) != owner_key(after):
        return None
    if any(h.phase_miter for h in after.helices) and before.strands != after.strands:
        return None
    if len(before.strands) == len(after.strands):
        fields = {'color', 'sequence', 'custom_scaffold_length'}
        if before.crossovers == after.crossovers and all(
            a == b.model_copy(update={key: getattr(a, key) for key in fields})
            for a, b in zip(before.strands, after.strands)):
            return GeometryImpact(appearance_only=True, sequence_changed=any(
                a.sequence != b.sequence for a, b in zip(before.strands, after.strands)))
    # These providers have additional synthetic/atom-level dependencies. Keep
    # their existing authoritative path until their own scoped contracts apply.
    if after.atomistic_reference is not None:
        return None
    if any(getattr(after, name) for name in ('extensions', 'overhangs', 'overhang_connections',
            'flexible_connections', 'photoproduct_junctions', 'nucleotide_transforms')):
        return None
    if any(strand.loops for strand in [*before.strands, *after.strands]):
        return None  # Loop arcs can span two domain/helix endpoints.
    if any(cluster.domain_ids or cluster.base_ids for cluster in after.cluster_transforms):
        return None  # Ordinal membership can move when a strand splits.
    scope = set(_local_changed_helices(_strand_occupancy(before), _strand_occupancy(after)) or [])
    # Strand flags also affect emitted metadata without changing occupancy.
    old = {strand.id: strand for strand in before.strands}
    for strand in after.strands:
        previous = old.get(strand.id)
        metadata = {'domains', 'color', 'sequence', 'custom_scaffold_length'}
        if previous is not None and previous != strand.model_copy(update={
                field: getattr(previous, field) for field in metadata}):
            scope.update(domain.helix_id for domain in [*previous.domains, *strand.domains])
    old_crossovers = {xo.id: xo for xo in before.crossovers}
    new_crossovers = {xo.id: xo for xo in after.crossovers}
    for identity in old_crossovers.keys() | new_crossovers.keys():
        a, b = old_crossovers.get(identity), new_crossovers.get(identity)
        if a != b:
            if (a and a.extra_bases) or (b and b.extra_bases):
                return None
            for xo in (a, b):
                if xo:
                    scope.update((xo.half_a.helix_id, xo.half_b.helix_id))
    return GeometryImpact(frozenset(scope)) if scope else None
