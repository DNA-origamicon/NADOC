"""One-case, session-authorized donor-selection and coupled-refit diagnostic."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import asdict, replace
import gzip
from itertools import combinations, product
import json
from pathlib import Path
import shutil
import tarfile
from time import perf_counter
from unittest.mock import patch

import numpy as np
from scipy.optimize import minimize

from backend.core.atomistic import AtomisticModel, build_atomistic_model
from backend.core.corner_seam_closure import ComponentClosure
from backend.core.corner_seam_clashes import find_clashes
from experiments.corner_endpoint_templates import NativeEndpointIndex
from experiments.corner_lookup import fit_atoms, lookup_screen
from scripts import benchmark_corner_warm_start as benchmark
from scripts import study_corner_angle_library as study
from scripts.benchmark_corner_warm_start import LABEL, clear, compare, coordinates, digest, write
from scripts.run_corner_angle_campaign_fast import cached_screen, cached_piercings
from scripts.study_corner_phase_library import entries, load_input, MemoryLookup

CASE='square-60-114'
UPSTREAM=Path('.development-artifacts/corner-angle-library-20261130')
ROOT=Path('.development-artifacts/corner-repair-pilot-20261130')


def covering_subsets(nodes, edges):
    """Cardinality-first search; an untouched defect cannot disappear."""
    for size in range(1,len(nodes)+1):
        for subset in combinations(sorted(nodes),size):
            if all(set(subset)&set(edge) for edge in edges):
                yield subset


def connected_groups(nodes, edges):
    remaining=set(nodes);groups=[]
    while remaining:
        group={min(remaining)}
        while True:
            expanded=group|{n for edge in edges if group&set(edge) for n in edge if n in nodes}
            if expanded==group:break
            group=expanded
        remaining-=group;groups.append(sorted(group))
    return groups


def prepare(root):
    assert shutil.disk_usage(root.parent).free>1024**3
    root.mkdir(exist_ok=False)
    manifest=dict(label=LABEL,grant='A/B testing authorized',
        grant_context='Existing active-session expanded HC/platform and square template transfer/repair grant; user now requests steps1–4 for one angle case.',
        scope='Only square4x4,60degree,direction0,cut114; existing square2x2/4x4 donors at the same angle/cut. No topology, sequence, cut, angle, phase-constant or production changes.',
        recipe=['Copy immutable recorded inputs and upstream coordinate evidence; archive exact implementation and runtime data.',
                'Reopen/replay authoring histories; regenerate native donors and original failed mix exactly.',
                'Derive defect interaction graph and movable-owner hyperedges from complete-model clash/piercing hits.',
                'Search cardinality-first covering subsets and compatible same-case stored donor alternatives; stop at first whole-model pass, cap80 trials.',
                'As an independent workflow control, jointly refit reciprocal strands from the original failed mix. First smallest covering set, then (only if needed) all implicated templates, in connected groups.',
                'Four deterministic starts per scope: native x0 then Gaussian rigid-body translation0.15nm/rotation0.6rad; seed20261130. Existing compiled objective, L-BFGS-B maxiter800 ftol1e-12 gtol1e-7. Entire remaining model is fixed environment.',
                'Require whole-model and isolated-template gates. Preserve exact atoms outside selected movable sets and unchanged topology/sequence/source.',
                'Independent fresh-process regeneration compares every trial coordinate array, defect report, selections, solver result and accepted state exactly; timings excluded.'],
        optimizer=dict(seed=20261130,attempts_per_scope=4,maxiter=800,ftol=1e-12,gtol=1e-7),inputs={},code_sha256={})
    write(root/'manifest.json',manifest)
    names=[f'{CASE}-{size}-input.json.gz' for size in ('small','large')]+[f'{CASE}-coordinates.npz',f'{CASE}-report.json','manifest.json','replay.json','dependencies.txt','runtime-data.json','runtime-data.tar.gz']
    (root/'inputs').mkdir()
    for name in names:
        source=UPSTREAM/name;target=root/'inputs'/name;target.write_bytes(source.read_bytes())
        manifest['inputs'][name]=digest(target.read_bytes())
    paths=sorted(Path('backend').rglob('*.py'))+sorted(Path('experiments').glob('*.py'))+[Path('scripts')/name for name in ['study_corner_repair_pilot.py','study_corner_phase_library.py','study_corner_angle_library.py','benchmark_corner_warm_start.py','run_corner_angle_campaign_fast.py']]
    manifest['code_sha256']={str(p):digest(p.read_bytes()) for p in paths}
    with tarfile.open(root/'implementation.tar.gz','w:gz') as archive:
        for path in paths:archive.add(path,arcname=str(path))
    manifest['status']='prepared';write(root/'manifest.json',manifest)


def set_positions(model, ids, xyz):
    for serial,point in zip(ids,xyz):
        model.atoms[serial].x,model.atoms[serial].y,model.atoms[serial].z=map(float,point)


def gates(source, model):
    full=cached_screen(model)
    strict=lookup_screen(source,model)
    assert strict['severe_contact_found']==bool(full['clashes'])
    assert strict['ring_piercing_found']==bool(full['piercings'])
    return dict(strict=strict,whole=full)


def run(root,replay):
    manifest=json.loads((root/'manifest.json').read_text())
    for p,h in manifest['code_sha256'].items():assert digest(Path(p).read_bytes())==h,p
    for p,h in manifest['inputs'].items():assert digest((root/'inputs'/p).read_bytes())==h,p
    runtime=json.loads((root/'inputs/runtime-data.json').read_text())
    for p,h in runtime['files'].items():assert digest(Path(p).read_bytes())==h,p
    designs={s:load_input(root/'inputs'/f'{CASE}-{s}-input.json.gz') for s in ('small','large')}
    original={s:d.model_dump_json() for s,d in designs.items()}
    native={};library=[]
    with np.load(root/'inputs'/f'{CASE}-coordinates.npz') as previous:
        for size,design in designs.items():
            clear();native[size]=build_atomistic_model(design)
            np.testing.assert_array_equal(coordinates(native[size]),previous[size])
            donor,_=entries(design,native[size],CASE+'-'+size,32);library.extend(donor)
        lookup=MemoryLookup(library,False);baseline=lookup.build(designs['large'])
        np.testing.assert_array_equal(coordinates(baseline),previous['mixed'])
    source=designs['large'];baseline_xyz=coordinates(baseline)
    initial=study.audit(source,baseline);assert not initial['passed']
    index=NativeEndpointIndex(source,baseline);pairs=list(index.pairs)
    anchors=[index.candidates(pair,max_retreat=0)[0] for pair in pairs]
    fits=[fit_atoms(index,pair,anchor,baseline) for pair,anchor in zip(pairs,anchors)]
    movable=[set(ids) for _,ids in fits]
    hits=[*initial['whole']['clashes'],*initial['whole']['piercings']]
    edges=[h['template_indices'] for h in hits]
    owners=[]
    for hit in hits:
        atoms=set(hit.get('serials',hit.get('bond_serials',[])+hit.get('ring_serials',[])))
        owners.append([i for i,selection in enumerate(movable) if atoms&selection])
    assert all(owners),'A defect has no movable template owner; topology changes would be required.'
    implicated=sorted({i for edge in edges for i in edge})
    covers=list(covering_subsets(implicated,owners));assert covers
    graph=dict(implicated=implicated,helix_labels=[t['helix_labels'] for t in initial['templates']],
        interactions=edges,movable_owners=owners,covering_subsets=[list(s) for s in covers],
        connected_groups=connected_groups(implicated,edges))
    results=dict(label=LABEL,case=CASE,initial=initial,graph=graph,trials=[],accepted={})
    arrays=dict(native=coordinates(native['large']),baseline=baseline_xyz)
    timings=[]

    def trial(name,model,selected,parameters,elapsed):
        allowed=set().union(*(movable[i] for i in selected))
        fixed=sorted(set(range(len(baseline.atoms)))-allowed)
        xyz=coordinates(model);np.testing.assert_array_equal(xyz[fixed],baseline_xyz[fixed])
        verdict=gates(source,model)
        row=dict(name=name,selected=list(selected),parameters=parameters,verdict=verdict,
            outside_selected_exact=True,allowed_atom_serials=sorted(allowed),max_displacement_nm=float(np.linalg.norm(xyz-baseline_xyz,axis=1).max()))
        arrays[name]=xyz;results['trials'].append(row);timings.append(dict(name=name,solve_seconds=elapsed))
        print(json.dumps(dict(name=name,clashes=len(verdict['whole']['clashes']),piercings=len(verdict['whole']['piercings']),passed=verdict['strict']['passed'])),flush=True)
        if not replay:
            write(root/'progress.json',dict(label=LABEL,trials=results['trials'],timings=timings))
        return verdict['strict']['passed']

    alternatives={}
    for i in implicated:
        initial_id=lookup.events[i]['template']
        alternatives[i]=[(entry,transform) for entry,transform in lookup.matches(anchors[i],fits[i][0]) if entry['id']!=initial_id]
    count=0;stored=None
    for selected in covers:
        for choice in product(*(alternatives[i] for i in selected)):
            count+=1
            if count>80:break
            model=deepcopy(baseline);started=perf_counter();parameters=[]
            for i,(entry,transform) in zip(selected,choice):
                set_positions(model,fits[i][1],entry['xyz']@transform['rotation']+transform['translation'])
                parameters.append(dict(template_index=i,donor=entry['id'],rotation=transform['rotation'].tolist(),translation=transform['translation'].tolist(),anchor_residual_nm=transform['max_nm']))
            name=f'stored-{count:02d}'
            if trial(name,model,selected,parameters,perf_counter()-started):stored=(name,model);break
        if stored or count>=80:break

    rng=np.random.default_rng(manifest['optimizer']['seed']);joint=None
    scopes=[list(covers[0])]
    if scopes[0]!=implicated:scopes.append(implicated)
    for level,selected in enumerate(scopes):
        groups=connected_groups(selected,edges)
        for attempt in range(4):
            model=deepcopy(baseline);started=perf_counter();parameters=[]
            for group in groups:
                ids=sorted(set().union(*(set(initial['templates'][i]['atom_serials']) for i in group)))
                remap={s:i for i,s in enumerate(ids)}
                local=AtomisticModel([replace(model.atoms[s],serial=i) for i,s in enumerate(ids)],[(remap[a],remap[b]) for a,b in model.bonds if a in remap and b in remap])
                outside=sorted(set(range(len(model.atoms)))-set(ids))
                problem=ComponentClosure(local,environment=coordinates(model)[outside])
                assert {ids[i] for i in problem.movable}<=set().union(*(movable[i] for i in group))
                x=problem.x0.copy()
                if attempt:
                    poses=x[:problem.variable_start].reshape(-1,6)
                    poses[:,:3]=rng.normal(0,.15,poses[:,:3].shape)
                    poses[:,3:]=rng.normal(0,.6,poses[:,3:].shape)
                initial_x=x.copy()
                solution=minimize(problem.objective,x,jac=True,method='L-BFGS-B',options={k:manifest['optimizer'][k] for k in ('maxiter','ftol','gtol')})
                xyz,_=problem.coordinates(solution.x);set_positions(model,ids,xyz)
                parameters.append(dict(group=group,atom_serials=ids,movable_atom_serials=[ids[i] for i in problem.movable],initial_parameters=initial_x.tolist(),final_parameters=solution.x.tolist(),iterations=int(solution.nit),converged=bool(solution.success),message=str(solution.message),objective=float(solution.fun)))
            name=f'joint-{level}-{attempt}'
            if trial(name,model,selected,parameters,perf_counter()-started):joint=(name,model);break
        if joint:break

    for method,winner in [('stored',stored),('joint',joint)]:
        if winner is None:
            results['accepted'][method]=dict(status='no-pass-within-budget');continue
        name,model=winner;full=study.audit(source,model);assert full['passed']
        comparison=compare(source,baseline,model)
        results['accepted'][method]=dict(status='pass',trial=name,audit=full,comparison=comparison)
    assert all(d.model_dump_json()==original[s] for s,d in designs.items())
    results['source_unchanged']=True
    if replay:
        assert results==json.loads((root/'report.json').read_text())
        with np.load(root/'coordinates.npz') as saved:
            assert set(saved.files)==set(arrays)
            for name,xyz in arrays.items():np.testing.assert_array_equal(xyz,saved[name])
        write(root/'replay.json',dict(label=LABEL,exact=True,trial_count=len(results['trials']),native_and_baseline_rebuilt=True,all_trials_and_verdicts_exact=True))
    else:
        write(root/'report.json',results);write(root/'timings.json',timings)
        np.savez_compressed(root/'coordinates.npz',**arrays)
        with gzip.open(root/'atoms.json.gz','wt') as stream:stream.write(json.dumps(dict(label=LABEL,atoms=[asdict(a) for a in baseline.atoms],bonds=baseline.bonds)))
    print(json.dumps({k:v['status'] for k,v in results['accepted'].items()}),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--prepare',action='store_true');parser.add_argument('--replay',action='store_true');args=parser.parse_args()
    if args.prepare:prepare(args.root)
    with ExitStack() as stack:
        stack.enter_context(patch('backend.core.atomistic_validation._find_clashes',find_clashes))
        stack.enter_context(patch('backend.core.ring_piercing.model_piercings',cached_piercings))
        stack.enter_context(patch.object(study,'screen',cached_screen))
        stack.enter_context(patch.object(benchmark,'screen',cached_screen))
        run(args.root,args.replay)


if __name__=='__main__':main()
