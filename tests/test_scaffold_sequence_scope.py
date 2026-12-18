"""Sequence scoping through real recorded commands, with saved replay."""
import pytest
from fastapi import HTTPException
from backend.api import headless_build as hb, state
from backend.api.routes_assign_sequences import _ScaffoldSeqBody, assign_scaffold_sequence_endpoint
from backend.core.models import Design, LatticeType
from scripts.agent_structure_guard import audit, publish


def setup_scope():
    design = hb.create_bundle([(0, 0), (0, 3), (0, 6)], 42, lattice=LatticeType.HONEYCOMB)
    design = hb.add_cluster('Target', [h.id for h in design.helices[:2]])
    return design, design.cluster_transforms[-1].id


def assign(**params):
    return assign_scaffold_sequence_endpoint(_ScaffoldSeqBody(**params))


def test_cluster_assigns_each_whole_scaffold_and_replays(tmp_path):
    with hb.scratch_session():
        source, cluster = setup_scope()
        response = assign(cluster_id=cluster, custom_sequence='ACGT')
        result = state.get_or_404()
        assert [s.sequence for s in result.scaffolds()] == ['ACGT'+'N'*38, 'ACGT'+'N'*38, None]
        assert response['padded_nt'] == 76
        assert len(response['assigned_strands']) == 2
        assert result.feature_log[-1].params['cluster_id'] == cluster
        assert [s.model_dump() for s in result.staples()] == [s.model_dump() for s in source.staples()]
        destination = tmp_path/'scoped-sequence.nadoc'
        try:
            publish(result, destination)
            assert audit(Design.model_validate_json(destination.read_text()))['status'] == 'verified'
        finally:
            destination.unlink(missing_ok=True)


def test_selected_strand_and_default_are_distinct():
    with hb.scratch_session():
        source, _ = setup_scope()
        assign(strand_id=source.scaffolds()[2].id, custom_sequence='G'*42)
        assign(custom_sequence='A'*42)
        assert [s.sequence for s in state.get_or_404().scaffolds()] == ['A'*42, None, 'G'*42]
        assert audit(state.get_or_404())['status'] == 'verified'


@pytest.mark.parametrize('scope', ['missing', 'both', 'partial'])
def test_invalid_scope_is_atomic(scope):
    with hb.scratch_session():
        source, cluster = setup_scope()
        if scope == 'partial':
            # A routed bundle's scaffold spans the helix-scoped cluster.
            source = hb.create_bundle([(0,1),(1,1),(1,2),(1,3),(0,3),(0,2)],84,lattice=LatticeType.HONEYCOMB)
            hb.auto_scaffold()
            cluster = hb.add_cluster('Partial', [source.helices[0].id]).cluster_transforms[-1].id
        params = {'cluster_id': 'missing' if scope == 'missing' else cluster}
        if scope == 'both':
            params['strand_id'] = source.scaffolds()[0].id
        before = state.get_or_404().model_dump_json()
        with pytest.raises(HTTPException):
            assign(**params)
        assert state.get_or_404().model_dump_json() == before


def test_random_assignment_draws_once_per_command_and_replays(tmp_path):
    from backend.api.part_native_commands import build_sequence

    with hb.scratch_session():
        source, cluster = setup_scope()
        response = assign(scaffold_name='random', cluster_id=cluster)
        first = state.get_or_404()
        a, b, untouched = first.scaffolds()
        assert len(a.sequence) == len(b.sequence) == 42
        assert a.sequence != b.sequence and untouched.sequence is None
        assert response['padded_nt'] == 0
        entry = first.feature_log[-1]
        assert not entry.params.get('custom_sequence')
        assert build_sequence(entry.op_kind, source, entry.params).strands == first.strands

        assign(scaffold_name='random', cluster_id=cluster)
        second = state.get_or_404()
        assert entry.params['random_seed'] != second.feature_log[-1].params['random_seed']
        assert a.sequence != second.scaffolds()[0].sequence
        path = tmp_path / 'random-scaffold.nadoc'
        publish(second, path)
        saved = Design.model_validate_json(path.read_bytes())
        assert saved.feature_log == second.feature_log
        assert audit(saved)['status'] == 'verified'


def test_random_scaffold_exceeds_library_and_counts_insertions():
    with hb.scratch_session():
        source = hb.create_bundle([(0, 0)], 8100, lattice=LatticeType.SQUARE)
        hb.loop_skip(source.helices[0].id, 10, 1)
        response = assign(scaffold_name='random')
        sequence = state.get_or_404().scaffolds()[0].sequence
        assert response['scaffold_len'] == response['total_nt'] == len(sequence) == 8101
        assert response['padded_nt'] == 0 and set(sequence) == set('ACGT')


def test_random_stream_is_stable_and_missing_seed_never_rerolls():
    from backend.core.scaffold_sequence_scope import _random_sequence

    assert _random_sequence('0' * 32, 0, 16) == 'TGTTGTCCTAGAGTCG'
    with pytest.raises(ValueError, match='seed'):
        _random_sequence(None, 0, 16)
