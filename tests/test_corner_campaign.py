"""Campaign coverage and failure admission must remain complete and fail closed."""
import pytest

from experiments.corner_campaign_io import cases, completed, seal, write
from experiments.corner_campaign_repair import defect_graph, repair_scopes


def test_default_grid_covers_each_residue_class_once():
    grid=cases(range(30,151,5),['hc','square'],[0])
    assert len(grid)==1325
    for angle in range(30,151,5):
        for family,period in [('hc',21),('square',32)]:
            rows=[r for r in grid if r['angle']==angle and r['family']==family]
            assert len(rows)==period
            assert {r['phase'] for r in rows}==set(range(period))
    with pytest.raises(ValueError): cases([60],['hc'],[0],[21])
    with pytest.raises(ValueError): cases([60,60],['hc'],[0])


def test_fixed_environment_defect_is_unresolved_not_silently_moved():
    verdict={'whole':{'clashes':[{'serials':[7,8],'template_indices':[0]}],'piercings':[]},'strict':{'passed':False}}
    graph=defect_graph(verdict,[{1,2}])
    assert graph['unmovable_defect']
    assert repair_scopes(graph)==[]


def test_chemistry_only_failure_triggers_joint_fit_and_cover_is_bounded():
    verdict={'whole':{'clashes':[],'piercings':[]},'strict':{'passed':False}}
    graph=defect_graph(verdict,[{1},{2},{3}])
    assert repair_scopes(graph,limit=1)==[[0,1,2]]
    graph={'nodes':[2,6,10,14],'owners':[[2],[10]],'unmovable_defect':False}
    assert repair_scopes(graph)==[[2,10],[2,6,10,14]]


def test_resume_requires_replay_and_hashes(tmp_path):
    assert not completed(tmp_path)
    write(tmp_path/'report.json',{'passed':True})
    seal(tmp_path,'complete.json',[tmp_path/'report.json'],replay_exact=False)
    with pytest.raises(ValueError,match='UNVERIFIED'): completed(tmp_path)
    seal(tmp_path,'complete.json',[tmp_path/'report.json'],replay_exact=True)
    assert completed(tmp_path)
    write(tmp_path/'report.json',{'passed':False})
    with pytest.raises(ValueError,match='MISMATCH'): completed(tmp_path)


def test_repair_clean_model_skips_optimization(monkeypatch):
    from experiments import corner_campaign_repair as module
    class Source:
        def model_dump_json(self): return '{}'
    model=object(); good={'passed':True}
    monkeypatch.setattr(module,'audit',lambda *_:good)
    result, report=module.repair(Source(),model,None,{},42,lambda *_:pytest.fail('Unexpected trial'))
    assert result is model and report['status']=='already-pass' and report['trials']==0


def test_trial_gate_rejects_remaining_defects(monkeypatch):
    # A successful optimizer is not part of the acceptance oracle.
    from experiments.corner_campaign_repair import quality
    bad={'strict':{'backbone_bonds_pass':True,'bridge_angles_pass':True},
         'whole':{'clashes':[], 'piercings':[{'bond_serials':[0,1]}]}}
    clean={'strict':bad['strict'],'whole':{'clashes':[],'piercings':[]}}
    assert quality(clean)<quality(bad)


def test_worker_failure_does_not_stop_later_cases(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace
    from scripts import run_corner_template_campaign as runner
    grid=cases([60],['square'],[0],[0,1])
    manifest={'status':'ready','implementation':{},'inputs':{},'runtime':{'python':sys.version,'packages':[]},
              'cases':grid,'min_free_gib':0,'timeout_seconds':1}
    write(tmp_path/'manifest.json',manifest)
    monkeypatch.setattr(runner,'distributions',lambda:[])
    def worker(root,spec,mode,timeout):
        if spec['name']==grid[0]['name']:
            raise RuntimeError('Injected worker failure')
        folder=root/'cases'/spec['name']
        if mode=='prepare': seal(folder,'inputs.json',[])
        if mode=='evaluate': seal(folder,'evaluated.json',[])
        if mode=='replay': write(folder/'replay.json',{'exact':True})
        return .1
    monkeypatch.setattr(runner,'worker',worker)
    def summary(root,changed=None):
        return {'rows':[runner.read(root/'cases'/s['name']/'state.json') for s in grid]}
    # During the first intermediate update, the next case is still pending.
    monkeypatch.setattr(runner,'summarize',lambda root,changed=None: summary(root) if changed is None else {})
    args=SimpleNamespace(root=tmp_path,only=None,limit=None,command='run',retry_failed=False)
    assert runner.run(args)==1
    assert runner.read(tmp_path/'cases'/grid[0]['name']/'state.json')['status']=='error'
    assert completed(tmp_path/'cases'/grid[1]['name'])


def test_known_plane_rejection_is_distinct_from_software_error(monkeypatch):
    from types import SimpleNamespace
    from scripts import corner_template_case as worker
    class Source:
        helices=[SimpleNamespace(id='h')]
        cluster_transforms=[SimpleNamespace(id='c',helix_ids=['h'])]
        def model_dump_json(self): return '{}'
    spec={'position':98,'angle':150,'direction':0}
    message='Each helix must cross the corner plane exactly once; move the plane or reduce the angle.'
    def reject(*args): raise ValueError(message)
    monkeypatch.setattr(worker,'evaluate_corner_preview',reject)
    assert worker.make_corner(Source(),spec)==(None,message)
    def broken(*args): raise ValueError('Unexpected implementation failure')
    monkeypatch.setattr(worker,'evaluate_corner_preview',broken)
    with pytest.raises(ValueError,match='Unexpected'): worker.make_corner(Source(),spec)


def test_chemical_and_contact_failures_include_all_fit_regions():
    verdict={'whole':{'clashes':[{'serials':[1,9],'template_indices':[0]}],'piercings':[]},
             'strict':{'passed':False,'backbone_bonds_pass':False,'bridge_angles_pass':True}}
    graph=defect_graph(verdict,[{1},{2},{3}])
    assert repair_scopes(graph)==[[0,1,2]]
