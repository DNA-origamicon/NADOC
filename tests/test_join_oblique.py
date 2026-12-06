"""Angle-aware placement and targeted canonical construction fallback contracts."""
import numpy as np
import pytest

from backend.core.join_oblique import center, corner_plane, transverse_frame, turn_angle
from backend.core.join_candidate_search import CornerCandidateSearch


@pytest.mark.parametrize('degrees', [60, 75, 90, 105, 120])
def test_oblique_intersection_and_bisectors(degrees):
    u = np.array([1., 0., 0.])
    v = np.array([np.cos(np.deg2rad(degrees)), np.sin(np.deg2rad(degrees)), 0.])
    hn, sn, w = transverse_frame(u, v)
    assert abs(hn @ u) < 1e-12 and abs(sn @ v) < 1e-12
    assert np.linalg.norm(hn) == pytest.approx(1)
    assert np.linalg.norm(sn) == pytest.approx(1)
    crossing = np.array([7., 3., 2.])
    plan = dict(u=u, v=v, w=w, origins={'host': crossing - 12*u}, oblique=True)
    assert np.allclose(center(plan, 'host', crossing + 8*v), crossing)
    for side in (-1, 1):
        incoming, outgoing = -side*u, -v
        normal = corner_plane(plan, side)
        assert np.linalg.norm(normal) == pytest.approx(1)
        assert incoming @ normal == pytest.approx(outgoing @ normal)
        assert turn_angle(plan, side) == pytest.approx(degrees if side == 1 else 180-degrees)
    with pytest.raises(ValueError, match='intersection plane'):
        center(plan, 'host', crossing + 8*v + w)


@pytest.mark.slow
def test_native_placement_oblique_angles_both_ends():
    from tests.test_cluster_join_t import native_source
    from tests.test_join_end_side import request
    from backend.core.join_end_side import frame, place_end_side
    d, f, m = native_source()
    before = d.model_dump_json()
    host = frame(d, next(c for c in d.cluster_transforms if c.id == f))
    side = next(face for face in host['faces'] if face['id'] == 'row-')
    for angle in (60,75,90,105,120):
        for end in ('start', 'end'):
            body = request(d, f, m, attachment_bp=40, algorithm_version=5,
                           intersection_angle_deg=angle).model_copy(update={'end_face': end})
            posed, report = place_end_side(d, body)
            stem = frame(posed, next(c for c in posed.cluster_transforms if c.id == m))
            away = stem['axis'] * (1 if end == 'start' else -1)
            actual = np.rad2deg(np.arccos(np.clip(host['axis'] @ away, -1, 1)))
            assert actual == pytest.approx(angle)
            tip = next(face for face in stem['faces'] if face['id'] == end)
            expected = np.array(side['center']) + host['axis']*host['rise']*(40-(host['lo']+host['hi'])/2)
            assert np.allclose(tip['center'], expected)
            assert report['intersection_angle_deg'] == angle
    assert d.model_dump_json() == before


def test_targeted_corner_search_retains_successful_choices():
    from backend.core.cluster_join_t import TCornerJoinRequest
    body = TCornerJoinRequest(method='corner_t', algorithm_version=5, fixed_cluster_id='host',
                              moving_cluster_id='stem', expected_design_id='test', expected_revision=0)
    search = CornerCandidateSearch(body)
    requests = iter(search)
    first = next(requests)
    assert not first.corner_candidate_indices
    report = dict(bridges=[dict(id='failed', role='corner', **{'from': {'helix_id':'h'}, 'to': {'helix_id':'s'}})],
                  cuts=[dict(host_helix_id='h', shaft_helix_id='s', side=-1,
                             canonical_offsets=dict(candidate_index=0, candidate_count=3))])
    checks = dict(join_clashes=0, ring_piercings=1, max_seam_bond_nm=.16,
                  conflict_link_ids=['failed'], conflict_helix_ids=[])
    search.observe(report, checks)
    second = next(requests)
    assert second.corner_candidate_indices == {'h|s|-1': 1}
    search.observe(report, {**checks, 'ring_piercings': 0})
    assert list(requests) == []
    assert search.report()['stop_reason'] == 'validated'
    assert not body.corner_candidate_indices


def test_angle_library_is_bound_and_only_supports_packaged_turns():
    from backend.library.join_angle_tables import angle_key, table
    assert angle_key(60 + 1e-10) == '60'
    with pytest.raises(ValueError, match='currently cover'):
        angle_key(61)
    groups = table(60)
    assert groups
    assert all(not xyz.flags.writeable for *_, xyz in groups)


