"""Disposable implementation of the public Review Corner Placement command.

Only launched in a fresh subprocess by corner_fit_review.record_review. The
candidate providers never enter a running editor, export or simulation process.
"""
from contextlib import ExitStack
from dataclasses import asdict
import json
import sys
from time import perf_counter
from unittest.mock import patch

import numpy as np


def evaluate(source, command):
    from backend.api.part_proof_commands import dependencies, execute
    from backend.core.part_history_contract import assess_part_history
    proof = assess_part_history(source, execute=execute, dependencies=dependencies)
    if proof['status'] != 'verified':
        raise ValueError(f'AGENT_PROCESS_REQUIRED: native source must independently replay: {proof}')
    from backend.core.atomistic import build_atomistic_model
    from backend.core import corner_seam_bridge_math as bridges, corner_seam_closure as closure
    from backend.core.corner_seam_placement import corner_insert_links
    from backend.core.corner_seam_cache import clear_fit_cache
    from backend.core.corner_seam_projection import clear_projection_cache
    from backend.core.atomistic_cache import clear_atomistic_cache
    from experiments.corner_fast_fit import fit_bridge, fit_component
    if not corner_insert_links(source):
        raise ValueError('The source has no recorded Corner inserts to review.')
    if source.atomistic_reference is not None:
        raise ValueError('Review the native Corner without an attached physical reference.')
    source_before = source.model_dump_json()
    events = []

    def reset():
        clear_fit_cache()
        clear_projection_cache()
        clear_atomistic_cache()

    original_bridge = bridges.minimize_bridge
    def bridge(atoms, src, dst):
        def xyz(i):
            a = atoms[i]
            return np.array([a.x, a.y, a.z])
        a, b = xyz(src["C3'"]), xyz(dst["C5'"])
        try:
            result = fit_bridge(a, b, xyz(src["C4'"]) - a)
        except ValueError:
            original_bridge(atoms, src, dst)
            events.append({'stage': 'bridge', 'fallback': 'degenerate-frame'})
            return
        positions = result.x.reshape(3, 3)
        delta = positions[1] - xyz(dst['P'])
        for i, point in zip([src["O3'"], dst['P'], dst["O5'"]], positions):
            atoms[i].x, atoms[i].y, atoms[i].z = map(float, point)
        for name in ('OP1', 'OP2'):
            if name in dst:
                point = xyz(dst[name]) + delta
                atoms[dst[name]].x, atoms[dst[name]].y, atoms[dst[name]].z = map(float, point)
        events.append({'stage': 'bridge', 'iterations': result.nit, 'objective': float(result.fun)})

    def close(model, *, max_iterations=400, environment=None):
        if max_iterations != 400:
            raise ValueError('Unknown closure budget in versioned candidate')
        problem = closure.ComponentClosure(model, environment=environment)
        result, report = fit_component(problem)
        xyz, _ = problem.coordinates(result.x)
        for atom, position in zip(model.atoms, xyz):
            atom.x, atom.y, atom.z = map(float, position)
        events.append({'stage': 'closure', **report})
        return report

    reset()
    started = perf_counter()
    current = build_atomistic_model(source)
    current_seconds = perf_counter() - started
    reset()
    started = perf_counter()
    if command.profile == 'repair-piercing-v1':
        from copy import deepcopy
        from experiments.corner_lookup_repair import repair
        candidate, repair_events = repair(source, deepcopy(current))
        events.extend({'stage':'ring-repair', **event} for event in repair_events)
    elif command.profile == 'exact-lookup-v1':
        from experiments.corner_lookup import Lookup
        lookup = Lookup()
        candidate = lookup.build(source)
        events.append({'stage': 'exact-lookup', 'matches': lookup.events, 'inputs': lookup.input_hashes})
    else:
        with ExitStack() as stack:
            stack.enter_context(patch.object(bridges, 'minimize_bridge', bridge))
            if command.profile != 'nonplanar-seed-v1':
                stack.enter_context(patch.object(closure, 'close_component', close))
            candidate = build_atomistic_model(source)
    candidate_seconds = perf_counter() - started
    if command.profile == 'screened-closure-v1':
        from experiments.corner_fast_fit import whole_model_screen
        started = perf_counter()
        screen = whole_model_screen(source, candidate)
        candidate_seconds += perf_counter() - started
        events.append({'stage': 'whole-model-veto', **screen})
        if not screen['passed']:
            candidate = current
            # Charge the approved build even though this A/B command already owns it.
            candidate_seconds += current_seconds
    reset()
    if source.model_dump_json() != source_before:
        raise ValueError('AGENT_PROCESS_REQUIRED: candidate changed its authored source')
    assert current.bonds == candidate.bonds
    assert len(current.atoms) == len(candidate.atoms)
    for a, b in zip(current.atoms, candidate.atoms):
        assert {k:v for k,v in asdict(a).items() if k not in {'x','y','z'}} == {
            k:v for k,v in asdict(b).items() if k not in {'x','y','z'}}
        if not a.crossover_id and a.name not in {"O3'", 'P', 'OP1', 'OP2', "O5'"}:
            assert (a.x, a.y, a.z) == (b.x, b.y, b.z)
    evidence = pack(source, current, candidate, proof, events,
                {'current_atom_build_seconds': current_seconds,
                 'candidate_atom_build_seconds': candidate_seconds,
                 'scope': 'posed atom build only; candidate follows baseline in the same worker and is NOT a cold-start measurement; excludes source proof, second view, transport and rendering'})
    if command.profile == 'repair-piercing-v1':
        from experiments.corner_endpoint_templates import NativeEndpointIndex
        from experiments.corner_lookup import fit_atoms, lookup_screen
        evidence['table_screen'] = lookup_screen(source, candidate)
        evidence['lookup_templates'] = []
        if evidence['table_screen']['passed']:
            index = NativeEndpointIndex(source, candidate)
            for pair in index.pairs:
                anchor = index.candidates(pair, max_retreat=0)[0]
                keys, ids = fit_atoms(index, pair, anchor, candidate)
                evidence['lookup_templates'].append({
                    'labels': [index.labels[h] for h in pair],
                    'anchor_keys': anchor.keys, 'anchors': anchor.xyz.tolist(),
                    'fit_keys': keys, 'xyz': [[candidate.atoms[i].x, candidate.atoms[i].y,
                                            candidate.atoms[i].z] for i in ids],
                })
    return evidence


