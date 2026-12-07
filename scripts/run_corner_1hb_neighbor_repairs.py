"""Resumable, isolated parallel replay of the established +/-1 BP repair method."""
import argparse
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
from dataclasses import asdict
from importlib.metadata import distributions
import json
import multiprocessing
import multiprocessing.util
import os
from pathlib import Path
import shutil
import sqlite3
import tarfile
import tempfile
import time
import traceback

import numpy as np

from experiments.corner_1hb_inputs import Condition
from experiments.corner_per_helix_package import sha
from scripts.study_corner_1hb_neighbor_interpolation import trial_case
from scripts.run_corner_1hb_campaign import write
from scripts.benchmark_corner_warm_start import LABEL


def plans_for(spec):
    c=Condition(**spec); period=21 if c.family=='hc' else 32; groups={}
    for label,di,do in [('incoming',1,0),('outgoing',0,1),('diagonal-same',1,1),('diagonal-opposite',1,-1)]:
        donors=[]
        for sign in (-1,1):
            s=asdict(c);s.update(incoming=(c.incoming+sign*di)%period,outgoing=(c.outgoing+sign*do)%period)
            donors.append(Condition(**s).name)
        groups[label]=donors
    return {k:groups[k] for k in ('incoming','outgoing')} | {'four-way':groups['incoming']+groups['outgoing']} | {k:groups[k] for k in ('diagonal-same','diagonal-opposite')}


def prepare(root,out):
    with sqlite3.connect(f'file:{root/"queue.sqlite3"}?mode=ro',uri=True) as con:
        counts=dict(con.execute('SELECT status,COUNT(*) FROM cases GROUP BY status'))
        assert not counts.get('running') and not counts.get('queued'), counts
        rows=con.execute("SELECT name,spec FROM cases WHERE status='unresolved' ORDER BY rowid").fetchall()
    specs={name:json.loads(spec) for name,spec in rows};plans={name:plans_for(spec) for name,spec in specs.items()}
    names=set(plans)
    names.update(d for groups in plans.values() for donors in groups.values() for d in donors)
    required=sum(p.stat().st_size for name in names for p in (root/'cases'/name).iterdir() if p.is_file())
    assert shutil.disk_usage(root).free > required+6*1024**3, 'Insufficient storage reserve'
    out.mkdir(exist_ok=False);(out/'inputs').mkdir()
    for name in sorted(names):shutil.copytree(root/'cases'/name,out/'inputs'/name)
    sources=sorted(set([*Path('backend').rglob('*.py'),*Path('experiments').glob('*.py'),*Path('scripts').glob('*.py')]))
    with tarfile.open(out/'implementation.tar.gz','w:gz') as archive:
        for source in sources:archive.add(source,arcname=str(source))
    (out/'dependencies.txt').write_text('\n'.join(sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())))
    recipe=dict(label=LABEL,grant='A/B testing authorized',scope='All 650 unresolved cases of the completed HC/square whole-intersection campaign; same-angle same-polarity +/-1 BP axis/diagonal midpoint transfer and local refitting.',
                source_counts=counts,source_root=str(root),specs=specs,plans=plans,code={str(s):sha(s) for s in sources},
                inputs={str(p.relative_to(out)):sha(p) for p in (out/'inputs').rglob('*') if p.is_file()},
                operations=['Verify sealed source/donor hashes and independently replay native authoring histories.',
                            'Use unchanged trial_case from scripts.study_corner_1hb_neighbor_interpolation: semantic atom mapping, proper-rigid fixed-anchor alignment, equal-weight midpoint projected onto rigid native base poses.',
                            'Reject incompatible atom identities/counts or unsolved donors. Keep target fixed atoms, topology, sequence and connectivity exact.',
                            'Audit raw seed, then weight0 L-BFGS-B max400 iterations, auditing every50 and final; strict bond/angle, whole and isolated clash/piercing vetoes unchanged.',
                            'Reopen inputs and independently repeat all trials. Compare non-timing reports exactly and coordinates at1e-8nm. Seal each result only after replay.',
                            'Use only original sweep donors in this pass; no propagation from newly repaired cases.'],
                production_promotion=False)
    write(out/'recipe.json',recipe)
    return recipe


