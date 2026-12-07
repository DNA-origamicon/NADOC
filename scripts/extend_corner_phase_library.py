"""Bounded representative extension: add missing larger-bundle endpoint classes."""
import argparse
from copy import deepcopy
from dataclasses import asdict
import gzip
import json
from pathlib import Path

import numpy as np

from backend.core.atomistic import build_atomistic_model
from experiments.corner_lookup import lookup_screen
from experiments.corner_lookup_fast import FastLookup
from experiments.corner_lookup_repair import repair
from scripts.study_corner_phase_library import MemoryLookup, entries, load_input
from scripts.benchmark_corner_warm_start import LABEL, clear, compare, coordinates, digest, write


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('root',type=Path)
    parser.add_argument('--replay',action='store_true');args=parser.parse_args();root=args.root
    output=root/'extension'
    if not args.replay:
        output.mkdir(exist_ok=False)
        write(output/'manifest.json',dict(label=LABEL,grant='A/B testing authorized',
            scope='Existing phase pilot inputs: HC platform at84 and square4x4 at100, angle60 direction0. Add only screened larger-donor templates; compare independent mixing and coherent whole donor.',
            recipe=['Load and replay existing large-bundle input history.',
                    'Fresh native build; deterministic existing piercing repair only if needed (attempts4).',
                    'Extract larger-donor endpoint classes; retain existing small-donor entries first in lookup priority.',
                    'Reconstruct with all minimizers disabled, once independent and once coherent.',
                    'Compare fixed atoms, topology, all bonds, clashes and piercings against native baseline; replay exact evidence.'],
            script_sha256=digest(Path(__file__).read_bytes()),
            input_sha256={p.name:digest(p.read_bytes()) for p in [root/'hc-84-large.json.gz',root/'square-100-large.json.gz']}))
        (output/Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    rows=[]
    for family,name,period in [('hc','hc-84',21),('square','square-100',32)]:
        target=load_input(root/f'{name}-large.json.gz');clear()
        native=build_atomistic_model(target);current=lookup_screen(target,native)
        donor=deepcopy(native);events=[]
        if not current['passed'] and current.get('ring_piercing_found'):
            donor,events=repair(target,donor,attempts=4)
        donor_screen=lookup_screen(target,donor)
        old=FastLookup(root=root/'tables'/family,donors=root/'no-donors').entries
        new,_=entries(target,donor,name+'-large',period)
        new_classes=sum(not MemoryLookup(old,False).matches(e['anchor'],e['fit_keys']) for e in new)
        row=dict(name=name,native_screen=current,donor_screen=donor_screen,repair_events=events,
                 old_entries=len(old),larger_donor_entries=len(new),new_endpoint_classes=new_classes,variants={})
        arrays=dict(native=coordinates(native),donor=coordinates(donor))
        if donor_screen['passed']:
            for coherent in (False,True):
                method='coherent' if coherent else 'independent'
                library=MemoryLookup([*old,*new],coherent)
                candidate=library.build(target)
                detail=compare(target,native,candidate)
                row['variants'][method]=dict(screen=lookup_screen(target,candidate),matches=library.events,
                    old_templates_used=sum(e['template'] in {r['id'] for r in old} for e in library.events),
                    fixed_atoms_exact=detail['fixed_atoms_exact'],max_displacement_nm=detail['max_displacement_nm'])
                arrays[method]=coordinates(candidate)
                if args.replay:
                    assert detail==json.loads((output/f'{name}-{method}-review.json').read_text())
                else:write(output/f'{name}-{method}-review.json',detail)
        if args.replay:
            assert row==json.loads((output/f'{name}-report.json').read_text())
            with np.load(output/f'{name}.npz') as saved:
                assert set(saved.files)==set(arrays)
                for k,v in arrays.items():np.testing.assert_array_equal(v,saved[k])
        else:
            write(output/f'{name}-report.json',row);np.savez_compressed(output/f'{name}.npz',**arrays)
            with gzip.open(output/f'{name}-atoms.json.gz','wt') as f:
                json.dump(dict(label=LABEL,atoms=[asdict(a) for a in native.atoms],bonds=native.bonds),f)
        rows.append(row)
        print(json.dumps(dict(name=name,new_classes=new_classes,donor=donor_screen['passed'],
            variants={k:dict(passed=v['screen']['passed'],old=v['old_templates_used']) for k,v in row['variants'].items()},replay=args.replay)),flush=True)
    write(output/('replay.json' if args.replay else 'summary.json'),dict(label=LABEL,exact_replay=args.replay,rows=rows))


if __name__=='__main__':main()
