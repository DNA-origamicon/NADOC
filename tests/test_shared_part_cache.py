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
