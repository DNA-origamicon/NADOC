"""Cluster lifecycle for oxDNA; local runners never adopt a remote job.

Saved cluster identity owns every request. Reconciliation is bounded and downloads
into staging before publishing terminal state, preserving the input/provenance files.
"""
from __future__ import annotations

import asyncio
import re
import shlex
import shutil
import tarfile
import tempfile
import threading
import time
from pathlib import Path

from backend.core.cluster_sessions import manager_for_job
from backend.core.oxdna_job import OxdnaJob, OxdnaStatus

_LOCK = threading.RLock()
_ACTIVE = set()
_LAST = {}


def schedule(job, workspace, action):
    key = (str(Path(workspace).resolve()), job.job_id)
    with _LOCK:
        if key in _ACTIVE:
            return
        _ACTIVE.add(key)
        if action is submit:
            # Publish only after registering ownership, under the polling lock.
            try:
                job.remote_state = {**(job.remote_state or {}), "submission_in_progress": True}
                job.remote_state.pop("last_error", None)
                job.error = None
                job.status = OxdnaStatus.preparing
                job.save(workspace)
            except BaseException:
                _ACTIVE.discard(key)
                raise
    def work():
        try:
            current = OxdnaJob.load(job.job_id, workspace)
            asyncio.run(action(current, workspace, manager_for_job(current)))
        except Exception as exc:
            current = OxdnaJob.load(job.job_id, workspace)
            current.remote_state = {**(current.remote_state or {}), 'last_error': str(exc)}
            if action is submit and not current.slurm_job_id and not current.remote_state.get('submission_uncertain'):
                from backend.core.oxdna_job_workflow import submission_failed
                submission_failed(current, exc)
            current.save(workspace)
        finally:
            with _LOCK:
                _ACTIVE.discard(key)
                _LAST[key] = time.monotonic()
    try:
        threading.Thread(target=work, daemon=True, name=f'oxdna-cluster-{job.job_id}').start()
    except BaseException:
        with _LOCK:
            _ACTIVE.discard(key)
        raise


def start(job, workspace, specs):
    if job.execution_target == 'runpod':
        from backend.core.oxdna_remote import start_runpod
        start_runpod(job, workspace, specs)
        return
    if job.execution_target != 'alpine':
        raise ValueError('Unknown execution target')
    if job.slurm_job_id or (job.remote_state or {}).get('submission_uncertain'):
        raise ValueError('This cluster job has a submission receipt. Copy it to start a new run.')
    schedule(job, workspace, submit)


async def submit(job, workspace, conn):
    from backend.core.oxdna_remote import submit_alpine
    from backend.core.oxdna_runner import load_stage_specs
    await submit_alpine(job, workspace, load_stage_specs(job.job_dir(workspace)))


def reconcile(job, workspace):
    import os
    if os.environ.get('NADOC_DISABLE_MD_SUPERVISOR') == '1':
        return
    state = job.remote_state or {}
    if job.status == OxdnaStatus.preparing and state.get('submission_in_progress') and not job.slurm_job_id and not state.get('submission_uncertain'):
        from backend.core.oxdna_remote import _SUBMITTING
        key = (str(Path(workspace).resolve()), job.job_id)
        from backend.core import simulation_runtime
        with _LOCK:
            if key in _ACTIVE or key in _SUBMITTING or simulation_runtime.is_owned(job.job_dir(workspace)):
                return
            # The caller may have read this manifest while the worker was active.
            # Re-read after checking ownership; never write its stale snapshot back.
            current = OxdnaJob.load(job.job_id, workspace)
            latest = current.remote_state or {}
            if (current.status != OxdnaStatus.preparing
                    or not latest.get('submission_in_progress')
                    or current.slurm_job_id or latest.get('submission_uncertain')):
                return
            from backend.core.oxdna_job_workflow import submission_failed
            submission_failed(current, 'Cluster preparation was interrupted before submission')
            current.save(workspace)
        return
    if (job.slurm_job_id or state.get('submission_uncertain')) and not state.get('results_collected'):
        key = (str(Path(workspace).resolve()), job.job_id)
        if time.monotonic() - _LAST.get(key, 0) > 15:
            schedule(job, workspace, refresh)


