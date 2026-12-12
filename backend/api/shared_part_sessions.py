"""Lock-owned binding of editor handles to one live part and undo chain.

Document handles still own their assembly context and request permissions. Only
part content is shared. Opening another file detaches that handle, never replaces
the part being edited by its siblings.
"""
from contextlib import contextmanager
from threading import Lock
from weakref import WeakValueDictionary
from uuid import uuid4

from backend.api.part_immutable_storage import content_identity

_save_locks = WeakValueDictionary()
_save_registry_lock = Lock()


def owner(session):
    return session._owner if isinstance(session, PartHandle) else session


class PartHandle:
    """Shared content with a distinct handle lifetime for async commit guards."""

    def __init__(self, session):
        object.__setattr__(self, '_owner', owner(session))
        object.__setattr__(self, 'identity', str(uuid4()))

    def __getattr__(self, key):
        return getattr(self._owner, key)

    def __setattr__(self, key, value):
        if key in {'identity', '_owner'}:
            object.__setattr__(self, key, value)
        else:
            setattr(self._owner, key, value)


@contextmanager
def save_lock(identity):
    """Serialize revision publication and portable-file replacement together."""
    with _save_registry_lock:
        lock = _save_locks.get(identity)
        if lock is None:
            lock = Lock()
            _save_locks[identity] = lock
    with lock:
        yield


def bind(state, doc_id, design):
    """Join a live owner by part identity; never reload over its unsaved edits."""
    previous = state._sessions.get(doc_id)
    transient = bool(previous and previous.transient)
    if design is not None and not transient:
        from fastapi import HTTPException
        for conflict in state._recovery_conflicts.values():
            if conflict['design_id'] == design.id:
                raise HTTPException(409, detail=conflict)
        for session in state._sessions.values():
            if not session.transient and session.design is not None and content_identity(session.design) == content_identity(design):
                if design.loadouts and session.design.loadouts:
                    incoming = {b.id: b.head_revision_id for b in design.loadouts}
                    current = {b.id: b.head_revision_id for b in session.design.loadouts}
                    if any(head is not None and head != current.get(branch)
                           for branch, head in incoming.items()):
                        from backend.api import assembly
                        from backend.api.part_session_recovery import observed_saved_file, saved_ancestor
                        from backend.core.project_revisions import ProjectRevisionStore
                        store = ProjectRevisionStore(assembly._WORKSPACE_DIR)
                        known = {branch: heads for (identity, branch), heads in session.workspace_heads.items()
                                 if identity == design.id}
                        try:
                            compatible = (observed_saved_file(design, known, store)
                                          or saved_ancestor(design, session.design, store))
                        except (OSError, ValueError):
                            compatible = False
                        if not compatible:
                            raise HTTPException(409, detail={
                                'code': 'part_recovery_conflict', 'design_id': design.id,
                                'detail': 'The saved part changed outside this editing session. '
                                          'The open edits and saved file were preserved; resolve '
                                          'which version to keep before reopening this part.'})
                handle = previous if previous is not None and owner(previous) is owner(session) else PartHandle(session)
                state._sessions[doc_id] = handle
                return handle, False
    session = state._DesignSession(revision=previous.revision if previous else 0, transient=transient)
    session.design = design
    state._sessions[doc_id] = session
    return session, True


def detach(state, doc_id):
    """Leave an owner without clearing any other handle's content or undo."""
    previous = state._sessions.get(doc_id)
    session = state._DesignSession(revision=previous.revision if previous else 0)
    state._sessions[doc_id] = session
    return session


def replacement_owner(state, doc_id, session, candidate):
    """A replacement may not establish a second writable owner for an identity."""
    if session.transient:
        return session
    from fastapi import HTTPException
    for conflict in state._recovery_conflicts.values():
        if conflict['design_id'] == content_identity(candidate):
            raise HTTPException(409, detail=conflict)
    for other in state._sessions.values():
        if owner(other) is not owner(session) and not other.transient and other.design is not None and content_identity(other.design) == content_identity(candidate):
            raise HTTPException(409, detail={'code': 'part_already_open',
                'detail': 'This part already has a live editing history. Open it to join that history before editing.'})
    if session.design is not None and content_identity(session.design) != content_identity(candidate):
        if any(key != doc_id and owner(other) is owner(session) for key, other in state._sessions.items()):
            raise HTTPException(409, detail={'code': 'shared_part_identity',
                'detail': 'Open the replacement part or use Save As; an edit cannot replace the identity shared by other editors.'})
    return session


def status(state, doc_id):
    """Constant-size version receipt; caller owns the state lock."""
    session = state._sessions.get(doc_id)
    if session is None or session.design is None:
        return None
    return {"design_id": content_identity(session.design), "owner_id": owner(session).identity,
            "revision": session.revision,
            "undo_depth": len(session.history), "redo_depth": len(session.redo)}


def known_saved_source(state, doc_id, file, draft, workspace):
    """Accept a sibling save only when exact bytes reproduce an observed head."""
    from backend.core.models import Design
    from backend.core.project_revisions import ProjectRevisionStore
    from backend.api.part_session_recovery import saved_ancestor
    try:
        saved = Design.from_json(file.read_text(encoding='utf-8'))
        known = state.workspace_heads_for_doc(doc_id).get(draft.id, {})
        return (saved.id == draft.id and bool(saved.loadouts)
                and all(branch.head_revision_id in known.get(branch.id, []) for branch in saved.loadouts)
                and saved_ancestor(saved, draft, ProjectRevisionStore(workspace)))
    except (OSError, ValueError):
        return False
