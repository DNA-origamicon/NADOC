"""Session-authorized HC Autoscaffold geometry comparisons, outside production.

Evidence is diagnostic only: no NADOC documents, normal providers, exports or
simulation inputs are changed. Each worker independently regenerates its states.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import sys
import tarfile
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import benchmark_join_honeycomb as base
from scripts import benchmark_join_honeycomb_routing as routing

LABEL = 'A/B diagnostic — not an authored design or approved production geometry.'
GRANT = 'A/B testing authorized for this HC Autoscaffold plan'


def fingerprint():
    files = routing.code_state()['files']
    data = [str(p.relative_to(ROOT)) for parent in
            (ROOT / 'backend/core/data', ROOT / 'backend/library/corner_tables/join-honeycomb-v1')
            for p in parent.rglob('*') if p.is_file() and p.suffix in ('.json', '.gz', '.npz', '.csv')]
    for name in ('experiments/hc_scaffold_candidates.py', 'scripts/study_hc_scaffold_geometry.py',
                 'scripts/benchmark_join_honeycomb_routing.py', 'uv.lock', 'pyproject.toml', *data):
        files[name] = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
    return dict(sha256=hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest(), files=files)


def prepare(folder, cases):
    folder.mkdir(parents=True, exist_ok=True)
    recipe = dict(label=LABEL, authorization=GRANT,
        authorization_question_id='request_user_input_async/call_a1af9c2cacba45caacffb63aacac9498/0',
        scope='38 HC Join cases; focus eight post-Autoscaffold piercing failures; stable local atom/environment ordering and original solved corner reuse',
        production_promotion_authorized=False, versions=fingerprint(), units='nm',
        changes='Derived corner atoms only. After-F6 topology, sequences, directed connections and history remain identical.',
        candidates={
            'stable': 'Current native fit, local atom identity/bond sorting and lexicographic environment coordinate ordering; no coordinate rounding.',
            'reuse': 'Transfer original solved Corner movable atoms where every rigid endpoint atom agrees within 1e-9 nm; screen whole routed model afterward.'},
        ordered_recipe=['Re-execute pinned native Extrude/Rename/Join input commands; verify authoring hash.',
            'Independently replay baseline recorded Seamed Autoscaffold commands, preserving their actual histories.',
            'Clear fit caches; rebuild pre-F6 donor and current post-F6 atoms using the native provider.',
            'Build stable-order candidate in a scoped, worker-only context; restore the original function.',
            'Copy eligible original solved Corner atoms onto a separate current atom model.',
            'Measure entire models with unchanged clash and piercing detectors and all covalent bonds.',
            'Independently rebuild all inputs and providers from the same pinned recipe; compare coordinates at 1e-9 nm.',
            'Retain exact source histories, atom identities/bond graph, compressed coordinate evidence and per-site deltas; remove owned scratch.'],
        cases=[], provenance_gaps=[])
    for case in cases:
        if 'compare_stable' not in case:
            baseline = json.loads((ROOT / '.development-artifacts/join-honeycomb-routing-baseline' /
                                   case['id'] / 'result.json').read_text())
            case['compare_stable'] = (baseline['modes']['seamed']['geometry']['ring_piercings'] > 0 or
                                     case['id'] in ('grid-a90-bp48-d0.5', 'hex-face60-roll0'))
        dest = folder / 'inputs' / case['id']
        dest.mkdir(parents=True, exist_ok=True)
        source = Path(case['process_input'])
        assert hashlib.sha256(source.read_bytes()).hexdigest() == case['process_sha256']
        routed = Path(case.get('routing_input',
            ROOT / '.development-artifacts/join-honeycomb-routing-baseline' / case['id'] / 'process.json.gz'))
        if 'routing_sha256' in case:
            assert hashlib.sha256(routed.read_bytes()).hexdigest() == case['routing_sha256']
        for original, name in ((source, 'join.json.gz'), (routed, 'routing.json.gz')):
            shutil.copy2(original, dest / name)
        case['process_input'] = str(dest / 'join.json.gz')
        case['routing_input'] = str(dest / 'routing.json.gz')
        case['routing_sha256'] = hashlib.sha256(routed.read_bytes()).hexdigest()
        recipe['cases'].append(case)
    base.dump(folder / 'comparison.json', recipe)
    # Dirty implementation bytes are retained, not merely the Git revision.
    with tarfile.open(folder / 'implementation.tar.gz', 'w:gz') as archive:
        for name in sorted(recipe['versions']['files']):
            archive.add(ROOT / name, arcname=name)
    manifest = ROOT / 'backend/library/corner_tables/join-honeycomb-v1/manifest.json'
    data = dict(manifest=json.loads(manifest.read_text()),
        files={name: sha for name, sha in recipe['versions']['files'].items() if name.endswith(('.json', '.gz', '.npz', '.csv'))},
        packages={name: importlib.metadata.version(name) for name in
                  ('numpy', 'scipy', 'numba', 'pydantic', 'fastapi', 'orjson', 'threadpoolctl')})
    for shard in data['manifest']['shards'].values():
        assert hashlib.sha256((manifest.parent / shard['file']).read_bytes()).hexdigest() == shard['sha256']
    base.dump(folder / 'data-dependencies.json', data)
    recipe['data_dependencies'] = dict(manifest='data-dependencies.json', archive='implementation.tar.gz',
        all_shards_match_pre_run_manifest=True,
        archive_sha256=hashlib.sha256((folder / 'implementation.tar.gz').read_bytes()).hexdigest())
    base.dump(folder / 'comparison.json', recipe)
    return cases


def replay_routed(case):
    from backend.api.part_proof_commands import execute
    from backend.core.models import Design
    from backend.core.part_history_proof import command_rows, root_design
    path = Path(case['routing_input'])
    assert hashlib.sha256(path.read_bytes()).hexdigest() == case['routing_sha256']
    saved = Design.model_validate(json.loads(gzip.decompress(path.read_bytes()))['seamed'])
    design = root_design(saved.recipe_root)
    for index, entry in enumerate(saved.feature_log):
        for _, kind, params in command_rows(saved.copy_with(feature_log=[entry]), 4000):
            design = execute(kind, design, params)
        design = design.copy_with(feature_log=saved.feature_log[:index+1])
    return design


def worker(case, folder):
    import numpy as np
    from backend.api import headless_build as hb
    from backend.api.doc_context import _skip_geometry
    from backend.core.atomistic import build_atomistic_model
    from backend.core.corner_seam_cache import clear_fit_cache
    from experiments.hc_scaffold_candidates import identity, points, stable_order, reuse_solved, measure, corner_membership

    start = time.perf_counter()
    result = dict(label=LABEL, case=case, status='running', variants={}, errors=[])
    def stage(value):
        base.dump(folder / 'checkpoint.json', dict(stage=value, seconds=time.perf_counter()-start))
    def generate():
        before, after = routing.replay_join(case), replay_routed(case)
        snapshot = (before.model_dump_json(), after.model_dump_json())
        clear_fit_cache()
        t = time.perf_counter(); donor = build_atomistic_model(before); donor_seconds = time.perf_counter()-t
        clear_fit_cache()
        t = time.perf_counter(); current = build_atomistic_model(after); current_seconds = time.perf_counter()-t
        models = dict(donor=donor, current=current)
        elapsed = dict(donor=donor_seconds, current=current_seconds)
        if case.get('compare_stable', True):
            clear_fit_cache()
            t = time.perf_counter()
            with stable_order():
                models['stable'] = build_atomistic_model(after)
            elapsed['stable'] = time.perf_counter()-t
        t = time.perf_counter(); reused, checks = reuse_solved(before, donor, after, current); reuse_seconds = time.perf_counter()-t
        assert snapshot == (before.model_dump_json(), after.model_dump_json())
        models['reuse'] = reused
        elapsed['reuse'] = reuse_seconds
        return before, after, models, checks, elapsed
    token = _skip_geometry.set(True)
    try:
        with hb.scratch_session('HONEYCOMB'):
            stage('native-replay-and-candidates')
            before, after, models, checks, elapsed = generate()
            result['reuse_checks'] = checks
            current = models['current']
            allowed = set().union(*(movable for _, _, movable in corner_membership(after, current)))
            outside = sorted(set(range(len(current.atoms))) - allowed)
            for name, model in models.items():
                stage('measure-' + name)
                if name != 'donor':
                    assert [identity(a) for a in model.atoms] == [identity(a) for a in current.atoms]
                    assert model.bonds == current.bonds
                result['variants'][name] = dict(seconds=elapsed[name], geometry=measure(
                    before if name == 'donor' else after, model, None if name == 'donor' else current))
                if name != 'donor':
                    outside_delta = float(np.linalg.norm(points(model)[outside]-points(current)[outside], axis=1).max(initial=0))
                    result['variants'][name]['outside_selection_max_delta_nm'] = outside_delta
                    assert outside_delta == 0.
            np.savez_compressed(folder / 'coordinates.npz', **{name: points(model) for name, model in models.items()})
            labels = {h.id: str(h.label if h.label is not None else i) for i, h in enumerate(after.helices)}
            evidence = dict(label=LABEL, atoms=[dict(key=identity(a), helix=labels.get(a.helix_id), bp=a.bp_index,
                name=a.name, link=a.crossover_id, k=a.extra_base_k) for a in current.atoms], bonds=current.bonds)
            with gzip.open(folder / 'identities.json.gz', 'wt') as stream:
                json.dump(evidence, stream)
            base.dump(folder / 'result.json', result)
            stage('independent-regeneration')
            again_before, again_after, again, again_checks, _ = generate()
            from backend.core.part_history_proof import digest, AUTHORING_FIELDS
            assert digest(before.model_dump(mode='json', include=AUTHORING_FIELDS)) == digest(again_before.model_dump(mode='json', include=AUTHORING_FIELDS))
            assert digest(after.model_dump(mode='json', include=AUTHORING_FIELDS)) == digest(again_after.model_dump(mode='json', include=AUTHORING_FIELDS))
            result['regeneration'] = {}
            with np.load(folder / 'coordinates.npz') as saved:
                for name, model in again.items():
                    delta = float(np.linalg.norm(points(model)-saved[name], axis=1).max(initial=0))
                    result['regeneration'][name] = dict(max_delta_nm=delta, verified=delta <= 1e-9)
            assert all(r['verified'] for r in result['regeneration'].values())
            assert checks == again_checks
            result['status'] = 'verified'
    except Exception as exc:
        result.update(status='exception', errors=[str(exc)])
        traceback.print_exc()
    finally:
        _skip_geometry.reset(token)
        result['timings'] = dict(total_seconds=time.perf_counter()-start)
        base.dump(folder / 'result.json', result)
        stage('complete')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('.development-artifacts/join-honeycomb-routing-ab'))
    parser.add_argument('--only', nargs='+')
    parser.add_argument('--replay-inputs', type=Path, help='Use the frozen inputs from an existing comparison, independent of the original benchmark folders')
    parser.add_argument('--timeout', type=float, default=300)
    parser.add_argument('--worker', type=Path)
    args = parser.parse_args()
    if args.worker:
        worker(json.loads((args.worker / 'case.json').read_text()), args.worker)
        return
    if args.replay_inputs:
        origin = args.replay_inputs.resolve()
        cases = json.loads((origin / 'comparison.json').read_text())['cases']
        for case in cases:
            case['process_input'] = str(origin / 'inputs' / case['id'] / 'join.json.gz')
            case['routing_input'] = str(origin / 'inputs' / case['id'] / 'routing.json.gz')
    else:
        cases = routing.panel()
    if args.only:
        cases = [c for c in cases if c['id'] in args.only]
        assert len(cases) == len(set(args.only))
    cases = prepare(args.output.resolve(), cases)
    base.run(args, cases=cases, worker_script=Path(__file__).resolve(), fingerprint=fingerprint)


if __name__ == '__main__':
    main()