def test_native_seam_count_fallback_returns_to_best_station_and_only_changes_conflicts():
    from backend.core.cluster_join_t import TCornerJoinRequest
    body = TCornerJoinRequest(method='corner_t', algorithm_version=5, fixed_cluster_id='host',
                              moving_cluster_id='stem', expected_design_id='test', expected_revision=0)
    search = CornerCandidateSearch(body)
    requests = iter(search)
    report = dict(cuts=[], bridges=[dict(id='bad', role='short', insert_count_key='short-key', extra_bases=3),
                                   dict(id='good', role='short', insert_count_key='untouched', extra_bases=2)])
    checks = dict(join_clashes=0, ring_piercings=1, max_seam_bond_nm=.16,
                  conflict_link_ids=['bad'], conflict_helix_ids=[])
    for offset in (0,-1,1,-2,2,-3,3,-4,4):
        assert next(requests).short_connection_offset_bp == offset
        search.observe(report, checks)
    fallback = next(requests)
    assert fallback.short_connection_offset_bp == 0
    assert fallback.seam_insert_counts == {'short-key':4}
    assert search.phase == 'native-seam-counts'
    search.observe(report, {**checks,'ring_piercings':0})
    assert list(requests) == []
    assert not body.seam_insert_counts


@pytest.mark.parametrize('value', [0,9,True,1.5])
def test_seam_counts_respect_the_existing_user_bound(value):
    from backend.core.cluster_join_t import TCornerJoinRequest
    with pytest.raises(ValueError):
        TCornerJoinRequest(method='corner_t', algorithm_version=5, fixed_cluster_id='host',
                           moving_cluster_id='stem', expected_design_id='test', expected_revision=0,
                           max_bridge_nt=8, seam_insert_counts={'a':value})


@pytest.mark.slow
@pytest.mark.parametrize('angle,bp,depth', [(60,48,2), (90,19,2), (105,15,1), (105,15,2)])
def test_checked_native_oblique_apply_records_and_replays_selected_candidates(monkeypatch, angle, bp, depth):
    from backend.api import state, headless_build as hb, part_corner_join_commands as commands
    from backend.api.headless_join import EndToSide
    from backend.api.doc_context import _skip_geometry
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.models import Design, LatticeType
    monkeypatch.setattr(state, '_sessions', {})
    token = _skip_geometry.set(True)
    try:
        with hb.scratch_session(LatticeType.SQUARE):
            d = hb.create_bundle([(r,c) for r in range(4) for c in range(4)], 96,
                                 lattice=LatticeType.SQUARE, name='__e2e__oblique_join')
            f = d.cluster_transforms[0].id
            hb.rename_cluster(f, 'Crossbar')
            d = hb.extrude_segment([(r+6,c) for r in range(4) for c in range(4)], 64, 0)
            m = next(c.id for c in d.cluster_transforms if c.id != f)
            d = hb.rename_cluster(m, 'Stem').model_copy(deep=True)
    finally:
        _skip_geometry.reset(token)
    state.set_design(d)
    join = EndToSide().select_side_cluster(f).select_side('row-').select_end_cluster(m).select_end('end')
    join.set_corner_depth(depth).set_attachment_bp(bp).set_intersection_angle(angle)
    report = join.preview()
    assert report['valid'], report.get('errors')
    assert report['geometry']['join_clashes'] == report['geometry']['ring_piercings'] == 0
    assert report['construction_search']['stop_reason'] == 'validated'
    assert state.get_or_404().model_dump_json() == d.model_dump_json()
    if angle == 90:
        assert report['corner_candidate_indices']
        assert len(report['construction_search']['attempts']) > 1
    if angle == 105 and depth == 1:
        assert report['seam_insert_counts']
        assert report['construction_search']['phase'] == 'native-seam-counts'
    if angle == 105 and depth == 2:
        assert any(c['canonical_offsets']['selection'] == 'canonical-offset-native-contour'
                   for c in report['cuts'])
    token = _skip_geometry.set(True)
    try:
        with monkeypatch.context() as guard:
            guard.setattr(commands, 'propose', lambda *a, **kw: pytest.fail('Apply rebuilt the checked solution'))
            result = join.apply()
    finally:
        _skip_geometry.reset(token)
    assert result['join']['reused_preview_geometry']
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    params = saved.feature_log[-1].params
    assert params['algorithm_version'] == 5
    assert params['intersection_angle_deg'] == angle
    assert params['corner_candidate_indices'] == report['corner_candidate_indices']
    assert params['seam_insert_counts'] == report['seam_insert_counts']
    proof = assess_part_history(saved, execute=execute, dependencies=dependencies)
    assert proof['status'] == 'verified', proof
    token = _skip_geometry.set(True)
    try:
        scaffolded = hb.auto_scaffold()
    finally:
        _skip_geometry.reset(token)
    assert len(scaffolded.scaffolds()) == 1
    assert {d.helix_id for d in scaffolded.scaffolds()[0].domains} == {h.id for h in saved.helices}
    assert scaffolded.forced_ligations == saved.forced_ligations
    assert scaffolded.feature_log[-1].params['corner_routing'] == 7
    proof = assess_part_history(scaffolded, execute=execute, dependencies=dependencies)
    assert proof['status'] == 'verified', proof
