"""Native honeycomb half-depth and rotated-face End to side contracts."""
import pytest


def native_source(shape='rect', global_rotation=0, *, host_length_bp=96, stem_length_bp=64):
    from backend.api import headless_build as hb
    from backend.api.doc_context import _skip_geometry
    from backend.core.models import LatticeType
    token = _skip_geometry.set(True)
    try:
        cells = [(0,0),(0,1),(1,1),(1,0),(1,-1),(0,-1)] if shape == 'hex' else [(r,c) for r in range(4) for c in range(4)]
        d = hb.create_bundle(cells, host_length_bp,
                             lattice=LatticeType.HONEYCOMB, name='__e2e__honeycomb_join')
        host = d.cluster_transforms[0].id
        hb.rename_cluster(host, 'Crossbar')
        d = hb.extrude_segment([(r+8,c) for r,c in cells], stem_length_bp, 0)
        stem = next(c.id for c in d.cluster_transforms if c.id != host)
        d = hb.rename_cluster(stem, 'Stem')
        if global_rotation:
            from scipy.spatial.transform import Rotation
            for cluster in (host,stem):
                d=hb.transform_cluster(cluster,rotation=Rotation.from_euler('z',global_rotation,degrees=True).as_quat().tolist(),pivot=[0,0,0],log=True)
        return d.model_copy(deep=True), host, stem
    finally:
        _skip_geometry.reset(token)


@pytest.mark.parametrize('depth,count', [(0.5,1),(1,2),(1.5,3),(2,4)])
def test_half_depth_counts_flat_planes(depth, count):
    from backend.core.join_honeycomb import slice_count
    assert slice_count(depth) == count


@pytest.mark.parametrize('depth', [0, .25, .75, True, float('nan')])
def test_depth_rejects_non_half_layers(depth):
    from backend.core.join_honeycomb import slice_count
    with pytest.raises(ValueError):
        slice_count(depth)


def test_honeycomb_library_has_separate_bound_family():
    from backend.library import join_honeycomb_tables as hc, join_angle_tables as square
    assert hc.manifest()[1] != square.manifest()[1]
    for angle in (60,75,90,105,120):
        groups = hc.table(angle)
        assert sum(len(rows) for _,_,_,rows,_ in groups) == 882
        assert all(r['condition']['family'] == 'hc' for _,_,_,rows,_ in groups for r in rows)
        assert all(not xyz.flags.writeable for *_,xyz in groups)


def test_rotation_uses_lattice_step_without_reinterpreting_quarter_turns():
    from types import SimpleNamespace
    from backend.core.join_honeycomb import roll_degrees
    assert roll_degrees(SimpleNamespace(rotation_deg=30,quarter_turns=0), 'HONEYCOMB') == 30
    assert roll_degrees(SimpleNamespace(rotation_deg=None,quarter_turns=1), 'HONEYCOMB') == 90
    with pytest.raises(ValueError, match='90°'):
        roll_degrees(SimpleNamespace(rotation_deg=30,quarter_turns=0), 'SQUARE')


def request(source, host, stem, **values):
    from backend.core.join_end_side import EndSideJoinRequest
    return EndSideJoinRequest(method='end_to_side',algorithm_version=6,
        fixed_cluster_id=host,moving_cluster_id=stem,side_face=values.pop('side_face','hc-0'),
        end_face='end',rotation_deg=values.pop('rotation_deg',180),attachment_bp=48,
        expected_design_id=source.id,expected_revision=0,**values)


@pytest.fixture(scope='module')
def source():
    from backend.api import headless_build as hb
    from backend.core.models import LatticeType
    with hb.scratch_session(LatticeType.HONEYCOMB):
        return native_source()


@pytest.mark.slow
def test_native_half_layers_and_all_thirty_degree_placements(source):
    import numpy as np
    from backend.core.join_end_side import face_catalog, place_end_side, frame, end_side_arrangements
    from backend.core.join_t_plan import plan_t_layers
    d,h,s=source
    before=d.model_dump_json()
    catalog=face_catalog(d)
    assert all(c['depth_step']==.5 and c['rotation_step_deg']==30 for c in catalog['clusters'])
    host=frame(d,next(c for c in d.cluster_transforms if c.id==h))
    side=next(f for f in host['faces'] if f['id']=='hc-0')
    for roll in range(0,360,30):
        posed,report=place_end_side(d,request(d,h,s,rotation_deg=roll,corner_depth=.5))
        end=next(f for f in frame(posed,next(c for c in posed.cluster_transforms if c.id==s))['faces'] if f['id']=='end')
        assert np.allclose(end['normal'],-np.array(side['normal']))
        assert report['rotation_deg']==roll
    for depth,count in [(.5,4),(1,8),(1.5,12),(2,16)]:
        body=request(d,h,s,corner_depth=depth)
        posed,_=place_end_side(d,body)
        plan=plan_t_layers(posed,body)
        assert plan['depth_slices']==2*depth and len(plan['pairs'])==count
        assert len(end_side_arrangements(d,body)['arrangements'])==1
    with pytest.raises(ValueError,match='Maximum honeycomb corner depth.*2'):
        body=request(d,h,s,corner_depth=2.5)
        posed,_=place_end_side(d,body);plan_t_layers(posed,body)
    assert d.model_dump_json()==before


