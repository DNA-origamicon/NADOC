"""Source-free reusable imports and revision-owned native attachment leases."""
import time
from uuid import uuid4

import pytest
from backend.api import nanoparticle_attachment_warmup as warmup
from backend.api.part_evaluation_worker import EvaluationWorker

pytestmark = pytest.mark.headless


def test_prepared_prefix_is_executed_and_rechecks_materialized_state():
    from backend.api import part_attachment_preparation as preparation
    from backend.api.part_proof_commands import execute_long, dependencies
    from backend.core.part_history_contract import assess_part_history
    from experiments.nanoparticle_multi_distal_review import source
    base, _ = source(2)
    try:
        preparation.prepare(base)
        assert preparation._prepared.get() is not None
        tip, count, _ = preparation.resume(base, execute_long)
        def forbidden(*args):
            raise AssertionError('The prepared source must not execute again')
        forbidden.resume_prefix = lambda: (tip, count)
        proof = assess_part_history(base, execute=forbidden, dependencies=dependencies)
        assert proof['status'] == 'verified'
        assert proof['reused_commands'] == count and count > 0
        changed = base.model_copy(deep=True)
        changed.nanoparticles[0].diameter_nm += 1
        assert assess_part_history(changed, execute=forbidden, dependencies=dependencies)['status'] != 'verified'
        changed.feature_log = changed.feature_log[:-1]
        assert preparation.resume(changed, execute_long) is None
        assert preparation.resume(base, forbidden) is None
    finally:
        preparation._prepared.set(None)


def ready(key, source=None):
    response = warmup.prepare(key, source)
    deadline = time.monotonic() + 30
    while warmup.status(key[0], response['warmup_id'])['status'] == 'warming':
        assert time.monotonic() < deadline
        time.sleep(0.02)
    assert warmup.status(key[0], response['warmup_id'])['status'] == 'ready'
    return response['warmup_id']


def test_picker_reserves_only_imports_and_never_transfers_source():
    class Untransferable:
        def __reduce__(self):
            raise AssertionError('Picker transferred model state')

    try:
        warmup.prime()
        pid = warmup._idle.process.pid
        token = ready(('source-free', 'session', 0, 'gold'), Untransferable())
        assert warmup._idle.process.pid == pid
        warmup.cancel('source-free', token)
        assert warmup._idle.key is None
    finally:
        warmup.shutdown()


@pytest.mark.parametrize('wait_ready', [True, False, None])
def test_warmed_worker_handoff_preserves_native_history_and_supervisor_ownership(wait_ready):
    from experiments.nanoparticle_multi_distal_review import source
    from backend.core.models import Design
    from backend.core.part_history_contract import assess_part_history
    from backend.api.part_proof_commands import execute_long, dependencies
    base, selections = source(2)
    original = base.model_dump_json()
    key = ('warm-document', 'session', 0, 'gold')
    worker = None
    try:
        token = (ready(key, base) if wait_ready else warmup.prepare(key, base)['warmup_id']) if wait_ready is not None else None
        pid = warmup._idle.process.pid if wait_ready is not None else None
        assert not hasattr(warmup._idle, 'search_workers')
        for stale in [('other', *key[1:]), (key[0], 'other', *key[2:]),
                      (*key[:2], 1, key[3]), (*key[:3], 'other')]:
            assert warmup.claim(stale) is None
        operation = {'request': {'operation': 'append', 'kind': 'nanoparticle-attach-overhang',
                     'params': {'nanoparticle_id': 'gold', 'overhang_id': selections[0][0],
                                'strand_id': selections[0][1]}, 'expected_revision': 0},
                     'header': {'identity': str(uuid4()), 'timestamp': '2026-12-09T12:00:00+00:00',
                                'source_revision': 0, 'source_design_id': base.id,
                                'attachment_recording_version': 1,
                                'attachment_native_result_version': 1}}
        worker = EvaluationWorker(base, operation, attachment_key=key if wait_ready is not None else None)
        if wait_ready is not None:
            assert worker._process.pid == pid
            assert warmup.status(key[0], token)['status'] == 'absent'
            warmup.cancel(key[0], token)  # late picker cancellation cannot kill an owned job
            assert worker.is_alive()
        worker.start()
        assert worker.wait(60)
        result = worker.result()
        assert result['status'] == 'ready', result
        candidate = result['candidate']
        assert type(candidate) is Design
        assert result['candidate_transport'] == 'native_attachment_v1'
        assert len(candidate.feature_log) == len(base.feature_log) + 1
        assert result['source_assessment']['status'] == 'not_run'
        assert result['attachment_evaluation']['history_replayed'] is False
        assert assess_part_history(candidate, execute=execute_long, dependencies=dependencies)['status'] == 'verified'
        assert base.model_dump_json() == original
    finally:
        if worker is not None:
            worker.close()
            if wait_ready is not None:
                assert warmup._idle is not None and warmup._idle.process.pid == pid
            else:
                assert warmup._idle is None
            assert not worker.is_alive()  # its lease has ended; idle manager owns the process
        warmup.shutdown()


