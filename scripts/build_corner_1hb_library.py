"""Seed a complete 1HB coverage index from the retained runtime conformers.

Read-only with respect to designs/runtime. Missing keys remain missing; no
geometry is invented and no fitting success is inferred from a phase key.
"""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import pickle
import shutil

import numpy as np

from experiments.corner_1hb_library import ANGLES, PERIODS, POLARITIES, domain, retained_key
from experiments.corner_per_helix_package import canonical_coordinates, sha


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def build(root, library, provenance, artifacts):
    root.mkdir(parents=True, exist_ok=False)
    (root / 'templates').mkdir()
    manifest = json.loads((library / 'manifest.json').read_text())
    old = json.loads((provenance / 'manifest.json').read_text())
    sources = {}; variants = {}; unknown = []; buckets = {}; shard_counts = {}
    for shard, files in sorted(manifest['shards'].items()):
        partition = provenance / 'partitions' / (shard + '.pkl.gz')
        if sha(partition) != old['partition_sha256'][partition.name]:
            raise ValueError(f'Changed local provenance: {partition}')
        # Only the user's local, hash-pinned campaign evidence is deserialized.
        entries = {e['id']: e for e in pickle.loads(gzip.decompress(partition.read_bytes()))}
        for name, digest in files.items():
            if sha(library / name) != digest:
                raise ValueError(f'Changed runtime shard: {name}')
            shutil.copy2(library / name, root / 'templates' / name)
        meta = json.loads(gzip.decompress((library / (shard + '.json.gz')).read_bytes()))
        input_cache = {}
        with np.load(library / (shard + '.npz'), allow_pickle=False) as arrays:
            count = 0
            for cls in meta['classes']:
                for variant in cls['variants']:
                    name = variant['id']
                    if name not in entries:
                        unknown.append(dict(shard=shard, template=name, reason='missing_source_identity'))
                        continue
                    entry = entries[name]; source = entry['source']
                    cohort = Path(source['cohort'])
                    parts = cohort.parts
                    marker = next(i for i, p in enumerate(parts) if p in ('development-artifacts', '.development-artifacts'))
                    folder = artifacts.joinpath(*parts[marker + 1:]) / 'cases' / source['name']
                    size = 'small' if '-small-' in source['review'] else 'large'
                    path = folder / (size + '-input.json.gz')
                    if path not in input_cache:
                        raw = json.loads(gzip.decompress(path.read_bytes()))
                        input_cache[path] = raw['design']
                        sources[str(path)] = sha(path)
                    key, detail = retained_key(input_cache[path], source)
                    anchor, fit = canonical_coordinates(entry['anchor'], entry['xyz'])
                    # Bind source phase metadata to exact endpoint geometry and chemistry.
                    np.testing.assert_allclose(anchor, arrays[cls['anchor']], rtol=0, atol=1e-6)
                    layout = meta['layouts'][cls['layout']]
                    if json.loads(json.dumps([entry['anchor'].keys, entry['fit_keys']])) != layout:
                        raise ValueError('Source chemistry differs from representative')
                    # Consolidation can replace fitted atoms under a retained alias.
                    # The immutable runtime shard is authoritative for that conformer.
                    delta = float(np.max(np.linalg.norm(fit-arrays[variant['array']], axis=1)))
                    identity = shard + ':' + name
                    variants[identity] = dict(shard=shard, endpoint_class=cls['id'],
                        layout=cls['layout'], anchor=cls['anchor'], fitted=variant['array'],
                        key=key.name, source_input=str(path), source_fit_delta_nm=delta, **detail)
                    buckets.setdefault(key.name, []).append(identity); count += 1
        shard_counts[shard] = count
        print(json.dumps(dict(shard=shard, indexed=count)), flush=True)
    all_keys = list(domain())
    coverage = {key.name: dict(status='seeded' if key.name in buckets else 'missing',
                              variants=buckets.get(key.name, [])) for key in all_keys}
    summary = dict(expected_keys=len(all_keys), seeded_keys=len(buckets),
                   missing_keys=len(all_keys)-len(buckets), indexed_conformers=len(variants),
                   unindexed_conformers=len(unknown), by_family={})
    for family in PERIODS:
        keys = [k for k in all_keys if k.family == family]
        summary['by_family'][family] = dict(expected=len(keys), seeded=sum(k.name in buckets for k in keys))
    summary['variants_per_seeded_key'] = dict(sorted(Counter(len(v) for v in buckets.values()).items()))
    payload = dict(coverage=coverage, variants=variants)
    (root / 'index.json.gz').write_bytes(gzip.compress(json.dumps(payload, separators=(',', ':')).encode(), mtime=0))
    write(root / 'templates' / 'manifest.json', manifest)
    write(root / 'manifest.json', dict(name='1HB canonical library', schema=1, status='seeded_incomplete',
        scope=dict(bp_semantics='retained incoming/outgoing duplex tip phases after clearance',
                   periods=PERIODS, angles=list(ANGLES), polarities=POLARITIES,
                   explicit_azimuth_deg=[0], endpoint_arrangements='existing native Corner contexts'),
        acceptance='A phase key selects candidates only. Exact ordered endpoint atoms, fitted chemistry, isolated and whole-model audits remain mandatory.',
        qualification='Existing runtime representatives copied unchanged. This index verifies source identities and coordinates; it does not newly qualify geometry or certify comprehensive coverage.',
        missing_policy='Missing keys require a native endpoint context before fitting; never synthesize geometry from indices alone.',
        source_manifest_sha256=sha(library / 'manifest.json'), provenance_manifest_sha256=sha(provenance / 'manifest.json'),
        source_inputs=sources, code={p:sha(p) for p in ('experiments/corner_1hb_library.py', 'scripts/build_corner_1hb_library.py')},
        index_sha256=sha(root / 'index.json.gz'), summary=summary, unindexed=unknown, shards=shard_counts))
    write(root / 'summary.json', summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('.development-artifacts/corner-1hb-canonical-v1'))
    parser.add_argument('--library', type=Path, default=Path('backend/library/corner_tables/representatives-v1'))
    parser.add_argument('--provenance', type=Path, default=Path('.development-artifacts/corner-compact-20261202'))
    parser.add_argument('--artifacts', type=Path, default=Path('.development-artifacts'))
    args = parser.parse_args()
    print(json.dumps(build(args.root, args.library, args.provenance, args.artifacts), indent=2))


if __name__ == '__main__':
    main()
