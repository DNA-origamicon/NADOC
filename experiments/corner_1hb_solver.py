"""Isolated 1HB direct compaction with explicit piercing admission gates."""
from dataclasses import replace
from time import perf_counter
from unittest.mock import patch

import numpy as np
from scipy.optimize import minimize

from backend.core.atomistic import AtomisticModel, build_atomistic_model, VDW_RADIUS, DEFAULT_VDW_RADIUS
from experiments.corner_endpoint_templates import NativeEndpointIndex
from experiments.corner_lookup import fit_atoms, lookup_screen
from experiments.corner_per_helix_package import canonical_coordinates
from experiments.corner_envelope import EnvelopeClosure, envelope
from scripts.benchmark_corner_warm_start import coordinates, screen, clear


class ReferenceIndex(NativeEndpointIndex):
    """Index the two explicit native ligations, without pretending they are Corner features."""
    def __init__(self,design,model):
        super().__init__(design,model)
        if len(design.helices)!=2 or len(design.forced_ligations)!=2:
            raise ValueError('Canonical input must have two arms and two reciprocal links')
        self.links=tuple(design.forced_ligations)
        self.pairs={tuple(h.id for h in design.helices):list(self.links)}


def passed(verdict):
    """Never accept optimizer success or a low objective as geometric validity."""
    return bool(verdict['strict']['passed'] and not verdict['whole']['clashes']
                and not verdict['whole']['piercings'] and not verdict['isolated']['clashes']
                and not verdict['isolated']['piercings'])


def subset(model,ids):
    remap={s:i for i,s in enumerate(ids)}
    return AtomisticModel([replace(model.atoms[s],serial=i) for i,s in enumerate(ids)],
                         [(remap[a],remap[b]) for a,b in model.bonds if a in remap and b in remap])


def check(design,model,ids):
    from backend.core.corner_seam_clashes import find_clashes
    # Existing exact native-order accelerator; scoped to this isolated worker.
    with patch('backend.core.atomistic_validation._find_clashes',find_clashes):
        strict=lookup_screen(design,model)
    verdict=dict(strict=strict,whole=screen(model),isolated=screen(subset(model,ids)))
    verdict['passed']=passed(verdict)
    return verdict


def candidate_copy(parent,ids):
    atoms=list(parent.atoms)
    for i in ids:atoms[i]=replace(atoms[i])
    return AtomisticModel(atoms,list(parent.bonds),list(parent.warnings))


