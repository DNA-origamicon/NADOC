"""Whole-face Join: explicit seam topology, staple fusion and replay."""
import numpy as np
import pytest
from tests.test_join_bevel import beveled_pair as _beveled_pair

beveled_pair = _beveled_pair
from tests.test_join_end_to_end import _body
from backend.api import state
from backend.api.routes_cluster_join import preview, apply
from backend.core.join_corner import shortest_seam, match_face
from backend.core.topology_integrity import domain_order_errors, occupancy_errors, junction_errors


def test_zero_insert_and_shortest_native_seam():
    a, b = ('a', 0, 'FORWARD'), ('b', 0, 'FORWARD')
    geo = {a: (np.array([0., 0., 0.]), None, np.array([0., 0., 1.])),
           b: (np.array([0., 0., .5]), None, np.array([0., 0., 1.]))}
    assert shortest_seam(a, b, geo, 0, 8)['extra_bases'] == 0
    with pytest.raises(ValueError):
        shortest_seam(a, b, {**geo, b: (np.array([0., 0., 5.]), None, np.array([0., 0., 1.]))}, 0, 0)


def test_face_matching_rejects_partial_or_ambiguous_interfaces():
    a, b, c, d = [(x, 0, 'FORWARD') for x in 'abcd']
    geo = {k: (None, np.zeros(3), None) for k in (a, b, c, d)}
    with pytest.raises(ValueError, match='equally populated'):
        match_face([(a, 'from')], [(b, 'to'), (c, 'to')], geo, [0, 0, 1], 10)
    with pytest.raises(ValueError, match='ambiguous'):
        match_face([(a, 'from'), (b, 'from')], [(c, 'to'), (d, 'to')], geo, [0, 0, 1], 10)


def test_whole_face_join_and_replay(beveled_pair, request):
    before = state.get_or_404().model_copy(deep=True)
    body = _body(beveled_pair).model_copy(update=dict(method='corner', gap_nm=1.5,
                                                    min_bridge_nt=0, max_bridge_nt=8))
    report = preview(body)
    if request.node.callspec.params['beveled_pair'] == 'routed-end':
        assert not report['valid']
        assert 'closed strand cycle' in report['errors'][0]
        assert state.get_or_404() == before
        return
    assert report['valid'], report
    assert state.get_or_404() == before
    assert report['connection_count'] == 4
    assert report['staple_bridge_count'] == 4
    assert len(report['bridges']) == 8
    scaffold = [b for b in report['bridges'] if b['strand_kind'] == 'scaffold']
    staples = [b for b in report['bridges'] if b['strand_kind'] == 'staple']
    # Same local route as Corner: each duplex's scaffold crossing has the
    # reverse complementary staple crossing, rather than a neighboring-helix exchange.
    for bridge in scaffold:
        matching = [b for b in staples if b['from']['helix_id'] == bridge['to']['helix_id']
                    and b['to']['helix_id'] == bridge['from']['helix_id']]
        assert len(matching) == 1
        for end, opposite in [('from', 'to'), ('to', 'from')]:
            assert matching[0][end]['bp_index'] == bridge[opposite]['bp_index']
            assert matching[0][end]['direction'] != bridge[opposite]['direction']
    from backend.core.cluster_join import propose_cluster_join
    from backend.core.cluster_join_free import FreeClusterJoinRequest, propose_free_cluster_join
    from scipy.spatial.transform import Rotation
    matrix = np.array(report['donor_world_delta']).reshape(4, 4, order='F')
    free = FreeClusterJoinRequest(method='corner', moving_cluster_id=beveled_pair[1],
        fixed_cluster_id=beveled_pair[0], world_translation=matrix[:3, 3].tolist(),
        world_rotation=Rotation.from_matrix(matrix[:3, :3]).as_quat().tolist(), reach_nm=10,
        max_trim_bp=4, max_extend_bp=4, expected_design_id=before.id, expected_revision=state.revision())
    _, free_report = propose_free_cluster_join(before, free)
    assert free_report['connection_count'] == 4
    assert free_report['added_connector_nt'] == report['added_connector_nt']
    np.testing.assert_allclose(free_report['donor_world_delta'], report['donor_world_delta'])
    with pytest.raises(ValueError):
        propose_cluster_join(before, body.model_copy(update={'max_bridge_nt': 0,
            'max_trim_bp': 0, 'max_extend_bp': 0}))
    apply(body.model_copy(update={'preview_token': report['preview_token']}))
    after = state.get_or_404()
    assert after.helices == before.helices
    assert not (domain_order_errors(after) + occupancy_errors(after) + junction_errors(after))
    for bridge in report['bridges']:
        link = next(x for x in after.forced_ligations if x.id == bridge['helix_id'])
        assert len(link.extra_bases or '') == bridge['extra_bases']
        owners = [s for s in after.strands if any(
            a.helix_id == link.three_prime_helix_id and a.end_bp == link.three_prime_bp
            and b.helix_id == link.five_prime_helix_id and b.start_bp == link.five_prime_bp
            for a, b in zip(s.domains, s.domains[1:]))]
        assert len(owners) == 1
        assert owners[0].is_scaffold == (bridge['strand_kind'] == 'scaffold')
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    reopened = type(after).model_validate_json(after.model_dump_json())
    proof = assess_part_history(reopened, execute=execute, dependencies=dependencies)
    assert proof['status'] == 'verified', proof
    state.undo()
    assert state.get_or_404().strands == before.strands
    state.redo()
    assert state.get_or_404().strands == after.strands
    from backend.api import headless_build as hb
    from backend.core.scaffold_connections import scaffold_connections
    from backend.core.scaffold_safety import _has_backbone_edge
    # Connection-aware seamless routing must retain each directed seam,
    # including its insert sequence, and leave complementary staples intact.
    saved = state.get_or_404().model_copy(deep=True)
    bonds = scaffold_connections(saved)
    assert len(bonds) == report['connection_count']
    routed = hb.auto_scaffold(seamless=True)
    assert len(routed.scaffolds()) == 1
    assert all(_has_backbone_edge(routed, edge) for edge in bonds)
    assert routed.forced_ligations == saved.forced_ligations
    assert routed.cluster_transforms == saved.cluster_transforms
    assert routed.staples() == saved.staples()
    assert not (domain_order_errors(routed) + occupancy_errors(routed) + junction_errors(routed))
    state.undo()
    assert state.get_or_404().strands == saved.strands


def test_corner_method_defaults_allow_direct_connections():
    from backend.core.join_options import JoinBridgeOptions
    options = JoinBridgeOptions(method='corner')
    assert (options.min_bridge_nt, options.max_bridge_nt) == (0, 8)
    # Omitted methods in historical commands retain their original semantics.
    assert JoinBridgeOptions().method == 'flexible'


def test_single_insert_excludes_both_covalent_neighbors():
    from backend.core.cluster_join import _connector_clearance
    bridge = {'from': {'helix_id': 'a', 'bp_index': 0, 'direction': 'FORWARD'},
              'to': {'helix_id': 'b', 'bp_index': 0, 'direction': 'FORWARD'},
              'points': [[0, 0, 0], [0, 0, .2], [0, 0, .4]]}
    beads = [(('a', 0, 'FORWARD', 0), np.array([0, 0, 0])),
             (('b', 0, 'FORWARD', 0), np.array([0, 0, .4]))]
    assert _connector_clearance([bridge], beads) == float('inf')
    beads.append((('obstacle', 0, 'FORWARD', 0), np.array([.25, 0, .2])))
    with pytest.raises(ValueError, match='clashes'):
        _connector_clearance([bridge], beads)
