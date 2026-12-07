"""Canonical, context-independent numeric Corner templates and portable shards.

Coordinates are derived display candidates. Exact identity/endpoint matching and
whole-context validation remain mandatory; phase metadata is not acceptance.
"""
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

from experiments.corner_endpoint_templates import NativeEndpointIndex, compare_endpoints
from experiments.corner_lookup import fit_atoms


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical_coordinates(anchor, fitted):
    """Remove only a proper rigid transform using a fixed sugar triad."""
    group = anchor.keys[0][:3]
    ids = [anchor.keys.index((*group, name)) for name in ("C1'", "C3'", "C4'")]
    origin, b, c = anchor.xyz[ids]
    x = b - origin; x /= np.linalg.norm(x)
    z = np.cross(x, c - origin); z /= np.linalg.norm(z)
    frame = np.column_stack((x, np.cross(z, x), z))
    return (anchor.xyz-origin) @ frame, (fitted-origin) @ frame


def extract(design, model, name, intersections=None):
    """Extract both strand directions together; keep original context provenance."""
    index = NativeEndpointIndex(design, model)
    xyz = np.array([[a.x,a.y,a.z] for a in model.atoms])
    period = 21 if design.lattice_type.value == 'HONEYCOMB' else 32
    result = []
    for i, pair in enumerate(index.pairs):
        anchor = index.candidates(pair, max_retreat=0)[0]
        keys, ids = fit_atoms(index, pair, anchor, model)
        tips = [next(getattr(link, role+'_bp') for link in index.pairs[pair]
                     for role in ('three_prime','five_prime')
                     if getattr(link,role+'_helix_id') == hid) for hid in pair]
        source = dict(context=name, helix_labels=[index.labels[h] for h in pair],
                      tip_bps=tips, tip_phases=[bp % period for bp in tips],
                      insert_counts=[len(link.extra_bases or '') for link in index.pairs[pair]])
        if intersections is not None:
            cut = intersections[index.labels[pair[0]]]
            source['intersection_phases'] = [cut[k] % period for k in ('incoming_bp','outgoing_bp')]
        result.append(dict(id=f'{name}-helix-{index.labels[pair[0]]}',anchor=anchor,
                           fit_keys=keys,xyz=xyz[ids],source=source))
    return result


def consolidate(entries, tolerance=1e-6):
    """Merge only exact endpoint AND fitted-coordinate duplicates; preserve aliases."""
    unique = []
    for entry in entries:
        for old in unique:
            if old['fit_keys'] != entry['fit_keys']:
                continue
            match = compare_endpoints(entry['anchor'], old['anchor'])
            if match is None or match['max_nm'] > tolerance:
                continue
            delta = entry['xyz'] @ match['rotation'] + match['translation'] - old['xyz']
            if np.max(np.linalg.norm(delta,axis=1)) <= tolerance:
                old['aliases'].append(entry['source'])
                break
        else:
            unique.append({**entry, 'aliases':[entry['source']]})
    return unique


def export_overlay(base, out, shard, entries, *, prefer_new=False):
    """Make an isolated shard, retaining every old class and conformation."""
    base, out = Path(base), Path(out)
    manifest = json.loads((base/'manifest.json').read_text())
    spec = manifest['shards'][shard]
    for name, digest in spec.items():
        if sha(base/name) != digest:
            raise ValueError(f'Changed source shard: {name}')
    meta = json.loads(gzip.decompress((base/(shard+'.json.gz')).read_bytes()))
    with np.load(base/(shard+'.npz'), allow_pickle=False) as z:
        arrays = {k:z[k].copy() for k in z.files}
    layouts = {json.dumps(v): i for i,v in enumerate(meta['layouts'])}
    new = []; next_id = 1+max(c['id'] for c in meta['classes'])
    for i, entry in enumerate(entries):
        layout = json.dumps([entry['anchor'].keys, entry['fit_keys']])
        if layout not in layouts:
            layouts[layout] = len(meta['layouts']); meta['layouts'].append(json.loads(layout))
        a, f = f'extension_anchor_{i}', f'extension_fit_{i}'
        arrays[a], arrays[f] = canonical_coordinates(entry['anchor'],entry['xyz'])
        new.append(dict(id=next_id+i,layout=layouts[layout],anchor=a,
                        variants=[dict(id=entry['id'],array=f)],sources=entry['aliases']))
    meta['classes'] = new + meta['classes'] if prefer_new else meta['classes'] + new
    out.mkdir(parents=True, exist_ok=True)
    (out/(shard+'.json.gz')).write_bytes(gzip.compress(json.dumps(meta,separators=(',',':')).encode(),mtime=0))
    np.savez_compressed(out/(shard+'.npz'), **arrays)
    result = dict(version=1,purpose='A/B diagnostic — not an authored design or approved production geometry',
                  base_manifest_sha256=sha(base/'manifest.json'),
                  shards={shard:{n:sha(out/n) for n in spec}},
                  extension=dict(raw_aliases=sum(len(e['aliases']) for e in entries),
                                 conformers=len(entries),prefer_new=prefer_new))
    (out/'manifest.json').write_text(json.dumps(result,indent=2)+'\n')
    return result
