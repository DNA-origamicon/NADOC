"""Isolated numerical Corner fitting candidates; no atom/Design writes.

Production does not import this module. These functions return numerical vectors
for experiments; they are not authoring, export or simulation operations.
"""
import numpy as np
from scipy.optimize import minimize

from backend.core.corner_seam_bridge_math import bridge_cost_grad


def bridge_seed(c3, c5, transverse):
    """Deterministic non-planar bridge in the terminal residue's local frame."""
    c3, c5, transverse = (np.asarray(v, dtype=float) for v in (c3, c5, transverse))
    delta = c5 - c3
    length = np.linalg.norm(delta)
    if length < 1e-10:
        raise ValueError('Coincident bridge anchors need a separate placement review.')
    axis = delta / length
    normal = transverse - axis * np.dot(transverse, axis)
    if np.linalg.norm(normal) < 1e-10:
        raise ValueError('Degenerate terminal frame needs a separate placement review.')
    normal /= np.linalg.norm(normal)
    fractions = np.array([.25, .5, .75])[:, None]
    binormal = np.cross(axis, normal)
    return (c3 + fractions * delta + np.array([.06, .08, .04])[:, None] * normal
            + np.array([0., .04, -.04])[:, None] * binormal).ravel()


def fit_bridge(c3, c5, transverse):
    """Analytic-gradient proposal with a fixed local-frame seed and budget."""
    seed = bridge_seed(c3, c5, transverse)

    def objective(x):
        value, _, o3, p, o5, _ = bridge_cost_grad(c3, x[:3], x[3:6], x[6:], c5)
        return value, np.concatenate((o3, p, o5))

    return minimize(objective, seed, jac=True, method='L-BFGS-B',
                    options={'maxiter': 80, 'ftol': 1e-10, 'gtol': 1e-6})


def component_screen(problem, x):
    """Local numeric screen only; full-model chirality/piercing checks are separate.

    Reuses NADOC's 0.20 nm covalent envelope and 0.08 nm severe-clash screen.
    The angle allowance is a proposed 20-degree review threshold, not a physical
    qualification. It is explicit in the review command's versioned profile.
    """
    from backend.core.atomistic_helpers import _CANON_C3O3P, _CANON_O3PO5, _CANON_PO5C5
    xyz, _ = problem.coordinates(x)
    chain = xyz[problem.bridges]
    segments = np.diff(chain, axis=1)
    lengths = np.linalg.norm(segments, axis=2)
    if not np.isfinite(xyz).all() or lengths.min() < .10 or lengths.max() > .20:
        return False
    cosines = -np.sum(segments[:, :-1] * segments[:, 1:], axis=2) / (lengths[:, :-1] * lengths[:, 1:])
    angles = np.rad2deg(np.arccos(np.clip(cosines, -1, 1)))
    if np.max(np.abs(angles - [_CANON_C3O3P, _CANON_O3PO5, _CANON_PO5C5])) > 20:
        return False
    a, b = problem.pairs.T
    if len(a) and np.linalg.norm(xyz[a] - xyz[b], axis=1).min() < .08:
        return False
    if problem.environment is not None and problem.environment.n:
        neighbours = problem.environment._neighbours(xyz[problem.movable], .08)
        if any(len(row) for row in neighbours):
            return False
    return True


def fit_component(problem):
    """Stop on the explicit local screen; fall back to the full solve if needed.

    This returns only a numerical vector. It does not modify a model and must
    never be treated as permission to publish a structure or start NAMD.
    """
    iterations = 0
    accepted = False

    def callback(intermediate_result):
        nonlocal iterations, accepted
        iterations += 1
        if iterations % 8 == 0 and component_screen(problem, intermediate_result.x):
            accepted = True
            raise StopIteration

    result = minimize(problem.objective, problem.x0, jac=True, method='L-BFGS-B',
                      callback=callback, options={'maxiter': 400, 'ftol': 1e-12, 'gtol': 1e-7})
    return result, {'local_screen_passed': accepted or component_screen(problem, result.x),
                    'stopped_on_screen': accepted, 'iterations': result.nit,
                    'not_simulation_qualified': True}


def whole_model_screen(source, model):
    """Independent final veto, not a physical readiness certificate.

    A failed trial must use the canonical production reconstruction. Do not infer
    a clear result from truncated defect counts: these are existence checks.
    """
    from backend.core.atomistic_validation import _find_clashes, CLASH_NM
    from backend.core.ring_piercing import piercing_report
    xyz = np.array([[a.x, a.y, a.z] for a in model.atoms])
    finite = np.isfinite(xyz).all(axis=1)
    if not finite.all():
        return {'passed': False, 'reason': 'nonfinite-atoms'}
    flexible = {"O3'", 'P', 'OP1', 'OP2', "O5'"}
    bonds = np.array([(i, j) for i, j in model.bonds
                      if {model.atoms[i].name, model.atoms[j].name} & flexible])
    lengths = np.linalg.norm(xyz[bonds[:, 0]] - xyz[bonds[:, 1]], axis=1)
    contact = bool(_find_clashes(xyz, finite, model.bonds, CLASH_NM, 1))
    piercing = bool(piercing_report(source, model=model, max_report=1)['n_pierced'])
    bonds_pass = bool(lengths.min() >= .10 and lengths.max() <= .20)
    return {'passed': bonds_pass and not contact and not piercing,
            'severe_contact_found': contact, 'ring_piercing_found': piercing,
            'backbone_bonds_pass': bonds_pass,
            'min_backbone_bond_nm': float(lengths.min()),
            'max_backbone_bond_nm': float(lengths.max())}
