"""Bounded, serial HC End to side screen through native recorded commands.

Run under scripts/validation_guard.sh. Fresh worker and owned scratch per case;
no authored parts or changed molecular fitting. Retains native construction logs,
request/report evidence, timings and saved-model independent replay results.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import tempfile
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def panel():
    cases = []

    def add(name, **kw):
        cases.append(dict(id=name, domain='angle-position', shape='rect', angle=90,
                          bp=48, depth=.5, face=0, roll=180, world_rotation=0,
                          initial_stem_rotation=0, scaffold=False))
        cases[-1].update(kw)

    for angle in (90, 60, 120):
        for bp in (48, 32, 64, 16, 80):
            for depth in (.5, 2):
                add(f'grid-a{angle}-bp{bp}-d{depth:g}', angle=angle, bp=bp, depth=depth,
                    scaffold=(angle == 90 and bp == 48) or (angle, bp, depth) in ((60, 32, .5), (120, 64, 2)))
    for angle in (75, 105):
        for depth in (1, 1.5):
            add(f'intermediate-a{angle}-d{depth:g}', angle=angle, depth=depth, domain='intermediate')
    for roll in (150, 210, 270, 0):
        add(f'orientation-roll{roll}', roll=roll, domain='orientation')
    add('orientation-face30-roll30', face=1, roll=30, domain='orientation')
    add('orientation-opposite-face', face=6, roll=0, domain='orientation', scaffold=True)
    add('hex-face30-roll30', shape='hex', face=1, roll=30, domain='hex-control')
    add('hex-face60-roll0', shape='hex', face=2, roll=0, domain='hex-control')
    add('world-rotation30', world_rotation=30, domain='pose-control')
    add('initial-stem-rotation30', initial_stem_rotation=30, domain='pose-control')
    for bp in (0, 95):
        add(f'terminal-bp{bp}', bp=bp, domain='terminal-control')
    assert len(cases) == 46 and len({c['id'] for c in cases}) == 46
    return cases


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, default=str) + '\n')


def code_state():
    paths = sorted((ROOT/'backend').rglob('*.py'))
    paths += [ROOT/'tests/test_join_honeycomb.py', Path(__file__).resolve(),
              ROOT/'backend/library/corner_tables/join-honeycomb-v1/manifest.json']
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    return dict(sha256=hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(), files=hashes)


def history(design):
    return dict(recipe_root=design.recipe_root.model_dump(mode='json'),
                feature_log=[f.model_dump(mode='json') for f in design.feature_log],
                feature_log_cursor=design.feature_log_cursor)


def worker(case, folder):
    from backend.api import headless_build as hb, state
    from backend.api.headless_join import EndToSide
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.models import Design, LatticeType
    from backend.core.part_history_contract import assess_part_history
    from tests.test_join_honeycomb import native_source

    result = dict(case=case, status='running', timings={}, geometry=None, errors=[])
    process = {}
    stage = 'source'
    wall = time.perf_counter()

    def checkpoint(name):
        nonlocal stage
        stage = name
        dump(folder/'checkpoint.json', dict(stage=stage, elapsed_seconds=time.perf_counter()-wall))

    def proof(design):
        reopened = Design.model_validate_json(design.model_dump_json())
        audit = assess_part_history(reopened, execute=execute, dependencies=dependencies)
        if audit['status'] != 'verified':
            raise RuntimeError('AGENT_PROCESS_REQUIRED: ' + json.dumps(audit))
        return reopened, audit

    try:
        with hb.scratch_session(LatticeType.HONEYCOMB):
            source, host, stem = native_source(case['shape'], case['world_rotation'],
                                               **case.get('source_dimensions', {}))
            if case['initial_stem_rotation']:
                from scipy.spatial.transform import Rotation
                source = hb.transform_cluster(stem,
                    rotation=Rotation.from_euler('z', case['initial_stem_rotation'], degrees=True).as_quat().tolist(),
                    translation=[3., -4., 5.], pivot=[0, 0, 0], log=True).model_copy(deep=True)
            process['source'] = history(source)
            source, result['source_audit'] = proof(source)
            state.load_design(source.model_copy(deep=True))
            unchanged = source.model_dump_json()
            result['timings']['source_and_proof_seconds'] = time.perf_counter()-wall
            checkpoint('selection')
            start = time.perf_counter()
            join = (EndToSide().select_side_cluster(host).select_side(f"hc-{case['face']}")
                    .select_end_cluster(stem).select_end('end'))
            join.set_attachment_bp(case['bp']).set_corner_depth(case['depth']).set_rotation_deg(case['roll'])
            join.set_intersection_angle(case['angle'])
            result['request'] = join.values.copy()
            catalog = join.arrangements()
            result['arrangements'] = catalog
            if not catalog.get('arrangements'):
                result.update(status='precheck-rejected', errors=catalog.get('errors') or [catalog.get('reason')])
                result['failure'] = catalog.get('failure')
                result['timings']['selection_seconds'] = time.perf_counter()-start
                result['timings']['decision_seconds'] = time.perf_counter()-start
                assert state.get_or_404().model_dump_json() == unchanged
                return
            join.select_arrangement(catalog['arrangements'][0]['id'])
            result['request'] = join.values.copy()
            result['timings']['selection_seconds'] = time.perf_counter()-start
            checkpoint('solve')
            solve_start = time.perf_counter()
            report = join.preview()
            result['timings']['solve_seconds'] = time.perf_counter()-solve_start
            # The preview is native and read-only. Preserve its native command
            # parameters, cuts, search history and checks, not an unlogged model.
            report = {k:v for k,v in report.items() if k != 'native_preview'}
            dump(folder/'preview.json', report)
            result.update(geometry=report.get('geometry'), failure=report.get('failure'),
                          search=report.get('construction_search'), errors=report.get('errors', []),
                          warnings=report.get('warnings', []), corner_count=len(report.get('cuts', [])))
            assert state.get_or_404().model_dump_json() == unchanged
            result['timings']['decision_seconds'] = time.perf_counter()-start
            if not report['valid']:
                result['status'] = 'geometry-failed' if report.get('geometry') else 'construction-rejected'
                return
            checkpoint('apply')
            apply_start = time.perf_counter()
            applied = join.apply()
            result['timings']['apply_seconds'] = time.perf_counter()-apply_start
            result['timings']['solve_apply_seconds'] = time.perf_counter()-start
            result['reused_preview_geometry'] = applied.get('join', {}).get('reused_preview_geometry')
            candidate = state.get_or_404()
            process['applied'] = history(candidate)
            checkpoint('replay')
            replay_start = time.perf_counter()
            candidate, result['applied_audit'] = proof(candidate)
            result['timings']['replay_seconds'] = time.perf_counter()-replay_start
            result['status'] = 'applied'
            if case['scaffold']:
                checkpoint('autoscaffold')
                route_start = time.perf_counter()
                before = state.get_or_404().model_dump_json()
                try:
                    routed = hb.auto_scaffold()
                    result['timings']['autoscaffold_seconds'] = time.perf_counter()-route_start
                    process['autoscaffold'] = history(routed)
                    scaffold = [s for s in routed.scaffolds() if not s.is_reference]
                    coverage = {d.helix_id for s in scaffold for d in s.domains}
                    result['autoscaffold'] = dict(status='passed' if len(scaffold) == 1 and coverage == {h.id for h in routed.helices} else 'failed',
                        scaffold_count=len(scaffold), covered_helices=len(coverage), total_helices=len(routed.helices),
                        corner_bonds_preserved=routed.forced_ligations == candidate.forced_ligations)
                    checkpoint('autoscaffold-replay')
                    replay_start = time.perf_counter()
                    _, result['autoscaffold']['audit'] = proof(routed)
                    result['timings']['autoscaffold_replay_seconds'] = time.perf_counter()-replay_start
                    if not result['autoscaffold']['corner_bonds_preserved']:
                        result['autoscaffold']['status'] = 'failed'
                except Exception as exc:
                    result['autoscaffold'] = dict(status='failed', error=str(exc),
                        original_retained=state.get_or_404().model_dump_json() == before)
                    result['timings']['autoscaffold_seconds'] = time.perf_counter()-route_start
    except Exception as exc:
        result.update(status='exception', failed_stage=stage,
                      errors=[str(exc)], exception_type=type(exc).__name__)
        traceback.print_exc()
    finally:
        result['timings']['worker_total_seconds'] = time.perf_counter()-wall
        result['peak_rss_mib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
        with gzip.open(folder/'process.json.gz', 'wt') as out:
            json.dump(process, out)
        dump(folder/'result.json', result)
        checkpoint('complete')


def run(args, *, cases=None, worker_script=None, fingerprint=code_state):
    from scripts.run_deformation_history_e2e import storage_parent
    folder = args.output.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    cases = panel() if cases is None else cases
    if args.only:
        cases = [c for c in cases if c['id'] in args.only]
        if len(cases) != len(set(args.only)):
            raise ValueError('Unknown or duplicate case selection')
    before = fingerprint()
    if (folder/'code-state.json').exists() and json.loads((folder/'code-state.json').read_text())['sha256'] != before['sha256']:
        raise RuntimeError('Use a new output directory when the runtime source changes.')
    dump(folder/'code-state.json', before)
    dump(folder/'plan.json', cases)
    meta = dict(python=platform.python_version(), platform=platform.platform(),
                cpu_count=os.cpu_count(), execution='serial; fresh process per case; BLAS/OpenMP threads=1',
                case_timeout_seconds=args.timeout, algorithm_version=6,
                code_sha256=before['sha256'], no_production_changes=True)
    dump(folder/'metadata.json', meta)
    for i, case in enumerate(cases, 1):
        case_folder = folder/case['id']
        case_folder.mkdir(exist_ok=True)
        if (case_folder/'result.json').exists():
            print('Existing result retained:', case['id'], flush=True)
            continue
        dump(case_folder/'case.json', case)
        child = None
        with tempfile.TemporaryDirectory(prefix='nadoc-hc-panel-', dir=storage_parent()) as scratch:
            env = {**os.environ, 'NADOC_WORKSPACE':scratch+'/workspace',
                   'NADOC_DISPLAY_CACHE_DIR':scratch+'/cache', 'NADOC_DISABLE_SESSION_CACHE':'1',
                   'NADOC_RUNPOD_AUTOCONNECT':'0', 'NADOC_SHARE_AUTOSTART':'0',
                   'OPENBLAS_NUM_THREADS':'1', 'OMP_NUM_THREADS':'1', 'MKL_NUM_THREADS':'1',
                   'NUMEXPR_NUM_THREADS':'1', 'PYTHONDONTWRITEBYTECODE':'1'}
            dump(case_folder/'inventory.json', dict(scratch=scratch, cleanup='owned TemporaryDirectory finally removal; no workspace design publication'))
            started = time.perf_counter()
            try:
                with (case_folder/'worker.log').open('w') as log:
                    child = subprocess.Popen([sys.executable, str(worker_script or Path(__file__).resolve()), '--worker', str(case_folder)],
                        cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
                    child.wait(timeout=args.timeout)
            except subprocess.TimeoutExpired:
                dump(case_folder/'result.json', dict(case=case, status='timeout', geometry=None,
                    failed_stage=json.loads((case_folder/'checkpoint.json').read_text()).get('stage') if (case_folder/'checkpoint.json').exists() else 'startup',
                    errors=[f'No complete result within {args.timeout:g}s worker wall limit; not proof of impossibility.']))
            finally:
                if child and child.poll() is None:
                    os.killpg(child.pid, signal.SIGTERM)
                    try:
                        child.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(child.pid, signal.SIGKILL); child.wait()
        dump(case_folder/'cleanup.json', dict(scratch_removed=not Path(scratch).exists()))
        if not (case_folder/'result.json').exists():
            dump(case_folder/'result.json', dict(case=case, status='worker-failed', errors=[f'Worker exited {child.returncode if child else None} without a result'], geometry=None))
        result = json.loads((case_folder/'result.json').read_text())
        result['process_wall_seconds'] = time.perf_counter()-started
        result['code_unchanged'] = fingerprint()['sha256'] == before['sha256']
        dump(case_folder/'result.json', result)
        print(json.dumps(dict(index=i,total=len(cases),id=case['id'],status=result['status'],
            timings=result.get('timings'),geometry=result.get('geometry'),errors=result.get('errors'),
            autoscaffold={k:v for k,v in result.get('autoscaffold', {}).items() if k!='audit'})), flush=True)
        if not result['code_unchanged']:
            raise RuntimeError('Runtime source changed during the panel; stop admitting cases to keep timings comparable.')
    dump(folder/'results.json', [json.loads((folder/c['id']/'result.json').read_text()) for c in cases])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('.development-artifacts/join-honeycomb-panel'))
    parser.add_argument('--only', nargs='+')
    parser.add_argument('--timeout', type=float, default=180)
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--worker', type=Path)
    args = parser.parse_args()
    if args.list:
        print(json.dumps(panel(), indent=2)); return
    if args.worker:
        worker(json.loads((args.worker/'case.json').read_text()), args.worker)
    else:
        run(args)


if __name__ == '__main__':
    main()
