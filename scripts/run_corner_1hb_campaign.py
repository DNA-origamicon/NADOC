"""Resumable whole-intersection 1HB canonical campaign, isolated from runtime.

Bounded numerical workers; every solved entry requires independent replay.
Ctrl-C drains active cases. Repeat the command to resume. --status is read-only.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
from dataclasses import asdict
import fcntl
from importlib.metadata import distributions
import json
import multiprocessing
import multiprocessing.util
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
import traceback

import numpy as np

from experiments.corner_1hb_inputs import Condition, conditions
from experiments.corner_per_helix_package import sha
from scripts.benchmark_corner_warm_start import LABEL

_WORKER_STATS={}

PILOT=[Condition('hc',0,0,60,'FORWARD'),Condition('hc',1,7,80,'REVERSE'),
       Condition('square',0,1,80,'FORWARD'),Condition('square',31,0,60,'REVERSE'),
       Condition('hc',20,1,30,'FORWARD'),Condition('hc',7,19,150,'REVERSE'),
       Condition('square',4,25,30,'FORWARD'),Condition('square',15,16,150,'REVERSE')]


def write(path,data):
    pending=path.with_suffix(path.suffix+'.tmp')
    pending.write_text(json.dumps(data,indent=2)+'\n');pending.replace(path)


def prepare(root):
    root.mkdir(parents=True,exist_ok=False);(root/'cases').mkdir()
    sources=sorted(set([*Path('backend').rglob('*.py'),*Path('experiments').glob('*.py'),*Path('scripts').glob('*.py')]))
    manifest=dict(name='1HB canonical library',schema=2,label=LABEL,grant='A/B testing authorized',
        scope='HC21x21 and square32x32 whole-base incoming/outgoing intersection phases, angles30..150 by5deg, native forward/reverse helix polarity. Canonical azimuth0. No production promotion.',
        expected=73250,parameters=dict(compact_iterations=200,repair_iterations=400,starts=3,seed=20261203),
        code={str(p):sha(p) for p in sources},
        recipe=['Construct independently indexed native duplex arms with Extrude, Make Cluster and Move/Rotate. Their axes meet at the specified whole-base local intersections.',
                'Read native rigid atom support against the angle bisector; retain32bp per arm after clearance. Record endpoint resizes, both explicit directed corner ligations and shortest1..8base native connector candidates.',
                'Reopen and independently replay native authoring history before numerical work. All inserted sequences are explicit T.',
                'Direct compact fit:200iterations, envelope weight10, target75% toward fixed-atom box. Audit every50iterations and final; reject any piercing, contact, bond or angle failure.',
                'Up to3 deterministic starts; failed direct fit receives bounded400iteration geometry repair. Never admit optimizer success alone.',
                'Retain smallest actually audited valid box, including earlier passing checkpoints. Fixed atoms, sequence and connectivity remain exact.',
                'Freshly load/replay the saved input and independently repeat all numerical trials. Require matching verdicts and coordinates within1e-8nm before sealing entry.',
                'Checkpoint each condition; missing/unresolved/error keys remain explicit. Stop accepting new work if disk free space falls below4GiB.'],
        limits='Canonical straight single-helix references at azimuth0 only; not all azimuths, fractional interpolation, alternate connector topologies or arbitrary whole-bundle validation. Severe-contact gates do not certify vdW nonoverlap. Intended corner seams are explicit; not replacements for ordinary lattice crossovers.')
    write(root/'manifest.json',manifest)
    with tarfile.open(root/'implementation.tar.gz','w:gz') as archive:
        for p in sources:archive.add(p,arcname=str(p))
    (root/'dependencies.txt').write_text('\n'.join(sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())))
    with sqlite3.connect(root/'queue.sqlite3') as con:
        con.execute('PRAGMA journal_mode=WAL')
        con.execute('CREATE TABLE cases (name TEXT PRIMARY KEY, spec TEXT NOT NULL, status TEXT NOT NULL, seconds REAL, detail TEXT)')
        con.executemany('INSERT INTO cases VALUES (?,?,\'queued\',NULL,NULL)',[(c.name,json.dumps(asdict(c))) for c in conditions()])
    return manifest


def verify(root):
    m=json.loads((root/'manifest.json').read_text())
    for p,digest in m['code'].items():
        if sha(p)!=digest:raise ValueError(f'Implementation changed: {p}; use the archived code or a fresh campaign root')
    return m


def run_case(root_string,spec,parameters):
    from experiments.corner_1hb_inputs import create
    from experiments.corner_1hb_solver import solve
    from scripts.study_corner_phase_library import load_input,save_input
    for path,signature in _WORKER_STATS.items():
        stat=Path(path).stat()
        if (stat.st_size,stat.st_mtime_ns)!=signature:
            raise RuntimeError('IMPLEMENTATION_CHANGED: '+path)
    root=Path(root_string);condition=Condition(**spec);case=root/'cases'/condition.name
    case.mkdir(exist_ok=True);start=time.perf_counter()
    seal=case/'complete.json'
    if seal.exists():
        receipt=json.loads(seal.read_text())
        for name,digest in receipt['files'].items():
            assert sha(case/name)==digest,name
        return dict(name=condition.name,status=receipt['status'],seconds=time.perf_counter()-start)
    try:
        source=case/'input.json.gz'
        if not source.exists():
            design,recipe=create(condition)
            save_input(case/'input-pending.json.gz',design)
            write(case/'recipe.json',dict(condition=spec,construction=recipe,label=LABEL))
            (case/'input-pending.json.gz').replace(source)
        design=load_input(source)
        report,arrays=solve(design,**parameters)
        write(case/'report.json',report)
        np.savez_compressed(case/'coordinates.npz',**arrays)
        repeated,again=solve(load_input(source),**parameters)
        assert {k:v for k,v in report.items() if k!='seconds'}=={k:v for k,v in repeated.items() if k!='seconds'}
        assert set(arrays)==set(again)
        delta=max(float(np.max(np.abs(arrays[k]-again[k]))) for k in arrays)
        for k in arrays:np.testing.assert_allclose(arrays[k],again[k],atol=1e-8,rtol=0,err_msg=k)
        write(case/'replay.json',dict(verified=True,max_delta_nm=delta,seconds=repeated['seconds']))
        if report['status']=='solved':
            assert report['final_audit']['passed'] and not report['final_audit']['whole']['piercings']
        status=report['status']
        files={p.name:sha(p) for p in case.iterdir() if p.name in ('input.json.gz','recipe.json','report.json','coordinates.npz','replay.json')}
        write(seal,dict(status=status,files=files,independently_replayed=True))
        return dict(name=condition.name,status=status,seconds=time.perf_counter()-start,
                    volume_nm3=report['volume_nm3'],bytes=sum(p.stat().st_size for p in case.iterdir()))
    except Exception as error:
        detail=dict(name=condition.name,status='error',error=str(error),traceback=traceback.format_exc(),seconds=time.perf_counter()-start)
        write(case/'error.json',detail)
        return detail


def status(root):
    with sqlite3.connect(f'file:{root/"queue.sqlite3"}?mode=ro',uri=True) as con:
        con.execute('BEGIN')
        counts=dict(con.execute('SELECT status,COUNT(*) FROM cases GROUP BY status'))
        timing=con.execute("SELECT AVG(seconds),SUM(seconds) FROM cases WHERE status IN ('solved','unresolved')").fetchone()
    return dict(name='1HB canonical library',counts=counts,total=sum(counts.values()),
                mean_case_seconds=timing[0],accumulated_worker_seconds=timing[1])


def worker_signals(root):
    # Let the controller drain active jobs when the terminal sends Ctrl-C.
    signal.signal(signal.SIGINT,signal.SIG_IGN)
    scratch=Path(root)/'worker-cache';scratch.mkdir(exist_ok=True)
    cache=tempfile.mkdtemp(prefix='worker-',dir=scratch)
    os.environ['NADOC_DISPLAY_CACHE_DIR']=cache
    multiprocessing.util.Finalize(None,shutil.rmtree,args=(cache,),kwargs={'ignore_errors':True},exitpriority=10)
    manifest=verify(Path(root))
    for path in manifest['code']:
        stat=Path(path).stat();_WORKER_STATS[path]=(stat.st_size,stat.st_mtime_ns)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-1hb-intersection-v2'))
    p.add_argument('--workers',type=int,choices=(1,2,4,8),default=2)
    p.add_argument('--pilot',action='store_true');p.add_argument('--status',action='store_true')
    p.add_argument('--limit',type=int);p.add_argument('--retry-errors',action='store_true')
    args=p.parse_args();root=args.root
    if args.status:
        print(json.dumps(status(root),indent=2));return
    if os.environ.get('NADOC_VALIDATION_SCOPE')!='1':
        return subprocess.call(['scripts/validation_guard.sh',sys.executable,'-m','scripts.run_corner_1hb_campaign',*sys.argv[1:]])
    os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    if not root.exists():prepare(root)
    lock=(root/'campaign.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    manifest=verify(root);stop=False
    write(root/'execution.json',dict(controller_pid=os.getpid(),workers=args.workers,started_unix=time.time(),display_cache='per-worker disposable cache'))
    def request_stop(signum,frame):
        nonlocal stop
        stop=True;print('Stopping after active cases; repeat command to resume.',flush=True)
    signal.signal(signal.SIGINT,request_stop);signal.signal(signal.SIGTERM,request_stop)
    with sqlite3.connect(root/'queue.sqlite3') as con:
        con.execute('PRAGMA journal_mode=WAL')
        con.execute("UPDATE cases SET status='queued' WHERE status='running'")
        if args.retry_errors:con.execute("UPDATE cases SET status='queued' WHERE status='error'")
        con.commit()
        rows=con.execute("SELECT name,spec FROM cases WHERE status='queued' ORDER BY rowid").fetchall()
        if args.pilot:
            names={c.name for c in PILOT};rows=[r for r in rows if r[0] in names]
        if args.limit is not None:rows=rows[:args.limit]
        iterator=iter(rows);pending={};exhausted=False;last_report=0.
        with ProcessPoolExecutor(max_workers=args.workers,mp_context=multiprocessing.get_context('spawn'),max_tasks_per_child=32,initializer=worker_signals,initargs=(str(root),)) as pool:
            while pending or not exhausted:
                while not stop and not exhausted and len(pending)<args.workers:
                    if shutil.disk_usage(root).free<4*1024**3:
                        stop=True;print('Storage reserve reached; paused safely.',flush=True);break
                    try:name,spec=next(iterator)
                    except StopIteration:exhausted=True;break
                    con.execute("UPDATE cases SET status='running' WHERE name=?",(name,));con.commit()
                    pending[pool.submit(run_case,str(root),json.loads(spec),manifest['parameters'])]=name
                if stop and not pending:break
                if not pending:continue
                done,_=wait(pending,timeout=10,return_when=FIRST_COMPLETED)
                for future in done:
                    name=pending.pop(future)
                    try:result=future.result()
                    except Exception as error:
                        result=dict(name=name,status='error',error=str(error),seconds=0.)
                        stop=True
                    con.execute('UPDATE cases SET status=?,seconds=?,detail=? WHERE name=?',
                                (result['status'],result['seconds'],json.dumps(result),name));con.commit()
                    print(json.dumps(result),flush=True)
                if time.monotonic()-last_report>30 or not pending:
                    progress=status(root);progress.update(workers=args.workers,stopping=stop)
                    write(root/'progress.json',progress);last_report=time.monotonic()
        final=status(root);write(root/'progress.json',final);print(json.dumps(final,indent=2),flush=True)
        if not final['counts'].get('queued',0) and not final['counts'].get('running',0):
            verify(root)
            from scripts.export_corner_1hb_campaign import export
            if not (root/'library'/'manifest.json').exists():export(root)


if __name__=='__main__':main()
