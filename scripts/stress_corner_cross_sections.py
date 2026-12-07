"""Native Corner Apply stress matrix with isolated canonical-provider selection.

Resume with the same command. Azimuth sweep is admitted only if every primary
case passes. No user document or runtime provider is modified.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from importlib.metadata import distributions
import gzip
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import traceback

ROOT=Path('.development-artifacts/corner-cross-section-stress-v1')
LIBRARY=Path('.development-artifacts/corner-1hb-complete-library-v1')


def write(path,data):
    pending=path.with_suffix(path.suffix+'.pending');pending.write_text(json.dumps(data,indent=2)+'\n');pending.replace(path)


def stress_background_worker(*args):
    """Observe existing child worker without changing its solver or verdicts."""
    from unittest.mock import patch
    from backend.api.corner_background_worker import _run
    from backend.api.corner_library_preview import run
    from scripts.study_corner_angle_library import audit
    destination=Path(os.environ['NADOC_STRESS_CASE'])
    def observed_run(*a,**k):
        result=run(*a,**k);write(destination/'lookup.json',result);return result
    def observed_audit(*a,**k):
        result=audit(*a,**k)
        if os.environ.get('NADOC_STRESS_MODEL_SIZE')=='1':
            import orjson
            from backend.library.corner_runtime_store import LIMIT
            from backend.library.corner_model_codec import encode
            write(destination/'model-size.json',dict(atoms=len(a[1].atoms),legacy_bytes=len(orjson.dumps(a[1])),encoded_bytes=len(orjson.dumps(encode(a[1]))),cache_limit_bytes=LIMIT))
        with gzip.open(destination/'audit.json.gz','wt') as f:json.dump(result,f)
        return result
    with patch('backend.api.corner_library_preview.run',observed_run),patch('scripts.study_corner_angle_library.audit',observed_audit):
        _run(*args)


def cases():
    rows={}
    for family,period,origin in [('hc',21,126),('square',32,128)]:
        for size in (6,12,24):
            for angle in range(30,151,5):
                for phase in range(period):
                    name=f'{family}-n{size}-a{angle}-bp{phase}'
                    rows[name]=dict(family=family,size=size,angle=angle,phase=phase,position=origin+phase,azimuth=0.)
    return rows


def cell_list(family,size):
    if family=='hc' and size==6:return [[0,1],[1,1],[1,2],[1,3],[0,3],[0,2]]
    nr,nc={6:(2,3),12:(3,4),24:(4,6)}[size]
    return [[r,c] for r in range(nr) for c in range(nc)]


def prepare(root):
    from experiments.corner_per_helix_package import sha
    root.mkdir(exist_ok=False);(root/'cases').mkdir();(root/'provider').mkdir()
    original=json.loads((LIBRARY/'manifest.json').read_text())
    assert original['coverage']['solved']==73250
    # Both versions use identical layouts/classes/array wire format. The version
    # 2 number records the repaired catalog revision, not different coordinates.
    adapter={**original,'version':1,'catalog_revision':2,'adapter_source_sha256':sha(LIBRARY/'manifest.json')}
    for files in original['shards'].values():
        for file,digest in files.items():
            assert sha(LIBRARY/file)==digest
            (root/'provider'/file).symlink_to((LIBRARY/file).resolve())
    write(root/'provider'/'manifest.json',adapter)
    sources=sorted(set([*Path('backend').rglob('*.py'),*Path('experiments').glob('*.py'),*Path('scripts').glob('*.py')]))
    with tarfile.open(root/'implementation.tar.gz','w:gz') as archive:
        for p in sources:archive.add(p,arcname=str(p))
    (root/'dependencies.txt').write_text('\n'.join(sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())))
    spec=dict(label='A/B diagnostic — not an authored design or approved production geometry',grant='A/B testing authorized',
        user_request='Create designs of increasing cross-section size. Apply the corner tool across21HC/32square BP phases and all5degree angles; if all pass test random azimuths.',
        cases=cases(),cells={f'{f}-{n}':cell_list(f,n) for f in ('hc','square') for n in (6,12,24)},length_bp=288,
        code={str(p):sha(p) for p in sources},provider_manifest_sha256=sha(root/'provider'/'manifest.json'),
        recipe=['Native Extrude bundle creation in scratch document, one cluster,288bp helices; no user workspace output.',
                'Cold disposable display cache for each case. Select canonical library via isolated provider env override. Manifest version adapter only; numeric shards unchanged and hash-checked.',
                'Invoke actual create_corner route without prepared preview. Measure route Apply latency and elapsed wall time to terminal background validation separately; polling20ms.',
                'Observe existing background lookup and full-model audits; no thresholds or fitting algorithms altered. Record exact misses, local repair and native fallback.',
                'Save native recorded input as diagnostic gzip with independent feature-history replay. Retain full audit and runtime provenance; delete disposable caches on exit.',
                'Azimuth matrix uses deterministic random seed20261204 and one uniform0..360azimuth per primary condition only if all3975primary cases validate.'],
        limits='Backend Apply/background timings exclude browser rendering/network. Parallel measurements are loaded-machine timings.288bp per original helix; retained material checked in output. New library does not change native Corner endpoint planning.')
    write(root/'manifest.json',spec);return spec


def one(root,name):
    from unittest.mock import patch
    from backend.api import headless_build as hb,state,corner_background as jobs,corner_background_worker as worker
    from backend.api.routes_corner import CreateCornerRequest,create_corner
    from backend.core.models import LatticeType
    from backend.library import corner_runtime_store as cache
    from scripts.study_corner_phase_library import save_input
    from experiments.corner_per_helix_package import sha
    manifest=json.loads((root/'manifest.json').read_text());spec=manifest['cases'][name]
    folder=root/'cases'/name;folder.mkdir(exist_ok=True)
    os.environ['NADOC_STRESS_CASE']=str(folder.resolve());os.environ['NADOC_CORNER_PREVIEW_LIBRARY']=str((root/'provider').resolve())
    lattice=LatticeType.HONEYCOMB if spec['family']=='hc' else LatticeType.SQUARE
    result=dict(name=name,spec=spec,status='error');started=time.perf_counter()
    try:
        with tempfile.TemporaryDirectory(prefix='nadoc-corner-stress-') as scratch:
            os.environ['NADOC_DISPLAY_CACHE_DIR']=scratch
            with hb.scratch_session(lattice):
                hb.create_bundle(manifest['cells'][f"{spec['family']}-{spec['size']}"],manifest['length_bp'],lattice=lattice,separate_fresh_extrusions=False)
                source,revision=state.copy_for_persist()
                body=CreateCornerRequest(cluster_id=source.cluster_transforms[0].id,position_bp=spec['position'],angle_deg=spec['angle'],direction_deg=spec['azimuth'],expected_design_id=source.id,expected_revision=revision)
                with patch.object(worker,'_run',stress_background_worker):
                    start=time.perf_counter();response=create_corner(body);apply_ms=1000*(time.perf_counter()-start)
                    design,_=state.copy_for_persist();key=cache.key_for(design)
                    while True:
                        status=cache.load(key,status_only=True)
                        if status in ('validated','issues'):break
                        if time.perf_counter()-start>610:raise TimeoutError('Corner background exceeded610seconds')
                        time.sleep(.02)
                    resolved_ms=1000*(time.perf_counter()-start)
                    # Drain the exact worker before dropping its scratch document.
                    while jobs._jobs and time.perf_counter()-start<620:time.sleep(.02)
                value=cache.load(key);lookup=json.loads((folder/'lookup.json').read_text()) if (folder/'lookup.json').exists() else None
                verdict=None
                if (folder/'audit.json.gz').exists():
                    with gzip.open(folder/'audit.json.gz','rt') as f:verdict=json.load(f)
                passed=bool(status=='validated' and verdict and verdict['passed'] and not verdict['whole']['clashes'] and not verdict['whole']['piercings'])
                result.update(status='passed' if passed else 'failed',runtime_status=status,apply_ms=apply_ms,total_resolve_ms=resolved_ms,
                    provenance=value.get('provenance'),screen=value.get('screen'),lookup=lookup,runtime_detail=value.get('detail'),
                    fallback=None if not value.get('provenance') else value['provenance'].get('method')=='native-fallback',
                    local_refit=bool(lookup and lookup.get('trials')),matched=lookup.get('matched') if lookup else None,total_pairs=lookup.get('total') if lookup else None,
                    clashes=len(verdict['whole']['clashes']) if verdict else None,piercings=len(verdict['whole']['piercings']) if verdict else None,
                    returned_status=response.get('corner_background',{}).get('status'),
                    retained_domain_min_bp=min(abs(d.end_bp-d.start_bp)+1 for s in design.strands for d in s.domains))
                save_input(folder/'input.json.gz',design)
                result['input_sha256']=sha(folder/'input.json.gz');result['history_independently_replayed']=True
    except Exception as error:
        result.update(error=str(error),traceback=traceback.format_exc())
    result['case_wall_seconds']=time.perf_counter()-started
    write(folder/'result.json',result)
    write(folder/'complete.json',dict(result_sha256=sha(folder/'result.json'),files={p.name:sha(p) for p in folder.iterdir() if p.name not in ('complete.json','worker.log')}))
    print(json.dumps({k:v for k,v in result.items() if k in ('name','status','apply_ms','total_resolve_ms','fallback','matched','total_pairs','error')}),flush=True)


def launch(root,name):
    folder=root/'cases'/name;folder.mkdir(exist_ok=True)
    with (folder/'worker.log').open('w') as log:
        process=subprocess.Popen([sys.executable,'-m','scripts.stress_corner_cross_sections','--root',str(root),'--case',name],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            if process.wait(timeout=660):raise RuntimeError(f'Case worker exited{process.returncode}')
        except Exception as error:
            try:os.killpg(process.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid,signal.SIGKILL);process.wait()
            result=dict(name=name,status='error',error=str(error));write(folder/'result.json',result);return result
    return json.loads((folder/'result.json').read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=ROOT);p.add_argument('--case');p.add_argument('--pilot',action='store_true');p.add_argument('--workers',type=int,choices=(1,2,4,8,14,16),default=4)
    p.add_argument('--adaptive-memory',action='store_true')
    args=p.parse_args();root=args.root
    if args.case:return one(root,args.case)
    assert os.environ.get('NADOC_VALIDATION_SCOPE')=='1','Run through validation_guard.sh'
    manifest=json.loads((root/'manifest.json').read_text()) if (root/'manifest.json').exists() else prepare(root)
    lock=(root/'controller.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    write(root/'execution.json',dict(pid=os.getpid(),workers=args.workers,adaptive_memory=args.adaptive_memory,started_unix=time.time()))
    from experiments.corner_per_helix_package import sha
    for path,digest in manifest['code'].items():assert sha(path)==digest,path
    names=list(manifest['cases'])
    if args.pilot:names=[f'{f}-n{n}-a{a}-bp0' for f in ('hc','square') for n in (6,24) for a in (30,90,150)]
    results={};pending=[]
    for name in names:
        path=root/'cases'/name/'result.json'
        if path.exists():results[name]=json.loads(path.read_text())
        else:pending.append(name)
    stopping=False
    def stop(signum,frame):
        nonlocal stopping
        stopping=True
        print('Draining active cases before stopping.',flush=True)
    signal.signal(signal.SIGINT,stop);signal.signal(signal.SIGTERM,stop)
    start=time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        index=0;futures={};exhausted=False
        from scripts.corner_stress_memory import admit,reservation,snapshot
        while futures or not exhausted:
            if stopping:exhausted=True
            while len(futures)<args.workers and not exhausted:
                if shutil.disk_usage(root).free<4*1024**3:raise RuntimeError('Storage reserve reached')
                if index>=len(pending):exhausted=True;break
                name=pending[index]
                if args.adaptive_memory:
                    memory=snapshot()
                    reserved=sum(reservation(manifest['cases'][n]) for n in futures.values())
                    allowed=admit(**memory,reserved=reserved,candidate=reservation(manifest['cases'][name]))
                    write(root/'memory-admission.json',dict(**memory,reserved=reserved,active=len(futures),allowed=allowed,next_case=name,unix=time.time(),budget_gib=22,host_reserve_gib=4))
                    if not allowed:break
                index+=1
                futures[pool.submit(launch,root,name)]=name
            if args.adaptive_memory:
                write(root/'memory-active.json',dict(**snapshot(),active=len(futures),cases=list(futures.values()),unix=time.time()))
            if not futures:
                if not exhausted:time.sleep(2)
                continue
            done,_=wait(futures,timeout=2,return_when=FIRST_COMPLETED)
            for future in done:
                futures.pop(future);r=future.result();results[r['name']]=r
                write(root/('pilot-results.json' if args.pilot else 'results.json'),list(results.values()))
                counts={s:sum(e['status']==s for e in results.values()) for s in sorted({e['status'] for e in results.values()})}
                progress=dict(completed=len(results),total=len(names),counts=counts,seconds=time.perf_counter()-start)
                write(root/'progress.json',progress);print(json.dumps(progress),flush=True)
    if stopping:raise SystemExit(130)
    if not args.pilot:write(root/'azimuth-gate.json',dict(eligible=all(r['status']=='passed' for r in results.values()) and len(results)==3975,reason='All primary cases must pass before randomized azimuths'))


if __name__=='__main__':main()
