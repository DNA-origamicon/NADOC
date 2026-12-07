"""Event-driven campaign wakes at measured expected completion increments."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiments.cpd_published_comparator.completion_events import CompletionEvents
from scripts.benchmark_hc_join_full_panel import dump


def watch(folder, codex, thread, expected_seconds):
    token=uuid.uuid4().hex;started=time.time()
    receipt=dict(state='armed',token=token,thread=thread,pid=os.getpid(),armed_at=started,
        expected_seconds=expected_seconds,deadlines={str(p):started+expected_seconds*p/100 for p in (10,25,50,75,100)},
        notifications=[],delivery='Await matching originating-agent acknowledgment; queue acceptance alone is not delivery')
    dump(folder/'watcher.json',receipt)
    events=CompletionEvents(folder)
    pending=[10,25,50,75,100]
    terminal_sent=False
    watched_pid=None
    process_exited=False
    try:
        while True:
            status=json.loads((folder/'status.json').read_text()) if (folder/'status.json').exists() else {}
            if status.get('pid') and watched_pid is None:
                watched_pid=status['pid']
                try: events.pidfd=os.pidfd_open(watched_pid)
                except ProcessLookupError: process_exited=True
            if process_exited and status.get('state') not in ('complete','failed'):
                status={**status,'state':'failed','watcher_error':'Runner exited without terminal status'}
            terminal=status.get('state') in ('complete','failed')
            now=time.time();due=[p for p in pending if now>=receipt['deadlines'][str(p)]]
            if terminal or due:
                kind='terminal-'+status['state'] if terminal else 'expected-'+str(max(due))+'-percent'
                message=(f'HC Join panel timer/event {kind}. Token {token}. Evidence folder: {folder}. '
                    f'Exact status: {json.dumps(status)}. Read current evidence once, write acknowledgment '
                    f'to watcher-ack-{kind}.json with this token, report results and continue the authorized HC Join/Corner work. '
                    'Queue acceptance is not delivery; no periodic polling. Preserve original task and pending isolated piercing repair.')
                sent=subprocess.run([codex,'queue','--thread',thread,'--message',message],capture_output=True,text=True)
                receipt['notifications'].append(dict(kind=kind,at=now,returncode=sent.returncode,
                    stdout=sent.stdout,stderr=sent.stderr,status=status))
                receipt['state']='queued' if sent.returncode==0 else 'queue-failed'
                dump(folder/'watcher.json',receipt)
                pending=[p for p in pending if p not in due]
                if terminal:
                    terminal_sent=True;break
                if not pending and 150 not in due:
                    # One explicit overdue wake, then await completion events only.
                    pending=[150];receipt['deadlines']['150']=started+expected_seconds+max(expected_seconds*.5,300)
            timeout=max(0,receipt['deadlines'][str(pending[0])]-time.time()) if pending else None
            if 'process_exit' in events.wait(timeout): process_exited=True
    finally:
        events.close()
        receipt['terminal_sent']=terminal_sent;dump(folder/'watcher.json',receipt)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path);p.add_argument('--codex',required=True)
    p.add_argument('--thread',required=True);p.add_argument('--expected-seconds',required=True,type=float)
    a=p.parse_args();watch(a.folder.resolve(),a.codex,a.thread,a.expected_seconds)
