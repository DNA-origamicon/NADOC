"""Crash recovery cannot create parallel unsaved histories for a shared part."""
from backend.api import state, session_cache, shared_part_cache
from backend.api.doc_context import set_current_doc, reset_current_doc
from backend.api.crud import update_metadata, MetadataUpdateRequest
from backend.core.models import Design
import pytest


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(state, '_sessions', {})
    monkeypatch.setattr(state, '_recovery_conflicts', {})
    monkeypatch.setattr(session_cache, '_session_dir', tmp_path / '.session')
    monkeypatch.setattr(session_cache, '_strict_persistence', None)
    monkeypatch.setattr(shared_part_cache, '_written', {})
    (tmp_path / '.session').mkdir()


def use(doc, callback):
    token = set_current_doc(doc)
    try:
        return callback()
    finally:
        reset_current_doc(token)


def test_staggered_cache_writes_restore_one_latest_unsaved_owner(tmp_path):
    source = Design()
    use('one', lambda: state.load_design(source))
    use('two', lambda: state.load_design(source))
    use('one', lambda: update_metadata(MetadataUpdateRequest(name='First')))
    session_cache._write_doc('one')
    session_cache._write_doc('two')
    use('two', lambda: update_metadata(MetadataUpdateRequest(name='Second')))
    # Crash between writing the first and second window's cache.
    session_cache._write_doc('one')
    state._sessions.clear()
    assert session_cache.restore() == 2
    assert use('one', state.get_or_404).metadata.name == 'Second'
    assert use('one', state.get_or_404) is use('two', state.get_or_404)
    assert len(list((tmp_path / '.session' / shared_part_cache.DIRECTORY).glob('*.json.gz'))) == 1


def test_missing_owner_does_not_fall_back_to_stale_legacy_cache(tmp_path):
    source = Design()
    use('one', lambda: state.load_design(source))
    session_cache._write_doc('one')
    legacy = tmp_path / '.session' / 'one' / session_cache._DESIGN_FILE
    legacy.write_text(source.to_json())
    for file in (tmp_path / '.session' / shared_part_cache.DIRECTORY).glob('*.json.gz'):
        file.unlink()
    state._sessions.clear()
    assert session_cache.restore() == 0
    assert 'one' in state._recovery_conflicts
    assert legacy.exists()


def test_closed_handle_is_not_resurrected_by_owner_manifest(tmp_path):
    source = Design()
    use('one', lambda: state.load_design(source))
    use('two', lambda: state.load_design(source))
    session_cache._write_doc('one')
    session_cache._write_doc('two')
    state.drop_doc('one')
    session_cache._remove_doc_dir('one')
    state._sessions.clear()
    assert session_cache.restore() == 1
    assert state.list_doc_ids() == ['two']


def saved_part(tmp_path):
    from backend.core.document_operations import initialize
    from backend.core.project_revisions import refresh_active_revision
    source = Design()
    source.metadata.identity_last_known_path = 'part.nadoc'
    source = refresh_active_revision(tmp_path, initialize(source, identity='main', name='Main'))
    (tmp_path / 'part.nadoc').write_text(source.to_json())
    return source


def external_edit(tmp_path, source):
    from backend.core.document_operations import record
    from backend.core.project_revisions import refresh_active_revision
    updated = source.model_copy(update={'metadata': source.metadata.model_copy(update={'name': 'External repair'})})
    updated = record(source, updated, 'document-metadata',
                     {'before': {'name': source.metadata.name}, 'changes': {'name': 'External repair'}})
    saved = refresh_active_revision(tmp_path, updated)
    (tmp_path / 'part.nadoc').write_text(saved.to_json())
    return saved


@pytest.mark.parametrize('dirty', [False, True])
def test_restart_compares_shared_owner_with_external_publication(tmp_path, dirty):
    source = saved_part(tmp_path)
    use('one', lambda: state.load_design(source.model_copy(deep=True)))
    use('two', lambda: state.load_design(source.model_copy(deep=True)))
    if dirty:
        use('one', lambda: update_metadata(MetadataUpdateRequest(name='Unsaved work')))
    session_cache._write_doc('one')
    session_cache._write_doc('two')
    owner_path = next((tmp_path / '.session' / shared_part_cache.DIRECTORY).glob('*.json.gz'))
    owner_bytes = owner_path.read_bytes()
    saved = external_edit(tmp_path, source)
    file_bytes = (tmp_path / 'part.nadoc').read_bytes()
    state._sessions.clear()

    assert session_cache.restore() == (0 if dirty else 2)
    if dirty:
        assert set(state._recovery_conflicts) == {'one', 'two'}
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as error:
            use('fresh-browser', lambda: state.load_design(saved))
        assert error.value.status_code == 409
    else:
        assert use('one', state.get_or_404) == saved
        assert use('one', state.get_or_404) is use('two', state.get_or_404)
        # The restored version is savable against the real current branch.
        from backend.core.project_revisions import refresh_active_revision
        assert refresh_active_revision(tmp_path, use('one', state.get_or_404)) == saved
    assert owner_path.read_bytes() == owner_bytes
    assert (tmp_path / 'part.nadoc').read_bytes() == file_bytes


def test_restart_preserves_unsaved_owner_against_its_saved_base(tmp_path):
    source = saved_part(tmp_path)
    use('one', lambda: state.load_design(source.model_copy(deep=True)))
    use('one', lambda: update_metadata(MetadataUpdateRequest(name='Unsaved work')))
    expected = use('one', state.get_or_404)
    session_cache._write_doc('one')
    state._sessions.clear()
    assert session_cache.restore() == 1
    assert use('one', state.get_or_404) == expected


@pytest.mark.parametrize('bad_heads', ['[]', '{"project": null}', '{invalid json'])
def test_invalid_save_cursors_do_not_abort_recovery_or_hide_external_edits(tmp_path, bad_heads):
    source = saved_part(tmp_path)
    use('one', lambda: state.load_design(source.model_copy(deep=True)))
    use('one', lambda: update_metadata(MetadataUpdateRequest(name='Unsaved work')))
    session_cache._write_doc('one')
    (tmp_path / '.session' / 'one' / session_cache._WORKSPACE_HEADS_FILE).write_text(bad_heads)
    external_edit(tmp_path, source)
    state._sessions.clear()
    assert session_cache.restore() == 0
    assert 'one' in state._recovery_conflicts


def test_restart_preserves_undo_across_an_observed_save(tmp_path, monkeypatch):
    from backend.api import assembly
    from backend.api.routes_assembly_workspace import save_design_to_workspace, SaveDesignWorkspaceRequest
    monkeypatch.setattr(assembly, '_WORKSPACE_DIR', tmp_path)
    source = saved_part(tmp_path)
    use('one', lambda: state.load_design(source.model_copy(deep=True)))
    use('one', lambda: update_metadata(MetadataUpdateRequest(name='Saved edit')))
    save = lambda: save_design_to_workspace(SaveDesignWorkspaceRequest(path='part.nadoc', overwrite=True))
    use('one', save)
    use('one', state.undo)
    expected = use('one', state.get_or_404)
    session_cache._write_doc('one')
    state._sessions.clear()
    assert session_cache.restore() == 1
    assert use('one', state.get_or_404) == expected
    use('one', save)
    reopened = Design.from_json((tmp_path / 'part.nadoc').read_text())
    assert reopened.metadata.name == source.metadata.name
