"""Exercise actual provider parsing and video retries without renting any pods."""
import asyncio
import json
from unittest.mock import AsyncMock

import httpx
import pytest

from backend.core.runpod_api import RunpodCapacityError, RunpodError, build_create_payload
from backend.video.provisioning import VideoRunpodClient


@pytest.mark.parametrize('outcome', ['success', 'exhausted', 'auth', 'timeout', 'cancel'])
def test_allocation_retry_boundaries(tmp_path, monkeypatch, outcome):
    requests = []
    notices = []
    sleep = AsyncMock()
    if outcome == 'cancel':
        sleep.side_effect = asyncio.CancelledError
    monkeypatch.setattr('backend.video.provisioning.asyncio.sleep', sleep)
    def respond(request):
        requests.append(json.loads(request.content)['variables']['input'])
        if outcome == 'timeout':
            raise httpx.ReadTimeout('uncertain allocation', request=request)
        if outcome == 'success' and len(requests) == 2:
            return httpx.Response(200, json={'data': {'podFindAndDeployOnDemand': {
                'id': 'allocated', 'desiredStatus': 'RUNNING', 'costPerHr': .89}}})
        return httpx.Response(200, json={'errors': [{'message': 'rejected', 'extensions': {
            'code': 'UNAUTHORIZED' if outcome == 'auth' else 'SUPPLY_CONSTRAINT'}}]})
    payload = build_create_payload(name='test', gpu_type_ids=['4090'], network_volume_id=None,
                                   terminate_after='2026-12-04T00:00:00Z')
    payload.update(minMemoryInGb=32, minVcpuCount=16)
    async def run():
        client = VideoRunpodClient('test', transport=httpx.MockTransport(respond),
                                   audit_dir=tmp_path, waiting=notices.append)
        try:
            if outcome == 'success':
                assert (await client.create_pod(payload)).id == 'allocated'
            else:
                error = asyncio.CancelledError if outcome == 'cancel' else RunpodCapacityError if outcome == 'exhausted' else RunpodError
                with pytest.raises(error) as caught:
                    await client.create_pod(payload)
                if outcome == 'exhausted':
                    assert 'Saved frames are intact' in str(caught.value)
        finally:
            await client.aclose()
    asyncio.run(run())
    assert len(requests) == {'success': 2, 'exhausted': 3}.get(outcome, 1)
    assert all(request == requests[0] for request in requests)
    assert sleep.await_count == {'success': 1, 'exhausted': 2, 'cancel': 1}.get(outcome, 0)


def test_typed_capacity_error_preserves_shared_gpu_fallback(tmp_path):
    from backend.core.runpod_api import RunpodClient
    seen = []
    def respond(request):
        gpu = json.loads(request.content)['variables']['input']['gpuTypeId']
        seen.append(gpu)
        if gpu == 'busy':
            return httpx.Response(200, json={'errors': [{'extensions': {'code': 'SUPPLY_CONSTRAINT'}}]})
        return httpx.Response(200, json={'data': {'podFindAndDeployOnDemand': {'id': 'ok'}}})
    async def run():
        client = RunpodClient('test', transport=httpx.MockTransport(respond), audit_dir=tmp_path)
        try:
            payload = build_create_payload(name='test', gpu_type_ids=['busy', 'free'],
                network_volume_id=None, terminate_after='2026-12-04T00:00:00Z')
            assert (await client.create_pod(payload)).id == 'ok'
        finally:
            await client.aclose()
    asyncio.run(run())
    assert seen == ['busy', 'free']
