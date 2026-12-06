"""Delta authentication contract; no network or allocation consumption."""
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import routes_delta
from backend.core import delta_connection
from backend.core.cluster_ssh import ClusterConnection, ClusterSSHError


@pytest.fixture
def client(monkeypatch):
    from backend.api import routes_cluster
    monkeypatch.setattr(routes_cluster, '_reconcile_after_connect', AsyncMock())
    manager = delta_connection.DeltaSession()
    monkeypatch.setattr(delta_connection, "manager", manager)
    app = FastAPI()
    app.include_router(routes_delta.router, prefix="/api")
    with TestClient(app) as client:
        yield client, manager


def test_isolated_login_and_disconnect(client, monkeypatch):
    client, manager = client
    transport = AsyncMock()
    connector = AsyncMock(return_value=transport)
    monkeypatch.setattr(delta_connection, "connect_delta", connector)
    result = client.post('/api/delta/connect', json={"user": "ncsa", "password": "secret"})
    assert result.status_code == 200
    assert result.json()['state'] == 'connected'
    assert result.json()['execution_enabled'] is True
    assert 'secret' not in result.text
    connector.assert_awaited_once_with(delta_connection.HOST, 'ncsa', 'secret', 'push', session=manager)
    assert client.post('/api/delta/connect', json={"user": "ncsa", "password": "secret"}).status_code == 409
    assert client.post('/api/delta/disconnect').json()['state'] == 'disconnected'
    transport.close.assert_awaited_once()


def test_reject_wrong_site_and_invalid_credentials(client):
    client, _ = client
    for patch in [{"host": "login.rc.colorado.edu"}, {"cluster_name": "alpine"}, {"password": ""}, {"duo_method": "arbitrary"}]:
        assert client.post('/api/delta/connect', json={"user": "ncsa", "password": "secret", **patch}).status_code == 422


def test_failed_auth(client, monkeypatch):
    client, _ = client
    monkeypatch.setattr(delta_connection, 'connect_delta', AsyncMock(side_effect=ClusterSSHError('denied')))
    assert client.post('/api/delta/connect', json={"user": "ncsa", "password": "secret"}).status_code == 502
    assert client.get('/api/delta/status').json()['state'] == 'disconnected'


def test_pinned_keys_and_duo(monkeypatch):
    import asyncssh
    connect = AsyncMock()
    monkeypatch.setattr(asyncssh, 'connect', connect)
    import asyncio
    isolated = ClusterConnection()
    asyncio.run(delta_connection.connect_delta(delta_connection.HOST, 'ncsa', 'secret', 'push', session=isolated))
    options = connect.call_args.kwargs
    assert options['known_hosts'] == b''
    ssh_client = options['client_factory']()
    assert ssh_client.kbdint_challenge_received('', '', '', [('Password:', False)]) == ['secret']
    assert ssh_client.kbdint_challenge_received('', '', '', [('Passcode or option (1-1):', False)]) == ['1']
    from unittest.mock import Mock
    key = Mock()
    key.get_fingerprint.return_value = next(iter(delta_connection.HOST_FINGERPRINTS))
    assert ssh_client.validate_host_public_key(delta_connection.HOST, '', 22, key)
    key.get_fingerprint.return_value = 'SHA256:wrong'
    assert not ssh_client.validate_host_public_key(delta_connection.HOST, '', 22, key)

    from backend.core.cluster_ssh import ConnState
    monkeypatch.setattr(delta_connection, 'manager', isolated)
    isolated.state = ConnState.CONNECTED
    ssh_client.connection_lost(None)
    assert isolated.status()['state'] == 'expired'
    isolated.state = ConnState.DISCONNECTED
    ssh_client.connection_lost(None)
    assert isolated.status()['state'] == 'disconnected'
