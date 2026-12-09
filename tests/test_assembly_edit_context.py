"""Context editing owns a real part document and explicit shared-source updates."""
import pytest
from fastapi import HTTPException

from backend.api import assembly_edit_context as context, assembly_state, state, crud
from backend.api.assembly import AddInstanceRequest, add_instance, create_assembly
from backend.core.models import Assembly, Design
from backend.api.assembly_history_verification import verify
from backend.core.part_history_contract import assess_part_history
from backend.api import part_proof_commands


@pytest.fixture(autouse=True)
def isolated():
    with context.document('__test_context_assembly'):
        state.close_session(); assembly_state.close_session()
        yield
        state.close_session(); assembly_state.close_session()
    for doc in list(context._sessions):
        with context.document(doc):
            state.close_session(); assembly_state.close_session()
    context._sessions.clear()


def assembly():
    crud.create_bundle(crud.BundleRequest(cells=[[0, 0]], length_bp=21))
    part = state.get_or_404().model_copy(deep=True)
    create_assembly()
    for _ in range(2):
        add_instance(AddInstanceRequest(source={'type': 'inline', 'design': part.model_dump(mode='json')}))
    return assembly_state.get_or_404().model_copy(deep=True), part


def edit():
    # Ordinary, replayable part command (not a manufactured feature row).
    crud.add_bundle_continuation(crud.BundleContinuationRequest(cells=[[0, 0]], length_bp=21, offset_nm=21 * .334))


def test_context_updates_shared_source_and_saved_histories_replay():
    original, part = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    assert assembly_state.get_or_404() == original
    with context.document(result['doc_id']):
        assert state.get_or_404() == part
        assert context.describe()['target_ids'] == [i.id for i in original.instances]
        edit()
        changed = state.get_or_404()
        assert changed.feature_log[-1].assembly_context['primary_instance_id'] == original.instances[0].id
        assert context.describe()['dirty']
        context.save()
        assert not context.describe()['dirty']
        reopened = Design.from_json(state.get_or_404().to_json())
        proof = assess_part_history(reopened, execute=part_proof_commands.execute, dependencies=part_proof_commands.dependencies)
        assert proof['status'] == 'verified', proof
    updated = Assembly.from_json(assembly_state.get_or_404().to_json())
    assert all(i.source.design.helices[0].length_bp == 42 for i in updated.instances)
    assert len(updated.feature_log) == len(original.feature_log) + 1
    proof = verify(updated)
    assert proof['status'] == 'verified', proof
    assert assembly_state.undo() == original
    # The other editor handle shares this part's authoring history. Assembly
    # undo reverts the source reference, not the independently owned part edit.
    assert state.get_or_404().helices[0].length_bp == 42


def test_discard_never_changes_assembly_or_source():
    original, _ = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    with context.document(result['doc_id']):
        edit()
        context.discard()
        with pytest.raises(HTTPException, match='ended or expired'):
            context.save()
        assert state.get_or_404().helices[0].length_bp == 42
    assert assembly_state.get_or_404() == original


def test_assembly_change_rejects_update_and_retains_draft():
    original, _ = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    assembly_state.set_assembly(original.model_copy(update={'metadata': original.metadata.model_copy(update={'name': 'changed'})}))
    with context.document(result['doc_id']):
        edit()
        with pytest.raises(HTTPException, match='assembly changed'):
            context.save()
        assert context.describe()['dirty']


def test_context_does_not_annotate_preexisting_history_or_other_documents():
    original, part = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    with context.document(result['doc_id']):
        assert state.get_or_404().feature_log == part.feature_log
    edit()
    assert state.get_or_404().feature_log[-1].assembly_context is None


def test_file_source_save_conflict_and_all_references(tmp_path, monkeypatch):
    from backend.api import assembly as asm
    from scripts.agent_structure_guard import publish
    monkeypatch.setattr(asm, '_WORKSPACE_DIR', tmp_path)
    crud.create_bundle(crud.BundleRequest(cells=[[0, 0]], length_bp=21))
    path = tmp_path / '__e2e__context.nadoc'
    publish(state.get_or_404(), path)
    part = Design.from_json(path.read_text())
    create_assembly()
    for _ in range(2):
        add_instance(AddInstanceRequest(source={'type': 'file', 'path': path.name}))
    original = assembly_state.get_or_404().model_copy(deep=True)
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    raw = path.read_bytes()
    with context.document(result['doc_id']):
        edit()
        # An external writer changes only whitespace: still a file conflict.
        path.write_bytes(raw + b'\n')
        with pytest.raises(HTTPException, match='source file changed'):
            context.save()
        assert context.describe()['dirty']
        path.write_bytes(raw)
        context.save()
        assert not context.describe()['dirty']
        assert state.get_or_404().feature_log[0] == part.feature_log[0]
    saved = Design.from_json(path.read_text())
    assert saved.helices[0].length_bp == 42
    updated = assembly_state.get_or_404()
    assert all(i.source.revision == saved for i in updated.instances)
    assert verify(updated)['status'] == 'verified'
    assembly_state.undo()
    assert path.read_text() == saved.to_json()  # assembly undo never overwrites the source


