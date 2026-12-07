import numpy as np
import pytest
from backend.core.atomistic import Atom, AtomisticModel
from backend.core.atomistic_clash_display import atomistic_clash_report, DEFAULT_ATOM_CLASH_NM


def model(points, bonds=()):
    return AtomisticModel(atoms=[Atom(serial=i,name='C1\'',element='C',residue='DA',
        chain_id='A',seq_num=i+1,strand_id='s',helix_id='h',bp_index=i,direction='FORWARD',
        x=p[0],y=p[1],z=p[2]) for i,p in enumerate(points)],bonds=list(bonds))


def test_reference_cutoff_and_strict_boundary():
    assert DEFAULT_ATOM_CLASH_NM == pytest.approx(.037)
    assert atomistic_clash_report(model([[0,0,0],[.036,0,0]]))['count']==1
    assert atomistic_clash_report(model([[0,0,0],[DEFAULT_ATOM_CLASH_NM,0,0]]))['count']==0


def test_bond_graph_exclusions_not_residue_or_helix_exclusions():
    m=model([[0,0,0],[.01,0,0],[.02,0,0],[.03,0,0]],[(0,1),(1,2),(2,3)])
    r=atomistic_clash_report(m)
    assert r['count']==1
    assert (r['clashes'][0]['a']['serial'],r['clashes'][0]['b']['serial'])==(0,3)


def test_identity_and_real_atom_positions_survive_for_inserts():
    m=model([[0,0,0],[.01,0,0]])
    m.atoms[0].crossover_id='corner';m.atoms[0].extra_base_k=2
    r=atomistic_clash_report(m)
    assert r['clashes'][0]['a']['crossover_id']=='corner'
    assert r['clashes'][0]['a']['extra_base_k']==2
    assert r['clashes'][0]['b']['position']==[.01,0,0]


def test_empty_invalid_and_bounded_report():
    assert atomistic_clash_report(model([]))['count']==0
    r=atomistic_clash_report(model([[0,0,0],[.01,0,0],[.02,0,0]]),limit=1)
    assert r['count']==3 and len(r['clashes'])==1 and r['truncated']
    with pytest.raises(ValueError):atomistic_clash_report(model([[np.nan,0,0]]))
    with pytest.raises(ValueError):atomistic_clash_report(model([]),threshold_nm=-1)


def test_route_uses_same_atom_model_for_proximity_and_piercing(monkeypatch):
    from backend.api import routes_display_geometry as route
    from backend.core import piercing_display
    m=model([[0,0,0],[.01,0,0]])
    monkeypatch.setattr(route.design_state,'get_or_404',lambda:object())
    calls=[]
    monkeypatch.setattr(route,'_display_atomistic_model',lambda d:calls.append(d) or m)
    monkeypatch.setattr(piercing_display,'display_piercings',lambda actual,**kw:
        {'count':0} if actual is m else pytest.fail('Different model'))
    r=route.get_clashes(include_piercings=True,designed_margin_nm=100)
    assert r['count']==1 and r['piercing']['count']==0 and len(calls)==1
