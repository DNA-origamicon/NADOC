"""Audited geometry footprint for NP attachment and its inverse.

This migration adapter compares native before/after models once. It is NOT yet
O(changed entities): command-produced writes will replace the comparison after
their equivalence is qualified. Unknown/global providers retain full geometry.
The footprint is derived display data, never a replacement authoring history.
"""
from dataclasses import dataclass

from backend.core.part_dependencies import Dependencies, Resource
from backend.core.part_history_contract import FIELD_ROLES


@dataclass(frozen=True)
class AttachmentGeometryChange:
    helices: frozenset[str]
    strands: frozenset[str]
    removed_strands: frozenset[str]
    owners: frozenset[str]
    dependencies: Dependencies


def attachment_geometry_change(before, after):
    if before.id != after.id or before.active_loadout_id != after.active_loadout_id:
        return None
    if set(type(after).model_fields) - FIELD_ROLES.keys():
        return None
    unsupported = ('extensions', 'overhang_connections', 'cluster_join_constraints',
                   'cluster_joints', 'flexible_connections', 'photoproduct_junctions',
                   'nucleotide_transforms', 'atomistic_reference')
    if any(getattr(d, name) for d in (before, after) for name in unsupported):
        return None
    if any(s.loops for d in (before, after) for s in d.strands):
        return None
    local = {'helices', 'strands', 'overhangs', 'nanoparticles', 'cluster_transforms',
             'nanoparticle_conjugations', 'nanoparticle_connection_versions', 'duplexes'}
    for field, role in FIELD_ROLES.items():
        if role not in {'authoring', 'physical', 'presentation'} or field in local:
            continue
        a, b = getattr(before, field), getattr(after, field)
        if field == 'metadata':
            ignored = {'identity_last_known_path', 'identity_confirmed_at', 'modified_at'}
            a, b = a.model_dump(exclude=ignored), b.model_dump(exclude=ignored)
        if a != b:
            return None
    old = {name: {item.id: item for item in getattr(before, name)} for name in local}
    new = {name: {item.id: item for item in getattr(after, name)} for name in local}
    if any(len(mapping[name]) != len(getattr(design, name))
           for mapping, design in ((old, before), (new, after)) for name in local):
        return None
    changed = {name: {key for key in old[name].keys() | new[name].keys()
                      if old[name].get(key) != new[name].get(key)} for name in local}
    owners = set(changed['nanoparticles'])
    for name in ('nanoparticle_conjugations', 'nanoparticle_connection_versions'):
        for identity in changed[name]:
            owners.update(item.nanoparticle_id for item in (old[name].get(identity), new[name].get(identity)) if item)
    if not owners:
        return None
    helices = set(changed['helices'])
    strands = set(changed['strands'])
    geometry_strands = set(changed['strands'])
    for mapping in (old, new):
        children = {}
        for item in mapping['cluster_transforms'].values():
            children.setdefault(item.parent_cluster_id, []).append(item.id)
        affected = set(changed['cluster_transforms'])
        queue = list(affected)
        while queue:
            for child in children.get(queue.pop(), ()):
                if child not in affected:
                    affected.add(child)
                    queue.append(child)
        for identity in affected:
            item = mapping['cluster_transforms'].get(identity)
            if item:
                helices.update(item.helix_ids)
                helices.update(ref.helix_id for ref in item.base_ids)
                for ref in item.domain_ids:
                    strand = mapping['strands'].get(ref.strand_id)
                    if strand is None or not 0 <= ref.domain_index < len(strand.domains):
                        return None
                    helices.add(strand.domains[ref.domain_index].helix_id)
    overhangs = set(changed['overhangs'])
    for identity in changed['duplexes']:
        for item in (old['duplexes'].get(identity), new['duplexes'].get(identity)):
            if item:
                overhangs.update((item.left.overhang_id, item.right.overhang_id))
    # Free-corona orientation depends on its entire owner, including binding
    # membership. Unchanged occupancy does not imply an unchanged carrier pose.
    for mapping in (old, new):
        for owner in mapping['nanoparticle_conjugations'].values():
            if owner.nanoparticle_id in owners:
                strands.update(record.strand_id for record in owner.surface_strands)
                geometry_strands.update(record.strand_id for record in owner.surface_strands)
                helices.update(record.helix_id for record in owner.surface_strands)
        for identity in overhangs:
            item = mapping['overhangs'].get(identity)
            if item:
                helices.add(item.helix_id)
                strands.add(item.strand_id)
        # A moved overhang changes its host helix, not every domain of an
        # otherwise unchanged scaffold. Retain the strand dependency/ownership
        # above, but expand all domains only when the strand itself changed or
        # its NP-owned carrier pose is coupled to the selected particle.
        for identity in geometry_strands:
            item = mapping['strands'].get(identity)
            if item:
                helices.update(domain.helix_id for domain in item.domains)
    kinds = {'helices': 'helix', 'strands': 'strand', 'overhangs': 'overhang',
             'nanoparticles': 'nanoparticle', 'cluster_transforms': 'cluster_transform',
             'nanoparticle_conjugations': 'nanoparticle_conjugation',
             'nanoparticle_connection_versions': 'nanoparticle_connection_version', 'duplexes': 'duplex'}
    writes = {Resource(kinds[name], identity) for name, identities in changed.items() for identity in identities}
    writes.update(Resource('geometry-helix', identity) for identity in helices)
    # Reads are deliberately a whole-source barrier until command execution
    # supplies indexed spatial/absence dependencies. Do not use this as a local
    # validation certificate merely because the output geometry is local.
    contract = Dependencies(reads=frozenset({Resource('part', 'geometry-inputs')}),
                            writes=frozenset(writes), barrier=True)
    return AttachmentGeometryChange(frozenset(helices), frozenset(strands),
                                    frozenset(old['strands'].keys() - new['strands'].keys()),
                                    frozenset(owners), contract)
