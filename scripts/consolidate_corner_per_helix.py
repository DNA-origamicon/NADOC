"""Reproducible 80-degree per-helix coverage pilot, isolated from production.

Prepare, solve once, extract portable templates, and validate cross-section
transfer without fitting. --replay independently repeats solves and transfers.
"""
import argparse
from dataclasses import asdict
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
from time import perf_counter
from unittest.mock import patch

import numpy as np

from experiments.corner_per_helix_package import sha, extract, consolidate, export_overlay

LABEL = 'A/B diagnostic — not an authored design or approved production geometry'


def write(path, data):
    path.write_text(json.dumps(data, indent=2)+'\n')


def prepare(root, target):
    from backend.core.models import Design, LatticeType
    from backend.api import headless_build as hb, state
    from backend.api.corner_preview import evaluate_corner_preview
    from scripts.study_corner_phase_library import save_input
    from backend.library.corner_preview_library import library_root
    root.mkdir(parents=True, exist_ok=False)
    source = root/'inputs'; source.mkdir()
    design = Design.model_validate_json(target.read_bytes())
    save_input(source/'target.json.gz', design)
    for rows,cols in ((2,6),(4,6),(3,8)):
        name=f'square-{rows}x{cols}'
        with hb.scratch_session(LatticeType.SQUARE):
            hb.create_bundle([[r,c] for r in range(rows) for c in range(cols)],192,
                             lattice=LatticeType.SQUARE,separate_fresh_extrusions=False)
            before,_=state.copy_for_persist()
            _, candidate=evaluate_corner_preview(before,dict(cluster_id=before.cluster_transforms[0].id,
                position_bp=96,angle_deg=80,direction_deg=0))
            save_input(source/(name+'.json.gz'), candidate)
    # Old donor checks include the same global phase as the target.
    for size in ('small','large'):
        path=Path('.development-artifacts/corner-template-campaign-5deg/cases/square-a80-d0-bp128')/(size+'-input.json.gz')
        shutil.copy2(path,source/('old-'+size+'.json.gz'))
    base=root/'base';base.mkdir()
    src=library_root()
    m=json.loads((src/'manifest.json').read_text());spec=m['shards']['square-a80']
    for name,digest in spec.items():
        assert sha(src/name)==digest
        shutil.copy2(src/name,base/name)
    write(base/'manifest.json',dict(version=1,shards={'square-a80':spec}))
    paths=sorted(set([*Path('backend').rglob('*.py'),*Path('experiments').glob('*.py'),
                      *Path('scripts').glob('*.py')]))
    with tarfile.open(root/'implementation.tar.gz','w:gz') as archive:
        for path in paths: archive.add(path,arcname=str(path))
    manifest=dict(label=LABEL,authorization='A/B testing authorized',
        scope='Existing corner campaign extension: square 80 degrees/direction 0; source 3x6 at BP96, transfer 2x6 and 4x6; 3x8 is a coverage-negative check. No authored outputs or production promotion.',
        source=dict(path=str(target),sha256=sha(target)),
        inputs={p.name:sha(p) for p in source.iterdir()},code={str(p):sha(p) for p in paths},
        base={p.name:sha(p) for p in base.iterdir()},
        recipe=['Verify and replay native histories for every input.',
                'Run unchanged compact-library pipeline on target, including bounded local fitting and complete audit.',
                'Extract paired-strand templates, canonicalize with a fixed sugar triad; merge only exact fitted-coordinate duplicates.',
                'Retain all old entries; compare old-first and new-first ordering explicitly.',
                'Rebuild target and independent cross-sections without any optimizer using each numeric library.',
                'Audit isolated templates and all atoms for clashes, piercing, bonds and angles.',
                'Record all misses/failures; never claim a matching endpoint is a validated placement.',
                'Repeat independently with --replay; require coordinates within 1e-8 nm and identical audit verdicts.'])
    write(root/'manifest.json',manifest)


def prepare_atomic(root, target):
    """Interrupted preparation must not leave a half-prepared final destination."""
    if root.exists():
        raise ValueError('Incomplete preparation directory exists; use a new --root')
    root.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=root.name+'-preparing-', dir=root.parent) as scratch:
        pending = Path(scratch)/'prepared'
        prepare(pending, target)
        pending.rename(root)


