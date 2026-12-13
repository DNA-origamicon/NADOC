"""Revision-owned picker capture is consumed exactly once by its native job."""
import pickle
import time
from uuid import uuid4

import pytest

from backend.api import nanoparticle_attachment_warmup as warmup
from backend.api.attachment_capture import capture_source
from backend.api.part_evaluation_worker import EvaluationWorker
from backend.core.models import Design
from tests.test_part_attachment_append import operation

pytestmark = [pytest.mark.headless, pytest.mark.slow]


@pytest.fixture(scope='module')
def attachment_source():
    from experiments.nanoparticle_multi_distal_review import source
    return source(2)


def prepare(base, *, reuse_geometry=False):
    from backend.core.design_geometry import fitting_geometry
    captured = capture_source(base)
    key = ('prepared-document', 'prepared-session', 7, 'gold')
    response = warmup.prepare(key, captured=captured, expected_source=base, policy_generation=3,
                             native_records=fitting_geometry(base) if reuse_geometry else None)
    return captured, key, response['warmup_id']


@pytest.mark.parametrize('wait_ready', [False, True])
@pytest.mark.parametrize('reuse_geometry', [False, True])
def test_prepared_source_is_owned_and_sent_once_then_cleared(attachment_source, wait_ready, reuse_geometry):
    base, selections = attachment_source
    original = base.model_dump_json()
    worker = None
    try:
        captured, key, token = prepare(base, reuse_geometry=reuse_geometry)
        pid = warmup._idle.process.pid
        assert warmup.prepared_capture(key, source=base, policy_generation=3) is captured
        assert warmup.prepared_capture(key, source=base.model_copy(), policy_generation=3) is None
        assert warmup.prepared_capture(key, source=base, policy_generation=4) is None
        for stale in [('other', *key[1:]), (key[0], 'other', *key[2:]),
                      (*key[:2], 8, key[3]), (*key[:3], 'other')]:
            assert warmup.prepared_capture(stale, source=base, policy_generation=3) is None
        if wait_ready:
            deadline = time.monotonic() + 30
            while warmup.status(key[0], token)['status'] == 'warming':
                assert time.monotonic() < deadline
                time.sleep(0.02)
            status = warmup.status(key[0], token)
            assert status['status'] == 'ready' and status['source_prepared']
            assert status['worker_ready'] and status['geometry_prepared'], status
            assert status['geometry_reused'] is reuse_geometry
        request = operation(captured, selections)
        request['header']['attachment_native_result_version'] = 1
        worker = EvaluationWorker(captured, request, attachment_key=key)
        payload = pickle.loads(bytes(worker._input.buf))
        assert payload['source'] is None and payload['operation'] == request
        assert worker._process.pid == pid
        worker.start()
        assert worker.wait(60)
        result = worker.result()
        assert result['status'] == 'ready', result
        candidate = result['candidate']
        assert type(candidate) is Design and candidate.id == captured.id
        assert len(candidate.feature_log) == len(base.feature_log) + 1
        assert base.model_dump_json() == original
        worker.close()
        assert warmup._idle.process.pid == pid
        assert warmup._idle.captured is None and warmup._idle.source is None
        assert warmup._idle.preparation_token is None
        assert warmup.prepared_capture(key, source=base, policy_generation=3) is None
    finally:
        if worker is not None:
            worker.close()
        warmup.shutdown()


def test_different_capture_uses_full_source_transport(attachment_source):
    base, selections = attachment_source
    worker = None
    try:
        captured, key, token = prepare(base)
        other = captured.copy_with(id=str(uuid4()))
        request = operation(other, selections)
        request['header']['attachment_native_result_version'] = 1
        worker = EvaluationWorker(other, request, attachment_key=key)
        assert worker._preparation_token is None
        assert pickle.loads(bytes(worker._input.buf))['source'].id == other.id
        worker.start()
        assert worker.wait(60)
        result = worker.result()
        assert result['status'] == 'ready' and result['candidate'].id == other.id
    finally:
        if worker is not None:
            worker.close()
        warmup.shutdown()


def test_source_backed_reservation_cancel_reaps_process_and_input(attachment_source):
    from multiprocessing.shared_memory import SharedMemory
    base, _ = attachment_source
    try:
        captured, key, token = prepare(base)
        entry = warmup._idle
        name = entry.preparation_buffer.name
        warmup.cancel(key[0], token)
        assert warmup._idle is None and entry.captured is None and entry.source is None
        with pytest.raises(FileNotFoundError):
            SharedMemory(name=name)
    finally:
        warmup.shutdown()


def test_replacing_source_policy_drops_old_capture_and_process(attachment_source):
    base, _ = attachment_source
    try:
        captured, key, token = prepare(base)
        previous = warmup._idle
        pid = previous.process.pid
        replacement = capture_source(base)
        response = warmup.prepare(key, captured=replacement, expected_source=base, policy_generation=4)
        assert warmup._idle.process.pid != pid
        assert previous.captured is None and previous.source is None
        assert warmup.status(key[0], token)['status'] == 'absent'
        assert response['warmup_id'] != token
        assert warmup.prepared_capture(key, source=base, policy_generation=3) is None
        assert warmup.prepared_capture(key, source=base, policy_generation=4) is replacement
    finally:
        warmup.shutdown()


def test_status_distinguishes_pending_geometry_from_cache_fallback():
    entry = warmup.Prepared(None, None, None, None, ready=True, captured=object())
    assert warmup._status(entry)['readiness_reason'] == 'geometry'
    assert warmup._status(entry)['status'] == 'warming'
    entry.prepared, entry.preparation_error = True, 'Cache unavailable'
    assert warmup._status(entry) == {'status': 'ready', 'worker_ready': True,
        'source_prepared': True, 'geometry_prepared': False, 'geometry_reused': False,
        'preparation_error': 'Cache unavailable', 'readiness_reason': 'fallback'}
