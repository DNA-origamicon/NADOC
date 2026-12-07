"""Serialized post-panel A/B qualification using frozen native command history.

No authored documents or production promotion. Join sources replay Join before
both routers; explicitly authorized ordinary-Corner controls use Corner before
both routers. Every geometry comparison fixes the resulting topology/chemistry.
"""
import argparse
from contextlib import nullcontext
from dataclasses import asdict
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import traceback

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.benchmark_hc_join_full_panel import GRANT,LABEL,dump,history,audit


def replay(recorded,expected=None):
    from backend.core.models import Design
    from backend.core.part_history_proof import root_design,command_rows,digest,AUTHORING_FIELDS
    from backend.core.scaffold_corner_preservation import prefix_before
    from backend.api.part_proof_commands import execute
    saved=Design.model_validate(recorded)
    d=root_design(saved.recipe_root,input_sources=saved.input_sources)
    rows=list(command_rows(saved,100000))
    for i,(fid,kind,params) in enumerate(rows):
        prefix=prefix_before(saved,fid)
        d=d.copy_with(feature_log=prefix.feature_log,feature_log_cursor=-1,feature_log_sub_cursor=None)
        d=execute(kind,d,params)
        following=prefix_before(saved,rows[i+1][0]) if i+1<len(rows) else saved
        d=d.copy_with(feature_log=following.feature_log,feature_log_cursor=-1,feature_log_sub_cursor=None)
    if saved.document_history:
        from backend.core.document_operations import apply_metadata
        d=apply_metadata(saved,d)
    actual=digest(d.model_dump(mode='json',include=AUTHORING_FIELDS))
    if expected is not None and actual!=expected: raise AssertionError('Authoring fingerprint changed during replay')
    return d


def route_both(design):
    from backend.api import headless_build as hb,state
    state.load_design(design)
    results={}
    for name,call in [('scaffold',hb.auto_scaffold),('staple',hb.full_autostaple)]:
        before=state.get_or_404().model_dump_json();start=time.perf_counter()
        try:
            call();results[name]=dict(command_completed=True)
        except Exception as exc:
            results[name]=dict(command_completed=False,error=str(exc),original_retained=state.get_or_404().model_dump_json()==before)
        results[name]['seconds']=time.perf_counter()-start
    return state.get_or_404().model_copy(deep=True),results


def make_input(case,campaign):
    from backend.api import headless_build as hb,state
    from backend.core.models import LatticeType
    if case['kind']=='corner':
        from backend.api.routes_corner import create_corner,CreateCornerRequest
        d=hb.create_bundle([(0,1),(1,1),(1,2),(1,3),(0,3),(0,2)],168,
            lattice=LatticeType.HONEYCOMB,name='__diagnostic__HC_Corner_context')
        cluster=d.cluster_transforms[0].id
        d=hb.rename_cluster(cluster,'Corner control')
        d,revision=state.copy_for_persist()
        create_corner(CreateCornerRequest(cluster_id=cluster,position_bp=case['bp'],
            angle_deg=case['angle'],direction_deg=0,expected_design_id=d.id,expected_revision=revision))
        return route_both(state.get_or_404().model_copy(deep=True))
    if case['kind']=='legacy':
        raw=(campaign/'inputs'/case['file']).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=case['input_sha256']: raise ValueError('Pinned legacy source changed')
        data=json.loads(raw);d=replay(data)
        from backend.core.part_history_proof import command_rows,AUTHORING_FIELDS,authoring_value
        from backend.core.models import Design
        saved=Design.model_validate(data)
        assert all(authoring_value(d,k)==authoring_value(saved,k) for k in AUTHORING_FIELDS)
        kinds=[kind for _,kind,_ in command_rows(d,100000)]
        assert 'cluster-join' in kinds
        if 'full-autostaple' not in kinds:
            return route_both(d)
        assert kinds.index('cluster-join')<kinds.index('auto-scaffold-seamed')<kinds.index('full-autostaple')
        return d,dict(replayed_existing_join_then_both_routers=True)
    path=campaign/'expanded'/case['input_case']/'process.json.gz'
    if hashlib.sha256(path.read_bytes()).hexdigest()!=case['input_sha256']: raise ValueError('Pinned panel history changed')
    data=json.loads(gzip.decompress(path.read_bytes()))
    if case['kind']=='routing-retry':
        return route_both(replay(data['joined']))
    d=replay(data['final'],case['authoring_fingerprint'])
    return d,dict(replayed_existing_join_then_both_routers=True)


