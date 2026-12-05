"""Resolve complete duplex selections and preserve grouping through native Corner.

Membership is derived from authored topology, never from displayed coordinates.
"""
from backend.core.cluster_bases import base_key, claimed_elsewhere, occupied_keys, validate_base_members
from backend.core.models import ClusterBaseRef


def require_whole_helix_selection(design, cluster):
    if cluster.domain_ids:
        raise ValueError('Corner needs a cross-section of whole helices.')
    if not cluster.base_ids:
        return
    validate_base_members(design, cluster)
    selected = set(cluster.helix_ids)
    expected = {key for key in occupied_keys(design) if key[0] in selected}
    actual = {base_key(ref) for ref in cluster.base_ids}
    if actual != expected or actual & claimed_elsewhere(design, cluster):
        raise ValueError('Corner needs every occupied base of each selected helix; this cluster is a partial duplex selection.')


def require_preservable_overlap(design, selected, owner_id):
    for cluster in design.cluster_transforms:
        if cluster.id == owner_id or not selected.intersection(cluster.helix_ids):
            continue
        if cluster.base_ids or cluster.domain_ids:
            raise ValueError('Corner must remap overlapping partial placement membership.')
        if (cluster.translation != [0, 0, 0] or cluster.rotation != [0, 0, 0, 1]
                or cluster.pivot != [0, 0, 0] or cluster.parent_cluster_id
                or cluster.overhang_duplex_driver_id):
            raise ValueError('Corner cannot yet preserve a posed overlapping group. Use an identity encompassing group.')


def remap_corner_groups(design, new_helices, new_strands, outgoing, owner_id):
    """Keep encompassing groups and carry exact ownership onto both new wedges."""
    topology = design.copy_with(helices=new_helices, strands=new_strands)
    selected = set(outgoing)
    replacement = selected | set(outgoing.values())
    bases = [ClusterBaseRef(helix_id=h, bp_index=bp, direction=d, copy_k=k)
             for h, bp, d, k in occupied_keys(topology) if h in replacement]
    clusters = []
    for cluster in design.cluster_transforms:
        additions = [outgoing[hid] for hid in cluster.helix_ids if hid in outgoing]
        if not additions:
            clusters.append(cluster)
            continue
        fields = {'helix_ids': [*cluster.helix_ids, *additions]}
        if cluster.id == owner_id and cluster.base_ids:
            fields['base_ids'] = [ref for ref in cluster.base_ids if ref.helix_id not in selected] + bases
        clusters.append(cluster.model_copy(update=fields))
    return clusters
