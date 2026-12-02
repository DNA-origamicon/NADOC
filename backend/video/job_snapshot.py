"""Read-only simulation inputs for an isolated video worker.

The worker runs its own API against a private workspace. Animation keyframes may
replay oxDNA or NAMD trajectories that live in the user's workspace (or in an
archive folder). This module reproduces exactly those job folders, plus their
parent chain, inside the private workspace so that nothing the worker's API does
can reach the originals:

* small files are copied (job receipts, caches and display bundles may be
  rewritten by readers);
* large immutable trajectory outputs are hard-linked when possible, otherwise
  symlinked. Readers never rewrite them, and the copy cost of multi-GB
  trajectories would otherwise dominate the export.
* ``job.json`` is rewritten so an archived job resolves to the snapshot, never to
  its real archive folder.

No molecular document, topology or simulation result is changed.
"""
from __future__ import annotations

import errno
import json
import os
from pathlib import Path
import re
import shutil

# Simulation outputs that readers only ever read. Everything else is copied.
_LINKABLE = re.compile(r'^(trajectory.*\.dat|.*\.dcd|.*\.xtc|.*\.trr)$')
_ENGINES = {'oxdna': 'oxdna_jobs', 'namd': 'md_jobs'}
_JOB_ID = re.compile(r'^[A-Za-z0-9_.-]{1,128}$')


def trajectory_jobs(animation: dict) -> list[tuple[str, str]]:
    """Unique ``(engine, job_id)`` pairs referenced by trajectory keyframes."""
    seen = []
    for kf in animation.get('keyframes', []):
        job_id = kf.get('trajectory_job_id')
        if not job_id:
            continue
        engine = kf.get('trajectory_engine') or 'oxdna'
        if engine not in _ENGINES:
            raise ValueError(f'Unsupported trajectory engine {engine!r}')
        if not _JOB_ID.fullmatch(str(job_id)):
            raise ValueError('Invalid trajectory job identifier')
        if (engine, job_id) not in seen:
            seen.append((engine, job_id))
    return seen


def _load(engine: str, job_id: str, workspace: Path):
    if engine == 'oxdna':
        from backend.core.oxdna_job import OxdnaJob
        return OxdnaJob.load(job_id, workspace)
    from backend.core.md_job import MdJob
    return MdJob.load(job_id, workspace)


def _lineage(engine: str, job_id: str, workspace: Path) -> list[tuple[str, Path]]:
    """The job and every ancestor that still exists, child first."""
    chain, seen = [], set()
    current = job_id
    while current and current not in seen:
        seen.add(current)
        try:
            job = _load(engine, current, workspace)
        except (OSError, ValueError, KeyError) as exc:
            if current == job_id:
                raise ValueError(f'Trajectory job {job_id} is unavailable on this machine') from exc
            break  # A missing ancestor only limits lineage-scope playback.
        folder = Path(job.job_dir(workspace))
        if not folder.is_dir():
            if current == job_id:
                raise ValueError(f'Trajectory job {job_id} data folder is unavailable (archive drive disconnected?)')
            break
        chain.append((current, folder))
        current = getattr(job, 'parent_job_id', None)
    return chain


def _place(source: Path, target: Path) -> str:
    if _LINKABLE.match(source.name):
        try:
            os.link(source, target)
            return 'linked'
        except OSError as exc:
            if exc.errno not in (errno.EXDEV, errno.EPERM, errno.EMLINK, errno.ENOTSUP):
                raise
        target.symlink_to(source)
        return 'symlinked'
    shutil.copy2(source, target)
    return 'copied'


def snapshot_job(source: Path, destination: Path) -> dict:
    """Copy/link one job folder. Symlinks inside the source are not followed."""
    counts = {'copied': 0, 'linked': 0, 'symlinked': 0, 'bytes_copied': 0}
    for root, dirs, files in os.walk(source, followlinks=False):
        rel = Path(root).relative_to(source)
        (destination/rel).mkdir(parents=True, exist_ok=True)
        dirs[:] = [d for d in dirs if not (Path(root)/d).is_symlink()]
        for name in files:
            path = Path(root)/name
            if path.is_symlink() or not path.is_file():
                continue
            how = _place(path, destination/rel/name)
            counts[how] += 1
            if how == 'copied':
                counts['bytes_copied'] += path.stat().st_size
    receipt = destination/'job.json'
    if receipt.is_file():
        data = json.loads(receipt.read_text())
        # Resolve inside the private workspace; never the real archive folder.
        data['archived'] = False
        data['archive_path'] = None
        receipt.write_text(json.dumps(data, indent=2))
    return counts


def snapshot(animation: dict, workspace: Path, private_workspace: Path) -> list[dict]:
    """Snapshot every trajectory job (with ancestors) the animation replays."""
    workspace, private_workspace = Path(workspace), Path(private_workspace)
    if private_workspace.resolve() == workspace.resolve():
        raise ValueError('Snapshot destination must be a private workspace')
    receipts = []
    for engine, job_id in trajectory_jobs(animation):
        for current, folder in _lineage(engine, job_id, workspace):
            target = private_workspace/_ENGINES[engine]/current
            if target.exists():
                continue
            counts = snapshot_job(folder, target)
            receipts.append({'engine': engine, 'job_id': current, 'source': str(folder), **counts})
    return receipts
