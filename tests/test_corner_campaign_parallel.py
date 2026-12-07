"""Parallel scheduling must preserve numerical settings and resumable evidence."""
import os
from pathlib import Path
import subprocess
import sys
import threading
from types import SimpleNamespace

import pytest

from experiments import corner_campaign_io as io
from scripts import run_corner_campaign_parallel as parallel


def test_inherit_numerical_environment_and_isolate_cache(monkeypatch,tmp_path):
    monkeypatch.setenv('OPENBLAS_NUM_THREADS','12')
    monkeypatch.setenv('NADOC_DISPLAY_CACHE_DIR','user-cache')
    env=parallel.child_environment(0,tmp_path)
    assert env['OPENBLAS_NUM_THREADS']=='12'
    assert env['NADOC_DISPLAY_CACHE_DIR']==str(tmp_path)
    assert os.environ['NADOC_DISPLAY_CACHE_DIR']=='user-cache'
    assert parallel.child_environment(1,tmp_path)['OPENBLAS_NUM_THREADS']=='1'


def test_cancelled_case_resumes_at_replay_and_is_not_admitted_early(tmp_path,monkeypatch):
    args=SimpleNamespace(root=tmp_path,frozen=tmp_path,threads_per_worker=0)
    spec={'name':'example'};manifest={'timeout_seconds':5};calls=[]
    stop=threading.Event()
    def worker(command,cwd,env,log_path,timeout,event):
        phase=command[-1];calls.append(phase);folder=log_path.parent
        if phase=='prepare':io.seal(folder,'inputs.json',[])
        if phase=='evaluate':
            io.write(folder/'payload.json',{'test':True})
            io.seal(folder,'evaluated.json',[folder/'payload.json'])
            raise parallel.Cancelled()
        if phase=='replay':io.write(folder/'replay.json',{'exact':True})
        return 0,.1
    monkeypatch.setattr(parallel,'run_child',worker)
    _,state=parallel.process_case(spec,args,manifest,io,stop,'test')
    assert state['status']=='interrupted'
    folder=tmp_path/'cases/example'
    assert not (folder/'complete.json').exists()
    assert not (folder/'parallel-cache').exists()
    _,state=parallel.process_case(spec,args,manifest,io,stop,'test-resume')
    assert state['status']=='verified' and io.completed(folder)
    assert calls==['prepare','evaluate','prepare','replay']


def test_failed_replay_never_creates_completion(tmp_path,monkeypatch):
    args=SimpleNamespace(root=tmp_path,frozen=tmp_path,threads_per_worker=0)
    def worker(command,cwd,env,log_path,timeout,event):
        folder=log_path.parent;phase=command[-1]
        if phase=='prepare':io.seal(folder,'inputs.json',[])
        if phase=='evaluate':io.seal(folder,'evaluated.json',[])
        if phase=='replay':
            log_path.write_text('AssertionError: coordinates differ')
            return 1,.1
        return 0,.1
    monkeypatch.setattr(parallel,'run_child',worker)
    _,state=parallel.process_case({'name':'example'},args,{'timeout_seconds':5},io,threading.Event(),'test')
    assert state['status']=='error'
    assert not (tmp_path/'cases/example/complete.json').exists()


def test_timeout_kills_worker_process(tmp_path):
    pidfile=tmp_path/'pid'
    code=f'import os,time; from pathlib import Path; Path({str(pidfile)!r}).write_text(str(os.getpid())); time.sleep(30)'
    with pytest.raises(subprocess.TimeoutExpired):
        parallel.run_child([sys.executable,'-c',code],tmp_path,os.environ.copy(),tmp_path/'log',.5,threading.Event())
    assert pidfile.exists()
    assert not Path('/proc'/Path(pidfile.read_text())).exists()
