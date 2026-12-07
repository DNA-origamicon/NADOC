"""Session-authorized phase-period and cross-section transfer pilot.

All native inputs retain independently replayed authoring history. Experimental
derived coordinates stay in labelled diagnostic evidence, never authored parts.
"""
import argparse
from collections import defaultdict
from copy import deepcopy
from dataclasses import asdict
import gzip
from importlib.metadata import distributions
import json
from pathlib import Path
import subprocess
import tarfile
from time import perf_counter

import numpy as np

from backend.api import headless_build as hb, state
from backend.api.corner_preview import evaluate_corner_preview
from backend.api.part_proof_commands import execute, dependencies
from backend.core.atomistic import build_atomistic_model
from backend.core.models import Design, LatticeType
from backend.core.part_history_contract import assess_part_history
from experiments.corner_endpoint_templates import NativeEndpointIndex
from experiments.corner_lookup import fit_atoms, lookup_screen
from experiments.corner_lookup_fast import FastLookup
from experiments.honeycomb_context_lookup import ContextLookup
from scripts.benchmark_corner_warm_start import LABEL, clear, coordinates, digest, write

ROOT = Path('.development-artifacts/corner-phase-library-20261130')
HC = [[0,1],[1,1],[1,2],[1,3],[0,3],[0,2]]


def save_input(path, design):
    proof = assess_part_history(Design.from_json(design.model_dump_json()), execute=execute, dependencies=dependencies)
    assert proof['status'] == 'verified', proof
    with gzip.open(path, 'wt') as f:
        json.dump(dict(label=LABEL, design=design.model_dump(mode='json'), proof=proof), f)


def load_input(path):
    with gzip.open(path, 'rt') as f:
        design = Design.model_validate(json.load(f)['design'])
    assert assess_part_history(design, execute=execute, dependencies=dependencies)['status'] == 'verified'
    return design


def bases():
    result = {}
    for name, lattice, cells, length in [('hc', LatticeType.HONEYCOMB, HC, 168),
        ('square', LatticeType.SQUARE, [[r,c] for r in range(2) for c in range(2)], 203),
        ('square-large', LatticeType.SQUARE, [[r,c] for r in range(4) for c in range(4)], 203)]:
        with hb.scratch_session(lattice):
            hb.create_bundle(cells,length,lattice=lattice,separate_fresh_extrusions=False)
            hb.add_cluster('Phase library experiment',[h.id for h in state.get_or_404().helices],log=True)
            result[name], _ = state.copy_for_persist()
    result['hc-large'] = Design.model_validate_json(Path(
        'workspace/Shared Designs/Corner Studies/Honeycomb_platform.nadoc').read_text())
    return result


def corner(base, position):
    owner = next(c for c in base.cluster_transforms if set(c.helix_ids)=={h.id for h in base.helices})
    before = base.model_dump_json()
    _, design = evaluate_corner_preview(base, dict(cluster_id=owner.id, position_bp=position, angle_deg=60, direction_deg=0))
    assert base.model_dump_json() == before
    return design


def entries(design, model, name, period):
    index = NativeEndpointIndex(design, model)
    result, phase_keys = [], []
    for number, pair in enumerate(index.pairs):
        anchor = index.candidates(pair,max_retreat=0)[0]
        keys, ids = fit_atoms(index,pair,anchor,model)
        tips = [next(getattr(link,role+'_bp') for link in index.pairs[pair]
                     for role in ('three_prime','five_prime') if getattr(link,role+'_helix_id')==hid) for hid in pair]
        result.append(dict(id=f'{name}-{number}',anchor=anchor,fit_keys=keys,
                           xyz=coordinates(model)[ids],source={'review':name}))
        phase_keys.append(dict(helix_labels=[index.labels[h] for h in pair],tip_bps=tips,
            tip_phases=[bp%period for bp in tips],insert_counts=[len(link.extra_bases or '') for link in index.pairs[pair]]))
    return result, phase_keys


class MemoryLookup(ContextLookup):
    def __init__(self, library, coherent):
        self.groups=defaultdict(list); self.identities=defaultdict(list); self.entries=[]
        self.events=[]; self.input_hashes={}; self.coherent=coherent
        for entry in library:
            self.add(entry)

    def place(self, design, model, links):
        self.total_pairs = len(NativeEndpointIndex(design,model).pairs)
        if self.coherent:
            return super().place(design,model,links)
        return FastLookup.place(self,design,model,links)


def screens_equal(a,b):
    return a==b


