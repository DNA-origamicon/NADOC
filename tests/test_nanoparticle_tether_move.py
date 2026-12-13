"""Coupled manual poses retain owned rigid duplexes and independently replay."""
import numpy as np
import pytest
from scipy.spatial.transform import Rotation
from backend.core.design_geometry import fitting_geometry
from backend.core.models import Design
from backend.core.part_history_contract import assess_part_history
from backend.api.part_proof_commands import execute_long, dependencies
from experiments.nanoparticle_multi_distal_review import source
from experiments.nanoparticle_distal_review import append_fit

pytestmark = [pytest.mark.slow, pytest.mark.headless]

@pytest.mark.parametrize('count', [1, 2, 4])
def test_tethered_move_preserves_native_constraints_and_replays(count):
    from backend.core.nanoparticle_motion_constraints import motion_constraints, check_motion_constraints
    base, selections = source(max(2, count))
    selections = selections[:count]
    before = base
    for overhang, strand in selections:
        before = append_fit(before, 'nanoparticle-attach-overhang',
                            {'nanoparticle_id': 'gold', 'overhang_id': overhang, 'strand_id': strand})
    original = before.model_dump_json()
    constraints = motion_constraints(before, 'gold')
    # A single link admits a nonzero rigid rotation about the line through both
    # native fixed root conventions. Multiple links use Reset's exact identity.
    pivot = np.array(constraints[0]['root_nm'])
    axis = np.array(constraints[0]['root_bonds'][-1]['fixed_nm']) - pivot
    if np.linalg.norm(axis) < 1e-10:
        axis = np.array([0., 0., 1.])
    q = Rotation.from_rotvec(axis / np.linalg.norm(axis) * (.05 if count == 1 else 0.))
    move = {'pivot': pivot.tolist(), 'translation': [0., 0., 0.], 'rotation': q.as_quat().tolist()}
    followers = [{'overhang_id': oh, 'gizmo_move': move} for oh, _ in selections]
    result = append_fit(before, 'nanoparticle-bound-move', {'nanoparticle_id': 'gold',
        'gizmo_move': move, 'duplex_moves': followers})
    assert before.model_dump_json() == original
    assert len(result.feature_log) == len(before.feature_log) + 1
    assert len(result.duplexes) == count
    check_motion_constraints(constraints, motion_constraints(result, 'gold'), tolerance_nm=1e-7)
    if count == 1:
        assert not np.allclose(before.nanoparticles[0].pose.values, result.nanoparticles[0].pose.values)
    reopened = Design.model_validate_json(result.model_dump_json())
    assert assess_part_history(reopened, execute=execute_long, dependencies=dependencies)['status'] == 'verified'
    # The old path accepted arbitrary follower translations and stretched roots.
    bad = {**move, 'translation': [1., 2., 3.]}
    with pytest.raises(ValueError, match='stretch an existing attachment'):
        append_fit(before, 'nanoparticle-bound-move', {'nanoparticle_id': 'gold',
            'gizmo_move': bad, 'duplex_moves': [{'overhang_id': oh, 'gizmo_move': bad} for oh, _ in selections]})
    assert before.model_dump_json() == original
    if count > 1:
        for invalid in (followers[:-1], [followers[0]] * count):
            with pytest.raises(ValueError, match='every applied overhang'):
                append_fit(before, 'nanoparticle-bound-move', {'nanoparticle_id': 'gold',
                    'gizmo_move': move, 'duplex_moves': invalid})


def test_http_patch_retains_coupled_duplex_gestures():
    from backend.api.routes_nanoparticles import NanoparticlePatch
    move={'pivot':[0.,0.,0.], 'translation':[1.,2.,3.], 'rotation':[0.,0.,0.,1.]}
    body=NanoparticlePatch.model_validate({'gizmo_move':move,
        'duplex_moves':[{'overhang_id':'oh1','gizmo_move':move}]})
    assert body.model_fields_set == {'gizmo_move','duplex_moves'}
    assert body.duplex_moves[0]['gizmo_move']==move


def test_free_corona_keeps_full_rigid_orientation_during_arbitrary_rotation():
    from experiments.recorded_review_process import Process
    base, _ = source(2)
    before = fitting_geometry(base)
    p = Process('Gold rigid corona rotation')
    p.design = base
    rotation = Rotation.from_rotvec([.31, -.22, .17])
    move = {'pivot':[1.,2.,3.], 'translation':[.2,.3,.4], 'rotation':rotation.as_quat().tolist()}
    p.append('nanoparticle-patch', {'_proof_version':1, 'nanoparticle_version':1,
        'thiol_version':1, 'nanoparticle_id':'gold', 'conjugation_ids':['gold-graft'],
        'gizmo_move':move}, f'F{len(base.feature_log)+1}: Move/Rotate 2 — rotate gold and corona')
    after={(n['strand_id'],n['bp_index'],n['direction']):n for n in fitting_geometry(p.design)}
    owned={r.strand_id for r in base.nanoparticle_conjugations[0].surface_strands}
    for n in before:
        if n['strand_id'] not in owned: continue
        expected=rotation.apply(np.asarray(n['backbone_position'])-move['pivot'])+move['pivot']+np.array(move['translation'])
        assert after[n['strand_id'],n['bp_index'],n['direction']]['backbone_position']==pytest.approx(expected,abs=1e-7)
    reopened=Design.model_validate_json(p.design.model_dump_json())
    assert assess_part_history(reopened,execute=execute_long,dependencies=dependencies)['status']=='verified'


def test_preconstrained_move_cannot_bypass_native_attachment_checks():
    base, selections = source(2)
    overhang, strand = selections[0]
    before = append_fit(base, 'nanoparticle-attach-overhang',
                        {'nanoparticle_id': 'gold', 'overhang_id': overhang, 'strand_id': strand})
    original = before.model_dump_json()
    with pytest.raises(ValueError, match='attachment'):
        append_fit(before, 'nanoparticle-bound-move', {'nanoparticle_id': 'gold',
            'gizmo_move': {'pivot': [0., 0., 0.], 'translation': [4., 2., 3.],
                          'rotation': [0., 0., 0., 1.], 'preconstrained': True}})
    assert before.model_dump_json() == original
