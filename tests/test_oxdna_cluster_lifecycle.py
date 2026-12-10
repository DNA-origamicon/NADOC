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
    assert '#SBATCH --nodes=1\n' in script
    assert '#SBATCH --ntasks=1\n' in script
    assert 'namd/' not in script


@pytest.mark.parametrize('partition,gres', [('aa100', 'gpu:1'), ('ah200', 'gpu:h200_3g.71gb:1')])
def test_alpine_gpu_submission_requests_one_node_and_one_task(tmp_path, partition, gres):
    job = job_at(tmp_path)
    job.cluster_name = 'alpine'
    script = _alpine_script(job, [SimpleNamespace(name='relax')], '/remote', '/build/bin/oxDNA',
        dict(partition=partition, qos='gpu-normal', cores=8, mem_gb=32, gpus=1,
             gres=gres, walltime='01:00:00'), ['cuda/12.1.1'])
    assert '#SBATCH --nodes=1\n' in script
    assert '#SBATCH --ntasks=1\n' in script
    assert '#SBATCH --cpus-per-task=8\n' in script
    assert f'#SBATCH --gres={gres}\n' in script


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
    job.remote_state = {'submission_in_progress': True}
    job.slurm_job_id = None
    job.status = OxdnaStatus.preparing
    job.save(tmp_path)
    life.reconcile(job, tmp_path)
    assert OxdnaJob.load(job.job_id, tmp_path).status == OxdnaStatus.queued


def test_polling_does_not_interrupt_job_creation(tmp_path):
    job = job_at(tmp_path)
    job.slurm_job_id = None
    job.status = OxdnaStatus.preparing
    job.save(tmp_path)
    life.reconcile(job, tmp_path)
    assert OxdnaJob.load(job.job_id, tmp_path).status == OxdnaStatus.preparing


def test_poll_between_manifest_save_and_worker_start_keeps_submission(tmp_path, monkeypatch):
    monkeypatch.delenv('NADOC_DISABLE_MD_SUPERVISOR', raising=False)
    monkeypatch.setattr(life, '_ACTIVE', set())
    job = job_at(tmp_path)
    job.slurm_job_id = None
    job.status = OxdnaStatus.queued
    job.error = 'Previous submission failed'
    job.remote_state = {'last_error': job.error}
    job.save(tmp_path)
    original_save = OxdnaJob.save
    def save_and_poll(current, workspace):
        original_save(current, workspace)
        if current.status == OxdnaStatus.preparing:
            observed = OxdnaJob.load(current.job_id, workspace)
            life.reconcile(observed, workspace)
    monkeypatch.setattr(OxdnaJob, 'save', save_and_poll)
    monkeypatch.setattr(life.threading, 'Thread', lambda **kwargs: SimpleNamespace(start=lambda: None))
    life.start(job, tmp_path, [])
    saved = OxdnaJob.load(job.job_id, tmp_path)
    assert saved.status == OxdnaStatus.preparing
    assert saved.error is None
    assert 'last_error' not in saved.remote_state
    assert saved.remote_state['submission_in_progress']


@pytest.mark.parametrize('latest_state', ['receipt', 'failure'])
def test_stale_poll_cannot_overwrite_new_submission_result(tmp_path, monkeypatch, latest_state):
    monkeypatch.delenv('NADOC_DISABLE_MD_SUPERVISOR', raising=False)
    job = job_at(tmp_path)
    job.slurm_job_id = None
    job.status = OxdnaStatus.preparing
    job.remote_state = {'submission_in_progress': True}
    job.save(tmp_path)
    stale = OxdnaJob.load(job.job_id, tmp_path)
    job.status = OxdnaStatus.queued
    if latest_state == 'receipt':
        job.slurm_job_id = '456'
        job.remote_state = {'scheduler_state': 'PENDING'}
    else:
        job.error = 'Scheduler rejected the requested account'
        job.remote_state = {'submission_in_progress': False}
    job.save(tmp_path)
    before = (job.job_dir(tmp_path) / 'job.json').read_bytes()
    life.reconcile(stale, tmp_path)
    assert (job.job_dir(tmp_path) / 'job.json').read_bytes() == before


