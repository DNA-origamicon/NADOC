"""Compare a fully routed native HC baseline before and after actual Join.

Contact counts are descriptive measurements, not a new simulation validity
criterion. All authoring uses the normal recorded UI command handlers.
"""
import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter

import numpy as np


def connector_key(c):
    return (c.from_helix,c.from_bp,c.from_dir,c.to_helix,c.to_bp,c.to_dir,c.n_inserts)


def compare(before, after, bm, am):
    from backend.core.junction_topology import crossover_connectors
    from scripts.compare_hc_join_extrusion import ordinary, unpose, stats
    b,a = ordinary(bm),ordinary(am)
    bc={connector_key(c):c for c in crossover_connectors(before)}
    ac={connector_key(c):c for c in crossover_connectors(after)}
    shared=bc.keys() & ac.keys()
    details=[]
    compared=set()
    for k in sorted(shared):
        sites={k[:3],k[3:6]}
        keys={key for key in b.keys() & a.keys() if key[:3] in sites}
        if any(b[key].residue != a[key].residue for key in keys):
            details.append(dict(connector=k,status='chemistry_changed'))
            continue
        assert keys
        compared.update(keys)
        deltas=[float(np.linalg.norm(unpose(a[key],after)-unpose(b[key],before))) for key in keys]
        details.append(dict(connector=k,status='compared',atoms=stats(deltas)))
    deltas=[float(np.linalg.norm(unpose(a[k],after)-unpose(b[k],before))) for k in compared]
    return dict(before_connectors=len(bc),after_connectors=len(ac),shared_connectors=len(shared),
        removed_connectors=[asdict(bc[k]) for k in sorted(bc.keys()-ac.keys())],
        new_connectors=[asdict(ac[k]) for k in sorted(ac.keys()-bc.keys())],
        unchanged_chemistry_connector_atoms=stats(deltas),details=details)


def match_current_routing(source, current_model, baseline, rows, scratch):
    from backend.api import headless_build as hb, state
    from backend.api.crud import patch_strand, StrandPatchRequest
    from backend.core.atomistic import _atomistic_domain_bp_range
    from backend.core.models import Design, Direction
    from backend.core.crossover_positions import enumerate_crossovers
    from backend.core.part_history_proof import command_rows
    from scripts.agent_structure_guard import publish
    from scripts.compare_hc_join_extrusion import build, measure, ordinary, unpose, stats
    def signature(x):
        return frozenset((h.helix_id,h.index,h.strand.value) for h in [x.half_a,x.half_b])
    existing={signature(x) for x in baseline.crossovers}
    added=[]
    for _,kind,p in rows:
        if kind!='crossover-place':
            continue
        ha,hb_=p['half_a'],p['half_b']
        key=frozenset((h['helix_id'],h['index'],h['strand']) for h in [ha,hb_])
        if key in existing:
            continue
        hb.place_crossover((ha['helix_id'],ha['index'],Direction(ha['strand'])),
            (hb_['helix_id'],hb_['index'],Direction(hb_['strand'])),p['nick_bp_a'],p['nick_bp_b'])
        existing.add(key)
        added.append(p)
    added_automatic=[]
    annotations={x['id']:x for x in enumerate_crossovers(source)}
    for x in source.crossovers:
        if annotations[x.id]['crossover_type']!='staple' or signature(x) in existing:
            continue
        # Exact existing cadnano sprite rule (pathview.js): use the recorded
        # site's arc direction, nick at that N|N+1 boundary, keep the site bp.
        # No geometric endpoint inference or replacement forced ligation.
        a,b=x.half_a,x.half_b
        lower=a.index-1 if annotations[x.id]['arc_direction']=='bow_right' else a.index
        na=lower if a.strand.value=='FORWARD' else lower+1
        nb=lower if b.strand.value=='FORWARD' else lower+1
        hb.place_crossover((a.helix_id,a.index,a.strand),(b.helix_id,b.index,b.strand),na,nb)
        existing.add(signature(x))
        added_automatic.append(x.id)
    source_atoms=ordinary(current_model)
    letters={k[:3]:a.residue[-1] for k,a in source_atoms.items()}
    for s in list(state.get_or_404().strands):
        positions=[(d.helix_id,bp,d.direction.value) for d in s.domains for bp in _atomistic_domain_bp_range(d,s)]
        assert not s.loops
        patch_strand(s.id,StrandPatchRequest(sequence=''.join(letters.get(k,'N') for k in positions)))
    baseline,_=state.copy_for_persist()
    dest=Path(scratch)/'fully-routed-matching-baseline.nadoc'
    proof=publish(baseline,dest)
    baseline=Design.model_validate_json(dest.read_bytes())
    bm=build(baseline)
    result=dict(publication=proof,commands=list(command_rows(baseline,100000)),
        added_manual_crossovers=len(added),measurement=measure(baseline,bm),
        added_matching_automatic_sites=added_automatic,
        comparison=compare(baseline,source,bm,current_model),source_measurement=measure(source,current_model))
    atoms=ordinary(bm)
    comparisons=[]
    for contact in result['source_measurement']['contacts']:
        keys=[tuple(a['key']) for a in contact['atoms']]
        if not all(k in atoms for k in keys):
            comparisons.append(dict(keys=keys,status='missing_baseline_atom'))
            continue
        p=[unpose(atoms[k],baseline) for k in keys]
        q=[unpose(source_atoms[k],source) for k in keys]
        comparisons.append(dict(keys=keys,status='compared',
            source_distance_nm=contact['distance_nm'],baseline_distance_nm=float(np.linalg.norm(p[0]-p[1])),
            atom_displacement_nm=[float(np.linalg.norm(x-y)) for x,y in zip(p,q)],
            residues_source=[source_atoms[k].residue for k in keys],residues_baseline=[atoms[k].residue for k in keys]))
    result['contact_comparisons']=comparisons
    result['contact_atom_differences']=stats([v for c in comparisons if c['status']=='compared' for v in c['atom_displacement_nm']])
    return result


