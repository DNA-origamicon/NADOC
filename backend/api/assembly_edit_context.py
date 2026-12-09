"""Part-owned editing against a frozen, read-only assembly context.

Sessions are document-local drafts. Publication uses ordinary part Save and
recorded assembly source replacement commands; replay never writes source files.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from hashlib import sha256
from threading import RLock
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.api import assembly_state, doc_context, state
from backend.core.assembly_source_versions import design_digest, pin_source
from backend.core.models import Design

router = APIRouter()
_lock = RLock()
_sessions = {}
_publishing = ContextVar("context_publication", default=False)


@contextmanager
def document(doc):
    token = doc_context.set_current_doc(doc)
    try:
        yield
    finally:
        doc_context.reset_current_doc(token)


@dataclass
class EditSession:
    assembly_doc: str
    assembly: object
    assembly_revision: int
    instance_id: str
    target_ids: list
    source_path: str | None
    file_hash: str | None
    context: dict
    view: dict
    baseline: str
    history_count: int = 0
    closed: bool = False
    saving: bool = False


class SaveEdit(BaseModel):
    finish: bool = False
    return_delta: bool = False
    geometry_revision: int | None = None


class BeginEdit(BaseModel):
    instance_id: str
    view: dict = Field(default_factory=dict)


def _session():
    session = _sessions.get(doc_context.get_current_doc())
    if session is None or session.closed:
        raise HTTPException(409, detail='This assembly editing session has ended or expired. Your part draft is retained; reopen the assembly to start a new context.')
    return session


def _hash(path):
    return sha256(path.read_bytes()).hexdigest()


def _file(path):
    from backend.api.routes_assembly_workspace import _safe_workspace_path
    return _safe_workspace_path(path)


def _describe(session):
    design = state.get_or_404()
    return {'context': session.context, 'view': session.view,
            'assembly_doc': session.assembly_doc, 'source_path': session.source_path,
            'target_ids': session.target_ids, 'part_name': design.metadata.name,
            'dirty': design_digest(design) != session.baseline}


@router.post('/assembly/edit-context')
def begin(body: BeginEdit):
    from backend.api.assembly import _find_instance, _load_design_from_source, _assembly_source_path
    assembly, revision = assembly_state.copy_for_persist()
    if assembly is None:
        raise HTTPException(404, detail='No assembly is open')
    if assembly.feature_log_cursor != -1:
        raise HTTPException(409, detail='Return to the latest assembly feature before editing a source part.')
    inst = _find_instance(assembly, body.instance_id)
    design = _load_design_from_source(inst.source, _assembly_source_path(assembly))
    if inst.cluster_transform_overrides or inst.joint_states:
        raise HTTPException(409, detail='This instance has legacy internal pose overrides. Edit its source separately or use an instance without overrides; contextual editing cannot silently bake these into the part.')
    path = inst.source.path if inst.source.type == 'file' else None
    file_hash = None
    if path:
        file = _file(path)
        if not file.is_file():
            raise HTTPException(409, detail='The source file is missing. Restore it before editing in context.')
        disk = Design.from_json(file.read_text(encoding='utf-8'))
        if design_digest(disk) != design_digest(design):
            raise HTTPException(409, detail='The assembly references a different source revision than the source file. Update the assembly source before editing in context.')
        file_hash = _hash(file)
    targets, manifest, instances = [], [], []
    for other in assembly.instances:
        source = _load_design_from_source(other.source, _assembly_source_path(assembly))
        same = (other.source.type == 'file' and other.source.path == path) if path else (
            other.source.type == 'inline' and source.id == design.id)
        if same:
            if design_digest(source) != design_digest(design):
                raise HTTPException(409, detail='Instances of this source use different revisions. Reconcile their revisions before editing the shared source.')
            targets.append(other.id)
        manifest.append({'instance_id': other.id, 'name': other.name, 'visible': other.visible, 'source_id': source.id,
                         'source_revision': design_digest(source), 'transform': other.transform.model_dump(mode='json'),
                         'source_path': other.source.path if other.source.type == 'file' else None,
                         'joint_states': dict(other.joint_states),
                         'cluster_transform_overrides': [c.model_dump(mode='json') for c in other.cluster_transform_overrides]})
        instances.append(other.model_copy(update={'source': pin_source(other.source, source)}))
    context = {'id': str(uuid4()), 'assembly_id': assembly.id, 'assembly_name': assembly.metadata.name,
               'assembly_revision': revision, 'primary_instance_id': inst.id,
               'instance_name': inst.name, 'instances': manifest}
    part_doc = f'context-{uuid4()}'
    session = EditSession(doc_context.get_current_doc(), assembly, revision, inst.id,
                          targets, path, file_hash, context, body.view, design_digest(design))
    session.history_count = len(assembly.feature_log)
    with _lock, document(part_doc):
        # Loading preserves upstream history exactly; no import/capture feature.
        design = state.load_design(design.model_copy(deep=True))
        assembly_state.load_assembly(assembly.model_copy(update={'instances': instances}))
        _sessions[part_doc] = session
    with document(part_doc):
        return {'doc_id': part_doc, 'context_id': context['id'],
                'session': _describe(session), 'design': design.model_dump(mode='json'),
                'revision': state.revision()}


@router.get('/design/assembly-context')
def describe():
    with _lock:
        return _describe(_session())


@router.post('/design/assembly-context/save')
def save(body: SaveEdit = None):
    with _lock:
        session = _session()
        with state._lock:
            session.saving = True
        token = _publishing.set(True)
        previous_file_hash, previous_baseline = session.file_hash, session.baseline
        try:
            draft_revision = state.revision()
            result = _save(session)
            result["geometry_reusable"] = bool(body and body.geometry_revision is not None
                                               and body.geometry_revision == draft_revision)
            if body and body.return_delta:
                from backend.api.assembly_context_return import return_delta
                with document(session.assembly_doc):
                    result['assembly_delta'] = return_delta(assembly_state.get_or_404(), session.history_count)
            if body and body.finish:
                session.closed = True
                session.assembly = None
            return result
        except Exception as exc:
            if session.file_hash != previous_file_hash or session.baseline != previous_baseline:
                detail = exc.detail if isinstance(exc, HTTPException) else str(exc)
                raise HTTPException(409, detail=f'Save partly completed: source or assembly state was updated, but publication or persistence did not finish. Your draft is retained. Retry Save to finish, or resolve the reported conflict: {detail}') from exc
            raise
        finally:
            _publishing.reset(token)
            session.saving = False


def _save(session):
    from backend.api.assembly import PatchInstanceDesignRequest
    from backend.api.assembly_source_update_command import update_instance_sources
    from backend.api.routes_assembly_workspace import save_design_to_workspace, SaveDesignWorkspaceRequest, save_assembly_snapshot, SaveAssemblyRequest
    with _lock:
        session = _session()
        draft, revision = state.copy_for_persist()
        if draft is None:
            raise HTTPException(409, detail='The editable part is no longer open')
        if draft.feature_log_cursor != -1 or draft.feature_log_sub_cursor is not None:
            raise HTTPException(409, detail='Return to the latest part feature before saving.')
        with document(session.assembly_doc):
            with assembly_state._lock:
                live = assembly_state._session()
                if live.revision != session.assembly_revision or live.assembly != session.assembly:
                    raise HTTPException(409, detail='The assembly changed during editing. Your draft is retained. Return without saving and start a fresh context.')
            # begin() already captured an independent pre-state; publication
            # rechecks both its contents and revision under the assembly lock.
            source, source_revision = session.assembly, session.assembly_revision
        if design_digest(draft) == session.baseline:
            with document(session.assembly_doc):
                if session.view.get('assemblyPath'):
                    save_assembly_snapshot(session.assembly, SaveAssemblyRequest(path=session.view['assemblyPath']))
            return _describe(session)
        if session.source_path:
            file = _file(session.source_path)
            if not file.is_file() or _hash(file) != session.file_hash:
                from backend.api import assembly as assembly_api
                from backend.api.shared_part_sessions import known_saved_source
                if not known_saved_source(state, doc_context.get_current_doc(), file, draft, assembly_api._WORKSPACE_DIR):
                    raise HTTPException(409, detail='The source file changed during editing. Your draft is retained; resolve the source conflict before saving.')
            save_design_to_workspace(SaveDesignWorkspaceRequest(path=session.source_path, overwrite=True))
            session.file_hash = _hash(file)  # permits retry if assembly publication fails
            # Publish exactly the saved artifact, not a concurrent draft.
            draft = Design.from_json(file.read_text(encoding='utf-8'))
        # These are the same commands exposed by the ordinary source-update UI.
        # One assembly undo boundary, with each affected instance fully recorded.
        replacement = PatchInstanceDesignRequest(content=draft.to_json())
        with document(session.assembly_doc):
            update_instance_sources(session.target_ids, replacement,
                                    source=source, expected_revision=source_revision)
            session.assembly, session.assembly_revision = assembly_state.copy_for_persist()
            session.baseline = design_digest(draft)
            if session.view.get('assemblyPath'):
                save_assembly_snapshot(session.assembly, SaveAssemblyRequest(path=session.view['assemblyPath']))
        session.baseline = design_digest(draft)
        return _describe(session)


@router.post('/design/assembly-context/recover')
def recover():
    """Detach an ended session's retained draft without changing its history."""
    with _lock:
        doc = doc_context.get_current_doc()
        session = _sessions.get(doc)
        if session is not None and (not session.closed or session.saving):
            raise HTTPException(409, detail='End the live context session before recovering its draft as a separate part.')
        state.get_or_404()
        retire_document(doc)
        return {'recovered': True}