def test_idle_worker_cancellation_replacement_and_expiry_are_owned(monkeypatch):
    key = ('warm-document', 'session', 0, 'gold')
    try:
        token = ready(key)
        pid = warmup._idle.process.pid
        warmup.cancel('other-document', token)
        assert warmup.status(key[0], token)['status'] == 'ready'
        replacement = warmup.prepare(key)['warmup_id']
        assert warmup._idle.process.pid == pid
        assert warmup.status(key[0], token)['status'] == 'absent'
        warmup.cancel(key[0], token)
        assert warmup.status(key[0], replacement)['status'] != 'absent'
        warmup.cancel(key[0], replacement)
        assert warmup._idle.key is None and warmup._idle.process.pid == pid
        monkeypatch.setattr(warmup, 'IDLE_SECONDS', 0.05)
        token = warmup.prepare(key)['warmup_id']
        deadline = time.monotonic() + 5
        while warmup.status(key[0], token)['status'] != 'absent':
            assert time.monotonic() < deadline
            time.sleep(0.02)
        assert warmup._idle.key is None and warmup._idle.process.pid == pid
    finally:
        warmup.shutdown()


@pytest.mark.slow
def test_completed_worker_reuses_imports_but_accepts_a_new_captured_document():
    from multiprocessing.shared_memory import SharedMemory
    from experiments.nanoparticle_multi_distal_review import source
    from tests.test_part_attachment_append import operation
    base, selections = source(2)
    pid = None
    try:
        for index in range(2):
            captured = base.copy_with(id=str(uuid4()))
            key = (f'document-{index}', f'session-{index}', 7, 'gold')
            ready(key)
            current_pid = warmup._idle.process.pid
            assert pid is None or current_pid == pid
            pid = current_pid
            worker = EvaluationWorker(captured, operation(captured, selections), attachment_key=key)
            names = (worker._input.name, worker._output.name)
            try:
                worker.start()
                assert worker.wait(60)
                result = worker.result()
                assert result['status'] == 'ready', result
                assert result['candidate']['id'] == captured.id
                assert len(result['candidate']['feature_log']) == len(base.feature_log) + 1
                assert len(result['candidate']['nanoparticle_connection_versions']) == 1
            finally:
                worker.close()
            assert warmup._idle.process.pid == pid
            for name in names:
                with pytest.raises(FileNotFoundError):
                    SharedMemory(name=name)
    finally:
        warmup.shutdown()


@pytest.mark.slow
@pytest.mark.parametrize('cancel_early', [True, False])
def test_cancelled_or_failed_lease_is_reaped_instead_of_recycled(cancel_early):
    import multiprocessing
    from experiments.nanoparticle_multi_distal_review import source
    from tests.test_part_attachment_append import operation
    base, selections = source(2)
    key = ('failed-document', 'session', 7, 'gold')
    worker = None
    try:
        ready(key)
        pid = warmup._idle.process.pid
        request = operation(base, selections)
        request['request']['params']['overhang_id'] = 'missing-overhang'
        worker = EvaluationWorker(base, request, attachment_key=key)
        worker.start()
        if not cancel_early:
            assert worker.wait(60)
            assert worker.result()['status'] != 'ready'
        worker.close()
        assert warmup._idle is None
        assert pid not in {p.pid for p in multiprocessing.active_children()}
    finally:
        if worker is not None:
            worker.close()
        warmup.shutdown()


def test_preparation_route_checks_source_revision_and_particle_without_editing(monkeypatch):
    from types import SimpleNamespace
    from fastapi import HTTPException
    from backend.api import state
    from backend.api.routes_nanoparticle_attachment import prepare_attachment, PrepareAttachmentRequest
    from experiments.nanoparticle_multi_distal_review import source
    design, _ = source(2)
    original = design.model_dump_json()
    session = SimpleNamespace(design=design, revision=7, identity='session')
    monkeypatch.setattr(state, '_session', lambda: session)
    calls = []
    monkeypatch.setattr(warmup, 'prepare', lambda key, **kwargs: calls.append((key, kwargs)) or {'status': 'warming'})
    body = PrepareAttachmentRequest(expected_design_id=design.id, expected_revision=7)
    assert prepare_attachment('gold', body)['status'] == 'warming'
    assert calls[0][0][1:] == ('session', 7, 'gold')
    assert calls[0][1]['expected_source'] is design
    assert calls[0][1]['captured'] is not design
    for changes in ({'expected_design_id': 'other'}, {'expected_revision': 8}):
        with pytest.raises(HTTPException) as error:
            prepare_attachment('gold', body.model_copy(update=changes))
        assert error.value.status_code == 409
    with pytest.raises(HTTPException) as error:
        prepare_attachment('missing', body)
    assert error.value.status_code == 404
    assert len(calls) == 1 and design.model_dump_json() == original
