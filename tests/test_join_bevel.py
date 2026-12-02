"""Recorded Bevel → Join construction on occupied, staggered terminal faces."""

import numpy as np
import pytest

from backend.api import headless_build as hb, state
from backend.api.routes_bevel import CreateBevelRequest, create_bevel
from backend.api.routes_cluster_join import preview, apply
from backend.core.cluster_join import ClusterJoinRequest, _geometry, cluster_join_candidates
from backend.core.join_terminal_ports import open_bevel_ports
from backend.core.models import LatticeType


@pytest.fixture(params=['end', 'start', 'routed-end'])
def beveled_pair(request):
    with hb.scratch_session(LatticeType.SQUARE):
        clusters = []
        hb.create_bundle([[row, offset + col] for offset in [0, 10] for row in [0, 1] for col in [0, 1]],
                         96, lattice=LatticeType.SQUARE, separate_fresh_extrusions=False)
        for offset in [0, 10]:
            ids = [h.id for h in state.get_or_404().helices if h.grid_pos[1] in (offset, offset + 1)]
            cluster = next(c.id for c in state.get_or_404().cluster_transforms if set(c.helix_ids) == set(ids))
            clusters.append(cluster)
        if request.param == 'routed-end':
            hb.auto_scaffold(seamless=True)
        for cluster in clusters:
            create_bevel(CreateBevelRequest(cluster_id=cluster, position_bp=48,
                angle_deg=25, direction_deg=0, trim_end='start' if request.param == 'start' else 'end',
                expected_design_id=state.get_or_404().id, expected_revision=state.revision()))
        yield clusters


def test_bevel_ports_use_occupied_endpoints_and_cut_normals(beveled_pair):
    design = state.get_or_404()
    geometry = _geometry(design)
    for cid in beveled_pair:
        cluster = next(c for c in design.cluster_transforms if c.id == cid)
        ports = open_bevel_ports(design, cluster, geometry)
        assert ports
        assert any(p['from']['bp_index'] != p['to']['bp_index'] for p in ports)
        for port in ports:
            assert 35 < port['from']['bp_index'] < 60
            assert .8 < abs(np.dot(port['normal'], port['axis'])) < .99
        assert any(p['id'] in {r['id'] for r in ports}
                   for p in cluster_join_candidates(design)['sites'])


@pytest.mark.parametrize('free', [False, True])
def test_flexible_bevel_join_records_bounds_and_preserves_staples(beveled_pair, free):
    before = state.get_or_404()
    geo = _geometry(before)
    selections = []
    for cid in beveled_pair:
        cluster = next(c for c in before.cluster_transforms if c.id == cid)
        selections.append(open_bevel_ports(before, cluster, geo)[0])
    body = ClusterJoinRequest(first={'cluster_id': selections[0]['cluster_id'], 'port_id': selections[0]['id']},
        second={'cluster_id': selections[1]['cluster_id'], 'port_id': selections[1]['id']},
        gap_nm=5, min_bridge_nt=8, max_bridge_nt=32,
        expected_design_id=before.id, expected_revision=state.revision())
    report = preview(body)
    assert report['valid'], report
    if free:
        from scipy.spatial.transform import Rotation
        from backend.core.cluster_join_free import FreeClusterJoinRequest
        matrix = np.array(report['donor_world_delta']).reshape(4, 4, order='F')
        body = FreeClusterJoinRequest(moving_cluster_id=beveled_pair[1], fixed_cluster_id=beveled_pair[0],
            world_translation=matrix[:3, 3].tolist(), world_rotation=Rotation.from_matrix(matrix[:3, :3]).as_quat().tolist(),
            reach_nm=6, min_bridge_nt=8, max_bridge_nt=32,
            expected_design_id=before.id, expected_revision=state.revision())
        report = preview(body)
        assert report['valid'], report
    assert all(8 <= b['extra_bases'] <= 32 for b in report['bridges'])
    too_short = preview(body.model_copy(update={'min_bridge_nt': 3, 'max_bridge_nt': 3}))
    assert not too_short['valid']
    assert state.get_or_404().strands == before.strands
    apply(body.model_copy(update={'preview_token': report['preview_token']}))
    after = state.get_or_404()
    assert after.feature_log[-1].params['min_bridge_nt'] == 8
    assert after.feature_log[-1].params['max_bridge_nt'] == 32
    assert [s for s in before.strands if not s.is_scaffold] == [s for s in after.strands if not s.is_scaffold]
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    reopened = type(after).model_validate_json(after.model_dump_json())
    proof = assess_part_history(reopened, execute=execute, dependencies=dependencies)
    import json
    assert proof['status'] == 'verified', json.dumps(proof, indent=2)
    state.undo()
    assert state.get_or_404().strands == before.strands
    state.redo()
    assert state.get_or_404().strands == after.strands
