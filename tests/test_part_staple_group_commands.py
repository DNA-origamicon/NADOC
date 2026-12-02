"""Conjugate sidebar edits are replayable across multiple particle additions."""
from uuid import uuid4
import pytest
from backend.api import state
from backend.api.doc_context import set_current_doc, reset_current_doc
from backend.api.routes_display_metadata import save_staple_groups, StapleGroupsSaveRequest
from backend.api.crud import _seek_feature_log
from backend.api.part_proof_commands import execute, dependencies
from backend.core.part_history_contract import assess_part_history
from backend.core.models import Design
from experiments.recorded_review_process import Process


def test_three_conjugated_particles_group_edit_reopen_replay_and_seek():
    token = set_current_doc('__test__conjugate-groups')
    try:
        p = Process('Conjugate group history')
        for i in range(3):
            identity = f'gold-{i}'
            p.append('nanoparticle-create', {'_proof_version': 1, 'nanoparticle_version': 1,
                'nanoparticle_id': identity, 'diameter_nm': 10.}, 'Create gold')
            p.append('nanoparticle-conjugate', {'_proof_version': 1, 'thiol_version': 1,
                'history_seed': str(uuid4()), 'nanoparticle_id': identity,
                'conjugation_id': f'graft-{i}', 'replace_conjugation_ids': [],
                'scheme': 'direct_thiol', 'sequence': 'ACGTACGT', 'count': 2,
                'attach_end': '5p', 'spacer_nm': None, 'seed': 1}, 'Conjugate gold')
            state.load_design(p.design)
            # The formerly unrecorded empty-group edit that blocked later Apply.
            groups = [g.model_copy(update={'strand_ids': []}) if j == 0 else g
                      for j, g in enumerate(p.design.staple_groups)]
            before = state.get_or_404()
            save_staple_groups(StapleGroupsSaveRequest(groups=groups))
            p.design = state.get_or_404()
            assert p.design.feature_log[-1].op_kind == 'staple-groups-set'
            assert p.design.nanoparticles == before.nanoparticles
            assert p.design.strands == before.strands
            reopened = Design.model_validate_json(p.design.model_dump_json())
            proof = assess_part_history(reopened, execute=execute, dependencies=dependencies)
            assert proof['status'] == 'verified', proof
            state.undo()
            assert state.get_or_404().staple_groups == before.staple_groups
            state.redo()
            assert state.get_or_404().staple_groups == groups
        assert len(p.design.nanoparticles) == 3
        for position in [-2, *range(len(p.design.feature_log)), -1]:
            result = _seek_feature_log(p.design, position)
            assert result.feature_log == p.design.feature_log
        assert _seek_feature_log(p.design, -1).staple_groups == p.design.staple_groups
    finally:
        state.close_session()
        reset_current_doc(token)


def test_group_command_refuses_missing_strands():
    with pytest.raises(ValueError, match='not found'):
        execute('staple-groups-set', Design(), {'_proof_version': 1,
            'groups': [{'id': 'g', 'name': 'Missing', 'strand_ids': ['gone']}]})
