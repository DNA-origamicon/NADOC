"""Diagnostic cached topology and exact changed-atom contact checks.

No threshold changes. Model topology is immutable in the archived worker.
"""

from collections import OrderedDict, defaultdict
from copy import deepcopy
from dataclasses import replace
import weakref
import numpy as np
from scipy.spatial import cKDTree
from backend.core.atomistic import AtomisticModel
from backend.core.corner_seam_clashes import find_clashes, nonbonded_candidates
from backend.core.corner_seam_closure import _key
from backend.core.atomistic_helpers import _CANON_C3O3P, _CANON_O3PO5, _CANON_PO5C5
from experiments.corner_endpoint_templates import NativeEndpointIndex

try:
    from corner_execution_helpers import coordinates
except ModuleNotFoundError:
    from experiments.corner_execution_helpers import coordinates


class DeltaContacts:
    def __init__(self, model, xyz):
        self.base = xyz.copy()
        self.tree = cKDTree(xyz)
        self.bonds = model.bonds
        self.bond_array = np.asarray(model.bonds, dtype=np.int64).reshape(-1, 2)
        self.hits = find_clashes(
            xyz, np.ones(len(xyz), bool), model.bonds, 0.08, 100000
        )
        assert len(self.hits) < 100000

    def measure(self, xyz):
        changed = np.any(xyz != self.base, axis=1)
        moving = np.flatnonzero(changed)
        hits = [deepcopy(h) for h in self.hits if not changed[h["serials"]].any()]
        candidates = set()
        for a, neighbours in zip(
            moving, self.tree.query_ball_point(xyz[moving], 0.08 * (1 + 1e-12))
        ):
            for b in neighbours:
                if not changed[b]:
                    candidates.add((min(int(a), b), max(int(a), b)))
        if len(moving) > 1:
            for a, b in cKDTree(xyz[moving]).query_pairs(
                0.08 * (1 + 1e-12), output_type="ndarray"
            ):
                candidates.add((int(moving[a]), int(moving[b])))
        if candidates:
            pairs = nonbonded_candidates(
                np.array(sorted(candidates), dtype=np.int64), self.bond_array, len(xyz)
            )
            for a, b in pairs:
                d = float(np.linalg.norm(xyz[a] - xyz[b]))
                if d < 0.08:
                    hits.append(dict(serials=[int(a), int(b)], distance_nm=round(d, 4)))
        if hits:
            # Native ordering uses first occurrence of each spatial hash cell.
            cells = list(map(tuple, (xyz // 0.08).astype(int)))
            ranks = {}
            for cell in cells:
                if cell not in ranks:
                    ranks[cell] = len(ranks)
            hits.sort(
                key=lambda h: (
                    ranks[cells[h["serials"][0]]],
                    h["serials"][0],
                    cells[h["serials"][1]],
                    h["serials"][1],
                )
            )
        assert len(hits) < 100000
        return hits


class PreparedAudit:
    def __init__(self, screen, piercing):
        self.original_screen = screen
        self.piercing = piercing
        self.states = OrderedDict()

    def state(self, model):
        key = id(model)
        s = self.states.get(key)
        if s is None or s["owner"]() is not model:
            xyz = coordinates(model)
            s = dict(
                owner=weakref.ref(model),
                contacts=DeltaContacts(model, xyz),
                atom_count=len(model.atoms),
                bonds=model.bonds,
            )
            self.states[key] = s
            while len(self.states) > 8:
                self.states.popitem(last=False)
        assert len(model.atoms) == s["atom_count"] and model.bonds is s["bonds"]
        return s

    def screen(self, model):
        if len(model.atoms) < 5000:
            return self.original_screen(model)
        s = self.state(model)
        xyz = coordinates(model)
        assert np.isfinite(xyz).all()
        return dict(
            clashes=s["contacts"].measure(xyz),
            piercings=self.piercing(model, positions=xyz, max_report=100000),
            clash_threshold_nm=0.08,
            truncated=False,
        )

    def prepare(self, design, model, s):
        index = NativeEndpointIndex(design, model)
        templates = []
        for pair, links in index.pairs.items():
            link_ids = {link.id for link in links}
            selected = {a.serial for a in model.atoms if a.crossover_id in link_ids}
            for link in links:
                for role in ("three_prime", "five_prime"):
                    key = tuple(
                        getattr(link, role + suffix)
                        for suffix in ("_helix_id", "_bp", "_direction")
                    )
                    selected.update(a.serial for a in index.residues[key])
            ids = sorted(selected)
            remap = {v: i for i, v in enumerate(ids)}
            local = AtomisticModel(
                [replace(model.atoms[v], serial=i) for i, v in enumerate(ids)],
                [
                    (remap[a], remap[b])
                    for a, b in model.bonds
                    if a in remap and b in remap
                ],
            )
            templates.append(
                dict(
                    ids=ids,
                    labels=[index.labels[h] for h in pair],
                    model=local,
                    xyz=None,
                    report=None,
                )
            )
        flexible = {"O3'", "P", "OP1", "OP2", "O5'"}
        s["backbone"] = np.array(
            [
                (i, j)
                for i, j in model.bonds
                if {model.atoms[i].name, model.atoms[j].name} & flexible
            ]
        )
        residues = defaultdict(dict)
        for atom in model.atoms:
            residues[_key(atom)][atom.name] = atom.serial
        chains = []
        for i, j in model.bonds:
            a, b = model.atoms[i], model.atoms[j]
            if a.name == "P" and b.name == "O3'":
                a, b = b, a
            if (
                a.name != "O3'"
                or b.name != "P"
                or not (a.crossover_id or b.crossover_id or a.helix_id != b.helix_id)
            ):
                continue
            first, last = residues[_key(a)], residues[_key(b)]
            chains.append([first["C3'"], a.serial, b.serial, last["O5'"], last["C5'"]])
        s["chains"] = np.array(chains)
        s["templates"] = templates

    def audit(self, design, model):
        s = self.state(model)
        if "templates" not in s:
            self.prepare(design, model, s)
        xyz = coordinates(model)
        templates = []
        for row in s["templates"]:
            ids = row["ids"]
            points = xyz[ids]
            if row["xyz"] is None or not np.array_equal(points, row["xyz"]):
                for a, p in zip(row["model"].atoms, points):
                    a.x, a.y, a.z = map(float, p)
                defects = self.original_screen(row["model"])
                for kind, fields in [
                    ("clashes", ["serials"]),
                    ("piercings", ["bond_serials", "ring_serials"]),
                ]:
                    for hit in defects[kind]:
                        for field in fields:
                            hit[field] = [ids[v] for v in hit[field]]
                row["report"] = dict(
                    helix_labels=row["labels"],
                    atom_serials=ids,
                    passed=not defects["clashes"] and not defects["piercings"],
                    **defects,
                )
                row["xyz"] = points.copy()
            templates.append(deepcopy(row["report"]))
        whole = self.screen(model)
        sets = [set(t["atom_serials"]) for t in templates]
        for kind, fields in [
            ("clashes", ["serials"]),
            ("piercings", ["bond_serials", "ring_serials"]),
        ]:
            for hit in whole[kind]:
                ids = {i for field in fields for i in hit[field]}
                hit["template_indices"] = [
                    i for i, selection in enumerate(sets) if ids & selection
                ]
                hit["within_one_template"] = any(ids <= selection for selection in sets)
                hit["between_strands"] = (
                    len({model.atoms[i].strand_id for i in ids}) > 1
                )
        bonds = s["backbone"]
        lengths = np.linalg.norm(xyz[bonds[:, 0]] - xyz[bonds[:, 1]], axis=1)
        bondpass = bool(lengths.min() >= 0.10 and lengths.max() <= 0.20)
        contact = bool(whole["clashes"])
        piercing = bool(whole["piercings"])
        strict = dict(
            passed=bondpass and not contact and not piercing,
            severe_contact_found=contact,
            ring_piercing_found=piercing,
            backbone_bonds_pass=bondpass,
            min_backbone_bond_nm=float(lengths.min()),
            max_backbone_bond_nm=float(lengths.max()),
        )
        if not len(s["chains"]):
            strict.update(passed=False, reason="No Corner bridge chains")
        else:
            segments = np.diff(xyz[s["chains"]], axis=1)
            lengths = np.linalg.norm(segments, axis=2)
            cosine = -np.sum(segments[:, :-1] * segments[:, 1:], axis=2) / (
                lengths[:, :-1] * lengths[:, 1:]
            )
            angles = np.rad2deg(np.arccos(np.clip(cosine, -1, 1)))
            deviation = float(
                np.max(np.abs(angles - [_CANON_C3O3P, _CANON_O3PO5, _CANON_PO5C5]))
            )
            anglepass = bool(np.isfinite(deviation) and deviation <= 20)
            strict.update(
                passed=strict["passed"] and anglepass,
                bridge_angles_pass=anglepass,
                max_bridge_angle_deviation_deg=deviation,
            )
        return dict(
            templates=templates,
            whole=whole,
            strict=strict,
            passed=strict["passed"] and all(t["passed"] for t in templates),
        )
