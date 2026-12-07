"""Isolated, replayed midpoint seeds for the ten assessed canonical failures."""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import shutil
import tarfile
import tempfile
from time import perf_counter

import numpy as np
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation

from backend.core.atomistic import build_atomistic_model, VDW_RADIUS, DEFAULT_VDW_RADIUS
from experiments.corner_1hb_inputs import Condition
from experiments.corner_1hb_solver import ReferenceIndex, subset, candidate_copy, check
from experiments.corner_envelope import EnvelopeClosure, envelope
from experiments.corner_per_helix_package import sha
from scripts.benchmark_corner_warm_start import coordinates, clear, LABEL
from scripts.study_corner_phase_library import load_input


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2)+'\n')


def rigid(source, target):
    sc, tc = source.mean(0), target.mean(0)
    u, _, vt = np.linalg.svd((source-sc).T @ (target-tc))
    parity = np.eye(3); parity[-1,-1] = np.linalg.det(u @ vt)
    rotation = u @ parity @ vt
    return rotation, tc-sc @ rotation


def load(folder):
    seal = json.loads((folder/'complete.json').read_text())
    for name, digest in seal['files'].items():
        assert sha(folder/name) == digest
    design = load_input(folder/'input.json.gz'); clear()
    model = build_atomistic_model(design)
    report = json.loads((folder/'report.json').read_text())
    ids = report['local_atom_serials']
    arrays = dict(np.load(folder/'coordinates.npz'))
    np.testing.assert_allclose(coordinates(model)[ids], arrays['native_local'], atol=1e-8, rtol=0)
    index = ReferenceIndex(design, model); pair = next(iter(index.pairs))
    links = {link.id: link for link in index.links}
    keys = []
    for serial in ids:
        a = model.atoms[serial]
        if a.crossover_id:
            link = links[a.crossover_id]
            key = ('insert', pair.index(link.three_prime_helix_id), link.three_prime_direction.value,
                   a.extra_base_k, a.residue, a.name)
        else:
            key = ('tip', pair.index(a.helix_id), a.direction, 0, a.residue, a.name)
        keys.append(key)
    assert len(set(keys)) == len(keys)
    return design, model, report, arrays, keys


