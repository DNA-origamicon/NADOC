"""Package solved construction offsets and fixed anchors, never fitted atom poses."""
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np


def package(source, destination):
    manifest_raw = (source / 'manifest.json').read_bytes()
    manifest = json.loads(manifest_raw)
    names = ('square-a90.json.gz', 'square-a90.npz')
    blobs = {name: (source / name).read_bytes() for name in names}
    for name, raw in blobs.items():
        if hashlib.sha256(raw).hexdigest() != manifest['shards']['square-a90'][name]:
            raise ValueError('Canonical source shard digest mismatch')
    meta = json.loads(gzip.decompress(blobs[names[0]]))
    records = []
    with np.load(source / names[1], allow_pickle=False) as arrays:
        for cls in meta['classes']:
            source_row = cls['sources'][0]
            construction = source_row['construction']
            records.append(dict(id=cls['variants'][0]['id'],
                condition=source_row['condition'],
                offsets=construction['retained_offsets_bp'],
                insert_counts=construction['insert_counts'],
                anchor_keys=meta['layouts'][cls['layout']][0],
                anchor=arrays[cls['anchor']].tolist(),
                receipt_sha256=source_row['receipt_sha256']))
    encoded = gzip.compress(json.dumps(records, separators=(',', ':'), sort_keys=True).encode(), mtime=0)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / 'entries.json.gz').write_bytes(encoded)
    (destination / 'manifest.json').write_text(json.dumps(dict(version=1,
        purpose='Join construction offsets and fixed endpoint anchors; no fitted atom coordinates. Native assembled validation required.',
        source_manifest_sha256=hashlib.sha256(manifest_raw).hexdigest(),
        source_shards=manifest['shards']['square-a90'], count=len(records),
        entries_sha256=hashlib.sha256(encoded).hexdigest()), indent=2)+'\n')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    package(args.source, args.destination)
