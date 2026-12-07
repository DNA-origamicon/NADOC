"""Paired warm solves with the original split callback and fused native calls.

Only dispatch changes: no altered seeds, topology, arithmetic or tolerances.
Candidates use native recording and independent replay; no designs are written.
"""
import argparse
import gc
import hashlib
import json
from pathlib import Path
import platform
import subprocess
from time import perf_counter
from unittest.mock import patch

import numpy as np
import orjson


def split_objective(self, x):
    """Original production callback, retained as the measured reference."""
    from backend.core import corner_closure_math as compiled
    xyz, rotations = self.coordinates(x)
    cost, gradient = compiled.local_gradient(xyz, self.bridges, self.pairs, 2.)
    if self.environment is not None:
        if self.query_bounds is None:
            self.query_bounds = np.array([[np.inf] * 3, [-np.inf] * 3])
        compiled.extend_query_bounds(xyz, self.movable, self.query_bounds)
        cost += self.environment.accumulate(xyz, self.movable, gradient)
    penalty, gradient = compiled.pose_gradient(
        x, self.x0, self.variable_start, self.compiled_rigid, self.compiled_offsets,
        rotations, self.compiled_branches, self.compiled_branch_offsets,
        self.branch_array, self.free, gradient, 2.)
    return cost + penalty, gradient


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cycles', type=int, default=1)
    args = parser.parse_args()
    if args.cycles < 1:
        parser.error('--cycles must be positive')
    from backend.api import headless_build as hb, state
    from backend.api.corner_preview import evaluate_corner_preview
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.models import LatticeType, Design
    from backend.core.design_geometry import _positions_for_design
    from backend.core.part_history_contract import assess_part_history
    from backend.core.atomistic_cache import clear_atomistic_cache
    from backend.core.corner_seam_cache import clear_fit_cache
    from backend.core.corner_seam_projection import clear_projection_cache
    from backend.core import bevel_geometry_cache
    from backend.core.corner_seam_closure import ComponentClosure

    fused = ComponentClosure.objective
    rows = []
    with hb.scratch_session(LatticeType.HONEYCOMB):
        hb.create_bundle([[0, 1], [1, 1], [1, 2], [1, 3], [0, 3], [0, 2]],
                         168, lattice=LatticeType.HONEYCOMB, separate_fresh_extrusions=False)
        hb.add_cluster('Corner fusion benchmark', [h.id for h in state.get_or_404().helices], log=True)
        source, _ = state.copy_for_persist()
        before = source.model_dump_json()
        owner = next(c for c in source.cluster_transforms if c.name == 'Corner fusion benchmark')
        for run, station in enumerate([84] + [84, 85, 86, 87, 86, 85] * args.cycles):
            _, candidate = evaluate_corner_preview(source, dict(cluster_id=owner.id,
                position_bp=station, angle_deg=90, direction_deg=0))
            proof = assess_part_history(Design.from_json(candidate.model_dump_json()),
                                        execute=execute, dependencies=dependencies)
            assert proof['status'] == 'verified', proof
            pair = []
            variants = [('split', split_objective), ('fused', fused)]
            # Reverse each station's order on alternate cycles too.
            reverse = (run + max(0, (run - 1) // 6)) % 2
            for name, callback in variants[::-1 if reverse else 1]:
                clear_atomistic_cache()
                clear_fit_cache()
                clear_projection_cache()
                bevel_geometry_cache.clear()
                gc.collect()  # Do not charge prior replay/candidate garbage to the first variant.
                with patch.object(ComponentClosure, 'objective', callback):
                    started = perf_counter()
                    geometry = _positions_for_design(candidate)
                    elapsed = 1000 * (perf_counter() - started)
                digest = hashlib.sha256(orjson.dumps(geometry, option=orjson.OPT_SERIALIZE_NUMPY)).hexdigest()
                pair.append(dict(variant=name, ms=elapsed, display_sha256=digest))
            assert pair[0]['display_sha256'] == pair[1]['display_sha256'], pair
            assert source.model_dump_json() == before == state.get_or_404().model_dump_json()
            row = dict(run=run, warmup=run == 0, station_bp=station, pair=pair,
                       exact_display=True, process_proof=proof['status'], source_unchanged=True)
            rows.append(row)
            print(json.dumps(row), flush=True)
    paths = [Path(__file__), *map(Path, ['backend/core/corner_closure_math.py',
        'backend/core/corner_seam_closure.py', 'backend/core/corner_local_environment.py'])]
    result = dict(schema=1, operation='corner.warm_fusion', rows=rows,
        scope='Warm paired posed display; empty result caches; order reversed per pair and per cycle; garbage collected before timing with GC enabled during solve; warmup excluded. No HTTP/rendering. Station shifts are fresh canonical solves, not warm-starts.',
        platform=platform.platform(), python=platform.python_version(),
        git_head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
        code_sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