def trial_case(inputs, name, groups):
    started = perf_counter()
    design, model, report, arrays, keys = load(inputs/name)
    original = design.model_dump_json(); ids = report['local_atom_serials']
    native = coordinates(model); moving = set(report['movable_atom_serials'])
    fixed = sorted(set(range(len(model.atoms)))-moving)
    radii = np.array([VDW_RADIUS.get(model.atoms[i].element, DEFAULT_VDW_RADIUS) for i in ids])
    outside = sorted(set(range(len(model.atoms)))-set(ids))
    problem = EnvelopeClosure(subset(model, ids), environment=native[outside],
                              lower=[-1e6]*3, upper=[1e6]*3, radii=radii, weight=0.)
    assert moving == {ids[i] for i in problem.movable}
    fixed_local = [i for i,s in enumerate(ids) if s in fixed]
    outputs = {'native_local': native[ids]}; records = []; skipped = []; mapping = []
    for axis, donors in groups.items():
        aligned = []; transforms = []
        for donor in donors:
            _, _, dr, da, dk = load(inputs/donor)
            if set(dk) != set(keys) or dr['status'] != 'solved':
                break
            reorder = [dk.index(k) for k in keys]
            accepted = da['accepted_local'][reorder]
            rot, shift = rigid(da['native_local'][reorder][fixed_local], native[ids][fixed_local])
            aligned.append(accepted @ rot+shift)
            transforms.append(dict(donor=donor, reorder=reorder, rotation=rot.tolist(), translation_nm=shift.tolist(),
                                   fixed_anchor_rms_nm=float(np.sqrt(np.mean(np.sum((aligned[-1][fixed_local]-native[ids][fixed_local])**2,axis=1))))))
        if len(aligned) != len(donors):
            skipped.append(dict(axis=axis, reason='Atom identity/count mismatch or donor unsolved', donors=donors)); continue
        desired = np.mean(aligned, axis=0)
        x = problem.x0.copy()
        # Project midpoint onto native rigid residue poses, retaining molecular ring shape.
        for b, rigid_ids in enumerate(problem.rigid):
            rot, shift = rigid(problem.original[rigid_ids], desired[rigid_ids])
            pivot = problem.pivots[b]
            x[6*b:6*b+3] = pivot @ rot+shift-pivot
            x[6*b+3:6*b+6] = Rotation.from_matrix(rot.T).as_rotvec()
        x[problem.variable_start:] = desired[problem.free].ravel()
        mapping.append(dict(axis=axis, donors=transforms, weights=[1/len(donors)]*len(donors),
                            donor_spread_rms_nm=float(np.sqrt(np.mean((aligned[0]-aligned[-1])**2)))))
        def evaluate(value, tag):
            xyz, _ = problem.coordinates(value); candidate = candidate_copy(model, ids)
            for serial, point in zip(ids, xyz):
                candidate.atoms[serial].x, candidate.atoms[serial].y, candidate.atoms[serial].z = map(float, point)
            np.testing.assert_array_equal(coordinates(candidate)[fixed], native[fixed])
            assert candidate.bonds == model.bonds
            audit = check(design, candidate, ids)
            outputs[tag] = xyz
            records.append(dict(tag=tag, audit=audit, volume_nm3=envelope(xyz,radii)['volume_nm3'],
                                displacement_rms_nm=float(np.sqrt(np.mean(np.sum((xyz-native[ids])**2,axis=1))))))
        evaluate(x, axis+'-interpolated')
        steps = 0
        def callback(value):
            nonlocal steps
            steps += 1
            if steps % 50 == 0: evaluate(value, f'{axis}-refit-{steps}')
        result = minimize(problem.objective, x, jac=True, method='L-BFGS-B', callback=callback,
                          options=dict(maxiter=400, ftol=1e-12, gtol=1e-7))
        evaluate(result.x, axis+'-refit-final')
    assert design.model_dump_json() == original
    return dict(name=name, baseline=report['baseline'], trials=records, skipped=skipped, mappings=mapping,
                local_atom_serials=ids, movable_atom_serials=sorted(moving), fixed_atoms_exact=True,
                local_atom_labels=[dict(serial=i,name=model.atoms[i].name,residue=model.atoms[i].residue,
                                        bp=model.atoms[i].bp_index) for i in ids],
                local_bonds=[(ids.index(a),ids.index(b)) for a,b in model.bonds if a in ids and b in ids],
                atom_keys=keys, seconds=perf_counter()-started), outputs


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-1hb-intersection-v2'))
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args(); out=args.output; out.mkdir(exist_ok=False)
    rows=json.loads((args.root/'unresolved-assessment.json').read_text())['rows']
    plans={}; names=set()
    for row in rows:
        c=Condition(**row['condition']); period=21 if c.family=='hc' else 32; groups={}
        for axis in ('incoming','outgoing'):
            donors=[]
            for delta in (-1,1):
                spec=asdict(c); spec[axis]=(spec[axis]+delta)%period
                donors.append(Condition(**spec).name)
            groups[axis]=donors
        groups['four-way']=groups['incoming']+groups['outgoing']
        for label,sign in [('diagonal-same',1),('diagonal-opposite',-1)]:
            donors=[]
            for delta in (-1,1):
                spec=asdict(c); spec['incoming']=(c.incoming+delta)%period
                spec['outgoing']=(c.outgoing+sign*delta)%period
                donors.append(Condition(**spec).name)
            groups[label]=donors
        plans[c.name]=groups; names.add(c.name)
        names.update(donor for donors in groups.values() for donor in donors)
    inputs=out/'inputs'; inputs.mkdir()
    for name in sorted(names): shutil.copytree(args.root/'cases'/name,inputs/name)
    sources=sorted(set([*Path('backend').rglob('*.py'),*Path('experiments').glob('*.py'),*Path('scripts').glob('*.py')]))
    with tarfile.open(out/'implementation.tar.gz','w:gz') as archive:
        for source in sources: archive.add(source,arcname=str(source))
    shutil.copy2(args.root/'dependencies.txt',out/'dependencies.txt')
    write(out/'recipe.json',dict(label=LABEL,grant='A/B testing authorized',scope='Ten previously assessed HC/square canonical failures; compatible same-angle, same-polarity +/-1 intersection BP donors only.',
        plans=plans,code={str(s):sha(s) for s in sources},
        inputs={str(f.relative_to(out)):sha(f) for f in inputs.rglob('*') if f.is_file()},
        operations=['Verify sealed inputs and independently replay native histories.',
                    'Map tip atoms by arm, polarity, residue and atom; insert atoms additionally by insertion index. Reject mismatched identities.',
                    'Proper-rigid least-squares alignment of each donor fixed endpoint cloud to target; equal-weight coordinate midpoint.',
                    'Project midpoint inserted residues onto target native rigid poses; set free phosphate coordinates to midpoint. Keep all fixed target atoms exact.',
                    'Audit projected midpoint, then uncompact weight0 L-BFGS-B refit400iterations, auditing every50andfinal. No threshold changes.',
                    'Repeat independently from reopened inputs; compare all non-timing verdicts and coordinates within1e-8nm.'],
        promotion='None; campaign records and production geometry untouched.'))
    summary=[]
    for name,groups in plans.items():
        folder=out/name;folder.mkdir()
        report,arrays=trial_case(inputs,name,groups)
        repeated,again=trial_case(inputs,name,groups)
        assert json.dumps({k:v for k,v in report.items() if k!='seconds'},sort_keys=True)==json.dumps({k:v for k,v in repeated.items() if k!='seconds'},sort_keys=True)
        for key in arrays: np.testing.assert_allclose(arrays[key],again[key],atol=1e-8,rtol=0)
        report['replay_max_delta_nm']=max(float(np.max(np.abs(arrays[k]-again[k]))) for k in arrays)
        write(folder/'report.json',report);np.savez_compressed(folder/'coordinates.npz',**arrays)
        entry=dict(name=name,passing=[t['tag'] for t in report['trials'] if t['audit']['passed']],skipped=report['skipped'],seconds=report['seconds'])
        summary.append(entry);write(out/'summary.json',summary);print(json.dumps(entry),flush=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='nadoc-neighbor-cache-') as cache:
        os.environ['NADOC_DISPLAY_CACHE_DIR']=cache
        main()
