"""Workspace save accepts UI recovery without fabricating other branch states."""

import pytest
from fastapi.testclient import TestClient
from backend.api import assembly, state
from backend.api.main import app
from backend.core.models import Design, DesignLoadout
from backend.core.document_operations import initialize
from backend.core.design_loadout_storage import response_loadouts
from backend.core.design_loadouts import decode_snapshot
from backend.core.project_revisions import (
    ProjectRevisionStore,
    refresh_active_revision,
    BranchConflict,
)

pytestmark = pytest.mark.headless


def ui_copy(design):
    return design.model_copy(
        update={
            "loadouts": [
                DesignLoadout.model_validate(b) for b in response_loadouts(design)
            ]
        }
    )


def test_unsaved_active_ui_snapshot_can_be_saved(tmp_path):
    original = initialize(Design(id="recovery"), identity="main", name="Main")
    restored = refresh_active_revision(tmp_path, ui_copy(original))
    assert (
        decode_snapshot(restored.loadouts[0].design_snapshot_gz_b64).document_history
        == original.document_history
    )
    assert restored.loadouts[0].head_revision_id


def test_ui_metadata_preserves_revision_and_exact_snapshot(tmp_path):
    original = refresh_active_revision(
        tmp_path, initialize(Design(id="recovery"), identity="main", name="Main")
    )
    recovered = ui_copy(original)
    assert (
        recovered.loadouts[0].head_revision_id == original.loadouts[0].head_revision_id
    )
    restored = ProjectRevisionStore(tmp_path).materialize_loadouts(recovered)
    assert decode_snapshot(
        restored.loadouts[0].design_snapshot_gz_b64
    ) == decode_snapshot(original.loadouts[0].design_snapshot_gz_b64)


def test_missing_inactive_snapshot_is_not_replaced_with_active_content(tmp_path):
    design = initialize(Design(id="recovery"), identity="main", name="Main")
    design = design.model_copy(
        update={"loadouts": [*design.loadouts, DesignLoadout(id="other", name="Other")]}
    )
    with pytest.raises(ValueError, match="Other.*no recoverable snapshot"):
        refresh_active_revision(tmp_path, design)


def test_unknown_head_is_still_a_conflict(tmp_path):
    design = initialize(Design(id="recovery"), identity="main", name="Main")
    refresh_active_revision(tmp_path, design)
    with pytest.raises(BranchConflict):
        refresh_active_revision(tmp_path, ui_copy(design))


def test_workspace_save_and_save_as_after_ui_recovery(monkeypatch, tmp_path):
    monkeypatch.setattr(assembly, "_WORKSPACE_DIR", tmp_path)
    client = TestClient(app)
    original = initialize(Design(id="recovery"), identity="main", name="Main")
    state.set_design_branch(original)
    assert (
        client.post("/api/design/loadouts", json={"name": "Second"}).status_code == 200
    )
    save = lambda path: client.post(
        "/api/design/save-workspace", json={"path": path, "overwrite": True}
    )
    assert save("original.nadoc").status_code == 200
    persisted = Design.from_json((tmp_path / "original.nadoc").read_text())
    state.set_design_branch(ui_copy(persisted))
    assert save("copy.nadoc").status_code == 200
    copied = Design.from_json((tmp_path / "copy.nadoc").read_text())
    assert copied.id != persisted.id
    assert copied.document_history == persisted.document_history
    assert len(copied.loadouts) == 2
    for branch in copied.loadouts:
        assert decode_snapshot(branch.design_snapshot_gz_b64).id == copied.id
    assert decode_snapshot(copied.loadouts[0].design_snapshot_gz_b64).id == copied.id
    assert Design.from_json((tmp_path / "original.nadoc").read_text()) == persisted


def test_workspace_missing_branch_returns_actionable_error(monkeypatch, tmp_path):
    monkeypatch.setattr(assembly, "_WORKSPACE_DIR", tmp_path)
    design = initialize(Design(id="recovery"), identity="main", name="Main")
    design = design.model_copy(
        update={"loadouts": [*design.loadouts, DesignLoadout(id="lost", name="Lost")]}
    )
    state.set_design_branch(design)
    response = TestClient(app).post(
        "/api/design/save-workspace", json={"path": "bad.nadoc"}
    )
    assert response.status_code == 422
    assert "Lost" in response.json()["detail"]
    assert not (tmp_path / "bad.nadoc").exists()


def test_legacy_ui_stub_recovers_only_session_observed_save_head(monkeypatch, tmp_path):
    monkeypatch.setattr(assembly, "_WORKSPACE_DIR", tmp_path)
    client = TestClient(app)
    state.set_design_branch(
        initialize(Design(id="legacy-ui"), identity="main", name="Main")
    )
    body = {"path": "legacy.nadoc", "overwrite": True}
    assert client.post("/api/design/save-workspace", json=body).status_code == 200

    def omit_branch_body(design):
        design.loadouts = [DesignLoadout(id=b.id, name=b.name) for b in design.loadouts]

    state.mutate_and_validate(omit_branch_body)
    response = client.post("/api/design/save-workspace", json=body)
    assert response.status_code == 200, response.text
    restored = Design.from_json((tmp_path / "legacy.nadoc").read_text())
    assert restored.loadouts[0].design_snapshot_gz_b64
    assert restored.loadouts[0].head_revision_id


def test_save_as_preserves_each_branch_metadata():
    from backend.api.part_save_identity import prepare_part_save_identity
    from backend.core.models import DesignMetadata
    original = initialize(Design(id='branch-title', metadata=DesignMetadata(name='Original title')),
                          identity='main', name='Main')
    original, _, _ = prepare_part_save_identity(original, 'original.nadoc')
    original = original.model_copy(update={'metadata': original.metadata.model_copy(update={'name': 'Active title'})})
    before = decode_snapshot(original.loadouts[0].design_snapshot_gz_b64)
    saved, _, _ = prepare_part_save_identity(original, 'copy.nadoc')
    branch = decode_snapshot(saved.loadouts[0].design_snapshot_gz_b64)
    assert saved.id != original.id
    assert branch.id == saved.id
    assert branch.metadata.name == before.metadata.name == 'Original title'
    assert saved.metadata.name == 'Active title'
    assert branch.feature_log == before.feature_log
    assert branch.metadata.identity_last_known_path == saved.metadata.identity_last_known_path
