"""Bounded A/B benchmark of progressive versus direct Corner box tightening.

Uses four existing recorded single-helix inputs, both reciprocal strands.
Diagnostic coordinate outputs never become authored parts or production atoms.
"""
import argparse
from copy import deepcopy
from dataclasses import asdict, replace
import gzip
import json
from importlib.metadata import distributions
import platform
from pathlib import Path
import shutil
import tarfile
from time import perf_counter
from unittest.mock import patch

import numpy as np
from scipy.optimize import minimize

from backend.api.corner_library_preview import run as pipeline
from backend.core.atomistic import AtomisticModel, VDW_RADIUS, DEFAULT_VDW_RADIUS
from experiments.corner_envelope import EnvelopeClosure, envelope
from experiments.corner_per_helix_package import sha
from scripts.benchmark_corner_warm_start import LABEL, coordinates, clear
from scripts.study_corner_angle_library import audit
from scripts.study_corner_phase_library import load_input

CASES = ['hc-FORWARD-a60', 'hc-REVERSE-a80', 'square-FORWARD-a60', 'square-REVERSE-a80']
SOURCE = Path('.development-artifacts/corner-azimuth-symmetry')


def write(path, data):
    path.write_text(json.dumps(data, indent=2)+'\n')


def prepare(root, maxiter):
    root.mkdir(parents=True, exist_ok=False)
    (root/'inputs').mkdir()
    for name in CASES:
        name += '-bp0-d0.000000000'
        shutil.copy2(SOURCE/'inputs'/(name+'.json.gz'), root/'inputs'/(name+'.json.gz'))
    from backend.library.corner_preview_library import library_root
    (root/'dependencies.txt').write_text('\n'.join(sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())))
    sources = sorted(set([*Path('backend').rglob('*.py'), *Path('experiments').glob('*.py'),
                          *Path('scripts').glob('*.py')]))
    with tarfile.open(root/'implementation.tar.gz', 'w:gz') as archive:
        for p in sources:
            archive.add(p, arcname=str(p))
    write(root/'manifest.json', dict(label=LABEL, grant='A/B testing authorized',
        request='Benchmark a few solutions with progressive envelope tightening; before/after volume and time.',
        scope='Four existing native one-helix HC/square cases, bends60/80, azimuth0, both polarities represented. Geometry of seam fit atoms only; topology, sequence, fixed atoms unchanged.',
        library_manifest_sha256=sha(library_root()/'manifest.json'), platform=platform.platform(),
        cases=CASES, inputs={p.name:sha(p) for p in (root/'inputs').iterdir()},
        code={str(p):sha(p) for p in sources},
        parameters=dict(stages=[.25, .5, .75], weight=10., maxiter=maxiter, ftol=1e-12, gtol=1e-7,
                        envelope_tolerance_nm=.002, random_restarts=0),
        volume_definition='World-frame bounding box of atom spheres for both reciprocal seams plus four terminal residues. Native inputs share XY lattice/azimuth0 frame. Includes empty space; not molecular excluded volume. Fixed atoms give a lower bound for this box only.',
        recipe=['Replay every native input history; cold-result-cache pipeline builds baseline, validates both strands and full model; no runtime model cache.',
                'Build one closure component from the paired seam and terminal residues, with the entire remaining model as fixed environment.',
                'Ordinary objective control:manifest maxiter from baseline; direct:75% contraction of box faces toward fixed-atom floor; progressive:25/50/75%, each from previous best passing geometry.',
                'Add weight10 squared atom-sphere box excess and analytic gradient to unchanged native objective. No topology/insert-count edits, no random restarts.',
                'Audit every trial including rejected ones; accept only passing smaller-volume candidates. Record target attainment separately from improvement.',
                'Save current/candidate coordinates, exact defect atom IDs and full atom metadata; repeat independently using --replay with1e-8nm tolerance.'],
        limits='No global minimum claim, no interpolation test, no neighboring-helix transfer test. Current severe-contact gate is not an all-atom van der Waals nonoverlap certificate.'))


