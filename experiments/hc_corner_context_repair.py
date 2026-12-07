"""Scoped comparison of canonical starts and native multistart, never production."""
from dataclasses import replace
import time
import numpy as np
from scipy.optimize import minimize

from experiments.hc_corner_piercing_candidate import points, contacts


def hit_keys(hits):
    return {(tuple(sorted(h['bond_serials'])),tuple(sorted(h['ring_serials'])),h['ring_kind']) for h in hits}


def repair(design, baseline, *, provider=None, attempts=24, seed=8512026):
    from backend.core.atomistic import AtomisticModel
    from backend.core.corner_seam_placement import corner_insert_links,_closure_components
    from backend.core.corner_seam_closure import ComponentClosure
    from backend.core.ring_piercing import model_piercings
    start=time.perf_counter()
    model=AtomisticModel(atoms=[replace(a) for a in baseline.atoms],bonds=list(baseline.bonds))
    links=corner_insert_links(design);components=_closure_components(model,links)
    original=points(model);base_contacts=contacts(model);edges=np.asarray(model.bonds,dtype=int)
    base_lengths=np.linalg.norm(original[edges[:,0]]-original[edges[:,1]],axis=1)
    baseline_hits=model_piercings(model,max_report=100000)
    events=[];allowed=set();rng=np.random.default_rng(seed)
    for sweep in range(len(links)):
        hits=model_piercings(model,max_report=100000)
        if not hits: break
        current_hits=hit_keys(hits)
        implicated={model.atoms[i].crossover_id for hit in hits for i in hit['bond_serials']+hit['ring_serials']}
        progress=False
        for link,(ids,bonds,mask) in zip(links,components):
            if link.id not in implicated: continue
            xyz=points(model)
            local=AtomisticModel(atoms=[replace(model.atoms[s],serial=i) for i,s in enumerate(ids)],bonds=bonds)
            problem=ComponentClosure(local,environment=xyz[mask])
            movable={ids[i] for i in problem.movable};allowed.update(movable)
            starts=[(problem.x0.copy(),dict(kind='native'))]
            if provider is not None:
                starts += [(x,dict(kind='canonical',**receipt)) for x,receipt in provider.guesses(design,link,local,problem)]
            else:
                for attempt in range(1,attempts):
                    x=problem.x0.copy();poses=x[:problem.variable_start].reshape(-1,6)
                    poses[:,:3]=rng.normal(0,.15 if attempt<12 else .3,poses[:,:3].shape)
                    poses[:,3:]=rng.normal(0,.6 if attempt<12 else 1.2,poses[:,3:].shape)
                    starts.append((x,dict(kind='multistart',seed=seed,attempt=attempt)))
            for attempt,(x,origin) in enumerate(starts):
                trial_start=time.perf_counter()
                solved=minimize(problem.objective,x,jac=True,method='L-BFGS-B',
                    options={'maxiter':800,'ftol':1e-12,'gtol':1e-7})
                proposed,_=problem.coordinates(solved.x)
                for i,p in zip(ids,proposed): model.atoms[i].x,model.atoms[i].y,model.atoms[i].z=map(float,p)
                new=points(model);outside=sorted(set(range(len(new)))-allowed)
                fixed=bool(np.array_equal(new[outside],original[outside]))
                finite=bool(np.isfinite(new).all())
                lengths=np.linalg.norm(new[edges[:,0]]-new[edges[:,1]],axis=1)
                changed=np.isin(edges,list(movable)).any(axis=1)
                # Retain the native covalent envelope and do not worsen existing
                # outliers. No angle target or absolute-zero ordinary-contact gate.
                bond_pass=bool(np.all(lengths[changed]<=np.maximum(.2,base_lengths[changed])+1e-12)
                    and np.all(lengths[changed]>=np.minimum(.1,base_lengths[changed])-1e-12))
                new_hits=model_piercings(model,max_report=100000)
                added_rings=hit_keys(new_hits)-current_hits
                added_contacts=contacts(model)-base_contacts
                accepted=finite and fixed and bond_pass and not added_contacts and not added_rings and len(new_hits)<len(hits)
                events.append(dict(sweep=sweep,link=link.id,attempt=attempt,origin=origin,
                    iterations=int(solved.nit),converged=bool(solved.success),optimizer_message=str(solved.message),
                    objective=float(solved.fun),ring_hits=len(new_hits),new_ring_hits=len(added_rings),
                    fixed_atoms_exact=fixed,bonds_pass=bond_pass,new_atomic_contacts=len(added_contacts),
                    max_changed_bond_nm=float(lengths[changed].max(initial=0)),accepted=accepted,
                    seconds=time.perf_counter()-trial_start))
                if accepted: progress=True;break
                for i,p in enumerate(xyz): model.atoms[i].x,model.atoms[i].y,model.atoms[i].z=map(float,p)
            if progress: break
        if not progress: break
    outside=sorted(set(range(len(original)))-allowed)
    assert model.bonds==baseline.bonds and np.array_equal(points(model)[outside],original[outside])
    final_hits=model_piercings(model,max_report=100000)
    return model,dict(events=events,allowed_atoms=sorted(allowed),outside_exact=True,
        bonds_unchanged=True,baseline_ring_hits=len(baseline_hits),final_ring_hits=len(final_hits),
        new_ring_hits=len(hit_keys(final_hits)-hit_keys(baseline_hits)),
        new_atomic_contacts=len(contacts(model)-base_contacts),seconds=time.perf_counter()-start)
