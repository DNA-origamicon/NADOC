"""Apply the new clash predicate to immutable qualification atom coordinates."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import fields
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))


def one(args):
    source,dest=args;dest.mkdir(parents=True,exist_ok=True);start=time.perf_counter()
    import numpy as np
    from backend.core.atomistic import Atom,AtomisticModel
    from backend.core.atomistic_clash_display import atomistic_clash_report
    from scripts.benchmark_hc_join_full_panel import dump
    old=json.loads((source/'report.json').read_text())
    atoms=json.loads(gzip.decompress((source/'atoms.json.gz').read_bytes()))
    allowed={f.name for f in fields(Atom)}
    model=AtomisticModel(atoms=[Atom(**{k:v for k,v in row.items() if k in allowed}) for row in atoms],bonds=[])
    del atoms
    result=dict(case=source.name,source_status=old.get('status'),variants={},
        input_sha256={name:hashlib.sha256((source/name).read_bytes()).hexdigest() for name in ['atoms.json.gz','coordinates.npz','report.json']},
        interpretation='Exact archived atoms and bonds; only clash detector changed. Existing ring-piercing findings retained unchanged, not re-simulated.')
    with np.load(source/'coordinates.npz') as data:
        model.bonds=data['bonds'].tolist()
        for name in ('baseline','canonical','multistart'):
            xyz=data[name]
            for atom,point in zip(model.atoms,xyz,strict=True):atom.x,atom.y,atom.z=map(float,point)
            report=atomistic_clash_report(model)
            previous=old['variants'][name]
            result['variants'][name]=dict(clashes=report['count'],truncated=report['truncated'],
                old_clashes=previous['toggle'].get('count'),old_clash_status=previous['toggle'].get('status','available'),
                unchanged_piercings=previous['piercing']['count'])
            dump(dest/(name+'-toggle.json'),report)
    result['seconds']=time.perf_counter()-start;dump(dest/'result.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('output',type=Path);p.add_argument('--workers',type=int,default=8);a=p.parse_args()
    assert os.environ.get('NADOC_VALIDATION_SCOPE')=='1'
    jobs=[(d,a.output/d.name) for d in sorted(a.source.iterdir()) if (d/'atoms.json.gz').exists() and (d/'coordinates.npz').exists() and 'interrupted' not in d.name]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:results=list(pool.map(one,jobs))
    from scripts.benchmark_hc_join_full_panel import dump
    summary={v:dict(cases=len(results),clash_cases=sum(r['variants'][v]['clashes']>0 for r in results),clash_pairs=sum(r['variants'][v]['clashes'] for r in results),ring_hits=sum(r['variants'][v]['unchanged_piercings'] for r in results)) for v in ('baseline','canonical','multistart')}
    dump(a.output/'summary.json',dict(summary=summary,cases=results));print(json.dumps(summary,indent=2))
