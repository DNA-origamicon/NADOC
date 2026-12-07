"""Isolated multistart Corner repair with native movable membership.

No topology, chemistry, ordinary crossover geometry, detector threshold or
production default changes. Existing ordinary atom contacts are the baseline.
"""
from dataclasses import replace
import numpy as np
from scipy.optimize import minimize


def points(model):
    return np.asarray([(a.x,a.y,a.z) for a in model.atoms])


def contacts(model):
    from backend.core.corner_seam_clashes import find_clashes
    from backend.core.atomistic_validation import CLASH_NM
    xyz=points(model)
    return {tuple(sorted(hit['serials'])) for hit in
        find_clashes(xyz,np.isfinite(xyz).all(1),model.bonds,CLASH_NM,100000)}


def repair(design, baseline, *, attempts=24, seed=8512026):
    from backend.core.atomistic import AtomisticModel
    from backend.core.corner_seam_placement import corner_insert_links,_closure_components
    from backend.core.corner_seam_closure import ComponentClosure
    from backend.core.ring_piercing import model_piercings
    model=AtomisticModel(atoms=[replace(a) for a in baseline.atoms],bonds=list(baseline.bonds))
    links=corner_insert_links(design);components=_closure_components(model,links)
    original=points(model);base_contacts=contacts(model)
    edges=np.asarray(model.bonds,dtype=int)
    base_lengths=np.linalg.norm(original[edges[:,0]]-original[edges[:,1]],axis=1)
    events=[];allowed=set();rng=np.random.default_rng(seed)
    for sweep in range(3):
        hits=model_piercings(model,max_report=100000)
        if not hits: break
        implicated={model.atoms[i].crossover_id for hit in hits for i in hit['bond_serials']+hit['ring_serials']}
        progress=False
        for link,(ids,bonds,mask) in zip(links,components):
            if link.id not in implicated: continue
            xyz=points(model)
            local=AtomisticModel(atoms=[replace(model.atoms[s],serial=i) for i,s in enumerate(ids)],bonds=bonds)
            problem=ComponentClosure(local,environment=xyz[mask])
            movable={ids[i] for i in problem.movable};allowed.update(movable)
            for attempt in range(attempts):
                x=problem.x0.copy()
                if attempt:
                    poses=x[:problem.variable_start].reshape(-1,6)
                    poses[:,:3]=rng.normal(0,.15 if attempt<12 else .3,poses[:,:3].shape)
                    poses[:,3:]=rng.normal(0,.6 if attempt<12 else 1.2,poses[:,3:].shape)
                solved=minimize(problem.objective,x,jac=True,method='L-BFGS-B',
                    options={'maxiter':800,'ftol':1e-12,'gtol':1e-7})
                proposed,_=problem.coordinates(solved.x)
                for i,p in zip(ids,proposed): model.atoms[i].x,model.atoms[i].y,model.atoms[i].z=map(float,p)
                new=points(model)
                outside=sorted(set(range(len(new)))-allowed)
                fixed=bool(np.array_equal(new[outside],original[outside]))
                lengths=np.linalg.norm(new[edges[:,0]]-new[edges[:,1]],axis=1)
                changed=np.isin(edges,list(movable)).any(axis=1)
                # Existing native covalent envelope; no angle-quality gate and
                # no absolute rejection of accepted ordinary atomic contacts.
                bond_pass=bool(not ((lengths>.2)&(base_lengths<=.2)&changed).any()
                    and not ((lengths<.1)&(base_lengths>=.1)&changed).any())
                new_hits=model_piercings(model,max_report=100000)
                added_contacts=contacts(model)-base_contacts
                accepted=fixed and bond_pass and not added_contacts and len(new_hits)<len(hits)
                events.append(dict(sweep=sweep,link=link.id,attempt=attempt,seed=seed,
                    iterations=int(solved.nit),objective=float(solved.fun),ring_hits=len(new_hits),
                    fixed_atoms_exact=fixed,bonds_pass=bond_pass,new_atomic_contacts=len(added_contacts),
                    max_changed_bond_nm=float(lengths[changed].max(initial=0)),accepted=accepted))
                if accepted:
                    progress=True;break
                for i,p in enumerate(xyz): model.atoms[i].x,model.atoms[i].y,model.atoms[i].z=map(float,p)
            if progress: break
        if not progress: break
    assert model.bonds==baseline.bonds
    assert np.array_equal(points(model)[sorted(set(range(len(original)))-allowed)],
                          original[sorted(set(range(len(original)))-allowed)])
    return model,dict(events=events,allowed_atoms=sorted(allowed),outside_exact=True,
        bonds_unchanged=True,baseline_ring_hits=len(model_piercings(baseline,max_report=100000)),
        final_ring_hits=len(model_piercings(model,max_report=100000)))
