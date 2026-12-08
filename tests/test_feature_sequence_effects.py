"""Sequence changes preserve placement; structural/physical changes never do."""
import pytest
from backend.core.models import Design, Strand, Domain
from backend.core.feature_sequence_effects import only_strand_sequences_changed, sequence_effect


def pair():
    before = Design(strands=[Strand(id='s', domains=[Domain(helix_id='h', start_bp=0, end_bp=3, direction='FORWARD')], sequence='ACGT')])
    after = before.model_copy(deep=True)
    after.strands[0].sequence = None
    return before, after


def test_removing_sequence_reuses_geometry_without_losing_the_change():
    before, after = pair()
    assert only_strand_sequences_changed(before, after)
    assert after.strands[0].sequence is None


@pytest.mark.parametrize('change', ['length', 'direction', 'order', 'loop', 'metadata', 'identity'])
def test_sequence_update_cannot_hide_structural_changes(change):
    before, after = pair()
    if change == 'length': after.strands[0].domains[0].end_bp += 1
    elif change == 'direction': after.strands[0].domains[0].direction = 'REVERSE'
    elif change == 'order': after.strands.append(after.strands[0].model_copy(update={'id':'other'}))
    elif change == 'loop': after.strands[0].domains[0].start_bp += 1
    elif change == 'metadata': after.metadata.name = 'other'
    else: after.id = 'other'
    assert not only_strand_sequences_changed(before, after)


def test_sequence_and_placement_dependencies_are_separate():
    assert sequence_effect('assign-staple-sequences')['reads_sequence'] is True
    assert sequence_effect('deformation')['geometry_reads_sequence'] is False
    assert sequence_effect('future-unknown')['geometry_reads_sequence'] is None


def test_sequence_response_never_calls_a_geometry_provider(monkeypatch):
    from backend.api import crud
    before, after = pair()
    monkeypatch.setattr(crud, '_design_response', lambda design, report, **kw: {'design': design.model_dump()})
    monkeypatch.setattr(crud, '_positions_for_design', lambda *a, **k: pytest.fail('sequence regenerated geometry'))
    monkeypatch.setattr(crud, '_design_response_with_geometry', lambda *a, **k: pytest.fail('sequence regenerated geometry'))
    result = crud._design_replace_response(before, after, None)
    assert result['geometry_unchanged'] and result['sequence_changed']
    assert result['design']['strands'][0]['sequence'] is None


def test_recorded_scaffold_and_staple_assignment_return_sequence_updates():
    from backend.api import headless_build as hb, state
    from backend.api.routes_assign_sequences import (
        assign_scaffold_sequence_endpoint, assign_staple_sequences_endpoint, _ScaffoldSeqBody)
    from backend.core.models import LatticeType
    with hb.scratch_session():
        hb.create_bundle([(0, 0)], 21, lattice=LatticeType.HONEYCOMB)
        first = assign_scaffold_sequence_endpoint(_ScaffoldSeqBody(custom_sequence='A' * 21))
        second = assign_staple_sequences_endpoint()
        assert first['geometry_unchanged'] and second['geometry_unchanged']
        assert state.get_or_404().staples()[0].sequence == 'T' * 21
        assert [e.op_kind for e in state.get_or_404().feature_log][-2:] == [
            'assign-scaffold-sequence', 'assign-staple-sequences']
