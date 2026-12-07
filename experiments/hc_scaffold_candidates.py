"""Isolated HC Autoscaffold A/B providers; never imported by product code.

Requires the scoped session authorization recorded by study_hc_scaffold_geometry.
Candidates modify derived atom coordinates only, not native authoring inputs.
"""
from contextlib import contextmanager
from dataclasses import replace
from unittest.mock import patch

import numpy as np


def identity(atom):
    return (atom.helix_id, atom.bp_index, str(atom.direction), atom.name,
            atom.crossover_id or '', atom.extra_base_k, atom.copy_k,
            atom.extension_id or '', atom.residue)


def points(model):
    return np.array([[a.x, a.y, a.z] for a in model.atoms])


@contextmanager
def stable_order():
    """Order local atoms/bonds by native identity and environment by coordinates."""
    from backend.core import corner_seam_closure as closure
    from backend.core.atomistic import AtomisticModel
    original = closure.close_component

    def ordered(model, *, environment=None, **kwargs):
        ids = sorted(range(len(model.atoms)), key=lambda i: identity(model.atoms[i]))
        inverse = {old: new for new, old in enumerate(ids)}
        local = AtomisticModel(atoms=[replace(model.atoms[i], serial=j) for j, i in enumerate(ids)],
            bonds=sorted(tuple(sorted((inverse[i], inverse[j]))) for i, j in model.bonds))
        if environment is not None:
            environment = np.asarray(environment)
            environment = environment[np.lexsort(environment.T[::-1])]
        result = original(local, environment=environment, **kwargs)
        for old, atom in zip(ids, local.atoms):
            model.atoms[old].x, model.atoms[old].y, model.atoms[old].z = atom.x, atom.y, atom.z
        return result

    with patch.object(closure, 'close_component', ordered):
        yield


def corner_membership(design, model):
    from backend.core.corner_seam_placement import corner_insert_links, _closure_components
    from backend.core.corner_seam_closure import ComponentClosure
    from backend.core.atomistic import AtomisticModel
    rows = []
    links = corner_insert_links(design)
    for link, (ids, bonds, _) in zip(links, _closure_components(model, links)):
        local = AtomisticModel(atoms=[replace(model.atoms[i], serial=j) for j, i in enumerate(ids)], bonds=bonds)
        movable = {ids[i] for i in ComponentClosure(local).movable}
        rows.append((link, set(ids), movable))
    return rows


def reuse_solved(before, donor, after, current, *, anchor_tolerance_nm=1e-9):
    """Copy only original Corner-owned movable atoms, when rigid anchors agree.

    A copy is a proposed diagnostic state until the entire resulting model has
    passed the unchanged clash, piercing and bond checks. No best-effort fallback
    conceals an incompatible donor. Other atoms remain exactly the routed atoms.
    """
    from backend.core.atomistic import AtomisticModel
    candidate = AtomisticModel(atoms=[replace(a) for a in current.atoms], bonds=list(current.bonds))
    old = {identity(a): a for a in donor.atoms}
    assert len(old) == len(donor.atoms)
    old_links = {link.id: link for link in before.forced_ligations}
    report, moved = [], set()
    for link, ids, movable in corner_membership(after, current):
        assert link == old_links[link.id]
        anchor_delta = max((np.linalg.norm(np.array([old[identity(current.atoms[i])].x,
            old[identity(current.atoms[i])].y, old[identity(current.atoms[i])].z]) -
            [current.atoms[i].x, current.atoms[i].y, current.atoms[i].z]) for i in ids - movable), default=0.)
        eligible = bool(anchor_delta <= anchor_tolerance_nm)
        report.append(dict(link=link.id, rigid_anchor_delta_nm=float(anchor_delta),
                           eligible=eligible, movable_atoms=len(movable)))
        if eligible:
            for i in movable:
                atom = old[identity(current.atoms[i])]
                candidate.atoms[i].x, candidate.atoms[i].y, candidate.atoms[i].z = atom.x, atom.y, atom.z
            moved.update(movable)
    outside = sorted(set(range(len(current.atoms))) - moved)
    assert np.array_equal(points(candidate)[outside], points(current)[outside])
    return candidate, dict(anchors=report, outside_selection_max_delta_nm=0., moved_atom_count=len(moved))


def measure(design, model, reference=None):
    from backend.core.atomistic_validation import CLASH_NM
    from backend.core.corner_seam_clashes import find_clashes
    from backend.core.ring_piercing import piercing_report
    xyz = points(model)
    edges = np.asarray(model.bonds, dtype=int)
    lengths = np.linalg.norm(xyz[edges[:, 0]]-xyz[edges[:, 1]], axis=1)
    clashes = find_clashes(xyz, np.isfinite(xyz).all(1), model.bonds, CLASH_NM, 100000)
    piercing = piercing_report(design, model=model)
    ref = points(reference) if reference else xyz
    previous = np.linalg.norm(ref[edges[:, 0]]-ref[edges[:, 1]], axis=1)
    junctions = []
    for link, ids, movable in corner_membership(design, model):
        mask = np.isin(edges, list(movable)).any(1)
        junctions.append(dict(link=link.id,
            endpoint_labels=[str(next(h.label if h.label is not None else index for index, h in enumerate(design.helices)
                if h.id == hid)) for hid in (link.three_prime_helix_id, link.five_prime_helix_id)],
            endpoint_bp=[link.three_prime_bp, link.five_prime_bp],
            max_bond_nm=float(lengths[mask].max(initial=0)), bonds_over_0_200nm=int((lengths[mask] > .2).sum()),
            max_displacement_nm=float(np.linalg.norm(xyz[list(ids)]-ref[list(ids)], axis=1).max(initial=0)),
            clashes=sum(bool(set(hit['serials']) & ids) for hit in clashes),
            piercings=sum(bool(set([*hit['bond_serials'], *hit['ring_serials']]) & ids) for hit in piercing['pierced'])))
    return dict(atoms=len(xyz), bonds=len(edges), finite=bool(np.isfinite(xyz).all()),
        clashes=len(clashes), ring_piercings=piercing['n_pierced'],
        max_bond_nm=float(lengths.max(initial=0)), bonds_over_0_200nm=int((lengths > .2).sum()),
        new_bonds_over_0_200nm=int(((lengths > .2) & (previous <= .2)).sum()),
        max_displacement_nm=float(np.linalg.norm(xyz-ref, axis=1).max(initial=0)),
        junctions=junctions, clash_details=clashes, piercing_details=piercing['pierced'])