def test_closed_context_rejects_cadnano_writes():
    original, _ = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    with context.document(result['doc_id']):
        context.discard()
        with pytest.raises(HTTPException, match='session has ended'):
            edit()


def test_save_and_finish_is_atomic_and_unchanged_save_has_no_history():
    original, _ = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    with context.document(result['doc_id']):
        context.save()
        edit()
        context.save(context.SaveEdit(finish=True))
        with pytest.raises(HTTPException, match='session has ended'):
            edit()
    assert len(assembly_state.get_or_404().feature_log) == len(original.feature_log) + 1


def test_absent_context_does_not_change_legacy_source_hash():
    import hashlib
    import json
    from backend.core.assembly_source_versions import design_digest
    _, part = assembly()
    payload = part.model_dump(mode='json')
    assert 'assembly_context' not in payload['feature_log'][0]
    legacy_digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    assert design_digest(Design.model_validate(payload)) == legacy_digest


def test_resize_invalidates_connector_geometry():
    from backend.api.assembly import _part_geometry_signature
    _, part = assembly()
    before = _part_geometry_signature(part)
    edit()
    assert _part_geometry_signature(state.get_or_404()) != before


def test_loading_another_part_retires_context_without_touching_assembly():
    original, part = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    with context.document(result['doc_id']):
        state.load_design(part.model_copy(deep=True))
        with pytest.raises(HTTPException, match='ended or expired'):
            context.save()
        edit()  # normal document authoring is still available
        assert state.get_or_404().feature_log[-1].assembly_context is None
    assert assembly_state.get_or_404() == original


def test_part_mutations_are_blocked_while_source_save_is_publishing():
    original, _ = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    with context.document(result['doc_id']):
        context._sessions[result['doc_id']].saving = True
        with pytest.raises(HTTPException, match='saving'):
            edit()
        with pytest.raises(HTTPException, match='saving'):
            state.close_session()
        context._sessions[result['doc_id']].saving = False
        edit()


def test_feature_input_edit_records_context_and_preserves_upstream_input_process():
    original, _ = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    with context.document(result['doc_id']):
        # The public history editor uses this same native prepared publication
        # path. Its candidate has the same feature ID and different inputs.
        design = state.get_or_404()
        params = {'length_bp': 42}
        # Use the actual route rather than mutating candidate rows in the test.
        crud.edit_feature(0, crud.EditFeatureBody(params=params, expected_design_id=design.id,
            expected_revision=state.revision(), expected_feature_id=design.feature_log[0].id))
        updated = state.get_or_404()
        assert updated.feature_log[0].id == design.feature_log[0].id
        assert updated.feature_log[0].assembly_context['id'] == result['context_id']


def test_source_saved_before_assembly_failure_is_reported_and_retryable(tmp_path, monkeypatch):
    from backend.api import assembly as asm
    from scripts.agent_structure_guard import publish
    monkeypatch.setattr(asm, '_WORKSPACE_DIR', tmp_path)
    crud.create_bundle(crud.BundleRequest(cells=[[0, 0]], length_bp=21))
    path = tmp_path / '__e2e__retry.nadoc'
    publish(state.get_or_404(), path)
    create_assembly()
    add_instance(AddInstanceRequest(source={'type': 'file', 'path': path.name}))
    original = assembly_state.get_or_404().model_copy(deep=True)
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    with context.document(result['doc_id']):
        edit()
        with monkeypatch.context() as patch:
            def fail(*args, **kwargs):
                raise HTTPException(409, detail='Injected publication failure')
            patch.setattr(assembly_state, 'publish_candidate', fail)
            with pytest.raises(HTTPException, match='Save partly completed'):
                context.save()
        assert Design.from_json(path.read_text()).helices[0].length_bp == 42
        assert context.describe()['dirty']
        context.save()
        assert not context.describe()['dirty']
    assert assembly_state.get_or_404().instances[0].source.revision.helices[0].length_bp == 42