def solve(design,*,seed=20261203,compact_iterations=200,repair_iterations=400,starts=3):
    started=perf_counter();original=design.model_dump_json();clear()
    model=build_atomistic_model(design)
    index=ReferenceIndex(design,model);pair=next(iter(index.pairs))
    anchor=index.candidates(pair,max_retreat=0)[0];fit_keys,fit_ids=fit_atoms(index,pair,anchor,model)
    ids=sorted(set(fit_ids)|{a.serial for a in model.atoms
        if any((a.helix_id,a.bp_index,a.direction)==(getattr(link,role+'_helix_id'),getattr(link,role+'_bp'),getattr(link,role+'_direction').value)
               for link in index.links for role in ('three_prime','five_prime'))})
    local=subset(model,ids);radii=np.array([VDW_RADIUS.get(a.element,DEFAULT_VDW_RADIUS) for a in local.atoms])
    outside=sorted(set(range(len(model.atoms)))-set(ids));environment=coordinates(model)[outside]
    def problem_for(parent,lo,hi,weight):
        return EnvelopeClosure(subset(parent,ids),environment=environment,lower=lo,upper=hi,radii=radii,weight=weight)
    probe=problem_for(model,[-1e6]*3,[1e6]*3,0.)
    moving={ids[i] for i in probe.movable};fixed=sorted(set(range(len(model.atoms)))-moving)
    original_xyz=coordinates(model);baseline=check(design,model,ids)
    local_fixed=sorted(set(range(len(ids)))-set(probe.movable))
    floor=envelope(original_xyz[np.asarray(ids)[local_fixed]],radii[local_fixed])
    best=model if baseline['passed'] else None
    best_volume=envelope(original_xyz[ids],radii)['volume_nm3'] if best is not None else float('inf')
    records=[];arrays={'native_local':original_xyz[ids]};rng=np.random.default_rng(seed)

    def evaluate(problem,x,tag,parent):
        nonlocal best,best_volume
        xyz,_=problem.coordinates(x);candidate=candidate_copy(parent,ids)
        for s,point in zip(ids,xyz):
            candidate.atoms[s].x,candidate.atoms[s].y,candidate.atoms[s].z=map(float,point)
        np.testing.assert_array_equal(coordinates(candidate)[fixed],original_xyz[fixed])
        assert candidate.bonds==model.bonds
        verdict=check(design,candidate,ids);box=envelope(xyz,radii);volume=box['volume_nm3']
        excess=float(max(0.,np.max(problem.lower-np.array(box['lower'])),np.max(np.array(box['upper'])-problem.upper)))
        accepted=bool(passed(verdict) and volume<best_volume)
        if accepted:best=candidate;best_volume=volume
        arrays[tag]=xyz
        records.append(dict(tag=tag,volume_nm3=volume,box=box,max_envelope_excess_nm=excess,
                            target_lower_nm=problem.lower.tolist(),target_upper_nm=problem.upper.tolist(),
                            accepted=accepted,audit=verdict))
        return candidate,verdict

    for attempt in range(starts):
        parent=best if best is not None else model
        initial_box=envelope(coordinates(parent)[ids],radii)
        lo=.25*np.array(initial_box['lower'])+.75*np.array(floor['lower'])
        hi=.25*np.array(initial_box['upper'])+.75*np.array(floor['upper'])
        problem=problem_for(parent,lo,hi,10.)
        x=problem.x0.copy()
        if attempt and best is None:
            poses=x[:problem.variable_start].reshape(-1,6)
            poses[:,:3]=rng.normal(0,.15,poses[:,:3].shape)
            poses[:,3:]=rng.normal(0,.6,poses[:,3:].shape)
        steps=0
        def checkpoint(value):
            nonlocal steps
            steps+=1
            if steps%50==0:evaluate(problem,value,f'compact-{attempt}-step-{steps}',parent)
        result=minimize(problem.objective,x,jac=True,method='L-BFGS-B',callback=checkpoint,
                        options=dict(maxiter=compact_iterations,ftol=1e-12,gtol=1e-7))
        evaluate(problem,result.x,f'compact-{attempt}-final',parent)
        if best is not None:break
        # Separate geometry repair; every result still passes the piercing gate.
        repair=problem_for(parent,[-1e6]*3,[1e6]*3,0.)
        result=minimize(repair.objective,result.x,jac=True,method='L-BFGS-B',
                        options=dict(maxiter=repair_iterations,ftol=1e-12,gtol=1e-7))
        evaluate(repair,result.x,f'repair-{attempt}',parent)
        # A passing repair receives a compact attempt on the next iteration.
    assert design.model_dump_json()==original
    report=dict(status='solved' if best is not None else 'unresolved',baseline=baseline,trials=records,
                local_atom_serials=ids,movable_atom_serials=sorted(moving),fixed_atoms_exact=True,
                fixed_atom_floor_nm3=floor['volume_nm3'],volume_nm3=best_volume if best is not None else None,
                seconds=perf_counter()-started,seed=seed)
    if best is not None:
        verdict=check(design,best,ids);assert passed(verdict)
        arrays['accepted_local']=coordinates(best)[ids]
        arrays['anchor']=anchor.xyz;arrays['fit']=coordinates(best)[fit_ids]
        arrays['canonical_anchor'],arrays['canonical_fit']=canonical_coordinates(anchor,arrays['fit'])
        report.update(final_audit=verdict,anchor_keys=anchor.keys,fit_keys=fit_keys,fit_atom_serials=fit_ids)
    return report,arrays
