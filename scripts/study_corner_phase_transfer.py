"""Pool all screened phase donors; test exact local reuse in larger bundles."""
import argparse
from collections import Counter
from dataclasses import asdict
import gzip
import json
from pathlib import Path

import numpy as np

from backend.core.atomistic import Atom, AtomisticModel, build_atomistic_model
from experiments.corner_endpoint_templates import NativeEndpointIndex, compare_endpoints
from experiments.corner_lookup import fit_atoms, lookup_screen
from experiments.corner_lookup_fast import FastLookup
from scripts.study_corner_phase_library import MemoryLookup, entries, load_input
from scripts.benchmark_corner_warm_start import LABEL, clear, coordinates, digest, write, compare


class Probe(MemoryLookup):
    def place(self, design, model, links):
        self.target_model=model
        try:
            super().place(design,model,links)
        finally:
            index=NativeEndpointIndex(design,model)
            self.coverage=[]
            for pair in index.pairs:
                anchor=index.candidates(pair,max_retreat=0)[0]
                keys,_=fit_atoms(index,pair,anchor,model)
                hits=self.matches(anchor,keys)
                compatible=[e for e in self.entries if e['anchor'].keys==anchor.keys and e['fit_keys']==keys]
                distances=[(compare_endpoints(e['anchor'],anchor)['max_nm'],e['id']) for e in compatible]
                closest=min(distances,default=(None,None))
                self.coverage.append(dict(helix_labels=[index.labels[h] for h in pair],
                    exact_matches=len(hits),closest_compatible_anchor_residual_nm=closest[0],
                    closest_donor=closest[1],compatible_topology_count=len(compatible)))


