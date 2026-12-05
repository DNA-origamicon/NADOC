"""Delta Slurm parsing and worker isolation; no remote jobs."""
import asyncio
from unittest.mock import AsyncMock

import pytest

from backend.core.cluster_ssh import RunResult
from backend.core.delta_discovery import partition_rows, availability, _CACHE
from backend.core.delta_worker import DeltaWorker, DeltaWorkerClient

NODES = '''NodeName=n1 Partitions=gpuA100x4,gpuA100x4-interactive State=MIXED Gres=gpu:a100:4 CfgTRES=cpu=128,gres/gpu=4 AllocTRES=gres/gpu=2
NodeName=n2 Partitions=gpuA100x4 State=IDLE+DRAIN Gres=gpu:a100:4 CfgTRES=gres/gpu=4 AllocTRES=
NodeName=n3 Partitions=gpuMI100x8 State=IDLE Gres=gpu:mi100:8 CfgTRES=gres/gpu=8 AllocTRES=
'''
PARTITIONS = '''PartitionName=gpuA100x4 State=UP MaxTime=2-00:00:00 AllowAccounts=ALL
PartitionName=gpuA100x4-interactive State=DOWN MaxTime=01:00:00
PartitionName=gpuMI100x8 State=UP MaxTime=2-00:00:00
'''


def test_reuses_slurm_occupancy_without_counting_drained_or_enabling_amd():
    rows = {r['partition']: r for r in partition_rows(NODES, PARTITIONS)}
    assert rows['gpuA100x4']['gpus_free'] == 2
    assert rows['gpuA100x4']['gpus_total'] == 4
    assert rows['gpuA100x4']['selectable']
    assert not rows['gpuA100x4-interactive']['selectable']
    assert not rows['gpuMI100x8']['selectable']
    assert rows['gpuA100x4']['wait_min'] is None


def test_probe_cache_is_scoped_to_identity_and_requires_connected_session():
    class Conn:
        host, user = 'delta', 'one'
        connected = True
        def is_connected(self): return self.connected
        run = AsyncMock(side_effect=[RunResult(0, NODES, ''), RunResult(0, PARTITIONS, ''), RunResult(0, HISTORY, ''), RunResult(0, 'test-delta-gpu|', '')] * 3)
    conn = Conn()
    _CACHE.clear()
    async def run():
        first = await availability(conn)
        assert first['partitions'][0]['wait_min'] == 10
        assert '3 job starts' in first['partitions'][0]['wait_basis']
        assert await availability(conn) == first
        assert conn.run.await_count == 4
        conn.user = 'two'
        await availability(conn)
        assert conn.run.await_count == 8
        conn.connected = False
        with pytest.raises(Exception, match='Connect to Delta'):
            await availability(conn)
    asyncio.run(run())
    _CACHE.clear()


def test_delta_worker_rejects_alpine_job_operations(tmp_path):
    worker = DeltaWorker(tmp_path, AsyncMock())
    with pytest.raises(ValueError, match='Unsupported Delta'):
        asyncio.run(worker.dispatch('fetch_outputs', {'job_id': '123'}))
    assert DeltaWorkerClient.worker_module == 'backend.core.delta_worker'

HISTORY = '\n'.join(f'gpuA100x4|2026-12-0{day}T10:00:00|2026-12-0{day}T10:10:00|COMPLETED' for day in (1, 2, 3))


def test_accounting_failure_preserves_counts_with_unknown_wait():
    class Conn:
        host, user = 'delta', 'no-history'
        def is_connected(self): return True
        run = AsyncMock(side_effect=[RunResult(0, NODES, ''), RunResult(0, PARTITIONS, ''),
                                     RunResult(1, '', 'Accounting unavailable'), RunResult(0, 'test-delta-gpu|', '')])
    _CACHE.clear()
    result = asyncio.run(availability(Conn()))
    assert result['partitions'][0]['gpus_free'] == 2
    assert result['partitions'][0]['wait_min'] is None
    assert result['partitions'][0]['wait_basis'] == 'Insufficient recent job history'
    _CACHE.clear()
