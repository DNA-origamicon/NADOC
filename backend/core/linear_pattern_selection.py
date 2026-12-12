"""Typed linear-pattern sources; source documents are never mutated.

Independent DNA uses the existing clipboard copy operation. Existing-site DNA
uses only translated, phase-matched, vacant directed nucleotide addresses.
Overhang-only patterns are handled by the native extrusion placement gate.
"""
import uuid

import numpy as np

from backend.core.clipboard_scope import domain_scope, scoped_source
from backend.core.cluster_copy import ClusterCopyReport
from backend.core.element_copy import paste_elements


def copy_selection(design, offsets, *, cluster_ids, strand_ids, domains,
                   protein_ids, nanoparticle_ids, overhang_ids, dna_placement,
                   id_seed, organization_copy, next_helical_period=False, axis=None):
    if design.group_organization is not None or organization_copy is not None:
        raise ValueError("General selections require the ordinary part editor")
    for values in (cluster_ids, strand_ids, protein_ids, nanoparticle_ids, overhang_ids):
        if len(values) != len(set(values)):
            raise ValueError("Select each source only once")
    refs = ([{"kind": "cluster", "id": i} for i in cluster_ids]
        + [{"kind": "strand", "id": i} for i in strand_ids]
        + [{"kind": "domain", "strandId": d['strand_id'], "domainIndex": d['domain_index']} for d in domains]
        + [{"kind": "protein", "id": i} for i in protein_ids]
        + [{"kind": "nanoparticle", "id": i} for i in nanoparticle_ids])
    seed = id_seed or str(uuid.uuid4())
    if overhang_ids:
        if refs:
            raise ValueError("Pattern overhangs separately so each destination can be validated")
        from backend.core.linear_pattern_overhangs import copy_overhangs
        return copy_overhangs(design, overhang_ids, offsets, seed,
                              next_helical_period=next_helical_period, axis=axis)
    selected, proteins, particles = domain_scope(design, refs)
    # Keep whole-cluster patterns on their lattice/frame-aware path, including
    # extruded cluster placement. Mixed scopes cannot silently change that policy.
    if cluster_ids and (strand_ids or domains or proteins or particles):
        raise ValueError("Pattern clusters separately from other source types")
    if not selected and not proteins and not particles:
        raise ValueError("Select strands, domains, clusters, nanoparticles, proteins or overhangs")
    scoped, geometry = scoped_source(design, selected, id_seed=seed)
    # Preserve partial sequence spans, and reject special loop ownership until
    # that copy contract can retain all annotations without truncation.
    from backend.core.sequences import strand_sequence_segments
    for source in design.strands:
        chosen = [i for i in range(len(source.domains)) if (source.id, i) in selected]
        if not chosen:
            continue
        if source.loops:
            raise ValueError("Patterning strands with authored loops is not supported yet")
        segments = strand_sequence_segments(design, source)
        for fragment in scoped.strands:
            indices = [i for i in chosen if source.domains[i] in fragment.domains]
            if indices and source.sequence is not None:
                fragment.sequence = ''.join(source.sequence[segments[i]['start']:segments[i]['start'] + segments[i]['length']] for i in indices)
    if dna_placement == 'existing':
        if proteins or particles or cluster_ids:
            raise ValueError("Existing-helix placement applies only to strands and domains")
        from backend.core.linear_pattern_sites import copy_to_sites
        return copy_to_sites(design, scoped, offsets, seed)
    if dna_placement != 'independent':
        raise ValueError("Choose independent DNA or existing helices")
    if any(o.parent_overhang_id for o in scoped.overhangs):
        raise ValueError("Independent patterns cannot yet preserve chained overhang ownership")
    # An isolated overhang domain has no embedded attachment; it must use the
    # overhang placement mode instead of turning into a free strand.
    # Conjugate endpoints are auxiliary overhangs owned by the selected NP.
    # Copy their complete grafts with their owner, not as lattice-site overhangs.
    particle_strands = {r.strand_id for c in design.nanoparticle_conjugations
                        if c.nanoparticle_id in particles for r in c.surface_strands}
    particle_strands.update(r.strand_id for p in design.nanoparticles
                            if p.id in particles for r in p.biotin_dna)
    for strand in scoped.strands:
        if strand.id in particle_strands:
            continue
        if any(d.overhang_id for d in strand.domains) and all(d.overhang_id for d in strand.domains):
            raise ValueError("Select the overhang itself to pattern onto valid attachment sites")
    result = design
    for key, offset in offsets[1:]:
        matrix = np.eye(4)
        matrix[:3, 3] = offset
        result, _ = paste_elements(result, scoped, proteins, particles,
            placement=matrix, strand_ids=[s.id for s in scoped.strands],
            source_geometry=geometry, pose_source=design, id_seed=f'{seed}/{key}')
    old = {h.id for h in design.helices}
    ids = [h.id for h in result.helices if h.id not in old]
    return result, ids, [ClusterCopyReport(copied_helix_ids=ids)]
