"""Reproducible session-authorized plane-movement diagnostic, never production."""
import argparse
from dataclasses import asdict
import gc
import gzip
import hashlib
from importlib.metadata import distributions
import json
from pathlib import Path
import platform
import subprocess
import tarfile
from time import perf_counter
from unittest.mock import patch

import numpy as np

from backend.core.atomistic import build_atomistic_model
from backend.core.models import Design
from experiments.corner_warm_start import DiagnosticSolver

LABEL = 'A/B diagnostic — not an authored design or approved production geometry.'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def clear():
    from backend.core.atomistic_cache import clear_atomistic_cache
    from backend.core.corner_seam_cache import clear_fit_cache
    from backend.core.corner_seam_projection import clear_projection_cache
    from backend.core import bevel_geometry_cache
    clear_atomistic_cache()
    clear_fit_cache()
    clear_projection_cache()
    bevel_geometry_cache.clear()


def coordinates(model):
    return np.array([[a.x, a.y, a.z] for a in model.atoms])


def labels(design):
    return {h.id: h.label if h.label is not None else i for i, h in enumerate(design.helices)}


def build(design, donors=None):
    before = design.model_dump_json()
    solver = DiagnosticSolver(labels(design), donors)
    clear()
    gc.collect()
    started = perf_counter()
    with patch('backend.core.corner_seam_closure.close_component', solver):
        model = build_atomistic_model(design)
    elapsed = 1000 * (perf_counter() - started)
    assert design.model_dump_json() == before
    return model, solver, elapsed


def prepare(root, grant):
    from backend.api import headless_build as hb, state
    from backend.api.corner_preview import evaluate_corner_preview
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.models import LatticeType
    from backend.core.part_history_contract import assess_part_history
    if 'a/b testing authorized' not in grant.lower():
        raise ValueError('AB_TEST_AUTHORIZATION_REQUIRED')
    root.mkdir(parents=True, exist_ok=False)
    manifest = dict(label=LABEL, grant=grant, status='preparing',
        scope='Recorded six-helix honeycomb bundle, 168 bp, 90 degree Corner, direction 0; donor plane 84, destination planes 85,86,87. Initial guess only; no production promotion.',
        recipe=['Native Extrude six helices and Make Cluster.',
                'Native recorded Corner previews independently at planes 84,85,86,87; reopen and replay every history.',
                'Solve donor plane84 canonically; retain final-pass component solutions.',
                'At each destination compare fresh canonical solves with first-pass transferred guesses; second pass native.',
                'Match ordered atom names/residues/helix labels/directions/insert indices and bonds; otherwise cold fallback.',
                'Rigid least-squares alignment using fixed atoms; encode transferred rigid bodies and free phosphate coordinates.',
                'Keep objective x0 at native destination coordinates; L-BFGS-B maxiter400 ftol1e-12 gtol1e-7.',
                'Three alternating paired warm-code runs, empty result caches; full model build timing excludes validation/rendering.',
                'Whole-model clash/piercing and per-junction bonds/displacement; fixed atoms must be exact.',
                'Independent process regenerates every model from input histories and compares coordinates exactly.'],
        units='nm', python=platform.python_version(), platform=platform.platform(),
        git_head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip())
    write(root / 'manifest.json', manifest)  # Execution record precedes geometry evaluation.
    sources = sorted(Path('backend').rglob('*.py')) + [Path(__file__), Path('experiments/corner_warm_start.py')]
    manifest['code_sha256'] = {str(p): digest(p.read_bytes()) for p in sources}
    with tarfile.open(root / 'implementation.tar.gz', 'w:gz') as archive:
        for path in sources:
            archive.add(path, arcname=str(path))
    (root / 'dependencies.txt').write_text('\n'.join(sorted(
        f"{d.metadata['Name']}=={d.version}" for d in distributions())) + '\n')
    with hb.scratch_session(LatticeType.HONEYCOMB):
        hb.create_bundle([[0, 1], [1, 1], [1, 2], [1, 3], [0, 3], [0, 2]], 168,
                         lattice=LatticeType.HONEYCOMB, separate_fresh_extrusions=False)
        hb.add_cluster('Warm-start plane diagnostic', [h.id for h in state.get_or_404().helices], log=True)
        source, _ = state.copy_for_persist()
        original = source.model_dump_json()
        owner = next(c for c in source.cluster_transforms if c.name == 'Warm-start plane diagnostic')
        inputs = {}
        for station in (84, 85, 86, 87):
            _, design = evaluate_corner_preview(source, dict(cluster_id=owner.id,
                position_bp=station, angle_deg=90, direction_deg=0))
            proof = assess_part_history(Design.from_json(design.model_dump_json()),
                                        execute=execute, dependencies=dependencies)
            assert proof['status'] == 'verified', proof
            payload = dict(label=LABEL, native_history_proof=proof, design=design.model_dump(mode='json'))
            path = root / f'input-{station}.json'
            write(path, payload)
            inputs[path.name] = digest(path.read_bytes())
        assert source.model_dump_json() == original == state.get_or_404().model_dump_json()
    manifest.update(input_sha256=inputs, status='inputs-recorded')
    write(root / 'manifest.json', manifest)


def screen(model):
    from backend.core.corner_seam_clashes import find_clashes
    from backend.core.ring_piercing import model_piercings
    xyz = coordinates(model)
    assert np.isfinite(xyz).all()
    clashes = find_clashes(xyz, np.isfinite(xyz).all(axis=1), model.bonds, .08, 100000)
    pierced = model_piercings(model, max_report=100000)
    assert len(clashes) < 100000 and len(pierced) < 100000
    return dict(clashes=clashes, piercings=pierced, clash_threshold_nm=.08, truncated=False)


