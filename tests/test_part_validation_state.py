from uuid import uuid4
import pytest

from backend.api import doc_context, state
from backend.api import part_validation_state as evidence
from backend.core.models import Design
from backend.core.part_dependencies import Dependencies, Resource

pytestmark = pytest.mark.headless


@pytest.fixture
def session():
    doc = '__e2e__validation_state_' + str(uuid4())
    token = doc_context.set_current_doc(doc)
    prior = doc_context.current_request_revision()
    state.load_design(Design(id='empty'))
    with state._lock:
        current = state._session()
    try:
        yield current
    finally:
        with state._lock:
            evidence.invalidate(current)
            state._sessions.pop(doc, None)
        doc_context.reset_current_doc(token)
        doc_context.set_request_revision(prior)


def pending(session):
    ledger = evidence.ledger_for(session)
    subject = Resource('strand', 'a')
    inputs = ledger.capture('test', '1', subject, frozenset({subject}))
    return ledger, inputs


def test_native_replacement_invalidates_unknown_dependencies(session):
    with state._lock:
        ledger, inputs = pending(session)
        assert evidence.accept(session, ledger, inputs, ())
    state.set_design(Design(id='replacement'))
    with state._lock:
        assert not evidence.accept(session, ledger, inputs, ())
        assert ledger.revision == session.revision


def test_reviewed_unrelated_change_preserves_check_and_changed_input_rejects_it(session):
    with state._lock:
        ledger, inputs = pending(session)
        state._bump_revision(session, validation_changes=Dependencies(writes=frozenset({Resource('strand', 'b')})))
        assert evidence.accept(session, ledger, inputs, ())
        state._bump_revision(session, validation_changes=Dependencies(writes=frozenset({Resource('strand', 'a')})))
        assert not evidence.accept(session, ledger, inputs, ())


def test_failed_native_publication_retires_evidence_and_restores_document(session, monkeypatch):
    with state._lock:
        ledger, inputs = pending(session)
    before, revision = session.design, session.revision
    original = state._bump_revision
    def fail(current):
        original(current)
        raise RuntimeError('after revision assignment')
    monkeypatch.setattr(state, '_bump_revision', fail)
    with pytest.raises(RuntimeError, match='after revision'):
        state.set_design(Design(id='replacement'))
    assert session.design is before and session.revision == revision
    with state._lock:
        assert not evidence.accept(session, ledger, inputs, ())
        assert not ledger.publish(inputs, ())
        fresh, new_input = pending(session)
        assert evidence.accept(session, fresh, new_input, ())


def test_undo_and_redo_cannot_revive_old_evidence(session):
    with state._lock:
        ledger, inputs = pending(session)
    state.set_design(Design(id='replacement'))
    state.undo()
    with state._lock:
        assert not evidence.accept(session, ledger, inputs, ())
        fresh, new_input = pending(session)
    state.redo()
    with state._lock:
        assert not evidence.accept(session, fresh, new_input, ())


def test_unobserved_revision_rollback_and_other_owner_cannot_accept_report(session):
    with state._lock:
        ledger, inputs = pending(session)
        state._bump_revision(session)
        session.revision -= 1  # compatibility transaction restored its revision
        assert not evidence.accept(session, ledger, inputs, ())
        fresh, _ = pending(session)
        assert fresh is not ledger
        other = state._DesignSession(revision=session.revision)
        assert not evidence.accept(other, fresh, inputs, ())


def test_reopened_document_rejects_detached_owner_even_at_same_revision(session):
    with state._lock:
        ledger, inputs = pending(session)
    state.load_design(Design(id='another-part'))
    with state._lock:
        assert state._session() is not session
        assert not evidence.accept(session, ledger, inputs, ())
