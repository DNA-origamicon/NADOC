"""Export verified compact coordinates to portable, hash-pinned preview shards.

No structure authoring. Exact canonical coordinates and identities are retained.
"""
import argparse
from collections import defaultdict
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(root, out):
    receipt = json.loads((root / 'package-verification.json').read_text())
    if not receipt['verified']:
        raise ValueError('Verified package required')
    for name, digest in receipt['files'].items():
        if sha(root / name) != digest:
            raise ValueError(f'Package changed: {name}')
    with gzip.open(root / 'representatives.json.gz', 'rt') as f:
        meta = json.load(f)
    groups = defaultdict(list)
    for i, cls in enumerate(meta['classes']):
        # A representative can serve aliases from several configurations.
        shards = set()
        for v in cls['conformers']:
            for alias in v['aliases']:
                m = re.match(r'(hc|square)-a(\d+)-', alias)
                if not m:
                    raise ValueError(f'Unknown alias: {alias}')
                shards.add(f'{m[1]}-a{m[2]}')
        for name in shards:
            groups[name].append((i, cls))
    out.mkdir(parents=True, exist_ok=True)
    manifest = dict(version=1, purpose='Derived Corner preview; whole-model validation required',
                    source_hashes=receipt['files'], exporter_sha256=sha(Path(__file__)), shards={})
    with np.load(root / 'representatives.npz', allow_pickle=False) as arrays:
        for name, classes in sorted(groups.items()):
            layouts, layout_ids, rows, numeric = [], {}, [], {}
            for i, cls in classes:
                layout = json.dumps([cls['anchor_keys'], cls['fit_keys']], separators=(',', ':'))
                if layout not in layout_ids:
                    layout_ids[layout] = len(layouts); layouts.append(json.loads(layout))
                numeric[cls['anchor_array']] = arrays[cls['anchor_array']]
                variants = []
                for v in cls['conformers']:
                    numeric[v['array']] = arrays[v['array']]
                    variants.append(dict(id=v['id'], array=v['array']))
                rows.append(dict(id=i, layout=layout_ids[layout], anchor=cls['anchor_array'], variants=variants))
            metadata = out / (name + '.json.gz'); coords = out / (name + '.npz')
            metadata.write_bytes(gzip.compress(json.dumps(dict(layouts=layouts, classes=rows), separators=(',', ':')).encode(), mtime=0))
            np.savez_compressed(coords, **numeric)
            manifest['shards'][name] = {p.name: sha(p) for p in (metadata, coords)}
            print(name, len(rows), flush=True)
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True); p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    if os.environ.get('NADOC_VALIDATION_SCOPE') != '1':
        return subprocess.call(['scripts/validation_guard.sh', sys.executable, '-m', 'scripts.export_corner_preview_library', *sys.argv[1:]])
    export(args.root, args.out)

if __name__ == '__main__':
    raise SystemExit(main())
