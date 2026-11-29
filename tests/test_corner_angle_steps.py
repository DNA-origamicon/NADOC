"""Angle comparisons must separate discrete topology changes from fit movement."""
import numpy as np
from scipy.spatial.transform import Rotation

from experiments.corner_endpoint_templates import EndpointCloud
from scripts.scan_corner_angle_steps import compare_pair, summarize


def pair(rotation=None, shift=(0,0,0)):
    rotation=np.eye(3) if rotation is None else rotation
    keys=tuple((side,'FORWARD','DT',name) for side in range(2) for name in ("C1'","C3'","C4'"))
    xyz=np.array([[0,0,0],[1,0,0],[.2,1,0],[0,0,3],[0,1,3],[1,.2,3]],float)
    return {'labels':[0,16],'anchor':EndpointCloud(keys,xyz@rotation+shift),
            'fit':(('atom',),np.array([[.3,.5,1.]])@rotation+shift),
            'tips':[(99,101),(101,99)],'inserts':['NN','NNN']}


def test_comparison_removes_rigid_pose_but_preserves_local_change():
    a=pair();b=pair(Rotation.from_rotvec([.4,-.2,.1]).as_matrix(),[5,2,1])
    result=compare_pair(a,b)
    assert result['fit_rmsd_nm'] < 1e-12
    b['fit'][1][0] += [.3,0,0]
    result=compare_pair(a,b)
    assert np.isclose(result['fit_rmsd_nm'],.3)
    assert not result['tips_changed'] and not result['inserts_changed']


def test_changed_atom_topology_is_missing_not_zero_in_summary():
    a=pair();b=pair();b['fit']=(('different',),b['fit'][1]);b['inserts']=['N','NNN']
    b['tips']=[(98,101),(101,98)]
    result=compare_pair(a,b);summary=summarize([result])
    assert result['fit_rmsd_nm'] is None
    assert summary['fit_comparable']==0
    assert summary['fit_rmsd_median_nm'] is None
    assert summary['either_discrete_change']==1
    assert summary['tips_changed']==summary['inserts_changed']==1
