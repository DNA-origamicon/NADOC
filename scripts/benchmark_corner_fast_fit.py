"""Read existing Corner inputs; compare numerical solves without changing models.

Every callback returns the original provider's result. Candidate vectors are
measured and discarded, never used to construct a molecular model or exported.
"""
import argparse
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import numpy as np
from scipy.spatial import cKDTree


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    from backend.core import corner_seam_bridge_math as bridges
    from backend.core import corner_seam_closure as closure
    from backend.core.design_geometry import _positions_for_design
    from backend.core.models import Design
    from experiments.corner_fast_fit import fit_bridge
    raw = args.path.read_bytes()
    design = Design.from_json(raw.decode())
    before = design.model_dump_json()
    seed_rows, closure_rows = [], []
    original_bridge, original_minimize = bridges.minimize_bridge, closure.minimize

    def bridge(atoms, src, dst):
        def xyz(i):
            a = atoms[i]
            return np.array([a.x, a.y, a.z])
        a, b = xyz(src["C3'"]), xyz(dst["C5'"])
        normal = xyz(src["C4'"]) - a
        started = perf_counter()
        original_bridge(atoms, src, dst)
        baseline_seconds = perf_counter() - started
        native = np.concatenate([xyz(src["O3'"]), xyz(dst['P']), xyz(dst["O5'"])])
        started = perf_counter()
        try:
            result = fit_bridge(a, b, normal)
        except ValueError:
            seed_rows.append({'refused': True, 'baseline_seconds': baseline_seconds})
            return
        elapsed = perf_counter() - started
        native_cost = bridges.bridge_cost(a, native[:3], native[3:6], native[6:], b)
        seed_rows.append({'baseline_seconds': baseline_seconds, 'candidate_seconds': elapsed,
            'iterations': result.nit, 'evaluations': result.nfev,
            'baseline_objective': native_cost, 'candidate_objective': float(result.fun),
            'max_coordinate_delta_nm': float(np.max(np.linalg.norm((result.x-native).reshape(-1, 3), axis=1)))})

    def solve(fun, x0, *args, **kwargs):
        started = perf_counter()
        baseline = original_minimize(fun, x0, *args, **kwargs)
        baseline_seconds = perf_counter()-started
        problem = fun.__self__
        # Screening only: thresholds are NOT a simulation readiness certificate.
        # No trial coordinates are applied to the baseline model.
        result = original_minimize(fun, x0, *args, **{**kwargs,
            'options': {**kwargs['options'], 'maxiter': 60, 'ftol': 1e-8, 'gtol': 1e-5}})
        trial_seconds = perf_counter()-started-baseline_seconds
        xyz, _ = problem.coordinates(result.x)
        ref, _ = problem.coordinates(baseline.x)
        chains = xyz[problem.bridges]
        lengths = np.linalg.norm(np.diff(chains, axis=1), axis=2)
        a, b = problem.pairs.T
        internal_min = float(np.min(np.linalg.norm(xyz[a]-xyz[b], axis=1)))
        external_min = (float(cKDTree(problem.environment.data).query(xyz[problem.movable])[0].min())
                        if problem.environment is not None and problem.environment.n else None)
        closure_rows.append({'baseline_seconds': baseline_seconds, 'candidate_seconds': trial_seconds,
            'baseline_iterations': baseline.nit, 'candidate_iterations': result.nit,
            'baseline_objective': float(baseline.fun), 'candidate_objective': float(result.fun),
            'max_atom_delta_nm': float(np.linalg.norm(xyz-ref, axis=1).max()),
            'baseline_max_bond_nm': float(np.linalg.norm(np.diff(ref[problem.bridges], axis=1), axis=2).max()),
            'candidate_min_bond_nm': float(lengths.min()), 'candidate_max_bond_nm': float(lengths.max()),
            'candidate_min_internal_contact_nm': internal_min, 'candidate_min_external_contact_nm': external_min})
        return baseline

    started = perf_counter()
    with patch.object(bridges, 'minimize_bridge', bridge), patch.object(closure, 'minimize', solve):
        for label, view in [('posed', design), ('straight', design.model_copy(update={'deformations': [], 'cluster_transforms': []}))]:
            _positions_for_design(view)
            print(json.dumps({'completed_view': label, 'elapsed_seconds': perf_counter()-started}), flush=True)
    assert design.model_dump_json() == before and args.path.read_bytes() == raw
    print(json.dumps({'source': str(args.path), 'candidate_vectors_never_applied': True,
        'seed_trials': seed_rows, 'closure_trials': closure_rows}, indent=2), flush=True)


if __name__ == '__main__':
    main()
