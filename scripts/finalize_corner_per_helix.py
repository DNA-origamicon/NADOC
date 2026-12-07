"""Trim the verified pilot to previously uncovered endpoint classes and recheck.

Requires independently replayed evidence. Never changes the production package.
"""
import argparse
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter
from unittest.mock import patch

import numpy as np

from backend.core.atomistic import Atom, AtomisticModel
from backend.library.corner_preview_library import PreviewLookup
from experiments.corner_per_helix_package import extract, consolidate, export_overlay, sha
from scripts.study_corner_phase_library import load_input
from scripts.study_corner_angle_library import audit
from scripts.benchmark_corner_warm_start import coordinates
from scripts.audit_corner_local_intersections import intersections


def build_uncached(lookup, design):
    # The public builder can return a persisted validated full model before
    # calling the lookup. Disable that reuse only within this diagnostic.
    from experiments.corner_endpoint_templates import NativeEndpointIndex
    with patch('backend.library.corner_runtime_store.validated_model', return_value=None):
        model = lookup.build(design)
    assert len(lookup.events) + len(lookup.misses) == len(NativeEndpointIndex(design, model).pairs)
    return model


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-per-helix-80'))
    args=p.parse_args()
    if os.environ.get('NADOC_VALIDATION_SCOPE')!='1':
        return subprocess.call(['scripts/validation_guard.sh',sys.executable,'-m','scripts.finalize_corner_per_helix',*sys.argv[1:]])
    root=args.root
    replay=json.loads((root/'replay.json').read_text());assert replay['replay_verified']
    manifest=json.loads((root/'manifest.json').read_text())
    for name,digest in manifest['inputs'].items():assert sha(root/'inputs'/name)==digest
    for name,digest in manifest['base'].items():assert sha(root/'base'/name)==digest
    design=load_input(root/'inputs/target.json.gz')
    raw=json.loads(gzip.decompress((root/'source-atoms.json.gz').read_bytes()))
    model=AtomisticModel([Atom(**a) for a in raw['atoms']],[tuple(b) for b in raw['bonds']])
    with np.load(root/'coordinates.npz',allow_pickle=False) as z:
        np.testing.assert_array_equal(coordinates(model),z['source-solved'])
    cuts,_=intersections(design)
    entries=extract(design,model,'square-a80-d0-bp96-expanded',cuts)
    lookup=PreviewLookup(design,80,root=root/'base')
    missing=[e for e in entries if not lookup.matches(e['anchor'],e['fit_keys'])]
    unique=consolidate(missing)
    out=root/'extension-only'
    export_overlay(root/'base',out,'square-a80',unique)
    report=dict(label=manifest['label'],previously_missing=len(missing),added_conformers=len(unique),
        implementation_sha256=sha(__file__),input_receipts={n:sha(root/n) for n in ('manifest.json','report.json','replay.json','source-atoms.json.gz','coordinates.npz')},
        recipe='Retain only entries whose exact endpoint/chemistry class is absent; canonicalize; regenerate each context without fitting; record differences from the previously replayed old-first build; independently regenerate the reduced package at 1e-8 nm; repeat full isolated and whole audits.',
        entries=[dict(id=e['id'],aliases=e['aliases']) for e in unique],cases=[])
    (root/'finalization.json').write_text(json.dumps(report,indent=2)+'\n')
    with np.load(root/'coordinates.npz',allow_pickle=False) as saved:
        for path in sorted((root/'inputs').glob('*.json.gz')):
            name=path.name.removesuffix('.json.gz');d=load_input(path);before=d.model_dump_json()
            start=perf_counter();lu=PreviewLookup(d,80,root=out);candidate=build_uncached(lu,d);build=1000*(perf_counter()-start)
            xyz=coordinates(candidate);reference=saved[name+'-old-first']
            repeat=build_uncached(PreviewLookup(d,80,root=out),d)
            regenerated=coordinates(repeat)
            np.testing.assert_allclose(xyz,regenerated,rtol=0,atol=1e-8)
            start=perf_counter();verdict=audit(d,candidate);check=1000*(perf_counter()-start)
            assert d.model_dump_json()==before
            row=dict(case=name,matched=len(lu.events),total=len(lu.events)+len(lu.misses),passed=bool(verdict['passed']),
                     build_ms=build,audit_ms=check,solver_calls=0,clashes=len(verdict['whole']['clashes']),
                     piercings=len(verdict['whole']['piercings']),
                     previous_package_max_delta_nm=float(np.max(np.abs(xyz-reference))),
                     replay_max_nm=float(np.max(np.abs(xyz-regenerated))))
            expected=next(r for r in replay['cases'] if r['case']==name and r['variant']=='old-first')
            assert row['passed']==expected['passed'],row
            report['cases'].append(row)
            (root/(name+'-extension-only-audit.json')).write_text(json.dumps(verdict,indent=2)+'\n')
            (root/'finalization.json').write_text(json.dumps(report,indent=2)+'\n')
            print(json.dumps(row),flush=True)
    report['verified']=True
    report['package_bytes']=sum(p.stat().st_size for p in out.iterdir())
    report['base_bytes']=sum(p.stat().st_size for p in (root/'base').iterdir())
    report['package_sha256']={p.name:sha(p) for p in out.iterdir()}
    (root/'finalization.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(missing=len(missing),added=len(unique),verified=True)),flush=True)

if __name__=='__main__':main()
