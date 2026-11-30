"""Deterministic isolated multistart repair; fixed duplex rings never move."""
from dataclasses import replace

import numpy as np
from scipy.optimize import minimize


def repair(source,model,*,attempts=24):
    from backend.core.atomistic import AtomisticModel
    from backend.core.corner_seam_placement import corner_insert_links,_closure_components
    from backend.core.corner_seam_closure import ComponentClosure
    from backend.core.ring_piercing import piercing_report
    from experiments.corner_lookup import lookup_screen
    links=corner_insert_links(source)
    components=_closure_components(model,links)
    events=[];rng=np.random.default_rng(8512026)
    for sweep in range(3):
        report=piercing_report(source,model=model,max_report=100)
        if not report['n_pierced']:
            break
        implicated={c for hit in report['pierced'] for c in hit['crossover_ids'] if c}
        progress=False
        for link,(ids,bonds,mask) in zip(links,components):
            if link.id not in implicated:
                continue
            xyz=np.array([(a.x,a.y,a.z) for a in model.atoms])
            local=AtomisticModel(atoms=[replace(model.atoms[s],serial=i) for i,s in enumerate(ids)],bonds=bonds)
            problem=ComponentClosure(local,environment=xyz[mask])
            best=None
            for attempt in range(attempts):
                x=problem.x0.copy()
                if attempt:
                    poses=x[:problem.variable_start].reshape(-1,6)
                    poses[:,:3]=rng.normal(0,.15 if attempt<12 else .3,poses[:,:3].shape)
                    poses[:,3:]=rng.normal(0,.6 if attempt<12 else 1.2,poses[:,3:].shape)
                result=minimize(problem.objective,x,jac=True,method='L-BFGS-B',
                                options={'maxiter':800,'ftol':1e-12,'gtol':1e-7})
                positions,_=problem.coordinates(result.x)
                for serial,point in zip(ids,positions):
                    model.atoms[serial].x,model.atoms[serial].y,model.atoms[serial].z=map(float,point)
                screen=lookup_screen(source,model)
                hits=piercing_report(source,model=model,max_report=100)
                # The other flagged seam may still be present. Never introduce
                # bond or contact failures in exchange for fewer piercings.
                acceptable=(screen['backbone_bonds_pass'] and screen['bridge_angles_pass']
                            and not screen['severe_contact_found'])
                count=hits['n_pierced']
                event={'sweep':sweep,'link_index':list(links).index(link),'attempt':attempt,
                       'iterations':int(result.nit),'objective':float(result.fun),
                       'piercings':count,'screen':screen}
                events.append(event)
                if acceptable and count<report['n_pierced']:
                    best=positions;progress=True
                    break
            if best is None:
                best=xyz[ids]
            for serial,point in zip(ids,best):
                model.atoms[serial].x,model.atoms[serial].y,model.atoms[serial].z=map(float,point)
            if best is not None and progress:
                break
        if not progress:
            break
    return model,events
