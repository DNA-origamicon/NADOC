import numpy as np
import pytest
from scipy.spatial.transform import Rotation
from backend.core.oxdna_tangential_drive import tangential_forces
from backend.core.oxdna_force_vectors import force_records, FORCE_KEY
from backend.core.oxdna_torsion import TorsionFixture, forces_text
from dataclasses import asdict


def fixture(**kw):
    return TorsionFixture(mode='tangential',steps=1000,target=8,clamp_stiffness=20,drive_stiffness=5,
        checkpoint_sha256='test',axis=[0,0,1],center=[10,20,30],box=[100]*3,
        clamp_indices=[],drive_indices=[0,1],clamp_positions=[],drive_positions=[[12,20,30],[10,23,31]],
        clamp_images=[],drive_images=[[0,0,0]]*2,drive_forces=[],force_law='tangential',**kw)


@pytest.mark.parametrize('maintain',[True,False])
@pytest.mark.parametrize('load',[-9,0,11])
def test_every_force_is_tangent_to_offset_axis_and_has_requested_sign(maintain,load):
    center=np.array([10,20,30]);ref=center+[[2,0,0],[0,3,1]];pos=center+[[1,2,4],[-3,1,-2]]
    force=tangential_forces(pos,ref,center,[0,0,1],load,maintain=maintain)
    tangent=np.cross([0,0,1],pos-center)
    np.testing.assert_allclose(np.cross(force,tangent),0,atol=1e-12)
    assert np.all(np.sum(force*tangent,axis=1)*load>=0)
    np.testing.assert_allclose(force[:,2],0)
    moment=np.cross(pos-center,force).sum(0)
    if maintain: assert moment[2]==pytest.approx(load)
    # Asymmetric sites may have net force; do not cancel it with off-axis forces.
    if load:assert np.linalg.norm(force.sum(0))>0


def test_rotation_spring_projects_only_onto_current_tangent():
    f=tangential_forces([[2,0,5]],[[1,0,0]],[0,0,0],[0,0,1],np.pi/2,rotation=True,stiffness=5)
    np.testing.assert_allclose(f,[[0,5,0]],atol=1e-12)


def test_force_transport_rotates_vector_and_preserves_magnitude_and_site():
    f=fixture(redistribute=True);keys=[('h',0,'FORWARD'),('h',1,'FORWARD')]
    from backend.core.constants import OXDNA_LENGTH_UNIT as U
    raw={k:{'backbone_position':np.array(p)*U,'a1':np.array([1.,0,0]),'a3':np.array([0.,0,1])} for k,p in zip(keys,f.drive_positions)}
    R=Rotation.from_euler('y',90,degrees=True).as_matrix();shift=np.array([2.,3,4])
    shown={k:{'backbone_position':R@v['backbone_position']+shift,'a1':R@v['a1'],'a3':R@v['a3']} for k,v in raw.items()}
    payload={'_setup':asdict(f),'_drive_keys':keys}
    native=force_records(payload,raw,raw,0);display=force_records(payload,raw,shown,0)
    for i in range(2):
        key=(FORCE_KEY,i,0)
        np.testing.assert_allclose(display[key]['a1'],R@native[key]['a1'],atol=1e-12)
        np.testing.assert_allclose(display[key]['backbone_position'],R@native[key]['backbone_position']+shift)
    for flatten in ['_flatten_cg_frame_array','_flatten_cg_frame_ntrj_array']:
        from backend.core import oxdna_health
        data=getattr(oxdna_health,flatten)(display,list(display)).reshape(2,-1)
        np.testing.assert_allclose(data[:,:3],[v['backbone_position'] for v in display.values()],rtol=1e-6)
        np.testing.assert_allclose(data[:,3:6],[v['a1'] for v in display.values()],rtol=1e-6,atol=1e-10)


def test_native_input_preserves_resume_phase_and_declares_force_law():
    f=fixture(redistribute=True)
    text=forces_text(f,banked_steps=25,protocol={'start':0,'end':100,'steps':100})
    assert 'tangential_only = 1' in text and 'maintain = 1' in text
    assert 'center = 10,20,30' in text and 'references = 12,20,30|10,23,31' in text
    from backend.core.oxdna_torsion import TORQUE_UNIT
    assert f'torque = {25/TORQUE_UNIT:.16g}' in text


def test_new_requests_default_to_tangential():
    from backend.api.routes_oxdna import TorsionTest
    assert TorsionTest(target=5).force_law == "tangential"
