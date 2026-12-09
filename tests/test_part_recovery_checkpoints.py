"""Optional recovery eviction must never discard the construction process."""
import pytest

from backend.api import state
from backend.api.part_recovery_budget import RecoveryBudget
from backend.core.models import SnapshotLogEntry, RoutingClusterLogEntry, MinorMutationLogEntry
from backend.core.part_recovery_checkpoints import compact, payload_size, compact_design


def row(identity, size=10):
    return SnapshotLogEntry(id=identity, op_kind='bundle-create', label=identity,
                            params={'_proof_version': 1}, post_state_gz_b64='x' * size)


def test_eviction_preserves_commands_and_source_and_prioritizes_expensive_checkpoints():
    source = [row('expensive'), row('cheap'), row('latest')]
    saved = [r.model_dump_json() for r in source]
    result = compact(source, limit=20, costs={'expensive': 10, 'cheap': .001})
    assert [r.id for r in result if r.post_state_gz_b64] == ['expensive', 'latest']
    assert result[1].evicted
    assert [r.params for r in result] == [r.params for r in source]
    assert [r.model_dump_json() for r in source] == saved


def test_oversized_checkpoint_and_nested_diffs_are_disposable():
    child = MinorMutationLogEntry(op_subtype='helix-update', label='Edit',
                                  params={'helix_id': 'h'}, diff_added_b64='x' * 30)
    group = RoutingClusterLogEntry(children=[child], pre_state_gz_b64='x' * 20)
    result = compact([row('small', 5), group], limit=10)
    assert sum(map(payload_size, result)) == 5
    assert result[1].evicted and result[1].diffs_evicted
    assert result[1].children[0].params == child.params
    assert not result[1].children[0].diff_added_b64
    assert group.children[0].diff_added_b64


def test_cumulative_encoding_is_not_a_construction_limit():
    budget = RecoveryBudget(10)
    for _ in range(100):
        budget.charge('x' * 20)
    assert budget.encoded_bytes == 2000
    assert budget.retain([row('large', 20)])[0].evicted
    assert budget.remaining == 10


def test_legacy_history_retains_its_only_recovery():
    from backend.core.models import Design
    legacy = Design(feature_log=[row('legacy')])
    assert compact_design(legacy, limit=0) is legacy


@pytest.mark.parametrize('limit', [0, 1, 2500])
def test_native_regeneration_reopen_seek_and_independent_replay_without_cache(monkeypatch, limit):
    from backend.api.doc_context import set_current_doc, reset_current_doc
    from backend.api.crud import BundleRequest, create_bundle, _seek_feature_log
    from backend.api.part_recipe_edit import regenerate
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.models import Design
    token = set_current_doc('checkpoint-regression')
    try:
        create_bundle(BundleRequest(cells=[[0, 0]], length_bp=21))
        source = state.get_or_404()
        monkeypatch.setenv('NADOC_RECOVERY_CACHE_BYTES', str(limit))
        result = regenerate(source, source.feature_log, lambda: None, use_cache=False)
        assert sum(map(payload_size, result.feature_log)) <= limit
        reopened = Design.model_validate_json(result.model_dump_json())
        assert assess_part_history(reopened, execute=execute, dependencies=dependencies)['status'] == 'verified'
        empty = _seek_feature_log(reopened, -2)
        restored = _seek_feature_log(empty, -1)
        assert restored.helices == result.helices
        assert restored.strands == result.strands
        assert [r.params for r in restored.feature_log] == [r.params for r in source.feature_log]
    finally:
        state.close_session()
        reset_current_doc(token)


def test_long_history_uses_checkpoints_and_replays_missing_suffix(monkeypatch):
    from tests.test_part_registered_batch import prepare, request, gold
    from backend.api import part_recipe_edit
    from backend.api.part_history_navigation import seek_recipe
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.models import Design
    from uuid import UUID
    result = prepare(body=request(*(gold(nanoparticle_id=str(UUID(int=1000+i))) for i in range(24))))
    assert result['status'] == 'ready', result
    design = Design.model_validate_json(result['candidate'].model_dump_json())
    assert 0 < sum(bool(r.post_state_gz_b64) for r in design.feature_log) < 24
    assert assess_part_history(design, execute=execute, dependencies=dependencies)['status'] == 'verified'
    calls = []

    def counted(kind, current, params):
        calls.append(kind)
        return execute(kind, current, params)

    monkeypatch.setattr(part_recipe_edit, 'execute', counted)
    restored = seek_recipe(design, 19)
    assert len(restored.nanoparticles) == 20
    assert 0 < len(calls) < 20  # Starts at the retained checkpoint, not the root.
    calls.clear()
    final = seek_recipe(restored, -1)
    assert final.nanoparticles == design.nanoparticles
    assert calls == []  # Tip checkpoint survives reopen and intermediate seek.
    # Corrupt retained recovery falls back to native commands, not partial state.
    corrupted = design.model_copy(deep=True)
    for row in corrupted.feature_log:
        if row.post_state_gz_b64:
            row.post_state_gz_b64 = 'broken'
    assert seek_recipe(corrupted, -1).nanoparticles == design.nanoparticles


def test_checkpoint_policy_responds_to_execution_cost():
    budget = RecoveryBudget(100)
    assert not budget.checkpoint_due(.01)
    assert budget.checkpoint_due(.1)
    assert not budget.checkpoint_due(0)
    assert budget.checkpoint_due(0, final=True)
    assert not RecoveryBudget(0).checkpoint_due(100, final=True)
