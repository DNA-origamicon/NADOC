"""Coupled manual poses retain owned rigid duplexes and independently replay."""
import numpy as np
import pytest
from scipy.spatial.transform import Rotation
from backend.core.design_geometry import fitting_geometry
from backend.core.models import Design
from backend.core.part_history_contract import assess_part_history
from backend.api.part_proof_commands import execute_long, dependencies
from experiments.nanoparticle_multi_distal_review import source, apply_all
from experiments.nanoparticle_distal_review import append_fit

pytestmark = [pytest.mark.slow, pytest.mark.headless]

@pytest.mark.parametrize('count', [2, 4])
def test_tethered_move_is_atomic_rigid_owned_and_replayable(count):
    base, selections = source(count)
    before = apply_all(base, selections)
    original = before.model_dump_json()
    geometry = fitting_geometry(before)
    followers = []
    rotations = {}
    for i, (overhang, _) in enumerate(selections):
        q = Rotation.from_rotvec([0., 0., .01*(i+1)])
        move = {'pivot': [0.,0.,0.], 'translation': [.01, .02, .03], 'rotation': q.as_quat().tolist()}
        followers.append({'overhang_id': overhang, 'gizmo_move': move})
        rotations[overhang] = q
    result = append_fit(before, 'nanoparticle-bound-move', {'nanoparticle_id':'gold',
        'gizmo_move': {'pivot':[0.,0.,0.], 'translation':[.02,.01,0.], 'rotation':[0.,0.,0.,1.]},
        'duplex_moves':followers})
    assert before.model_dump_json() == original
    assert len(result.feature_log) == len(before.feature_log)+1
    assert len(result.duplexes) == count
    after = {(n['strand_id'], n['bp_index'], n['direction']):n for n in fitting_geometry(result)}
    target_to_strands = {oh:{next(o.strand_id for o in before.overhangs if o.id==oh),strand} for oh,strand in selections}
    for n in geometry:
        key=(n['strand_id'],n['bp_index'],n['direction'])
        # Both strands in each duplex must receive the identical world transform.
        oh=next((oh for oh,ids in target_to_strands.items() if n['strand_id'] in ids and
            (n.get('overhang_id')==oh or n['strand_id']==dict(selections)[oh])), None)
        if oh:
            expected=rotations[oh].apply(n['backbone_position'])+[.01,.02,.03]
            assert np.asarray(after[key]['backbone_position']) == pytest.approx(expected,abs=1e-7)
        elif not n['strand_id'].startswith('__np__') and not n.get('overhang_id'):
            # The host is fixed (free corona is checked in the browser test).
            if n['strand_id'].startswith(('scaffold-', 'staple-')):
                assert after[key]['backbone_position'] == pytest.approx(n['backbone_position'],abs=1e-8)
    reopened=Design.model_validate_json(result.model_dump_json())
    assert assess_part_history(reopened,execute=execute_long,dependencies=dependencies)['status']=='verified'
    for invalid in (followers[:-1], [followers[0]]*count):
        with pytest.raises(ValueError,match='every applied overhang'):
            append_fit(before,'nanoparticle-bound-move',{'nanoparticle_id':'gold',
                'gizmo_move':followers[0]['gizmo_move'],'duplex_moves':invalid})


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
