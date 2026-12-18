"""Final-frame placement for zero-depth Join/Brace and whole-face inserts.

The ordinary insert path follows a single source helix during deformation.
These links span two independently posed parts. Build them with the Corner
solver after both anchor poses are known, before individual residue edits.
"""

from collections import defaultdict

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from backend.core.atomistic_validation import CLASH_NM
from backend.core.corner_seam_clashes import nonbonded_candidates
from backend.core.join_staple_routing import is_face_seam
from backend.core.ring_piercing import model_piercings


def posed_join_links(design, exclude_helix_ids=None):
    return tuple(
        link
        for link in design.forced_ligations
        if link.extra_bases
        and not link.phase_join_steps
        and (link.id.startswith("phase-zero-") or is_face_seam(link))
        and not (
            exclude_helix_ids
            and (
                link.three_prime_helix_id in exclude_helix_ids
                or link.five_prime_helix_id in exclude_helix_ids
            )
        )
    )


_FIXED = {"P", "OP1", "OP2", "O3'", "O5'", "C3'", "C5'"}


def _clear(local, points, moving):
    """Retain the native ring test and bonded-neighbour clash exclusions."""
    for hit in model_piercings(local, positions=points, max_report=10000):
        if moving.intersection(hit["ring_serials"] + hit["bond_serials"]):
            return False
    pairs = cKDTree(points).query_pairs(CLASH_NM, output_type="ndarray")
    clashes = nonbonded_candidates(
        pairs, np.asarray(local.bonds, dtype=np.int64).reshape(-1, 2), len(points)
    )
    return not any(moving.intersection(pair) for pair in clashes)


def _rotate_insert(model, xyz, tree, bonds, ids):
    from backend.core.atomistic import AtomisticModel

    # Reviewed pyrimidine motion only. Keep both anchor carbons, the bridge
    # oxygens and phosphate fixed throughout the search.
    if "N1" not in ids or "N9" in ids or not {"C3'", "C5'"} <= ids.keys():
        return
    pivot = xyz[ids["C3'"]]
    axis = pivot - xyz[ids["C5'"]]
    length = np.linalg.norm(axis)
    if length < 1e-12:
        return
    nearby = sorted(tree.query_ball_point(pivot, 2.25))
    index = {j: i for i, j in enumerate(nearby)}
    move = [i for name, i in ids.items() if name not in _FIXED]
    if not all(i in index for i in move):
        return
    mask = np.zeros(len(xyz), bool)
    mask[nearby] = True
    local = AtomisticModel(
        atoms=[model.atoms[j] for j in nearby],
        bonds=[(index[i], index[j]) for i, j in bonds[mask[bonds].all(1)]],
    )
    indices = [index[i] for i in move]
    moving = set(indices)
    points = xyz[nearby]
    if _clear(local, points, moving):
        return
    # Prefer the smallest clear rotation. If none is clear, keep the fit.
    for step in range(5, 181, 5):
        for angle in (step, -step):
            rotation = Rotation.from_rotvec(axis / length * np.deg2rad(angle))
            points[indices] = pivot + rotation.apply(xyz[move] - pivot)
            if _clear(local, points, moving):
                xyz[move] = points[indices]
                for j in move:
                    atom = model.atoms[j]
                    atom.x, atom.y, atom.z = map(float, xyz[j])
                return


def clear_insert_piercings(model, links):
    """Consider only inserted residues implicated by a bond/ring intersection."""
    selected = {link.id for link in links}
    groups = defaultdict(dict)
    for a in model.atoms:
        if a.crossover_id in selected:
            groups[a.crossover_id, a.extra_base_k][a.name] = a.serial
    if not groups:
        return
    xyz = np.array([(a.x, a.y, a.z) for a in model.atoms])
    affected = {}
    for hit in model_piercings(model, positions=xyz, max_report=100000):
        for i in hit["ring_serials"] + hit["bond_serials"]:
            a = model.atoms[i]
            key = a.crossover_id, a.extra_base_k
            if key in groups:
                affected[key] = groups[key]
    if affected:
        tree = cKDTree(xyz)
        bonds = np.asarray(model.bonds)
        for ids in affected.values():
            _rotate_insert(model, xyz, tree, bonds, ids)