async def cancel(job, workspace, conn):
    if not conn.is_connected():
        raise ValueError(f'Reconnect to {(job.cluster_name or "alpine").title()} to stop this job')
    if not job.slurm_job_id:
        raise ValueError('Wait for the scheduler submission receipt before stopping')
    result = await conn.run(f'scancel {int(job.slurm_job_id)}', timeout=20)
    if result.rc:
        raise RuntimeError(result.stderr or 'Cancellation failed')
    job.remote_state = {**(job.remote_state or {}), 'cancel_requested': True}
    job.save(workspace)


async def refresh(job, workspace, conn):
    if not conn.is_connected():
        return
    state = dict(job.remote_state or {})
    remote = job.remote_scratch_dir
    if not remote:
        return
    q = shlex.quote
    if not job.slurm_job_id and state.get('submission_uncertain'):
        receipt = await conn.run(f'cat {q(remote + "/submission.id")}', timeout=20)
        match = re.search(r'Submitted batch job (\d+)', receipt.stdout or '')
        if not match:
            raise RuntimeError('Submission receipt unresolved; inspect the selected cluster before retrying')
        job.slurm_job_id = match.group(1)
        state['submission_uncertain'] = False
        job.remote_state = state
        job.save(workspace)
    jid = str(int(job.slurm_job_id))
    result = await conn.run(f'sacct -X -n -P -j {jid} -o JobID,State,ExitCode', timeout=20)
    if result.rc:
        raise RuntimeError(result.stderr or 'Scheduler query failed')
    row = next((line.split('|') for line in result.stdout.splitlines() if line.startswith(jid + '|')), None)
    if not row:
        return
    status = row[1].split()[0].rstrip('+')
    state.update(scheduler_state=status, last_error=None)
    job.remote_state = state
    if status in {'PENDING', 'RUNNING', 'CONFIGURING', 'COMPLETING', 'SUSPENDED', 'REQUEUED'}:
        job.status = OxdnaStatus.queued if status == 'PENDING' else OxdnaStatus.running
        evidence = await conn.run(f'cat {q(remote + "/nadoc_status")}', timeout=20)
        marker = evidence.stdout.strip()
        if marker.startswith('stage:'):
            stage_name = marker.split(':', 1)[1]
            names = [stage.name for stage in job.stages]
            if stage_name in names:
                index = names.index(stage_name)
                job.current_stage_idx = index
                for i, stage in enumerate(job.stages):
                    stage.status = 'done' if i < index else 'running' if i == index else 'pending'
        job.save(workspace)
        return
    state['downloading'] = True
    job.save(workspace)
    # Whitelist output files. Never replace job identity, recorded preparation, or input state.
    packed = await conn.run(f"cd {q(remote)} && find . -type f \\( -name '*.dat' -o -name '*.log' -o -name 'slurm_*.out' -o -name nadoc_status \\) ! -path './conf.dat' ! -path './topology.dat' -print0 | tar --null -T - -czf nadoc-results.tar.gz", timeout=900)
    if packed.rc:
        raise RuntimeError(packed.stderr or 'Could not package cluster outputs')
    with tempfile.TemporaryDirectory(prefix='.cluster-results-', dir=job.job_dir(workspace)) as tmp:
        archive = Path(tmp) / 'results.tar.gz'
        await conn.sftp_get(remote + '/nadoc-results.tar.gz', str(archive))
        staging = Path(tmp) / 'files'
        with tarfile.open(archive) as tar:
            members = tar.getmembers()
            if any(not m.isfile() or Path(m.name).is_absolute() or '..' in Path(m.name).parts for m in members):
                raise ValueError('Unsafe cluster result archive')
            if sum(m.size for m in members) * 2 > shutil.disk_usage(tmp).free:
                raise RuntimeError('Insufficient disk space for cluster results')
            tar.extractall(staging, filter='data')
        marker = staging / 'nadoc_status'
        success = status == 'COMPLETED' and row[2] == '0:0' and marker.exists() and marker.read_text().strip() == 'completed'
        for stage in job.stages:
            success = success and (staging / stage.name / 'last_conf.dat').is_file()
        for source in staging.rglob('*'):
            if source.is_file():
                dest = job.job_dir(workspace) / source.relative_to(staging)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, dest)
    job.status = OxdnaStatus.completed if success else OxdnaStatus.stopped if status.startswith('CANCELLED') else OxdnaStatus.failed
    job.error = None if success else f'{(job.cluster_name or "alpine").title()} {status} ({row[2]})'
    for stage in job.stages:
        if success:
            stage.status = 'done'
    state.update(results_collected=True, downloading=False)
    job.remote_state = state
    job.save(workspace)
