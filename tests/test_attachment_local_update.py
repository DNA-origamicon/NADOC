"""A local receipt must reconstruct the exact native result and history."""
import pytest

from backend.api.attachment_local_update import prepare, restore_prefix
from backend.core.part_command_errors import CommandContractError
from backend.core.part_verification_capture import capture
from tests.test_attachment_display_transition import native_payload
from tests.test_attachment_geometry_dependencies import attachment as attachment_fixture

attachment = attachment_fixture

pytestmark = [pytest.mark.headless, pytest.mark.slow]


def test_native_local_update_reconstructs_authoring_and_every_geometry_record(attachment):
    before, after = attachment
    after = restore_prefix(before, after, feature_id=after.feature_log[-1].id)
    response = prepare(before, after, doc_id='document', base_revision=7)
    assert (response['doc_id'], response['base_revision'], response['revision']) == ('document', 7, 8)
    rebuilt = before.model_dump(mode='json')
    rebuilt.update(response['design_patch']['fields'])
    for field, patch in response['design_patch']['collections'].items():
        upsert = {item['id']: item for item in patch['upsert']}
        rows = [upsert.pop(item['id'], item) for item in rebuilt[field] if item['id'] not in patch['remove']]
        rows.extend(upsert.values())
        if 'order' in patch:
            lookup = {item['id']: item for item in rows}
            rows = [lookup[identity] for identity in patch['order']]
        rebuilt[field] = rows
    rebuilt['feature_log'].extend(response['feature_log_append'])
    assert rebuilt == after.model_dump(mode='json')
    scope = set(response['changed_helix_ids'])
    old, expected = native_payload(before), native_payload(after)
    for field in ('nucleotides_compact', 'straight_positions_by_helix'):
        if field not in expected:
            continue
        if field not in old:
            from backend.core.design_geometry import _positions_for_design
            old[field] = _positions_for_design(before.model_copy(update={'deformations': [], 'cluster_transforms': []}))[0]
        merged = {**{key: value for key, value in old[field].items() if key not in scope}, **response[field]}
        assert merged == expected[field]
    for field in ('helix_axes', 'straight_helix_axes'):
        if field not in expected:
            continue
        baseline = old.get(field, old['helix_axes'])
        merged = [axis for axis in baseline if axis['helix_id'] not in scope] + response[field]
        by_id = lambda axes: {axis['helix_id']: axis for axis in axes}
        assert by_id(merged) == by_id(expected[field])


def test_restore_preserves_exact_existing_recovery_bodies_without_history_replay(attachment):
    before, after = attachment
    isolated = capture(after, preserve_entry_types=True)
    restored = restore_prefix(before, isolated, feature_id=after.feature_log[-1].id)
    assert restored.feature_log[:-1] == before.feature_log
    assert all(a is not b for a, b in zip(restored.feature_log, before.feature_log))
    assert restored.feature_log[-1] is isolated.feature_log[-1]


@pytest.mark.parametrize('fault', ['input', 'identity', 'count', 'cursor'])
def test_restore_rejects_changed_history_or_wrong_appended_command(attachment, fault):
    before, after = attachment
    candidate = capture(after, preserve_entry_types=True)
    identity = after.feature_log[-1].id
    if fault == 'input':
        candidate.feature_log[0] = candidate.feature_log[0].model_copy(update={'suppressed': True})
    elif fault == 'identity':
        identity = 'another-command'
    elif fault == 'count':
        candidate.feature_log.pop(0)
    else:
        candidate = candidate.copy_with(feature_log_cursor=0)
    with pytest.raises(CommandContractError, match='preceding construction'):
        restore_prefix(before, candidate, feature_id=identity)


def test_global_change_uses_full_native_refresh(attachment):
    before, after = attachment
    assert prepare(before, after.copy_with(id='another-part'), doc_id='document', base_revision=7) is None


def test_live_job_commit_preserves_prefix_and_undo_replays_native_positions(monkeypatch):
    from uuid import uuid4
    from backend.api import state, doc_context, part_evaluation_jobs as jobs
    from backend.api.part_evaluation_worker import evaluate_native
    from backend.api.part_history_verification import _slot
    from backend.api.part_proof_commands import execute_long, dependencies
    from backend.core.models import Design
    from backend.core.part_history_contract import assess_part_history
    from experiments.nanoparticle_multi_distal_review import source

    initial, selections = source(2)
    document = f'__attachment_publication_test__{uuid4()}'
    context = doc_context.set_current_doc(document)
    identities = set(jobs._jobs)

    def submit(job, captured, operation):
        try:
            job.result = evaluate_native(captured, operation)
            job.status = 'complete'
        finally:
            _slot.release()

    monkeypatch.setattr(jobs, '_submit', submit)
    try:
        state.load_design(initial)
        before, revision = state.get_design_with_revision()
        original = before.model_dump_json()
        target, strand = selections[0]
        started = jobs.start({'operation': 'append', 'kind': 'nanoparticle-attach-overhang',
                              'expected_revision': revision, 'params': {
                                  'nanoparticle_id': 'gold', 'overhang_id': target, 'strand_id': strand}})
        assert jobs.inspect(started['job_id'])['result']['status'] == 'ready'
        from backend.api.attachment_completion import complete_attachment
        response = complete_attachment(started['job_id'], wait_ms=1)
        committed = state.get_or_404()
        assert response['revision'] == revision + 1
        assert response['local_update']['revision'] == revision + 1
        assert response['local_update']['feature_log_append'][0]['id'] == committed.feature_log[-1].id
        assert committed.feature_log[:-1] == before.feature_log
        assert before.model_dump_json() == original
        assert len(committed.feature_log) == len(before.feature_log) + 1
        repeated = complete_attachment(started['job_id'], wait_ms=1)
        assert repeated['status'] == 'committed' and repeated['revision'] == response['revision']
        assert state.get_or_404() is committed
        expected = native_payload(committed)
        undone, _ = state.undo()
        assert native_payload(undone) == native_payload(before)
        assert undone.feature_log == before.feature_log
        redone, _ = state.redo()
        assert native_payload(redone) == expected
        reopened = Design.model_validate_json(redone.model_dump_json())
        proof = assess_part_history(reopened, execute=execute_long, dependencies=dependencies)
        assert proof['status'] == 'verified', proof
    finally:
        with state._lock:
            state._sessions.pop(document, None)
        with jobs._lock:
            for identity in set(jobs._jobs) - identities:
                jobs._jobs.pop(identity, None)
        doc_context.reset_current_doc(context)