@pytest.mark.slow
def test_rotated_family_rejections_explain_actual_width_and_directed_rails(source):
    from backend.core.join_end_side import end_side_arrangements
    from backend.core.join_failures import JoinConstructionFailure
    from backend.api import headless_build as hb
    from backend.core.models import LatticeType
    d,h,s=source
    with pytest.raises(JoinConstructionFailure,match='beam width') as exc:
        end_side_arrangements(d,request(d,h,s,rotation_deg=30,side_face='hc-1',corner_depth=.5))
    assert exc.value.code=='incompatible-honeycomb-widths'
    with hb.scratch_session(LatticeType.HONEYCOMB):
        hexagon,h,s=native_source('hex')
    # Equal widths can still fail the two directed scaffold/staple rails.
    choices=end_side_arrangements(hexagon,request(hexagon,h,s,side_face='hc-1',rotation_deg=30,corner_depth=.5))
    assert not choices['arrangements']
    assert 'directed-strand mismatch' in choices['reason']
    assert 'scaffold to staple' in choices['reason']


@pytest.mark.slow
def test_native_honeycomb_preview_apply_reopen_and_autoscaffold():
    from backend.api import headless_build as hb, state
    from backend.api.headless_join import EndToSide
    from backend.api.doc_context import _skip_geometry
    from backend.api.part_proof_commands import execute,dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.models import LatticeType,Design
    with hb.scratch_session(LatticeType.HONEYCOMB):
        d,h,s=native_source()
        join=EndToSide().select_side_cluster(h).select_side('hc-0').select_end_cluster(s).select_end('end')
        join.set_attachment_bp(48).set_corner_depth(.5).set_rotation_deg(180)
        assert join.values['algorithm_version']==6
        join.select_arrangement(join.arrangements()['arrangements'][0]['id'])
        join.set_rotation_deg(30)
        assert 'arrangement_id' not in join.values and join.checked is None
        join.rotate(2)
        assert join.values['rotation_deg'] is None and join.values['quarter_turns']==2
        report=join.preview()
        assert report['valid'],report.get('errors')
        assert report['rotation_deg']==180 and len(report['cuts'])==4
        assert report['geometry']['join_clashes']==report['geometry']['ring_piercings']==0
        token=_skip_geometry.set(True)
        try:
            join.apply()
            applied=Design.model_validate_json(state.get_or_404().model_dump_json())
            assert applied.feature_log[-1].params['algorithm_version']==6
            assert applied.feature_log[-1].params['corner_depth']==.5
            assert assess_part_history(applied,execute=execute,dependencies=dependencies)['status']=='verified'
            routed=hb.auto_scaffold()
            scaffolds=[s for s in routed.strands if s.is_scaffold and not s.is_reference]
            assert len(scaffolds)==1
            assert {d.helix_id for d in scaffolds[0].domains}=={h.id for h in routed.helices}
            reopened=Design.model_validate_json(routed.model_dump_json())
            assert assess_part_history(reopened,execute=execute,dependencies=dependencies)['status']=='verified'
        finally:
            _skip_geometry.reset(token)


@pytest.mark.slow
def test_honeycomb_half_layers_follow_a_thirty_degree_world_rotation():
    from backend.api import headless_build as hb
    from backend.core.models import LatticeType
    from backend.core.join_end_side import place_end_side
    from backend.core.join_t_plan import plan_t_layers
    from backend.core.part_history_contract import assess_part_history
    from backend.api.part_proof_commands import execute,dependencies
    with hb.scratch_session(LatticeType.HONEYCOMB):
        d,h,s=native_source(global_rotation=30)
    for depth in (.5,1,1.5,2):
        body=request(d,h,s,corner_depth=depth)
        posed,_=place_end_side(d,body)
        plan=plan_t_layers(posed,body)
        assert len(plan['pairs'])==8*depth and plan['maximum_corner_depth']==2
    assert assess_part_history(d,execute=execute,dependencies=dependencies)['status']=='verified'


def test_request_binds_half_depth_to_honeycomb_and_preserves_legacy_square_contract():
    from backend.core.join_end_side import EndSideJoinRequest
    from pydantic import ValidationError
    base=dict(method='end_to_side',fixed_cluster_id='h',moving_cluster_id='s',
              side_face='hc-0',end_face='end',expected_design_id='d',expected_revision=0)
    for value in (.5,1,1.5,2):
        assert EndSideJoinRequest(**base,algorithm_version=6,corner_depth=value).corner_depth==value
    for value in (.25,.75,True,'0.5'):
        with pytest.raises(ValidationError):
            EndSideJoinRequest(**base,algorithm_version=6,corner_depth=value)
    for value in (.5,1.0,1.5):
        with pytest.raises(ValidationError):
            EndSideJoinRequest(**base,algorithm_version=5,corner_depth=value)
    for value in (True,30.5,'30',360,-30):
        with pytest.raises(ValidationError):
            EndSideJoinRequest(**base,algorithm_version=6,rotation_deg=value)
