"""Read-only, atom-identity diagnostic of recorded HC Join routing stages."""
import argparse,gzip,hashlib,json,os,sys,tempfile,time
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))


def diagnose(campaign,case,out):
    import numpy as np
    from backend.api import headless_build as hb,state
    from backend.core.models import LatticeType
    from backend.api.routes_display_geometry import _display_atomistic_model
    from backend.core.atomistic import _build_sequence_map
    from backend.core.atomistic_clash_display import atomistic_clash_report
    from backend.core.piercing_display import display_piercings
    from backend.core.ring_piercing import model_piercings
    from backend.core.scaffold_corner_preservation import identity,membership,clear_cache,source_key,_BACKBONE
    from scripts.qualify_hc_corner_context import replay
    from experiments.hc_join_angle_candidate import expanded_angles
    from scripts.benchmark_hc_join_full_panel import dump
    from scripts.benchmark_corner_warm_start import clear
    recipe=json.loads((campaign/'recipe.json').read_text())
    path=campaign/'expanded'/case/'process.json.gz';raw=path.read_bytes();records=json.loads(gzip.decompress(raw))
    result={'case':case,'input_sha256':hashlib.sha256(raw).hexdigest(),'stages':{},'comparisons':{},'process':'Replay original recorded native commands; cold native display build at each stage. No geometry edits or candidate placement.'}
    saved={}
    with expanded_angles(recipe['expanded_table']),hb.scratch_session(LatticeType.HONEYCOMB):
        for stage in ('joined','scaffold','sequence_only','staple'):
            start=time.perf_counter()
            if stage=='sequence_only':
                state.load_design(saved['scaffold'][0].model_copy(deep=True))
                hb.assign_scaffold_sequence();hb.assign_staple_sequences()
                d=state.get_or_404()
                from scripts.benchmark_hc_join_full_panel import history
                out.mkdir(parents=True,exist_ok=True)
                with gzip.open(out/(case+'-sequence-only-process.json.gz'),'wt') as stream:json.dump(history(d),stream)
            else:d=replay(records[stage]);state.load_design(d)
            clear();clear_cache()
            model=_display_atomistic_model(d)
            keys=[identity(a)[:-1] for a in model.atoms]
            assert len(set(keys))==len(keys),'Atom identity is ambiguous'
            index={k:i for i,k in enumerate(keys)}
            xyz=np.array([[a.x,a.y,a.z] for a in model.atoms]);owned=set().union(*(ids for link,ids,mov in membership(d,model)))
            types={s.id:s.strand_type.value for s in d.strands}
            clash=atomistic_clash_report(model);pierce=model_piercings(model,max_report=10000)
            result['stages'][stage]={'atoms':len(keys),'sequence_map_sites':len(_build_sequence_map(d)),
                'assigned_strands':sum(bool(s.sequence) for s in d.strands),'residue_counts':dict(Counter(a.residue for a in model.atoms if a.name=="C1'")),
                'corner_component_atoms':len(owned),'preservation_source':source_key(d),'clashes':clash['count'],'piercings':len(pierce),'seconds':time.perf_counter()-start}
            saved[stage]=(d,model,keys,index,xyz,owned,types,clash,pierce)
        for before,after in [('joined','scaffold'),('scaffold','sequence_only'),('scaffold','staple'),('sequence_only','staple')]:
            bd,bm,bkeys,bi,bxyz,bowned,btypes,bc,bp=saved[before]
            ad,am,akeys,ai,axyz,aowned,atypes,ac,ap=saved[after]
            common=set(bi)&set(ai);statistics={};moved=[];chem_changed=[]
            for k in common:
                i,j=bi[k],ai[k];a,b=bm.atoms[i],am.atoms[j];dist=float(np.linalg.norm(bxyz[i]-axyz[j]))
                if a.name=="C1'" and a.residue!=b.residue:chem_changed.append({'key':k,'before':a.residue,'after':b.residue})
                if dist>1e-9:moved.append((dist,k,i,j))
            for label,predicate in [('all',lambda i,j:True),('corner',lambda i,j:i in bowned or j in aowned),('corner_backbone',lambda i,j:(i in bowned or j in aowned) and am.atoms[j].name in _BACKBONE),('corner_same_chemistry',lambda i,j:(i in bowned or j in aowned) and bm.atoms[i].residue==am.atoms[j].residue),('scaffold_backbone',lambda i,j:atypes.get(am.atoms[j].strand_id)=='scaffold' and am.atoms[j].name in _BACKBONE),('scaffold',lambda i,j:atypes.get(am.atoms[j].strand_id)=='scaffold'),('staple',lambda i,j:atypes.get(am.atoms[j].strand_id)=='staple')]:
                rows=[(k,bi[k],ai[k]) for k in common if predicate(bi[k],ai[k])]
                distances=[float(np.linalg.norm(bxyz[i]-axyz[j])) for k,i,j in rows]
                statistics[label]={'matched_atoms':len(rows),'moved_atoms':sum(v>1e-9 for v in distances),'max_nm':max(distances,default=0)}
            old_edges={tuple(sorted(e)) for e in bm.bonds}
            def atom_info(j):
                a=am.atoms[j];k=akeys[j];i=bi.get(k)
                return {'key':k,'name':a.name,'residue':a.residue,'strand_type':atypes.get(a.strand_id),'corner_component':j in aowned,
                    'xyz_nm':axyz[j].tolist(),'before_xyz_nm':None if i is None else bxyz[i].tolist(),
                    'before_residue':None if i is None else bm.atoms[i].residue,
                    'delta_nm':None if i is None else float(np.linalg.norm(bxyz[i]-axyz[j]))}
            clashes=[{'distance_nm':c['distance_nm'],'atoms':[atom_info(c[s]['serial']) for s in ('a','b')]} for c in ac['clashes']]
            piercings=[]
            for hit in ap:
                old=[bi.get(akeys[j]) for j in hit['bond_serials']]
                existed=all(i is not None for i in old) and tuple(sorted(old)) in old_edges
                piercings.append({'ring_kind':hit['ring_kind'],'bond_existed_before':existed,'bond':[atom_info(j) for j in hit['bond_serials']],'ring':[atom_info(j) for j in hit['ring_serials']]})
            changed_sites=Counter()
            for dist,k,i,j in moved:
                if bm.atoms[i].name=="C1'":changed_sites[(bm.atoms[i].residue,am.atoms[j].residue,atypes.get(am.atoms[j].strand_id),j in aowned)]+=1
            result['comparisons'][before+'-to-'+after]={'statistics':statistics,'added_atom_keys':len(set(ai)-set(bi)),'removed_atom_keys':len(set(bi)-set(ai)),
                'chemistry_changed_sites':chem_changed,'moved_c1_sites':[{'classification':list(k),'count':v} for k,v in changed_sites.items()],
                'largest_movements':[{'distance_nm':dist,**atom_info(j)} for dist,k,i,j in sorted(moved,key=lambda r:r[0],reverse=True)[:15]],'clashes_after':clashes,'piercings_after':piercings}
        out.mkdir(parents=True,exist_ok=True);dump(out/(case+'.json'),result)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('campaign',type=Path);p.add_argument('case');p.add_argument('output',type=Path);a=p.parse_args()
    assert os.environ.get('NADOC_VALIDATION_SCOPE')=='1'
    with tempfile.TemporaryDirectory(prefix='nadoc-hc-motion-') as scratch:
        os.environ.update(NADOC_WORKSPACE=scratch+'/workspace',NADOC_DISPLAY_CACHE_DIR=scratch+'/cache',NADOC_DISABLE_SESSION_CACHE='1',NADOC_CORNER_WORKER='1',NADOC_RUNPOD_AUTOCONNECT='0')
        r=diagnose(a.campaign.resolve(),a.case,a.output.resolve())
        print(json.dumps({'case':r['case'],'stages':r['stages'],'comparisons':{k:{x:v[x] for x in ['statistics','added_atom_keys','removed_atom_keys','moved_c1_sites']} for k,v in r['comparisons'].items()}},indent=2))
