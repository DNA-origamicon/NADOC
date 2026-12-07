"""Bounded campaign admission, reusing the frozen recorded-command worker.

Four numerical processes maximum, 1.5 GiB reserved per admitted worker and
6 GiB admission ceiling inside the existing 8 GiB validation scope. Only this
single authorized sweep shares the lock. Timings are marked concurrent.
"""
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from collections import Counter
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import psutil

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.benchmark_hc_join_full_panel import dump,panel
from scripts.run_deformation_history_e2e import storage_parent


def used_scope_bytes():
    for row in Path('/proc/self/cgroup').read_text().splitlines():
        if row.startswith('0::'):
            file=Path('/sys/fs/cgroup')/row[3:].lstrip('/')/'memory.current'
            if file.is_file(): return int(file.read_text())
    return 0


def one(folder,branch,case):
    dest=folder/branch/case['id'];dest.mkdir(parents=True,exist_ok=True)
    dump(dest/'case.json',case)
    started=time.time()
    with tempfile.TemporaryDirectory(prefix='nadoc-hc-grid-',dir=storage_parent()) as scratch:
        env={**os.environ,'NADOC_WORKSPACE':scratch+'/workspace',
            'NADOC_DISPLAY_CACHE_DIR':scratch+'/cache','NADOC_DISABLE_SESSION_CACHE':'1',
            'NADOC_RUNPOD_AUTOCONNECT':'0','NADOC_SHARE_AUTOSTART':'0','NADOC_CORNER_WORKER':'1',
            'OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OMP_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1',
            'PYTHONDONTWRITEBYTECODE':'1'}
        dump(dest/'inventory.json',dict(scratch=scratch,cleanup='TemporaryDirectory finally',
            concurrency='Up to four cases; single BLAS/OpenMP thread each; actual concurrent timing, not solo latency'))
        with (dest/'worker.log').open('w') as log:
            p=subprocess.Popen([sys.executable,str(ROOT/'scripts/benchmark_hc_join_full_panel.py'),
                '--worker',str(dest)],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
            dump(dest/'process.json',dict(pid=p.pid,started_at=started))
            rc=p.wait()
        if not (dest/'result.json').exists():
            dump(dest/'result.json',dict(case=case,branch=branch,status='worker-failed',returncode=rc))
    dump(dest/'cleanup.json',dict(scratch_removed=not Path(scratch).exists()))
    result=json.loads((dest/'result.json').read_text())
    result.update(process_wall_seconds=time.time()-started,benchmark_concurrency='panel: at most four cases, one numerical thread each')
    dump(dest/'result.json',result)
    return result


def run(folder,workers):
    recipe=json.loads((folder/'recipe.json').read_text());cases=panel()
    pending=[];completed=0;counts=Counter();started=time.time()
    status=dict(state='running',pid=os.getpid(),total=2100,completed=0,started_at=started,
        numerical_workers=workers,reserved_mib_per_worker=1536,admission_ceiling_mib=6144,
        execution='Concurrent campaign timings; solo pilot results explicitly retained')
    for branch in ('expanded','native'):
        for case in cases:
            dest=folder/branch/case['id'];dest.mkdir(parents=True,exist_ok=True)
            dump(dest/'case.json',case)
            if branch=='native' and str(case['angle']) in recipe['native_angle_rejections']:
                if not (dest/'result.json').exists():
                    dump(dest/'result.json',dict(case=case,branch=branch,status='unsupported-angle',
                        error=recipe['native_angle_rejections'][str(case['angle'])],join_applied=False,
                        routing_attempted=False,geometry_evaluated=False,reason='Native guard rejection; not geometric impossibility'))
            if (dest/'result.json').exists():
                r=json.loads((dest/'result.json').read_text());counts[r['status']]+=1;completed+=1
            else: pending.append((branch,case))
    active={};reserve=1536*1024**2
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            while pending or active:
                while pending and len(active)<workers:
                    # Admission uses both measured scope memory and reservations
                    # for workers not yet at peak. Never kill a slow/large case.
                    projected=max(used_scope_bytes(),len(active)*reserve)+reserve
                    if projected>6*1024**3 or psutil.virtual_memory().available<reserve+2*1024**3:
                        break
                    branch,case=pending.pop(0)
                    future=pool.submit(one,folder,branch,case)
                    active[future]=(branch,case['id'])
                status.update(completed=completed,counts=dict(counts),active=list(active.values()),
                    remaining=len(pending),elapsed_seconds=time.time()-started)
                dump(folder/'status.json',status)
                if not active:
                    raise RuntimeError('Resource admission paused: insufficient headroom for one reserved worker; completed evidence retained')
                done,_=wait(active,return_when=FIRST_COMPLETED)
                for future in done:
                    branch,name=active.pop(future);r=future.result()
                    completed+=1;counts[r['status']]+=1
                    print(json.dumps(dict(completed=completed,total=2100,branch=branch,case=name,
                        status=r['status'],seconds=r.get('wall_seconds'))),flush=True)
        status.update(state='complete',completed=completed,counts=dict(counts),active=[])
    except BaseException as exc:
        status.update(state='failed',error=str(exc));raise
    finally:
        status['elapsed_seconds']=time.time()-started;dump(folder/'status.json',status)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--workers',type=int,default=4,choices=range(1,5));args=p.parse_args()
    run(args.output.resolve(),args.workers)
