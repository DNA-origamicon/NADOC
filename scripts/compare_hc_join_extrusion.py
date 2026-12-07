"""Read-only Join history comparison with native recorded straight HC controls.

No alternate atom placements: each model uses the production builder. Controls
use ordinary Extrude, Autoscaffold and Autostaple commands, and are published to
temporary storage only after independent construction verification.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import tempfile

import numpy as np


def atom_key(a):
    return (a.helix_id, a.bp_index, str(a.direction), a.name)


def xyz(a):
    return np.array([a.x, a.y, a.z])


def unpose(a, design):
    from backend.core.deformation import _rot_from_quaternion
    p = xyz(a)
    for c in reversed(design.cluster_transforms):
        if a.helix_id in c.helix_ids:
            assert not c.domain_ids and not c.base_ids
            pivot = np.array(c.pivot)
            p = _rot_from_quaternion(*c.rotation).T @ (p-pivot-np.array(c.translation)) + pivot
    return p


def ordinary(model):
    return {atom_key(a): a for a in model.atoms
            if a.helix_id and not a.crossover_id and a.extra_base_k is None}


def build(design):
    from backend.core.atomistic import build_atomistic_model
    from scripts.benchmark_corner_warm_start import clear
    clear()
    return build_atomistic_model(design, _corner_runtime_cache=False)


def measure(design, model):
    from backend.core.deformation import deformed_helix_axes
    from scripts.benchmark_corner_warm_start import screen
    defects = screen(model)
    labels = {h.id: h.label if h.label is not None else i for i, h in enumerate(design.helices)}
    def describe(a):
        return dict(key=atom_key(a), helix=labels.get(a.helix_id), residue=a.residue,
                    xyz_nm=xyz(a).tolist(), unposed_nm=unpose(a, design).tolist())
    contacts = [dict(distance_nm=float(np.linalg.norm(xyz(model.atoms[c['serials'][0]])-
                                                    xyz(model.atoms[c['serials'][1]]))),
                     atoms=[describe(model.atoms[i]) for i in c['serials']]) for c in defects['clashes']]
    return dict(atoms=len(model.atoms), contacts=contacts, piercings=defects['piercings'],
                axes=deformed_helix_axes(design), crossovers=len(design.crossovers),
                helix_labels=labels)


def stats(values):
    a = np.array(values)
    return dict(n=len(a), max_nm=float(a.max()) if len(a) else None,
                rms_nm=float(np.sqrt(np.mean(a*a))) if len(a) else None,
                above_1e_8_nm=int(np.sum(a > 1e-8)))


def crossover_sites(design):
    return {(h.helix_id, h.index, h.strand.value) for x in design.crossovers for h in [x.half_a, x.half_b]}


def compare_existing(before, after, bm, am):
    from backend.core.junction_topology import crossover_connectors
    b, a = ordinary(bm), ordinary(am)
    sites = crossover_sites(before) & crossover_sites(after)
    common = b.keys() & a.keys()
    same = [k for k in common if b[k].residue == a[k].residue]
    distances = {k: float(np.linalg.norm(unpose(a[k], after)-unpose(b[k], before))) for k in same}
    existing = [v for k, v in distances.items() if k[:3] in sites]
    changed = sorted(((v, k) for k, v in distances.items() if v > 1e-8), reverse=True)
    junction_atoms = set()
    for c in crossover_connectors(after):
        junction_atoms.add((c.from_helix, c.from_bp, c.from_dir, "O3'"))
        junction_atoms.update((c.to_helix, c.to_bp, c.to_dir, n) for n in ['P', "O5'", 'OP1', 'OP2'])
    return dict(all_shared_atoms=stats(list(distances.values())),
                existing_crossover_endpoint_atoms=stats(existing),
                before_crossover_records=len(before.crossovers), after_crossover_records=len(after.crossovers),
                outside_join_linker_atoms=stats([v for k,v in distances.items() if k not in junction_atoms]),
                changed_atom_names=Counter(k[3] for _,k in changed),
                changes_outside_join_linker_atoms=[dict(key=k,distance_nm=v) for v,k in changed if k not in junction_atoms],
                crossover_sites_compared=len(sites),
                changed_sites=Counter(str(k[:3]) for _, k in changed),
                largest_changes=[dict(key=k, distance_nm=v) for v, k in changed[:20]])


def local_graph(model, design, keys):
    selected = {i for i,a in enumerate(model.atoms) if atom_key(a) in keys and not a.crossover_id}
    for _ in range(3):
        prior = set(selected)
        selected.update(j for i,j in model.bonds if i in prior)
        selected.update(i for i,j in model.bonds if j in prior)
    return dict(atoms=[dict(serial=i,key=atom_key(model.atoms[i]), residue=model.atoms[i].residue,
                           xyz_nm=unpose(model.atoms[i],design).tolist()) for i in sorted(selected)],
                bonds=[(i,j) for i,j in model.bonds if i in selected and j in selected])


def matching_local_control(source, cm, rows, scratch):
    """Reproduce the user's worst reciprocal pair in a fresh straight extrusion."""
    from backend.api import headless_build as hb, state
    from backend.api.crud import patch_strand, StrandPatchRequest
    from backend.core.atomistic import _atomistic_domain_bp_range
    from backend.core.models import Design, Direction, LatticeType
    from backend.core.part_history_proof import command_rows
    from scripts.agent_structure_guard import publish
    current = measure(source, cm)
    worst = min(current['contacts'], key=lambda c:c['distance_nm'])
    keys = {tuple(a['key']) for a in worst['atoms']}
    helices = {k[0] for k in keys}
    bps = {k[1] for k in keys}
    commands = [params for _,kind,params in rows if kind == 'crossover-place'
        and {params['half_a']['helix_id'],params['half_b']['helix_id']} == helices
        and params['half_a']['index'] in bps]
    assert len(commands) == 2
    sequence = {atom_key(a)[:3]:a.residue[-1] for a in cm.atoms if not a.crossover_id and a.extra_base_k is None}
    with hb.scratch_session():
        params = rows[1][2]
        hb.create_bundle(params['cells'], params['length_bp'], lattice=LatticeType.HONEYCOMB,
                         name='__e2e__HC2 straight matched crossover', ligate_adjacent=True)
        for params in commands:
            ha,hb_ = params['half_a'],params['half_b']
            hb.place_crossover((ha['helix_id'],ha['index'],Direction(ha['strand'])),
                (hb_['helix_id'],hb_['index'],Direction(hb_['strand'])),params['nick_bp_a'],params['nick_bp_b'])
        for strand in list(state.get_or_404().strands):
            positions = [(d.helix_id,bp,d.direction.value) for d in strand.domains
                         for bp in _atomistic_domain_bp_range(d,strand)]
            if not any(k[:3] in positions for k in keys):
                continue
            assert not strand.loops and not state.get_or_404().extensions
            seq = ''.join(sequence.get(k,'N') for k in positions)
            patch_strand(strand.id, StrandPatchRequest(sequence=seq))
        design,_ = state.copy_for_persist()
        dest = Path(scratch)/'matched.nadoc'
        proof = publish(design,dest)
        design = Design.model_validate_json(dest.read_bytes())
        model = build(design)
        a,b = ordinary(cm),ordinary(model)
        # Four whole nucleotides at the two reciprocal crossover endpoints.
        sites = {(p[h]['helix_id'],p[h]['index'],p[h]['strand']) for p in commands for h in ['half_a','half_b']}
        shared = [k for k in a.keys() & b.keys() if k[:3] in sites]
        assert all(a[k].residue == b[k].residue for k in shared)
        assert len(shared) == sum(k[:3] in sites for k in a)
        deltas = [float(np.linalg.norm(unpose(a[k],source)-unpose(b[k],design))) for k in shared]
        pair = sorted(keys)
        return dict(publication=proof, recipe_root=design.recipe_root.model_dump(mode='json'),
            commands=list(command_rows(design,100000)),
            chemistry='Matched actual HC2 staple sequence at the four reciprocal-junction nucleotides; rest of those strands copied by native site traversal where present, otherwise N.',
            current_contact=worst, control_distance_nm=float(np.linalg.norm(xyz(b[pair[0]])-xyz(b[pair[1]]))),
            all_four_nucleotide_atom_differences=stats(deltas),
            measurement=measure(design,model),
            graphs=dict(current=local_graph(cm,source,keys),control=local_graph(model,design,keys)))