def test_poll_recognizes_worker_through_workspace_symlink(tmp_path, monkeypatch):
    monkeypatch.delenv('NADOC_DISABLE_MD_SUPERVISOR', raising=False)
    workspace = tmp_path / 'workspace'
    workspace.mkdir()
    alias = tmp_path / 'alias'
    alias.symlink_to(workspace, target_is_directory=True)
    monkeypatch.setattr(life, '_ACTIVE', set())
    monkeypatch.setattr(life.threading, 'Thread', lambda **kwargs: SimpleNamespace(start=lambda: None))
    job = job_at(workspace)
    job.slurm_job_id = None
    life.start(job, alias, [])
    life.reconcile(OxdnaJob.load(job.job_id, workspace), workspace)
    assert OxdnaJob.load(job.job_id, workspace).status == OxdnaStatus.preparing


def test_missing_physics_patch_reports_rebuild_before_upload(tmp_path, monkeypatch):
    from backend.core import cluster_config, cluster_sessions, cluster_oxdna_build, oxdna_resources, oxdna_remote
    job = job_at(tmp_path)
    job.cluster_name = 'alpine'
    conn = SimpleNamespace(user='test', is_connected=lambda: True,
                           run=AsyncMock(return_value=SimpleNamespace(rc=1)),
                           mkdir_p=AsyncMock(), sftp_put=AsyncMock())
    profile = SimpleNamespace(name='alpine', default_partition='cpu',
                              partition=lambda name: SimpleNamespace(name='cpu'))
    monkeypatch.setattr(cluster_sessions, 'manager_for_job', lambda job: conn)
    monkeypatch.setattr(cluster_config, 'load_profiles', lambda workspace: {'alpine': profile})
    monkeypatch.setattr(oxdna_resources, 'cluster_defaults', lambda *args: {})
    monkeypatch.setattr(cluster_oxdna_build, 'build_dir_for', lambda *args: '/engine')
    with pytest.raises(RuntimeError, match='Alpine oxDNA installation is missing the required physics corrections'):
        asyncio.run(oxdna_remote._submit_alpine(job, tmp_path, []))
    assert 'physics-corrections' in conn.run.call_args.args[0]
    conn.mkdir_p.assert_not_awaited()
    conn.sftp_put.assert_not_awaited()


def test_alpine_submission_preserves_saved_mig_selection_and_receipt(tmp_path, monkeypatch):
    from backend.core import cluster_config, cluster_sessions, oxdna_remote
    job = job_at(tmp_path)
    job.cluster_name = 'alpine'
    job.partition = 'ah200'
    job.slurm_job_id = None
    job.requested_resources = {'gres_type': 'h200_3g.71gb'}
    scripts = {}
    async def run(command, **kwargs):
        return SimpleNamespace(rc=0, stderr='', stdout='Submitted batch job 456\n' if 'tee submission.id' in command else '')
    async def put_text(conn, text, path):
        scripts[path] = text
    conn = SimpleNamespace(user='test', is_connected=lambda: True, run=run,
                           mkdir_p=AsyncMock(), sftp_put=AsyncMock())
    monkeypatch.setattr(cluster_sessions, 'manager_for_job', lambda job: conn)
    monkeypatch.setattr(cluster_config, 'load_profiles', lambda workspace: {'alpine': cluster_config.alpine_profile()})
    monkeypatch.setattr(oxdna_remote, '_put_text', put_text)
    asyncio.run(oxdna_remote._submit_alpine(job, tmp_path, []))
    script = next(text for path, text in scripts.items() if path.endswith('/submit.sbatch'))
    assert '#SBATCH --gres=gpu:h200_3g.71gb:1\n' in script
    assert '#SBATCH --nodes=1\n' in script
    saved = OxdnaJob.load(job.job_id, tmp_path)
    assert saved.slurm_job_id == '456'
    assert saved.status == OxdnaStatus.queued
    assert saved.resources['gres'] == 'gpu:h200_3g.71gb:1'


