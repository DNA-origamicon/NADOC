"""Rigid invariance, duplicate safety and portable overlay identity contracts."""
import gzip
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from experiments.corner_endpoint_templates import EndpointCloud
from experiments.corner_per_helix_package import canonical_coordinates, consolidate, export_overlay, sha
from backend.library.corner_preview_library import PreviewLookup


def entry():
    keys=tuple((0,'FORWARD','DA',name) for name in ("C1'","C3'","C4'"))
    return dict(id='sample',anchor=EndpointCloud(keys,np.array([[0.,0.,0.],[1.,0.,0.],[0.,1.,0.]])),
                fit_keys=((0,0,'FORWARD',0,'DA','P'),),xyz=np.array([[.2,.3,.4]]),source={'context':'one'})


def test_canonicalization_and_dedup_ignore_only_proper_rigid_motion():
    e=entry();rotation=np.array([[0.,1.,0.],[-1.,0.,0.],[0.,0.,1.]])
    other={**e,'id':'other','anchor':EndpointCloud(e['anchor'].keys,e['anchor'].xyz@rotation+7),
           'xyz':e['xyz']@rotation+7,'source':{'context':'two'}}
    a,f=canonical_coordinates(e['anchor'],e['xyz']);b,g=canonical_coordinates(other['anchor'],other['xyz'])
    np.testing.assert_allclose(a,b,atol=1e-14);np.testing.assert_allclose(f,g,atol=1e-14)
    result=consolidate([e,other]);assert len(result)==1 and len(result[0]['aliases'])==2
    # Same endpoints but a different conformation must remain available.
    changed={**e,'xyz':e['xyz']+np.array([[0.,0.,.01]])}
    assert len(consolidate([e,changed]))==2
    # A reflected fitted coordinate is not a proper rigid duplicate.
    reflected={**e,'xyz':e['xyz']*np.array([1,1,-1])}
    assert len(consolidate([e,reflected]))==2
    assert len(consolidate([e,{**e,'fit_keys':((0,0,'REVERSE',0,'DA','P'),)}]))==2


def test_portable_overlay_retains_old_variants_and_explicit_priority(tmp_path):
    e=entry();base=tmp_path/'base';base.mkdir()
    name='square-a80'
    metadata=dict(layouts=[[e['anchor'].keys,e['fit_keys']]],classes=[dict(id=9,layout=0,anchor='a',variants=[dict(id='old',array='f')])])
    (base/(name+'.json.gz')).write_bytes(gzip.compress(json.dumps(metadata).encode()))
    np.savez_compressed(base/(name+'.npz'),a=e['anchor'].xyz,f=e['xyz'])
    spec={p.name:sha(p) for p in base.iterdir()}
    (base/'manifest.json').write_text(json.dumps(dict(version=1,shards={name:spec})))
    design=SimpleNamespace(lattice_type=SimpleNamespace(value='SQUARE'),feature_log=[])
    for prefer in (False,True):
        out=tmp_path/str(prefer)
        export_overlay(base,out,name,consolidate([e]),prefer_new=prefer)
        lookup=PreviewLookup(design,80,root=out)
        assert len(lookup.entries)==2
        matches=lookup.matches(e['anchor'],e['fit_keys'])
        assert len(matches)==2
        assert matches[0][0]['id']==('sample' if prefer else 'old')
    assert sha(base/(name+'.npz'))==spec[name+'.npz']


def test_diagnostic_build_cannot_claim_cached_full_model_as_library_coverage(monkeypatch):
    import pytest
    from backend.library import corner_runtime_store as cache
    from scripts.finalize_corner_per_helix import build_uncached
    from experiments import corner_endpoint_templates as templates
    sentinel=object()
    monkeypatch.setattr(cache,'validated_model',lambda _:sentinel)
    monkeypatch.setattr(templates,'NativeEndpointIndex',lambda *args:SimpleNamespace(pairs={'one':[], 'two':[]}))
    class Lookup:
        events=[]
        misses=[]
        def build(self,design):
            assert cache.validated_model(design) is None
            return sentinel
    lookup=Lookup()
    with pytest.raises(AssertionError):build_uncached(lookup,None)
    assert cache.validated_model(None) is sentinel
    lookup.events=[{'helix':0}];lookup.misses=[[1,3]]
    assert build_uncached(lookup,None) is sentinel
    assert cache.validated_model(None) is sentinel


def test_preparation_failure_leaves_no_partial_final_destination(monkeypatch,tmp_path):
    import pytest
    from scripts import consolidate_corner_per_helix as workflow
    root=tmp_path/'run'
    def fail(destination,target):
        destination.mkdir();(destination/'partial.txt').write_text('partial')
        raise RuntimeError('interrupted preparation')
    monkeypatch.setattr(workflow,'prepare',fail)
    with pytest.raises(RuntimeError,match='interrupted'):
        workflow.prepare_atomic(root,Path('unused'))
    assert not root.exists() and list(tmp_path.iterdir())==[]
    def success(destination,target):
        destination.mkdir();(destination/'manifest.json').write_text('{}')
    monkeypatch.setattr(workflow,'prepare',success)
    workflow.prepare_atomic(root,Path('unused'))
    assert (root/'manifest.json').read_text()=='{}'


def test_orchestrator_resumes_sealed_stages_and_rejects_tampering(monkeypatch,tmp_path):
    import pytest
    from scripts import run_corner_per_helix as workflow
    target=tmp_path/'input.json';target.write_text('source')
    root=tmp_path/'run';root.mkdir()
    (root/'manifest.json').write_text(json.dumps(dict(source={'sha256':sha(target)},code={},inputs={})))
    result=root/'completed.json';result.write_text('completed')
    receipt=dict(files={'completed.json':sha(result)},implementation={})
    for stage in ('solve','replay','finalize'):
        (root/(stage+'-complete.json')).write_text(json.dumps(receipt))
    monkeypatch.setenv('NADOC_VALIDATION_SCOPE','1')
    monkeypatch.setattr(workflow.sys,'argv',['runner','--root',str(root),'--target',str(target)])
    def forbidden(*args,**kwargs):raise AssertionError('Completed stages reran')
    monkeypatch.setattr(workflow.subprocess,'run',forbidden)
    workflow.main()
    result.write_text('changed')
    with pytest.raises(ValueError,match='Changed completed stage'):
        workflow.main()