def measure(design,model):
    from backend.core.clash import clash_report
    from backend.core.piercing_display import display_piercings
    from backend.core.corner_seam_projection import clear_projection_cache,remember_native_projection
    from backend.core.bevel_geometry_cache import clear
    from experiments.hc_corner_piercing_candidate import contacts
    clear_projection_cache();clear();remember_native_projection(design,model)
    # Preserve the native detector failure as missing evidence, not a clean
    # result. Ordinary Corner controls can have a degenerate synthetic straight
    # reference even when their posed model is finite. Continue independent
    # candidate regeneration without changing the detector or its predicate.
    try:
        toggle=clash_report(design).to_dict()
    except ValueError as exc:
        if str(exc) != 'Corner environment coordinates must be finite.':
            raise
        import traceback
        toggle=dict(count=None,clashes=None,status='unavailable',
            error=str(exc),traceback=traceback.format_exc(),
            interpretation='Native Clash measurement failed; not zero clashes or a geometry pass')
    return dict(toggle=toggle,piercing=display_piercings(model),
        diagnostic_atomic_contacts=len(contacts(model)))


def reference_audit(design):
    """Same posed beads/predicate; observe the effect of straight Corner fitting."""
    from unittest.mock import patch
    from backend.core import clash
    from backend.core.design_geometry import _geometry_for_design
    import numpy as np
    posed_keys,posed=clash._bead_arrays(design)
    straight=design.model_copy(update={'cluster_transforms':[],'deformations':[]})
    native_keys,native=clash._bead_arrays(straight)
    rows=_geometry_for_design(straight,_corner_seams=False)
    bare_keys=[(r['helix_id'],int(r['bp_index']),r['direction'],int(r.get('copy_k',0))) for r in rows]
    bare=np.asarray([r['backbone_position'] for r in rows])
    native_map=dict(zip(native_keys,native));bare_map=dict(zip(bare_keys,bare))
    ordinary=clash.clash_report(design).to_dict()
    def arrays(d):
        return (posed_keys,posed) if d.cluster_transforms else (bare_keys,bare)
    with patch.object(clash,'_bead_arrays',arrays):
        alternative=clash.clash_report(design).to_dict()
    details=[]
    for c in ordinary['clashes']:
        keys=[(c[s]['helix_id'],c[s]['bp_index'],c[s]['direction'],0) for s in ('a','b')]
        details.append(dict(pair=c,native_straight_nm=float(np.linalg.norm(native_map[keys[0]]-native_map[keys[1]])),
            without_straight_corner_fit_nm=float(np.linalg.norm(bare_map[keys[0]]-bare_map[keys[1]]))))
    return dict(label=LABEL,production_changed=False,posed_coordinates_unchanged=True,
        threshold_nm=.65,designed_margin_nm=2.,native=ordinary,
        diagnostic_without_straight_corner_fit=alternative,original_marker_reference_details=details,
        interpretation='Reference audit only; alternative counts do not replace native panel results')


