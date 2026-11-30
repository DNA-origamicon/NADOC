"""Numerical-only template trials; always return the production solver result.

Trial vectors never update an atom, part, export or simulation reference.
"""
from collections import defaultdict
from time import perf_counter
from unittest.mock import patch
import numpy as np
from scipy.spatial.transform import Rotation


def align_points(source, target):
    """Least-squares proper rigid transform, using row-vector coordinates."""
    a, b = np.asarray(source), np.asarray(target)
    u, _, vt = np.linalg.svd((a-a.mean(0)).T @ (b-b.mean(0)))
    parity = np.eye(3)
    parity[-1, -1] = np.linalg.det(u @ vt)
    rotation = u @ parity @ vt
    return rotation, b.mean(0)-a.mean(0) @ rotation


def atom_keys(model, link):
    src = (link.three_prime_helix_id, link.three_prime_bp, link.three_prime_direction.value)
    return [('insert', a.extra_base_k, a.residue, a.name) if a.crossover_id else
            ('source' if (a.helix_id, a.bp_index, a.direction) == src else 'destination',
             0, a.residue, a.name) for a in model.atoms]


def seeded_vector(problem, desired):
    """Express template coordinates in the target's existing rigid-body variables."""
    value = problem.x0.copy()
    for i, ids in enumerate(problem.rigid):
        rotation, offset = align_points(problem.original[ids], desired[ids])
        value[6*i:6*i+3] = problem.pivots[i] @ rotation + offset - problem.pivots[i]
        value[6*i+3:6*i+6] = Rotation.from_matrix(rotation.T).as_rotvec()
    value[problem.variable_start:] = desired[problem.free].ravel()
    return value


class NumericalStudy:
    def __init__(self, design, *, along_hinge=False, frozen_templates=None):
        self.frozen_templates = frozen_templates
        self.along_hinge = along_hinge
        self.links = {l.id: l for l in design.forced_ligations}
        self.helices = {h.id: h for h in design.helices}
        self.labels = {h.id: h.label if h.label is not None else i for i, h in enumerate(design.helices)}
        self.rows, self.templates = [], {}
        self.calls = defaultdict(int)
        self.model = None

    def run(self, design):
        from backend.core import corner_seam_closure as closure
        from backend.core.atomistic import build_atomistic_model
        from backend.core.corner_seam_cache import clear_fit_cache
        from backend.core.corner_seam_dependencies import clear_dependencies
        from backend.core.corner_seam_projection import clear_projection_cache
        from backend.core.atomistic_cache import clear_atomistic_cache
        from backend.core import bevel_geometry_cache
        clear_fit_cache(); clear_dependencies(); clear_projection_cache(); clear_atomistic_cache(); bevel_geometry_cache.clear()
        original_close, original_minimize = closure.close_component, closure.minimize

        def close(model, **kwargs):
            self.model = model
            return original_close(model, **kwargs)

        def solve(fun, x0, **kwargs):
            problem = fun.__self__
            start = perf_counter()
            result = original_minimize(fun, x0, **kwargs)
            seconds = perf_counter()-start
            link = self.links[next(a.crossover_id for a in self.model.atoms if a.crossover_id)]
            helix = self.helices[link.three_prime_helix_id]
            r, c = helix.grid_pos
            block, slot = (r if self.along_hinge else c) // 2, (r % 2, c % 2, link.three_prime_direction.value)
            sweep = self.calls[link.id]; self.calls[link.id] += 1
            keys = atom_keys(self.model, link)
            assert len(keys) == len(set(keys))
            xyz, _ = problem.coordinates(result.x)
            fixed = sorted(set(range(len(keys))) - set(problem.movable))
            record = {'block': block+1, 'slot': slot, 'sweep': sweep+1,
                'helix_label': self.labels[helix.id], 'source_bp': link.three_prime_bp,
                'destination_bp': link.five_prime_bp, 'insert_bases': len(link.extra_bases),
                'baseline_iterations': result.nit, 'baseline_seconds': seconds,
                'baseline_objective': float(result.fun)}
            template_key = sweep, slot
            if block == 0:
                self.templates[template_key] = {'keys': keys, 'original': problem.original.copy(),
                    'xyz': xyz.copy(), 'fixed_keys': [keys[i] for i in fixed]}
                record['template_source'] = True
            elif template_key not in self.templates:
                record['skip'] = 'Template not encountered in production traversal'
            else:
                template = (self.frozen_templates[slot] if self.frozen_templates is not None
                            else self.templates[template_key])
                source_index = {key:i for i,key in enumerate(template['keys'])}
                target_index = {key:i for i,key in enumerate(keys)}
                anchor_keys = [keys[i] for i in fixed if keys[i] in template['fixed_keys']]
                a = template['original'][[source_index[k] for k in anchor_keys]]
                b = problem.original[[target_index[k] for k in anchor_keys]]
                rotation, offset = align_points(a, b)
                distances = np.linalg.norm(a @ rotation + offset - b, axis=1)
                record.update(anchor_rmsd_nm=float(np.sqrt(np.mean(distances**2))),
                              anchor_max_nm=float(distances.max()))
                if set(source_index) != set(target_index):
                    record['skip'] = 'Different insert count or residue atom identities'
                else:
                    desired = template['xyz'][[source_index[k] for k in keys]] @ rotation + offset
                    record['native_solution_rmsd_nm'] = float(np.sqrt(np.mean(np.sum((desired-xyz)**2,axis=1))))
                    record['native_solution_max_nm'] = float(np.linalg.norm(desired-xyz,axis=1).max())
                    # A fresh numerical problem avoids changing baseline optimizer traces/caches.
                    trial = closure.ComponentClosure(self.model, environment=problem.environment.data)
                    seed = seeded_vector(trial, desired)
                    seed_xyz, _ = trial.coordinates(seed)
                    record['template_realization_max_nm'] = float(np.linalg.norm(seed_xyz-desired,axis=1).max())
                    record['seed_objective'] = float(trial.objective(seed)[0])
                    seed_lengths = np.linalg.norm(np.diff(seed_xyz[trial.bridges], axis=1), axis=2)
                    record['seed_min_bond_nm'] = float(seed_lengths.min())
                    record['seed_max_bond_nm'] = float(seed_lengths.max())
                    start = perf_counter()
                    fitted = original_minimize(trial.objective, seed, **kwargs)
                    record['warm_seconds'] = perf_counter()-start
                    trial_xyz, _ = trial.coordinates(fitted.x)
                    lengths = np.linalg.norm(np.diff(trial_xyz[trial.bridges],axis=1),axis=2)
                    record.update(warm_iterations=fitted.nit, warm_objective=float(fitted.fun),
                        warm_success=bool(fitted.success), warm_min_bond_nm=float(lengths.min()),
                        warm_max_bond_nm=float(lengths.max()))
            self.rows.append(record)
            return result  # Trial vectors are deliberately discarded.

        with patch.object(closure, 'close_component', close), patch.object(closure, 'minimize', solve):
            model = build_atomistic_model(design)
        return model
