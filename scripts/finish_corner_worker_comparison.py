"""Finish14/16worker runs after removing premature14GiB soft throttling."""
import json
from pathlib import Path
from scripts import benchmark_corner_stress_workers as bench
from scripts.stress_corner_cross_sections import write


def main():
    original=bench.ROOT;bench.ROOT=Path('.development-artifacts/corner-stress-worker-comparison-v2');bench.ROOT.mkdir(exist_ok=False)
    names=bench.selection();write(bench.ROOT/'plan.json',dict(cases=names,workers=[14,16],hard_gib=16,soft_gib=16,early_stop_gib=15,
        prior_evidence=str(original),reason='14GiB soft pressure killed first14worker attempt; retain16GiB hard cap and unthrottled monitor below that cap.'))
    results=json.loads((original/'results.json').read_text());reference=results[0]['scientific']
    for workers in (14,16):
        result=bench.benchmark(workers,names)
        if result['stable']:
            result['scientific_matches_reference']=result['scientific']==reference
            if not result['scientific_matches_reference']:result['stable']=False
        result['evidence_root']=str(bench.ROOT/f'workers-{workers}')
        results.append(result);write(bench.ROOT/'results.json',results)
        print('RESULT',json.dumps({k:v for k,v in result.items() if k not in ('scientific','memory_events_before','memory_events_after')}),flush=True)
    valid=[r for r in results if r['stable']];winner=min(valid,key=lambda r:r['elapsed_seconds'])
    output=dict(workers=winner['workers'],evidence_root=winner.get('evidence_root',str(original/f"workers-{winner['workers']}")),
                reason='Lowest identical32case batch time among stable configurations with matching scientific outcomes',
                results=[{k:v for k,v in r.items() if k not in ('scientific','memory_events_before','memory_events_after')} for r in results])
    write(bench.ROOT/'winner.json',output);write(original/'winner.json',output)
    print('WINNER',winner['workers'],flush=True)


if __name__=='__main__':main()
