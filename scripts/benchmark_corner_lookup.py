"""Native cross-section holdouts for isolated Review Corner Placement lookup."""
import argparse
import ast
import json
import math
import os
from pathlib import Path
import tempfile
from itertools import product
from time import perf_counter


def finite_metrics(value):
    """An unmeasurable failed-model metric is null, never nonstandard JSON NaN."""
    if isinstance(value,float) and not math.isfinite(value):
        return None
    if isinstance(value,dict):
        return {key:finite_metrics(item) for key,item in value.items()}
    if isinstance(value,(list,tuple)):
        return [finite_metrics(item) for item in value]
    return value


def build_source(rows,cols,angle,position=100,direction=0,diagnostics=None):
    from backend.api import headless_build as hb,state
    from backend.api.routes_corner import CreateCornerRequest,create_corner
    from backend.core.models import LatticeType
    with hb.scratch_session(LatticeType.SQUARE):
        hb.create_bundle([[r,c] for r in range(rows) for c in range(cols)],203,
            lattice=LatticeType.SQUARE,name=f'Lookup holdout {rows}x{cols} {angle}',separate_fresh_extrusions=False)
        hb.add_cluster('Lookup holdout',[h.id for h in state.get_or_404().helices])
        before,revision=state.copy_for_persist()
        cluster=next(c for c in before.cluster_transforms if c.name=='Lookup holdout')
        try:
            create_corner(CreateCornerRequest(cluster_id=cluster.id,position_bp=position,angle_deg=angle,
                direction_deg=direction,expected_design_id=before.id,expected_revision=revision))
        except ValueError as error:
            # Native Corner records the actual operation before constructing its
            # display response. Keep that failure visible while independently
            # auditing the retained process and posed model, as in the existing
            # Corner phase qualification. Never invent a replacement feature.
            recorded=state.get_or_404().feature_log[-1]
            if diagnostics is None or getattr(recorded,'op_kind',None)!='corner':
                raise
            diagnostics['native_display_error']=str(error)
        return state.get_or_404().model_copy(deep=True)


