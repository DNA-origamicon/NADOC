"""Display transforms preserve the prescribed load axis; no dynamics launched."""
import numpy as np
import pytest
from scipy.spatial.transform import Rotation
from backend.core.oxdna_display_axis import axis_in_display, axis_record, AXIS_KEY
from backend.core.oxdna_health import _flatten_cg_frame_array, _flatten_cg_frame_ntrj_array

@pytest.mark.parametrize('angle',[0,37,110])
def test_axis_follows_display_transform_not_particle_rotation(angle):
    rotation=Rotation.from_euler('xyz',[angle,20,-15],degrees=True).as_matrix()
    intrinsic=Rotation.from_euler('xyz',[13,-42,18],degrees=True).as_matrix()
    p=np.array([8.,2.,3.]);translation=np.array([-11.,5.,7.])
    raw={('h',0,'FORWARD'):{'backbone_position':p,'a1':intrinsic[:,0],'a3':intrinsic[:,2]}}
    shown={k:{'backbone_position':rotation@p+translation,'a1':rotation@v['a1'],'a3':rotation@v['a3']} for k,v in raw.items()}
    fixture={'center_nm':[9,2,3],'axis':[0,0,1]}
    value=axis_in_display(fixture,raw,shown,[30,30,30])
    np.testing.assert_allclose(value['position_nm'],rotation@fixture['center_nm']+translation)
    np.testing.assert_allclose(value['direction'],rotation@fixture['axis'])
    # An intentionally offset fixture must retain its offset, even beyond half a box.
    offset={**fixture,'center_nm':[39,2,3]}
    np.testing.assert_allclose(axis_in_display(offset,raw,shown,[30]*3)['position_nm'],
                               rotation@offset['center_nm']+translation)
    record=axis_record(fixture,raw,shown,[30]*3)
    for pack in (_flatten_cg_frame_array,_flatten_cg_frame_ntrj_array):
        frame=pack(record,[AXIS_KEY])
        np.testing.assert_allclose(frame[:3],value['position_nm'],rtol=1e-6)
        np.testing.assert_allclose(frame[3:6],value['direction'],atol=1e-6)


def test_periodic_image_uses_clamp_instead_of_a_drifting_free_tail():
    tail=('tail',0,'FORWARD');clamp=('h',2,'FORWARD')
    raw={tail:{'backbone_position':np.array([18.,0,0]),'a1':np.array([1.,0,0]),'a3':np.array([0.,0,1])},
         clamp:{'backbone_position':np.array([1.,0,0]),'a1':np.array([1.,0,0]),'a3':np.array([0.,0,1])}}
    displayed={k:{**v,'backbone_position':v['backbone_position']+np.array([4.,0,0])} for k,v in raw.items()}
    fixture={'center_nm':[0,0,0],'axis':[0,0,1],'reference_key':clamp}
    np.testing.assert_allclose(axis_in_display(fixture,raw,displayed,[30]*3)['position_nm'],[4,0,0])


def test_editor_frame_composes_seed_registration_and_display_without_double_rotation(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from backend.core.constants import OXDNA_LENGTH_UNIT
    from backend.core.oxdna_display_axis import checkpoint_display_frame
    from backend.core import oxdna_torsion
    from backend.physics import oxdna_interface
    source=np.array([[0.,0,0],[2,0,0],[0,3,0],[0,0,4]])
    registration=Rotation.from_euler('xyz',[21,35,-12],degrees=True).as_matrix()
    shift=np.array([7.,8.,9.])
    moved=source@registration.T+shift
    def write(name,points):
        rows=['t = 0','b = 200 200 200','E = 0 0 0']
        rows += [' '.join(map(str,[*p,1,0,0,0,0,1])) for p in points]
        (tmp_path/name).write_text('\n'.join(rows)+'\n')
    write('conf.dat',moved);write('design_ref.dat',source)
    order=[('h',i,'FORWARD') for i in range(4)]
    raw={k:{'backbone_position':p*OXDNA_LENGTH_UNIT,'a1':registration[:,0],'a3':registration[:,2]} for k,p in zip(order,moved)}
    display=Rotation.from_euler('xyz',[-19,4,60],degrees=True).as_matrix()
    translation=np.array([-5.,2.,3.])
    shown={k:{'backbone_position':display@v['backbone_position']+translation,
              'a1':display@v['a1'],'a3':display@v['a3']} for k,v in raw.items()}
    monkeypatch.setattr(oxdna_interface,'_strand_nucleotide_order',lambda _:order)
    monkeypatch.setattr(oxdna_interface,'read_configuration_full',lambda *a,**kw:raw)
    monkeypatch.setattr(oxdna_interface,'_parse_box_nm',lambda _:np.array([200]*3))
    monkeypatch.setattr(oxdna_torsion,'unwrap_align_to_reference',lambda posed,*a,**kw:posed)
    job=SimpleNamespace(parent_job_id='parent',run_config={},job_dir=lambda _:tmp_path)
    frame=checkpoint_display_frame(job,SimpleNamespace(),tmp_path/'conf.dat',shown,tmp_path)
    np.testing.assert_allclose(frame['rotation'],display@registration,atol=1e-12)
    np.testing.assert_allclose(frame['translation_nm'],display@(shift*OXDNA_LENGTH_UNIT)+translation,atol=1e-12)


def test_reference_image_is_shared_by_near_and_distant_axis_centers():
    key=('h',0,'FORWARD')
    raw={key:{'backbone_position':np.array([0.,0.,-24.]),
              'a1':np.array([1.,0,0]),'a3':np.array([0.,0,1])}}
    shown={key:{**raw[key],'backbone_position':np.array([0.,0.,60.])}}
    fixture={'reference_key':key,'reference_position_nm':[0,0,56],
             'center_nm':[0,0,4],'axis':[1,0,0]}
    # The bead wrapped across an 80 nm box; the axis did not wrap with it.
    np.testing.assert_allclose(axis_in_display(fixture,raw,shown,[80]*3)['position_nm'],[0,0,8])


def test_helical_centers_use_exported_particle_frame_not_native_backbone(monkeypatch):
    from backend.core.oxdna_display_axis import displayed_helical_axes
    from backend.physics import oxdna_interface
    key=('h',0,'FORWARD',0)
    reference={key:{'backbone_position':np.array([2.,0,0]),'a1':np.array([1.,0,0]),'a3':np.array([0.,0,1])}}
    rotation=Rotation.from_euler('y',90,degrees=True).as_matrix()
    shown={key:{'backbone_position':np.array([5.,6,7]),'a1':rotation[:,0],'a3':rotation[:,2]}}
    monkeypatch.setattr(oxdna_interface,'read_configuration_full',lambda *a,**kw:reference)
    geometry=[{'helix_id':'h','bp_index':0,'direction':'FORWARD','backbone_position':[9,9,9],
               'helical_site':{'axis_point':[1,0,0]}}]
    result=displayed_helical_axes(None,geometry,None,shown)
    np.testing.assert_allclose(result[key],[5,6,8])
