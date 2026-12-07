"""Export independently replayed 1HB references; never install into runtime."""
import argparse
import gzip
import json
from pathlib import Path
import sqlite3
import tempfile

import numpy as np

from experiments.corner_per_helix_package import sha
from scripts.run_corner_1hb_campaign import status, write


def _export_to(root,out):
    state=status(root)
    if state['counts'].get('queued',0) or state['counts'].get('running',0):
        raise ValueError('Finish the enumerated sweep before export')
    out.mkdir(exist_ok=False)
    manifest=dict(name='1HB canonical library',version=1,purpose='A/B diagnostic — not an authored design or approved production geometry',
                  coverage=state,source_manifest_sha256=sha(root/'manifest.json'),shards={})
    with sqlite3.connect(root/'queue.sqlite3') as con:
        rows=con.execute("SELECT rowid,name,spec FROM cases WHERE status='solved'").fetchall()
    grouped={}
    for identity,name,spec in rows:
        condition=json.loads(spec);shard=f"{condition['family']}-a{condition['angle']}"
        grouped.setdefault(shard,[]).append((identity,name,condition))
    for shard,rows in grouped.items():
        layouts=[];layout_index={};classes=[];arrays={}
        for identity,name,condition in rows:
            folder=root/'cases'/name;receipt=json.loads((folder/'complete.json').read_text())
            assert receipt['status']=='solved' and receipt['independently_replayed']
            for file,digest in receipt['files'].items():assert sha(folder/file)==digest
            report=json.loads((folder/'report.json').read_text())
            from experiments.corner_1hb_solver import passed
            assert passed(report['final_audit'])
            assert not report['final_audit']['whole']['piercings']
            recipe=json.loads((folder/'recipe.json').read_text())
            layout=[report['anchor_keys'],report['fit_keys']];key=json.dumps(layout)
            if key not in layout_index:layout_index[key]=len(layouts);layouts.append(layout)
            a,f=f'a{identity}',f'f{identity}'
            with np.load(folder/'coordinates.npz',allow_pickle=False) as z:
                arrays[a]=z['canonical_anchor'];arrays[f]=z['canonical_fit']
            classes.append(dict(id=identity,layout=layout_index[key],anchor=a,
                variants=[dict(id=name,array=f)],sources=[dict(condition=condition,construction=recipe['construction'],
                receipt_sha256=sha(folder/'complete.json'))]))
        meta=out/(shard+'.json.gz');numeric=out/(shard+'.npz')
        meta.write_bytes(gzip.compress(json.dumps(dict(layouts=layouts,classes=classes),separators=(',',':')).encode(),mtime=0))
        np.savez_compressed(numeric,**arrays)
        manifest['shards'][shard]={p.name:sha(p) for p in (meta,numeric)}
    write(out/'manifest.json',manifest)
    return manifest


def export(root):
    with tempfile.TemporaryDirectory(prefix='library-building-',dir=root) as staging:
        pending=Path(staging)/'library'
        result=_export_to(root,pending)
        pending.rename(root/'library')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);a=p.parse_args()
    print(json.dumps(export(a.root)['coverage'],indent=2))


if __name__=='__main__':main()
