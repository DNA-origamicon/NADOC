"""Remote ownership contracts; opaque output fixtures never author structures."""
import asyncio
from pathlib import Path
import tarfile
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from backend.core import oxdna_cluster_lifecycle as life, oxdna_runner
from backend.core.oxdna_job import new_oxdna_job, OxdnaJob, OxdnaStageStatus, OxdnaStatus
from backend.core.oxdna_remote import _alpine_script


def job_at(tmp_path):
    job = new_oxdna_job('existing', [OxdnaStageStatus(name='relax', kind='MD', steps=100)])
    job.execution_target = 'alpine'
    job.cluster_name = 'delta'
    job.remote_scratch_dir = '/work/nvme/example/job'
    job.slurm_job_id = '123'
    job.status = OxdnaStatus.running
    job.save(tmp_path)
    return job


def test_remote_start_and_reconcile_never_launch_local(tmp_path, monkeypatch):
    job = job_at(tmp_path)
    monkeypatch.setattr(oxdna_runner.runtime, 'launch_detached', lambda *a, **k: pytest.fail('local launch'))
    monkeypatch.setattr(life, 'schedule', lambda *a: None)
    with pytest.raises(ValueError, match='receipt'):
        oxdna_runner.start_job(job, tmp_path, [])
    assert oxdna_runner.reconcile_oxdna_status(job, tmp_path).status == OxdnaStatus.running


def test_delta_script_has_account_and_no_alpine_qos(tmp_path):
    job = job_at(tmp_path)
    script = _alpine_script(job, [SimpleNamespace(name='relax')], '/remote', '/build/bin/oxDNA',
        dict(partition='gpuA100x4', qos='', account='example-delta-gpu', cores=4, mem_gb=16, gpus=1, walltime='00:05:00'), ['cuda/12.9'])
    assert '--account=example-delta-gpu' in script
    assert '--qos' not in script
    assert '--gres=gpu:1' in script
    assert 'namd/' not in script


@pytest.mark.parametrize('scheduler,marker,expected', [('COMPLETED', 'completed', 'completed'), ('COMPLETED', 'stage:relax', 'failed'), ('TIMEOUT', 'stage:relax', 'failed')])
def test_remote_results_require_native_completion(tmp_path, scheduler, marker, expected):
    job = job_at(tmp_path)
    source = tmp_path / 'outputs'; (source / 'relax').mkdir(parents=True)
    (source / 'relax/last_conf.dat').write_text('opaque native output')
    (source / 'nadoc_status').write_text(marker)
    archive = tmp_path / 'result.tar.gz'
    with tarfile.open(archive, 'w:gz') as tar:
        for p in source.rglob('*'):
            if p.is_file(): tar.add(p, arcname=str(p.relative_to(source)))
    async def run(cmd, **kwargs):
        return SimpleNamespace(rc=0, stdout=f'123|{scheduler}|0:0\n' if 'sacct' in cmd else '', stderr='')
    async def get(remote, local):
        Path(local).write_bytes(archive.read_bytes())
    conn = SimpleNamespace(is_connected=lambda: True, run=run, sftp_get=get)
    asyncio.run(life.refresh(job, tmp_path, conn))
    saved = OxdnaJob.load(job.job_id, tmp_path)
    assert saved.status.value == expected
    assert saved.remote_state['results_collected']
    assert saved.cluster_name == 'delta'


def test_cancel_uses_supplied_job_session(tmp_path):
    job = job_at(tmp_path)
    conn = SimpleNamespace(is_connected=lambda: True, run=AsyncMock(return_value=SimpleNamespace(rc=0)))
    asyncio.run(life.cancel(job, tmp_path, conn))
    conn.run.assert_awaited_once_with('scancel 123', timeout=20)
    assert OxdnaJob.load(job.job_id, tmp_path).remote_state['cancel_requested']


def test_supervisor_reconciles_saved_delta_jobs_without_a_browser(tmp_path, monkeypatch):
    from backend.core.cluster_engine_supervisor import poll_cluster_engines
    from backend.core import cluster_sessions
    job = job_at(tmp_path)
    seen = []
    monkeypatch.setattr(cluster_sessions, 'manager_for_job', lambda j: SimpleNamespace(is_connected=lambda: j.cluster_name == 'delta'))
    monkeypatch.setattr(life, 'reconcile', lambda j, ws: seen.append(j.job_id))
    poll_cluster_engines(tmp_path)
    assert seen == [job.job_id]
    monkeypatch.setenv('NADOC_DISABLE_MD_SUPERVISOR', '1')
    poll_cluster_engines(tmp_path)
    assert seen == [job.job_id]


def test_interrupted_pre_submit_is_not_left_preparing(tmp_path):
    job = job_at(tmp_path)
    job.slurm_job_id = None
    job.status = OxdnaStatus.preparing
    job.save(tmp_path)
    life.reconcile(job, tmp_path)
    assert OxdnaJob.load(job.job_id, tmp_path).status == OxdnaStatus.failed


def test_runpod_adapter_uses_adaptive_patch_independent_of_workspace(tmp_path, monkeypatch):
    from backend.api import routes_runpod
    from backend.core import oxdna_remote, runpod_oxdna
    job = job_at(tmp_path)
    job.execution_target = 'runpod'
    job.runpod_gpu_key = 'NVIDIA GeForce RTX 4090'
    job.save(tmp_path)
    run = AsyncMock(return_value={})
    monkeypatch.setattr(runpod_oxdna, 'run_prepared_job_on_pod', run)
    monkeypatch.setattr(routes_runpod, '_SESSION', SimpleNamespace(
        require=lambda: object(), network_volume_id='test-volume'))
    asyncio.run(oxdna_remote._runpod(job.job_id, tmp_path, []))
    patch = run.call_args.kwargs['patch_path']
    assert patch.is_file()
    assert patch.name == 'adaptive-neighbor-lists.patch'
    assert 'adaptive_neighbor_list' in patch.read_text()
    assert run.call_args.kwargs['target'].gpu_id == job.runpod_gpu_key
    assert OxdnaJob.load(job.job_id, tmp_path).status == OxdnaStatus.completed
