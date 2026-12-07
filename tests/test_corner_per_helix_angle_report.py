"""Angle review must expose failed donors and regressions, not just coverage."""
import json
from scripts.report_corner_per_helix_angles import summarize


def test_review_preserves_failed_donors_partial_coverage_and_regressions(tmp_path):
    (tmp_path/'manifest.json').write_text(json.dumps(dict(angles=[30,35,40,45],label='diagnostic',scope='test')))
    def save(angle,report):
        folder=tmp_path/f'a{angle}';folder.mkdir()
        (folder/'report.json').write_text(json.dumps(report))
        (folder/'complete.json').write_text('{}')
        return folder
    base=dict(case='square-3x6',variant='base',matched=12,total=18,passed=True)
    extension=dict(base,variant='extension',matched=18,passed=False,clashes=1,piercings=0,replay_max_nm=0.,build_ms=1.,audit_ms=2.)
    folder=save(30,dict(status='validated-with-fallbacks',added_conformers=5,cases=[base,extension],preparation_failures={}))
    (folder/'donor-replay.json').write_text('{"verified":true}')
    save(35,dict(status='donor-solve-failed',added_conformers=0,cases=[base],preparation_failures={}))
    save(40,dict(status='donor-preflight-failed',cases=[],preparation_failures={'square-3x6':'no material'}))
    result=summarize(tmp_path)
    assert result['completed']==3 and result['planned']==4
    assert result['solved']==1 and result['replayed_solutions']==1
    assert result['passing_contexts']==0
    assert [r['angle'] for r in result['regressions']]==[30]
    assert result['rows'][1]['contexts'][0]['after'] is None
    assert result['rows'][-1]['status']=='incomplete'


def test_review_admission_needs_replay_and_every_primary_context():
    from scripts.package_corner_angle_review import qualifies, REQUIRED
    contexts=[dict(case=n,passed=True,regression=False) for n in REQUIRED]
    row=dict(donor_replayed=True,preparation_failures={},contexts=contexts)
    assert qualifies(row)
    assert not qualifies(dict(row,donor_replayed=False))
    assert not qualifies(dict(row,contexts=contexts[:-1]))
    # Wider coverage gaps remain explicit fallback cases, not a reason to hide
    # a successfully qualified extension for the primary contexts.
    assert qualifies(dict(row,contexts=contexts+[dict(case='square-3x8',passed=False,regression=False)]))
    assert not qualifies(dict(row,contexts=contexts+[dict(case='square-3x8',passed=False,regression=True)]))


def test_review_class_ids_do_not_collide_across_angle_shards():
    from copy import deepcopy
    from scripts.package_corner_angle_review import reindex_extensions
    meta=dict(classes=[dict(id=9,anchor='a9',layout=2,variants=[{'array':'f9'}]),
                       dict(id=10,anchor='extension_anchor_0',layout=3,variants=[{'array':'extension_fit_0'}])])
    before=deepcopy(meta)
    assert reindex_extensions(meta,50000)==50001
    assert meta['classes'][0]==before['classes'][0]
    assert meta['classes'][1]=={**before['classes'][1],'id':50000}
    other=deepcopy(before)
    assert reindex_extensions(other,50001)==50002
    assert other['classes'][1]['id']!=meta['classes'][1]['id']


def test_prepare_only_pins_campaign_without_running_geometry(monkeypatch,tmp_path):
    from scripts import validate_corner_per_helix_angles as campaign
    from backend.library import corner_preview_library as library
    base=tmp_path/'base';base.mkdir();(base/'manifest.json').write_text('{}')
    monkeypatch.setattr(library,'library_root',lambda:base)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('NADOC_VALIDATION_SCOPE','1')
    root=tmp_path/'campaign'
    monkeypatch.setattr(campaign.sys,'argv',['campaign','--root',str(root),'--angles','30','35','--prepare-only'])
    def forbidden(*args):raise AssertionError('Preparation launched geometry')
    monkeypatch.setattr(campaign,'run_case',forbidden)
    campaign.main()
    assert json.loads((root/'manifest.json').read_text())['angles']==[30,35]
    assert not list(root.glob('a*'))
