"""Compare numerical proposals during truthful native attachment execution.

No candidate molecule is materialized or saved. Output contains timings and
constraint residuals only. Production proposals are returned unchanged.
Run with scripts/validation_guard.sh and single-thread native libraries.
"""
import json
import time
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scipy.spatial.transform import Rotation

from backend.core import nanoparticle_distal_placement as placement
from backend.core.design_geometry import fitting_geometry
from experiments.nanoparticle_capsule_placement import Capsule, proposals
from experiments.nanoparticle_distal_review import append_fit
from experiments.nanoparticle_multi_distal_review import source


def run():
    rows = []
    original_problem = placement._problem
    original_solver = placement.distal_poses
    context = {}

    def problem(design, particle_id, pending):
        result = original_problem(design, particle_id, pending)
        initial, anchors, constraints, _ = result
        if len(anchors) != 1:
            context.clear()
            return result
        tick = time.perf_counter()
        owned = {r.strand_id for c in design.nanoparticle_conjugations
                 if c.nanoparticle_id == particle_id for r in c.surface_strands}
        targets = {a.overhang_id for a in anchors} | {p['overhang_id'] for p in pending}
        ignored = owned | {p['strand_id'] for p in pending}
        groups = defaultdict(list)
        for n in fitting_geometry(design):
            if n.get('strand_id') in ignored or n.get('overhang_id') in targets:
                continue
            # Separate overhangs from host axes; separate scaffold/staple paths.
            key = (n.get('strand_id'), n.get('helix_id'), n.get('overhang_id'))
            groups[key].extend(n[k] for k in ('backbone_position', 'base_position'))
        capsules = [Capsule.enclosing(points) for points in groups.values()]
        for center, radius in zip(constraints.other_centers, constraints.other_radii):
            capsules.append(Capsule(center, center, radius))
        # Proteins have no cylindrical topology here; retain their point spheres.
        capsules.extend(Capsule(p, p, 0.2) for p in constraints.protein_tree.data)
        prep = time.perf_counter() - tick
        tick = time.perf_counter()
        candidates = proposals(initial, anchors[0], constraints.molecular.rows[0][1],
                               capsules, constraints.radius)
        analytic = time.perf_counter() - tick
        tick = time.perf_counter()
        checks = []
        for c in candidates:
            pose = c['pose']
            minimum = float(np.min(constraints(pose)))
            a = anchors[0]
            error = abs(np.linalg.norm(pose[:3, :3] @ a.local_joint + pose[:3, 3] - a.root) - a.link_radius)
            checks.append({'capsule_gap_nm': c['capsule_gap_nm'],
                           'native_min_gap': minimum, 'link_error_nm': float(error),
                           'native_bundle_gap_nm': constraints.bundle_gap(pose)})
        context.update(preparation_ms=1000*prep, analytic_ms=1000*analytic,
                       validation_ms=1000*(time.perf_counter()-tick),
                       capsule_count=len(capsules), candidates=checks)
        # Numerical orientation sensitivity, not a helical-phase geometry sweep.
        # Only the preferred NP orientation changes; molecular inputs stay exact.
        sensitivity = []
        for angle in np.linspace(0, 2*np.pi, 24, endpoint=False):
            preferred = initial.copy()
            axis = anchors[0].local_joint / np.linalg.norm(anchors[0].local_joint)
            preferred[:3, :3] = initial[:3, :3] @ Rotation.from_rotvec(axis * angle).as_matrix()
            tick = time.perf_counter()
            alternatives = proposals(preferred, anchors[0], constraints.molecular.rows[0][1], capsules, constraints.radius)
            valid = [p for p in alternatives if np.min(constraints(p['pose'])) >= -1e-6]
            sensitivity.append({'preferred_roll_degrees': float(np.degrees(angle)),
                                'valid_count': len(valid),
                                'proposal_and_check_ms': 1000*(time.perf_counter()-tick),
                                'best_gap_nm': max((constraints.bundle_gap(p['pose']) for p in valid), default=None)})
        context['orientation_sensitivity'] = sensitivity
        return result

    def solver(*args, **kwargs):
        tick = time.perf_counter()
        result = original_solver(*args, **kwargs)
        elapsed = time.perf_counter() - tick
        if context:
            rows.append(dict(context, iterative_solver_ms=elapsed*1000,
                             iterative_best_gap_nm=result[0]['bundle_clearance_nm'] if result else None))
            context.clear()
        return result

    base, selections = source(2)
    original = base.model_dump_json()
    with patch.object(placement, '_problem', problem), patch.object(placement, 'distal_poses', solver), \
         patch('backend.core.nanoparticle_capsule_placement.proposals', return_value=[]):
        for target, strand in selections:
            # Independent single-attachment cases; native execution and history.
            append_fit(base, 'nanoparticle-attach-overhang',
                       {'nanoparticle_id': 'gold', 'overhang_id': target, 'strand_id': strand})
    assert base.model_dump_json() == original
    report = {'scope': 'Two independent single attachments, native source(2); numerical proposals only',
              'production_changed': False, 'rows': rows}
    destination = Path('.development-artifacts/np-attachment-audit/capsule-experiment.json')
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2) + '\n')
    for row in rows:
        valid = [c for c in row['candidates'] if c['native_min_gap'] >= -1e-6 and c['link_error_nm'] <= 1e-6]
        print(json.dumps({k: v for k, v in row.items() if k not in ('candidates', 'orientation_sensitivity')} | {
            'candidate_count': len(row['candidates']), 'valid_count': len(valid),
            'orientation_cases_with_valid_proposal': sum(r['valid_count'] > 0 for r in row['orientation_sensitivity']),
            'best_valid_gap_nm': max((c['native_bundle_gap_nm'] for c in valid), default=None)}), flush=True)


if __name__ == '__main__':
    run()
