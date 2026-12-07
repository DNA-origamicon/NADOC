"""Recorded Join -> seamed Autoscaffold -> Full Autostaple, all 21 HC phases.

Run under validation_guard.sh. No authored documents are published. Expanded
angles are isolated A/B diagnostics, requiring a prepared authorization record.
Each result retains actual native command history and independent replay proof.
"""
from __future__ import annotations
import argparse
from contextlib import nullcontext
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
GRANT = 'A/B testing authorized for this expanded HC Join/Corner panel'
LABEL = 'A/B diagnostic — not an authored design or approved production geometry.'
CELLS = [(0,1),(1,1),(1,2),(1,3),(0,3),(0,2),(1,4),(1,5),(0,5),(0,4),(1,6),(1,7),(0,7),(0,6)]


def dump(path, value):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, indent=2, default=str)+'\n')
    tmp.replace(path)


def panel():
    return [dict(id=f'a{angle:03}-bp{bp:03}-d{depth:g}', angle=angle, bp=bp,
                 phase=bp % 21, depth=depth, face='hc-6', roll=0,
                 host_length=224, stem_length=189)
            for angle in range(30,151,5) for bp in range(105,126) for depth in (.5,1)]


def history(design):
    return design.model_dump(mode='json', include={'recipe_root','feature_log',
        'feature_log_cursor','feature_log_sub_cursor','input_sources'})


def source(case):
    from backend.api import headless_build as hb
    from backend.core.models import LatticeType
    d=hb.create_bundle(CELLS, case['host_length'], lattice=LatticeType.HONEYCOMB,
                       name='__diagnostic__HC_Join_full_panel')
    host=d.cluster_transforms[0].id
    hb.rename_cluster(host, 'Crossbar')
    d=hb.extrude_segment([(r,c+12) for r,c in CELLS], case['stem_length'], 0)
    stem=next(c.id for c in d.cluster_transforms if c.id != host)
    hb.rename_cluster(stem, 'Stem')
    return host,stem


def audit(design):
    from backend.core.models import Design
    from backend.core.part_history_contract import assess_part_history
    from backend.api.part_proof_commands import execute, dependencies
    reopened=Design.model_validate_json(design.model_dump_json())
    report=assess_part_history(reopened, execute=execute, dependencies=dependencies)
    if report['status'] != 'verified':
        raise RuntimeError('AGENT_PROCESS_REQUIRED: '+json.dumps(report))
    return report


def geometry(design, folder, name):
    from backend.api.routes_display_geometry import get_clashes
    from backend.core.corner_seam_placement import corner_insert_links
    report=get_clashes(include_piercings=True)
    links=corner_insert_links(design)
    seam_ids={f.id for f in links}
    ends={(getattr(f,e+'_helix_id'),getattr(f,e+'_bp')) for f in links
          for e in ('three_prime','five_prime')}
    near=lambda a: any(a['helix_id']==h and abs(a['bp_index']-bp)<=2 for h,bp in ends)
    corner_clashes=sum(any(near(c[side]) for side in ('a','b')) for c in report['clashes'])
    corner_piercings=sum(any(a.get('crossover_id') in seam_ids or near(a)
        for a in hit['bond']+hit['ring']) for hit in report['piercing']['hits'])
    labels={h.id:h.label if h.label is not None else i for i,h in enumerate(design.helices)}
    report['visible_helix_labels']=labels
    dump(folder/(name+'-toggle.json'), report)
    return dict(clashes=report['count'], piercings=report['piercing']['count'],
        piercings_truncated=report['piercing']['truncated'], corner_clashes=corner_clashes,
        corner_piercings=corner_piercings, attribution='Corner insert or within 2 bp of a recorded seam endpoint; exact sites retained')


