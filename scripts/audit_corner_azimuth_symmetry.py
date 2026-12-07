"""Isolated native one-helix check of coupled BP/azimuth symmetry.

Inputs have complete native feature histories. Only exact endpoint transfers
are evaluated as solutions; near matches are measured, never forced into place.
"""
import argparse
from dataclasses import asdict
import gzip
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from unittest.mock import patch

import numpy as np

from experiments.corner_per_helix_package import extract, sha
from scripts.consolidate_corner_per_helix import write, LABEL


def inventory():
    from backend.library.corner_preview_library import library_root
    root=library_root();manifest=json.loads((root/'manifest.json').read_text())
    result={};unknown=[]
    for shard,spec in manifest['shards'].items():
        path=root/(shard+'.json.gz');assert sha(path)==spec[path.name]
        meta=json.loads(gzip.decompress(path.read_bytes()))
        directions=set()
        for cls in meta['classes']:
            for v in cls['variants']:
                match=re.search(r'-d(-?[\d.]+)-bp',v['id'])
                if match:directions.add(float(match.group(1)))
                else:unknown.append(v['id'])
        result[shard]=sorted(directions)
    return dict(manifest_sha256=sha(root/'manifest.json'),explicit_azimuths_by_shard=result,unparsed_ids=unknown)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-azimuth-symmetry'))
    p.add_argument('--replay',action='store_true')
    args=p.parse_args()
    if os.environ.get('NADOC_VALIDATION_SCOPE')!='1':
        return subprocess.call(['scripts/validation_guard.sh',sys.executable,'-m','scripts.audit_corner_azimuth_symmetry',*sys.argv[1:]])
    from backend.api import headless_build as hb, state
    from backend.api.corner_preview import evaluate_corner_preview
    from backend.api.corner_library_preview import run as pipeline
    from backend.core.models import LatticeType
    from backend.library.corner_preview_library import PreviewLookup
    from experiments.corner_endpoint_templates import compare_endpoints
    from scripts.study_corner_phase_library import save_input, load_input
    from scripts.study_corner_angle_library import audit
    from scripts.finalize_corner_per_helix import build_uncached
    from scripts.benchmark_corner_warm_start import coordinates
    root=args.root
    if not args.replay:
        root.mkdir(parents=True,exist_ok=False);(root/'inputs').mkdir()
        sources=sorted(set([*Path('backend').rglob('*.py'),*Path('experiments').glob('*.py'),*Path('scripts').glob('*.py')]))
        with tarfile.open(root/'implementation.tar.gz','w:gz') as archive:
            for path in sources:archive.add(path,arcname=str(path))
        write(root/'manifest.json',dict(label=LABEL,authorization='A/B testing authorized',
            scope='HC and square one-helix subcases of native Corner; both native helix polarities; bends60/80; compare BP shifts6/7 with azimuth240, exact twist-compensated shifts, and full-period controls. No topology changes or production promotion.',
            code={str(p):sha(p) for p in sources},inventory=inventory(),
            recipe=['Create native one-helix Extrude and recorded Corner inputs; independently replay each history.',
                    'Use actual stored helix twist and polarity; shift plane and both retained ends together.',
                    'Build endpoints without fitting or full-model cache reuse. Compare ordered fixed atoms under proper rigid alignment.',
                    'Solve the baseline with the unchanged bounded pipeline; transfer only if fitted atom identities and endpoints match exactly.',
                    'Audit transferred full model and isolated seam; near cases are measurements, not accepted placements.',
                    'Independently repeat baseline solves and transfers with --replay; compare saved arrays at1e-8nm.']))
    manifest=json.loads((root/'manifest.json').read_text())
    for name,digest in manifest['code'].items():assert sha(name)==digest,name
    assert manifest['inventory']==inventory()
    rows=[];arrays={};bases={}
    for family,lattice,period,position in [('hc',LatticeType.HONEYCOMB,21,84),('square',LatticeType.SQUARE,32,96)]:
        for cell in ((0,0),(0,1)):
            # Native lattice construction supplies polarity; never set it by hand.
            if not args.replay:
                with hb.scratch_session(lattice):
                    hb.create_bundle([list(cell)],192,lattice=lattice,separate_fresh_extrusions=False)
                    base,_=state.copy_for_persist()
                polarity=base.helices[0].direction.value
                save_input(root/'inputs'/f'{family}-{polarity}-base.json.gz',base)
            else:
                # Cell choice is used only to locate the native base, not as a helix name.
                candidates=[load_input(p) for p in (root/'inputs').glob(f'{family}-*-base.json.gz')]
                base=next(d for d in candidates if tuple(d.helices[0].grid_pos)==cell)
                polarity=base.helices[0].direction.value
            assert (family,polarity) not in bases;bases[family,polarity]=base
            twist=float(np.rad2deg(base.helices[0].twist_per_bp_rad))
            cases=list(dict.fromkeys((k,round(a,9)) for k,a in [(0,0.),(6,240.),(7,240.),(6,(6*twist)%360),(7,(7*twist)%360),(period,0.)]))
            for bend in (60,80):
                captured={};source_entry=None
                for shift,azimuth in cases:
                    name=f'{family}-{polarity}-a{bend}-bp{shift}-d{azimuth:.9f}'
                    path=root/'inputs'/(name+'.json.gz')
                    if not args.replay:
                        before=base.model_dump_json()
                        _,design=evaluate_corner_preview(base,dict(cluster_id=base.cluster_transforms[0].id,
                            position_bp=position+shift,angle_deg=bend,direction_deg=azimuth))
                        assert base.model_dump_json()==before
                        save_input(path,design)
                    else:design=load_input(path)
                    empty=PreviewLookup(design,bend,root=root/'no-library')
                    seed=build_uncached(empty,design)
                    entry=extract(design,seed,name)[0]
                    if shift==0:
                        baseline=entry
                        def accept(model,verdict,provenance):captured.update(model=model,verdict=verdict)
                        with patch('backend.library.corner_runtime_store.validated_model',return_value=None):
                            result=pipeline(design,bend,lambda _:None,on_validated=accept,preview=False)
                        if captured:
                            source_entry=extract(design,captured['model'],name+'-solved')[0]
                            arrays[name+'-solved']=coordinates(captured['model'])
                            if not args.replay:
                                (root/(name+'-atoms.json.gz')).write_bytes(gzip.compress(json.dumps(dict(label=LABEL,
                                    atoms=[asdict(a) for a in captured['model'].atoms],bonds=captured['model'].bonds)).encode(),mtime=0))
                        write(root/(('replay-' if args.replay else '')+name+'-solve.json'),result)
                    match=compare_endpoints(baseline['anchor'],entry['anchor'])
                    compatible=baseline['fit_keys']==entry['fit_keys']
                    exact=match is not None and match['max_nm']<=1e-6 and compatible
                    row=dict(name=name,family=family,polarity=polarity,bend_angle=bend,shift_bp=shift,azimuth_deg=azimuth,
                        twist_deg_per_bp=twist,phase_compensation_deg=(shift*twist)%360,
                        signed_phase_error_deg=(azimuth-shift*twist+180)%360-180,
                        tip_bps=entry['source']['tip_bps'],insert_counts=entry['source']['insert_counts'],
                        fit_layout_matches=compatible,endpoint_max_nm=None if match is None else match['max_nm'],
                        exact_endpoint_match=exact,baseline_solved=source_entry is not None,transfer_passed=None)
                    arrays[name+'-anchors']=entry['anchor'].xyz
                    if exact and source_entry is not None:
                        lookup=PreviewLookup(design,bend,root=root/'no-library');lookup.add(source_entry)
                        model=build_uncached(lookup,design);assert not lookup.misses
                        verdict=audit(design,model);row['transfer_passed']=bool(verdict['passed'])
                        row['clashes']=len(verdict['whole']['clashes']);row['piercings']=len(verdict['whole']['piercings'])
                        arrays[name+'-transferred']=coordinates(model)
                        write(root/(('replay-' if args.replay else '')+name+'-audit.json'),verdict)
                    rows.append(row);print(json.dumps(row),flush=True)
                write(root/('replay-progress.json' if args.replay else 'progress.json'),dict(rows=rows))
    result=dict(label=LABEL,inventory=manifest['inventory'],rows=rows,
        input_sha256={p.name:sha(p) for p in (root/'inputs').iterdir()})
    if args.replay:
        old=json.loads((root/'report.json').read_text());assert rows==old['rows']
        assert result['input_sha256']==old['input_sha256']
        with np.load(root/'coordinates.npz',allow_pickle=False) as z:
            assert set(z.files)==set(arrays)
            result['max_replay_delta_nm']=max(float(np.max(np.abs(v-z[k]))) for k,v in arrays.items())
            for k,v in arrays.items():np.testing.assert_allclose(v,z[k],rtol=0,atol=1e-8,err_msg=k)
        result['verified']=True
    else:np.savez_compressed(root/'coordinates.npz',**arrays)
    write(root/('replay.json' if args.replay else 'report.json'),result)

if __name__=='__main__':main()