def evaluate(root, name, replay=False):
    from experiments.corner_lookup_repair import repair
    spec=json.loads((root/'manifest.json').read_text())['cases'][name]
    source=load_input(root/f'{name}-source.json.gz')
    before=source.model_dump_json()
    clear(); started=perf_counter(); native=build_atomistic_model(source)
    native_seconds=perf_counter()-started
    native_screen=lookup_screen(source,native)
    model=deepcopy(native); repair_events=[]
    if not native_screen['passed'] and native_screen.get('ring_piercing_found'):
        model,repair_events=repair(source,model,attempts=4)
    donor_screen=lookup_screen(source,model)
    library,phase_keys=entries(source,model,name,spec['period'])
    row=dict(name=name,phase=spec['position']%spec['period'],position=spec['position'],period=spec['period'],
        native_seconds=native_seconds,native_screen=native_screen,donor_screen=donor_screen,
        repair_events=repair_events,pairs=phase_keys,transfers={})
    arrays={'native':coordinates(native),'donor':coordinates(model)}
    for target_name in ('repeat','large'):
        target=load_input(root/f'{name}-{target_name}.json.gz')
        for coherent in ([False,True] if target_name=='repeat' else [False]):
            method=target_name+('-coherent' if coherent else '-independent')
            lookup=MemoryLookup(library,coherent)
            result=dict(donor_qualified=donor_screen['passed'])
            try:
                started=perf_counter(); candidate=lookup.build(target)
                result['build_seconds']=perf_counter()-started
                result['screen']=lookup_screen(target,candidate)
                result['status']='pass' if donor_screen['passed'] and result['screen']['passed'] else 'invalid'
                arrays[method]=coordinates(candidate)
                if not replay:
                    with gzip.open(root/f'{name}-{method}-atoms.json.gz','wt') as f:
                        json.dump(dict(label=LABEL,atoms=[asdict(a) for a in candidate.atoms],bonds=candidate.bonds),f)
            except ValueError as error:
                if not str(error).startswith('LOOKUP_MISS:'):
                    raise
                result.update(status='miss',reason=str(error))
            result.update(matches=lookup.events,total_pairs=lookup.total_pairs)
            row['transfers'][method]=result
    assert source.model_dump_json()==before
    if replay:
        with np.load(root/f'{name}-coordinates.npz') as saved:
            assert set(saved.files)==set(arrays)
            for key,value in arrays.items():
                np.testing.assert_array_equal(value,saved[key])
        old=json.loads((root/f'{name}-report.json').read_text())
        assert native_screen==old['native_screen'] and donor_screen==old['donor_screen']
        assert repair_events==old['repair_events']
        for method,result in row['transfers'].items():
            assert {k:v for k,v in result.items() if k!='build_seconds'} == {
                k:v for k,v in old['transfers'][method].items() if k!='build_seconds'}
        return dict(name=name,exact=True)
    np.savez_compressed(root/f'{name}-coordinates.npz',**arrays)
    with gzip.open(root/f'{name}-atoms.json.gz','wt') as f:
        json.dump(dict(label=LABEL,atoms=[asdict(a) for a in native.atoms],bonds=native.bonds),f)
    write(root/f'{name}-report.json',row)
    return dict(name=name,native=native_screen['passed'],donor=donor_screen['passed'],
                repaired=len(repair_events),transfers={k:v['status'] for k,v in row['transfers'].items()})


def prepare(root):
    root.mkdir(parents=True,exist_ok=False)
    manifest=dict(label=LABEL,grant='A/B testing authorized',
        grant_context='User reply to expanded HC6HB/platform and square families, 21/32 phases, stored angles/directions, isolated transfer/repair and whole-bundle screens.',
        scope='60 degree direction0 complete phase pilot: HC6HB→14HB platform and square2x2→4x4; both reciprocal strand seams; repeats21/32bp.',
        algorithm='Native fit, optional deterministic existing piercing repair (attempts4, max3 sweeps, seed8512026, 800 iterations); extract paired-duplex placements; exact anchors/chemistry at1e-6nm; independent or coherent same-donor selection. No interpolation/topology edits.',
        cases={},status='preparing',git_head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip())
    write(root/'manifest.json',manifest)
    paths=sorted(Path('backend').rglob('*.py'))+sorted(Path('experiments').glob('*.py'))+[
        Path('scripts/study_corner_phase_library.py'),Path('scripts/benchmark_corner_warm_start.py')]
    manifest['code_sha256']={str(p):digest(p.read_bytes()) for p in paths}
    with tarfile.open(root/'implementation.tar.gz','w:gz') as archive:
        for p in paths: archive.add(p,arcname=str(p))
    (root/'dependencies.txt').write_text('\n'.join(sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())))
    base=bases()
    for family,period,start in [('hc',21,84),('square',32,100)]:
        for position in range(start,start+period):
            name=f'{family}-{position}'
            manifest['cases'][name]=dict(family=family,position=position,period=period)
            for kind,source,pos in [('source',base[family],position),('repeat',base[family],position+period),
                                    ('large',base[family+'-large'],position)]:
                save_input(root/f'{name}-{kind}.json.gz',corner(source,pos))
    manifest['input_sha256']={p.name:digest(p.read_bytes()) for p in root.glob('*.json.gz')}
    manifest['status']='inputs-recorded'
    write(root/'manifest.json',manifest)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--replay',action='store_true')
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    if not args.replay and not args.resume: prepare(args.root)
    manifest=json.loads((args.root/'manifest.json').read_text())
    for path,sha in manifest['code_sha256'].items(): assert digest(Path(path).read_bytes())==sha,path
    for name,sha in manifest['input_sha256'].items(): assert digest((args.root/name).read_bytes())==sha,name
    rows=[]
    for name in manifest['cases']:
        if args.resume and (args.root/f'{name}-report.json').exists(): continue
        result=evaluate(args.root,name,args.replay)
        rows.append(result)
        write(args.root/('replay.json' if args.replay else 'progress.json'),dict(label=LABEL,rows=rows))
        print(json.dumps(result),flush=True)


if __name__=='__main__': main()