def run(angles,shapes,output,positions=(100,),directions=(0,),table=None,prefer_source=None):
    from backend.api.part_proof_commands import execute,dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.atomistic import build_atomistic_model
    from backend.core.atomistic_cache import clear_atomistic_cache
    from backend.core.corner_seam_cache import clear_fit_cache
    from backend.core.corner_seam_projection import clear_projection_cache
    from backend.core.corner_seam_dependencies import clear_dependencies
    from experiments.corner_lookup import Lookup, lookup_screen
    from experiments.corner_lookup_fast import FastLookup
    from backend.api.corner_fit_review import ReviewCommand, implementation_digest
    from hashlib import sha256
    options={'root':table,'donors':Path(table)/'no-donors'} if table is not None else {}
    library=Lookup(**options);fast_library=FastLookup(**options);results=[]
    if prefer_source:
        for candidate_library in (library,fast_library):
            ordered=sorted(candidate_library.entries,
                key=lambda entry:prefer_source not in entry['source'].get('review',''))
            candidate_library.entries=[]
            candidate_library.groups.clear();candidate_library.identities.clear()
            for entry in ordered:
                candidate_library.add(entry)
    implementation=implementation_digest()
    root=Path('.development-artifacts/corner-lookup');root.mkdir(parents=True,exist_ok=True)
    for angle in angles:
        for (rows,cols),position,direction in product(shapes,positions,directions):
            row={'angle':angle,'rows':rows,'cols':cols,'position':position,'direction':direction,'command':ReviewCommand(profile='exact-lookup-v1').model_dump()}
            start=perf_counter()
            library.events=[]
            try:
                source=build_source(rows,cols,angle,position,direction,diagnostics=row);row['authoring_seconds']=perf_counter()-start
                proof=assess_part_history(source,execute=execute,dependencies=dependencies)
                assert proof['status']=='verified',proof
                row['source_proof']=proof;row['source_sha256']=sha256(source.model_dump_json().encode()).hexdigest()
                clear_fit_cache();clear_projection_cache();clear_atomistic_cache();clear_dependencies()
                start=perf_counter();baseline=build_atomistic_model(source);row['native_build_seconds']=perf_counter()-start
                row['native_screen']=lookup_screen(source,baseline)
                start=perf_counter();candidate=library.build(source);row['lookup_build_seconds']=perf_counter()-start
                assert baseline.bonds==candidate.bonds
                start=perf_counter();row['lookup_screen']=lookup_screen(source,candidate)
                row['screen_seconds']=perf_counter()-start
                row['matches']=library.events
                start=perf_counter();fast=fast_library.build(source)
                row['fast_lookup_build_seconds']=perf_counter()-start
                # The accelerated experiment may only inherit the reference
                # screen after exact equality of every atom field and bond.
                row['fast_identical_atoms_bonds']=(candidate.atoms==fast.atoms and candidate.bonds==fast.bonds)
                assert row['fast_identical_atoms_bonds'],'Discarded-work optimization changed geometry'
            except Exception as error:
                row['error']=f'{type(error).__name__}: {error}'
                if str(error).startswith('LOOKUP_MISS: '):
                    row['lookup_build_seconds']=perf_counter()-start
                    row['missing_pairs']=ast.literal_eval(str(error).removeprefix('LOOKUP_MISS: '))
            row['matches']=list(library.events)
            if 'missing_pairs' in row or 'lookup_screen' in row:
                row['matched_pairs']=len(row['matches'])
                row['total_pairs']=row['matched_pairs']+len(row.get('missing_pairs',[]))
            row=finite_metrics(row)
            results.append(row)
            payload={'scope':'Square, posed atom build; cold caches, warm Python/JIT; authoring and screening separate.',
                'implementation_sha256':implementation,
                'fast_experiment_sha256':sha256(Path('experiments/corner_lookup_fast.py').read_bytes()).hexdigest(),
                'library_entries':len(library.entries),'library_inputs':library.input_hashes,'cases':results}
            payload['prefer_source']=prefer_source
            (root/output).write_text(json.dumps(payload,indent=2,allow_nan=False))
            print(json.dumps({k:v for k,v in row.items() if k not in ('source_proof','matches','command')}),flush=True)
    assert implementation==implementation_digest(),'Implementation changed during benchmark'


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--pilot',action='store_true')
    parser.add_argument('--phase-sweep',action='store_true')
    parser.add_argument('--direction-sweep',action='store_true')
    parser.add_argument('--large',action='store_true')
    parser.add_argument('--subunits',action='store_true',help='2x3 and 3x6 square cross-section holdouts')
    parser.add_argument('--table',type=Path)
    parser.add_argument('--prefer-source',help='Prefer reviewed alternatives whose source path contains this text')
    parser.add_argument('--angles',type=int,nargs='+')
    parser.add_argument('--shapes',nargs='+',help='Explicit row x column sizes, e.g. 2x3 3x6')
    parser.add_argument('--odd-holdouts',action='store_true',help='Unseen 3x3 and 2x5 cross-sections')
    parser.add_argument('--output',default='qualified.json')
    args=parser.parse_args()
    shapes=[tuple(map(int,value.split('x'))) for value in args.shapes] if args.shapes else None
    if shapes and any(len(shape)!=2 or min(shape)<1 for shape in shapes):
        parser.error('--shapes requires positive row x column sizes')
    with tempfile.TemporaryDirectory(prefix='nadoc-lookup-benchmark-') as scratch:
        os.environ['NADOC_WORKSPACE']=str(Path(scratch)/'workspace')
        os.environ['NADOC_DISPLAY_CACHE_DIR']=str(Path(scratch)/'display')
        os.environ['NADOC_DISABLE_SESSION_CACHE']='1'
        print('Scratch:',scratch,flush=True)
        run(args.angles or ([45,90] if args.direction_sweep else [90] if args.phase_sweep else [45,85,90] if args.large else [45,60,85,90] if args.pilot else list(range(45,91,5))),
            shapes or ([(3,3),(2,5)] if args.odd_holdouts else [(2,3),(3,6)] if args.subunits else [(1,2)] if args.phase_sweep else [(2,8),(8,2),(4,8),(4,1),(2,3),(3,3)] if args.large else [(2,2)] if args.pilot or args.direction_sweep else [(1,2),(2,1),(2,2),(2,4),(4,2),(4,4)]),
            args.output,list(range(84,116)) if args.phase_sweep else [100],
            [0,90,180,270] if args.direction_sweep else [0],args.table,args.prefer_source)
    assert not Path(scratch).exists()