def local_problem(model, ids, lower, upper, weight):
    remap = {s:i for i,s in enumerate(ids)}
    local = AtomisticModel([replace(model.atoms[s], serial=i) for i,s in enumerate(ids)],
                          [(remap[a],remap[b]) for a,b in model.bonds if a in remap and b in remap])
    outside = np.array(sorted(set(range(len(model.atoms)))-set(ids)))
    radii = np.array([VDW_RADIUS.get(a.element, DEFAULT_VDW_RADIUS) for a in local.atoms])
    return EnvelopeClosure(local, environment=coordinates(model)[outside], lower=lower, upper=upper,
                           radii=radii, weight=weight)


def run(root, replay):
    manifest = json.loads((root/'manifest.json').read_text())
    from backend.library.corner_preview_library import library_root
    assert sha(library_root()/'manifest.json')==manifest['library_manifest_sha256']
    for p,digest in manifest['code'].items():
        assert sha(p)==digest, p
    for p,digest in manifest['inputs'].items():
        assert sha(root/'inputs'/p)==digest, p
    rows=[];arrays={}
    for short in CASES:
        name=short+'-bp0-d0.000000000';case=root/short
        case.mkdir(exist_ok=True)
        design=load_input(root/'inputs'/(name+'.json.gz')); before=design.model_dump_json()
        angle=int(short.split('-a')[-1]);captured={};clear()
        started=perf_counter()
        with patch('backend.library.corner_runtime_store.validated_model', return_value=None):
            result=pipeline(design,angle,lambda _:None,
                on_validated=lambda model,verdict,provenance:captured.update(model=model,verdict=verdict),preview=False)
        baseline_ms=1000*(perf_counter()-started)
        assert result['status']=='verified',result
        baseline=captured['model'];verdict=captured['verdict'];assert len(verdict['templates'])==1
        ids=verdict['templates'][0]['atom_serials'];xyz=coordinates(baseline)
        probe=local_problem(baseline,ids,[-1e9]*3,[1e9]*3,0.)
        movable_global=np.array([ids[i] for i in probe.movable]);fixed=np.ones(len(xyz),bool);fixed[movable_global]=False
        local_fixed=np.ones(len(ids),bool);local_fixed[probe.movable]=False
        initial=envelope(xyz[ids],probe.radii)
        floor=envelope(xyz[np.asarray(ids)[local_fixed]],probe.radii[local_fixed])
        lower,upper=np.array(initial['lower']),np.array(initial['upper'])
        flo,fhi=np.array(floor['lower']),np.array(floor['upper'])
        arrays[short+'-before']=xyz
        if not replay:
            (case/'before-atoms.json.gz').write_bytes(gzip.compress(json.dumps(dict(label=LABEL,
                atoms=[asdict(a) for a in baseline.atoms],bonds=baseline.bonds)).encode(),mtime=0))
        write(case/('replay-baseline-audit.json' if replay else 'baseline-audit.json'),verdict)
        trials=[]
        # Warm the extra objective once; compile/import overhead is reported apart.
        warm=local_problem(baseline,ids,lower,upper,10.)
        t=perf_counter();warm.objective(warm.x0);warm_ms=1000*(perf_counter()-t)
        # Validate the additional pose gradient against independent finite differences.
        x=warm.x0.copy();test=local_problem(baseline,ids,lower+.03,upper-.03,10.)
        _,gradient=test.objective(x)
        for i in np.linspace(0,len(x)-1,12,dtype=int):
            plus=x.copy();minus=x.copy();plus[i]+=1e-6;minus[i]-=1e-6
            numeric=(test.objective(plus)[0]-test.objective(minus)[0])/2e-6
            np.testing.assert_allclose(gradient[i],numeric,rtol=2e-4,atol=2e-5)
        methods={}
        for method,stages,weight in [('control',[0.],0.),('direct',[.75],10.),('progressive',[.25,.5,.75],10.)]:
            current=baseline;best_volume=initial['volume_nm3'];method_start=perf_counter();accepted=0
            fitting_ms=0.;audit_ms=0.
            for stage,alpha in enumerate(stages):
                lo=(1-alpha)*lower+alpha*flo;hi=(1-alpha)*upper+alpha*fhi
                t=perf_counter();problem=local_problem(current,ids,lo,hi,weight)
                solution=minimize(problem.objective,problem.x0,jac=True,method='L-BFGS-B',
                                  options=dict(maxiter=manifest['parameters']['maxiter'],ftol=1e-12,gtol=1e-7))
                new_xyz,_=problem.coordinates(solution.x);candidate=deepcopy(current)
                for serial,point in zip(ids,new_xyz):
                    candidate.atoms[serial].x,candidate.atoms[serial].y,candidate.atoms[serial].z=map(float,point)
                fit_ms=1000*(perf_counter()-t);fitting_ms+=fit_ms
                cxyz=coordinates(candidate)
                np.testing.assert_array_equal(cxyz[fixed],xyz[fixed]);assert candidate.bonds==baseline.bonds
                t=perf_counter();check=audit(design,candidate);check_ms=1000*(perf_counter()-t);audit_ms+=check_ms
                measured=envelope(new_xyz,problem.radii)
                excess=float(max(0.,np.max(lo-np.array(measured['lower'])),np.max(np.array(measured['upper'])-hi)))
                accept=bool(check['passed'] and measured['volume_nm3']<best_volume)
                tag=f'{method}-{stage}';arrays[short+'-'+tag]=cxyz
                row=dict(method=method,stage=stage,contraction_fraction=alpha,weight=weight,
                    fit_ms=fit_ms,audit_ms=check_ms,iterations=int(solution.nit),evaluations=int(solution.nfev),
                    optimizer_converged=bool(solution.success),optimizer_message=str(solution.message),
                    passed=bool(check['passed']),accepted=accept,volume_nm3=measured['volume_nm3'],
                    target_volume_nm3=float(np.prod(hi-lo)),max_envelope_excess_nm=excess,target_met=excess<=.002,
                    clashes=len(check['whole']['clashes']),piercings=len(check['whole']['piercings']))
                trials.append(row)
                write(case/(('replay-' if replay else '')+tag+'-audit.json'),check)
                if accept:
                    current=candidate;best_volume=measured['volume_nm3'];accepted+=1
            elapsed=1000*(perf_counter()-method_start)
            methods[method]=dict(volume_nm3=best_volume,reduction_percent=100*(1-best_volume/initial['volume_nm3']),
                fit_ms=fitting_ms,audit_ms=audit_ms,total_ms=elapsed,accepted_steps=accepted)
            arrays[short+'-'+method+'-accepted']=coordinates(current)
        assert design.model_dump_json()==before
        row=dict(case=short,baseline_ms=baseline_ms,baseline_timings=result['timings'],objective_warmup_ms=warm_ms,
                 before=initial,fixed_atom_floor=floor,methods=methods,trials=trials,
                 baseline_passed=True,gradient_checked=True,fixed_atoms_exact=True)
        rows.append(row);write(case/('replay-report.json' if replay else 'report.json'),row)
        print(json.dumps(dict(case=short,before=initial['volume_nm3'],baseline_ms=baseline_ms,methods=methods)),flush=True)
        write(root/('replay-progress.json' if replay else 'progress.json'),dict(rows=rows))
    report=dict(label=LABEL,rows=rows)
    if replay:
        old=json.loads((root/'report.json').read_text())
        with np.load(root/'coordinates.npz',allow_pickle=False) as saved:
            assert set(saved.files)==set(arrays)
            delta=max(float(np.max(np.abs(saved[k]-v))) for k,v in arrays.items())
            for k,v in arrays.items():np.testing.assert_allclose(v,saved[k],rtol=0,atol=1e-8)
        for a,b in zip(rows,old['rows']):
            assert a['before']==b['before']
            for x,y in zip(a['trials'],b['trials']):
                assert {k:v for k,v in x.items() if not k.endswith('_ms')}=={k:v for k,v in y.items() if not k.endswith('_ms')}
        report.update(verified=True,max_replay_delta_nm=delta)
    else:
        np.savez_compressed(root/'coordinates.npz',**arrays)
    write(root/('replay.json' if replay else 'report.json'),report)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-envelope-benchmark'))
    p.add_argument('--replay',action='store_true')
    p.add_argument('--maxiter',type=int,default=2000);args=p.parse_args()
    if not args.replay:prepare(args.root,args.maxiter)
    run(args.root,args.replay)


if __name__=='__main__':main()