def worker(campaign,folder):
    import numpy as np
    from backend.api import headless_build as hb
    from backend.api.doc_context import _skip_geometry
    from backend.api.routes_display_geometry import _display_atomistic_model
    from backend.core.models import LatticeType
    from backend.core.scaffold_corner_preservation import clear_cache as clear_donors
    from scripts.benchmark_corner_warm_start import clear
    from experiments.hc_join_angle_candidate import expanded_angles
    from experiments.hc_corner_context_repair import repair
    from experiments.hc_corner_piercing_candidate import points
    from experiments.hc_canonical_seam_seeds import CanonicalSeamSeeds
    case=json.loads((folder/'case.json').read_text());recipe=json.loads((folder.parent/'recipe.json').read_text())
    if recipe['authorization']!=GRANT: raise ValueError('AB_TEST_AUTHORIZATION_REQUIRED')
    ctx=expanded_angles(campaign/'expanded-table') if case['kind'] in ('panel','routing-retry') else nullcontext()
    report=dict(label=LABEL,case=case,status='running',variants={},replays=[])
    try:
        with ctx,hb.scratch_session(LatticeType.HONEYCOMB):
            token=_skip_geometry.set(True)
            try:
                clear();clear_donors()
                d,report['routing']=make_input(case,campaign)
                report['audit']=audit(d)
                scaffolds=[s for s in d.scaffolds() if not s.is_reference]
                report['routing_complete']=(len(scaffolds)==1 and
                    {dm.helix_id for s in scaffolds for dm in s.domains}=={h.id for h in d.helices}
                    and not any(isinstance(v,dict) and v.get('command_completed') is False for v in report['routing'].values()))
                recorded=history(d)
                with gzip.open(folder/'native-process.json.gz','wt') as stream: json.dump(recorded,stream)
                first=None
                for repetition in range(2):
                    clear();clear_donors()
                    if repetition: d=replay(recorded,report['audit']['authoring_fingerprint'])
                    original=d.model_dump_json()
                    clear();baseline=_display_atomistic_model(d)
                    provider=CanonicalSeamSeeds(campaign/'canonical-source',maximum=3)
                    canonical,canonical_report=repair(d,baseline,provider=provider)
                    random,random_report=repair(d,baseline,attempts=24)
                    models=dict(baseline=baseline,canonical=canonical,multistart=random)
                    xyz={key:points(model) for key,model in models.items()}
                    assert d.model_dump_json()==original
                    if repetition==0:
                        first=xyz
                        with gzip.open(folder/'atoms.json.gz','wt') as stream:
                            json.dump([asdict(a) for a in baseline.atoms],stream,default=str)
                        np.savez_compressed(folder/'coordinates.npz',**xyz,bonds=np.asarray(baseline.bonds,dtype=int))
                        report['variants']={key:measure(d,model) for key,model in models.items()}
                        report['native_clash_measurement_complete']=all(
                            value['toggle'].get('status')!='unavailable'
                            for value in report['variants'].values())
                        report['canonical']=canonical_report;report['multistart']=random_report
                        if case['kind']=='legacy' and case['file']=='T-shape_HC2.nadoc':
                            measure(d,baseline)  # restore the native posed projection for the reference-only audit
                            report['straight_reference_audit']=reference_audit(d)
                    else:
                        deltas={key:float(np.max(np.abs(first[key]-value))) for key,value in xyz.items()}
                        report['independent_regeneration']=dict(max_deltas_nm=deltas,verified=max(deltas.values())<=1e-9)
                        assert max(deltas.values())<=1e-9,deltas
                    dump(folder/'report.json',report)
                report['status']='verified'
            finally: _skip_geometry.reset(token)
    except Exception as exc:
        report.update(status='failed',error=str(exc),exception_type=type(exc).__name__);traceback.print_exc()
    finally: dump(folder/'report.json',report)


