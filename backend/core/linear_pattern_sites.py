"""Copy plain DNA onto existing vacant, translation-equivalent lattice sites."""
import uuid

import numpy as np
from scipy.spatial import cKDTree

from backend.core.cluster_copy import ClusterCopyReport
from backend.core.deformation import deformed_nucleotide_positions
from backend.core.sequences import domain_bp_range

SITE_TOLERANCE_NM = 0.05


def copy_to_sites(design, source, offsets, seed):
    if source.overhangs or source.extensions or any(d.binds_overhang_id for s in source.strands for d in s.domains):
        raise ValueError("Existing-helix placement currently requires DNA without overhangs, binders or extensions")
    if design.nucleotide_transforms or any(c.domain_ids for c in design.cluster_transforms):
        raise ValueError("Existing-helix placement cannot resolve domain or individual-base poses yet")
    if any(h.loop_skips or h.native_residues for h in design.helices):
        raise ValueError("Existing-helix placement requires ordinary helices without loop/skip or native residue records")
    sites = {}
    for h in design.helices:
        if h.id in design.reference_helix_ids():
            continue
        for n in deformed_nucleotide_positions(h, design):
            sites[h.id, n.bp_index, n.direction] = np.asarray(n.position)
    keys = list(sites)
    if not keys:
        raise ValueError("No destination helix sites are available")
    tree = cKDTree([sites[k] for k in keys])
    occupied = {(d.helix_id, bp, d.direction) for s in design.strands for d in s.domains for bp in domain_bp_range(d)}
    result = design.model_copy(deep=True)
    for key, offset in offsets[1:]:
        mapping = {}
        domains_by_strand = []
        for strand in source.strands:
            domains = []
            for domain in strand.domains:
                addresses = []
                for bp in domain_bp_range(domain):
                    original = (domain.helix_id, bp, domain.direction)
                    if original not in sites:
                        raise ValueError("Source nucleotide has no ordinary helix site")
                    candidates = [keys[i] for i in tree.query_ball_point(sites[original] + offset, SITE_TOLERANCE_NM)
                                  if keys[i][2] == domain.direction]
                    if len(candidates) != 1:
                        raise ValueError(f"Pattern instance {key} does not land on unique phase-matched helix sites (0.05 nm tolerance)")
                    target = candidates[0]
                    if target in occupied:
                        raise ValueError(f"Pattern instance {key} overlaps occupied DNA")
                    occupied.add(target)
                    mapping[original] = target
                    addresses.append(target)
                step = 1 if domain.end_bp >= domain.start_bp else -1
                if any(a[0] != addresses[0][0] or a[1] != addresses[0][1] + i * step for i, a in enumerate(addresses)):
                    raise ValueError("A patterned domain must occupy consecutive sites on one helix")
                domains.append(domain.model_copy(update={'helix_id': addresses[0][0], 'start_bp': addresses[0][1], 'end_bp': addresses[-1][1]}))
            domains_by_strand.append((strand, domains))
        def identity(kind, old):
            return str(uuid.uuid5(uuid.NAMESPACE_URL, f'{seed}/{key}/{kind}/{old}'))
        for strand, domains in domains_by_strand:
            result.strands.append(strand.model_copy(deep=True, update={'id': identity('strand', strand.id), 'domains': domains, 'routing_seed': None}))
        for crossover in design.crossovers:
            a, b = crossover.half_a, crossover.half_b
            ka, kb = (a.helix_id, a.index, a.strand), (b.helix_id, b.index, b.strand)
            if ka in mapping and kb in mapping:
                def half(h, k):
                    hid, bp, direction = mapping[k]
                    return h.model_copy(update={'helix_id': hid, 'index': bp, 'strand': direction})
                result.crossovers.append(crossover.model_copy(deep=True, update={'id': identity('crossover', crossover.id), 'half_a': half(a, ka), 'half_b': half(b, kb)}))
        for ligation in design.forced_ligations:
            ka = (ligation.three_prime_helix_id, ligation.three_prime_bp, ligation.three_prime_direction)
            kb = (ligation.five_prime_helix_id, ligation.five_prime_bp, ligation.five_prime_direction)
            if ka in mapping and kb in mapping:
                changes = {'id': identity('ligation', ligation.id)}
                for prefix, k in [('three_prime', ka), ('five_prime', kb)]:
                    for suffix, value in zip(['helix_id', 'bp', 'direction'], mapping[k]):
                        changes[f'{prefix}_{suffix}'] = value
                result.forced_ligations.append(ligation.model_copy(deep=True, update=changes))
    return result, [], [ClusterCopyReport()]
