"""One part owner, cross-handle edits, and chronological cross-loadout undo."""
from contextlib import contextmanager

import pytest

from backend.api import state, doc_context
from backend.core.models import Design
from backend.core.document_operations import initialize
from backend.api.routes_design_loadouts import create_loadout, select_loadout, LoadoutCreateBody


@contextmanager
def document(identity):
    token = doc_context.set_current_doc(identity)
    try:
        yield
    finally:
        doc_context.reset_current_doc(token)


@pytest.fixture(autouse=True)
def isolated_registry(monkeypatch):
    monkeypatch.setattr(state, '_sessions', {})
    monkeypatch.setattr(state, '_recovery_conflicts', {})


def rename(name):
    from backend.api.crud import update_metadata, MetadataUpdateRequest
    return update_metadata(MetadataUpdateRequest(name=name))


def test_reopening_part_joins_unsaved_edits_and_shared_undo():
    baseline = Design()
    original_name = baseline.metadata.name
    disk = baseline.model_copy(deep=True)
    with document('one'):
        state.load_design(baseline)
        rename('first edit')
    with document('two'):
        opened = state.load_design(disk)
        assert opened.metadata.name == 'first edit'
        assert state.undo_depth() == 1
        rename('second edit')
    with document('one'):
        assert state.get_or_404().metadata.name == 'second edit'
        state.undo()
        assert state.get_or_404().metadata.name == 'first edit'
    with document('two'):
        state.undo()
        assert state.get_or_404().metadata.name == original_name
        state.redo()
    with document('one'):
        assert state.get_or_404().metadata.name == 'first edit'


def test_open_refuses_external_revision_instead_of_silently_joining_old_owner(tmp_path, monkeypatch):
    from fastapi import HTTPException
    from backend.api import assembly
    from backend.core.project_revisions import refresh_active_revision
    from backend.core.document_operations import record
    monkeypatch.setattr(assembly, '_WORKSPACE_DIR', tmp_path)
    baseline = refresh_active_revision(tmp_path, initialize(Design(), identity='main', name='Main'))
    with document('one'):
        state.load_design(baseline.model_copy(deep=True))
        rename('Unsaved edit')
        working = state.get_or_404()
    changed = baseline.model_copy(update={'metadata': baseline.metadata.model_copy(update={'name': 'External edit'})})
    changed = record(baseline, changed, 'document-metadata',
                     {'before': {'name': baseline.metadata.name}, 'changes': {'name': 'External edit'}})
    published = refresh_active_revision(tmp_path, changed)
    with document('fresh-browser'), pytest.raises(HTTPException) as error:
        state.load_design(published)
    assert error.value.status_code == 409
    assert error.value.detail['code'] == 'part_recovery_conflict'
    with document('one'):
        assert state.get_or_404() is working
        assert state.undo_depth() == 1


def test_reopening_saved_part_retains_a_new_unsaved_loadout(tmp_path):
    from backend.core.project_revisions import refresh_active_revision
    baseline = refresh_active_revision(tmp_path, initialize(Design(), identity='main', name='Main'))
    with document('one'):
        state.load_design(baseline.model_copy(deep=True))
        create_loadout(LoadoutCreateBody(name='Unsaved alternative'))
        current = state.get_or_404()
    with document('two'):
        assert state.load_design(baseline) is current


def test_reopening_after_unsaved_undo_keeps_session_observed_save_cursor(tmp_path, monkeypatch):
    from backend.api import assembly
    from backend.api.routes_assembly_workspace import save_design_to_workspace, SaveDesignWorkspaceRequest
    monkeypatch.setattr(assembly, '_WORKSPACE_DIR', tmp_path)
    with document('one'):
        state.load_design(initialize(Design(), identity='main', name='Main'))
        save = lambda: save_design_to_workspace(SaveDesignWorkspaceRequest(path='part.nadoc', overwrite=True))
        save()
        rename('Saved edit')
        save()
        disk = Design.from_json((tmp_path / 'part.nadoc').read_text())
        state.undo()
        current = state.get_or_404()
    with document('two'):
        assert state.load_design(disk) is current
        assert current.metadata.name != 'Saved edit'


def test_navigation_preserves_one_chain_across_loadouts():
    with document('one'):
        state.load_design(initialize(Design(), identity='main', name='Main'))
        create_loadout(LoadoutCreateBody(name='Alternative'))
        other = state.get_or_404().active_loadout_id
        select_loadout('main')
        state.clear_history()
        rename('Main edit')
        select_loadout(other)
        rename('Other edit')
        assert state.undo_depth() == 2
        state.undo()
        assert state.get_or_404().metadata.name != 'Other edit'
        state.undo()
        assert state.get_or_404().active_loadout_id == 'main'
        assert state.get_or_404().metadata.name != 'Main edit'
        select_loadout(other)
        assert state.redo_depth() == 2
        state.redo()
        state.redo()
        assert state.get_or_404().metadata.name == 'Other edit'
        select_loadout('main')
        assert state.get_or_404().metadata.name == 'Main edit'


def test_opening_another_part_or_closing_handle_does_not_clear_sibling():
    first = Design()
    for handle in ('one', 'two'):
        with document(handle):
            state.load_design(first)
    with document('one'):
        state.load_design(Design())
    with document('two'):
        assert state.get_or_404().id == first.id

    with document('one'):
        state.load_design(first)
        state.close_session()
    with document('two'):
        assert state.get_or_404().id == first.id


