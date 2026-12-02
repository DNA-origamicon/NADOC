"""Partial queries preserve global phase, deleted indices and loop-copy ordering."""
import dataclasses
import numpy as np
import pytest
from backend.core.geometry import nucleotide_positions
from backend.core.models import Helix, Vec3, LoopSkip, Direction

pytestmark=pytest.mark.headless

@pytest.mark.parametrize('compact',[False,True])
@pytest.mark.parametrize('direction',list(Direction))
@pytest.mark.parametrize('selection',[set(),{101,103,106,109},{-1,999},{100,101,102,103,104,105,106,107,108,109}])
def test_selected_positions_exactly_match_full(compact,direction,selection):
    helix=Helix(id='query',axis_start=Vec3(x=3,y=4,z=5),axis_end=Vec3(x=4,y=6,z=9),
        bp_start=100,length_bp=10,direction=direction,phase_offset=.27,
        loop_skips=[LoopSkip(bp_index=101,delta=-1),LoopSkip(bp_index=103,delta=2)])
    expected=[n for n in nucleotide_positions(helix,compact) if n.bp_index in selection]
    actual=nucleotide_positions(helix,compact,bp_indices=selection)
    assert len(actual)==len(expected)
    for a,e in zip(actual,expected):
        for field in dataclasses.fields(a):
            av,ev=getattr(a,field.name),getattr(e,field.name)
            if isinstance(av,np.ndarray):np.testing.assert_array_equal(av,ev)
            else:assert av==ev
