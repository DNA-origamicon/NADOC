"""Only an owned attachment lease may decode a bounded native result frame."""
import json
import struct

import pytest

from backend.api import part_attachment_transport as transport
from backend.api.part_verification_worker import _result_bytes
from backend.core.models import Design

pytestmark = pytest.mark.headless


def operation():
    return {'request': {'operation': 'append', 'kind': 'nanoparticle-attach-overhang'},
            'header': {'attachment_recording_version': 1, 'attachment_native_result_version': 1}}


def encoded(candidate=None, limit=100_000):
    return transport.encode_result({'status': 'ready', 'issues': [],
                                    'candidate': candidate if candidate is not None else Design()},
                                   limit=limit, encode_json=_result_bytes)


def test_private_context_is_required_in_addition_to_owned_header():
    candidate = Design()
    request = operation()
    assert isinstance(transport.candidate_output(candidate, request), dict)
    with transport.native_output(True):
        assert transport.candidate_output(candidate, request) is candidate
        request['header'].pop('attachment_native_result_version')
        assert isinstance(transport.candidate_output(candidate, request), dict)
    assert isinstance(transport.candidate_output(candidate, operation()), dict)


@pytest.mark.parametrize('changes', [
    {'header': {'attachment_native_result_version': True}},
    {'header': {'attachment_native_result_version': 2}},
    {'header': {'attachment_recording_version': True}},
    {'request': {'operation': 'edit'}},
    {'request': {'kind': 'nanoparticle-connection-relax'}},
])
def test_native_transport_rejects_other_operation_contracts(changes):
    request = operation()
    for key, fields in changes.items():
        request[key].update(fields)
    with pytest.raises(ValueError, match='owned live attachment'):
        transport.requested(request)


def test_native_transport_preserves_schema_and_nested_alias_isolation(monkeypatch):
    candidate = Design()
    candidate.metadata.name = 'Native transport'
    payload = encoded(candidate)
    with monkeypatch.context() as scoped:
        scoped.setattr(Design, 'model_validate', lambda *_a, **_k: pytest.fail('Native candidate was reallocated'))
        scoped.setattr(Design, 'model_dump', lambda *_a, **_k: pytest.fail('Native candidate was dumped'))
        result = transport.decode_result(payload, allow_native=True)
    assert result['candidate_transport'] == transport.MARKER
    restored = result['candidate']
    assert type(restored) is Design and restored == candidate and restored is not candidate
    restored.metadata.name = 'Changed private result'
    assert candidate.metadata.name == 'Native transport'


def test_unowned_lease_refuses_before_unpickling(monkeypatch):
    payload = encoded()
    monkeypatch.setattr(transport.pickle, 'Unpickler', lambda *_a: pytest.fail('Unowned result unpickled'))
    with pytest.raises(ValueError, match='Unexpected native'):
        transport.decode_result(payload, allow_native=False)


def test_native_frame_bounds_fail_closed_and_keep_json_failures():
    payload = encoded()
    with pytest.raises(ValueError, match='metadata size'):
        transport.decode_result(payload[:4] + struct.pack('!I', len(payload)), allow_native=True)
    with pytest.raises(ValueError, match='candidate'):
        transport.decode_result(payload + b'extra', allow_native=True)
    result = transport.decode_result(encoded(limit=256), allow_native=True)
    assert result['status'] == 'unverified' and result['issues'][0]['code'] == 'result_limit'
    assert transport.decode_result(json.dumps({'status': 'failed', 'issues': []}).encode(),
                                   allow_native=True)['status'] == 'failed'
