"""Read-only native Join and background-Corner diagnostics with isolated caches.

No authored structures or altered molecular providers. Retain compact numeric
receipts only; sources are hashed before and after the ordinary native checks.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
from time import monotonic


def inspect(path, native_only=False):
    import numpy as np
    from backend.core.models import Design
    from backend.core.atomistic import build_atomistic_model
    from backend.core.corner_scaffold_policy import native_corner_links
    from backend.api.part_corner_join_commands import geometry_report
    from backend.api.part_scaffold_join_geometry import honeycomb_join_groups
    from backend.api.corner_background_worker import CornerBackgroundWorker
    from backend.library.corner_runtime_store import key_for, load
    from scripts.study_corner_angle_library import audit
    from scripts.benchmark_corner_warm_start import clear
    from backend.api.corner_validation_diagnostics import bridge_angles

    raw = path.read_bytes()
    design = Design.model_validate_json(raw)
    unchanged = design.model_dump_json()
    clear()
    started = monotonic()
    model = build_atomistic_model(design)
    native_seconds = monotonic() - started
    verdict = audit(design, model)
    fixed, moving = honeycomb_join_groups(design)
    seam_ids = {link.id for link in native_corner_links(design)}
    checks = geometry_report(design, seam_ids, moving, fixed, model=model)
    labels = {h.id: h.label if h.label is not None else i for i, h in enumerate(design.helices)}
    bonds = []
    for i, j in model.bonds:
        a, b = model.atoms[i], model.atoms[j]
        if not ({a.name, b.name} & {"O3'", 'P', 'OP1', 'OP2', "O5'"}):
            continue
        distance = float(np.linalg.norm(np.array([a.x, a.y, a.z]) - [b.x, b.y, b.z]))
        if not .1 <= distance <= .2:
            bonds.append({'length_nm': distance, 'corner_insert': bool({a.crossover_id, b.crossover_id} & seam_ids),
                'atoms': [{'helix_label': labels.get(atom.helix_id), 'bp': atom.bp_index,
                           'name': atom.name, 'insert_index': atom.extra_base_k} for atom in [a, b]]})
    key = key_for(design)
    worker = CornerBackgroundWorker(design, key) if not native_only else None
    started = monotonic()
    try:
        if worker:
            worker.start()
            while not worker.wait(.1):
                if monotonic() - started > 600:
                    raise TimeoutError('Background diagnosis exceeded 600 seconds')
            worker_result = worker.result()
        else:
            worker_result = {'skipped': 'native-only inspection'}
    finally:
        if worker:
            worker.close()
    cached = load(key) or {}
    assert design.model_dump_json() == unchanged and path.read_bytes() == raw
    return {'source': str(path), 'sha256': hashlib.sha256(raw).hexdigest(),
        'native_build_seconds': native_seconds, 'native_join_checks': checks,
        'native_corner_strict_screen': verdict['strict'],
        'native_bridge_angles': bridge_angles(design, model),
        'native_template_failures': sum(not t['passed'] for t in verdict['templates']),
        'native_whole_clashes': len(verdict['whole']['clashes']),
        'native_whole_piercings': len(verdict['whole']['piercings']),
        'backbone_bonds_outside_corner_envelope': len(bonds),
        'longest_bonds': sorted(bonds, key=lambda b: b['length_nm'], reverse=True)[:8],
        'background_seconds': monotonic() - started, 'worker_result': worker_result,
        'background': {k:v for k,v in cached.items() if k not in {'geometry', 'model'}},
        'source_unchanged': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sources', type=Path, nargs='+')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--native-only', action='store_true')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Choose a fresh output path')
    from scripts.run_deformation_history_e2e import storage_parent
    args.output.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    scratch = None
    try:
        with tempfile.TemporaryDirectory(prefix='nadoc-corner-status-', dir=storage_parent()) as scratch:
            os.environ.update(NADOC_DISPLAY_CACHE_DIR=scratch+'/display', NADOC_WORKSPACE=scratch+'/workspace',
                              NADOC_DISABLE_SESSION_CACHE='1', NADOC_CORNER_WORKER='1')
            for path in args.sources:
                rows.append(inspect(path, args.native_only))
                args.output.write_text(json.dumps({'cases': rows}, indent=2)+'\n')
                print(path.name, rows[-1]['background'], flush=True)
    finally:
        args.output.write_text(json.dumps({'cases': rows, 'scratch_removed': scratch is None or not Path(scratch).exists()}, indent=2)+'\n')


if __name__ == '__main__':
    main()
