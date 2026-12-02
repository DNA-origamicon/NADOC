"""Publishing a repaired part must not leave the workspace unable to save it."""
import pytest
from backend.core.models import Design
from backend.core.document_operations import initialize
from backend.core.project_revisions import refresh_active_revision
from scripts import agent_structure_guard as guard

pytestmark = pytest.mark.headless


def test_publication_rejects_other_store_branch_before_replacing_file(tmp_path, monkeypatch):
    workspace = tmp_path / 'workspace'
    initial = initialize(Design(id='publication'), identity='main', name='Main')
    local = refresh_active_revision(workspace, initial)
    changed = initial.copy_with(metadata=initial.metadata.model_copy(update={'name': 'Changed'}))
    separate = refresh_active_revision(tmp_path / 'isolated', changed)
    destination = workspace / 'part.nadoc'
    destination.write_text('existing file')
    with pytest.raises(guard.ProcessRequired, match='destination branch'):
        guard.publish(separate, destination)
    assert destination.read_text() == 'existing file'
    # Matching revisions pass the storage check and still run the process audit.
    def sentinel(*args, **kwargs):
        raise RuntimeError('process audit reached')
    monkeypatch.setattr(guard, 'audit', sentinel)
    with pytest.raises(RuntimeError, match='process audit reached'):
        guard.publish(local, destination)