def construction_labels(source):
    """Readable labels alongside the retained complete native command inputs."""
    counts, rows = {}, []
    for i, entry in enumerate(source.feature_log, 1):
        kind = getattr(entry, 'op_kind', entry.feature_type)
        tool = {'bundle-create': 'Extrude', 'cluster_create': 'Make Cluster',
                'corner': 'Corner', 'bevel': 'Bevel', 'linear-pattern': 'Linear Pattern'}.get(kind)
        if tool is None:
            raise ValueError(f'AGENT_PROCESS_REQUIRED: no readable review label for {kind}')
        counts[tool] = counts.get(tool, 0) + 1
        inputs = (entry.params if hasattr(entry, 'params') else
                  {'selected_helices': entry.cluster_snapshot.helix_ids})
        rows.append(f'F{i}: {tool} {counts[tool]} — ' + json.dumps(inputs, sort_keys=True))
    return rows


def pack(source, current, candidate, proof, events, timing):
    from backend.core.atomistic import atomistic_to_json
    from backend.core.atomistic_validation import _find_clashes, CLASH_NM
    from backend.core.corner_seam_placement import corner_insert_links
    from backend.core.molecular_placement_audit import _bond_metrics, _defect_serials
    from backend.core.ring_piercing import piercing_report
    from experiments.corner_review_projection import full_model
    points = {side: np.array([[a.x, a.y, a.z] for a in model.atoms])
              for side, model in [('current', current), ('candidate', candidate)]}
    if not all(np.isfinite(v).all() for v in points.values()):
        raise ValueError('Nonfinite atoms prevent a complete review; no artifact published.')
    delta = np.linalg.norm(points['candidate'] - points['current'], axis=1)
    affected = np.flatnonzero(delta > 1e-9).tolist()
    bundle = {'schema': 'nadoc.corner-fit-review.v1', 'label': 'Corner — faster placement evaluation',
        'read_only': True, 'nucleotides': [], 'current_design': source.model_dump(mode='json'),
        'candidate_design': source.model_dump(mode='json'), 'source_proof': proof,
        'review_notice': 'Current: approved Corner placement. Candidate: deterministic non-planar bridge seeds with analytic gradients, and the selected closure policy. The candidate is unapproved and cannot be exported or simulated.',
        'review_detail': 'The complete native source construction is unchanged. Compare all junction bonds, contacts and ring penetrations; local fitting thresholds are not a NAMD-readiness certificate.',
        'construction': construction_labels(source),
        'affected_atom_serials': affected, 'defect_atom_serials': {}, 'junctions': [],
        'displacement': {'n_displaced': len(affected), 'max_nm': float(delta.max()),
            'vectors': [{'serial': i, 'from': points['current'][i].tolist(), 'to': points['candidate'][i].tolist()} for i in affected]},
        'timing': timing, 'evaluation_events': events, 'phase_summary': {'cases': []},
        'limitations': ['Candidate only; no NAMD minimization or equilibration has been run.',
            'No full helical-phase qualification is implied by a single-source review.',
            'The proposed local screen uses 0.10–0.20 nm bridge bonds, 20° angle deviation and the existing 0.08 nm severe-contact threshold.',
            'Whole-model ring piercings and contacts are measured independently after all seam updates.',
            'The review feature log is separate from and retains the complete source part history.']}
    labels = {h.id: h.label if h.label is not None else i for i, h in enumerate(source.helices)}
    flexible = {"O3'", 'P', 'OP1', 'OP2', "O5'"}
    for side, model in [('current', current), ('candidate', candidate)]:
        xyz = points[side]
        lengths = [float(np.linalg.norm(xyz[i]-xyz[j])) for i,j in model.bonds
                   if {model.atoms[i].name, model.atoms[j].name} & flexible]
        clashes = _find_clashes(xyz, np.ones(len(xyz), dtype=bool), model.bonds, CLASH_NM, 100000)
        diag = {'piercing': piercing_report(source, model=model, max_report=100000),
            'bonds': _bond_metrics(model, xyz), 'clashes': clashes,
            'n_clashes': len(clashes), 'clash_threshold_nm': CLASH_NM,
            'max_junction_covalent_nm': max(lengths)}
        bundle[side] = {**atomistic_to_json(model), 'diagnostics': diag,
                        'nucleotides': [], 'full_model': full_model(model)}
        bundle['defect_atom_serials'][side] = _defect_serials(diag)
    for link in corner_insert_links(source):
        endpoints = {(getattr(link, end+'_helix_id'), getattr(link, end+'_bp'),
                      getattr(link, end+'_direction').value) for end in ('three_prime','five_prime')}
        ids = {a.serial for a in current.atoms if a.crossover_id == link.id or
               (not a.crossover_id and (a.helix_id,a.bp_index,a.direction) in endpoints)}
        row = {'label': f'Helix {labels[link.three_prime_helix_id]}:{link.three_prime_bp} → helix {labels[link.five_prime_helix_id]}:{link.five_prime_bp}',
            'insert_bases': len(link.extra_bases), 'atom_serials': sorted(ids),
            'max_displacement_nm': float(delta[list(ids)].max())}
        for side, model in [('current', current), ('candidate', candidate)]:
            diag = bundle[side]['diagnostics']
            lengths = [float(np.linalg.norm(points[side][i]-points[side][j])) for i,j in model.bonds
                if (i in ids or j in ids) and {model.atoms[i].name,model.atoms[j].name} & flexible]
            row[side] = {'max_covalent_nm': max(lengths),
                'clashes': sum(bool(ids.intersection(h['serials'])) for h in diag['clashes']),
                'piercings': sum(bool(ids.intersection([*h['bond_serials'], *h['ring_serials']])) for h in diag['piercing']['pierced'])}
        bundle['junctions'].append(row)
    return bundle


def main():
    from backend.api.corner_fit_review import ReviewCommand
    from backend.core.models import Design
    try:
        raw = sys.stdin.buffer.read(16 * 1024**2 + 1)
        if len(raw) > 16 * 1024**2:
            raise ValueError('Review input too large')
        request = json.loads(raw)
        value = evaluate(Design.model_validate(request['source']), ReviewCommand.model_validate(request['command']))
        encoded = json.dumps(value, allow_nan=False, separators=(',', ':'))
        if len(encoded) > 256 * 1024**2:
            raise ValueError('Review output too large')
        print(encoded)
    except Exception as error:
        print(json.dumps({'error': str(error)}))


if __name__ == '__main__':
    main()
