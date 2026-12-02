"""Nested dedicated-renderer jobs inside a backend local video worker.

A backend local export runs its own private API whose workspace lives under the
outer job directory. In dedicated mode that private API owns one inner
``source='dedicated'`` job: the prepared graphics package plus its native PNG
checkpoints. The outer owner uses these helpers to

* stop the inner native renderer when the outer job is cancelled (it runs in its
  own session, so killing the worker's process group does not reach it);
* keep a prepared package across interruptions so a retry resumes rendering
  instead of repeating the browser preparation.
"""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import time


def inner_root(job_dir: Path) -> Path:
    return Path(job_dir)/'workspace'/'.video_jobs'


def retained_root(job_dir: Path) -> Path:
    return Path(job_dir)/'native'


def _jobs(root: Path):
    for receipt in sorted(Path(root).glob('*/job.json')):
        try:
            yield receipt.parent, json.loads(receipt.read_text())
        except (OSError, ValueError):
            continue


def stop(job_dir: Path, timeout: float = 60.0, owner_alive=None) -> list[str]:
    """Request cancellation of every inner job and wait for live owners to exit."""
    if owner_alive is None:
        from backend.video.recovery import owner_alive
    stopped = []
    for folder, job in _jobs(inner_root(job_dir)):
        if job.get('status') in ('completed', 'cancelled', 'failed'):
            continue
        (folder/'cancel').touch()
        stopped.append(job.get('id', folder.name))
    deadline = time.monotonic()+timeout
    while time.monotonic() < deadline:
        live = [job for _, job in _jobs(inner_root(job_dir)) if job.get('owner_pid') and owner_alive(job)]
        if not live:
            break
        time.sleep(.25)
    return stopped


def resumable(root: Path) -> bool:
    """A prepared package (manifest + assets) exists and the video is unfinished."""
    return any(job.get('package_ready') and job.get('status') != 'completed'
               and (folder/'package'/'manifest.json').is_file() for folder, job in _jobs(root))


def retain(job_dir: Path) -> bool:
    """Move a resumable inner package out of the disposable private workspace."""
    source, target = inner_root(job_dir), retained_root(job_dir)
    if not source.is_dir() or not resumable(source):
        return False
    shutil.rmtree(target, ignore_errors=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(target))
    # Unprepared siblings (an interrupted re-preparation) cannot be resumed.
    for folder, job in _jobs(target):
        if not job.get('package_ready'):
            shutil.rmtree(folder, ignore_errors=True)
    return True


def restore(job_dir: Path) -> bool:
    """Put a retained package back where the private API will find it."""
    source, target = retained_root(job_dir), inner_root(job_dir)
    if not source.is_dir():
        return False
    if target.exists():
        shutil.rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(target))
    for folder, _ in _jobs(target):
        (folder/'cancel').unlink(missing_ok=True)
    return True


def discard(job_dir: Path) -> None:
    shutil.rmtree(retained_root(job_dir), ignore_errors=True)
