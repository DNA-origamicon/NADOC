"""Merge sealed diagnostic repairs into new complete shards, never runtime."""
import gzip
import json
import os
from pathlib import Path
import sqlite3
import tempfile

import numpy as np

from experiments.corner_1hb_solver import ReferenceIndex,passed
from experiments.corner_lookup import fit_atoms
from experiments.corner_per_helix_package import canonical_coordinates,sha
from scripts.study_corner_1hb_neighbor_interpolation import load
from scripts.run_corner_1hb_campaign import write

BASE=Path('.development-artifacts/corner-1hb-intersection-v2')
NEIGHBORS=Path('.development-artifacts/corner-1hb-neighbor-full-v1')
CLEARANCE=Path('.development-artifacts/corner-1hb-clearance-repairs-v1')
OUT=Path('.development-artifacts/corner-1hb-complete-library-v1')


def verified(folder,seal='complete.json'):
    receipt=json.loads((folder/seal).read_text())
    for name,digest in receipt['files'].items():assert sha(folder/name)==digest
    return receipt


def collect():
    repairs={}
    for entry in json.loads((NEIGHBORS/'summary.json').read_text()):
        if entry['status']!='repaired':continue
        name=entry['name'];folder=NEIGHBORS/name;verified(folder)
        report=json.loads((folder/'report.json').read_text());assert report['replay_max_delta_nm']<=1e-8
        selected=next(t for t in report['trials'] if t['tag']==entry['selected']);assert passed(selected['audit'])
        design,model,_,_,_=load(NEIGHBORS/'inputs'/name)
        index=ReferenceIndex(design,model);pair=next(iter(index.pairs));anchor=index.candidates(pair,max_retreat=0)[0]
        fit_keys,fit_ids=fit_atoms(index,pair,anchor,model);ids=report['local_atom_serials']
        with np.load(folder/'coordinates.npz') as z:xyz=z[entry['selected']]
        fit=xyz[[ids.index(s) for s in fit_ids]];ca,cf=canonical_coordinates(anchor,fit)
        construction=json.loads((NEIGHBORS/'inputs'/name/'recipe.json').read_text())['construction']
        repairs[name]=dict(layout=[list(anchor.keys),list(fit_keys)],anchor=ca,fit=cf,construction=construction,
                           source=str(folder),receipt_sha256=sha(folder/'complete.json'),method='neighbor interpolation and local refit')
    results=json.loads((CLEARANCE/'summary.json').read_text());assert len(results)==610 and all(e['status']=='solved' for e in results)
    for entry in results:
        name=entry['name'];chosen=entry['attempts'][-1];folder=CLEARANCE/'cases'/name/f"attempt-{chosen['attempt']}"
        verified(folder);r=json.loads((folder/'report.json').read_text());assert r['status']=='solved' and passed(r['final_audit'])
        replay=json.loads((folder/'replay.json').read_text());assert replay['verified'] and replay['max_delta_nm']<=1e-8
        with np.load(folder/'coordinates.npz') as z:ca,cf=z['canonical_anchor'],z['canonical_fit']
        construction=json.loads((folder/'recipe.json').read_text())['construction']
        repairs[name]=dict(layout=[r['anchor_keys'],r['fit_keys']],anchor=ca,fit=cf,construction=construction,
                           source=str(folder),receipt_sha256=sha(folder/'complete.json'),method='recorded full fixed-atom clearance repair')
    assert len(repairs)==650
    return repairs


def main():
    assert not OUT.exists(), 'Use a fresh output directory'
    repairs=collect();base=json.loads((BASE/'library'/'manifest.json').read_text())
    with sqlite3.connect(f'file:{BASE/"queue.sqlite3"}?mode=ro',uri=True) as con:
        cases={name:(identity,json.loads(spec)) for identity,name,spec in con.execute('SELECT rowid,name,spec FROM cases')}
    assert len(cases)==73250
    manifest=dict(name='1HB canonical library',version=2,purpose=base['purpose'],
                  coverage=dict(total=73250,solved=73250,unresolved=0,original_solved=72600,neighbor_repairs=40,clearance_repairs=610),
                  limits='Whole-base intersection phases; HC21 and SQ32; angles30..150 by5degrees; both native polarities; canonical azimuth0. Variable retained tip offsets and inserted-base counts. Not arbitrary-azimuth, fractional interpolation or whole-bundle qualification. No runtime installation.',
                  source_manifests={str(BASE/'library'/'manifest.json'):sha(BASE/'library'/'manifest.json'),str(NEIGHBORS/'recipe.json'):sha(NEIGHBORS/'recipe.json'),str(CLEARANCE/'recipe.json'):sha(CLEARANCE/'recipe.json')},
                  exporter_sha256=sha(__file__),shards={})
    seen=set()
    with tempfile.TemporaryDirectory(prefix='canonical-library-merge-',dir=OUT.parent) as staging:
        pending=Path(staging)/'library';pending.mkdir()
        for shard,files in base['shards'].items():
            for file,digest in files.items():assert sha(BASE/'library'/file)==digest
            with gzip.open(BASE/'library'/(shard+'.json.gz'),'rt') as f:meta=json.load(f)
            with np.load(BASE/'library'/(shard+'.npz')) as z:arrays=dict(z)
            layouts=meta['layouts'];layout_index={json.dumps(l):i for i,l in enumerate(layouts)}
            for name,repair in repairs.items():
                identity,condition=cases[name]
                if shard!=f"{condition['family']}-a{condition['angle']}":continue
                key=json.dumps(repair['layout'])
                if key not in layout_index:layout_index[key]=len(layouts);layouts.append(repair['layout'])
                a,f=f'a{identity}',f'f{identity}';assert a not in arrays and f not in arrays
                arrays[a]=repair['anchor'];arrays[f]=repair['fit']
                meta['classes'].append(dict(id=identity,layout=layout_index[key],anchor=a,variants=[dict(id=name,array=f)],
                    sources=[dict(condition=condition,construction=repair['construction'],receipt_sha256=repair['receipt_sha256'],repair_source=repair['source'],method=repair['method'])]))
            for cls in meta['classes']:
                for variant in cls['variants']:
                    assert variant['id'] not in seen;seen.add(variant['id'])
            target=pending/(shard+'.json.gz');numeric=pending/(shard+'.npz')
            target.write_bytes(gzip.compress(json.dumps(meta,separators=(',',':')).encode(),mtime=0));np.savez_compressed(numeric,**arrays)
            manifest['shards'][shard]={p.name:sha(p) for p in (target,numeric)}
        assert seen==set(cases)
        write(pending/'manifest.json',manifest);pending.rename(OUT)
    print(json.dumps(manifest['coverage']),flush=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='nadoc-library-export-') as cache:
        os.environ['NADOC_DISPLAY_CACHE_DIR']=cache;main()
