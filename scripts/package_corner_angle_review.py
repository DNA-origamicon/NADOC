"""Prepare review-only replacement shards; never modify the normal library."""
import argparse
import gzip
import json
from pathlib import Path
import shutil

from experiments.corner_per_helix_package import sha
from scripts.report_corner_per_helix_angles import summarize

REQUIRED={'square-3x6','square-2x6','square-4x6','square-2x2','square-4x4'}


def qualifies(row):
    return bool(row.get('donor_replayed') and not row.get('preparation_failures') and
        REQUIRED <= {c['case'] for c in row['contexts'] if c['passed']} and
        not any(c['regression'] for c in row['contexts']))


def reindex_extensions(metadata, next_id):
    """Reserve globally unique class labels; leave every numeric binding intact."""
    for cls in metadata['classes']:
        if cls['anchor'].startswith('extension_anchor_'):
            cls['id']=next_id
            next_id+=1
    return next_id


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-per-helix-all-angles'))
    args=p.parse_args();root=args.root
    from backend.library.corner_preview_library import library_root
    base=library_root();pinned=json.loads((root/'manifest.json').read_text())
    assert sha(base/'manifest.json')==pinned['base_manifest_sha256']
    report=summarize(root);assert report['completed']==report['planned']
    out=root/'review-replacement-files';out.mkdir(exist_ok=False)
    manifest=json.loads((base/'manifest.json').read_text());included=[];excluded=[]
    next_id=1+max(c['id'] for shard in manifest['shards']
        for c in json.loads(gzip.decompress((base/(shard+'.json.gz')).read_bytes()))['classes'])
    for row in report['rows']:
        folder=root/f"a{row['angle']}"
        seal=json.loads((folder/'complete.json').read_text())
        for name,digest in seal['files'].items():assert sha(folder/name)==digest,name
        if not qualifies(row):excluded.append(row['angle']);continue
        shard=f"square-a{row['angle']}"
        extension=json.loads((folder/'extension/manifest.json').read_text())
        files=extension['shards'][shard]
        for name,digest in files.items():
            assert sha(folder/'extension'/name)==digest
            if name.endswith('.json.gz'):
                meta=json.loads(gzip.decompress((folder/'extension'/name).read_bytes()))
                next_id=reindex_extensions(meta,next_id)
                (out/name).write_bytes(gzip.compress(json.dumps(meta,separators=(',',':')).encode(),mtime=0))
            else:shutil.copy2(folder/'extension'/name,out/name)
        manifest['shards'][shard]={name:sha(out/name) for name in files}
        included.append(row['angle'])
    manifest['coverage_extension_review']=dict(qualified_angles=included,excluded_angles=excluded,
        scope=report['scope'],qualification_manifest_sha256=sha(root/'manifest.json'))
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    (out/'README.txt').write_text('ISOLATED REVIEW ONLY. Replacement files, not a complete standalone library. No normal-preview files were changed. Only angles passing donor replay, target, both six-wide transfers and both old-size controls are included. The wider3x8 control may still require fallback. Await user review before enabling.\n')
    receipt=dict(qualified_angles=included,excluded_angles=excluded,
        files={p.name:sha(p) for p in out.iterdir()},production_manifest_unchanged=sha(base/'manifest.json')==pinned['base_manifest_sha256'])
    (root/'review-package.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({k:v for k,v in receipt.items() if k!='files'},indent=2))

if __name__=='__main__':main()
