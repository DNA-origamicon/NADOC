"""Sweep edits retain explicit scaffold selection without guessing among strands."""
from backend.api import headless_build as hb, state
from backend.api.crud import create_design, CreateDesignRequest, EditFeatureBody, edit_feature
from backend.api.part_history_verification import verify_current_part
from backend.core.models import LatticeType


def test_sweep_edit_rebinds_sequence_and_replays():
    with hb.scratch_session():
        create_design(CreateDesignRequest(name='Sweep sequence edit', lattice_type=LatticeType.HONEYCOMB))
        cells = [(0,1),(1,1),(1,2),(1,3),(0,3),(0,2)]
        hb.sweep(cells, [[0,0,0],[0,0,20],[10,0,40]])
        hb.auto_scaffold()
        hb.full_sequence('p8064')
        before = state.get_or_404().model_copy(deep=True)
        original = before.scaffolds()[0].id
        edit_feature(0, EditFeatureBody(params={'points_nm': [[0,0,0],[0,0,25],[15,0,50]]}))
        after = state.get_or_404()
        assert after.scaffolds()[0].id != original
        assignment = next(f for f in after.feature_log if f.op_kind == 'assign-scaffold-sequence')
        assert assignment.params['strand_id'] == after.scaffolds()[0].id
        assert after.scaffolds()[0].sequence and 'N' not in after.scaffolds()[0].sequence
        assert verify_current_part()['status'] == 'verified'
        state.undo()
        assert state.get_or_404().scaffolds()[0].id == original
        state.redo()
        assert verify_current_part()['status'] == 'verified'


def test_binding_refuses_split_ownership_and_missing_source_evidence():
    from backend.api.part_sequence_edit_binding import SequenceEditBinding
    with hb.scratch_session():
        hb.create_bundle([(0,0),(0,1)], 42, lattice=LatticeType.HONEYCOMB)
        hb.auto_scaffold()
        hb.full_sequence('p8064')
        source = state.get_or_404()
        entry = next(f for f in source.feature_log if f.op_kind == 'assign-scaffold-sequence')
        scaffold = source.scaffolds()[0]
        replacement = scaffold.model_copy(update={'id':'replacement'})
        current = source.copy_with(strands=[replacement])
        binding = SequenceEditBinding()
        assert binding.bind(entry,current) == entry
        binding.observe(entry.op_kind,source,entry.params)
        assert binding.bind(entry,current).params['strand_id'] == 'replacement'
        fragment = scaffold.model_copy(update={'id':'fragment','domains':scaffold.domains[:1]})
        assert binding.bind(entry,current.copy_with(strands=[replacement,fragment])) == entry
