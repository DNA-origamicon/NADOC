"""Measure provisional preview and warm production fitting on a recorded 6HB.

Every candidate retains real authoring history and is reopened/replayed in memory.
No structures are written. Fit/geometry caches are emptied between changed angles;
compiled kernels remain warm. The final, separately labelled run is profiled.
"""
import argparse
import cProfile
import hashlib
import json
from pathlib import Path
import platform
import pstats
import subprocess
from time import perf_counter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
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

    cells = [[0, 1], [1, 1], [1, 2], [1, 3], [0, 3], [0, 2]]
    rows = []
    profile = cProfile.Profile()
    with hb.scratch_session(LatticeType.HONEYCOMB):
        hb.create_bundle(cells, 168, lattice=LatticeType.HONEYCOMB, separate_fresh_extrusions=False)
        hb.add_cluster('Corner warm benchmark', [h.id for h in state.get_or_404().helices], log=True)
        source, _ = state.copy_for_persist()
        before = source.model_dump_json()
        owner = next(c for c in source.cluster_transforms if c.name == 'Corner warm benchmark')
        for condition, angle in [('warmup', 90), ('angle89', 89), ('angle90', 90), ('angle91', 91), ('profile92', 92)]:
            clear_atomistic_cache()
            clear_fit_cache()
            clear_projection_cache()
            bevel_geometry_cache.clear()
            started = perf_counter()
            _, candidate = evaluate_corner_preview(source, dict(cluster_id=owner.id,
                position_bp=84, angle_deg=angle, direction_deg=0))
            preview = perf_counter() - started
            if condition == 'profile92':
                profile.enable()
            started = perf_counter()
            _positions_for_design(candidate)
            fitted = perf_counter() - started
            profile.disable()
            proof = assess_part_history(Design.from_json(candidate.model_dump_json()),
                                        execute=execute, dependencies=dependencies)
            assert proof['status'] == 'verified', proof
            assert source.model_dump_json() == before == state.get_or_404().model_dump_json()
            row = dict(condition=condition, angle_deg=angle, provisional_preview_ms=preview*1000,
                       posed_solve_ms=fitted*1000, process_proof=proof['status'], source_unchanged=True)
            rows.append(row)
            print(json.dumps(row), flush=True)
    stats = pstats.Stats(profile)
    hot = sorted(stats.stats.items(), key=lambda item: item[1][3], reverse=True)[:25]
    result = dict(schema=1, operation='corner.warm_changed_angle', cells=cells, length_bp=168,
                  position_bp=84, direction_deg=0, platform=platform.platform(), python=platform.python_version(),
                  git_head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
                  script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  scope='Warm code, empty fit/geometry caches each angle. Foreground preview and posed molecular solve timed separately. No HTTP, rendering or full validation. Warmup and profile rows excluded from latency samples.',
                  rows=rows, profile=[dict(file=key[0], line=key[1], function=key[2], calls=value[1],
                                          self_seconds=value[2], cumulative_seconds=value[3]) for key, value in hot])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()
