"""Capture one finite HC campaign checkpoint; never poll or rebuild geometry."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import statistics
import time


def capture(folder, name, output):
    snapshots=[]
    for path in sorted((folder/'expanded').glob('*/result.json')):
        if not (path.parent/'cleanup.json').exists():
            continue
        raw=path.read_bytes()
        snapshots.append((path,hashlib.sha256(raw).hexdigest(),json.loads(raw)))
    rows=[r for _,_,r in snapshots];groups=defaultdict(list)
    for r in rows: groups[r['case']['angle']].append(r)
    routed=[r for r in rows if r['status']=='routed']
    summary=dict(at=time.time(),branch='expanded',decisions=len(rows),
        statuses=dict(Counter(r['status'] for r in rows)),angles=[],stages={},timings={},
        failures=[],source_results={str(p.relative_to(folder)):h for p,h,_ in snapshots},
        timing_note='Aggregate historical timings mix execution conditions; use timings_by_context for comparisons',
        timings_by_context={})
    for angle,rr in groups.items():
        good=[r for r in rr if r['status']=='routed']
        gs=[r['stages']['staple']['toggle'] for r in good]
        summary['angles'].append(dict(angle=angle,decided=len(rr),routed=len(good),
            statuses=dict(Counter(r['status'] for r in rr)),
            with_final_ring_hits=sum(g['piercings']>0 for g in gs),
            ring_hits=sum(g['piercings'] for g in gs),
            max_ring_hits=max((g['piercings'] for g in gs),default=0),
            raw_toggle_clean=sum(g['clashes']==g['piercings']==0 for g in gs)))
    for stage in ('joined','scaffold','staple'):
        gs=[r['stages'][stage]['toggle'] for r in routed]
        summary['stages'][stage]=dict(cases=len(gs),with_ring_hits=sum(g['piercings']>0 for g in gs),
            ring_hits=sum(g['piercings'] for g in gs),corner_ring_hits=sum(g['corner_piercings'] for g in gs),
            raw_clashes=sum(g['clashes'] for g in gs),truncated=sum(g['piercings_truncated'] for g in gs))
    for stage in ('join-solve','join-apply','scaffold','staple','independent-replay'):
        vals=[r['timings'][stage] for r in routed if 'benchmark_concurrency' in r]
        summary['timings'][stage]=dict(n=len(vals),median_seconds=statistics.median(vals),
            min_seconds=min(vals),max_seconds=max(vals)) if vals else {}
    contexts=defaultdict(list)
    for r in routed:
        context=r.get('resource_revision') or r.get('benchmark_concurrency','solo pilot')
        contexts[context].append(r)
    for context,rr in contexts.items():
        metrics={}
        for stage in ('join-solve','join-apply','scaffold','staple','independent-replay',
                      'process_wall_seconds','allocation_wait_seconds'):
            vals=[r[stage] if stage in r else r.get('timings',{}).get(stage) for r in rr]
            vals=[v for v in vals if v is not None]
            if vals:
                metrics[stage]=dict(n=len(vals),median_seconds=statistics.median(vals),
                    min_seconds=min(vals),max_seconds=max(vals))
        summary['timings_by_context'][context]=dict(cases=len(rr),metrics=metrics)
    for r in rows:
        if r['status']=='routed': continue
        summary['failures'].append(dict(case=r['case'],status=r['status'],errors=r.get('errors'),
            failed_stages={k:v for k,v in r.get('stages',{}).items() if v.get('command_completed') is False}))
    summary['audit_verified']=sum(r.get('audit',{}).get('status')=='verified' for r in rows)
    target=folder/f'checkpoint-{name}.json'
    if target.exists(): raise ValueError('Retain the original checkpoint; choose a new name')
    target.write_text(json.dumps(summary,indent=2)+'\n')
    output.mkdir(parents=True,exist_ok=True)
    (output/f'hc-join-full-panel-checkpoint-{name}.json').write_bytes(target.read_bytes())
    fields=['case','angle_deg','depth','attachment_bp','phase','status','join_solve_s','join_apply_s',
        'autoscaffold_s','autostaple_s','post_join_clashes','post_join_ring_hits','post_scaffold_clashes',
        'post_scaffold_ring_hits','post_staple_clashes','post_staple_ring_hits','independent_replay','error','timing_context',
        'resource_revision','allocation_wait_s']
    with (output/f'hc-join-full-panel-checkpoint-{name}.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for r in rows:
            c=r['case'];t=r.get('timings',{})
            errors=list(r.get('errors') or [])+[v['error'] for v in r.get('stages',{}).values() if 'error' in v]
            row=dict(case=c['id'],angle_deg=c['angle'],depth=c['depth'],attachment_bp=c['bp'],phase=c['phase'],
                status=r['status'],join_solve_s=t.get('join-solve'),join_apply_s=t.get('join-apply'),
                autoscaffold_s=t.get('scaffold'),autostaple_s=t.get('staple'),
                independent_replay=r.get('audit',{}).get('status'),error='; '.join(errors),
                timing_context=r.get('benchmark_concurrency','solo pilot'),
                resource_revision=r.get('resource_revision'),allocation_wait_s=r.get('allocation_wait_seconds'))
            for stage,label in [('joined','join'),('scaffold','scaffold'),('staple','staple')]:
                g=r.get('stages',{}).get(stage,{}).get('toggle',{})
                row[f'post_{label}_clashes']=g.get('clashes');row[f'post_{label}_ring_hits']=g.get('piercings')
            writer.writerow(row)
    print(json.dumps({k:v for k,v in summary.items() if k not in ('source_results','failures')},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path)
    p.add_argument('--name',required=True);p.add_argument('--output',type=Path,default=Path('docs/performance/raw'))
    a=p.parse_args();capture(a.folder,a.name,a.output)
