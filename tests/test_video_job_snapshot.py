"""Isolated read-only simulation inputs for backend video workers."""
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.video import job_snapshot


def _job(root: Path, job_id: str, parent=None, archived_at=None):
    folder = archived_at or root/'oxdna_jobs'/job_id
    (folder/'1_production'/'analysis_cache').mkdir(parents=True)
    (folder/'1_production'/'trajectory.dat').write_text('frames')
    (folder/'1_production'/'analysis_cache'/'rmsf.json').write_text('{}')
    (folder/'job.json').write_text(json.dumps({'job_id': job_id, 'parent_job_id': parent,
        'archived': bool(archived_at), 'archive_path': str(archived_at) if archived_at else None}))
    return folder


@pytest.fixture
def jobs(tmp_path, monkeypatch):
    workspace = tmp_path/'workspace'
    folders = {}
    def load(engine, job_id, ws):
        if job_id not in folders:
            raise FileNotFoundError(job_id)
        data = json.loads((folders[job_id]/'job.json').read_text())
        return SimpleNamespace(parent_job_id=data['parent_job_id'], job_dir=lambda _ws, f=folders[job_id]: f)
    monkeypatch.setattr(job_snapshot, '_load', load)
    return workspace, folders


def animation(*ids, engine='oxdna'):
    return {'keyframes': [{'trajectory_job_id': i, 'trajectory_engine': engine} for i in ids] + [{'trajectory_job_id': None}]}


def test_trajectory_jobs_are_unique_and_validated():
    assert job_snapshot.trajectory_jobs(animation('a', 'a', 'b')) == [('oxdna', 'a'), ('oxdna', 'b')]
    with pytest.raises(ValueError, match='engine'):
        job_snapshot.trajectory_jobs(animation('a', engine='lammps-x'))
    with pytest.raises(ValueError, match='identifier'):
        job_snapshot.trajectory_jobs(animation('../escape'))


def test_snapshot_links_trajectories_copies_receipts_and_includes_ancestors(jobs, tmp_path):
    workspace, folders = jobs
    folders['parent'] = _job(workspace, 'parent')
    folders['child'] = _job(workspace, 'child', parent='parent', archived_at=tmp_path/'archive'/'child')
    private = tmp_path/'private'
    receipts = job_snapshot.snapshot(animation('child'), workspace, private)
    assert [r['job_id'] for r in receipts] == ['child', 'parent']
    child = private/'oxdna_jobs'/'child'
    source_traj = folders['child']/'1_production'/'trajectory.dat'
    assert os.path.samefile(child/'1_production'/'trajectory.dat', source_traj)
    assert not os.path.samefile(child/'job.json', folders['child']/'job.json')
    snap = json.loads((child/'job.json').read_text())
    assert snap['archived'] is False and snap['archive_path'] is None
    # The original archived receipt is untouched.
    assert json.loads((folders['child']/'job.json').read_text())['archive_path'] == str(folders['child'])
    assert (private/'oxdna_jobs'/'parent'/'1_production'/'trajectory.dat').exists()


def test_worker_writes_to_copied_files_never_reach_the_source(jobs, tmp_path):
    workspace, folders = jobs
    folders['j'] = _job(workspace, 'j')
    private = tmp_path/'private'
    job_snapshot.snapshot(animation('j'), workspace, private)
    (private/'oxdna_jobs'/'j'/'1_production'/'analysis_cache'/'rmsf.json').write_text('rewritten')
    (private/'oxdna_jobs'/'j'/'job.json').write_text('rewritten')
    assert (folders['j']/'1_production'/'analysis_cache'/'rmsf.json').read_text() == '{}'
    assert 'rewritten' not in (folders['j']/'job.json').read_text()


def test_missing_ancestor_is_tolerated_but_missing_job_is_not(jobs, tmp_path):
    workspace, folders = jobs
    folders['orphan'] = _job(workspace, 'orphan', parent='deleted')
    assert [r['job_id'] for r in job_snapshot.snapshot(animation('orphan'), workspace, tmp_path/'p')] == ['orphan']
    with pytest.raises(ValueError, match='unavailable'):
        job_snapshot.snapshot(animation('absent'), workspace, tmp_path/'q')


def test_source_symlinks_are_not_followed_and_private_workspace_is_required(jobs, tmp_path):
    workspace, folders = jobs
    folders['s'] = _job(workspace, 's')
    outside = tmp_path/'secret.txt'
    outside.write_text('outside')
    (folders['s']/'link.txt').symlink_to(outside)
    private = tmp_path/'private'
    job_snapshot.snapshot(animation('s'), workspace, private)
    assert not (private/'oxdna_jobs'/'s'/'link.txt').exists()
    with pytest.raises(ValueError, match='private'):
        job_snapshot.snapshot(animation('s'), workspace, workspace)


def test_cross_device_trajectory_falls_back_to_symlink(jobs, tmp_path, monkeypatch):
    workspace, folders = jobs
    folders['x'] = _job(workspace, 'x')
    def cross_device(*_):
        raise OSError(18, 'Invalid cross-device link')
    monkeypatch.setattr(job_snapshot.os, 'link', cross_device)
    receipts = job_snapshot.snapshot(animation('x'), workspace, tmp_path/'p')
    assert receipts[0]['symlinked'] == 1
    assert (tmp_path/'p'/'oxdna_jobs'/'x'/'1_production'/'trajectory.dat').is_symlink()
