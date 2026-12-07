"""Envelope metrics and force must include atom radii, not just centers."""
import numpy as np

from experiments.corner_envelope import box_penalty, envelope


def test_envelope_encloses_atomic_spheres_and_is_translation_invariant():
    xyz=np.array([[0.,0.,0.],[1.,2.,3.]])
    radii=np.array([.1,.2])
    result=envelope(xyz,radii)
    np.testing.assert_allclose(result['lower'],[-.1,-.1,-.1])
    np.testing.assert_allclose(result['upper'],[1.2,2.2,3.2])
    np.testing.assert_allclose(result['volume_nm3'],1.3*2.3*3.3)
    np.testing.assert_allclose(envelope(xyz+[10,20,30],radii)['volume_nm3'],result['volume_nm3'])


def test_envelope_gradient_matches_independent_difference():
    xyz=np.array([[-.1,.25,.4],[.9,.5,1.1]])
    radii=np.array([.2,.15]);lo=np.zeros(3);hi=np.ones(3)
    _,grad=box_penalty(xyz,radii,lo,hi,10.)
    for i in range(2):
        for j in range(3):
            a=xyz.copy();b=xyz.copy();a[i,j]+=1e-6;b[i,j]-=1e-6
            numeric=(box_penalty(a,radii,lo,hi,10.)[0]-box_penalty(b,radii,lo,hi,10.)[0])/2e-6
            np.testing.assert_allclose(grad[i,j],numeric,atol=1e-8)
    cost,grad=box_penalty(np.array([[.5,.5,.5]]),np.array([.1]),lo,hi,10.)
    assert cost==0
    np.testing.assert_array_equal(grad,np.zeros((1,3)))
