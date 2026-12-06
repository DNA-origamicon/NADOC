"""Package angle-specific canonical constructions; never copy fitted atoms."""
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np


def package(source, destination, angles=(60, 75, 90, 105, 120), *, family='square'):
    if family not in ('square', 'hc'):
        raise ValueError('Choose square or hc canonical constructions.')
    original = (source / 'manifest.json').read_bytes()
    manifest = json.loads(original)
    shards = {}
    destination.mkdir(parents=True, exist_ok=True)
    for angle in angles:
        key = f'{family}-a{angle}'
        for name, digest in manifest['shards'][key].items():
            if hashlib.sha256((source / name).read_bytes()).hexdigest() != digest:
                raise ValueError('Canonical source shard changed.')
        meta = json.loads(gzip.decompress((source / f'{key}.json.gz').read_bytes()))
        records = []
        with np.load(source / f'{key}.npz', allow_pickle=False) as arrays:
            for group in meta['classes']:
                row = group['sources'][0]
                construction = row['construction']
                records.append(dict(id=group['variants'][0]['id'], condition=row['condition'],
                    offsets=construction['retained_offsets_bp'], insert_counts=construction['insert_counts'],
                    anchor_keys=meta['layouts'][group['layout']][0], anchor=arrays[group['anchor']].tolist(),
                    receipt_sha256=row['receipt_sha256']))
        raw = gzip.compress(json.dumps(records, separators=(',', ':'), sort_keys=True).encode(), mtime=0)
        name = f'{family}-a{angle}.json.gz'
        (destination / name).write_bytes(raw)
        shards[str(angle)] = dict(file=name, sha256=hashlib.sha256(raw).hexdigest(), count=len(records),
                                 source_shards=manifest['shards'][key])
    result = dict(version=2, purpose='Canonical Join construction offsets/counts and fixed anchors only; native fitting and whole-join validation required.',
                  source_manifest_sha256=hashlib.sha256(original).hexdigest(), shards=shards)
    if family == 'hc':
        result.update(version=1, family='hc')
    (destination / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--family', choices=('square', 'hc'), default='square')
    args = parser.parse_args()
    package(args.source, args.destination, family=args.family)
