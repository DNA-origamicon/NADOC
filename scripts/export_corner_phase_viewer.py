"""Extract verified representatives into read-only, per-angle Help-viewer packets.

No solver, design authoring, or production geometry changes. The packet retains
original donor frames and ordered atom identities; between-frame animation is a
viewing aid and is never certified molecular geometry.
"""
import argparse
import gzip
import hashlib
import json
import os
import pickle
import subprocess
import sys
from pathlib import Path

import numpy as np

from backend.core.atomistic import BASE_TEMPLATES, _SUGAR_BONDS
from experiments.corner_endpoint_templates import EndpointCloud, compare_endpoints
from experiments.corner_lookup import tuples


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seam(entry, cls, variant, anchors, fitted, class_index):
    transform = compare_endpoints(EndpointCloud(tuples(cls['anchor_keys']), anchors), entry['anchor'])
    if transform is None or transform['max_nm'] > 1e-6:
        raise ValueError('Representative does not match its recorded endpoints')
    keys = [(0, k[0], k[1], 0, k[2], k[3]) for k in cls['anchor_keys']]
    keys += [tuple(k) for k in cls['fit_keys']]
    xyz = np.concatenate([entry['anchor'].xyz, fitted @ transform['rotation'] + transform['translation']])
    groups = {}
    for index, key in enumerate(keys):
        groups.setdefault(key[:-1], {})[key[-1]] = index
    bonds = []
    bases = []
    labels = entry['source']['phase_keys']['helix_labels']
    tips = entry['source']['phase_keys']['tip_bps']
    for key, names in groups.items():
        kind, side, direction, ordinal, residue = key
        for a, b in (*_SUGAR_BONDS, *BASE_TEMPLATES[residue][1]):
            if a in names and b in names:
                bonds.append([names[a], names[b]])
        bases.append(dict(key=list(key), atoms=list(names.values()),
                          label=f"Helix {labels[side]} · {direction.lower()} · " +
                          (f"insert {ordinal}" if kind else f"bp {tips[side]}")))
    return dict(labels=labels, alias=entry['id'], class_index=class_index,
                alternatives=len(cls['conformers']), representative=variant['id'],
                keys=[list(k) for k in keys], xyz=xyz.tolist(), bonds=bonds, bases=bases,
                topology=[list(k) for k in keys], source=entry['source'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    args = p.parse_args()
    if os.environ.get('NADOC_VALIDATION_SCOPE') != '1':
        return subprocess.call(['scripts/validation_guard.sh', sys.executable, '-m',
                                'scripts.export_corner_phase_viewer', *sys.argv[1:]])
    root = args.root.resolve()
    verified = json.loads((root / 'package-verification.json').read_text())
    if not verified['verified']:
        raise ValueError('A verified representative package is required')
    for name, digest in verified['files'].items():
        if sha(root / name) != digest:
            raise ValueError(f'Package changed: {name}')
    manifest = json.loads((root / 'manifest.json').read_text())
    lib = Path(manifest['library'])
    partitions = json.loads((lib / 'manifest.json').read_text())['partition_sha256']
    with gzip.open(root / 'representatives.json.gz', 'rt') as f:
        meta = json.load(f)
    aliases = {alias: (i, c, v) for i, c in enumerate(meta['classes'])
               for v in c['conformers'] for alias in v['aliases']}
    out = root / 'viewer'
    out.mkdir(exist_ok=True)
    catalog = dict(version=1, label='A/B diagnostic — not an authored design or approved production geometry',
                   summary={k: verified[k] for k in ('cases', 'before_conformers', 'after_conformers',
                            'representatives_per_class', 'saved_bytes')}, datasets=[],
                   package_sha256=verified['files'], exporter_sha256=sha(Path(__file__)),
                   recipe='Exact rigid placement of verified representatives at original alias endpoints. '
                   'Original donor world frame retained across bp cases. Only seam terminal/insert atoms '
                   'and intra-residue bonds shown. Correspondence is by seam role, not persistent nucleotide identity. '
                   'No interpolation is validated. Larger-context substitutions were checked upstream.')
    with np.load(root / 'representatives.npz') as numeric:
        for part in sorted((lib / 'partitions').glob('*.pkl.gz')):
            if sha(part) != partitions[part.name]:
                raise ValueError(f'Partition changed: {part.name}')
            with gzip.open(part, 'rb') as f:
                entries = pickle.load(f)  # local, pinned campaign input only
            chosen = {}
            for e in entries:
                s = e['source']; review = s['review']
                size = 'small' if '-small-' in review else 'large'
                key = (size, s['direction'], s['position'])
                rank = 2 if '-mixed-' in review else 1 if not review.endswith('-native') else 0
                old = chosen.get(key)
                if old is None or rank > old[0]:
                    chosen[key] = (rank, review)
            datasets = {}
            for e in entries:
                s = e['source']; review = s['review']
                size = 'small' if '-small-' in review else 'large'
                if chosen[(size, s['direction'], s['position'])][1] != review:
                    continue
                i, c, v = aliases[e['id']]
                key = (s['family'], size, s['angle'], s['direction'])
                frames = datasets.setdefault(key, {})
                frame = frames.setdefault(s['position'], dict(bp=s['position'], phase=s['phase'],
                                          period=s['period'], seams=[]))
                frame['seams'].append(seam(e, c, v, numeric[c['anchor_array']], numeric[v['array']], i))
            for (family, size, angle, direction), frames in datasets.items():
                name = f'{family}-{size}-a{angle}-d{direction}'
                packet = dict(id=name, family=family, size=size, angle=angle, direction=direction,
                              frames=[frames[bp] for bp in sorted(frames)])
                for frame in packet['frames']:
                    frame['seams'].sort(key=lambda s: s['labels'])
                data = json.dumps(packet, separators=(',', ':'), allow_nan=False).encode()
                path = out / (name + '.json.gz')
                path.write_bytes(gzip.compress(data, mtime=0))
                assert gzip.decompress(path.read_bytes()) == data
                catalog['datasets'].append(dict(id=name, family=family, size=size, angle=angle,
                                               direction=direction, frames=len(frames), sha256=sha(path)))
            print(part.name, 'exported', flush=True)
    (out / 'catalog.json').write_text(json.dumps(catalog, indent=2) + '\n')
    print('Done:', len(catalog['datasets']), 'datasets', out)


if __name__ == '__main__':
    raise SystemExit(main())
