"""Serialize piercing comparison and the full grid after the timing pilot.

Launch under validation_guard.sh. Completion/failure and predicted milestone
wakes go to the originating thread; this process never polls workers.
"""
import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
import uuid

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.benchmark_hc_join_full_panel import dump


def launch(folder, codex):
    recipe=json.loads((folder/'recipe.json').read_text())
    runtime=Path(recipe['runtime']);thread=recipe['origin_thread']
    env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1',
         'NUMEXPR_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'}
    def wake(kind, detail):
        token=uuid.uuid4().hex
        sent=subprocess.run([codex,'queue','--thread',thread,'--message',
            f'HC Join campaign {kind}. Token {token}. Folder {folder}. {detail} '
            f'Read the evidence and acknowledge this token in {kind}-ack.json; continue the authorized work.'],
            capture_output=True,text=True)
        dump(folder/(kind+'-wake.json'),dict(token=token,thread=thread,returncode=sent.returncode,
             stdout=sent.stdout,stderr=sent.stderr,at=time.time(),delivery='queued; unacknowledged'))
    try:
        pilot=[json.loads(f.read_text()) for f in (folder/'expanded').glob('*/result.json')]
        errors=[(r['case']['id'],r.get('error'),r.get('failed_stage')) for r in pilot
                if r['status'] in ('exception','worker-failed')]
        if not pilot or errors:
            raise RuntimeError('Timing pilot needs review before full admission: '+str(errors))
        durations=[r['wall_seconds'] for r in pilot if r['status']=='routed']
        if not durations: raise RuntimeError('No pilot completed the whole routing pipeline')
        per_case=max(durations)
        # 1,050 expanded trials + 210 supported native controls. Native rejects
        # at the other 840 combinations are cheap, explicit preflight records.
        expected=per_case*1260/4*1.25
        dump(folder/'launch.json',dict(state='piercing-comparison',pid=os.getpid(),
            origin_thread=thread,pilot_cases=len(pilot),pilot_complete_seconds=durations,
            expected_full_seconds=expected,estimate='Longest successful solo pilot × 1260 / four workers × 1.25 contention allowance; rejection-heavy angles can finish faster',
            code=str(runtime),wakes='10%,25%,50%,75%,100% of expected wall time plus completion/failure events'))
        with (folder/'hc2-piercing.log').open('w') as log:
            comparison=subprocess.run([sys.executable,str(runtime/'scripts/study_hc2_corner_piercing.py'),str(folder)],
                cwd=runtime,env=env,stdout=log,stderr=subprocess.STDOUT)
        wake('piercing-review',f'Isolated HC2 comparison exited {comparison.returncode}; inspect hc2-piercing/report.json and hc2-piercing.log. Production remains unchanged.')
        # The sweep is independent of success of the local repair experiment.
        dump(folder/'status.json',dict(state='starting-full',pid=os.getpid(),total=2100,completed=0))
        watcher=subprocess.Popen([sys.executable,str(runtime/'scripts/watch_hc_join_panel.py'),str(folder),
            '--codex',codex,'--thread',thread,'--expected-seconds',str(expected)],cwd=runtime,env=env,
            stdout=(folder/'watcher.log').open('w'),stderr=subprocess.STDOUT)
        with (folder/'full-panel.log').open('w') as log:
            command=[sys.executable,str(runtime/'scripts/run_hc_join_panel_parallel.py'),
                '--output',str(folder),'--workers','4']
            full=subprocess.Popen(command,cwd=runtime,env=env,stdout=log,stderr=subprocess.STDOUT)
            dump(folder/'full-process.json',dict(pid=full.pid,watcher_pid=watcher.pid,command=command,started_at=time.time()))
            rc=full.wait()
        if rc:
            status=json.loads((folder/'status.json').read_text())
            if status.get('state')!='failed': dump(folder/'status.json',{**status,'state':'failed','returncode':rc})
        watcher.wait(timeout=60)
    except BaseException as exc:
        dump(folder/'launch-failure.json',dict(error=str(exc),at=time.time()))
        wake('launch-failure',str(exc))
        raise


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path);p.add_argument('--codex',required=True)
    args=p.parse_args();launch(args.folder.resolve(),args.codex)
