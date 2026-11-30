"""Endpoint search contracts on numerical clouds and read-only native fixtures."""
import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from experiments.corner_endpoint_templates import EndpointCloud, compare_endpoints, search_templates


def cloud(*, offset=(0,0), retreat=(0,0), shift=(0,0,0)):
    keys = tuple((side,'FORWARD','DT',name) for side in range(2)
                 for name in ("C1'","C3'","C4'"))
    xyz = np.array([[0,0,0],[1,0,0],[.2,1,0],[0,0,3],[0,1,3],[1,.2,3]],float)
    return EndpointCloud(keys,xyz+shift,offset,retreat)


def test_proper_frame_match_and_input_immutability():
    source = cloud()
    rotation = Rotation.from_rotvec([.3,-.1,.2]).as_matrix()
    target = EndpointCloud(source.keys,source.xyz@rotation+[10,3,-2])
    match = compare_endpoints(source,target)
    assert match['max_nm'] < 1e-12
    assert match['phase_error_deg'] < 1e-5
    with pytest.raises(ValueError):
        source.xyz[0] = 0
    reflected = source.xyz.copy(); reflected[:,0] *= -1
    assert compare_endpoints(source,EndpointCloud(source.keys,reflected))['max_nm'] > .1


def test_endpoint_adjustment_can_find_template_and_prefers_smallest_edit():
    template = cloud()
    wrong = template.xyz.copy(); wrong[3:] += [1,0,0]
    baseline = EndpointCloud(template.keys,wrong)
    one = cloud(offset=(-1,0),retreat=(1,0))
    two = cloud(offset=(-2,0),retreat=(2,0))
    result = search_templates([baseline,two,one],{'solved':template})
    assert result['unadjusted']['classification'] == 'miss'
    assert result['selected']['offsets_bp'] == (-1,0)
    assert result['selected']['classification'] == 'exact'
    assert result['candidate_count'] == 3
    assert search_templates([baseline],{'solved':template})['selected'] is None


def test_wrong_atom_identity_nonfinite_and_unvalidated_tolerance_rejected():
    original = cloud()
    keys = tuple((side,direction,'DA',name) for side,direction,_,name in original.keys)
    assert compare_endpoints(original,EndpointCloud(keys,original.xyz)) is None
    assert search_templates([EndpointCloud(keys,original.xyz)],{'T':original})['comparisons'] == 0
    with pytest.raises(ValueError):
        EndpointCloud(original.keys,original.xyz*np.nan)
    with pytest.raises(ValueError):
        search_templates([original],{'T':original},seed_nm=-1)


def test_close_positions_with_bad_phase_are_not_admitted_as_seed():
    original = cloud()
    xyz = original.xyz.copy()
    center = xyz[3:].mean(0)
    xyz[3:] = (xyz[3:]-center) @ Rotation.from_rotvec([0,0,.1]).as_matrix()+center
    target = EndpointCloud(original.keys,xyz)
    result = search_templates([target],{'T':original},seed_nm=.2,phase_deg=.01)
    assert result['closest']['max_nm'] < .2
    assert result['selected'] is None


def test_paired_tip_enumeration_respects_occupancy_and_protected_connections(monkeypatch):
    from types import SimpleNamespace as Obj
    from experiments.corner_endpoint_templates import NativeEndpointIndex
    from backend.core.models import Direction
    def link(identity,a,b,bpa,bpb,direction):
        return Obj(id=identity,three_prime_helix_id=a,five_prime_helix_id=b,
                   three_prime_bp=bpa,five_prime_bp=bpb,
                   three_prime_direction=direction,five_prime_direction=direction)
    seams = [link('forward','A','B',20,30,Direction.FORWARD),
             link('reverse','B','A',30,20,Direction.REVERSE)]
    domains = [Obj(helix_id=hid,direction=d,start_bp=lo if d==Direction.FORWARD else hi,
                   end_bp=hi if d==Direction.FORWARD else lo,overhang_id=None,binds_overhang_id=None)
               for hid,lo,hi in [('A',0,20),('B',30,50)] for d in Direction]
    design = Obj(helices=[Obj(id=hid,label=None,loop_skips=[]) for hid in ('A','B')],
                 forced_ligations=seams,strands=[Obj(domains=domains)],crossovers=[])
    atoms = [Obj(helix_id=hid,bp_index=bp,direction=d.value,crossover_id=None,
                 extension_id=None,copy_k=0,residue='DT',name=name,x=x,y=y,z=bp*.334)
             for hid,lo,hi in [('A',0,20),('B',30,50)] for bp in range(lo,hi+1)
             for d in Direction for name,x,y in [("C1'",0,0),("C3'",1,0),("C4'",0,1)]]
    monkeypatch.setattr('backend.core.corner_seam_placement.corner_insert_links',lambda _:seams)
    index = NativeEndpointIndex(design,Obj(atoms=atoms))
    candidates = index.candidates(('A','B'),max_retreat=8)
    assert len(candidates) == 81
    assert candidates[-1].offsets == (-8,8)
    assert len(index.candidates(('A','B'),max_retreat=32)) == 400
    design.crossovers = [Obj(half_a=Obj(helix_id='A',index=17),half_b=Obj(helix_id='X',index=5))]
    assert len(index.candidates(('A','B'),max_retreat=8)) == 27
    design.helices[1].loop_skips = [Obj(bp_index=31)]
    assert len(index.candidates(('A','B'),max_retreat=8)) == 3
    with pytest.raises(ValueError):
        index.candidates(('A','B'),max_retreat=33)
    assert [(d.start_bp,d.end_bp) for d in domains] == [(0,20),(20,0),(30,50),(50,30)]


def test_batched_alignment_matches_scalar_oracle():
    from experiments.corner_endpoint_templates import endpoint_distances
    source = cloud()
    rng = np.random.default_rng(981)
    targets = [EndpointCloud(source.keys,source.xyz+rng.normal(0,.1,source.xyz.shape)) for _ in range(20)]
    rmsd, maximum = endpoint_distances(source,targets)
    for i,target in enumerate(targets):
        oracle = compare_endpoints(source,target)
        assert rmsd[i] == pytest.approx(oracle['rmsd_nm'],abs=1e-12)
        assert maximum[i] == pytest.approx(oracle['max_nm'],abs=1e-12)
    assert endpoint_distances(source,[])[0].size == 0


def test_degenerate_phase_frame_and_invalid_edit_metadata_refused():
    original = cloud()
    with pytest.raises(ValueError,match='degenerate'):
        EndpointCloud(original.keys,np.zeros_like(original.xyz))
    with pytest.raises(ValueError,match='integers'):
        EndpointCloud(original.keys,original.xyz,retreat=(-1,0))
    with pytest.raises(ValueError,match='triad'):
        EndpointCloud(original.keys[:-1],original.xyz[:-1])
