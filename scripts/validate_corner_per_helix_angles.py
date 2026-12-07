"""Serial, resumable isolated 30–150 degree per-helix coverage qualification.

Native square inputs at phase zero and direction zero. No production promotion.
Failed donor solves are recorded, never exported as templates.
"""
import argparse
from dataclasses import asdict
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from time import perf_counter
from unittest.mock import patch

import numpy as np

from experiments.corner_per_helix_package import sha, extract, consolidate, export_overlay
from scripts.consolidate_corner_per_helix import LABEL, write


def prepare_case(root, angle):
    from backend.api import headless_build as hb, state
    from backend.api.corner_preview import evaluate_corner_preview
    from backend.core.models import LatticeType
    from scripts.study_corner_phase_library import save_input
    inputs=root/'inputs';inputs.mkdir(parents=True,exist_ok=True)
    failures={}
    for rows,cols in ((3,6),(2,6),(4,6),(3,8),(2,2),(4,4)):
        name=f'square-{rows}x{cols}';path=inputs/(name+'.json.gz')
        if path.exists():continue
        try:
            with hb.scratch_session(LatticeType.SQUARE):
                hb.create_bundle([[r,c] for r in range(rows) for c in range(cols)],320,
                    lattice=LatticeType.SQUARE,separate_fresh_extrusions=False)
                before,_=state.copy_for_persist()
                _,d=evaluate_corner_preview(before,dict(cluster_id=before.cluster_transforms[0].id,
                    position_bp=160,angle_deg=angle,direction_deg=0))
                save_input(path,d)
        except ValueError as error:failures[name]=str(error)
    write(root/'inputs.json',dict(files={p.name:sha(p) for p in inputs.iterdir()},failures=failures))


