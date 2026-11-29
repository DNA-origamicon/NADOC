"""Serial fresh-process benchmarks of real recorded Corner commands; metrics only.

No candidate providers, part publication, browser or user-workspace writes.
"""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter
from unittest.mock import patch


def worker(case, source_path, mode):
    began = perf_counter()
    from backend.api import headless_build as hb, state, crud, routes_corner
    from backend.api.part_proof_commands import dependencies, execute
    from backend.core.part_history_contract import assess_part_history
    from backend.core.models import Design, LatticeType
    from backend.core import corner_seam_bridge_math as bridges, corner_seam_closure as closure
    from backend.core.corner_seam_placement import corner_insert_links
    from backend.core.validator import validate_design
    import orjson
    imported = perf_counter() - began
    original = source_path.read_bytes()
    saved = Design.from_json(original.decode())
    params = saved.feature_log[0].params
    corner = next(f.params for f in saved.feature_log if f.op_kind == 'corner')
    row = {'case': case, 'mode': mode, 'source_sha256': sha256(original).hexdigest(), 'import_seconds': imported}
    stages, fitting = {}, {'bridge': [], 'closure': []}
    stage = ['other']

    def timed(name, function):
        def call(*args, **kwargs):
            previous = stage[0]
            stage[0] = name
            started = perf_counter()
            try:
                return function(*args, **kwargs)
            finally:
                stages[name] = stages.get(name, 0.) + perf_counter() - started
                stage[0] = previous
        return call

    def solver(name, function):
        def call(*args, **kwargs):
            started = perf_counter()
            result = function(*args, **kwargs)
            fitting[name].append({'stage': stage[0], 'seconds': perf_counter()-started,
                                  'iterations': getattr(result, 'nit', None)})
            return result
        return call

    with hb.scratch_session(LatticeType.HONEYCOMB):
        if case == 'saved':
            state.set_design(saved)
            source = saved
        else:
            width, height = map(int, case.split('x'))
            # Same perimeter ordering as the saved 2x9 Extrude; grow rectangular rows.
            cells = [[x, y] for x in range(width-1, -1, -1)
                     for y in (range(1, height+1) if (width-1-x) % 2 == 0 else range(height, 0, -1))]
            start = perf_counter()
            hb.create_bundle(cells, params['length_bp'], lattice=LatticeType.HONEYCOMB,
                name='Corner scaling benchmark', plane=params['plane'],
                strand_filter=params['strand_filter'], ligate_adjacent=params['ligate_adjacent'],
                separate_fresh_extrusions=params['separate_fresh_extrusions'])
            row['setup_seconds'] = perf_counter()-start
            source, revision = state.copy_for_persist()
            cluster = next(c for c in source.cluster_transforms
                           if set(c.helix_ids) == {h.id for h in source.helices})
            request = routes_corner.CreateCornerRequest(cluster_id=cluster.id,
                position_bp=corner['position_bp'], angle_deg=corner['angle_deg'],
                direction_deg=corner['direction_deg'], expected_design_id=source.id,
                expected_revision=revision)
            row['cross_section_helices'] = len(cells)
            row['cells'] = cells
        with ExitStack() as stack:
            stack.enter_context(patch.object(crud, '_geometry_for_design', timed('posed_geometry', crud._geometry_for_design)))
            stack.enter_context(patch.object(crud, '_positions_for_design', timed('straight_geometry', crud._positions_for_design)))
            stack.enter_context(patch.object(crud, '_design_response_with_geometry', timed('response', crud._design_response_with_geometry)))
            stack.enter_context(patch.object(bridges, 'minimize_bridge', solver('bridge', bridges.minimize_bridge)))
            stack.enter_context(patch.object(closure, 'minimize', solver('closure', closure.minimize)))
            start = perf_counter()
            try:
                if case == 'saved':
                    response = crud._design_response_with_geometry(source, validate_design(source), normalize_legacy=False)
                elif mode == 'preview':
                    import asyncio
                    progress = []
                    async def consume():
                        ready = None
                        stream = routes_corner.preview_corner(request)
                        wire_bytes = 0
                        async for chunk in stream.body_iterator:
                            wire_bytes += len(chunk)
                            event = orjson.loads(chunk)
                            if event['type'] == 'error':
                                raise ValueError(event['message'])
                            if event['type'] == 'progress':
                                progress.append({k: event[k] for k in ('percent', 'stage', 'elapsed_seconds')})
                            if event['type'] == 'ready':
                                ready = event
                        if ready is None:
                            raise ValueError('Preview did not produce a ready result')
                        return ready['preview_token'], wire_bytes
                    token, preview_bytes = asyncio.run(consume())
                    row['preview_seconds'] = perf_counter()-start
                    row['preview_bytes'] = preview_bytes
                    row['progress'] = progress
                    apply_start = perf_counter()
                    response = routes_corner.create_corner(request.model_copy(update={'preview_token': token}))
                    row['apply_seconds'] = perf_counter()-apply_start
                else:
                    response = routes_corner.create_corner(request)
                row['route_seconds'] = perf_counter()-start
                start_json = perf_counter()
                row['response_bytes'] = len(orjson.dumps(response))
                row['serialization_seconds'] = perf_counter()-start_json
                row['operation_seconds'] = row['route_seconds'] + row['serialization_seconds']
                row['status'] = 'complete'
            except Exception as error:
                row.update(status='failed', error=str(error), route_seconds=perf_counter()-start)
            result = state.get_or_404()
        links = corner_insert_links(result)
        row.update(stages=stages, fitting=fitting, helix_records=len(result.helices),
            seam_links=len(links), insert_bases=sum(len(link.extra_bases) for link in links),
            max_insert_bases=max((len(link.extra_bases) for link in links), default=0),
            feature_operations=[f.op_kind or f.feature_type for f in result.feature_log])
        # Independent native replay outside all timings, from a serialized/reopened
        # in-memory document. No new part artifact is delivered by this benchmark.
        proof = assess_part_history(Design.from_json(result.model_dump_json()), execute=execute, dependencies=dependencies)
        row['process_proof'] = proof['status']
        if proof['status'] != 'verified':
            row['process_proof_issues'] = proof.get('issues')
        assert source_path.read_bytes() == original
    print(json.dumps(row), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('workspace/corner_test.nadoc'))
    parser.add_argument('--worker')
    parser.add_argument('--mode', choices=['direct', 'preview'], default='preview')
    parser.add_argument('--cases', nargs='+', default=['2x3', '2x6', '2x9', '2x12', '2x18', '4x9', 'saved'])
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--output', type=Path, default=Path('.development-artifacts/corner-scaling/results.json'))
    args = parser.parse_args()
    if args.worker:
        worker(args.worker, args.source, args.mode)
        return
    source_hash = sha256(args.source.read_bytes()).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for repeat in range(args.repeats):
        # Alternate direction to reduce systematic run-order bias.
        cases = args.cases if repeat % 2 == 0 else args.cases[::-1]
        for case in cases:
            with tempfile.TemporaryDirectory(prefix='nadoc-corner-scaling-') as temp:
                env = {**os.environ, 'NADOC_WORKSPACE': str(Path(temp)/'workspace'),
                    'NADOC_DISPLAY_CACHE_DIR': str(Path(temp)/'display'),
                    'NADOC_DISABLE_SESSION_CACHE': '1', 'OMP_NUM_THREADS': '1',
                    'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
                    'NUMEXPR_NUM_THREADS': '1'}
                start = perf_counter()
                run = subprocess.run([sys.executable, '-m', 'scripts.benchmark_corner_cross_section',
                    '--worker', case, '--mode', args.mode, '--source', str(args.source.resolve())], env=env,
                    capture_output=True, text=True, timeout=600)
                elapsed = perf_counter()-start
                if run.returncode:
                    raise RuntimeError(run.stderr[-6000:] + run.stdout[-1000:])
                row = json.loads(run.stdout.splitlines()[-1])
                row.update(repeat=repeat+1, process_seconds_including_setup_and_proof=elapsed)
            assert not Path(temp).exists()
            rows.append(row)
            assert sha256(args.source.read_bytes()).hexdigest() == source_hash
            args.output.write_text(json.dumps({'source': str(args.source), 'source_sha256': source_hash,
                'scope': 'fresh process, empty persistent display cache; production fitting; route plus JSON, no network/browser; compiled code disk cache retained',
                'rows': rows}, indent=2))
            print(json.dumps({k: row.get(k) for k in ('case', 'repeat', 'status', 'operation_seconds', 'error', 'process_proof')}), flush=True)


if __name__ == '__main__':
    main()
