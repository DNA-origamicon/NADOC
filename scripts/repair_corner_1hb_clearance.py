"""Recorded clearance reconstruction and replayed bounded local repair campaign."""
import argparse
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
from importlib.metadata import distributions
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import tarfile
import time
import traceback

import numpy as np

from experiments.corner_1hb_clearance_inputs import Condition, create
from experiments.corner_1hb_solver import solve
from experiments.corner_per_helix_package import sha
from scripts.run_corner_1hb_campaign import write
from scripts.run_corner_1hb_neighbor_repairs import init_worker
from scripts.study_corner_phase_library import load_input, save_input
from scripts.benchmark_corner_warm_start import LABEL

# Ordered native authoring alternatives. Preserve intersection phases and angle.
STRATEGIES=[dict(extra_retreat=[0,0],extra_insert=0),dict(extra_retreat=[0,0],extra_insert=1),
            dict(extra_retreat=[1,0],extra_insert=0),dict(extra_retreat=[0,1],extra_insert=0),
            dict(extra_retreat=[1,1],extra_insert=0),dict(extra_retreat=[1,1],extra_insert=1),
            dict(extra_retreat=[0,0],extra_insert=2)]


def run_one(out_string,name,spec,strategies):
    out=Path(out_string);case=out/'cases'/name;case.mkdir(exist_ok=True);started=time.perf_counter();attempts=[]
    try:
        for n,strategy in enumerate(strategies):
            folder=case/f'attempt-{n}';folder.mkdir(exist_ok=True)
            seal=folder/'complete.json'
            if seal.exists():
                receipt=json.loads(seal.read_text())
                for file,digest in receipt['files'].items():assert sha(folder/file)==digest
                entry=receipt['entry'];attempts.append(entry)
                if entry['status']=='solved':break
                continue
            design,construction=create(Condition(**spec),**strategy)
            save_input(folder/'input.json.gz',design)
            write(folder/'recipe.json',dict(label=LABEL,condition=spec,strategy=strategy,construction=construction))
            report,arrays=solve(load_input(folder/'input.json.gz'))
            repeated,again=solve(load_input(folder/'input.json.gz'))
            clean=lambda r:{k:v for k,v in r.items() if k!='seconds'}
            assert json.dumps(clean(report),sort_keys=True)==json.dumps(clean(repeated),sort_keys=True)
            assert set(arrays)==set(again)
            for k in arrays:np.testing.assert_allclose(arrays[k],again[k],atol=1e-8,rtol=0)
            write(folder/'report.json',report);np.savez_compressed(folder/'coordinates.npz',**arrays)
            delta=max(float(np.max(np.abs(arrays[k]-again[k]))) for k in arrays)
            write(folder/'replay.json',dict(verified=True,max_delta_nm=delta))
            entry=dict(attempt=n,status=report['status'],strategy=strategy,retained_offsets_bp=construction['retained_offsets_bp'],
                       insert_counts=construction['insert_counts'],volume_nm3=report['volume_nm3'],replay_max_delta_nm=delta)
            write(seal,dict(entry=entry,files={p.name:sha(p) for p in folder.iterdir() if p.name!='complete.json'}))
            attempts.append(entry)
            if entry['status']=='solved':break
        result=dict(name=name,status='solved' if attempts[-1]['status']=='solved' else 'unresolved',attempts=attempts,seconds=time.perf_counter()-started)
        write(case/'complete.json',result);return result
    except Exception as error:
        result=dict(name=name,status='error',attempts=attempts,error=str(error),traceback=traceback.format_exc())
        write(case/'error.json',result);return result


