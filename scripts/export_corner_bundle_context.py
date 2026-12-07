"""Add read-only duplex context to the verified phase viewer.

Square 2x3 is a visibility window of the existing verified 4x4 donor: no new
structure, topology, fitting or standalone 2x3 validation is performed.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import orjson


def digest(data):
    return hashlib.sha256(data).hexdigest()


def select_pairs(seams, helices, square_window=False):
    labels = {h.get('label') if h.get('label') is not None else i: h for i, h in enumerate(helices)}
    if not square_window:
        return seams
    cells = [labels[s['labels'][0]]['grid_pos'] for s in seams]
    rows = sorted({p[0] for p in cells})[:2]
    cols = sorted({p[1] for p in cells})[:3]
    chosen = [s for s in seams if labels[s['labels'][0]]['grid_pos'][0] in rows
              and labels[s['labels'][0]]['grid_pos'][1] in cols]
    if len(chosen) != 6 or len({tuple(labels[s['labels'][0]]['grid_pos']) for s in chosen}) != 6:
        raise ValueError('Source does not contain a complete 2x3 window')
    return chosen


def extract_context(seams, helices, atoms):
    labels = {h.get('label') if h.get('label') is not None else i: h for i, h in enumerate(helices)}
    tips = {label: tip for s in seams for label, tip in zip(s['labels'], s['source']['phase_keys']['tip_bps'])}
    wanted = {labels[label]['id']: label for label in tips}
    tracks = {}
    by_key = {}
    for a in atoms:
        if a['helix_id'] not in wanted or a['name'] != "C1'" or a.get('crossover_id') or a.get('copy_k') or a.get('extension_id'):
            continue
        label = wanted[a['helix_id']]
        key = (label, a['direction'])
        point = [a['x'], a['y'], a['z']]
        tracks.setdefault(key, []).append(dict(bp=a['bp_index'], xyz=point))
        by_key[(label, a['direction'], a['bp_index'])] = point
    # A fixed endpoint must agree with the already verified packet. Never draw
    # an unposed source as if it were the corner's physical arm.
    for s in seams:
        for key, xyz in zip(s['keys'], s['xyz']):
            if key[0] == 0 and key[-1] == "C1'":
                label = s['labels'][key[1]]
                original = by_key[(label, key[2], tips[label])]
                if max(abs(a-b) for a, b in zip(original, xyz)) > 1e-6:
                    raise ValueError('Duplex context does not meet its verified corner endpoint')
    result = []
    for (label, direction), bases in sorted(tracks.items()):
        result.append(dict(label=label, direction=direction, tip_bp=tips[label], bases=sorted(bases, key=lambda b: b['bp'])))
    if len(result) != 4 * len(seams):
        raise ValueError('Incomplete duplex context')
    return result


def export_one(task):
    root, item = task
    root = Path(root); path = root / (item['id'] + '.json.gz')
    raw = path.read_bytes()
    if digest(raw) != item['sha256']:
        raise ValueError('Input viewer packet changed')
    packet = orjson.loads(gzip.decompress(raw))
    square = packet['family'] == 'square'
    inputs = {}
    for frame in packet['frames']:
        s = frame['seams'][0]['source']
        folder = Path(s['cohort']) / 'cases' / s['name']
        size = 'large' if square else 'small'
        docs = []
        for suffix in ('input', 'atoms'):
            source = folder / f'{size}-{suffix}.json.gz'
            data = source.read_bytes(); inputs[str(source)] = digest(data)
            docs.append(orjson.loads(gzip.decompress(data)))
        design, atoms = docs[0]['design'], docs[1]['atoms']
        frame['seams'] = select_pairs(frame['seams'], design['helices'], square)
        frame['context'] = extract_context(frame['seams'], design['helices'], atoms)
        frame['context_source'] = dict(input=str(folder / f'{size}-input.json.gz'), atoms=str(folder / f'{size}-atoms.json.gz'))
    packet['size'] = '2x3' if square else '6hb'
    packet['id'] = f"{packet['family']}-{packet['size']}-a{packet['angle']}-d{packet['direction']}"
    packet['context_note'] = ('2×3 visibility window of the verified square 4×4 donor; not a separately solved 2×3 model.' if square
                              else 'Verified honeycomb 6HB donor with its recorded duplex arms.')
    output = root / (packet['id'] + '.json.gz')
    packed = gzip.compress(orjson.dumps(packet), mtime=0)
    output.write_bytes(packed)
    assert orjson.loads(gzip.decompress(output.read_bytes())) == packet
    return dict(id=packet['id'], family=packet['family'], size=packet['size'], angle=packet['angle'], direction=packet['direction'],
                frames=len(packet['frames']), sha256=digest(packed), bundle_context=True), inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--viewer', required=True, type=Path)
    args = parser.parse_args()
    if os.environ.get('NADOC_VALIDATION_SCOPE') != '1':
        return subprocess.call(['scripts/validation_guard.sh', sys.executable, '-m', 'scripts.export_corner_bundle_context', *sys.argv[1:]])
    root = args.viewer.resolve()
    catalog = json.loads((root / 'catalog.json').read_text())
    tasks = [(str(root), d) for d in catalog['datasets'] if (d['family'], d['size']) in [('hc', 'small'), ('square', 'large')]]
    receipt = dict(label=catalog['label'], recipe=__doc__, script_sha256=digest(Path(__file__).read_bytes()),
                   inputs={d['id']: d['sha256'] for _, d in tasks}, source_hashes={}, outputs=[])
    (root / 'bundle-context-recipe.json').write_text(json.dumps(receipt, indent=2)+'\n')
    shutil.copy2(__file__, root / 'export_corner_bundle_context.py')
    with ProcessPoolExecutor(max_workers=2) as pool:
        for result, sources in pool.map(export_one, tasks):
            receipt['outputs'].append(result); receipt['source_hashes'].update(sources)
            print(result['id'], 'verified endpoint contact and exported', flush=True)
    catalog['datasets'] = [d for d in catalog['datasets'] if d['size'] not in ('6hb', '2x3')] + receipt['outputs']
    catalog['bundle_context_recipe'] = 'bundle-context-recipe.json'
    (root / 'bundle-context-recipe.json').write_text(json.dumps(receipt, indent=2)+'\n')
    (root / 'catalog.json').write_text(json.dumps(catalog, indent=2)+'\n')


if __name__ == '__main__':
    raise SystemExit(main())