def run(root, replay):
    from backend.api.corner_library_preview import run as pipeline
    from backend.library.corner_preview_library import PreviewLookup
    from scripts.study_corner_phase_library import load_input
    from scripts.study_corner_angle_library import audit
    from scripts.benchmark_corner_warm_start import coordinates
    from scripts.audit_corner_local_intersections import intersections
    m=json.loads((root/'manifest.json').read_text())
    for group,folder in (('inputs',root/'inputs'),('base',root/'base')):
        for name,digest in m[group].items():
            assert sha(folder/name)==digest, name
    for name,digest in m['code'].items():
        assert sha(name)==digest, f'Implementation changed: {name}'
    designs={p.stem.removesuffix('.json'):load_input(p) for p in sorted((root/'inputs').glob('*.json.gz'))}
    original={name:d.model_dump_json() for name,d in designs.items()}
    captured={}
    def solved(model,verdict,provenance): captured.update(model=model,verdict=verdict,provenance=provenance)
    with patch.dict(os.environ,{'NADOC_CORNER_PREVIEW_LIBRARY':str((root/'base').resolve())}):
        start=perf_counter()
        result=pipeline(designs['target'],80,lambda _:None,on_validated=solved,preview=False)
        baseline_ms=1000*(perf_counter()-start)
    assert result['status']=='verified',result
    cuts,_=intersections(designs['target'])
    entries=extract(designs['target'],captured['model'],'square-a80-d0-bp96-expanded',cuts)
    unique=consolidate(entries)
    report=dict(label=LABEL,baseline=result,baseline_wall_ms=baseline_ms,
                extracted=len(entries),unique_conformers=len(unique),cases=[])
    arrays={'source-solved':coordinates(captured['model'])}
    if not replay:
        # All fixed and fitted source atoms and bonds are inspectable diagnostic evidence.
        (root/'source-atoms.json.gz').write_bytes(gzip.compress(json.dumps(dict(label=LABEL,
            atoms=[asdict(a) for a in captured['model'].atoms],bonds=captured['model'].bonds)).encode(),mtime=0))
    write(root/('replay-progress.json' if replay else 'progress.json'),report)
    for preference in ('old-first','new-first'):
        library=root/preference
        export_overlay(root/'base',library,'square-a80',unique,prefer_new=preference=='new-first')
    for name,design in designs.items():
        for variant in ('base','old-first','new-first'):
            started=perf_counter();lookup=PreviewLookup(design,80,root=root/variant)
            model=lookup.build(design);build_ms=1000*(perf_counter()-started)
            started=perf_counter();verdict=audit(design,model);audit_ms=1000*(perf_counter()-started)
            row=dict(case=name,variant=variant,matched=len(lookup.events),total=len(lookup.events)+len(lookup.misses),
                     misses=lookup.misses,passed=bool(verdict['passed']),build_ms=build_ms,audit_ms=audit_ms,
                     clashes=len(verdict['whole']['clashes']),piercings=len(verdict['whole']['piercings']),
                     isolated_failures=sum(not t['passed'] for t in verdict['templates']),
                     events=lookup.events,solver_calls=0)
            report['cases'].append(row);arrays[name+'-'+variant]=coordinates(model)
            write(root/(('replay-' if replay else '')+name+'-'+variant+'-audit.json'),verdict)
            assert design.model_dump_json()==original[name]
            write(root/('replay-progress.json' if replay else 'progress.json'),report)
            print(json.dumps({k:v for k,v in row.items() if k not in ('events','misses')}),flush=True)
    if replay:
        old=json.loads((root/'report.json').read_text())
        assert report['extracted']==old['extracted'] and report['unique_conformers']==old['unique_conformers']
        max_delta=0.
        with np.load(root/'coordinates.npz',allow_pickle=False) as saved:
            assert set(saved.files)==set(arrays)
            for name,xyz in arrays.items():
                delta=float(np.max(np.abs(xyz-saved[name])));max_delta=max(max_delta,delta)
                np.testing.assert_allclose(xyz,saved[name],rtol=0,atol=1e-8,err_msg=name)
        for a,b in zip(report['cases'],old['cases'],strict=True):
            assert {k:v for k,v in a.items() if k not in ('build_ms','audit_ms')}=={k:v for k,v in b.items() if k not in ('build_ms','audit_ms')}
        report['replay_verified']=True;report['maximum_coordinate_delta_nm']=max_delta
    else:
        np.savez_compressed(root/'coordinates.npz',**arrays)
    assert sha(m['source']['path'])==m['source']['sha256']
    write(root/('replay.json' if replay else 'report.json'),report)
    print(json.dumps(dict(extracted=report['extracted'],unique=report['unique_conformers'],replay=replay)),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-per-helix-80'))
    p.add_argument('--target',type=Path,default=Path('.nadoc-workspace/corner_sq_testing.nadoc'))
    p.add_argument('--replay',action='store_true')
    args=p.parse_args()
    if os.environ.get('NADOC_VALIDATION_SCOPE')!='1':
        return subprocess.call(['scripts/validation_guard.sh',sys.executable,'-m','scripts.consolidate_corner_per_helix',*sys.argv[1:]])
    if not (args.root/'manifest.json').exists():
        if args.replay: raise ValueError('Prepare and run before replay')
        prepare_atomic(args.root,args.target)
    run(args.root,args.replay)

if __name__=='__main__': main()
