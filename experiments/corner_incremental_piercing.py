"""Diagnostic-only exact reuse of unchanged bond/ring intersection tests.

Topology is fixed by the archived consolidation worker. Every pair involving a
changed bond or ring is re-evaluated by the original vectorized scan; all other
pairs have bit-identical coordinates and reuse their original results.
"""

from collections import OrderedDict
from copy import deepcopy
import weakref
import numpy as np
from scipy.spatial import cKDTree


class IncrementalPiercing:
    def __init__(self, module):
        self.module = module
        self.original = module.model_piercings
        self.cache = OrderedDict()

    def prepare(self, model, xyz):
        m = self.module
        atoms = model.atoms
        residues = {}
        for i, a in enumerate(atoms):
            residues.setdefault(m.residue_key(a), {})[a.name] = i
        rings = []
        for names in residues.values():
            for kind, ordered in m.ring_names_for(names):
                rings.append(
                    (m._label(atoms, names), kind, [names[n] for n in ordered])
                )
        bonds = [
            (i, j)
            for i, j in model.bonds
            if not atoms[i].name.startswith("H") and not atoms[j].name.startswith("H")
        ]
        assert len(set(bonds)) == len(bonds)
        ring_index = {tuple(r[2]): i for i, r in enumerate(rings)}
        assert len(ring_index) == len(rings)
        bond_index = {b: i for i, b in enumerate(bonds)}
        baseline = m._scan(xyz, bonds, rings, max_report=100000)
        assert len(baseline) < 100000
        indices = np.asarray(bonds, dtype=int).reshape(-1, 2)
        ring_groups = {
            size: np.array([r[2] for r in rings if len(r[2]) == size], dtype=int)
            for size in set(len(r[2]) for r in rings)
        }
        group_ids = {
            size: np.array([i for i, r in enumerate(rings) if len(r[2]) == size])
            for size in ring_groups
        }
        return dict(
            owner=weakref.ref(model),
            xyz=xyz.copy(),
            bonds=bonds,
            indices=indices,
            rings=rings,
            ring_index=ring_index,
            bond_index=bond_index,
            baseline=baseline,
            groups=ring_groups,
            group_ids=group_ids,
            midtree=cKDTree(0.5 * (xyz[indices[:, 0]] + xyz[indices[:, 1]])),
            atom_count=len(atoms),
            bond_count=len(model.bonds),
        )

    def __call__(
        self, model, *, positions=None, max_report=200, progress=None, cancelled=None
    ):
        if len(model.atoms) < 5000 or progress is not None or cancelled is not None:
            return self.original(
                model,
                positions=positions,
                max_report=max_report,
                progress=progress,
                cancelled=cancelled,
            )
        xyz = (
            np.asarray(positions, dtype=float)
            if positions is not None
            else np.array([(a.x, a.y, a.z) for a in model.atoms])
        )
        if not np.isfinite(xyz).all():
            return self.original(model, positions=xyz, max_report=max_report)
        key = id(model)
        state = self.cache.get(key)
        if state is None or state["owner"]() is not model:
            state = self.prepare(model, xyz)
            self.cache[key] = state
            while len(self.cache) > 8:
                self.cache.popitem(last=False)
        assert (
            len(model.atoms) == state["atom_count"]
            and len(model.bonds) == state["bond_count"]
        )
        changed = np.any(xyz != state["xyz"], axis=1)
        bond_changed = changed[state["indices"]].any(axis=1)
        ring_changed = np.zeros(len(state["rings"]), dtype=bool)
        centres = np.zeros((len(state["rings"]), 3))
        for size, indices in state["groups"].items():
            ids = state["group_ids"][size]
            ring_changed[ids] = changed[indices].any(axis=1)
            centres[ids] = xyz[indices].mean(axis=1)
        hits = [
            deepcopy(h)
            for h in state["baseline"]
            if not bond_changed[state["bond_index"][tuple(h["bond_serials"])]]
            and not ring_changed[state["ring_index"][tuple(h["ring_serials"])]]
        ]
        moving = [state["bonds"][i] for i in np.flatnonzero(bond_changed)]
        if moving:
            hits += self.module._scan(xyz, moving, state["rings"], max_report=100000)
        ids = np.flatnonzero(ring_changed)
        if len(ids):
            # Overfetch only broad-phase candidates. Original scan still enforces
            # its exact SEARCH_NM boundary and triangle intersection rules.
            near = state["midtree"].query_ball_point(
                centres[ids], self.module.SEARCH_NM * (1 + 1e-12)
            )
            possible = sorted(
                {int(i) for row in near for i in row if not bond_changed[i]}
            )
            fixed = [state["bonds"][i] for i in possible]
            if fixed:
                hits += self.module._scan(
                    xyz, fixed, [state["rings"][i] for i in ids], max_report=100000
                )
        assert len(hits) < 100000
        hits.sort(
            key=lambda h: (
                state["bond_index"][tuple(h["bond_serials"])],
                state["ring_index"][tuple(h["ring_serials"])],
            )
        )
        hits = hits[:max_report]
        for h in hits:
            i, j = h["bond_serials"]
            atoms = model.atoms
            m = self.module
            h["bond"] = (
                f"{m._label(atoms, {atoms[i].name: i})}:{atoms[i].name}-{m._label(atoms, {atoms[j].name: j})}:{atoms[j].name}"
            )
            h["crossover_ids"] = sorted(
                {
                    c
                    for c in (
                        atoms[i].crossover_id,
                        atoms[j].crossover_id,
                        atoms[h["ring_serials"][0]].crossover_id,
                    )
                    if c
                }
            )
        return hits
