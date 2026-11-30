"""Opposed shaft sockets retain internal scaffold caps at staple-only interfaces."""
import json
from pathlib import Path
import pytest
from backend.api.generated_history import GeneratedHistory
from backend.api.part_corner_join_commands import CornerJoinSettings, geometry_report
from backend.api.part_proof_commands import execute, dependencies
from backend.core.part_history_contract import create_empty_part, assess_part_history
from backend.core.cluster_join_corner import CornerJoinRequest, propose_corner_join
from backend.core.corner_join_scope import has_scaffold_cap
from backend.core.topology_integrity import occupancy_errors, junction_errors


def test_explicit_cap_preservation_and_independent_replay():
    recipe = json.loads(Path('tests/fixtures/corner_join/opposed_socket_recipe.json').read_text())
    history = GeneratedHistory(create_empty_part(recipe['root_name'], 'SQUARE'), CornerJoinSettings())
    for row in recipe['steps']:
        before = history.design
        after = execute(row['kind'], before, row['params'])
        history.record(before, after, row['kind'], row['kind'], row['params'], str(len(before.feature_log)), scoped=False)
    result = history.design
    assert len(result.scaffolds()) == 1
    assert not occupancy_errors(result) and not junction_errors(result)
    assert len(result.forced_ligations) == 10
    moving = set(result.helices[i].id for i in range(32, 38))
    for i, dr in ((34, 'REVERSE'), (35, 'FORWARD')):
        assert has_scaffold_cap(result, (result.helices[i].id, 95, dr), moving)
    assert not has_scaffold_cap(result, (result.helices[34].id, 95, 'FORWARD'), moving)
    params = recipe['steps'][-1]['params']
    body = CornerJoinRequest.model_validate({k: v for k, v in params.items() if k in CornerJoinRequest.model_fields})
    with pytest.raises(ValueError, match='version 3'):
        propose_corner_join(result, body.model_copy(update={'algorithm_version': 2}), identity_seed='old-version')
    proof = assess_part_history(result, execute=execute, dependencies=dependencies)
    assert proof['status'] == 'verified', proof


def test_zero_insert_corner_seams_are_included_in_bond_screen():
    from tests.test_corner_join_scope import high_tip_source
    source, groups = high_tip_source()
    report = geometry_report(source, {f.id for f in source.forced_ligations}, {groups[1][1]}, {groups[0][1]})
    assert report['max_seam_bond_nm'] > 0.2
