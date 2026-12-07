"""Isolated previous-plane initial guesses; never imported by production.

The objective reference x0, equations, iteration limit and tolerances are unchanged.
Only first-pass starting points may be transferred; the second pass remains native.
"""
from collections import Counter
from time import perf_counter

import numpy as np
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation

from backend.core.corner_seam_closure import ComponentClosure


def align(source, target):
    """Proper least-squares row-vector rigid transform, with no scaling."""
    a, b = source.mean(axis=0), target.mean(axis=0)
    u, _, vt = np.linalg.svd((source - a).T @ (target - b))
    correction = np.eye(3)
    correction[-1, -1] = np.linalg.det(u @ vt)
    rotation = u @ correction @ vt
    return rotation, b - a @ rotation


def transfer(problem, donor):
    fixed = np.setdiff1d(np.arange(len(problem.original)), problem.movable)
    rotation, translation = align(donor['original'][fixed], problem.original[fixed])
    desired = donor['solved'] @ rotation + translation
    initial = problem.x0.copy()
    poses = initial[:problem.variable_start].reshape(-1, 6)
    for body, ids in enumerate(problem.rigid):
        r, t = align(problem.original[ids], desired[ids])
        pivot = problem.pivots[body]
        poses[body, :3] = pivot @ r + t - pivot
        poses[body, 3:] = Rotation.from_matrix(r.T).as_rotvec()
    initial[problem.variable_start:] = desired[problem.free].ravel()
    return initial


class DiagnosticSolver:
    def __init__(self, labels, donors=None):
        self.labels = labels
        self.donors = donors or {}
        self.saved = {}
        self.rows = []
        self.visits = Counter()

    def __call__(self, model, *, max_iterations=400, environment=None):
        problem = ComponentClosure(model, environment=environment)
        key = tuple(sorted({(self.labels[a.helix_id], a.direction)
                            for a in model.atoms if not a.crossover_id}))
        signature = (tuple((self.labels[a.helix_id], a.direction, bool(a.crossover_id),
                            a.extra_base_k, a.name, a.residue) for a in model.atoms),
                     tuple(model.bonds))
        self.visits[key] += 1
        donor = self.donors.get(key)
        initial = problem.x0
        reason = 'native-second-pass' if self.visits[key] > 1 else 'no-donor'
        if self.visits[key] == 1 and donor is not None:
            reason = 'topology-mismatch'
            if donor['signature'] == signature:
                initial = transfer(problem, donor)
                reason = 'transferred'
        started = perf_counter()
        result = minimize(problem.objective, initial, jac=True, method='L-BFGS-B',
                          options={'maxiter': max_iterations, 'ftol': 1e-12, 'gtol': 1e-7})
        elapsed = (perf_counter() - started) * 1000
        xyz, _ = problem.coordinates(result.x)
        fixed = np.setdiff1d(np.arange(len(xyz)), problem.movable)
        np.testing.assert_array_equal(xyz[fixed], problem.original[fixed])
        self.saved[key] = dict(signature=signature, original=problem.original.copy(), solved=xyz.copy())
        self.rows.append(dict(junction=key, pass_number=self.visits[key], seed=reason,
            converged=bool(result.success), message=str(result.message), iterations=result.nit,
            evaluations=result.nfev, objective=float(result.fun), optimizer_ms=elapsed,
            fixed_atoms_exact=True, starting_vector=initial.tolist(), solution_vector=result.x.tolist()))
        for atom, position in zip(model.atoms, xyz):
            atom.x, atom.y, atom.z = map(float, position)
        return dict(converged=bool(result.success), iterations=result.nit, objective=float(result.fun))
