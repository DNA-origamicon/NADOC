"""Bounded, deterministic Corner repair. Diagnostic callers own persistence/replay.

Never changes topology, acceptance gates, or geometry outside selected fit atoms.
"""
from copy import deepcopy
from dataclasses import replace
from itertools import islice, product
from time import perf_counter

import numpy as np
from scipy.optimize import minimize

from backend.core.atomistic import AtomisticModel
from backend.core.corner_seam_closure import ComponentClosure
from experiments.corner_endpoint_templates import NativeEndpointIndex
from experiments.corner_lookup import fit_atoms
from scripts.benchmark_corner_warm_start import coordinates
from scripts.study_corner_angle_library import audit
from scripts.study_corner_repair_pilot import connected_groups, set_positions


def defect_graph(verdict, movable):
    hits = [*verdict['whole']['clashes'], *verdict['whole']['piercings']]
    edges, owners = [], []
    for hit in hits:
        ids = set(hit.get('serials', hit.get('bond_serials', []) + hit.get('ring_serials', [])))
        edges.append(hit['template_indices'])
        owners.append([i for i, selection in enumerate(movable) if ids & selection])
    # Chemical gate failures without contact/piercing events still need fitting.
    chemistry_failed = (not verdict['strict'].get('backbone_bonds_pass', True)
                        or not verdict['strict'].get('bridge_angles_pass', True))
    if chemistry_failed or (not verdict['strict']['passed'] and not hits):
        # Aggregate chemistry gates do not localize the offending seam: include
        # all fit regions, while preserving any truly unmovable contact veto.
        edges.append(list(range(len(movable))))
        owners.extend([[i] for i in range(len(movable))])
    nodes = sorted({i for edge in edges + owners for i in edge})
    return dict(nodes=nodes, interactions=edges, owners=owners,
                unmovable_defect=any(not owner for owner in owners))


def repair_scopes(graph, limit=4096):
    """Bound the combinatorial cover search; always retain the union fallback."""
    if graph['unmovable_defect'] or not graph['nodes']:
        return []
    nodes, owners = graph['nodes'], graph['owners']
    # Avoid traversing exponentially many rejected combinations before yielding.
    from itertools import combinations
    examined = 0
    first = None
    for size in range(1, len(nodes) + 1):
        for subset in combinations(nodes, size):
            examined += 1
            if all(set(subset) & set(edge) for edge in owners):
                first = list(subset)
                break
            if examined >= limit:
                break
        if first is not None or examined >= limit:
            break
    first = first or sorted({i for edge in owners for i in edge})
    return [first] if first == nodes else [first, nodes]


def quality(verdict):
    strict = verdict['strict']
    return (int(not strict.get('backbone_bonds_pass', False)) + int(not strict.get('bridge_angles_pass', False)),
            len(verdict['whole']['piercings']), len(verdict['whole']['clashes']))


