"""Hardware-default selection verifies the renderer, without requiring a GPU in CI."""
import asyncio
from unittest.mock import AsyncMock
import pytest
from backend.api import routes_optix_export as routes


@pytest.mark.parametrize('supported', [True, False])
def test_probe_verifies_caches_and_closes(monkeypatch, supported):
    monkeypatch.setattr(routes, 'blender_executable', lambda: 'blender')
    monkeypatch.setattr(routes, '_capability_result', None)
    monkeypatch.setattr(routes, 'sessions', {})
    monkeypatch.setattr(routes, 'admission', asyncio.Lock())
    session = AsyncMock()
    session.device = 'test GPU'
    if not supported:
        session.start.side_effect = RuntimeError('No OptiX device')
    monkeypatch.setattr(routes, 'OptixSession', lambda: session)

    async def check():
        result = await routes.capabilities(verify=True)
        assert result['gpu_verified'] is supported
        assert await routes.capabilities(verify=True) == result
        session.start.assert_awaited_once()
        session.close.assert_awaited_once()
        assert routes.sessions == {}
    asyncio.run(check())


def test_missing_runtime_is_not_supported(monkeypatch):
    def missing():
        raise RuntimeError('not installed')
    monkeypatch.setattr(routes, 'blender_executable', missing)
    assert asyncio.run(routes.capabilities(verify=True))['gpu_verified'] is False


def test_existing_renderer_is_not_interrupted(monkeypatch):
    session = AsyncMock()
    session.device = 'active GPU'
    monkeypatch.setattr(routes, 'blender_executable', lambda: 'blender')
    monkeypatch.setattr(routes, 'release_expired_sessions', AsyncMock())
    monkeypatch.setattr(routes, 'sessions', {'active': session})
    monkeypatch.setattr(routes, 'admission', asyncio.Lock())
    assert asyncio.run(routes.capabilities(verify=True))['device'] == 'active GPU'
    session.close.assert_not_awaited()


def test_disconnected_probe_cancels_startup_and_closes(monkeypatch):
    monkeypatch.setattr(routes, 'blender_executable', lambda: 'blender')
    monkeypatch.setattr(routes, '_capability_result', None)
    monkeypatch.setattr(routes, 'sessions', {})
    monkeypatch.setattr(routes, 'admission', asyncio.Lock())
    session = AsyncMock()
    async def wait_for_device():
        await asyncio.Event().wait()
    session.start.side_effect = wait_for_device
    monkeypatch.setattr(routes, 'OptixSession', lambda: session)
    request = AsyncMock()
    request.is_disconnected.side_effect = [False, True]
    async def check():
        with pytest.raises(asyncio.CancelledError):
            await routes.capabilities(verify=True, request=request)
        session.close.assert_awaited_once()
        assert routes._capability_result is None
    asyncio.run(check())
