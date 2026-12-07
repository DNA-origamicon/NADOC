"""Re-evaluate the recorded HC panel with authorized, memory-aware concurrency.

Run under corner_stress_resource_guard.sh. Numerical worker code is unchanged.
Existing outcomes are retained, including unsuccessful scientific outcomes.
"""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from collections import Counter
from dataclasses import dataclass
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time

import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.benchmark_hc_join_full_panel import dump, panel
from scripts.run_deformation_history_e2e import storage_parent

GIB = 1024**3
MIB = 1024**2


def admission(available, scope_current, worker_rss, reservation, pressure,
              budget=22*GIB, host_reserve=4*GIB):
    """Reserve each starting/running worker's not-yet-resident future peak."""
    future = sum(max(0, reservation-rss) for rss in worker_rss)
    reasons = []
    if pressure >= 1:
        reasons.append('memory-pressure')
    if scope_current + future + reservation > budget:
        reasons.append('scope-reservation')
    if available - future - reservation < host_reserve:
        reasons.append('host-reserve')
    return not reasons, reasons, future


def pressure(path):
    line = next(r for r in path.read_text().splitlines() if r.startswith('full '))
    return float(dict(item.split('=') for item in line.split()[1:])['avg10'])


def scope_path():
    relative = next(r[3:] for r in Path('/proc/self/cgroup').read_text().splitlines()
                    if r.startswith('0::'))
    return Path('/sys/fs/cgroup') / relative.lstrip('/')


@dataclass
class Running:
    branch: str
    case: dict
    pid: int | None = None
    admitted_concurrency: int = 0
    max_observed_concurrency: int = 0