def prepare(out,assessment):
    data=json.loads(assessment.read_text());rows=[r for r in data['rows'] if r['status']!='repaired']
    out.mkdir(exist_ok=False);(out/'cases').mkdir();(out/'originals').mkdir()
    source=assessment.parent/'inputs'
    for row in rows:shutil.copytree(source/row['name'],out/'originals'/row['name'])
    sources=sorted(set([*Path('backend').rglob('*.py'),*Path('experiments').glob('*.py'),*Path('scripts').glob('*.py')]))
    with tarfile.open(out/'implementation.tar.gz','w:gz') as archive:
        for p in sources:archive.add(p,arcname=str(p))
    (out/'dependencies.txt').write_text('\n'.join(sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())))
    recipe=dict(label=LABEL,grant='A/B testing authorized',authoring_authorization='Ok, resolve the remaining cases.',
                scope='610remaining canonical conditions; correct full fixed-atom clearance, native additional retreat/insert authoring if needed;32bp duplex retained on both arms. No production promotion.',
                specs={r['name']:r['condition'] for r in rows},strategies=STRATEGIES,
                code={str(p):sha(p) for p in sources},originals={str(p.relative_to(out)):sha(p) for p in (out/'originals').rglob('*') if p.is_file()},
                operations=['Reconstruct from native Extrude/Make Cluster/Move-Rotate commands with unchanged angle and whole-BP intersections.',
                            'Choose closest tip whose entire32bp retained arm clears the miter plane, excluding only terminal atoms that the fitter actually moves.',
                            'Record all strand resizes, reciprocal ligations and inserted T sequences through native authoring commands; independently replay every saved input.',
                            'Try listed extra retreat and extra insert alternatives in order, preserving32bp perarm and the local intersection condition. Stop at first valid solution.',
                            'Use unchanged compact solver and acceptance gates; independently repeat every successful or unsuccessful numerical attempt and compare all arrays and verdicts.',
                            'Retain source histories, original evidence and all attempted inputs. Keep outputs diagnostic and separate from original library.'])
    write(out/'recipe.json',recipe);return recipe


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=Path('.development-artifacts/corner-1hb-clearance-repairs-v1'))
    p.add_argument('--assessment',type=Path,default=Path('.development-artifacts/corner-1hb-neighbor-full-v1/assessment.json'))
    p.add_argument('--workers',type=int,choices=(1,2,4,8),default=8);p.add_argument('--limit',type=int)
    args=p.parse_args();assert os.environ.get('NADOC_VALIDATION_SCOPE')=='1'
    out=args.output;recipe=json.loads((out/'recipe.json').read_text()) if (out/'recipe.json').exists() else prepare(out,args.assessment)
    for path,digest in recipe['code'].items():assert sha(path)==digest,path
    rows=list(recipe['specs'].items());rows=rows[:args.limit] if args.limit else rows
    results={};pending=[]
    for name,spec in rows:
        seal=out/'cases'/name/'complete.json'
        if seal.exists():results[name]=json.loads(seal.read_text())
        else:pending.append((name,spec))
    start=time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers,mp_context=multiprocessing.get_context('spawn'),initializer=init_worker,max_tasks_per_child=24) as pool:
        iterator=iter(pending);futures={};exhausted=False
        while futures or not exhausted:
            while len(futures)<args.workers and not exhausted:
                assert shutil.disk_usage(out).free>4*1024**3,'Disk reserve reached'
                try:name,spec=next(iterator)
                except StopIteration:exhausted=True;break
                futures[pool.submit(run_one,str(out),name,spec,recipe['strategies'])]=name
            if not futures:continue
            done,_=wait(futures,return_when=FIRST_COMPLETED)
            for future in done:
                futures.pop(future);r=future.result();results[r['name']]=r
                write(out/'summary.json',list(results.values()))
                counts={s:sum(e['status']==s for e in results.values()) for s in sorted({e['status'] for e in results.values()})}
                progress=dict(completed=len(results),total=len(rows),counts=counts,seconds=time.perf_counter()-start)
                write(out/'progress.json',progress);print(json.dumps(progress),flush=True)
    print('FINISHED',flush=True)


if __name__=='__main__':main()
