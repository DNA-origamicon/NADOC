"""Compare8/14/16process concurrency on identical real Corner Apply cases."""
from collections import Counter
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from scripts.stress_corner_cross_sections import prepare,write

ROOT=Path('.development-artifacts/corner-stress-worker-comparison-v1')


def selection():
    rows=[]
    for angle in (150,90,60,30):
        for phase in (0,11):
            for family in ('hc','square'):rows.append(f'{family}-n24-a{angle}-bp{phase}')
    for size in (12,6):
        for angle in (150,90,60,30):
            for phase in (0,11):rows.append(f'square-n{size}-a{angle}-bp{phase}')
    assert len(rows)==32
    return rows


def cgroup():
    relative=Path('/proc/self/cgroup').read_text().split('0::')[-1].strip()
    return Path('/sys/fs/cgroup')/relative.lstrip('/')


def available():
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):return int(line.split()[1])*1024


def scientific(row):
    return {k:row.get(k) for k in ('status','matched','total_pairs','fallback','local_refit','clashes','piercings')}


def benchmark(workers,names):
    root=ROOT/f'workers-{workers}';manifest=prepare(root)
    manifest['cases']={n:manifest['cases'][n] for n in names}
    manifest['benchmark_workers']=workers;write(root/'manifest.json',manifest)
    base=cgroup();assert int((base/'memory.max').read_text())==16*1024**3
    active={};pending=iter(names);exhausted=False;rows=[];peak=0;minimum_available=available();abort=None;last=0
    start=time.perf_counter();events_before=(base/'memory.events').read_text()
    try:
        while active or not exhausted:
            while len(active)<workers and not exhausted and abort is None:
                try:name=next(pending)
                except StopIteration:exhausted=True;break
                folder=root/'cases'/name;folder.mkdir(exist_ok=True)
                log=(folder/'worker.log').open('w')
                process=subprocess.Popen([sys.executable,'-m','scripts.stress_corner_cross_sections','--root',str(root),'--case',name],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
                active[process.pid]=(process,name,log,time.perf_counter())
            usage=int((base/'memory.current').read_text());peak=max(peak,usage);minimum_available=min(minimum_available,available())
            if usage>15*1024**3:abort='Stopped before16GiB hard limit: sampled usage exceeded15GiB'
            if available()<2*1024**3:abort='Stopped to retain2GiB host memory headroom'
            for pid,(process,name,log,launched) in list(active.items()):
                if time.perf_counter()-launched>660:abort='Case exceeded660seconds'
                code=process.poll()
                if code is None:continue
                log.close();del active[pid]
                path=root/'cases'/name/'result.json'
                row=json.loads(path.read_text()) if path.exists() else dict(name=name,status='error',error=f'Worker exited{code}')
                rows.append(row)
                if code or row['status']=='error':abort='Execution error: '+str(row.get('error',code))
            if time.perf_counter()-last>10:
                progress=dict(workers=workers,completed=len(rows),total=len(names),active=len(active),elapsed_seconds=time.perf_counter()-start,
                              memory_gib=usage/1024**3,peak_gib=peak/1024**3,abort=abort)
                write(ROOT/'progress.json',progress);print(json.dumps(progress),flush=True);last=time.perf_counter()
            if abort:break
            time.sleep(.05)
    finally:
        for process,name,log,launched in active.values():
            try:os.killpg(process.pid,signal.SIGTERM)
            except ProcessLookupError:pass
        for process,name,log,launched in active.values():
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid,signal.SIGKILL);process.wait()
            log.close()
    elapsed=time.perf_counter()-start
    result=dict(workers=workers,completed=len(rows),total=len(names),elapsed_seconds=elapsed,
                cases_per_hour=len(rows)/elapsed*3600 if not abort else None,peak_gib=peak/1024**3,
                minimum_host_available_gib=minimum_available/1024**3,abort=abort,stable=not abort and len(rows)==len(names),
                counts=dict(Counter(r['status'] for r in rows)),scientific={r['name']:scientific(r) for r in rows},
                memory_events_before=events_before,memory_events_after=(base/'memory.events').read_text())
    write(root/'benchmark.json',result);return result


def main():
    assert os.environ.get('NADOC_VALIDATION_SCOPE')=='1'
    ROOT.mkdir(exist_ok=False)
    names=selection();write(ROOT/'plan.json',dict(workers=[8,14,16],cases=names,
        scope='Same32native Corner Apply commands, cold disposable cache percase; unchanged numeric solvers and audits.',
        resource_budget='User-authorized16GiB run-specific hard limit; abort at15GiB sampled usage or below2GiB host available.',
        order='Largest/most expensive first so higher concurrency must survive large-case memory load, then medium/small cases.',
        repetitions=1,qualification='No execution errors and identical statuses/lookup/fallback/defect counts across completed configurations. Geometry failures are stress outcomes, not benchmark execution errors.'))
    results=[];reference=None
    for workers in (8,14,16):
        result=benchmark(workers,names)
        if result['stable']:
            if reference is None:reference=result['scientific']
            result['scientific_matches_reference']=result['scientific']==reference
            if not result['scientific_matches_reference']:result['stable']=False
        results.append(result);write(ROOT/'results.json',results)
        print('RESULT',json.dumps({k:v for k,v in result.items() if k not in ('scientific','memory_events_before','memory_events_after')}),flush=True)
    valid=[r for r in results if r['stable']]
    if not valid:raise RuntimeError('No stable benchmark configuration; inspect evidence before resume')
    winner=min(valid,key=lambda r:r['elapsed_seconds'])
    write(ROOT/'winner.json',dict(workers=winner['workers'],reason='Lowest full-batch elapsed time among stable configurations with matching scientific outcomes',
                                 results=[{k:v for k,v in r.items() if k not in ('scientific','memory_events_before','memory_events_after')} for r in results]))
    print('WINNER',winner['workers'],flush=True)


if __name__=='__main__':main()
