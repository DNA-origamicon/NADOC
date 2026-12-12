"""Production objective and native attachment/replay regression checks."""
import numpy as np
import pytest
from backend.core.nanoparticle_distal_solver import distal_poses
from backend.core.nanoparticle_kinematics import _collect_anchors
from backend.core.models import Design
from backend.core.part_history_contract import assess_part_history
from backend.api.part_proof_commands import execute_long, dependencies
from experiments.nanoparticle_multi_distal_review import source
from experiments.nanoparticle_distal_review import append_fit

pytestmark = [pytest.mark.headless, pytest.mark.slow]


def test_single_attachment_uses_capsules_without_iterative_search_and_replays(monkeypatch):
    from backend.core import nanoparticle_feasible_solver as feasibility
    def unexpected(*args, **kwargs):
        raise AssertionError('Single attachment fell back to iterative fitting')
    monkeypatch.setattr(feasibility, 'feasible_poses', unexpected)
    base, selections = source(2)
    for target, strand in selections:
        out = append_fit(base, 'nanoparticle-attach-overhang',
                         {'nanoparticle_id': 'gold', 'overhang_id': target, 'strand_id': strand})
        reopened = Design.model_validate_json(out.model_dump_json())
        assert assess_part_history(reopened, execute=execute_long, dependencies=dependencies)['status'] == 'verified'


def test_coarse_overlap_cannot_veto_valid_native_analytic_placement(monkeypatch):
    from backend.core import nanoparticle_capsule_placement as capsules
    from backend.core import nanoparticle_feasible_solver as feasibility

    native_proposals = capsules.iter_proposals

    def conservative_proposals(*args, **kwargs):
        for proposal in native_proposals(*args, **kwargs):
            # A coarse enclosure can overlap where its fine constituent
            # capsules are clear. Change only that advisory measurement.
            yield {**proposal, 'capsule_gap_nm': -1.0}

    def unexpected(*args, **kwargs):
        raise AssertionError('Coarse overlap forced an unnecessary iterative solve')

    base, selections = source(2)
    target, strand = selections[0]
    with monkeypatch.context() as scoped:
        scoped.setattr(capsules, 'iter_proposals', conservative_proposals)
        scoped.setattr(feasibility, 'feasible_poses', unexpected)
        out = append_fit(base, 'nanoparticle-attach-overhang',
                         {'nanoparticle_id': 'gold', 'overhang_id': target, 'strand_id': strand})
    # The result must replay with the actual unmodified numerical engine;
    # pessimistic coarse diagnostics cannot change recorded molecular geometry.
    reopened = Design.model_validate_json(out.model_dump_json())
    assert assess_part_history(reopened, execute=execute_long, dependencies=dependencies)['status'] == 'verified'


def test_clearance_breaks_distal_ties_without_shortening_link():
    # Center can lie anywhere on radius 3. An obstacle on +X should send it -X.
    obstacle = np.array([5.,0.,0.])
    gap = lambda pose: float(np.linalg.norm(pose[:3,3]-obstacle)-1.)
    result = distal_poses(np.eye(4), [[1,0,0]], [[0,0,0]], [2.],
                          starts=8, bundle_clearance=gap)
    assert result
    pose = result[0]['pose']
    assert np.linalg.norm(pose[:3,3]) == pytest.approx(3., abs=3e-5)
    assert gap(pose) > 6.999
    assert np.linalg.norm(pose[:3,:3]@[1,0,0]+pose[:3,3]) == pytest.approx(2.,abs=1e-6)


@pytest.mark.parametrize('count',[1,2,4])
def test_native_attachments_preserve_all_roots_and_replay(count):
    base, selections = source(max(2,count))
    original = base.model_dump_json()
    out = base
    for overhang, strand in selections[:count]:
        out = append_fit(out, 'nanoparticle-attach-overhang',
                         {'nanoparticle_id':'gold','overhang_id':overhang,'strand_id':strand})
    anchors = _collect_anchors(out,'gold')
    assert len(anchors) == count
    pose = out.nanoparticles[0].pose.to_array()
    for a in anchors:
        assert np.linalg.norm(pose[:3,:3]@a.local_joint+pose[:3,3]-a.root) == pytest.approx(a.link_radius,abs=1e-6)
    reopened = Design.model_validate_json(out.model_dump_json())
    assert assess_part_history(reopened,execute=execute_long,dependencies=dependencies)['status']=='verified'
    assert base.model_dump_json() == original


def test_fixed_center_is_preserved_and_impossible_closure_is_rejected():
    initial = np.eye(4)
    initial[:3,3] = [0.,0.,3.]
    proposals = distal_poses(initial, [[0.,0.,-1.]], [[0.,0.,0.]], [2.],
                            starts=2, fixed_center=True)
    assert proposals
    for row in proposals:
        assert row['pose'][:3,3] == pytest.approx(initial[:3,3],abs=1e-10)
    assert not distal_poses(np.eye(4), [[0,0,0],[0,0,0]], [[0,0,0],[10,0,0]],
                            [1.,1.],starts=2)


def test_core_obstacle_cannot_be_traded_for_distance():
    result = distal_poses(np.eye(4), [[1,0,0]], [[0,0,0]], [2.],
                          [[3.,0.,0.]], 1., starts=4)
    assert result
    for row in result:
        pose=row['pose']
        assert np.linalg.norm(pose[:3,3]-[3.,0.,0.]) >= 1.-1e-6
        assert np.linalg.norm(pose[:3,:3]@[1,0,0]+pose[:3,3]) == pytest.approx(2.,abs=1e-6)


def test_saved_version_application_records_placement_and_independently_replays():
    from backend.core.part_np_fitting_contract import contract_defaults
    from experiments.nanoparticle_multi_distal_review import apply_all
    from experiments.recorded_review_process import Process
    base, selections = source(2)
    old = apply_all(base, selections[:1])
    params = dict(old.feature_log[-1].params)
    params['placement_engine'] = contract_defaults()['engine']
    p = Process('Distal saved connection application')
    p.design = base
    p.append('nanoparticle-connection-version-create', params,
             f'F{len(base.feature_log)+1}: Apply Connection 1')
    assert p.design.nanoparticle_connection_versions[0].applied
    assert p.design.nanoparticles[0].pose != base.nanoparticles[0].pose
    from uuid import uuid4
    def joint_length(d):
        record = next(r for r in d.nanoparticle_conjugations[0].surface_strands if r.bound_overhang_id)
        return np.linalg.norm(record.backbone_attachment_local_nm)
    radius = joint_length(p.design)
    patch = {k:v for k,v in params.items() if k not in ('created_at','connection_type','direct_variant','placement_engine')}
    patch.update(applied=False, prior_duplex_id=params['duplex_id'], duplex_id=None,
                 duplex_created_at=None, history_seed=str(uuid4()))
    p.append('nanoparticle-connection-version-patch',patch,f'F{len(p.design.feature_log)+1}: Unapply Connection 1')
    patch.update(applied=True, prior_duplex_id=None, duplex_id=str(uuid4()), duplex_created_at=2.0,
                 history_seed=str(uuid4()), placement_engine=contract_defaults()['engine'])
    p.append('nanoparticle-connection-version-patch',patch,f'F{len(p.design.feature_log)+1}: Apply Connection 2')
    assert joint_length(p.design) == pytest.approx(radius,abs=1e-7)
    reopened = Design.model_validate_json(p.design.model_dump_json())
    assert assess_part_history(reopened,execute=execute_long,dependencies=dependencies)['status']=='verified'
