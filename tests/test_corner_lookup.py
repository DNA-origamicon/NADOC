"""Exact-match admission and failure contracts on synthetic numerical clouds."""
from collections import defaultdict

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from experiments.corner_endpoint_templates import EndpointCloud
from experiments.corner_lookup import Lookup


def fixture():
    keys=tuple((side,'FORWARD','DT',name) for side in range(2)
               for name in ("C1'","C3'","C4'"))
    points=np.array([[0,0,0],[1,0,0],[.2,1,0],[0,0,3],[0,1,3],[1,.2,3]],float)
    cloud=EndpointCloud(keys,points)
    lookup=Lookup.__new__(Lookup)
    lookup.groups=defaultdict(list);lookup.identities=defaultdict(list);lookup.entries=[]
    entry={'id':'synthetic','anchor':cloud,'fit_keys':(('P',),),'xyz':np.array([[.1,.2,.3]])}
    lookup.add(entry)
    return lookup,entry,cloud


def test_exact_rigid_transfer_and_fingerprint_boundary_fallback():
    lookup,entry,cloud=fixture()
    rotation=Rotation.from_rotvec([.3,-.2,.4]).as_matrix()
    moved=EndpointCloud(cloud.keys,cloud.xyz@rotation+[10,-2,3])
    assert lookup.matches(moved,entry['fit_keys'])[0][1]['max_nm']<1e-12
    lookup.groups.clear()  # Invariant bin differs; exact identity fallback must work.
    assert lookup.matches(moved,entry['fit_keys'])[0][1]['max_nm']<1e-12


def test_reflections_phase_changes_and_insert_topology_miss():
    lookup,entry,cloud=fixture()
    reflection=cloud.xyz.copy();reflection[:,0]*=-1
    assert not lookup.matches(EndpointCloud(cloud.keys,reflection),entry['fit_keys'])
    phase=cloud.xyz.copy();phase[3:]+=[.001,0,0]
    assert not lookup.matches(EndpointCloud(cloud.keys,phase),entry['fit_keys'])
    assert not lookup.matches(cloud,(('different-residue',),))


def test_corrupt_stored_coordinates_are_rejected():
    lookup,entry,_=fixture()
    with pytest.raises(ValueError,match='Invalid stored'):
        lookup.add({**entry,'xyz':np.array([[np.nan,0,0]])})


def test_complete_environment_veto_is_fail_closed(monkeypatch):
    import experiments.corner_lookup as module
    lookup,_,_=fixture()
    model=object()
    monkeypatch.setattr(lookup,'build',lambda source:model)
    monkeypatch.setattr(module,'lookup_screen',lambda source,candidate:{'passed':False,'ring_piercing_found':True})
    with pytest.raises(ValueError,match='LOOKUP_INVALID'):
        lookup.build_validated(None)
    monkeypatch.setattr(module,'lookup_screen',lambda source,candidate:{'passed':True})
    assert lookup.build_validated(None)==(model,{'passed':True})
