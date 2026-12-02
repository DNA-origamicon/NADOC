"""Generated Bend uses the same typed native feature as the editor."""
import uuid
import pytest
from backend.api.generated_history import GeneratedHistory
from backend.api.part_corner_join_commands import CornerJoinSettings
from backend.api.part_proof_commands import execute, dependencies
from backend.api.part_section_commands import compile_seed_params
from backend.core.part_history_contract import create_empty_part, assess_part_history
from backend.core.models import DeformationLogEntry


@pytest.mark.parametrize('scoped', [False, True])
def test_generated_bend_keeps_native_snapshot_and_independent_replay(scoped):
    history = GeneratedHistory(create_empty_part('Bend provenance', 'SQUARE'), CornerJoinSettings())
    params = {'_proof_version': 1, **compile_seed_params({'cells': [[0, 0], [0, 1]], 'length_bp': 64}, 0, uuid.uuid4())}
    before = history.design
    after = execute('independent-section-seed', before, params)
    history.record(before, after, 'independent-section-seed', 'Extrude', params, 'seed', scoped=scoped)
    params = dict(_proof_version=1, id=str(uuid.uuid4()), type='bend', plane_a_bp=0, plane_b_bp=63,
        affected_helix_ids=[h.id for h in after.helices], cluster_ids=[], params=dict(kind='bend', curvature_deg_per_bp=0.25, direction_deg=0))
    before = after
    after = execute('deformation', before, params)
    history.record(before, after, 'deformation', 'Bend', params, 'bend', scoped=scoped)
    result = history.design
    assert isinstance(result.feature_log[-1], DeformationLogEntry)
    assert result.feature_log[-1].op_snapshot == result.deformations[-1]
    assert len(result.deformations[-1].affected_helix_ids) == 2
    proof = assess_part_history(result, execute=execute, dependencies=dependencies)
    assert proof['status'] == 'verified', proof
