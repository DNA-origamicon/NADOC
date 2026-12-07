"""Positive controls for isolation versus whole-environment corner vetoes."""
from types import SimpleNamespace
from dataclasses import replace

import numpy as np
import pytest

from backend.core.atomistic import Atom, AtomisticModel
from backend.core.ring_piercing import SUGAR_RING
from scripts.study_corner_angle_library import audit


@pytest.mark.parametrize('same_template', [False, True])
def test_piercing_is_detected_inside_or_between_templates(monkeypatch, same_template):
    angles=np.arange(5)*2*np.pi/5
    points=[(.23*np.cos(a),.23*np.sin(a),0.) for a in angles]+[(0.,0.,-.2),(0.,0.,.2)]
    names=list(SUGAR_RING)+["O3'",'P']
    atoms=[Atom(i,name,'C','DT','A' if i<5 else 'B',1,*point,
                'ring' if i<5 else 'bond','h',0,'FORWARD',
                crossover_id='ring' if i<5 else 'bond') for i,(name,point) in enumerate(zip(names,points))]
    # A discarded prefix makes local and global serials differ.
    atoms=[Atom(0,'C','C','DT','Z',1,10.,10.,10.,'outside','outside',0,'FORWARD')]+[replace(a,serial=a.serial+1) for a in atoms]
    model=AtomisticModel(atoms,[(6,7)])
    def link(name):
        return SimpleNamespace(id=name,three_prime_helix_id='h',five_prime_helix_id='h',
            three_prime_bp=0,five_prime_bp=0,three_prime_direction='FORWARD',five_prime_direction='FORWARD')
    pairs={('h','h'):[link('ring'),link('bond')]} if same_template else {
        ('h','a'):[link('ring')],('h','b'):[link('bond')]}
    monkeypatch.setattr('scripts.study_corner_angle_library.NativeEndpointIndex',
        lambda *_:SimpleNamespace(pairs=pairs,labels={'h':0,'a':1,'b':2},residues={('h',0,'FORWARD'):[]}))
    # Leave real clash/piercing detectors active; bypass unrelated chemical angles.
    monkeypatch.setattr('scripts.study_corner_angle_library.lookup_screen',lambda *_:{'passed':False})
    result=audit(None,model)
    assert len(result['whole']['piercings'])==1
    hit=result['whole']['piercings'][0]
    assert hit['between_strands']
    assert hit['within_one_template']==same_template
    assert sum(len(t['piercings']) for t in result['templates'])==int(same_template)
    assert hit['bond_serials']==[6,7]
    if same_template:
        assert result['templates'][0]['piercings'][0]['bond_serials']==[6,7]
        assert sorted(result['templates'][0]['piercings'][0]['ring_serials'])==list(range(1,6))
    assert not result['passed']


def test_clash_between_templates_is_not_lost_by_isolation(monkeypatch):
    atoms=[Atom(i,'P','P','DT',str(i),1,i*.04,0.,0.,str(i),'h',0,'FORWARD',crossover_id=str(i)) for i in range(2)]
    def link(i):
        return SimpleNamespace(id=str(i),three_prime_helix_id='h',five_prime_helix_id='h',three_prime_bp=0,five_prime_bp=0,three_prime_direction='FORWARD',five_prime_direction='FORWARD')
    monkeypatch.setattr('scripts.study_corner_angle_library.NativeEndpointIndex',lambda *_:SimpleNamespace(
        pairs={('h','a'):[link(0)],('h','b'):[link(1)]},labels={'h':0,'a':1,'b':2},residues={('h',0,'FORWARD'):[]}))
    monkeypatch.setattr('scripts.study_corner_angle_library.lookup_screen',lambda *_:{'passed':False})
    result=audit(None,AtomisticModel(atoms,[]))
    assert all(t['passed'] for t in result['templates'])
    assert result['whole']['clashes']==[dict(serials=[0,1],distance_nm=.04,
        template_indices=[0,1],within_one_template=False,between_strands=True)]
    assert not result['passed']
