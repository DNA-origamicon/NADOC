"""Recorded terminal edits and local scaffold/staple rerouting."""
import pytest

from tests.test_join_bevel import beveled_pair as _beveled_pair

beveled_pair = _beveled_pair
from backend.api import state
from backend.api.routes_cluster_join import preview, apply
from backend.core.cluster_join import ClusterJoinRequest, _geometry
from backend.core.join_terminal_ports import open_bevel_ports
from backend.core.topology_integrity import domain_order_errors, occupancy_errors, junction_errors


def _body(clusters):
    design = state.get_or_404()
    geo = _geometry(design)
    ports = [open_bevel_ports(design, next(c for c in design.cluster_transforms if c.id == cid), geo)[0] for cid in clusters]
    return ClusterJoinRequest(first={'cluster_id': clusters[0], 'port_id': ports[0]['id']},
        second={'cluster_id': clusters[1], 'port_id': ports[1]['id']}, method='end_to_end',
        gap_nm=5, max_trim_bp=4, max_extend_bp=4, min_bridge_nt=3, max_bridge_nt=32,
        expected_design_id=design.id, expected_revision=state.revision())


def test_terminal_rerouting_and_replay(beveled_pair):
    body = _body(beveled_pair)
    before = state.get_or_404().model_copy(deep=True)
    report = preview(body)
    assert report['valid'], report
    assert state.get_or_404() == before
    assert report['staple_bridge_count'] == 2
    assert all(-4 <= a['delta_bp'] <= 4 for a in report['terminal_adjustments'])
    assert any(a['delta_bp'] for a in report['terminal_adjustments'])
    assert report['site_count_after'] == report['site_count_before'] + report['added_terminal_nt'] - report['removed_terminal_nt'] + report['added_connector_nt']
    apply(body.model_copy(update={'preview_token': report['preview_token']}))
    after = state.get_or_404()
    assert not (domain_order_errors(after) + occupancy_errors(after) + junction_errors(after))
    assert after.feature_log[-1].params['method'] == 'end_to_end'
    original_ids = {h.id for h in before.helices}
    assert [h for h in after.helices if h.id in original_ids] == before.helices
    assert next(c for c in after.cluster_transforms if c.id == beveled_pair[0]) == next(c for c in before.cluster_transforms if c.id == beveled_pair[0])
    for bridge in report['bridges']:
        owner = next(s for s in after.strands if any(d.helix_id == bridge['helix_id'] for d in s.domains))
        assert owner.is_scaffold == (bridge['strand_kind'] == 'scaffold')
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    reopened = type(after).model_validate_json(after.model_dump_json())
    proof = assess_part_history(reopened, execute=execute, dependencies=dependencies)
    assert proof['status'] == 'verified', proof
    state.undo()
    assert state.get_or_404().strands == before.strands
    state.redo()
    assert state.get_or_404().strands == after.strands


def test_zero_adjustment_and_impossible_bounds(beveled_pair, request):
    body = _body(beveled_pair).model_copy(update={'max_trim_bp': 0, 'max_extend_bp': 0})
    report = preview(body)
    if request.node.callspec.params['beveled_pair'] == 'start':
        assert not report['valid']
        assert 'No clash-free' in report['errors'][0]
        return
    assert report['valid'], report
    assert not report['added_terminal_nt'] and not report['removed_terminal_nt']
    failed = preview(body.model_copy(update={'max_bridge_nt': 3}))
    assert not failed['valid']


@pytest.mark.parametrize('field', ['max_trim_bp', 'max_extend_bp'])
@pytest.mark.parametrize('value', [-1, 33, 1.5, True])
def test_strict_terminal_bounds(field, value):
    from backend.core.join_options import JoinBridgeOptions
    with pytest.raises(ValueError):
        JoinBridgeOptions(**{field: value})


def test_free_pose_is_preserved(beveled_pair):
    import numpy as np
    from scipy.spatial.transform import Rotation
    from backend.core.cluster_join_free import FreeClusterJoinRequest
    body = _body(beveled_pair)
    initial = preview(body)
    assert initial['valid'], initial
    matrix = np.array(initial['donor_world_delta']).reshape(4, 4, order='F')
    free = FreeClusterJoinRequest(moving_cluster_id=beveled_pair[1], fixed_cluster_id=beveled_pair[0],
        method='end_to_end', world_translation=matrix[:3, 3].tolist(),
        world_rotation=Rotation.from_matrix(matrix[:3, :3]).as_quat().tolist(), reach_nm=6,
        max_trim_bp=4, max_extend_bp=4, expected_design_id=body.expected_design_id,
        expected_revision=body.expected_revision)
    report = preview(free)
    assert report['valid'], report
    np.testing.assert_allclose(report['donor_world_delta'], initial['donor_world_delta'], atol=1e-12)
    assert report['staple_bridge_count'] == 2 * report['connection_count']


def test_trim_only_never_extends(beveled_pair):
    body = _body(beveled_pair).model_copy(update={'max_extend_bp': 0})
    report = preview(body)
    assert report['valid'], report
    assert report['added_terminal_nt'] == 0
    assert all(a['delta_bp'] <= 0 for a in report['terminal_adjustments'])


def test_matching_reserves_terminal_helices_and_retries_rejected_sets():
    from backend.core.cluster_join_matching import maximum_connections
    def port(name, helix, bp):
        return {'id': name, 'from': {'helix_id': helix, 'bp_index': bp, 'direction': 'FORWARD'},
                'to': {'helix_id': helix, 'bp_index': bp, 'direction': 'REVERSE'},
                '_exclusive_helix_ids': [helix]}
    pairs = [(port('a', 'a', 1), port('b', 'b', 1), 1., []),
             (port('a-shifted', 'a', 2), port('c', 'c', 1), 2., []),
             (port('d', 'd', 1), port('e', 'e', 1), 3., [])]
    indices, _ = maximum_connections(pairs)
    assert indices == [0, 2]
    indices, _ = maximum_connections(pairs, excluded_sets=[[0, 2]])
    assert indices == [1, 2]
