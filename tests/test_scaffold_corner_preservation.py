"""Preservation scope and failure guards, without constructing molecular fixtures."""
from types import SimpleNamespace

from backend.core.scaffold_corner_preservation import active_entries, source_key


def test_before_first_history_entry_has_no_preservation_source():
    design = SimpleNamespace(feature_log=[object()], feature_log_cursor=-2,
                             feature_log_sub_cursor=None)
    assert active_entries(design) == []


def test_active_history_slices_at_top_level_and_within_routing_group():
    from backend.core.models import Design, RoutingClusterLogEntry, MinorMutationLogEntry
    # Empty command rows exercise the cursor only; no geometry is constructed.
    first = MinorMutationLogEntry(op_subtype='nick', label='Nick', params={})
    second = MinorMutationLogEntry(op_subtype='nick', label='Nick', params={})
    group = RoutingClusterLogEntry(children=[first, second])
    design = Design(feature_log=[group], feature_log_cursor=0, feature_log_sub_cursor=0)
    assert active_entries(design)[0].children == [first]
    assert design.feature_log[0].children == [first, second]
    assert source_key(design) is None
    design.feature_log_sub_cursor = -2
    assert active_entries(design)[0].children == []


def test_physical_reference_cannot_supply_a_native_corner_donor(monkeypatch):
    from backend.core import scaffold_corner_preservation as preservation
    from backend.core import atomistic
    preservation.clear_cache()
    monkeypatch.setattr(preservation, '_source', lambda _: (SimpleNamespace(atomistic_reference=object()), True))
    def unexpected(*args, **kwargs):
        raise AssertionError('Physical donor must be refused before atom construction')
    monkeypatch.setattr(atomistic, 'build_atomistic_model', unexpected)
    assert preservation._donor(None, 'physical-reference-test') == {}


def test_missing_rigid_anchors_cannot_authorize_copy(monkeypatch):
    from backend.core import scaffold_corner_preservation as preservation
    atom = SimpleNamespace(helix_id='h', bp_index=0, direction='forward', name="O3'",
        crossover_id=None, extra_base_k=None, copy_k=0, extension_id=None, residue='DA', x=0., y=0., z=0.)
    link = SimpleNamespace(id='link')
    model = SimpleNamespace(atoms=[atom])
    key = preservation.identity(atom)
    monkeypatch.setattr(preservation, 'membership', lambda *args: [(link, {0}, {0})])
    donor = {'link': (link, {key: (1., 0., 0.)}, {key})}
    assert preservation._copy_matching(None, model, donor) == {}
    assert (atom.x, atom.y, atom.z) == (0., 0., 0.)


def test_pending_donor_uses_only_the_active_history_prefix():
    from backend.core.models import Design, SnapshotLogEntry
    from backend.core.scaffold_corner_preservation import pending_source, _source
    first = SnapshotLogEntry(op_kind='auto-scaffold-seamed', label='Autoscaffold', params={})
    future = first.model_copy(update={'id': 'future'})
    before = Design(feature_log=[first, future], feature_log_cursor=0)
    after = before.model_copy()
    with pending_source(before, after):
        source, ready = _source(after)
    assert ready and source.feature_log == [first]
    assert source.feature_log_cursor == -1
    assert before.feature_log == [first, future]  # no mutation of the live history


def test_sequence_change_preserves_sugar_and_transports_new_base(monkeypatch):
    import numpy as np
    from backend.core import scaffold_corner_preservation as preservation
    def atom(name, xyz, residue='DA', bp=1):
        return SimpleNamespace(helix_id='h',bp_index=bp,direction='forward',name=name,
            crossover_id='link' if bp else None,extra_base_k=0 if bp else None,
            copy_k=0,extension_id=None,residue=residue,x=xyz[0],y=xyz[1],z=xyz[2])
    names=["C1'","C2'","C3'","C4'"]
    xyz=np.array([[0.,0,0],[1.,0,0],[0.,1,0],[0.,0,1]])
    anchors=[atom(n,p,bp=0) for n,p in zip(names,xyz)]
    original=anchors+[atom(n,p+3) for n,p in zip(names,xyz)]+[atom('N9',[4.,4,4])]
    current=anchors+[atom(n,p+6,'DC') for n,p in zip(names,xyz)]+[atom('N1',[7.,7,7],'DC')]
    link=SimpleNamespace(id='link');model=SimpleNamespace(atoms=current)
    monkeypatch.setattr(preservation,'membership',lambda *args:[(link,set(range(9)),set(range(4,9)))])
    points={preservation.identity(a):(a.x,a.y,a.z) for a in original}
    donor={'link':(link,points,set(list(points)[4:]))}
    preservation._copy_matching(None,model,donor)
    np.testing.assert_allclose([[a.x,a.y,a.z] for a in current[4:8]],xyz+3,atol=1e-12)
    np.testing.assert_allclose([current[8].x,current[8].y,current[8].z],[4,4,4],atol=1e-12)
    assert current[8].residue=='DC' and current[8].name=='N1'