@router.post('/design/assembly-context/discard')
def discard():
    with _lock:
        session = _session()
        session.closed = True
        session.assembly = None
        # Retain the isolated draft for recovery (including an open cadnano tab).
        # It can no longer publish to the source or assembly.
        return {'assembly_doc': session.assembly_doc}


def stamp_features(before, after):
    """Attach factual context to newly recorded operations, never synthesize rows."""
    session = _sessions.get(doc_context.get_current_doc())
    if session is None or session.closed or before is None:
        return
    def entries(design):
        for entry in design.feature_log:
            yield entry
            yield from getattr(entry, 'children', [])
    from backend.core.part_overlay_commands import command_input
    old = {entry.id: entry for entry in entries(before)}
    for entry in entries(after):
        previous = old.get(entry.id)
        # A feature-input edit retains the feature ID. Record its new context
        # too, while unchanged downstream replay rows retain their provenance.
        if previous is None or command_input(previous) != command_input(entry):
            recorded = session.context.copy()
            prior = getattr(previous, 'assembly_context', None)
            if prior and prior.get('id') != recorded['id']:
                recorded['previous_contexts'] = [*prior.get('previous_contexts', []),
                    {key: value for key, value in prior.items() if key != 'previous_contexts'}]
            elif prior and prior.get('previous_contexts'):
                recorded['previous_contexts'] = prior['previous_contexts']
            entry.assembly_context = recorded


def require_editable(operation, doc_id):
    session = _sessions.get(doc_id)
    if session is not None and not session.saving and operation in {'close_session', 'drop_doc'}:
        return
    if session is not None and not _publishing.get() and operation == 'copy_for_workspace_save':
        raise HTTPException(409, detail='Save this part through Edit in assembly context so all source references update together.')
    if session is not None and not _publishing.get() and (session.closed or session.saving):
        raise HTTPException(409, detail='This contextual part is saving or its session has ended. Wait for Save to finish, or reopen the source part.')


def retire_document(doc_id):
    _sessions.pop(doc_id, None)
