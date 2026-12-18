"""Exercise unpaired assignment through recorded editor operations."""
from backend.api import headless_build as hb, state
from backend.api.routes_assign_sequences import (
    _ScaffoldSeqBody, assign_scaffold_sequence_endpoint, assign_unpaired_t_endpoint,
)
from backend.core.models import Design, LatticeType
from scripts.agent_structure_guard import audit


def test_unpaired_assignment_preserves_paired_unknowns_and_replays():
    with hb.scratch_session():
        source = hb.create_bundle([(0, 0), (0, 3)], 42, lattice=LatticeType.HONEYCOMB)
        before = hb.delete_strand(source.staples()[0].id)
        paired_helix = before.staples()[0].domains[0].helix_id
        hb.add_strand_extension(before.staples()[0].id, 'five_prime', sequence='GAN', modification='cy3')
        for scaffold in before.scaffolds():
            assign_scaffold_sequence_endpoint(_ScaffoldSeqBody(strand_id=scaffold.id, custom_sequence='C' * 10))
        result = assign_unpaired_t_endpoint()
        after = state.get_or_404()
        assert result['changed_nt'] == 45
        for strand in after.scaffolds():
            expected = 'C' * 10 + 'N' * 32 if strand.domains[0].helix_id == paired_helix else 'T' * 42
            assert strand.sequence == expected
        assert after.staples()[0].sequence is None
        assert after.extensions[0].sequence == 'TTT'
        assert after.extensions[0].modification == 'cy3'
        assert after.feature_log[-1].op_kind == 'assign-unpaired-t'
        assert audit(Design.model_validate_json(after.model_dump_json()))['status'] == 'verified'
        assert assign_unpaired_t_endpoint()['changed_nt'] == 0


def test_strand_loop_is_unpaired_even_at_a_paired_position():
    from backend.api.routes_loop_skip import set_strand_loop, StrandLoopRequest

    with hb.scratch_session():
        design = hb.create_bundle([(0, 0)], 42, lattice=LatticeType.HONEYCOMB)
        strand = design.staples()[0]
        domain = strand.domains[0]
        set_strand_loop(StrandLoopRequest(
            strand_id=strand.id, helix_id=domain.helix_id, bp_index=20,
            direction=domain.direction.value, length=4,
        ))
        assert assign_unpaired_t_endpoint()['changed_nt'] == 4
        after = state.get_or_404()
        split = abs(domain.start_bp - 20) + 1
        assert after.staples()[0].sequence == 'N' * split + 'TTTT' + 'N' * (42 - split)
        assert after.scaffolds()[0].sequence is None
        assert audit(Design.model_validate_json(after.model_dump_json()))['status'] == 'verified'