def test_internal_candidate_build_does_not_edit_or_join_live_source():
    from backend.api.headless_build import scratch_session
    with document('editor'):
        original = Design()
        state.load_design(original)
        with scratch_session():
            state.load_design(original.model_copy(deep=True))
            rename('Candidate')
            assert doc_context.get_current_doc() not in state.list_doc_ids()
        assert state.get_or_404().metadata.name != 'Candidate'
        assert state.undo_depth() == 0


def test_reopened_handle_cannot_revive_an_async_publication_permit():
    from fastapi import HTTPException
    source = Design()
    with document('first'):
        state.load_design(source)
        identity = state._sessions['first'].identity
    with document('second'):
        state.load_design(source)
    state.drop_doc('first')
    with document('first'):
        state.load_design(source)
        with state._lock, pytest.raises(HTTPException) as failure:
            state._session_for_identity(identity)
        assert failure.value.status_code == 409


def test_cross_loadout_undo_save_preserves_inactive_branch_revision(tmp_path, monkeypatch):
    from backend.api import assembly
    from backend.api.routes_assembly_workspace import save_design_to_workspace, SaveDesignWorkspaceRequest
    from backend.core.project_revisions import ProjectRevisionStore
    from backend.core.design_loadouts import decode_snapshot
    monkeypatch.setattr(assembly, '_WORKSPACE_DIR', tmp_path)
    with document('editor'):
        state.load_design(initialize(Design(), identity='main', name='Main'))
        create_loadout(LoadoutCreateBody(name='Alternative'))
        other = state.get_or_404().active_loadout_id
        select_loadout('main')
        save = lambda: save_design_to_workspace(SaveDesignWorkspaceRequest(path='part.nadoc'))
        save()
        state.clear_history()
        rename('Main edit')
        save()
        select_loadout(other)
        rename('Other edit')
        save()
        state.undo()
        save()
        state.undo()
        save()
        saved = Design.from_json((tmp_path / 'part.nadoc').read_text())
        store = ProjectRevisionStore(tmp_path)
        for branch in saved.loadouts:
            snapshot = decode_snapshot(branch.design_snapshot_gz_b64).model_copy(
                update={'loadouts': [], 'active_loadout_id': None, 'last_editable_loadout_id': None})
            assert snapshot == store.load_design(saved.id, branch.head_revision_id)
            assert snapshot.metadata.name not in {'Main edit', 'Other edit'}


def test_remote_handle_receives_same_owner_revision_without_serializing_design():
    from backend.api.shared_part_sessions import status
    source = Design()
    with document('first'):
        state.load_design(source)
    with document('second'):
        state.load_design(source.model_copy(deep=True))
    with state._lock:
        before = status(state, 'first')
        assert status(state, 'second') == before
    with document('second'):
        rename('Remote edit')
    with state._lock:
        first, second = status(state, 'first'), status(state, 'second')
    assert first == second
    assert first['revision'] == before['revision'] + 1
    assert first['undo_depth'] == 1
    assert set(first) == {'design_id', 'owner_id', 'revision', 'undo_depth', 'redo_depth'}


def test_shared_save_as_detaches_only_the_saving_handle(tmp_path, monkeypatch):
    from backend.api import assembly
    from backend.api.routes_assembly_workspace import save_design_to_workspace, SaveDesignWorkspaceRequest
    monkeypatch.setattr(assembly, '_WORKSPACE_DIR', tmp_path)
    source = Design()
    with document('first'):
        state.load_design(source)
        save_design_to_workspace(SaveDesignWorkspaceRequest(path='original.nadoc'))
        rename('Live edit')
    with document('second'):
        state.load_design(source)
        save_design_to_workspace(SaveDesignWorkspaceRequest(path='copy.nadoc'))
        assert state.get_or_404().id != source.id
        assert state.undo_depth() == 0
    with document('first'):
        assert state.get_or_404().id == source.id
        assert state.get_or_404().metadata.name == 'Live edit'
        state.undo()
        assert state.get_or_404().metadata.name != 'Live edit'


def test_known_sibling_save_is_accepted_but_unrecorded_file_change_is_not(tmp_path, monkeypatch):
    from backend.api import assembly
    from backend.api.shared_part_sessions import known_saved_source
    from backend.api.routes_assembly_workspace import save_design_to_workspace, SaveDesignWorkspaceRequest
    monkeypatch.setattr(assembly, '_WORKSPACE_DIR', tmp_path)
    with document('editor'):
        state.load_design(Design())
        save_design_to_workspace(SaveDesignWorkspaceRequest(path='part.nadoc'))
        rename('Saved edit')
        save_design_to_workspace(SaveDesignWorkspaceRequest(path='part.nadoc'))
        rename('Unsaved edit')
        draft = state.get_or_404()
        file = tmp_path / 'part.nadoc'
        assert known_saved_source(state, 'editor', file, draft, tmp_path)
        changed = Design.from_json(file.read_text())
        changed.metadata.name = 'External unrecorded change'
        file.write_text(changed.to_json())
        assert not known_saved_source(state, 'editor', file, draft, tmp_path)
