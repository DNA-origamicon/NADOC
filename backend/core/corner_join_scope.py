"""Endpoint and scaffold scope checks for incremental Corner Join construction."""

import numpy as np


def tip_direction(bp, occupied, tangent):
    """Return the occupied side and the axis pointing away from the interface."""
    low, high = min(occupied), max(occupied)
    at_low, at_high = bp <= low + 3, bp >= high - 3
    if at_low == at_high:
        raise ValueError("Corner Join requires an unambiguous terminal shaft tip.")
    return at_low, np.asarray(tangent) * (1 if at_low else -1)


def interface_scaffold(design, helix_ids):
    strands = [s for s in design.scaffolds()
               if any(d.helix_id in helix_ids for d in s.domains)]
    if len(strands) != 1:
        raise ValueError("Corner Join must produce one continuous scaffold through the selected interface.")
    return strands[0]


def has_scaffold_cap(design, key, moving_ids):
    """A selected moving tip is already joined to another moving scaffold rail."""
    hid, bp, direction = key
    for strand in design.scaffolds():
        for a, b in zip(strand.domains, strand.domains[1:]):
            endpoints = ((a.helix_id, a.end_bp, a.direction.value),
                         (b.helix_id, b.start_bp, b.direction.value))
            if key not in endpoints:
                continue
            if a.helix_id == b.helix_id or a.helix_id not in moving_ids or b.helix_id not in moving_ids:
                continue
            if a.end_bp != b.start_bp:
                continue
            if any({(x.half_a.helix_id, x.half_a.index, x.half_a.strand.value),
                    (x.half_b.helix_id, x.half_b.index, x.half_b.strand.value)} == set(endpoints)
                   for x in design.crossovers):
                return True
    return False


def zero_insert_bond_lengths(design, model, seam_ids):
    """Measure intended direct O3′–P seams, which have no insertion atom IDs."""
    atoms = {(a.helix_id, a.bp_index, a.direction, a.name): a for a in model.atoms
             if not a.crossover_id and not a.copy_k and not a.extension_id}
    lengths = []
    for link in design.forced_ligations:
        if link.id not in seam_ids or link.extra_bases:
            continue
        points = []
        for end, name in (("three_prime", "O3'"), ("five_prime", "P")):
            key = (getattr(link, end + '_helix_id'), getattr(link, end + '_bp'),
                   getattr(link, end + '_direction').value, name)
            if key not in atoms:
                raise ValueError('Corner seam endpoint atom is missing; bond review is incomplete.')
            a = atoms[key]
            points.append(np.array([a.x, a.y, a.z]))
        lengths.append(float(np.linalg.norm(points[1] - points[0])))
    return lengths
