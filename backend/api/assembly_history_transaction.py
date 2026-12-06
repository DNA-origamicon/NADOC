"""Atomic publication boundary for assembly history operations.

This is recovery-history evaluation, not independent process verification.
Legacy snapshot anchors retain their existing qualification status.
"""

from backend.api import assembly_state


def apply_history_change(evaluate, *, source=None, expected_revision=None):
    """Evaluate in a disposable session, then publish exactly one undo step.

    Only in-memory history commands belong here. Source-file mutations must
    first acquire a separate versioned source publication contract.
    """
    if source is None and expected_revision is None:
        source, revision = assembly_state.copy_for_persist()
    elif source is not None and expected_revision is not None:
        # A composing command may already own an independent captured source.
        # Publication still compares this exact source and revision under lock.
        revision = expected_revision
    else:
        raise ValueError("Provide both a captured assembly and its revision")
    if source is None:
        assembly_state.get_or_404()
    with assembly_state.isolated_evaluation(source):
        evaluate()
        candidate = assembly_state.get_or_404()
    return assembly_state.publish_candidate(
        candidate, source=source, expected_revision=revision
    )