def worker(folder):
    from backend.api import headless_build as hb, state
    from backend.api.headless_join import EndToSide
    from backend.api.doc_context import _skip_geometry
    from backend.core.models import LatticeType
    from scripts.inspect_hc_join_routing import topology, observe_routing
    case=json.loads((folder/'case.json').read_text())
    settings=json.loads((folder.parent.parent/'recipe.json').read_text())
    branch=folder.parent.name
    ctx=nullcontext()
    if branch=='expanded':
        if settings['authorization'] != GRANT:
            raise RuntimeError('AB_TEST_AUTHORIZATION_REQUIRED')
        from experiments.hc_join_angle_candidate import expanded_angles
        ctx=expanded_angles(settings['expanded_table'])
    result=dict(case=case, branch=branch, status='running', timings={}, stages={}, errors=[])
    process={}; stage='startup'; wall=time.perf_counter()
    def checkpoint(name):
        nonlocal stage
        stage=name
        dump(folder/'checkpoint.json', dict(stage=stage, elapsed_seconds=time.perf_counter()-wall))
    def measured(name, call):
        checkpoint(name); start=time.perf_counter()
        try: return call()
        finally: result['timings'][name]=time.perf_counter()-start
    def save(name):
        d=state.get_or_404()
        process[name]=history(d)
        row=dict(topology=topology(d))
        result['stages'][name]=row
        row['toggle']=measured(name+'-toggle', lambda: geometry(d,folder,name))
    try:
        with ctx, hb.scratch_session(LatticeType.HONEYCOMB):
            token=_skip_geometry.set(True)
            try:
                host,stem=measured('source',lambda:source(case))
                process['source']=history(state.get_or_404())
                join=(EndToSide().select_side_cluster(host).select_side(case['face'])
                    .select_end_cluster(stem).select_end('end')
                    .set_attachment_bp(case['bp']).set_corner_depth(case['depth'])
                    .set_rotation_deg(case['roll']).set_intersection_angle(case['angle']))
                catalog=measured('arrangements',join.arrangements)
                dump(folder/'arrangements.json',catalog)
                if not catalog.get('arrangements'):
                    result.update(status='arrangement-rejected', errors=catalog.get('errors') or [catalog.get('reason')])
                    return
                join.select_arrangement(catalog['arrangements'][0]['id'])
                result['selected_arrangement']=join.values['arrangement_id']
                report=measured('join-solve',join.preview)
                dump(folder/'preview.json',{k:v for k,v in report.items() if k!='native_preview'})
                if not report['valid']:
                    result.update(status='join-rejected', errors=report.get('errors'), failure=report.get('failure'))
                    return
                measured('join-apply',join.apply)
                save('joined')
                for name,call in [('scaffold',hb.auto_scaffold),('staple',hb.full_autostaple)]:
                    before=state.get_or_404().model_dump_json()
                    events=[]
                    try:
                        measured(name,call)
                        save(name)
                        result['stages'][name]['command_completed']=True
                        if name=='staple':
                            # Trace a separate recorded-command replay, never the
                            # benchmarked command or expensive scaffold fitting.
                            from backend.core.models import Design
                            from backend.core.part_history_proof import command_rows,AUTHORING_FIELDS,authoring_value
                            from backend.api.part_proof_commands import execute
                            after=state.get_or_404()
                            _,kind,params=list(command_rows(after,100000))[-1]
                            assert kind=='full-autostaple'
                            def observed_replay():
                                with observe_routing(events):
                                    return execute(kind,Design.model_validate_json(before),params)
                            observed=measured('staple-rejection-observation',observed_replay)
                            mismatches=[k for k in AUTHORING_FIELDS if authoring_value(observed,k)!=authoring_value(after,k)]
                            result['stages'][name]['observation_replay_mismatches']=mismatches
                            if mismatches: raise RuntimeError('Routing observation replay disagrees: '+str(mismatches))
                    except Exception as exc:
                        result['stages'][name]=dict(command_completed=False,error=str(exc),
                            original_retained=state.get_or_404().model_dump_json()==before)
                    if events:
                        with gzip.open(folder/(name+'-routing-rejections.json.gz'),'wt') as out:
                            json.dump(events,out)
                        result['stages'][name]['routing_rejection_counts']=dict(Counter(e['reason'] for e in events))
                final=state.get_or_404()
                process['final']=history(final)
                result['audit']=measured('independent-replay',lambda:audit(final))
                scaffold=[s for s in final.scaffolds() if not s.is_reference]
                coverage={d.helix_id for s in scaffold for d in s.domains}
                result['scaffold_complete']=len(scaffold)==1 and coverage=={h.id for h in final.helices}
                result['status']='routed' if result['scaffold_complete'] and all(
                    result['stages'][s].get('command_completed') for s in ('scaffold','staple')) else 'routing-failed'
                result['staple_completeness']='Native Full Autostaple attempted; site rejections retained; completion does not prove all valid crossovers inserted'
            finally:
                _skip_geometry.reset(token)
    except Exception as exc:
        result.update(status='exception',failed_stage=stage,error=str(exc),exception_type=type(exc).__name__)
        traceback.print_exc()
    finally:
        result['wall_seconds']=time.perf_counter()-wall
        result['peak_rss_mib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
        with gzip.open(folder/'process.json.gz','wt') as out: json.dump(process,out)
        dump(folder/'result.json',result)
        checkpoint('complete')


def run(folder, cases, branches):
    from scripts.run_deformation_history_e2e import storage_parent
    recipe=json.loads((folder/'recipe.json').read_text())
    total=len(cases)*len(branches); completed=0; start=time.time(); counts=Counter()
    status=dict(state='running',pid=os.getpid(),started_at=start,total=total,completed=0,
                recipe_sha256=hashlib.sha256((folder/'recipe.json').read_bytes()).hexdigest())
    dump(folder/'status.json',status)
    try:
        for branch in branches:
            for case in cases:
                dest=folder/branch/case['id'];dest.mkdir(parents=True,exist_ok=True)
                dump(dest/'case.json',case)
                status.update(branch=branch,current_case=case['id'])
                dump(folder/'status.json',status)
                if not (dest/'result.json').exists():
                    if branch=='native' and str(case['angle']) in recipe['native_angle_rejections']:
                        dump(dest/'result.json',dict(case=case,branch=branch,status='unsupported-angle',
                            error=recipe['native_angle_rejections'][str(case['angle'])],
                            join_applied=False,routing_attempted=False,geometry_evaluated=False,
                            reason='Native request/angle-key validation rejects before Join; not geometric impossibility'))
                    else:
                        with tempfile.TemporaryDirectory(prefix='nadoc-full-hc-',dir=storage_parent()) as scratch:
                            env={**os.environ,'NADOC_WORKSPACE':scratch+'/workspace',
                                'NADOC_DISPLAY_CACHE_DIR':scratch+'/cache','NADOC_DISABLE_SESSION_CACHE':'1',
                                'NADOC_RUNPOD_AUTOCONNECT':'0','NADOC_SHARE_AUTOSTART':'0','NADOC_CORNER_WORKER':'1',
                                'OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OMP_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1',
                                'PYTHONDONTWRITEBYTECODE':'1'}
                            dump(dest/'inventory.json',dict(scratch=scratch,cleanup='Owned TemporaryDirectory; no part publication'))
                            with (dest/'worker.log').open('w') as log:
                                p=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--worker',str(dest)],
                                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
                                status['worker_pid']=p.pid;dump(folder/'status.json',status)
                                rc=p.wait()  # completion event, no periodic polling or slow-worker kill
                            if not (dest/'result.json').exists():
                                dump(dest/'result.json',dict(case=case,branch=branch,status='worker-failed',returncode=rc))
                        dump(dest/'cleanup.json',dict(scratch_removed=not Path(scratch).exists()))
                result=json.loads((dest/'result.json').read_text())
                completed+=1;counts[result['status']]+=1
                status.update(completed=completed,counts=dict(counts),elapsed_seconds=time.time()-start)
                dump(folder/'status.json',status)
                print(json.dumps(dict(completed=completed,total=total,branch=branch,case=case['id'],status=result['status'],
                    wall_seconds=result.get('wall_seconds'))),flush=True)
        status['state']='complete'
    except BaseException as exc:
        status.update(state='failed',error=str(exc));raise
    finally:
        status['elapsed_seconds']=time.time()-start
        dump(folder/'status.json',status)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--worker',type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--only',nargs='*')
    p.add_argument('--branches',nargs='+',default=['native','expanded'],choices=['native','expanded'])
    args=p.parse_args()
    if args.worker: return worker(args.worker.resolve())
    cases=panel()
    if args.only:
        cases=[c for c in cases if c['id'] in args.only]
        if len(cases)!=len(set(args.only)): p.error('Unknown or duplicate case')
    run(args.output.resolve(),cases,args.branches)


if __name__=='__main__': main()
