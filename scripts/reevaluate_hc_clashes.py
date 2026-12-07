"""Read-only remeasurement of recorded HC panel stages with current display atoms.

Run as the worker of run_hc_join_panel_adaptive, under its resource guard. No
candidate placement, repair, new authoring operation, or authored file is produced.
"""
import argparse
from contextlib import nullcontext
import gzip
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.benchmark_hc_join_full_panel import dump


def worker(folder):
    started=time.perf_counter()
    campaign=folder.parents[1]
    recipe=json.loads((campaign/'recipe.json').read_text())
    source=Path(recipe['source_campaign'])/folder.parent.name/folder.name
    original=json.loads((source/'result.json').read_text())
    result=dict(case=original['case'],branch=folder.parent.name,status='running',
        source_status=original['status'],stages={},errors=[],timings={},
        interpretation='Current code replays the recorded Join then routers; historical coordinates were not archived. Differences include solved-geometry preservation, not only the clash predicate.')
    waits=[]
    try:
        for name,sha in recipe['code_sha256'].items():
            if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=sha:
                raise RuntimeError('Source changed after campaign was pinned: '+name)
        raw=(source/'process.json.gz').read_bytes()
        result['source_process_sha256']=hashlib.sha256(raw).hexdigest()
        if result['source_process_sha256']!=recipe['input_sha256'][str(source.relative_to(Path(recipe['source_campaign'])))]:
            raise RuntimeError('Recorded process changed')
        records=json.loads(gzip.decompress(raw))
        from backend.core import memory_budget
        from scripts.hc_join_panel_waiting_worker import enter_when_available
        enter=memory_budget.Reservation.__enter__
        memory_budget.Reservation.__enter__=lambda reservation:enter_when_available(reservation,enter,waits)
        from backend.api import headless_build as hb,state
        from backend.api.part_proof_commands import execute
        from backend.core.models import Design,LatticeType
        from backend.core.part_history_proof import root_design,command_rows,digest,AUTHORING_FIELDS
        from backend.core.scaffold_corner_preservation import prefix_before
        from backend.api.routes_display_geometry import get_clashes
        from backend.core.corner_seam_placement import corner_insert_links
        from experiments.hc_join_angle_candidate import expanded_angles
        context=expanded_angles(recipe['expanded_table']) if folder.parent.name=='expanded' else nullcontext()
        with context,hb.scratch_session(LatticeType.HONEYCOMB):
            d=None;previous=[]
            for stage in ('joined','scaffold','staple'):
                if stage not in records:continue
                saved=Design.model_validate(records[stage]);rows=list(command_rows(saved,100000))
                if d is None:d=root_design(saved.recipe_root,input_sources=saved.input_sources)
                if rows[:len(previous)]!=previous:raise ValueError('Stage histories are not consecutive prefixes')
                dump(folder/'checkpoint.json',dict(stage=stage,operation='replay',elapsed_seconds=time.perf_counter()-started))
                tick=time.perf_counter()
                for i,(fid,kind,params) in enumerate(rows[len(previous):],start=len(previous)):
                    prefix=prefix_before(saved,fid)
                    d=d.copy_with(feature_log=prefix.feature_log,feature_log_cursor=-1,feature_log_sub_cursor=None)
                    d=execute(kind,d,params)
                    following=prefix_before(saved,rows[i+1][0]) if i+1<len(rows) else saved
                    d=d.copy_with(feature_log=following.feature_log,feature_log_cursor=-1,feature_log_sub_cursor=None)
                previous=rows
                result['timings'][stage+'-replay']=time.perf_counter()-tick
                state.load_design(d)
                dump(folder/'checkpoint.json',dict(stage=stage,operation='display-clash-and-piercing',elapsed_seconds=time.perf_counter()-started))
                tick=time.perf_counter();report=get_clashes(include_piercings=True)
                elapsed=time.perf_counter()-tick
                links=corner_insert_links(d)
                seam_ids={f.id for f in links}
                ends={(getattr(f,e+'_helix_id'),getattr(f,e+'_bp')) for f in links for e in ('three_prime','five_prime')}
                def near(a):
                    return a.get('crossover_id') in seam_ids or any(a.get('helix_id')==h and a.get('bp_index') is not None and abs(a['bp_index']-bp)<=2 for h,bp in ends)
                from scripts.inspect_hc_join_routing import topology
                actual_topology=json.loads(json.dumps(topology(d)))
                expected_topology=original.get('stages',{}).get(stage,{}).get('topology')
                if expected_topology is not None and actual_topology!=expected_topology:
                    raise ValueError('Recorded stage topology changed during replay: '+stage+' expected='+json.dumps(expected_topology)+' actual='+json.dumps(actual_topology))
                old=original.get('stages',{}).get(stage,{}).get('toggle',{})
                result['stages'][stage]=dict(clashes=report['count'],clashes_truncated=report['truncated'],
                    corner_clashes=sum(any(near(c[s]) for s in ('a','b')) for c in report['clashes']),
                    piercings=report['piercing']['count'],piercings_truncated=report['piercing']['truncated'],
                    corner_piercings=sum(any(near(a) for a in h['bond']+h['ring']) for h in report['piercing']['hits']),
                    old=old,seconds=elapsed,commands=len(rows),topology_verified=expected_topology==actual_topology,
                    authoring_fingerprint=digest(d.model_dump(mode='json',include=AUTHORING_FIELDS)))
                dump(folder/(stage+'-toggle.json'),report)
                dump(folder/'result.json',result)
        if 'staple' in result['stages'] and original.get('audit',{}).get('authoring_fingerprint'):
            result['authoring_matches_original']=result['stages']['staple']['authoring_fingerprint']==original['audit']['authoring_fingerprint']
            if not result['authoring_matches_original']:raise ValueError('Final authoring fingerprint differs from archived sweep')
        result['status']='reevaluated'
    except Exception as exc:
        result.update(status='reevaluation-failed',error=str(exc),traceback=traceback.format_exc())
    finally:
        result.update(wall_seconds=time.perf_counter()-started,
            peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
            allocation_wait_seconds=sum(w['waited_seconds'] for w in waits))
        dump(folder/'result.json',result)
        dump(folder/'allocation-waits.json',waits)
        dump(folder/'checkpoint.json',dict(stage=result['status'],elapsed_seconds=result['wall_seconds']))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--worker',type=Path,required=True)
    worker(p.parse_args().worker.resolve())