def plan(campaign):
    original=json.loads((campaign/'recipe.json').read_text());cases=[]
    for name in ('T-shape_HC2.nadoc','T-shape_HC1.nadoc'):
        cases.append(dict(id=name.removesuffix('.nadoc'),kind='legacy',file=name,
            input_sha256=original['inputs'][name]['sha256']))
    rows=[]
    for f in sorted((campaign/'expanded').glob('*/result.json')):
        r=json.loads(f.read_text());rows.append(r)
        if r['status']=='routing-failed':
            path=f.parent/'process.json.gz'
            cases.append(dict(id='retry-'+r['case']['id'],kind='routing-retry',input_case=r['case']['id'],
                input_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    for angle in (30,35,60,90,120,150):
        for depth in (.5,1):
            choices=[r for r in rows if r['status']=='routed' and r['case']['angle']==angle and r['case']['depth']==depth]
            if not choices: continue
            chosen=sorted(choices,key=lambda r:(-r['stages']['staple']['toggle']['piercings'],r['case']['id']))[0]
            path=campaign/'expanded'/chosen['case']['id']/'process.json.gz'
            cases.append(dict(id=chosen['case']['id'],kind='panel',input_case=chosen['case']['id'],
                input_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                authoring_fingerprint=chosen['audit']['authoring_fingerprint']))
    # Once the full sweep is available, include its most pierced context at
    # each depth even when its angle is outside the initial representative set.
    selected={c['id'] for c in cases}
    for depth in (.5,1):
        choices=[r for r in rows if r['status']=='routed' and r['case']['depth']==depth]
        if not choices: continue
        chosen=sorted(choices,key=lambda r:(-r['stages']['staple']['toggle']['piercings'],r['case']['id']))[0]
        name=chosen['case']['id']
        if name in selected: continue
        path=campaign/'expanded'/name/'process.json.gz'
        cases.append(dict(id=name,kind='panel',input_case=name,
            input_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            authoring_fingerprint=chosen['audit']['authoring_fingerprint'],
            selection_reason='Largest post-staple ring-hit count at this depth across the full panel'))
        selected.add(name)
    for angle in (30,90,150):
        for bp in (84,90): cases.append(dict(id=f'corner-a{angle}-bp{bp}',kind='corner',angle=angle,bp=bp))
    return cases


def run(campaign,folder,codex):
    from scripts.run_deformation_history_e2e import storage_parent
    recipe=json.loads((folder/'recipe.json').read_text())
    if recipe['authorization']!=GRANT: raise ValueError('AB_TEST_AUTHORIZATION_REQUIRED')
    cases=plan(campaign);dump(folder/'plan.json',cases)
    pending_count=0
    for case in cases:
        prior_path=folder/case['id']/'report.json'
        prior=json.loads(prior_path.read_text()) if prior_path.exists() else {}
        if prior.get('status')!='verified' or not prior.get('independent_regeneration',{}).get('verified'):
            pending_count+=1
    status=dict(state='running',pid=os.getpid(),total=len(cases),completed=0,started_at=time.time(),
        expected_seconds=180*max(1,pending_count),execution='serial; after main sweep releases shared validation lock')
    dump(folder/'status.json',status)
    env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'}
    with (folder/'watcher.log').open('w') as log:
        watcher=subprocess.Popen([sys.executable,str(ROOT/'scripts/watch_hc_join_panel.py'),str(folder),
            '--codex',codex,'--thread',recipe['origin_thread'],'--expected-seconds',str(status['expected_seconds'])],
            cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
    try:
        for index,case in enumerate(cases,1):
            dest=folder/case['id']
            if (dest/'report.json').exists() and (dest/'cleanup.json').exists():
                prior=json.loads((dest/'report.json').read_text())
                same=json.loads((dest/'case.json').read_text())==case
                if same and prior.get('status')=='verified' and prior.get('independent_regeneration',{}).get('verified'):
                    status.update(completed=index,last_status='verified-retained',current_case=case['id'])
                    dump(folder/'status.json',status)
                    print(case['id'],'verified-retained',flush=True)
                    continue
            if dest.exists():
                dest.rename(folder/(case['id']+'-interrupted-'+str(time.time_ns())))
            dest.mkdir();dump(dest/'case.json',case)
            status['current_case']=case['id'];dump(folder/'status.json',status)
            with tempfile.TemporaryDirectory(prefix='nadoc-hc-qualify-',dir=storage_parent()) as scratch:
                child_env={**env,'NADOC_WORKSPACE':scratch+'/workspace','NADOC_DISPLAY_CACHE_DIR':scratch+'/cache',
                    'NADOC_DISABLE_SESSION_CACHE':'1','NADOC_CORNER_WORKER':'1','NADOC_RUNPOD_AUTOCONNECT':'0','NADOC_SHARE_AUTOSTART':'0'}
                dump(dest/'inventory.json',dict(scratch=scratch,cleanup='Owned TemporaryDirectory finally'))
                with (dest/'worker.log').open('w') as log:
                    child=subprocess.run([sys.executable,str(Path(__file__).resolve()),str(campaign),str(folder),
                        '--worker',str(dest)],cwd=ROOT,env=child_env,stdout=log,stderr=subprocess.STDOUT)
                if not (dest/'report.json').exists(): dump(dest/'report.json',dict(status='worker-failed',returncode=child.returncode))
            dump(dest/'cleanup.json',dict(scratch_removed=not Path(scratch).exists()))
            result=json.loads((dest/'report.json').read_text())
            status.update(completed=index,last_status=result['status'],elapsed_seconds=time.time()-status['started_at'])
            dump(folder/'status.json',status)
            print(case['id'],result['status'],flush=True)
            # Infrastructure/provider failures need review before spending the
            # remainder of the panel; native routing rejections remain evidence.
            if result['status']!='verified': raise RuntimeError('Qualification case failed; inspect '+str(dest))
        status['state']='complete'
    except BaseException as exc:
        status.update(state='failed',error=str(exc));raise
    finally:
        dump(folder/'status.json',status)
        watcher.wait(timeout=60)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('campaign',type=Path);p.add_argument('folder',type=Path)
    p.add_argument('--worker',type=Path);p.add_argument('--codex')
    a=p.parse_args()
    if a.worker: worker(a.campaign.resolve(),a.worker.resolve())
    else: run(a.campaign.resolve(),a.folder.resolve(),a.codex)
