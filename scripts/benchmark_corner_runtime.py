"""Compare original/new background solve, validated Apply, and persisted reuse.

All inputs use recorded native commands. No authored structures are published.
Generated caches are disposable and removed even on failure.
"""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]


def old_worker(input_name, input_size, output_name):
    namespace = {'__file__': str(ROOT/'backend/api/corner_background_worker.py')}
    exec(compile(Path(os.environ['NADOC_CORNER_BENCHMARK_BASELINE']).read_text(), '<baseline>', 'exec'), namespace)
    namespace['_run'](input_name, input_size, output_name)


def cached_read(path):
    from scripts.study_corner_phase_library import load_input
    from backend.api import corner_background as jobs
    from backend.library.corner_runtime_store import validated_model
    design = load_input(path)
    def forbidden(*a, **k):
        raise AssertionError('Cached read started a geometry worker')
    jobs.Thread = forbidden
    started = perf_counter(); display = jobs.display(design); display_ms = 1000*(perf_counter()-started)
    assert display['corner_background']['status'] == 'validated'
    started = perf_counter(); model = validated_model(design); model_ms = 1000*(perf_counter()-started)
    assert model is not None
    return dict(fresh_process_display_ms=display_ms, fresh_process_atom_model_ms=model_ms,
                atoms=len(model.atoms), no_solver=True)


def apply_case(lattice, cells, position):
    from backend.api import headless_build as hb, state, corner_background as jobs
    from backend.api.routes_corner import CreateCornerRequest, preview_corner, create_corner
    with hb.scratch_session(lattice):
        hb.create_bundle(cells, position*2, lattice=lattice, separate_fresh_extrusions=False)
        source, revision = state.copy_for_persist()
        body = CreateCornerRequest(cluster_id=source.cluster_transforms[0].id, position_bp=position,
            angle_deg=90, direction_deg=0, expected_design_id=source.id, expected_revision=revision)
        response = preview_corner(body)
        async def collect():
            return [json.loads(row) async for row in response.body_iterator]
        events = asyncio.run(collect())
        assert events[-1]['score']['geometry_valid'] is True
        ready = next(row for row in events if row['type']=='ready')
        started = perf_counter()
        result = create_corner(body.model_copy(update={'preview_token':ready['preview_token']}))
        elapsed = 1000*(perf_counter()-started)
        assert result['corner']['reused_validated_geometry']
        assert result['corner_background']['status'] == 'validated'
        assert not jobs._jobs
        return dict(route_apply_ms=elapsed, no_solver=True, preview_timings=events[-1]['timings'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path)
    p.add_argument('--baseline', type=Path)
    p.add_argument('--read-cache', type=Path)
    p.add_argument('--repeat', type=int, default=2)
    p.add_argument('--cases', nargs='+', default=['hc-a90-d0-bp84:small', 'hc-a90-d0-bp84:large',
                                                'square-a90-d0-bp100:small', 'square-a90-d0-bp100:large'])
    p.add_argument('--skip-apply', action='store_true')
    args=p.parse_args()
    if args.read_cache:
        print(json.dumps(cached_read(args.read_cache)));return
    if os.environ.get('NADOC_VALIDATION_SCOPE') != '1':
        return subprocess.call(['scripts/validation_guard.sh',sys.executable,'-m','scripts.benchmark_corner_runtime',*sys.argv[1:]])
    from unittest.mock import patch
    from backend.api import corner_background_worker as worker_module
    from backend.library import corner_runtime_store as cache
    from scripts.study_corner_phase_library import load_input
    from backend.core.models import LatticeType
    from tests.conftest import SIX_HB_CELLS
    args.output.parent.mkdir(parents=True,exist_ok=True)
    code = [*ROOT.joinpath('backend').rglob('*.py'), *ROOT.joinpath('experiments').glob('corner*.py'), Path(__file__)]
    report = dict(baseline_sha256=hashlib.sha256(args.baseline.read_bytes()).hexdigest(),
        baseline_source=args.baseline.read_text(),
        code_sha256={str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in code},
        cases=[], apply=[])
    def save():
        args.output.write_text(json.dumps(report,indent=2)+'\n')
    os.environ['NADOC_CORNER_BENCHMARK_BASELINE']=str(args.baseline.resolve())
    for case in args.cases:
        name, size = case.split(':')
        path=ROOT/'.development-artifacts/corner-template-campaign-5deg/cases'/name/(size+'-input.json.gz')
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest==json.loads((path.parent/'inputs.json').read_text())['files'][path.name]
        design=load_input(path); before=design.model_dump_json()
        for repeat in range(args.repeat):
            for variant in ('before','after'):
                with tempfile.TemporaryDirectory(prefix='corner-runtime-bench-') as directory:
                    os.environ['NADOC_DISPLAY_CACHE_DIR']=directory
                    key=cache.key_for(design)
                    with patch.object(worker_module,'_run', old_worker if variant=='before' else worker_module._run):
                        worker=worker_module.CornerBackgroundWorker(design,key)
                    started=perf_counter()
                    try:
                        worker.start()
                        while not worker.wait(.1):
                            if perf_counter()-started>180:
                                raise TimeoutError('Background benchmark exceeded budget')
                        result=worker.result()
                    finally:
                        worker.close()
                    elapsed=1000*(perf_counter()-started)
                    assert result['status']=='verified',result
                    value=cache.load(key)
                    row=dict(case=name+':'+size, repeat=repeat, variant=variant,
                        background_wall_ms=elapsed,status=value['status'],method=value['provenance']['method'],
                        timings=result.get('timings'), input_sha256=digest)
                    if value['status']=='validated':
                        row['reload']=json.loads(subprocess.check_output([sys.executable,'-m','scripts.benchmark_corner_runtime','--read-cache',str(path)],text=True))
                    report['cases'].append(row);save(); print(json.dumps(row),flush=True)
                    assert design.model_dump_json()==before
    if args.skip_apply:
        return
    for lattice,cells,position in [(LatticeType.HONEYCOMB,SIX_HB_CELLS,84),
                                   (LatticeType.SQUARE,[[r,c] for r in range(4) for c in range(4)],100)]:
        for repeat in range(args.repeat):
            with tempfile.TemporaryDirectory(prefix='corner-apply-bench-') as directory:
                os.environ['NADOC_DISPLAY_CACHE_DIR']=directory
                row=dict(lattice=lattice.value,helices=len(cells),repeat=repeat,**apply_case(lattice,cells,position))
                report['apply'].append(row);save();print(json.dumps(row),flush=True)

if __name__=='__main__':
    raise SystemExit(main())