def one(folder, record, run_id, worker_script):
    dest = folder/record.branch/record.case['id']
    started = time.time()
    with tempfile.TemporaryDirectory(prefix='nadoc-hc-grid-', dir=storage_parent()) as scratch:
        env = {**os.environ, 'NADOC_WORKSPACE': scratch+'/workspace',
               'NADOC_DISPLAY_CACHE_DIR': scratch+'/cache', 'NADOC_DISABLE_SESSION_CACHE': '1',
               'NADOC_RUNPOD_AUTOCONNECT': '0', 'NADOC_SHARE_AUTOSTART': '0',
               'NADOC_CORNER_WORKER': '1', 'PYTHONDONTWRITEBYTECODE': '1',
               'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
               'OMP_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'}
        dump(dest/'inventory.json', dict(scratch=scratch, cleanup='TemporaryDirectory finally',
             concurrency='Adaptive case concurrency; one BLAS/OpenMP thread per case',
             resource_revision=run_id))
        with (dest/'worker.log').open('w') as log:
            process = subprocess.Popen([sys.executable,
                str(ROOT/worker_script), '--worker', str(dest)],
                cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
            record.pid = process.pid
            dump(dest/'process.json', dict(pid=process.pid, started_at=started,
                 resource_revision=run_id, admitted_concurrency=record.admitted_concurrency))
            rc = process.wait()
        if not (dest/'result.json').exists():
            dump(dest/'result.json', dict(case=record.case, branch=record.branch,
                 status='worker-failed', returncode=rc))
    dump(dest/'cleanup.json', dict(scratch_removed=not Path(scratch).exists()))
    result = json.loads((dest/'result.json').read_text())
    result.update(process_wall_seconds=time.time()-started,
                  benchmark_concurrency='Adaptive parallel panel; not solo latency',
                  resource_revision=run_id, admitted_concurrency=record.admitted_concurrency,
                  max_observed_concurrency=record.max_observed_concurrency)
    dump(dest/'result.json', result)
    return result


def run(folder, workers, codex, revision_name='acceleration-v1',
        worker_script='scripts/benchmark_hc_join_full_panel.py'):
    assert os.environ.get('NADOC_VALIDATION_SCOPE') == '1', 'Run under shared resource guard'
    revision = folder/revision_name
    recipe = json.loads((folder/'recipe.json').read_text())
    started = time.time()
    pending = []
    counts = Counter()
    completed = 0
    durations = []
    for branch in ('expanded', 'native'):
        for case in panel():
            dest = folder/branch/case['id']
            assert (dest/'case.json').exists(), 'Prepared campaign required'
            result = dest/'result.json'
            if result.exists():
                r = json.loads(result.read_text())
                counts[r['status']] += 1
                completed += 1
                if r['status'] == 'reevaluated' and r.get('process_wall_seconds'):
                    durations.append(r['process_wall_seconds'])
            else:
                pending.append((branch, case))
    original_completed = completed
    original_pending = len(pending)
    # Conservative prediction, revised concurrency is never called solo speedup.
    durations.sort()
    per_case = durations[int(.75*(len(durations)-1))] if durations else 150
    expected = max(600, per_case * original_pending / min(workers, 14) * 1.5)
    scope = scope_path()
    assert (scope/'memory.max').read_text().strip() != 'max', 'Emergency scope bound required'
    assert 23*GIB <= int((scope/'memory.max').read_text()) <= 24*GIB
    reservation = max(1152*MIB, max((json.loads(p.read_text()).get('peak_rss_mib',0)*MIB*1.15 for p in folder.glob('*/*/result.json') if not json.loads(p.read_text()).get('historical_only')), default=0))
    active = {}
    drain = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: drain.set())
    signal.signal(signal.SIGTERM, lambda *_: drain.set())
    status = dict(state='running', pid=os.getpid(), total=2100, completed=completed,
                  started_at=started, campaign=str(folder), numerical_workers=workers,
                  resumed_completed=completed, reserved_mib_per_worker=1152,
                  admission_ceiling_mib=22*1024, host_reserve_mib=4096,
                  execution='Mixed concurrency: prior solo/four-worker evidence retained; adaptive run separately labeled',
                  resource_revision=revision.name, expected_remaining_seconds=expected,
                  cgroup=str(scope))

    def save():
        status.update(completed=completed, counts=dict(counts), remaining=len(pending),
                      active=[[r.branch, r.case['id']] for r in active.values()],
                      elapsed_seconds=time.time()-started, completed_this_revision=completed-original_completed)
        dump(folder/'status.json', status)
        dump(revision/'status.json', status)

    save()
    watcher = subprocess.Popen([sys.executable, str(ROOT/'scripts/watch_hc_join_panel.py'),
        str(revision), '--codex', codex, '--thread', recipe['origin_thread'],
        '--expected-seconds', str(expected)], cwd=ROOT,
        stdout=(revision/'watcher.log').open('w'), stderr=subprocess.STDOUT)
    dump(revision/'process.json', dict(pid=os.getpid(), watcher_pid=watcher.pid,
         started_at=started, original_pending=original_pending, expected_remaining_seconds=expected,
         estimate='Prior successful case p75 × remaining / min(thread ceiling,14) × 1.5; adaptive-run elapsed time',
         command=sys.argv, cgroup=str(scope)))
    maximum = 0
    try:
        with (revision/'telemetry.jsonl').open('a', buffering=1) as telemetry:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                while pending or active:
                    # Staged startup; thereafter resource reservations set the actual maximum.
                    ramp_limit = min(workers, 8 + 4*int((time.time()-started)//30))
                    sample = {}
                    while pending and len(active) < ramp_limit and not drain.is_set():
                        rss = []
                        for record in active.values():
                            try:
                                proc = psutil.Process(record.pid) if record.pid else None
                                rss.append(sum(p.memory_info().rss for p in [proc, *proc.children(recursive=True)])
                                           if proc else 0)
                            except psutil.NoSuchProcess:
                                rss.append(0)
                        available = psutil.virtual_memory().available
                        current = int((scope/'memory.current').read_text())
                        psi = max(pressure(scope/'memory.pressure'), pressure(Path('/proc/pressure/memory')))
                        allowed, reasons, future = admission(available, current, rss, reservation, psi)
                        sample = dict(available_mib=available/MIB, scope_mib=current/MIB,
                                      future_reserved_mib=future/MIB, memory_full_psi=psi,
                                      admission_paused=reasons)
                        if not allowed:
                            break
                        branch, case = pending.pop(0)
                        record = Running(branch, case, admitted_concurrency=len(active)+1)
                        active[pool.submit(one, folder, record, revision.name, worker_script)] = record
                        maximum = max(maximum, len(active))
                        for running in active.values():
                            running.max_observed_concurrency = max(running.max_observed_concurrency, len(active))
                    status.update(ramp_limit=ramp_limit, maximum_workers_observed=maximum,
                                  resources=sample, draining=drain.is_set())
                    save()
                    telemetry.write(json.dumps(dict(at=time.time(), completed=completed,
                        active=len(active), ramp_limit=ramp_limit, **sample))+'\n')
                    if drain.is_set() and not active:
                        break
                    if not active:
                        # Only the resource supervisor waits; no model-side periodic polling.
                        drain.wait(5)
                        continue
                    done, _ = wait(active, timeout=5, return_when=FIRST_COMPLETED)
                    for future in done:
                        record = active.pop(future)
                        result = future.result()
                        completed += 1
                        counts[result['status']] += 1
                        if 'Source changed after campaign was pinned' in result.get('error',''): drain.set()
                        peak = result.get('peak_rss_mib', 0)*MIB
                        reservation = max(reservation, int(peak*1.12))
                        status['reserved_mib_per_worker'] = reservation/MIB
                        print(json.dumps(dict(completed=completed, branch=record.branch,
                            case=record.case['id'], status=result['status'],
                            active=len(active), process_seconds=result['process_wall_seconds'])), flush=True)
        status['state'] = 'complete' if not pending else 'failed'
        if pending:
            status['error'] = 'Administrative graceful drain; completed results retained for resume'
    except BaseException as exc:
        status.update(state='failed', error=repr(exc))
        raise
    finally:
        save()
        from scripts.report_hc_clash_reevaluation import report
        report(folder)
        watcher.wait(timeout=60)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--workers', type=int, default=psutil.cpu_count())
    p.add_argument('--codex', required=True)
    p.add_argument('--revision', default='acceleration-v1')
    p.add_argument('--worker-script', default='scripts/reevaluate_hc_clashes.py')
    args = p.parse_args()
    if not 1 <= args.workers <= psutil.cpu_count():
        p.error('Worker ceiling must be between one and available hardware threads')
    run(args.output.resolve(), args.workers, args.codex, args.revision, args.worker_script)