def repair(design, baseline, lookup, budget, seed, record, *, initial_audit=None):
    """Return model and audit; record(name, row, changed_ids, xyz) persists ALL trials.

Stored alternatives precede joint fits. Rounds retain only strictly improving
states, and rederive the graph after each round. Exhaustion is a result, not pass.
"""
    original = design.model_dump_json()
    # Callers may pass the audit they just computed for this exact baseline.
    # Candidate/changed coordinates always receive a fresh full audit below.
    initial = audit(design, baseline) if initial_audit is None else initial_audit
    if initial['passed']:
        return baseline, dict(status='already-pass', initial=initial, final=initial, trials=0)
    index = NativeEndpointIndex(design, baseline)
    pairs = list(index.pairs)
    anchors = [index.candidates(pair, max_retreat=0)[0] for pair in pairs]
    fits = [fit_atoms(index, pair, anchor, baseline) for pair, anchor in zip(pairs, anchors)]
    movable = [set(ids) for _, ids in fits]
    base_xyz = coordinates(baseline)
    current, current_audit = baseline, initial
    count = 0
    rng = np.random.default_rng(seed)
    graphs = []
    accepted = None

    def evaluate(model, selected, params, method, elapsed, parent):
        nonlocal count
        count += 1
        allowed = sorted(set().union(*(movable[i] for i in selected)))
        xyz, parent_xyz = coordinates(model), coordinates(parent)
        mask = np.ones(len(xyz), dtype=bool); mask[allowed] = False
        np.testing.assert_array_equal(xyz[mask], parent_xyz[mask])
        assert model.bonds == baseline.bonds and len(model.atoms) == len(baseline.atoms)
        verdict = audit(design, model)
        changed = np.flatnonzero(np.any(xyz != base_xyz, axis=1))
        name = f'{count:04d}-{method}'
        row = dict(name=name, method=method, selected=selected, parameters=params,
                   audit=verdict, outside_selected_exact=True, allowed_atom_serials=allowed,
                   changed_atom_serials=changed.tolist(), max_displacement_nm=float(np.linalg.norm(xyz-base_xyz, axis=1).max()),
                   parent_coordinate_sha256=__import__('hashlib').sha256(parent_xyz.tobytes()).hexdigest())
        record(name, row, changed, xyz[changed], elapsed)
        return name, verdict

    for round_id in range(budget['rounds']):
        graph = defect_graph(current_audit, movable); graphs.append(graph)
        scopes = repair_scopes(graph)
        if not scopes:
            break
        parent = current
        best, best_audit = current, current_audit
        # Try replacements on the smallest covering set and then the full region.
        stored_count = 0
        for selected in scopes:
            alternatives = []
            for i in selected:
                matches = lookup.matches(anchors[i], fits[i][0]) if lookup else []
                alternatives.append([(entry, transform) for entry, transform in matches
                    if not np.array_equal(entry['xyz'] @ transform['rotation'] + transform['translation'], coordinates(parent)[fits[i][1]])])
            for choices in islice(product(*alternatives), max(0, budget['stored_trials']-stored_count)):
                stored_count += 1
                candidate = deepcopy(parent); start = perf_counter(); params = []
                for i, (entry, transform) in zip(selected, choices):
                    set_positions(candidate, fits[i][1], entry['xyz'] @ transform['rotation'] + transform['translation'])
                    params.append(dict(template_index=i, donor=entry['id'], rotation=transform['rotation'].tolist(),
                                       translation=transform['translation'].tolist(), residual_nm=transform['max_nm']))
                name, verdict = evaluate(candidate, selected, params, 'stored', perf_counter()-start, parent)
                if verdict['passed']:
                    current, current_audit, accepted = candidate, verdict, name
                    break
                if quality(verdict) < quality(best_audit):
                    best, best_audit = candidate, verdict
            if accepted or stored_count >= budget['stored_trials']:
                break
        if accepted:
            break
        # Each connected group couples complete reciprocal strands, with all
        # remaining whole-model atoms as fixed obstacles. Recheck the whole model.
        for level, selected in enumerate(scopes):
            groups = connected_groups(selected, graph['interactions'])
            for attempt in range(budget['starts']):
                candidate = deepcopy(parent); params = []; start = perf_counter()
                for group in groups:
                    ids = sorted(set().union(*(set(initial['templates'][i]['atom_serials']) for i in group)))
                    remap = {s:i for i,s in enumerate(ids)}
                    local = AtomisticModel([replace(candidate.atoms[s], serial=i) for i,s in enumerate(ids)],
                        [(remap[a],remap[b]) for a,b in candidate.bonds if a in remap and b in remap])
                    outside = sorted(set(range(len(candidate.atoms))) - set(ids))
                    problem = ComponentClosure(local, environment=coordinates(candidate)[outside])
                    assert {ids[i] for i in problem.movable} <= set().union(*(movable[i] for i in group))
                    x = problem.x0.copy()
                    if attempt:
                        poses = x[:problem.variable_start].reshape(-1,6)
                        poses[:,:3] = rng.normal(0,.15,poses[:,:3].shape)
                        poses[:,3:] = rng.normal(0,.6,poses[:,3:].shape)
                    solution = minimize(problem.objective, x, jac=True, method='L-BFGS-B',
                        options=dict(maxiter=budget['maxiter'], ftol=1e-12, gtol=1e-7))
                    xyz, _ = problem.coordinates(solution.x); set_positions(candidate, ids, xyz)
                    params.append(dict(group=group, round=round_id, scope=level, start=attempt,
                        initial_parameters=x.tolist(), final_parameters=solution.x.tolist(),
                        iterations=int(solution.nit), converged=bool(solution.success), message=str(solution.message), objective=float(solution.fun)))
                name, verdict = evaluate(candidate, selected, params, 'joint', perf_counter()-start, parent)
                if verdict['passed']:
                    current, current_audit, accepted = candidate, verdict, name
                    break
                if quality(verdict) < quality(best_audit):
                    best, best_audit = candidate, verdict
            if accepted:
                break
        if accepted:
            break
        if best is current:
            break
        current, current_audit = best, best_audit
    assert design.model_dump_json() == original
    return current, dict(status='pass' if current_audit['passed'] else 'unresolved',
        accepted_trial=accepted, initial=initial, final=current_audit, graphs=graphs, trials=count,
        reason=None if current_audit['passed'] else 'No passing geometry within bounded search; see graphs and trial audits.')
