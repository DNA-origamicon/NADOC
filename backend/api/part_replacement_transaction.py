"""Failure-atomic publication of an already prepared part replacement.

The host owns the state lock. Unlike callback recording, this transaction never
mutates the source Design, so rollback preserves its object identity as well as
the complete bounded undo/redo stacks. There is still only one undo snapshot.
"""

from backend.api import doc_context


def publish_replacement(session, candidate, *, publication_permit=None, atom_copies=None, model_copies=None):
    from backend.api import state
    from backend.api import part_publication_permit as permits
    from backend.api.part_group_organization_gate import require_group_publication
    from backend.api.part_immutable_storage import is_immutable, retained_history

    checked = None
    if publication_permit is None:
        state._require_compatibility_write("publish_replacement")
    if publication_permit is not None:
        if state._sessions.get(doc_context.get_current_doc()) is not session:
            from fastapi import HTTPException
            raise HTTPException(409, detail={"code": "source_changed", "detail": "The publication session is no longer current"})
        checked = permits.check_publication(publication_permit, doc_id=doc_context.get_current_doc(),
            session=session, candidate=candidate)
    require_group_publication(session.design, candidate, checked)

    before = session.design
    immutable = is_immutable(before) or is_immutable(candidate)
    occupancy = None
    # Publication chokepoint: no mutable candidate may add a second base to any
    # (helix, bp, direction) slot. Sealed revisions are never decoded in the parent
    # (immutable host invariant); that gated path is parked (re-plan R3) and must
    # check occupancy in its worker before it is re-enabled.
    if not immutable:
        from backend.api.assembly_edit_context import stamp_features
        stamp_features(before, candidate)
        from backend.api.part_occupancy_state import prepare
        try:
            occupancy = prepare(session, candidate)
        except ValueError:
            # Duplicate identities are handled by native structural checks;
            # never collapse them into an incremental ownership projection.
            occupancy = None
        state._assert_occupancy(candidate, before,
                                occupancy_result=occupancy.conflicts if occupancy else None)
    if immutable and checked is None:
        from fastapi import HTTPException
        raise HTTPException(409, detail={"code": "immutable_publication_scope", "detail": "Immutable content requires a registered publication permit"})
    next_history = retained_history(session, candidate, max_steps=state.MAX_UNDO_STEPS) if immutable else None
    snapshot = (state._snapshot_copy(before, **({'atom_copies': atom_copies} if atom_copies is not None else {}),
                    **({'model_copies': model_copies} if model_copies is not None else {}))
                if before is not None and not immutable else None)
    history, redo = list(session.history), list(session.redo)
    revision = session.revision
    request_revision = doc_context.current_request_revision()
    request_entry = doc_context.current_request_feature_log_entry_id()
    try:
        if checked is not None:
            permits.check_liveness(checked)
        if immutable:
            session.history.clear()
            session.history.extend(next_history)
        elif snapshot is not None:
            session.history.append(snapshot)
        session.redo.clear()
        session.design = candidate
        state._bump_revision(session)
        if checked is not None:
            if session.revision != revision + 1 or doc_context.current_request_revision() != session.revision:
                raise RuntimeError("Registered publication did not assign exactly one revision")
            permits.consume_publication(publication_permit, checked)
        if occupancy is not None:
            occupancy.adopt(session)
        return session.revision
    except BaseException:
        from backend.api.part_validation_state import invalidate
        invalidate(session)
        session.design = before
        session.history.clear()
        session.history.extend(history)
        session.redo.clear()
        session.redo.extend(redo)
        session.revision = revision
        doc_context.set_request_revision(request_revision)
        doc_context.set_request_feature_log_entry_id(request_entry)
        raise
