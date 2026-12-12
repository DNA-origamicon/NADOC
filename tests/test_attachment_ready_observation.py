import json

import pytest

from tests.attachment_ready_observation import ObservedConnection, observe_connection


class Connection:
    def __init__(self, received=None):
        self.received = received
        self.sent = []

    def recv(self):
        return self.received

    def send(self, message):
        self.sent.append(message)
        return 'native-result'


def test_ready_and_preparation_forward_exact_messages_and_return_values(tmp_path):
    original = Connection(('prepare', 'source-token', 'buffer', 5, 'np'))
    output = tmp_path / 'ready.jsonl'
    connection = ObservedConnection(original, output)
    assert connection.send('ready') == 'native-result'
    assert connection.recv() is original.received
    message = ('prepared', 'source-token', True, None)
    assert connection.send(message) == 'native-result'
    assert original.sent == ['ready', message]
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert [row['kind'] for row in rows] == ['ready', 'prepared']
    assert rows[1]['nanoparticleId'] == 'np'
    assert rows[1]['preparationToken'] == 'source-token'
    assert rows[1]['geometryPrepared'] is True
    assert rows[1]['sendCompletedUnixMs'] >= rows[1]['sendStartedUnixMs']


def test_completion_ignored_and_native_exception_not_reported_as_ready(tmp_path):
    original = Connection()
    output = tmp_path / 'ready.jsonl'
    connection = ObservedConnection(original, output)
    message = ('complete', 'lease')
    assert connection.send(message) == 'native-result'
    assert not output.exists()

    def fail(_message):
        raise BrokenPipeError('native failure')

    original.send = fail
    with pytest.raises(BrokenPipeError, match='native failure'):
        connection.send('ready')
    assert not output.exists()


def test_disabled_observer_returns_original_connection(monkeypatch):
    monkeypatch.delenv('NADOC_ATTACHMENT_READINESS_REPORT', raising=False)
    original = Connection()
    assert observe_connection(original) is original


def test_unwritable_observation_does_not_change_native_send(tmp_path, capsys):
    original = Connection()
    connection = ObservedConnection(original, tmp_path / 'absent' / 'ready.jsonl')
    assert connection.send('ready') == 'native-result'
    assert original.sent == ['ready']
    assert 'observation unavailable' in capsys.readouterr().out