def run(path, output, scratch, match_current=False):
    from backend.api import headless_build as hb, state
    from backend.api.routes_cluster_join import preview, apply
    from backend.core.models import Design, LatticeType
    from backend.core.part_history_proof import command_rows
    from backend.core.join_end_side import EndSideJoinRequest
    from scripts.agent_structure_guard import publish
    from scripts.compare_hc_join_extrusion import build, measure
    raw=path.read_bytes()
    source=Design.model_validate_json(raw)
    rows=list(command_rows(source,100000))
    result=dict(source=str(path),sha256=hashlib.sha256(raw).hexdigest(),
        purpose='Fully routed baseline versus actual native Join; descriptive contact counts, no new simulation gate.',
        source_first_three_commands=rows[:3])
    def save():
        output.write_text(json.dumps(result,indent=2)+'\n')
    save()
    with hb.scratch_session():
        p=rows[0][2]
        hb.create_bundle(p['cells'],p['length_bp'],lattice=LatticeType.HONEYCOMB,
            name='__e2e__HC2 fully routed Join comparison',ligate_adjacent=True)
        p=rows[1][2]
        hb.extrude_segment(p['cells'],p['length_bp'],0,ligate_adjacent=True)
        hb.auto_scaffold()
        for s in list(state.get_or_404().scaffolds()):
            hb.assign_scaffold_sequence(strand_id=s.id)
        hb.full_autostaple()
        before,_=state.copy_for_persist()
        before_path=Path(scratch)/'before.nadoc'
        proof=publish(before,before_path)
        before=Design.model_validate_json(before_path.read_bytes())
        bm=build(before)
        result['before']=dict(publication=proof,commands=list(command_rows(before,100000)),
            measurement=measure(before,bm),scaffolds=len(before.scaffolds()),staples=len(before.staples()))
        save()
        print('Fully routed baseline:',len(before.crossovers),'crossovers;',
              len(result['before']['measurement']['contacts']),'raw close-contact pairs;',
              len(before.scaffolds()),'scaffolds',flush=True)
        if match_current:
            result['matched_current']=match_current_routing(source,build(source),before,rows,scratch)
            result['status']='fully_routed_baseline_compared_to_saved_join'
            result['source_unchanged']=path.read_bytes()==raw
            assert result['source_unchanged']
            save()
            print('Full matched baseline:',result['matched_current']['contact_atom_differences'],flush=True)
            print('All shared connectors:',result['matched_current']['comparison']['unchanged_chemistry_connector_atoms'],flush=True)
            return
        p={k:v for k,v in rows[2][2].items() if k in EndSideJoinRequest.model_fields}
        groups=before.cluster_transforms
        first_ids={h.id for h in source.helices[:14]}
        second_ids={h.id for h in source.helices[14:]}
        p.update(fixed_cluster_id=next(c.id for c in groups if set(c.helix_ids)==first_ids),
                 moving_cluster_id=next(c.id for c in groups if set(c.helix_ids)==second_ids),
                 expected_design_id=before.id,expected_revision=state.revision(),preview_token=None)
        body=EndSideJoinRequest.model_validate(p)
        start=perf_counter()
        report=preview(body)
        result['preview']={k:v for k,v in report.items() if k not in ('geometry_component','component','geometry')}
        result['preview_geometry']=report.get('geometry')
        result['preview_seconds']=perf_counter()-start
        save()
        if not report.get('valid'):
            result['status']='native_join_rejected'
            print('Native Join rejected:',report.get('errors'),flush=True)
        else:
            apply(body.model_copy(update={'preview_token':report.get('preview_token') or report['token']}))
            after,_=state.copy_for_persist()
            after_path=Path(scratch)/'after.nadoc'
            proof=publish(after,after_path)
            after=Design.model_validate_json(after_path.read_bytes())
            am=build(after)
            result['after']=dict(publication=proof,commands=list(command_rows(after,100000)),
                measurement=measure(after,am),scaffolds=len(after.scaffolds()),staples=len(after.staples()))
            result['comparison']=compare(before,after,bm,am)
            result['status']='compared'
            print('After Join:',len(after.crossovers),'crossovers;',
                  result['comparison']['unchanged_chemistry_connector_atoms'],flush=True)
        result['source_unchanged']=path.read_bytes()==raw
        assert result['source_unchanged']
        save()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--match-current-routing',action='store_true')
    args=parser.parse_args()
    if args.output.exists():
        parser.error('Use a fresh output path')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    from scripts.run_deformation_history_e2e import storage_parent
    scratch=None
    try:
        with tempfile.TemporaryDirectory(prefix='nadoc-hc-routed-join-',dir=storage_parent()) as scratch:
            os.environ.update(NADOC_WORKSPACE=scratch+'/workspace',NADOC_DISPLAY_CACHE_DIR=scratch+'/display',
                              NADOC_DISABLE_SESSION_CACHE='1',NADOC_CORNER_WORKER='1')
            run(args.source,args.output,scratch,args.match_current_routing)
    finally:
        if args.output.exists():
            r=json.loads(args.output.read_text())
            r['scratch_removed']=scratch is None or not Path(scratch).exists()
            args.output.write_text(json.dumps(r,indent=2)+'\n')


if __name__=='__main__':
    main()
