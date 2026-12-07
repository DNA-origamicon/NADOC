"""Replay HC2 through Join then both routers; isolate/reproduce Corner repair."""
import argparse
from dataclasses import asdict
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.benchmark_hc_join_full_panel import GRANT,LABEL,dump


def run(campaign):
    from backend.core.models import Design
    from backend.core.part_history_proof import root_design,command_rows,AUTHORING_FIELDS,authoring_value
    from backend.core.scaffold_corner_preservation import prefix_before
    from backend.api.part_proof_commands import execute
    from backend.api.routes_display_geometry import _display_atomistic_model
    from backend.core.clash import clash_report
    from backend.core.piercing_display import display_piercings
    from backend.core.corner_seam_projection import clear_projection_cache,remember_native_projection
    from backend.core.bevel_geometry_cache import clear as clear_bevel
    from scripts.benchmark_corner_warm_start import clear
    from experiments.hc_corner_piercing_candidate import repair,points,contacts
    recipe=json.loads((campaign/'recipe.json').read_text())
    if recipe['authorization']!=GRANT: raise RuntimeError('AB_TEST_AUTHORIZATION_REQUIRED')
    folder=campaign/'hc2-piercing';folder.mkdir(exist_ok=False)
    source=campaign/'inputs/T-shape_HC2.nadoc';raw=source.read_bytes()
    manifest=dict(label=LABEL,grant=GRANT,input_sha256=hashlib.sha256(raw).hexdigest(),
        source=str(source),seed=8512026,attempts=24,
        ordered_recipe=['Replay actual source commands in recorded order; require Join before scaffold before staples.',
            'Verify final authoring state versus unchanged source; clear geometry caches.',
            'Build exact native display atoms and exact Clash toggle reports.',
            'Run deterministic multistart native ComponentClosure objective on implicated Corner-owned atoms only.',
            'Hold all other atoms, topology, sequence, bonds fixed; permit no new atomic contacts versus accepted baseline.',
            'No bond-angle quality threshold; retain native covalent envelope; reduce exact ring hits.',
            'Independently regenerate the baseline and candidate from source history and compare coordinates at 1e-9 nm.',
            'Save shared-frame coordinates, exact atom/bond/ring identities, per-attempt outcomes and toggle deltas.'],
        production_promotion=False,implementation_sha256=hashlib.sha256((campaign/'implementation.json').read_bytes()).hexdigest())
    dump(folder/'recipe.json',manifest)
    saved=Design.model_validate_json(raw)
    rows=list(command_rows(saved,100000));kinds=[k for _,k,_ in rows]
    assert kinds.index('cluster-join')<kinds.index('auto-scaffold-seamed')<kinds.index('full-autostaple')
    def replay():
        d=root_design(saved.recipe_root,input_sources=saved.input_sources)
        for i,(fid,kind,params) in enumerate(rows):
            prefix=prefix_before(saved,fid)
            d=d.copy_with(feature_log=prefix.feature_log,feature_log_cursor=-1,feature_log_sub_cursor=None)
            d=execute(kind,d,params)
            following=prefix_before(saved,rows[i+1][0]) if i+1<len(rows) else saved
            d=d.copy_with(feature_log=following.feature_log,feature_log_cursor=-1,feature_log_sub_cursor=None)
        if saved.document_history:
            from backend.core.document_operations import apply_metadata
            d=apply_metadata(saved,d)
        mismatch=[k for k in AUTHORING_FIELDS if authoring_value(saved,k)!=authoring_value(d,k)]
        assert not mismatch,mismatch
        return d
    evidence={};arrays={};reference=None
    for repeat in range(2):
        start=time.time();d=replay();clear();baseline=_display_atomistic_model(d)
        original=d.model_dump_json();candidate,result=repair(d,baseline)
        assert d.model_dump_json()==original
        xyz0,xyz1=points(baseline),points(candidate)
        if repeat==0:
            arrays.update(baseline=xyz0,candidate=xyz1,bonds=np.asarray(baseline.bonds,dtype=int))
            with gzip.open(folder/'atoms.json.gz','wt') as out:
                json.dump([asdict(a) for a in baseline.atoms],out,default=str)
            evidence['repair']=result
            for label,model in [('baseline',baseline),('candidate',candidate)]:
                clear_projection_cache();clear_bevel();remember_native_projection(d,model)
                evidence[label]=dict(toggle=clash_report(d).to_dict(),piercing=display_piercings(model),
                    raw_atomic_contacts_diagnostic_only=len(contacts(model)))
            reference=(xyz0,xyz1)
            np.savez_compressed(folder/'coordinates.npz',**arrays)
        else:
            deltas=[float(np.max(np.abs(a-b))) for a,b in zip(reference,(xyz0,xyz1))]
            evidence['independent_regeneration']=dict(max_deltas_nm=deltas,verified=max(deltas)<=1e-9)
            assert max(deltas)<=1e-9,deltas
        evidence[f'run_{repeat}_seconds']=time.time()-start
        dump(folder/'report.json',evidence)
    evidence['source_unchanged']=source.read_bytes()==raw
    dump(folder/'report.json',evidence)
    print(json.dumps(dict(piercings_before=evidence['baseline']['piercing']['count'],
        piercings_after=evidence['candidate']['piercing']['count'],replay=evidence['independent_regeneration'])),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('campaign',type=Path);args=p.parse_args()
    from scripts.run_deformation_history_e2e import storage_parent
    with tempfile.TemporaryDirectory(prefix='nadoc-hc2-pierce-',dir=storage_parent()) as scratch:
        os.environ.update(NADOC_WORKSPACE=scratch+'/workspace',NADOC_DISPLAY_CACHE_DIR=scratch+'/cache',
            NADOC_DISABLE_SESSION_CACHE='1',NADOC_CORNER_WORKER='1')
        run(args.campaign.resolve())
