"""Export only replayed, screened angle-study donors as diagnostic numeric tables."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np

from backend.core.atomistic import Atom, AtomisticModel
from backend.core.models import Design
from experiments.corner_lookup_fast import FastLookup
from experiments.corner_endpoint_templates import NativeEndpointIndex, compare_endpoints
from experiments.corner_lookup import fit_atoms
from scripts.benchmark_corner_warm_start import LABEL, coordinates, digest, write
from scripts.study_corner_phase_library import entries


def read(path):
    with gzip.open(path,'rt') as stream:
        return json.load(stream)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('root',type=Path)
    parser.add_argument('--replay',action='store_true');args=parser.parse_args();root=args.root
    manifest=json.loads((root/'manifest.json').read_text())
    replay=json.loads((root/'replay.json').read_text())
    for path,sha in manifest['code_sha256'].items():
        assert digest(Path(path).read_bytes())==sha,path
    for path,sha in json.loads((root/'runtime-data.json').read_text())['files'].items():
        assert digest(Path(path).read_bytes())==sha,path
    assert replay['exact_replay'] and {r['name'] for r in replay['rows']}==set(manifest['cases'])
    paths=[p for p in root.glob('*') if p.name.endswith(('-report.json','-input.json.gz','-atoms.json.gz','-coordinates.npz'))]
    hashes={p.name:digest(p.read_bytes()) for p in paths}
    record=dict(label=LABEL,source_sha256=digest(Path(__file__).read_bytes()),input_sha256=hashes,
        upstream_replay_sha256=digest((root/'replay.json').read_bytes()),runtime_data_sha256=digest((root/'runtime-data.json').read_bytes()),
        recipe='Extract paired-duplex anchors and flexible coordinates from native donors passing BOTH isolated-template and whole-model screens; preserve donor grouping; reuse one immutable full-coordinate array per donor during extraction. No fitting or new geometry. Reconstruct each selected donor-to-target rigid transform and verify its copied coordinates against the saved mixed model. Reopen numeric tables and compare all keys/coordinates exactly.',
        restriction='Diagnostic only. Mixed placements can fail even when every donor passes. Whole-target screening remains mandatory; no production promotion.')
    receipt=root/'table-export.json'
    if args.replay:
        assert json.loads(receipt.read_text())==record
    else:
        assert not receipt.exists()
        write(receipt,record);(root/Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    groups=defaultdict(list); transforms=[]
    for name,spec in manifest['cases'].items():
        report=json.loads((root/f'{name}-report.json').read_text()); case_entries={}
        for size in ('small','large'):
            if not report['native'][size]['passed']:
                continue
            source=Design.model_validate(read(root/spec['inputs'][size]['path'])['design'])
            metadata=read(root/f'{name}-{size}-atoms.json.gz')
            model=AtomisticModel([Atom(**a) for a in metadata['atoms']],[tuple(b) for b in metadata['bonds']])
            xyz=coordinates(model); xyz.flags.writeable=False
            with np.load(root/f'{name}-coordinates.npz') as saved:
                np.testing.assert_array_equal(xyz,saved[size])
            with patch('scripts.study_corner_phase_library.coordinates',return_value=xyz):
                library,phases=entries(source,model,name+'-'+size,spec['period'])
            index=NativeEndpointIndex(source,model)
            assert len(index.pairs)==len(library)
            for entry,phase,pair in zip(library,phases,index.pairs):
                entry['source'].update(angle_deg=spec['angle'],direction_deg=0,plane_bp=spec['position'],
                    plane_phase=spec['position']%spec['period'],size=size,phase=phase,
                    helix_polarities=[index.helices[hid].direction.value for hid in pair],
                    report=f'{name}-report.json',input_sha256=spec['inputs'][size]['sha256'])
            case_entries.update({e['id']:e for e in library})
            if size=='large' and 'audit' in report['transfer']:
                matches={tuple(e['helix_labels']):e for e in report['transfer']['matches']}
                with np.load(root/f'{name}-coordinates.npz') as saved:
                    mixed=saved['mixed']
                for target,phase,pair in zip(library,phases,index.pairs):
                    selection=matches[tuple(phase['helix_labels'])]
                    donor=case_entries[selection['template']]
                    transform=compare_endpoints(donor['anchor'],target['anchor'])
                    assert transform is not None and transform['max_nm']<=1e-6
                    keys,ids=fit_atoms(index,pair,target['anchor'],model)
                    assert keys==donor['fit_keys']
                    placed=donor['xyz']@transform['rotation']+transform['translation']
                    np.testing.assert_array_equal(placed,mixed[ids])
                    transforms.append(dict(case=name,helix_labels=phase['helix_labels'],
                        template=selection['template'],atom_serials=ids,
                        convention='row vectors: donor_xyz @ rotation + translation; donor world to target world, nm',
                        rotation=transform['rotation'].tolist(),translation=transform['translation'].tolist(),
                        anchor_max_residual_nm=transform['max_nm'],copied_coordinates_exact=True))
            groups[(spec['family'],spec['angle'])].extend(library)
        print(json.dumps(dict(case=name,screened_entries=len(case_entries),replay=args.replay)),flush=True)
    if args.replay:
        assert json.loads((root/'placement-transforms.json').read_text())==dict(label=LABEL,rows=transforms)
    else:
        write(root/'placement-transforms.json',dict(label=LABEL,rows=transforms))
    totals=[]
    for (family,angle),library in sorted(groups.items()):
        table=root/'tables'/family/str(angle);cases=[];clouds={}
        for entry in library:
            key=entry['id']
            cases.append(dict(case=key,source=entry['source'],numeric_atom_keys={'0':dict(anchors=entry['anchor'].keys,fit=entry['fit_keys'])}))
            clouds[key+'-0-anchors']=entry['anchor'].xyz
            clouds[key+'-0-fit']=entry['xyz']
        header=dict(schema='nadoc.corner-numeric-table.v1',label=LABEL,scope=f'{family}, angle{angle}, direction0; native small and large donors; mandatory target screening.',cases=cases)
        if args.replay:
            assert json.loads((table/'scan.json').read_text())==json.loads(json.dumps(header))
            with np.load(table/'numeric-clouds.npz') as saved:
                assert set(saved.files)==set(clouds)
                for key,value in clouds.items():np.testing.assert_array_equal(saved[key],value)
        else:
            table.mkdir(parents=True,exist_ok=False)
            write(table/'scan.json',header);np.savez_compressed(table/'numeric-clouds.npz',**clouds)
        reopened=FastLookup(root=table,donors=table/'no-donors')
        assert len(reopened.entries)==len(library)
        for old,new in zip(library,reopened.entries):
            assert old['fit_keys']==new['fit_keys'] and old['anchor'].keys==new['anchor'].keys
            np.testing.assert_array_equal(old['xyz'],new['xyz'])
            np.testing.assert_array_equal(old['anchor'].xyz,new['anchor'].xyz)
        totals.append(dict(family=family,angle_deg=angle,entries=len(library),
            small_entries=sum(e['source']['size']=='small' for e in library),
            large_entries=sum(e['source']['size']=='large' for e in library)))
    write(root/('table-replay.json' if args.replay else 'table-inventory.json'),dict(label=LABEL,exact_replay=args.replay,rows=totals))
    print(json.dumps(totals,indent=2))


if __name__=='__main__':main()