@pytest.mark.parametrize('failure', ['preflight', 'receipt'])
def test_cluster_submission_failure_never_invents_a_receipt(tmp_path, monkeypatch, failure):
    from backend.core import cluster_config, cluster_sessions, oxdna_remote
    from backend.core.oxdna_job_workflow import submission_failed, settings_editable
    job = job_at(tmp_path)
    job.cluster_name = 'alpine'
    job.partition = 'ah200'
    job.slurm_job_id = None
    job.remote_state = {}
    job.save(tmp_path)
    commands = []
    async def run(command, **kwargs):
        commands.append(command)
        if failure == 'preflight' and 'sbatch --test-only' in command:
            return SimpleNamespace(rc=1, stdout='', stderr='Scheduler rejected allocation')
        if 'tee submission.id' in command:
            raise RuntimeError('Connection lost while waiting for receipt')
        return SimpleNamespace(rc=0, stdout='', stderr='')
    conn = SimpleNamespace(user='test', is_connected=lambda: True, run=run,
                           mkdir_p=AsyncMock(), sftp_put=AsyncMock())
    monkeypatch.setattr(cluster_sessions, 'manager_for_job', lambda job: conn)
    monkeypatch.setattr(cluster_config, 'load_profiles', lambda workspace: {'alpine': cluster_config.alpine_profile()})
    monkeypatch.setattr(oxdna_remote, '_put_text', AsyncMock())
    with pytest.raises(RuntimeError) as error:
        asyncio.run(oxdna_remote._submit_alpine(job, tmp_path, []))
    saved = OxdnaJob.load(job.job_id, tmp_path)
    submission_failed(saved, error.value)
    assert saved.slurm_job_id is None
    if failure == 'preflight':
        assert not any('tee submission.id' in command for command in commands)
        assert settings_editable(saved)
        assert 'Retry Submit' in saved.error
    else:
        assert saved.remote_state['submission_uncertain']
        assert not settings_editable(saved)
        with pytest.raises(ValueError, match='submission already owns'):
            asyncio.run(oxdna_remote.submit_alpine(saved, tmp_path, []))


def test_runpod_adapter_uses_adaptive_patch_independent_of_workspace(tmp_path, monkeypatch):
    from backend.api import routes_runpod
    from backend.core import oxdna_remote, runpod_oxdna, runpod_volume_stock
    monkeypatch.setattr(runpod_volume_stock, "require_job_capacity", AsyncMock())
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


@pytest.mark.parametrize('allocated', [False, True])
def test_runpod_failure_is_editable_only_before_allocation(tmp_path, monkeypatch, allocated):
    from backend.api import routes_runpod
    from backend.core import oxdna_remote, runpod_oxdna, runpod_volume_stock
    from backend.core.oxdna_job_workflow import settings_editable
    job = job_at(tmp_path)
    job.slurm_job_id = None
    job.execution_target = 'runpod'
    job.runpod_gpu_key = 'NVIDIA GeForce RTX 4090'
    job.status = OxdnaStatus.preparing
    job.save(tmp_path)
    monkeypatch.setattr(runpod_volume_stock, 'require_job_capacity', AsyncMock())
    async def fail(**kwargs):
        if allocated:
            kwargs['on_pod_created']('allocated-pod', 0.5)
        from backend.core.runpod_api import RunpodCapacityError
        if not allocated:
            raise RunpodCapacityError('No host available')
        raise RuntimeError('Execution disconnected')
    monkeypatch.setattr(runpod_oxdna, 'run_prepared_job_on_pod', fail)
    monkeypatch.setattr(routes_runpod, '_SESSION', SimpleNamespace(
        require=lambda: object(), network_volume_id='test-volume'))
    asyncio.run(oxdna_remote._runpod(job.job_id, tmp_path, []))
    saved = OxdnaJob.load(job.job_id, tmp_path)
    assert saved.status == (OxdnaStatus.failed if allocated else OxdnaStatus.queued)
    assert settings_editable(saved) is not allocated
    assert all(s.status == 'pending' for s in saved.stages)


def test_runpod_stop_routes_to_remote_task_not_local_runtime(tmp_path, monkeypatch):
    from backend.core import oxdna_remote
    job = job_at(tmp_path)
    job.execution_target = 'runpod'
    job.save(tmp_path)
    called = []
    monkeypatch.setattr(oxdna_remote, 'stop_runpod', lambda job_id: called.append(job_id) or True)
    monkeypatch.setattr(oxdna_runner.runtime, 'request_stop', lambda *args: pytest.fail('local stop'))
    assert oxdna_runner.stop_job(job.job_id, tmp_path)
    assert called == [job.job_id]