def run(root, replay=False):
    manifest=json.loads((root/'manifest.json').read_text())
    library={}; key_rows=[]
    for family in ('hc','square'):
        library[family]=[]
        for name,spec in manifest['cases'].items():
            if spec['family']!=family: continue
            report=json.loads((root/f'{name}-report.json').read_text())
            if not report['donor_screen']['passed']: continue
            source=load_input(root/f'{name}-source.json.gz')
            with gzip.open(root/f'{name}-atoms.json.gz','rt') as f: metadata=json.load(f)
            model=AtomisticModel([Atom(**row) for row in metadata['atoms']],[tuple(b) for b in metadata['bonds']])
            for atom,point in zip(model.atoms,np.load(root/f'{name}-coordinates.npz')['donor']):
                atom.x,atom.y,atom.z=map(float,point)
            donor,phases=entries(source,model,name,spec['period'])
            library[family].extend(donor)
            key_rows.extend((family,tuple(row['tip_phases']),entry) for row,entry in zip(phases,donor))
    # Test whether endpoint phase + chemical topology uniquely identifies anchors.
    groups={}
    for family,phases,entry in key_rows:
        groups.setdefault((family,phases,entry['anchor'].keys,entry['fit_keys']),[]).append(entry)
    ambiguities=[]
    for (family,phases,_,_),members in groups.items():
        representatives=[]
        for entry in members:
            if not any(compare_endpoints(other['anchor'],entry['anchor'])['max_nm']<=1e-6 for other in representatives):
                representatives.append(entry)
        if len(representatives)>1:
            ambiguities.append(dict(family=family,tip_phases=phases,distinct_endpoint_geometries=len(representatives),
                                    examples=[e['id'] for e in representatives]))
    record=dict(label=LABEL,grant=manifest['grant'],scope='Pooled screened 60degree direction0 phase donors; native larger cross-sections, no new repair.',
        input_sha256={p.name:digest(p.read_bytes()) for p in root.glob('*') if p.name.endswith(('-source.json.gz','-large.json.gz','-report.json','-coordinates.npz','-atoms.json.gz')) and not p.name.startswith('pooled')},
        donor_entries={family:len(items) for family,items in library.items()},
        phase_key_groups=len(groups),ambiguous_phase_topology_keys=ambiguities,
        script_sha256=digest(Path(__file__).read_bytes()),status='evaluating')
    if not replay:
        for family,items in library.items():
            table=root/'tables'/family
            table.mkdir(parents=True,exist_ok=False)
            cases=[];clouds={}
            for i,entry in enumerate(items):
                name=f'placement-{i:04d}'
                clouds[name+'-0-anchors']=entry['anchor'].xyz
                clouds[name+'-0-fit']=entry['xyz']
                cases.append(dict(case=name,source=entry['source'],numeric_atom_keys={
                    '0':dict(anchors=entry['anchor'].keys,fit=entry['fit_keys'])}))
            write(table/'scan.json',dict(schema='nadoc.corner-numeric-table.v1',label=LABEL,
                scope=f'{family},60degree,direction0,complete phase pilot; no arbitrary-design guarantee.',
                admission='Diagnostic only; whole-model screen mandatory; no production promotion.',cases=cases))
            np.savez_compressed(table/'numeric-clouds.npz',**clouds)
            reopened=FastLookup(root=table,donors=table/'no-donors')
            assert len(reopened.entries)==len(items)
            for a,b in zip(reopened.entries,items):
                assert a['fit_keys']==b['fit_keys'] and a['anchor'].keys==b['anchor'].keys
                np.testing.assert_array_equal(a['xyz'],b['xyz'])
                np.testing.assert_array_equal(a['anchor'].xyz,b['anchor'].xyz)
        record['compiled_table_sha256']={str(p.relative_to(root)):digest(p.read_bytes()) for p in (root/'tables').rglob('*') if p.is_file()}
        write(root/'pooled-manifest.json',record)
        (root/'study_corner_phase_transfer.py').write_bytes(Path(__file__).read_bytes())
    results=[]
    for name,spec in manifest['cases'].items():
        target=load_input(root/f'{name}-large.json.gz')
        lookup=Probe(library[spec['family']],coherent=False)
        result=dict(name=name)
        try:
            candidate=lookup.build(target)
            result['screen']=lookup_screen(target,candidate)
            result['status']='pass' if result['screen']['passed'] else 'invalid'
            clear(); baseline=build_atomistic_model(target)
            result['native_screen']=lookup_screen(target,baseline)
            detail=compare(target,baseline,candidate)
            # Fixed atoms, topology and connectivity are checked by compare().
            result['fixed_atoms_exact']=detail['fixed_atoms_exact']
            result['max_displacement_nm']=detail['max_displacement_nm']
            arrays=dict(current=coordinates(baseline),candidate=coordinates(candidate))
            if replay:
                with np.load(root/f'pooled-{name}.npz') as saved:
                    for key,value in arrays.items(): np.testing.assert_array_equal(value,saved[key])
                assert detail==json.loads((root/f'pooled-{name}-review.json').read_text())
            else:
                np.savez_compressed(root/f'pooled-{name}.npz',**arrays)
                write(root/f'pooled-{name}-review.json',detail)
                with gzip.open(root/f'pooled-{name}-atoms.json.gz','wt') as f:
                    json.dump(dict(label=LABEL,atoms=[asdict(a) for a in baseline.atoms],bonds=baseline.bonds),f)
        except ValueError as error:
            if not str(error).startswith('LOOKUP_MISS:'): raise
            result.update(status='miss',reason=str(error))
        result.update(coverage=lookup.coverage,matches=lookup.events)
        results.append(result)
        print(json.dumps(dict(name=name,status=result['status'],matches=len(lookup.events),total=len(lookup.coverage))),flush=True)
        if not replay: write(root/'pooled-results.json',dict(label=LABEL,rows=results))
    if replay:
        assert results==json.loads((root/'pooled-results.json').read_text())['rows']
        write(root/'pooled-replay.json',dict(label=LABEL,exact=True,cases=len(results)))
    else:
        record.update(status='measured',outcomes=dict(Counter(r['status'] for r in results)))
        write(root/'pooled-manifest.json',record)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--replay',action='store_true')
    args=parser.parse_args()
    run(args.root,args.replay)