def run(source_path, output, scratch):
    from backend.api import headless_build as hb, state
    from backend.api.part_proof_commands import execute
    from backend.core.models import Design, LatticeType
    from backend.core.part_history_proof import command_rows, root_design
    from backend.core.scaffold_corner_preservation import prefix_before
    from scripts.agent_structure_guard import publish
    raw = source_path.read_bytes()
    source = Design.model_validate_json(raw)
    result = dict(source=str(source_path), sha256=hashlib.sha256(raw).hexdigest(),
                  method='Production atom provider; recorded source replay; native authored straight controls; rigid poses removed only numerically for measurement.',
                  controls={}, stages={})
    def save():
        output.write_text(json.dumps(result, indent=2)+'\n')
    save()
    cm = build(source)
    result['current'] = measure(source, cm)
    current_atoms = ordinary(cm)
    print('Current:', len(result['current']['contacts']), 'contacts', flush=True)
    rows = list(command_rows(source, 100000))
    rebuilt = root_design(source.recipe_root, input_sources=source.input_sources)
    stages = {}
    for i, (fid, kind, params) in enumerate(rows[:3]):
        prefix = prefix_before(source, fid)
        rebuilt = rebuilt.copy_with(feature_log=prefix.feature_log, feature_log_cursor=-1, feature_log_sub_cursor=None)
        rebuilt = execute(kind, rebuilt, params)
        prefix = prefix_before(source, rows[i+1][0])
        rebuilt = rebuilt.copy_with(feature_log=prefix.feature_log, feature_log_cursor=-1, feature_log_sub_cursor=None)
        if i >= 1:
            model = build(rebuilt)
            stages[kind] = (rebuilt, model)
            result['stages'][kind] = measure(rebuilt, model)
            print(kind, len(result['stages'][kind]['contacts']), 'contacts', flush=True)
    result['before_vs_after_join'] = compare_existing(*[stages[k][0] for k in ['extrude-segment','cluster-join']],
                                                       *[stages[k][1] for k in ['extrude-segment','cluster-join']])
    print('Join invariance:', result['before_vs_after_join']['existing_crossover_endpoint_atoms'], flush=True)
    save()
    for name, params in [('side', rows[0][2]), ('end', rows[1][2])]:
        with hb.scratch_session():
            design = hb.create_bundle(params['cells'], params['length_bp'], lattice=LatticeType.HONEYCOMB,
                                      name=f'__e2e__HC2 {name} straight comparison', ligate_adjacent=True)
            control = dict(extrusion=measure(design, build(design)))
            hb.auto_scaffold()
            hb.full_autostaple()
            design, _ = state.copy_for_persist()
            saved = Path(scratch)/f'{name}.nadoc'
            control['publication'] = publish(design, saved)
            reopened = Design.model_validate_json(saved.read_bytes())
            assert reopened.feature_log == design.feature_log
            control['recipe_root'] = reopened.recipe_root.model_dump(mode='json')
            control['commands'] = list(command_rows(reopened, 100000))
            model = build(reopened)
            control['routed'] = measure(reopened, model)
            atoms = ordinary(model)
            sites = crossover_sites(reopened)
            comparisons = []
            for contact in result['current']['contacts']:
                keys = [tuple(a['key']) for a in contact['atoms']]
                if not all(k in atoms for k in keys):
                    continue
                # Both original junction sites must be present in the control.
                if not all(k[:3] in sites for k in keys):
                    continue
                ca = [atoms[k] for k in keys]
                positions = [unpose(a, reopened) for a in ca]
                current_positions = [unpose(current_atoms[k], source) for k in keys]
                comparisons.append(dict(keys=keys,
                    residues_current=[current_atoms[k].residue for k in keys],
                    residues_control=[a.residue for a in ca],
                    current_distance_nm=contact['distance_nm'],
                    control_distance_nm=float(np.linalg.norm(positions[0]-positions[1])),
                    atom_displacements_nm=[float(np.linalg.norm(x-y)) for x,y in zip(positions,current_positions)],
                    control_xyz_nm=[p.tolist() for p in positions]))
            control['matched_contacts'] = comparisons
            control['matched_contact_stats'] = stats([v for c in comparisons for v in c['atom_displacements_nm']])
            # Compact local graph for the worst current contact also present here.
            if comparisons:
                worst = min(comparisons, key=lambda c:c['current_distance_nm'])
                keys = set(tuple(k) for k in worst['keys'])
                locals_ = {}
                for title, design_, model_ in [('current', source, cm), ('control', reopened, model)]:
                    locals_[title] = local_graph(model_,design_,keys)
                control['local_example'] = dict(comparison=worst, graphs=locals_)
            result['controls'][name] = control
            save()
            print(name, 'control:', len(control['routed']['contacts']), 'contacts;',
                  len(comparisons), 'matched current sites;', control['matched_contact_stats'], flush=True)
    result['matched_local_control'] = matching_local_control(source,cm,rows,scratch)
    print('Matched local control:',result['matched_local_control']['all_four_nucleotide_atom_differences'],flush=True)
    result['source_unchanged'] = source_path.read_bytes() == raw
    assert result['source_unchanged']
    result['code_sha256'] = {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in
        [Path(__file__).relative_to(Path.cwd()), Path('backend/core/atomistic.py'),
         Path('backend/core/atomistic_minimisers.py'), Path('backend/core/deformation.py')]}
    save()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        p.error('Use a fresh output path')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    from scripts.run_deformation_history_e2e import storage_parent
    scratch = None
    try:
        with tempfile.TemporaryDirectory(prefix='nadoc-hc-comparison-', dir=storage_parent()) as scratch:
            os.environ.update(NADOC_WORKSPACE=scratch+'/workspace', NADOC_DISPLAY_CACHE_DIR=scratch+'/display',
                              NADOC_DISABLE_SESSION_CACHE='1', NADOC_CORNER_WORKER='1')
            run(args.source, args.output, scratch)
    finally:
        if args.output.exists():
            result = json.loads(args.output.read_text())
            result['scratch_removed'] = scratch is None or not Path(scratch).exists()
            args.output.write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()
