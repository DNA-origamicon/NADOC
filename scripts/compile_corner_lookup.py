"""Compile replayed numeric donors into a compact, lossless lookup archive.

This is numeric derived evidence, never an authored part or a simulation input.
The original review journals retain construction, repair and independent replay.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np


def main():
    from experiments.corner_lookup import Lookup, ROOT
    from backend.api.corner_fit_review import implementation_digest
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,default=ROOT)
    parser.add_argument('--donors',type=Path)
    parser.add_argument('--prefer-source',help='Prefer alternatives whose reviewed source path contains this text')
    parser.add_argument('--output',type=Path,default=Path('.development-artifacts/corner-lookup/table'))
    args=parser.parse_args()
    library=Lookup(root=args.base,donors=args.donors)
    # Exploratory scan arrays are seed observations, not the publication source.
    # Every retained donor owns its complete native history and replayed public
    # review journal, including full-precision numerical coordinates.
    library.entries=[entry for entry in library.entries if 'review' in entry['source']]
    if args.prefer_source:
        library.entries.sort(key=lambda entry:args.prefer_source not in entry['source']['review'])
    provenance={**json.loads((args.base/'scan.json').read_text()).get('provenance_inputs',{}),
                **library.input_hashes}
    for entry in library.entries:
        path=entry['source']['review']
        if provenance.get(path)!=sha256(Path(path).read_bytes()).hexdigest():
            raise ValueError(f'Donor provenance changed: {path}')
    root=args.output
    root.mkdir(parents=True,exist_ok=True)
    arrays={};cases=[]
    for i,entry in enumerate(library.entries):
        name=f'template-{i:04d}'
        cases.append({'case':name,'source':entry['source'],
                      'original_template':entry['id'],
                      'numeric_atom_keys':{'0':{'anchors':entry['anchor'].keys,
                                                'fit':entry['fit_keys']}}})
        arrays[name+'-0-anchors']=entry['anchor'].xyz
        arrays[name+'-0-fit']=entry['xyz']
    manifest={'schema':'nadoc.corner-numeric-table.v1','cases':cases,
              'provenance_inputs':provenance,
              'implementation_sha256':implementation_digest(),
              'prefer_source':args.prefer_source,
              'scope':'Square lattice; 45–90 degrees in 5-degree increments; bp100 donor phase. Exact endpoint and chemistry matching required.',
              'admission':'Unapproved candidate. Every assembled model requires lookup_screen; misses and invalid environments cannot use this table.'}
    (root/'scan.json').write_text(json.dumps(manifest,indent=2,allow_nan=False))
    np.savez_compressed(root/'numeric-clouds.npz',**arrays)
    reopened=Lookup(root=root,donors=root/'no-donors')
    assert len(reopened.entries)==len(library.entries)
    for before,after in zip(library.entries,reopened.entries):
        assert before['anchor'].keys==after['anchor'].keys and before['fit_keys']==after['fit_keys']
        assert np.array_equal(before['anchor'].xyz,after['anchor'].xyz)
        assert np.array_equal(before['xyz'],after['xyz'])
    print(json.dumps({'entries':len(library.entries),'endpoint_buckets':len(reopened.groups),
                      'bytes':sum(p.stat().st_size for p in root.iterdir()),
                      'lossless_reopen':True,'path':str(root)},indent=2))


if __name__=='__main__':
    main()
