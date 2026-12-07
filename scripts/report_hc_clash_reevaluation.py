"""Summarize new atomistic measurements without relabeling historical failures."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
import statistics
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.benchmark_hc_join_full_panel import dump


def report(folder):
    branches={};failure_rows=[]
    for branch in ('expanded','native'):
        counts=Counter();stages=defaultdict(list);timings=[]
        for path in sorted((folder/branch).glob('*/result.json')):
            row=json.loads(path.read_text());counts[row['status']]+=1
            if row.get('historical_only'):continue
            if row['status']!='reevaluated':failure_rows.append(dict(branch=branch,case=path.parent.name,error=row.get('error')))
            for name,data in row.get('stages',{}).items():stages[name].append((row['case'],data))
            if row.get('process_wall_seconds'):timings.append(row['process_wall_seconds'])
        summary={}
        for name,rows in stages.items():
            by_angle={}
            for angle in sorted({case['angle'] for case,data in rows}):
                subset=[data for case,data in rows if case['angle']==angle]
                by_angle[str(angle)]=dict(measured=len(subset),clash_cases=sum(d['clashes']>0 for d in subset),piercing_cases=sum(d['piercings']>0 for d in subset))
            summary[name]=dict(measured=len(rows),clash_cases=sum(d['clashes']>0 for c,d in rows),
                atom_clash_pairs=sum(d['clashes'] for c,d in rows),piercing_cases=sum(d['piercings']>0 for c,d in rows),
                ring_hits=sum(d['piercings'] for c,d in rows),clean_cases=sum(not d['clashes'] and not d['piercings'] for c,d in rows),
                truncated_clash_reports=sum(d['clashes_truncated'] for c,d in rows),
                truncated_piercing_reports=sum(d['piercings_truncated'] for c,d in rows),
                corner_clash_pairs_reported=sum(d['corner_clashes'] for c,d in rows),
                corner_ring_hits_reported=sum(d['corner_piercings'] for c,d in rows),by_angle=by_angle)
        branches[branch]=dict(counts=dict(counts),stages=summary,
            parallel_process_seconds=dict(median=statistics.median(timings),maximum=max(timings)) if timings else None)
    out=dict(method='atomistic-proximity-v1',threshold_nm=.037,branches=branches,failures=failure_rows,
        interpretation='Current native replay and display coordinates, including newer solved-geometry preservation; original rejection records retained without search rerun. Concurrent wall times are not solo UI latency.')
    dump(folder/'reevaluation-summary.json',out)
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path)
    print(json.dumps(report(p.parse_args().folder.resolve()),indent=2))