def init_worker():
    cache=tempfile.mkdtemp(prefix='nadoc-neighbor-batch-');os.environ['NADOC_DISPLAY_CACHE_DIR']=cache
    multiprocessing.util.Finalize(None,shutil.rmtree,args=(cache,),exitpriority=0)


def run_one(out_string,name,groups):
    out=Path(out_string);folder=out/name;folder.mkdir(exist_ok=True);started=time.perf_counter()
    try:
        report,arrays=trial_case(out/'inputs',name,groups)
        repeated,again=trial_case(out/'inputs',name,groups)
        clean=lambda r:{k:v for k,v in r.items() if k!='seconds'}
        assert json.dumps(clean(report),sort_keys=True)==json.dumps(clean(repeated),sort_keys=True)
        assert set(arrays)==set(again)
        for k in arrays:np.testing.assert_allclose(arrays[k],again[k],atol=1e-8,rtol=0)
        report['replay_max_delta_nm']=max(float(np.max(np.abs(arrays[k]-again[k]))) for k in arrays)
        write(folder/'report.json',report);np.savez_compressed(folder/'coordinates.npz',**arrays)
        passing=[t for t in report['trials'] if t['audit']['passed']]
        entry=dict(name=name,status='repaired' if passing else ('no-compatible-pair' if not report['trials'] else 'unresolved'),
                   passing=[t['tag'] for t in passing],selected=min(passing,key=lambda t:t['volume_nm3'])['tag'] if passing else None,
                   seeds=len(report['mappings']),skipped=report['skipped'],seconds=time.perf_counter()-started,
                   replay_max_delta_nm=report['replay_max_delta_nm'])
        write(folder/'complete.json',dict(entry=entry,files={p.name:sha(p) for p in [folder/'report.json',folder/'coordinates.npz']}))
        return entry
    except Exception as error:
        entry=dict(name=name,status='error',error=str(error),traceback=traceback.format_exc())
        write(folder/'error.json',entry);return entry


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-1hb-intersection-v2'))
    p.add_argument('--output',type=Path,default=Path('.development-artifacts/corner-1hb-neighbor-full-v1'))
    p.add_argument('--workers',type=int,choices=(1,2,4,8),default=8);args=p.parse_args()
    assert os.environ.get('NADOC_VALIDATION_SCOPE')=='1','Run via scripts/validation_guard.sh'
    out=args.output;recipe=json.loads((out/'recipe.json').read_text()) if (out/'recipe.json').exists() else prepare(args.root,out)
    for path,digest in recipe['code'].items():assert sha(path)==digest, f'Implementation changed: {path}'
    entries={}; pending={}
    for name,groups in recipe['plans'].items():
        seal=out/name/'complete.json'
        if seal.exists():
            receipt=json.loads(seal.read_text())
            for file,digest in receipt['files'].items():assert sha(out/name/file)==digest
            entries[name]=receipt['entry']
        else:pending[name]=groups
    started=time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers,mp_context=multiprocessing.get_context('spawn'),initializer=init_worker,max_tasks_per_child=24) as pool:
        iterator=iter(pending.items());futures={};exhausted=False
        while futures or not exhausted:
            while len(futures)<args.workers and not exhausted:
                try:name,groups=next(iterator)
                except StopIteration:exhausted=True;break
                futures[pool.submit(run_one,str(out),name,groups)]=name
            if not futures:continue
            done,_=wait(futures,return_when=FIRST_COMPLETED)
            for future in done:
                futures.pop(future)
                entry=future.result();entries[entry['name']]=entry
                write(out/'summary.json',list(entries.values()))
                counts={s:sum(e['status']==s for e in entries.values()) for s in sorted({e['status'] for e in entries.values()})}
                progress=dict(completed=len(entries),total=len(recipe['plans']),counts=counts,elapsed_seconds=time.perf_counter()-started)
                write(out/'progress.json',progress);print(json.dumps(progress),flush=True)
    print('FINISHED',flush=True)


if __name__=='__main__':main()
