"""Freeze the bounded HC campaign and its inputs before diagnostic evaluation."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def prepare(folder):
    from scripts.benchmark_hc_join_full_panel import GRANT, LABEL, panel, dump, CELLS
    from scripts.package_join_angle_offsets import package
    from backend.library.join_angle_tables import angle_key
    from backend.core.join_end_side import EndSideJoinRequest
    from scripts.run_deformation_history_e2e import storage_parent
    storage_parent()
    folder.mkdir(parents=True,exist_ok=False)
    recipe=dict(label=LABEL,authorization=GRANT,
        authorization_question_id='request_user_input_async/call_c3b01597ebb74fd39cdba8ef46c4d26e/0',
        origin_thread=os.environ['CODEX_THREAD_ID'],created_at=time.time(),
        scope='HC1/HC2; 25 angles 30..150 by 5 degrees, 21 phases, depths 0.5/1; ordinary-Corner controls',
        promotion_authorized=False,units='nm',native_angle_rejections={},
        cases=panel(),beam_cells=CELLS,
        construction='Native bundle-create 224 bp, extrude-segment 189 bp (+84 bp from HC2; 21-bp phase preserved), rename; side hc-6, end end, roll 0; attachment 105..125.',
        ordered_recipe=['Create both beams through native recorded commands.',
            'Select side cluster/face, end cluster/end, depth, angle and attachment bp.',
            'Record arrangement catalog; select first native compatible arrangement; solve then apply Join.',
            'Evaluate exact Clash toggle including rings after Join.',
            'Attempt native seamed Autoscaffold; evaluate same toggle.',
            'Attempt native Full Autostaple M13mp18, including sequence and nick placement; retain site rejection branches; evaluate toggle.',
            'Reopen serialized final authoring state and independently replay complete native command history.',
            'Retain actual histories, timing, defect atom/site details and exact source; remove per-worker scratch.'],
        branches={'native':'Unchanged production command/angle guards and native canonical seed tables.',
            'expanded':'Worker-only request guard 30..150 and construction tables packaged from existing general canonical representatives; unchanged native fitting, topology commands and validation. Independent construction trials, not same-topology atom A/B.'},
        geometry_candidates='Separate unchanged-topology Corner-only coordinate comparisons; fixed duplex anchors and all atoms outside native movable membership unchanged; independent regeneration required.',
        resources=dict(execution='Serial worker subprocesses; one BLAS/OpenMP thread; shared validation lock; 8 GiB memory scope',
            per_case_timeout=None,watcher='inotify/pidfd plus predicted 10%,25%,50%,75%,100% time deadlines; no model polling'),
        definitions=dict(clashes='Exact Clash toggle: posed O5 bead separation <0.65 nm and straight separation >2 nm.',
            piercings='Exact display_piercings/model_piercings criteria; bounded count marked truncated.',
            ordinary_crossovers='Accepted native baseline; 0.08nm raw atomic contacts are not new failures.'),inputs={})
    dump(folder/'recipe.json',recipe)  # authorization/process exists before packaging
    inputs=folder/'inputs';inputs.mkdir()
    for name in ('T-shapeHC1.nadoc','T-shape_HC1.nadoc','T-shape_HC2.nadoc'):
        path=ROOT/'.nadoc-workspace/Join Tests'/name
        if path.is_file():
            raw=path.read_bytes();(inputs/name).write_bytes(raw)
            recipe['inputs'][name]=dict(original=str(path),sha256=hashlib.sha256(raw).hexdigest(),read_only_legacy_input=True)
    for angle in range(30,151,5):
        try:
            EndSideJoinRequest(method='end_to_side',algorithm_version=6,fixed_cluster_id='preflight-side',
                moving_cluster_id='preflight-end',side_face='hc-6',end_face='end',
                expected_design_id='preflight',expected_revision=0,intersection_angle_deg=angle)
            angle_key(angle)
        except ValueError as exc:
            recipe['native_angle_rejections'][str(angle)]=str(exc)
    canonical=ROOT/'.development-artifacts/corner-1hb-complete-library-v1'
    pinned=folder/'canonical-source';pinned.mkdir()
    canonical_manifest=json.loads((canonical/'manifest.json').read_text())
    shutil.copy2(canonical/'manifest.json',pinned/'manifest.json')
    for key,files in canonical_manifest['shards'].items():
        if key.startswith('hc-'):
            for name,digest in files.items():
                raw=(canonical/name).read_bytes()
                if hashlib.sha256(raw).hexdigest()!=digest: raise ValueError('Canonical donor changed: '+name)
                (pinned/name).write_bytes(raw)
    recipe['canonical_source']=dict(original=str(canonical),pinned=str(pinned),
        manifest_sha256=hashlib.sha256((pinned/'manifest.json').read_bytes()).hexdigest())
    package(pinned,folder/'expanded-table',
            angles=range(30,151,5),family='hc')
    recipe['expanded_table']=str((folder/'expanded-table').resolve())
    # Retain executable dirty source, numerical data, compiled native helpers and
    # dependency locks. Never hard-link mutable source or copy large campaigns.
    runtime=folder/'runtime';runtime.mkdir()
    files={}
    for dirname in ('backend','scripts','experiments','tests'):
        for path in (ROOT/dirname).rglob('*'):
            if not path.is_file() or '__pycache__' in path.parts: continue
            if dirname!='backend' and path.suffix not in ('.py','.sh'): continue
            if path.suffix in ('.pyc','.nbi','.nbc','.sqlite','.db'): continue
            rel=path.relative_to(ROOT);raw=path.read_bytes()
            target=runtime/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
            files[str(rel)]=hashlib.sha256(raw).hexdigest()
    for name in ('pyproject.toml','uv.lock'):
        shutil.copy2(ROOT/name,runtime/name)
        files[name]=hashlib.sha256((runtime/name).read_bytes()).hexdigest()
    changed=[name for name,digest in files.items() if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest]
    if changed: raise RuntimeError('Source changed while freezing: '+str(changed))
    dump(folder/'implementation.json',dict(files=files,python=sys.version,
        packages={d.metadata['Name']:d.version for d in importlib.metadata.distributions()},
        sha256=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()))
    recipe['runtime']=str(runtime.resolve())
    dump(folder/'recipe.json',recipe)
    dump(folder/'plan.json',recipe['cases'])
    print(json.dumps(dict(folder=str(folder.resolve()),cases=len(panel()),
        native_supported=len(panel())-len(recipe['native_angle_rejections'])*42,
        frozen_files=len(files))),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path)
    prepare(p.parse_args().output.resolve())