def compare(design, current, candidate):
    from backend.core.corner_seam_placement import _closure_components, corner_insert_links
    assert current.bonds == candidate.bonds
    for a, b in zip(current.atoms, candidate.atoms):
        assert {k: v for k, v in asdict(a).items() if k not in ('x', 'y', 'z')} == {
            k: v for k, v in asdict(b).items() if k not in ('x', 'y', 'z')}
    xyz = [coordinates(m) for m in (current, candidate)]
    delta = np.linalg.norm(xyz[1] - xyz[0], axis=1)
    diagnostics = [screen(m) for m in (current, candidate)]
    links = corner_insert_links(design)
    junctions, movable = [], set()
    for link, (ids, bonds, _) in zip(links, _closure_components(current, links)):
        from backend.core.atomistic import AtomisticModel
        from dataclasses import replace
        from backend.core.corner_seam_closure import ComponentClosure
        local = AtomisticModel([replace(current.atoms[s], serial=i) for i, s in enumerate(ids)], bonds)
        problem = ComponentClosure(local)
        movable.update(ids[i] for i in problem.movable)
        selected = set(ids)
        edges = [(a, b) for a, b in current.bonds if a in selected and b in selected]
        row = dict(label=f"H{labels(design)[link.three_prime_helix_id]}:{link.three_prime_bp} → H{labels(design)[link.five_prime_helix_id]}:{link.five_prime_bp}",
                   atom_serials=ids, insert_bases=len(link.extra_bases), max_displacement_nm=float(delta[ids].max()),
                   bond_deltas=[dict(serials=[a,b], current_nm=float(np.linalg.norm(xyz[0][a]-xyz[0][b])),
                                     candidate_nm=float(np.linalg.norm(xyz[1][a]-xyz[1][b]))) for a,b in edges])
        for side, diag in zip(('current', 'candidate'), diagnostics):
            row[side] = dict(clashes=[c for c in diag['clashes'] if selected.intersection(c['serials'])],
                             piercings=[p for p in diag['piercings'] if selected.intersection(p['bond_serials']+p['ring_serials'])])
        junctions.append(row)
    fixed = sorted(set(range(len(current.atoms))) - movable)
    np.testing.assert_array_equal(xyz[0][fixed], xyz[1][fixed])
    return dict(label=LABEL, junctions=junctions, current=diagnostics[0], candidate=diagnostics[1],
                fixed_atoms_exact=True, n_fixed=len(fixed), max_displacement_nm=float(delta.max()))


def run(root, replay=False):
    manifest = json.loads((root / 'manifest.json').read_text())
    for path, sha in manifest['code_sha256'].items():
        assert digest(Path(path).read_bytes()) == sha, path
    designs = {}
    for name, sha in manifest['input_sha256'].items():
        assert digest((root / name).read_bytes()) == sha
        designs[int(name[6:8])] = Design.model_validate(json.loads((root / name).read_text())['design'])
    donor_model, donor, _ = build(designs[84])
    # Instrumented baseline must match the normal native builder exactly.
    clear()
    assert build_atomistic_model(designs[84]) == donor_model
    rows = []
    for station in (85, 86, 87):
        models, times, traces = {}, {'current': [], 'candidate': []}, {}
        for repeat in range(1 if replay else 3):
            for side in (('current', 'candidate') if repeat % 2 == 0 else ('candidate', 'current')):
                model, solver, elapsed = build(designs[station], donor.saved if side == 'candidate' else None)
                if side in models:
                    assert model == models[side]
                models[side], traces[side] = model, solver.rows
                times[side].append(elapsed)
        if replay:
            for side, model in models.items():
                saved = np.load(root / f'{station}-{side}.npz')['xyz']
                np.testing.assert_array_equal(coordinates(model), saved)
            print(f'Replayed plane {station}: exact current/candidate coordinates', flush=True)
            continue
        report = compare(designs[station], models['current'], models['candidate'])
        report.update(station_bp=station, timings_ms=times, solver=traces)
        write(root / f'report-{station}.json', report)
        for side, model in models.items():
            np.savez_compressed(root / f'{station}-{side}.npz', xyz=coordinates(model))
        with gzip.open(root / f'atoms-{station}.json.gz', 'wt') as stream:
            json.dump(dict(label=LABEL, atoms=[asdict(a) for a in models['current'].atoms],
                           bonds=models['current'].bonds), stream)
        row = dict(station=station, timings_ms=times,
                   transferred=sum(r['seed']=='transferred' for r in traces['candidate']),
                   fallbacks=sum(r['seed']=='topology-mismatch' for r in traces['candidate']),
                   current_clashes=len(report['current']['clashes']), candidate_clashes=len(report['candidate']['clashes']),
                   current_piercings=len(report['current']['piercings']), candidate_piercings=len(report['candidate']['piercings']),
                   max_displacement_nm=report['max_displacement_nm'])
        rows.append(row)
        print(json.dumps(row), flush=True)
    if replay:
        write(root / 'replay.json', dict(label=LABEL, exact=True, stations=[85,86,87], tolerance_nm=0))
    else:
        write(root / 'summary.json', dict(label=LABEL, rows=rows))
        manifest['status'] = 'measured-awaiting-replay'
        write(root / 'manifest.json', manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--grant')
    parser.add_argument('--replay', action='store_true')
    args = parser.parse_args()
    if not args.replay:
        prepare(args.output, args.grant or '')
    run(args.output, args.replay)


if __name__ == '__main__':
    main()
