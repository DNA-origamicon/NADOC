"""A prepared input substitutes copying only for the identical live owner."""
from types import SimpleNamespace
from uuid import uuid4

import pytest

from backend.api import attachment_capture, state, doc_context
from backend.api.part_evaluation import EvaluationRequest
from backend.core.part_command_errors import CommandContractError
from tests.test_part_attachment_append import attachment_source as source_fixture

attachment_source = source_fixture

pytestmark = [pytest.mark.headless, pytest.mark.slow]


def request(source, selections, revision=7):
    return EvaluationRequest(operation='append', kind='nanoparticle-attach-overhang',
        expected_revision=revision, params={'nanoparticle_id': 'gold',
            'overhang_id': selections[0][0], 'strand_id': selections[0][1]})


def test_prepared_capture_retains_source_isolation_and_uses_current_ownership(attachment_source, monkeypatch):
    from backend.api import nanoparticle_attachment_warmup as warmup
    source, selections = attachment_source
    captured = attachment_capture.capture_source(source)
    session = SimpleNamespace(design=source, revision=7, identity='session')
    observed = []

    def available(key, **options):
        observed.append((key, options))
        return captured

    monkeypatch.setattr(warmup, 'prepared_capture', available)
    result = attachment_capture.prepared_for_request(session, request(source, selections),
        doc_id='document', policy_generation=3)
    assert result is captured and result is not source
    assert observed == [(('document', 'session', 7, 'gold'), {'source': source, 'policy_generation': 3})]
    assert result.nanoparticles[0] is not source.nanoparticles[0]
    assert result.strands[0] is not source.strands[0]


def test_picker_and_cold_attachment_use_same_unbudgeted_source_capture(attachment_source, monkeypatch):
    from backend.core import part_verification_capture
    from backend.api import part_evaluation_capture
    source, selections = attachment_source
    original = part_verification_capture.capture
    observed = []

    def capture(design, **kwargs):
        observed.append(kwargs)
        return original(design, **kwargs)

    monkeypatch.setattr(part_verification_capture, 'capture', capture)
    first = attachment_capture.capture_source(source)
    second = part_evaluation_capture.capture_for_evaluation(source,
        request=request(source, selections), revision=7)
    assert first == second and first is not second
    assert observed == [{'preserve_entry_types': True}] * 2


def test_stale_request_or_disabled_native_command_cannot_reuse_capture(attachment_source, monkeypatch):
    from backend.api import nanoparticle_attachment_warmup as warmup, part_evaluation_capture as rollout
    source, selections = attachment_source
    session = SimpleNamespace(design=source, revision=7, identity='session')
    monkeypatch.setattr(warmup, 'prepared_capture', lambda *_a, **_k: pytest.fail('Invalid request reused capture'))
    with pytest.raises(CommandContractError):
        attachment_capture.prepared_for_request(session, request(source, selections, 6),
            doc_id='document', policy_generation=3)
    monkeypatch.setattr(rollout, 'NP_FITTING_APPEND_ENABLED', False)
    with pytest.raises(CommandContractError):
        attachment_capture.prepared_for_request(session, request(source, selections),
            doc_id='document', policy_generation=3)
    assert attachment_capture.prepared_for_request(session, EvaluationRequest(operation='verify'),
        doc_id='document', policy_generation=3) is None


def test_state_admits_selected_request_without_copying_prepared_source_again(attachment_source, monkeypatch):
    from backend.api import nanoparticle_attachment_warmup as warmup, part_evaluation_capture as rollout
    source, selections = attachment_source
    captured = attachment_capture.capture_source(source)
    document = '__attachment_capture_test__' + str(uuid4())
    token = doc_context.set_current_doc(document)
    try:
        state.load_design(source.model_copy(deep=True))
        live, revision = state.get_design_with_revision()

        def available(key, **options):
            assert state._lock.locked()
            assert key == (document, state._session().identity, revision, 'gold')
            assert options['source'] is live
            return captured

        monkeypatch.setattr(warmup, 'prepared_capture', available)
        monkeypatch.setattr(rollout, 'capture', lambda *_a, **_k: pytest.fail('Prepared source copied twice'))
        original, reused, captured_revision, session_identity, admission = state.capture_design_for_evaluation(
            request(live, selections, revision), include_admission=True,
            expected_source=live, expected_session_identity=state._session().identity)
        assert original is live and reused is captured and captured_revision == revision
        assert session_identity == state._session().identity and admission is not None
    finally:
        with state._lock:
            state._sessions.pop(document, None)
        doc_context.reset_current_doc(token)