def run_case(root, angle, base):
    from backend.api.corner_library_preview import run as pipeline
    from backend.library.corner_preview_library import PreviewLookup
    from scripts.study_corner_phase_library import load_input
    from scripts.study_corner_angle_library import audit
    from scripts.benchmark_corner_warm_start import coordinates
    from scripts.finalize_corner_per_helix import build_uncached
    from scripts.audit_corner_local_intersections import intersections
    prepare_case(root,angle)
    spec=json.loads((root/'inputs.json').read_text())
    designs={p.name.removesuffix('.json.gz'):load_input(p) for p in sorted((root/'inputs').iterdir())}
    report=dict(label=LABEL,angle=angle,position_bp=160,phase=0,direction=0,preparation_failures=spec['failures'],cases=[])
    target=designs.get('square-3x6');captured={};arrays={}
    if target is None:
        report['status']='donor-preflight-failed';write(root/'report.json',report);return
    def accept(model,verdict,provenance):captured.update(model=model,verdict=verdict)
    with patch.dict(os.environ,{'NADOC_CORNER_PREVIEW_LIBRARY':str(base.resolve())}), \
         patch('backend.library.corner_runtime_store.validated_model',return_value=None):
        start=perf_counter()
        result=pipeline(target,angle,lambda _:None,on_validated=accept,preview=False)
        report['solve_ms']=1000*(perf_counter()-start);report['solve']=result
    write(root/'progress.json',report)
    variants={'base':base}
    if result['status']=='verified':
        cuts,_=intersections(target)
        entries=extract(target,captured['model'],f'square-a{angle}-d0-bp160-expanded',cuts)
        old=PreviewLookup(target,angle,root=base)
        missing=[e for e in entries if not old.matches(e['anchor'],e['fit_keys'])]
        unique=consolidate(missing)
        report.update(missing_aliases=len(missing),added_conformers=len(unique))
        export_overlay(base,root/'extension',f'square-a{angle}',unique)
        variants['extension']=root/'extension'
        arrays['solved']=coordinates(captured['model'])
        (root/'solved-atoms.json.gz').write_bytes(gzip.compress(json.dumps(dict(label=LABEL,
            atoms=[asdict(a) for a in captured['model'].atoms],bonds=captured['model'].bonds)).encode(),mtime=0))
        write(root/'solved-audit.json',captured['verdict'])
    else:report.update(missing_aliases=None,added_conformers=0)
    for name,design in designs.items():
        before=design.model_dump_json()
        for variant,library in variants.items():
            start=perf_counter();lookup=PreviewLookup(design,angle,root=library)
            model=build_uncached(lookup,design);build_ms=1000*(perf_counter()-start)
            start=perf_counter();verdict=audit(design,model);audit_ms=1000*(perf_counter()-start)
            xyz=coordinates(model);arrays[name+'-'+variant]=xyz
            # Regenerate from endpoints, not a cached full-model result.
            replay=build_uncached(PreviewLookup(design,angle,root=library),design)
            np.testing.assert_allclose(coordinates(replay),xyz,rtol=0,atol=1e-8)
            assert model.bonds==replay.bonds and design.model_dump_json()==before
            row=dict(case=name,variant=variant,matched=len(lookup.events),total=len(lookup.events)+len(lookup.misses),
                passed=bool(verdict['passed']),clashes=len(verdict['whole']['clashes']),piercings=len(verdict['whole']['piercings']),
                isolated_failures=sum(not t['passed'] for t in verdict['templates']),build_ms=build_ms,audit_ms=audit_ms,
                solver_calls=0,replay_max_nm=float(np.max(np.abs(coordinates(replay)-xyz))),events=lookup.events,misses=lookup.misses)
            report['cases'].append(row)
            write(root/(name+'-'+variant+'-audit.json'),verdict)
            write(root/'progress.json',report)
            print(json.dumps(dict(angle=angle,**{k:v for k,v in row.items() if k not in ('events','misses')})),flush=True)
    # A solved donor is necessary but not sufficient for a globally useful shard.
    report['status']='validated-with-fallbacks' if 'extension' in variants else 'donor-solve-failed'
    np.savez_compressed(root/'coordinates.npz',**arrays)
    write(root/'report.json',report)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-per-helix-all-angles'))
    p.add_argument('--prepare-only',action='store_true',help='Pin the campaign without running cases')
    p.add_argument('--angles',type=int,nargs='+',default=list(range(30,151,5)))
    args=p.parse_args()
    if os.environ.get('NADOC_VALIDATION_SCOPE')!='1':
        return subprocess.call(['scripts/validation_guard.sh',sys.executable,'-m','scripts.validate_corner_per_helix_angles',*sys.argv[1:]])
    from backend.library.corner_preview_library import library_root
    root=args.root;root.mkdir(parents=True,exist_ok=True);base=library_root()
    paths=sorted(set([*Path('backend').rglob('*.py'),*Path('experiments').glob('*.py'),*Path('scripts').glob('*.py')]))
    path=root/'manifest.json'
    if not path.exists():
        with tarfile.open(root/'implementation.tar.gz','w:gz') as archive:
            for source in paths:archive.add(source,arcname=str(source))
        write(path,dict(label=LABEL,authorization='A/B testing authorized',angles=args.angles,
            scope='Square per-helix extension; 30–150 by5 degrees, direction0, BP160 modulo32=0, 320bp duplexes. Target3x6; transfer2x6,4x6,3x8; old-size controls2x2,4x4. Native recorded inputs, isolated numeric templates, no production promotion.',
            code={str(p):sha(p) for p in paths},base_manifest_sha256=sha(base/'manifest.json'),
            recipe=['Prepare and independently replay native input histories. Longer duplexes leave material beyond high-angle tip clearance.',
                    'Solve each target with unchanged bounded pipeline; export only fully validated donors.',
                    'Extract missing exact endpoint/chemistry classes and consolidate exact coordinate duplicates.',
                    'Build each context with base and expanded shards, no solver and no persisted model reuse.',
                    'Audit isolated seams and whole models; independently regenerate every placed coordinate array.',
                    'Record every failed solve, missing endpoint and failed whole-model result; seal each completed angle for resume.']))
    manifest=json.loads(path.read_text());assert manifest['angles']==args.angles
    for name,digest in manifest['code'].items():assert sha(name)==digest, name
    assert sha(base/'manifest.json')==manifest['base_manifest_sha256']
    if args.prepare_only:return
    for angle in args.angles:
        case=root/f'a{angle}';case.mkdir(exist_ok=True);seal=case/'complete.json'
        if seal.exists():
            for name,digest in json.loads(seal.read_text())['files'].items():assert sha(case/name)==digest,name
            continue
        try:
            run_case(case,angle,base)
        except Exception as error:
            write(case/'error.json',dict(type=type(error).__name__,detail=str(error)))
            raise
        files={str(p.relative_to(case)):sha(p) for p in case.rglob('*') if p.is_file() and p.name!='complete.json'}
        write(seal,dict(files=files))
        reports=[json.loads(p.read_text()) for p in sorted(root.glob('a*/report.json'))]
        write(root/'summary.json',dict(label=LABEL,completed=len(reports),planned=len(args.angles),reports=reports))
        print(f'ANGLE {angle} COMPLETE ({len(reports)}/{len(args.angles)})',flush=True)

if __name__=='__main__':main()