def test_recover_ended_draft_preserves_history_without_source_write_relationship():
    original, _ = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    with context.document(result['doc_id']):
        edit()
        history = state.get_or_404().feature_log.copy()
        with pytest.raises(HTTPException, match='End the live context'):
            context.recover()
        context.discard()
        context.recover()
        assert state.get_or_404().feature_log == history
        crud.add_bundle_continuation(crud.BundleContinuationRequest(cells=[[0, 0]], length_bp=21, offset_nm=42 * .334))
        assert state.get_or_404().feature_log[-1].assembly_context is None
        with pytest.raises(HTTPException, match='ended or expired'):
            context.save()
    assert assembly_state.get_or_404() == original


def test_context_save_does_not_encode_discarded_per_instance_http_responses(monkeypatch):
    original, _ = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    with context.document(result['doc_id']):
        edit()
        def forbidden(*args, **kwargs):
            raise AssertionError('Context publication must not encode an unused HTTP assembly response')
        monkeypatch.setattr('backend.api.assembly._assembly_response', forbidden)
        saved = context.save(context.SaveEdit(finish=True))
        assert saved['dirty'] is False
    assert len(assembly_state.get_or_404().feature_log) == len(original.feature_log) + 1


def test_context_return_delta_preserves_saved_prefix_and_records_all_targets():
    original, _ = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    with context.document(result['doc_id']):
        edit()
        result = context.save(context.SaveEdit(finish=True, return_delta=True))
    delta = result['assembly_delta']
    assert delta['history_base_count'] == len(original.feature_log)
    assert len(delta['assembly']['feature_log']) == 1
    entry = delta['assembly']['feature_log'][0]
    assert entry['op_kind'] == 'assembly-replace-sources'
    assert entry['params']['inputs']['instance_ids'] == [i.id for i in original.instances]
    reopened = Assembly.from_json(assembly_state.get_or_404().to_json())
    assert reopened.feature_log[:-1] == original.feature_log
    assert verify(reopened)['status'] == 'verified'
    assert assembly_state.undo() == original


@pytest.mark.parametrize('matches', [True, False])
def test_geometry_handoff_requires_exact_saved_draft_revision(matches):
    original, _ = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    with context.document(result['doc_id']):
        revision = state.revision()
        saved = context.save(context.SaveEdit(finish=True, geometry_revision=revision if matches else revision - 1))
        assert saved['geometry_reusable'] is matches


def test_native_name_edit_acknowledges_only_its_revision_step():
    original, _ = assembly()
    result = context.begin(context.BeginEdit(instance_id=original.instances[0].id))
    with context.document(result['doc_id']):
        prior = state.revision()
        part = state.get_or_404()
        response = crud.patch_strand(part.strands[0].id, crud.StrandPatchRequest(name='Renamed in context'))
        assert response['previous_revision'] == prior
        assert response['revision'] == state.revision() > prior
        assert response['design_id'] == part.id
        assert response['geometry_unchanged'] is True
        saved = context.save(context.SaveEdit(finish=True, geometry_revision=response['revision']))
        assert saved['geometry_reusable'] is True


def test_deferred_part_update_conflicts_retries_and_native_replay():
    from backend.api.assembly_source_update_command import ReplaceSourcesRequest, update_instance_sources
    original, part = assembly()
    edit()
    changed = state.get_or_404()
    request = ReplaceSourcesRequest(instance_ids=[original.instances[0].id], content=changed.to_json(),
                                    expected_content=part.to_json(), expected_assembly_id=original.id)
    updated = update_instance_sources(request.instance_ids, request)
    assert updated.instances[1].source == original.instances[1].source
    assert update_instance_sources(request.instance_ids, request) == updated
    assert verify(Assembly.from_json(updated.to_json()))['status'] == 'verified'
    proof = assess_part_history(Design.from_json(changed.to_json()), execute=part_proof_commands.execute,
                                dependencies=part_proof_commands.dependencies)
    assert proof['status'] == 'verified', proof
    request.expected_assembly_id = 'different'
    with pytest.raises(HTTPException, match='assembly changed'):
        update_instance_sources(request.instance_ids, request)
    request.expected_assembly_id = original.id
    request.content = part.to_json()
    with pytest.raises(HTTPException, match='source changed'):
        update_instance_sources(request.instance_ids, request)
    assert assembly_state.get_or_404() == updated
