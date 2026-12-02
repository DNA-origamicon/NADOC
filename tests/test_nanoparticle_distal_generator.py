"""Recorded generator integration for the common distal fitting kernel."""
import pytest
from tests.test_two_np_generator import source
from backend.api.headless_build import build_bundle
from tests.test_part_pending_np_connections import append, gold
from backend.api.generated_history import build_recorded
from backend.core.two_np_generator import GeneratorSettings, plan_rods

pytestmark=[pytest.mark.headless,pytest.mark.slow]


def test_fixed_center_generator_uses_distal_placement(monkeypatch):
    import backend.core.nanoparticle_distal_placement as placement
    native=placement.place_distal
    calls=[]
    def inspect(design, pid, **kw):
        result=native(design,pid,**kw)
        calls.append((pid,kw['fixed_center'],result[1]['placement_method']))
        return result
    monkeypatch.setattr(placement,'place_distal',inspect)
    original=build_bundle([(0,0),(0,1)],42,lattice='HONEYCOMB',name='Existing DNA')
    for i,particle in enumerate(source().nanoparticles):
        identity=f'gold-{i}'
        original=append(original,'nanoparticle-create',gold(identity),f'particle-{i}')
        original=append(original,'nanoparticle-patch',{'_proof_version':1,
            'nanoparticle_version':1,'nanoparticle_id':identity,'pose':particle.pose.values},f'pose-{i}')
    settings=GeneratorSettings(roll_deg=53,extend_rod=False)
    candidate,_=plan_rods(original,settings)
    result,_=build_recorded(original,candidate,settings,native_assets=True)
    assert len(result.duplexes)==2
    assert {pid for pid,_,_ in calls} == {'gold-0','gold-1'}
    assert all(fixed and method=='distal-bundle-clearance-v1' for _,fixed,method in calls)
    from backend.core.nanoparticle_attachment_obstacles import particle_clearance
    from backend.core.design_geometry import fitting_geometry
    geometry=fitting_geometry(result)
    for old in original.nanoparticles:
        current=next(p for p in result.nanoparticles if p.id==old.id)
        assert current.pose.to_array()[:3,3] == pytest.approx(old.pose.to_array()[:3,3],abs=1e-9)
        assert particle_clearance(result,geometry,old.id) >= -1e-6
