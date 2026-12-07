"""Bounded case parallelism around unchanged, archived Corner workers.

One coordinator owns the campaign lock and summaries. Each slot runs prepare,
evaluate, and independent replay serially in separate processes. No shared case.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import threading
from time import monotonic
import uuid


class Cancelled(Exception):
    pass


class WorkerFailure(Exception):
    def __init__(self, phase, detail, fatal=False):
        super().__init__(f'{phase}: {detail}')
        self.fatal = fatal


def child_environment(threads, cache):
    env = os.environ.copy()
    if threads:
        for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
            env[key] = str(threads)
    env['NADOC_DISPLAY_CACHE_DIR'] = str(cache)
    return env


def run_child(command, cwd, env, log_path, timeout, stop):
    """Cancellation reaches the entire worker group, including native helpers."""
    started = monotonic()
    with log_path.open('a') as log:
        process = subprocess.Popen(command,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            while process.poll() is None:
                if stop.wait(.2): raise Cancelled()
                if monotonic()-started > timeout: raise subprocess.TimeoutExpired(command,timeout)
            return process.returncode, monotonic()-started
        finally:
            if process.poll() is None:
                os.killpg(process.pid,signal.SIGTERM)
                try: process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid,signal.SIGKILL); process.wait()


def process_case(spec, args, manifest, io, stop, receipt_id):
    folder = args.root/'cases'/spec['name']
    old = io.read(folder/'state.json') if (folder/'state.json').exists() else {}
    attempt = old.get('attempt',0)+1
    folder.mkdir(parents=True,exist_ok=True)
    numerical_env=child_environment(args.threads_per_worker,folder/'parallel-cache')
    profile={k:numerical_env.get(k) for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS')}
    prior_context=io.read(folder/'execution-context.json') if (folder/'execution-context.json').exists() else {}
    profile_changed=prior_context.get('numerical_environment')!=profile
    if old.get('status') in ('error','timeout') or (getattr(args,'restart_evaluated',False) and profile_changed and (folder/'evaluated.json').exists()):
        archive = args.root/'failed'/spec['name']/str(old.get('attempt',1))
        archive.parent.mkdir(parents=True,exist_ok=True)
        folder.rename(archive); folder.mkdir()
        for name in ('small-input.json.gz','large-input.json.gz','input-rejections.json','inputs.json'):
            if (archive/name).exists(): shutil.copy2(archive/name,folder/name)
    io.write(folder/'execution-context.json',dict(label=io.LABEL,orchestration=receipt_id,numerical_environment=profile,
        numerical_cohort_note='Numerical thread settings can change optimization trajectories. Each new result is independently replayed with these same settings. Completed historical cases remain unchanged.'))
    cache = folder/'parallel-cache'
    cache.mkdir(exist_ok=True)
    env = child_environment(args.threads_per_worker,cache)
    wall = {}
    try:
        for phase in ('prepare','evaluate','replay'):
            if stop.is_set(): raise Cancelled()
            if phase=='evaluate' and (folder/'evaluated.json').exists():
                io.verify_files(folder,io.read(folder/'evaluated.json')['files']); continue
            io.write(folder/'state.json',dict(status='running',attempt=attempt,phase=phase,orchestration=receipt_id))
            log_path = folder/f'{phase}.log'
            code, elapsed = run_child([sys.executable,'-m','scripts.corner_template_case',str(args.root),spec['name'],phase],
                args.frozen,env,log_path,manifest['timeout_seconds'],stop)
            wall[phase] = elapsed
            if code:
                tail=log_path.read_text()[-6000:]
                fatal=any(marker in tail for marker in ('CHECKPOINT_MISMATCH:','FileNotFoundError:','ModuleNotFoundError:'))
                raise WorkerFailure(phase,f'worker exited {code}; see {log_path.name}',fatal)
        # Workers write the exact same outputs and independent replay receipt as
        # the serial workflow. Only these completed files are admitted.
        if not io.read(folder/'replay.json').get('exact'): raise WorkerFailure('replay','Missing exact replay receipt',True)
        files=[folder/'inputs.json',folder/'evaluated.json',folder/'replay.json',folder/'execution-context.json']
        files += [folder/name for name in io.read(folder/'inputs.json')['files']]
        files += [folder/name for name in io.read(folder/'evaluated.json')['files']]
        io.seal(folder,'complete.json',files,replay_exact=True)
        state=dict(status='verified',attempt=attempt,worker_wall_seconds=wall,orchestration=receipt_id)
    except Cancelled:
        state=dict(status='interrupted',attempt=attempt,orchestration=receipt_id)
    except subprocess.TimeoutExpired as error:
        state=dict(status='timeout',attempt=attempt,error=str(error),orchestration=receipt_id)
    except Exception as error:
        state=dict(status='error',attempt=attempt,error=str(error),orchestration=receipt_id)
        if not isinstance(error,WorkerFailure) or error.fatal:
            state['fatal_runtime_error']=True
            stop.set()
    finally:
        # This is a disposable cache created only by this coordinator; it is
        # neither a source input nor molecular evidence. Workers are stopped.
        shutil.rmtree(cache)
    io.write(folder/'state.json',state)
    return spec['name'],state


def coordinate(args, manifest, io, serial):
    stop=threading.Event()
    previous={sig:signal.signal(sig,lambda *_:stop.set()) for sig in (signal.SIGINT,signal.SIGTERM)}
    run_id=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
    records=args.root/'orchestrations'/run_id;records.mkdir(parents=True)
    source=Path(__file__);shutil.copy2(source,records/source.name)
    io.write(records/'manifest.json',dict(schema='nadoc.corner-parallel-orchestration.v1',label=io.LABEL,
        coordinator_sha256=io.sha(source),campaign_manifest_sha256=io.sha(args.root/'manifest.json'),
        frozen=str(args.frozen),workers=args.workers,threads_per_worker=args.threads_per_worker,
        recipe='Distinct cases, unchanged frozen workers, fresh-process full replay per case, single coordinator for checkpoints/catalog. Disposable per-case display caches. No changed fitting/search/geometry gates.',
        python=sys.version,command=sys.argv,only=args.only,limit=args.limit,restart_evaluated=args.restart_evaluated,
        inherited_thread_environment={k:os.environ.get(k) for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS')}))
    outcomes=[];started=monotonic(); pending=[];active={};fatal=False
    try:
        print('Verifying existing checkpoints before scheduling; Ctrl+C preserves them.',flush=True)
        cached_rows={r['name']:r for r in io.read(args.root/'summary.json')['rows']} if (args.root/'summary.json').exists() else {}
        refresh=set()
        last_check_progress=monotonic()
        for number,spec in enumerate(manifest['cases']):
            if monotonic()-last_check_progress>=30:
                print(f'Checkpoint verification: {number}/{len(manifest["cases"])} checked.',flush=True)
                last_check_progress=monotonic()
            if stop.is_set(): break
            if args.only and spec['name'] not in args.only:continue
            folder=args.root/'cases'/spec['name']
            if io.completed(folder):
                if cached_rows.get(spec['name'],{}).get('status')!='verified': refresh.add(spec['name'])
                continue
            state=io.read(folder/'state.json') if (folder/'state.json').exists() else {}
            if state.get('status') in ('error','timeout') and not args.retry_failed:continue
            pending.append(spec)
            if args.limit and len(pending)>=args.limit:break
            if number%100==0:print(f'Checked {number+1}/{len(manifest["cases"])} cases',flush=True)
        if refresh: serial.summarize(args.root,changed=refresh)
        print(f'{len(pending)} cases scheduled; {args.workers} workers; numerical threads: {args.threads_per_worker or "original runtime settings"}.',flush=True)
        iterator=iter(pending);exhausted=False;last_progress=0
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            while active or not exhausted:
                while not stop.is_set() and not exhausted and len(active)<args.workers:
                    if shutil.disk_usage(args.root).free < manifest['min_free_gib']*1024**3:
                        print('LOW_DISK: stopping with checkpoints preserved.',flush=True);stop.set();fatal=True;break
                    spec=next(iterator,None)
                    if spec is None:exhausted=True;break
                    active[pool.submit(process_case,spec,args,manifest,io,stop,run_id)]=spec['name']
                if stop.is_set():exhausted=True
                if not active:break
                done,_=wait(active,timeout=1,return_when=FIRST_COMPLETED)
                changed=set()
                for future in done:
                    name=active.pop(future)
                    try:
                        _,state=future.result()
                    except Exception as error:
                        stop.set();fatal=True
                        state=dict(status='error',error=str(error))
                    fatal = fatal or state.get('fatal_runtime_error',False)
                    outcomes.append(dict(case=name,**state));changed.add(name)
                    print(f'{name}: {state["status"]}',flush=True)
                if changed:
                    # The only writer of aggregate files. Cache unchanged rows;
                    # newly completed cases undergo the original hash checks.
                    serial.summarize(args.root,changed=changed)
                    io.write(records/'progress.json',dict(outcomes=outcomes,elapsed_seconds=monotonic()-started))
                if monotonic()-last_progress>=30:
                    phases={name:io.read(args.root/'cases'/name/'state.json') if (args.root/'cases'/name/'state.json').exists() else {} for name in active.values()}
                    print(f'Elapsed {(monotonic()-started)/60:.1f} min; completed {len(outcomes)}/{len(pending)}; active '+json.dumps({k:v.get('phase',v.get('status','starting')) for k,v in phases.items()}),flush=True)
                    last_progress=monotonic()
        io.write(records/'completion.json',dict(outcomes=outcomes,elapsed_seconds=monotonic()-started,
            interrupted=stop.is_set(),all_scheduled_processed=len(outcomes)==len(pending)))
        # Existing checkpoints were checked at entry; every new completion was
        # checked on admission. Avoid rereading the entire archive at exit.
        serial.summarize(args.root,changed=set())
        return 130 if stop.is_set() and not fatal else 1 if fatal or any(o['status'] in ('error','timeout') for o in outcomes) else 0
    finally:
        for sig,handler in previous.items():signal.signal(sig,handler)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frozen',type=Path,required=True);parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--workers',type=int,default=4);parser.add_argument('--threads-per-worker',type=int,default=0,help='0 preserves the original numerical runtime; nonzero requires separate qualification')
    parser.add_argument('--restart-evaluated',action='store_true',help='Archive unfinished evaluated states before recomputing under a new numerical configuration')
    parser.add_argument('--retry-failed',action='store_true');parser.add_argument('--only',nargs='+');parser.add_argument('--limit',type=int)
    args=parser.parse_args();args.root=args.root.resolve();args.frozen=args.frozen.resolve()
    if not __debug__:parser.error('Python -O disables required verification')
    if not 1<=args.workers<=4 or not 0<=args.threads_per_worker<=2:parser.error('Use 1–4 workers; threads=0 inherits the original runtime')
    if args.limit is not None and args.limit<1:parser.error('Limit must be positive')
    if os.environ.get('NADOC_VALIDATION_SCOPE')!='1':parser.error('Launch through scripts/validation_guard.sh')
    sys.path.insert(0,str(args.frozen))
    from experiments import corner_campaign_io as io
    from scripts import run_corner_template_campaign as serial
    if not Path(serial.__file__).resolve().is_relative_to(args.frozen):raise RuntimeError('Frozen module resolution failed')
    manifest=io.read(args.root/'manifest.json')
    if manifest['status']!='ready':raise ValueError('Incomplete campaign initialization')
    io.verify_files(args.frozen,manifest['implementation']);io.verify_files(args.root,manifest['inputs'])
    supplemental=args.frozen/'isolation-receipt.json'
    if supplemental.exists():
        receipt=io.read(supplemental)
        for section in ('supplemental_sequence_assets','supplemental_runtime_assets'):
            io.verify_files(args.frozen,receipt.get(section,{}).get('files',{}))
    from importlib.metadata import distributions
    if sys.version!=manifest['runtime']['python'] or sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())!=manifest['runtime']['packages']:
        raise ValueError('Runtime/dependency mismatch')
    names=[s['name'] for s in manifest['cases']]
    if len(names)!=len(set(names)):raise ValueError('Duplicate case names would assign the same case to multiple workers')
    if args.only and not set(args.only)<=set(names):raise ValueError('Unknown case selection')
    # Lock BEFORE any shared campaign mutation. A serial or parallel coordinator
    # cannot accidentally run on the same campaign concurrently.
    with (args.root/'campaign.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        raise SystemExit(coordinate(args,manifest,io,serial))


if __name__=='__main__':main()
