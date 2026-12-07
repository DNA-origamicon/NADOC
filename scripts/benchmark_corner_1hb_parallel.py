"""Same-input 2/4/8-worker replay throughput; validation and outputs unchanged."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import cProfile
import json
import multiprocessing
import os
from pathlib import Path
import pstats
import resource
from time import perf_counter

import numpy as np

from experiments.corner_per_helix_package import sha
from scripts.run_corner_1hb_campaign import PILOT, verify, worker_signals, write

ROOT=Path('.development-artifacts/corner-1hb-intersection-v2')
OUT=Path('.development-artifacts/corner-1hb-parallel-benchmark')


def repeat(path):
    from experiments.corner_1hb_solver import solve
    from scripts.study_corner_phase_library import load_input
    folder=Path(path);params=json.loads((ROOT/'manifest.json').read_text())['parameters']
    started=perf_counter();expected=json.loads((folder/'report.json').read_text())
    with np.load(folder/'coordinates.npz',allow_pickle=False) as saved:
        for _ in range(2):
            result,arrays=solve(load_input(folder/'input.json.gz'),**params)
            result=json.loads(json.dumps(result))
            assert {k:v for k,v in result.items() if k!='seconds'}=={k:v for k,v in expected.items() if k!='seconds'}
            for k,v in arrays.items():np.testing.assert_array_equal(v,saved[k])
    return dict(case=folder.name,seconds=perf_counter()-started,exact=True,
                pid=os.getpid(),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=OUT)
    OUT=parser.parse_args().output
    verify(ROOT);OUT.mkdir(exist_ok=False)
    selected=[ROOT/'cases'/c.name for c in PILOT]
    selected += [p.parent for p in sorted((ROOT/'cases').glob('*/complete.json')) if p.parent not in selected][:24]
    assert len(selected)==32
    write(OUT/'manifest.json',dict(script_sha256=sha(__file__),script_source=Path(__file__).read_text(),
        source_manifest_sha256=sha(ROOT/'manifest.json'),cases={p.name:sha(p/'complete.json') for p in selected},
        recipe='Same32 saved native inputs, two complete solver/audit regenerations per case; compare all arrays and verdicts against qualified source. Sequential pools of2/4/8 workers, one numeric thread each, isolated disposable worker caches.',
        timing='Wall clock includes worker startup, independent native history replays, solves, all intermediate/final piercing gates and exact-array comparisons; excludes creating new authoring inputs.'))
    runs=[]
    for workers in (2,4,8):
        started=perf_counter()
        with ProcessPoolExecutor(max_workers=workers,mp_context=multiprocessing.get_context('spawn'),
                                 initializer=worker_signals,initargs=(str(ROOT),)) as pool:
            rows=list(pool.map(repeat,map(str,selected)))
        elapsed=perf_counter()-started
        peaks={}
        for r in rows:peaks[r['pid']]=max(peaks.get(r['pid'],0),r['peak_rss_kib'])
        run=dict(workers=workers,cases=len(rows),seconds=elapsed,cases_per_second=len(rows)/elapsed,
                 summed_worker_peak_rss_gib=sum(peaks.values())/1024**2,rows=rows)
        runs.append(run);write(OUT/'report.json',dict(runs=runs))
        print(json.dumps({k:v for k,v in run.items() if k!='rows'}),flush=True)
    from experiments.corner_1hb_solver import solve
    from scripts.study_corner_phase_library import load_input
    profile=cProfile.Profile();d=load_input(selected[0]/'input.json.gz')
    solve(d,**json.loads((ROOT/'manifest.json').read_text())['parameters'])
    profile.runcall(solve,d,**json.loads((ROOT/'manifest.json').read_text())['parameters'])
    profile.dump_stats(OUT/'solver.prof')
    stats=pstats.Stats(profile)
    top=sorted(stats.stats.items(),key=lambda item:item[1][3],reverse=True)[:25]
    write(OUT/'profile.json',[dict(file=k[0],line=k[1],function=k[2],calls=v[1],self_seconds=v[2],cumulative_seconds=v[3]) for k,v in top])


if __name__=='__main__':main()
