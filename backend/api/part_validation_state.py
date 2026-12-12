"""Lock-owned, disposable validation evidence for the native part session.

This is not persisted or part of Undo. Mutation paths without a reviewed change
contract invalidate all results. Capture/adoption callers must hold state._lock;
workers receive immutable CheckInput values, never the mutable session/model.
"""
from backend.core.incremental_validation import ValidationLedger
from backend.core.part_dependencies import Dependencies


def ledger_for(session):
    ledger = session.validation_ledger
    if ledger is None or ledger.revision != session.revision:
        # Covers legacy revision assignment and rollback before next capture.
        invalidate(session)
        ledger = session.validation_ledger = ValidationLedger(session.revision)
    return ledger


def advance(session, revision, changes=None):
    """Called at the native revision boundary; no evidence, no extra allocation."""
    session.occupancy_evidence = None
    session.display_transition = None
    ledger = session.validation_ledger
    if ledger is None:
        return
    ledger = ledger_for(session)
    ledger.advance(session.revision, revision, changes if changes is not None else Dependencies(known=False))


def invalidate(session):
    session.occupancy_evidence = None
    session.display_transition = None
    ledger = session.validation_ledger
    if ledger is not None:
        ledger.invalidate()
        session.validation_ledger = None


def accept(session, ledger, inputs, issues, *, doc_id=None):
    """Never adopt a detached worker's report into another lifetime/revision."""
    from backend.api import state
    from backend.api.doc_context import get_current_doc
    if state._sessions.get(get_current_doc() if doc_id is None else doc_id) is not session:
        return False
    if session.validation_ledger is not ledger or ledger.revision != session.revision:
        return False
    return ledger.publish(inputs, issues)