def test_rigid_map_accepts_rotation_but_not_anchor_deformation():
    import numpy as np
    from backend.core.scaffold_corner_preservation import _rigid_map
    xyz=np.array([[0.,0,0],[1.,0,0],[0.,1,0],[0.,0,1]])
    target=xyz@np.array([[0.,1,0],[-1.,0,0],[0.,0,1]])+4
    r,t=_rigid_map(xyz,target)
    np.testing.assert_allclose(xyz@r+t,target,atol=1e-12)
    target[-1,2]+=.1
    assert _rigid_map(xyz,target) is None


def test_later_conflict_does_not_restore_refitted_coordinates(monkeypatch):
    from backend.core import scaffold_corner_preservation as p
    model=SimpleNamespace(atoms=[])
    monkeypatch.setattr(p,'source_key',lambda d:'key')
    monkeypatch.setattr(p,'_donor',lambda *a:{})
    copied=[]
    monkeypatch.setattr(p,'_copy_matching',lambda *a:copied.append(True))
    def forbidden(*a):raise AssertionError('New conflict must not invalidate old placement')
    monkeypatch.setattr(p,'_safe',forbidden)
    p.preserve(SimpleNamespace(atomistic_reference=None),model)
    assert copied==[True]


def test_native_corner_stays_fixed_after_autostaple_and_explicit_move():
    import numpy as np
    from backend.api import headless_build as hb, state
    from backend.api.doc_context import _skip_geometry
    from backend.api.routes_corner import CreateCornerRequest, create_corner
    from backend.api.routes_nucleotide_transforms import NucleotideTransformBody, put_nucleotide_transform
    from backend.core.models import LatticeType, Design
    from backend.core.atomistic import build_atomistic_model
    from backend.core.scaffold_corner_preservation import membership, identity, clear_cache, _BACKBONE
    from scripts.benchmark_corner_warm_start import clear
    from scripts.qualify_hc_corner_context import replay

    def points(d):
        clear();clear_cache()
        m=build_atomistic_model(d)
        ids=set().union(*(ids for _,ids,_ in membership(d,m)))
        return {identity(m.atoms[i])[:-1]:np.array([m.atoms[i].x,m.atoms[i].y,m.atoms[i].z])
                for i in ids if m.atoms[i].name in _BACKBONE}
    with hb.scratch_session(LatticeType.HONEYCOMB):
        token=_skip_geometry.set(True)
        try:
            d=hb.create_bundle([(0,1),(1,1),(1,2),(1,3),(0,3),(0,2)],168,lattice=LatticeType.HONEYCOMB)
            d,revision=state.copy_for_persist()
            create_corner(CreateCornerRequest(cluster_id=d.cluster_transforms[0].id,
                position_bp=90,angle_deg=90,direction_deg=0,
                expected_design_id=d.id,expected_revision=revision))
            hb.auto_scaffold()
            before=points(state.get_or_404())
            hb.full_autostaple()
            saved=Design.model_validate_json(state.get_or_404().model_dump_json())
            after=points(replay(saved.model_dump(mode='json')))
            assert before.keys()==after.keys()
            np.testing.assert_array_equal(list(before.values()),[after[k] for k in before])
            domain=next(dm for s in saved.scaffolds() for dm in s.domains
                        if abs(dm.end_bp-dm.start_bp)>6)
            nick_bp=(domain.start_bp+domain.end_bp)//2
            for operation in (hb.nick,hb.ligate):
                operation(domain.helix_id,nick_bp,domain.direction)
                edited=points(replay(state.get_or_404().model_dump(mode='json')))
                assert edited.keys()==after.keys()
                np.testing.assert_array_equal([edited[k] for k in after],list(after.values()))
            link=next(k[4] for k in after if k[4])
            put_nucleotide_transform(NucleotideTransformBody(kind='extra_base',crossover_id=link,
                extra_base_k=0,pivot=[0,0,0],translation=[1,2,3],rotation=[0,0,0,1]))
            moved=points(replay(state.get_or_404().model_dump(mode='json')))
            for k,v in after.items():
                expected=v+[1,2,3] if k[4]==link and k[5]==0 else v
                np.testing.assert_allclose(moved[k],expected,rtol=0,atol=1e-12)
        finally:
            _skip_geometry.reset(token)
