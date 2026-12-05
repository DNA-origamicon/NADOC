import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from backend.core import cluster_sessions
from backend.core.delta_execution import delta_profile, account_project, launch_profile, time_seconds, validate_launch
from backend.core.cluster_config import resolve_paths
from backend.core.cluster_ssh import RunResult
from backend.core.slurm_script import _sbatch_directives


def test_account_paths_and_directives_never_use_alpine_paths_or_qos():
    resources = dict(account='test-delta-gpu', partition='gpuA100x4', cores=4, gpus=1, walltime='00:05:00', mem_gb=16, qos='')
    profile = launch_profile(delta_profile(), resources)
    assert resolve_paths(profile, 'user', 'job')['scratch_dir'] == '/work/nvme/test/nadoc/user/job'
    script = '\n'.join(_sbatch_directives('test', resources, True))
    assert '#SBATCH --account=test-delta-gpu' in script
    assert '--qos' not in script
    assert '--gres=gpu:1' in script
    with pytest.raises(ValueError): account_project('test; rm -rf /')
    assert time_seconds('2-00:00:00') == 172800
    with pytest.raises(ValueError): time_seconds('01:90:00')


def test_job_sessions_are_selected_by_saved_cluster(monkeypatch):
    from backend.core import cluster_ssh, delta_connection
    alpine, delta = object(), object()
    monkeypatch.setattr(cluster_ssh, 'get_manager', lambda: alpine)
    monkeypatch.setattr(delta_connection, 'manager', delta)
    assert cluster_sessions.manager_for_job(SimpleNamespace(cluster_name='delta')) is delta
    assert cluster_sessions.manager_for_job(SimpleNamespace(cluster_name='alpine')) is alpine
    with pytest.raises(ValueError): cluster_sessions.manager_for_cluster('typo')


def test_delta_launch_checks_account_partition_and_walltime(monkeypatch):
    from backend.core import delta_discovery
    monkeypatch.setattr(delta_discovery, 'availability', AsyncMock(return_value={'partitions': [dict(
        partition='gpuA100x4-interactive', selectable=True, max_time='01:00:00', allow_accounts='ALL')]}))
    conn = SimpleNamespace(run=AsyncMock(side_effect=[RunResult(0, 'test-delta-gpu|', ''), RunResult(0, '', '')]))
    resources=dict(account='test-delta-gpu',partition='gpuA100x4-interactive',walltime='00:05:00',cores=4,mem_gb=16,gpus=1,qos='gpu-normal')
    profile=asyncio.run(validate_launch(conn,delta_profile(),resources))
    assert resources['qos'] == ''
    assert '$PROJECT' not in profile.scratch_base
    conn.run=AsyncMock(return_value=RunResult(0,'test-delta-gpu|',''))
    with pytest.raises(ValueError,match='limit'):
        asyncio.run(validate_launch(conn,delta_profile(),{**resources,'walltime':'02:00:00'}))
    with pytest.raises(ValueError,match='allocation'):
        asyncio.run(validate_launch(conn,delta_profile(),{**resources,'account':'other-delta-gpu'}))


def test_delta_preparation_uses_gpu_allocation_without_alpine_qos():
    from backend.core.md_preparation_plan import choose_preparation
    from backend.core.md_preparation_remote import alpine_script
    plan = choose_preparation(8000, 1000, 'alpine', profile=delta_profile(),
        resources={'account': 'test-delta-gpu', 'partition': 'gpuA100x4-interactive'})
    assert plan['ready'] and plan['location'] == 'alpine'
    script = alpine_script('/work/test', plan)
    assert '--account=test-delta-gpu' in script and '--gres=gpu:1' in script
    assert '--qos' not in script
    assert plan['walltime'] == '01:00:00'


def test_delta_recommendation_honors_partition_time_limit():
    from backend.core.cluster_resources import recommend
    for partition, ceiling in [('gpuA100x4-interactive', 1), ('gpuA100x4', 48)]:
        result = recommend(delta_profile(), n_atoms=100000, total_ns=10000, partition=partition)
        assert result['walltime_h'] <= ceiling
        assert result['qos'] == ''


def test_download_recovery_never_uses_other_cluster_session(tmp_path, monkeypatch):
    from backend.core.md_job import new_job, MdStatus
    from backend.core import alpine_transfer_state, alpine_download_queue
    jobs = []
    for cluster in ('alpine', 'delta'):
        job = new_job(design_name=cluster, protocol='test', name_stem=cluster, package_subdir='package')
        job.execution_target = 'alpine'
        job.cluster_name = cluster
        job.status = MdStatus.stopped
        job.download_status = {'state': 'queued'}
        job.save(tmp_path)
        jobs.append(job)
    scheduled = []
    monkeypatch.setattr(alpine_download_queue, 'schedule', lambda job, workspace, operation: scheduled.append(job.cluster_name))
    asyncio.run(alpine_transfer_state.recover_downloads(tmp_path, object(), cluster_name='delta'))
    assert scheduled == ['delta']


def test_isolated_browser_backend_cannot_adopt_user_jobs(monkeypatch):
    from backend.api.main import _md_supervisor_loop
    from backend.core import md_preparation_recovery
    probe = AsyncMock()
    monkeypatch.setattr(md_preparation_recovery, 'resume_preparations', probe)
    monkeypatch.setenv('NADOC_DISABLE_MD_SUPERVISOR', '1')
    asyncio.run(_md_supervisor_loop())
    probe.assert_not_awaited()
