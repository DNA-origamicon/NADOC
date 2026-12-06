"""Native-model evidence and summary figure for the seven padded HC rejections.

Run under validation_guard.sh. Native Extrude/Move histories and the unchanged
Join preview's recorded candidate are independently replayed. No part is saved,
no failed Join is applied, and the observer never changes a geometry verdict.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import gzip
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EVIDENCE = ROOT/'.development-artifacts/join-honeycomb-rejections'
INPUT = ROOT/'.development-artifacts/join-honeycomb-length'
FIGURES = ROOT/'docs/performance/figures'


def capture():
    from scripts.run_deformation_history_e2e import storage_parent
    from scripts.benchmark_join_honeycomb import dump, history
    import numpy as np
    EVIDENCE.mkdir(exist_ok=True)
    records, processes = [], {}
    with tempfile.TemporaryDirectory(prefix='nadoc-hc-rejection-figure-', dir=storage_parent()) as scratch:
        os.environ.update(NADOC_WORKSPACE=scratch+'/workspace', NADOC_DISPLAY_CACHE_DIR=scratch+'/cache',
                          NADOC_DISABLE_SESSION_CACHE='1', NADOC_RUNPOD_AUTOCONNECT='0', NADOC_SHARE_AUTOSTART='0')
        dump(EVIDENCE/'inventory.json',dict(scratch=scratch,cleanup='owned TemporaryDirectory'))
        from backend.api import headless_build as hb, part_corner_join_commands as commands
        from backend.api.headless_join import EndToSide
        from backend.api.part_proof_commands import execute, dependencies
        from backend.core.models import LatticeType, Design
        from backend.core.part_history_contract import assess_part_history
        from backend.core.join_end_side import place_end_side, EndSideJoinRequest
        from backend.core.join_t_plan import grouped
        from backend.core.join_oblique import transverse_frame
        from backend.core.join_t_matcher import scaffold_directions, corner_rails
        from backend.core.cluster_join import _geometry
        from backend.core.corner_routing import occupied_duplex_spans
        from tests.test_join_honeycomb import native_source

        def verify(d, key):
            reopened=Design.model_validate_json(d.model_dump_json())
            proof=assess_part_history(reopened,execute=execute,dependencies=dependencies)
            assert proof['status']=='verified', proof
            processes[key]=dict(process=history(reopened),audit=proof)
            return reopened

        def labels(d):
            return {h.id:str(i) if h.label is None or h.label=='' else str(h.label) for i,h in enumerate(d.helices)}

        rows=json.loads((INPUT/'results.json').read_text())
        for result in rows:
            case=result['case']
            if case['length_control']!='padded' or result['status']=='applied':
                continue
            key=case['id']
            print('Capturing',key,flush=True)
            with hb.scratch_session(LatticeType.HONEYCOMB):
                d,h,s=native_source(case['shape'],**case['source_dimensions'])
                d=verify(d,key+'-source')
                join=EndToSide().select_side_cluster(h).select_side(f"hc-{case['face']}").select_end_cluster(s).select_end('end')
                join.set_attachment_bp(case['bp']).set_corner_depth(case['depth']).set_rotation_deg(case['roll'])
                join.set_intersection_angle(case['angle'])
                choices=join.arrangements()
                if result['status']=='precheck-rejected':
                    assert not choices.get('arrangements')
                    # Use native placement's transform as input to the public
                    # Move command, so the illustrated posed source has history.
                    _,placement=place_end_side(d,EndSideJoinRequest(**join.values))
                    pose=placement['construction_steps'][0]['params']
                    posed=hb.transform_cluster(s,translation=pose['translation'],rotation=pose['rotation'],pivot=pose['pivot'],log=True)
                    posed=verify(posed,key+'-posed')
                    ids=set(d.cluster_transforms[0].helix_ids)|set(d.cluster_transforms[1].helix_ids)
                    spans=occupied_duplex_spans(posed.strands)
                    geo=_geometry(posed,ids)
                    origins={hid:(geo[hid,lo,'FORWARD'][1]+geo[hid,hi,'FORWARD'][1])/2 for hid,(lo,hi) in spans.items()}
                    clusters={c.id:c for c in posed.cluster_transforms}
                    host,stem=clusters[h].helix_ids,clusters[s].helix_ids
                    def axis(hid):
                        lo,hi=spans[hid];v=geo[hid,hi,'FORWARD'][1]-geo[hid,lo,'FORWARD'][1]
                        return v/np.linalg.norm(v)
                    u,v=axis(host[0]),axis(stem[0])
                    if (np.mean([origins[i] for i in host],axis=0)-np.mean([origins[i] for i in stem],axis=0))@v<0:v=-v
                    hn,sn,w=transverse_frame(u,v)
                    hg=grouped({i:float(origins[i]@hn) for i in host})
                    sg=grouped({i:float(origins[i]@sn) for i in stem})
                    zero=float(np.mean([origins[i]@w for i in host]))
                    lab=labels(posed);directions=scaffold_directions(posed,spans)
                    def layer(ids):
                        return [dict(label=lab[i],width_nm=float(origins[i]@w)-zero,scaffold_direction=directions[i])
                                for i in sorted(ids,key=lambda j:origins[j]@w)]
                    record=dict(case=case,status=result['status'],errors=result['errors'],
                                host=layer(hg[0][1]),left=layer(sg[0][1]),right=layer(sg[-1][1]))
                    if case['shape']=='hex':
                        links=[]
                        for side,stems in [(-1,sg[0][1]),(1,sg[-1][1])]:
                            for a,b in zip(sorted(hg[0][1],key=lambda i:origins[i]@w),sorted(stems,key=lambda i:origins[i]@w)):
                                for hd,sd,host_from in corner_rails(side,bool(geo[b,spans[b][0],'FORWARD'][2]@v>0)):
                                    ar='scaffold' if directions[a]==hd else 'staple'
                                    br='scaffold' if directions[b]==sd else 'staple'
                                    links.append(dict(arm='left' if side<0 else 'right',host_label=lab[a],stem_label=lab[b],
                                                      host_role=ar,stem_role=br,host_from=host_from))
                        record['directed_links']=links
                    records.append(record)
                    continue
                assert result['status']=='geometry-failed'
                join.select_arrangement(choices['arrangements'][0]['id'])
                observed=[];first=[]
                original=commands.geometry_report
                def observe(candidate,*args,**kwargs):
                    checks=original(candidate,*args,**kwargs)
                    observed.append(checks)
                    if not first:first.append(candidate.model_copy(deep=True))
                    return checks
                commands.geometry_report=observe
                try:report=join.preview()
                finally:commands.geometry_report=original
                assert not report['valid'] and report['geometry']==result['geometry']
                candidate=verify(first[0],key+'-candidate-offset0')
                from backend.core.atomistic import build_atomistic_model
                from backend.core.corner_seam_clashes import find_clashes
                from backend.core.atomistic_validation import CLASH_NM
                model=build_atomistic_model(candidate)
                xyz=np.array([[a.x,a.y,a.z] for a in model.atoms])
                clusters={c.id:set(c.helix_ids) for c in candidate.cluster_transforms}
                host,stem=clusters[h],clusters[s];lab=labels(candidate)
                pairs=[]
                for clash in find_clashes(xyz,np.isfinite(xyz).all(1),model.bonds,CLASH_NM,100000):
                    a,b=[model.atoms[i] for i in clash['serials']]
                    if not ((a.helix_id in host and b.helix_id in stem) or (b.helix_id in host and a.helix_id in stem)):continue
                    pairs.append(dict(distance_nm=clash['distance_nm'],serials=clash['serials'],
                                      atoms=[dict(helix_label=lab[a.helix_id],bp=a.bp_index,direction=str(a.direction),atom=a.name,
                                                  cluster='Crossbar' if a.helix_id in host else 'Stem',position_nm=[a.x,a.y,a.z]) for a in (a,b)]))
                assert len(pairs)==2
                # Native backbone samples retain gaps; no straight bridge is
                # invented between disjoint occupied intervals.
                traces=defaultdict(list)
                for atom in model.atoms:
                    if atom.name!="O5'":continue
                    group=(atom.helix_id,atom.direction,atom.crossover_id)
                    traces[group].append((atom.extra_base_k if atom.crossover_id else atom.bp_index,[atom.x,atom.y,atom.z]))
                paths=[]
                for (hid,_,link),values in traces.items():
                    values.sort(key=lambda row:row[0]);segments=[]
                    for bp,point in values:
                        if not segments or bp-segments[-1][-1][0]>1:segments.append([])
                        segments[-1].append((bp,point))
                    for segment in segments:
                        paths.append(dict(cluster='Crossbar' if hid in host else 'Stem',link=bool(link),
                                          points=[p for _,p in segment]))
                close=set()
                for pair in pairs:
                    center=xyz[pair['serials']].mean(axis=0)
                    close.update(np.flatnonzero(np.linalg.norm(xyz-center,axis=1)<1.3).tolist())
                close=sorted(i for i in close if model.atoms[i].element!='H')
                mapping={v:i for i,v in enumerate(close)}
                local=dict(atoms=[dict(xyz=xyz[i].tolist(),element=model.atoms[i].element,
                                      cluster='Crossbar' if model.atoms[i].helix_id in host else 'Stem') for i in close],
                           bonds=[[mapping[a],mapping[b]] for a,b in model.bonds if a in mapping and b in mapping])
                records.append(dict(case=case,status=result['status'],geometry=report['geometry'],
                                    benchmark_seconds=result['timings']['decision_seconds'],observed=observed,
                                    pairs=pairs,backbone=paths,local=local))
        with gzip.open(EVIDENCE/'native-processes.json.gz','wt') as out:json.dump(processes,out)
        dump(EVIDENCE/'evidence.json',records)
    dump(EVIDENCE/'cleanup.json',dict(scratch=scratch,scratch_removed=not Path(scratch).exists()))
    print('Evidence complete',flush=True)


def render():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from mpl_toolkits.mplot3d.art3d import Line3DCollection
    import numpy as np
    data=json.loads((EVIDENCE/'evidence.json').read_text())
    width=[r for r in data if r['status']=='precheck-rejected' and r['case']['shape']=='rect']
    polarity=next(r for r in data if r['case']['shape']=='hex')
    failure=next(r for r in data if r['status']=='geometry-failed')
    blue,red,orange='#2475b0','#cb4945','#df9828'
    plt.rcParams.update({'font.size':11,'axes.titlesize':13,'font.family':'DejaVu Sans'})
    fig=plt.figure(figsize=(18,12),facecolor='white')
    gs=fig.add_gridspec(3,6,height_ratios=[1.05,1.35,1.8],hspace=.62,wspace=.7,
                        left=.065,right=.97,top=.89,bottom=.065)
    fig.suptitle('Honeycomb End to side: why seven longer-beam cases remain rejected',fontsize=21,x=.05,ha='left',y=.98,weight='bold')
    fig.text(.05,.94,'Native model geometry • Crossbar 222 bp / Stem 127 bp • depth 0.5 • colors identify beams, not polarity',fontsize=13,color='#46505e')
    for index,r in enumerate(width):
        ax=fig.add_subplot(gs[0,index])
        for name,y,color,marker in [('host',2,blue,'o'),('left',1,red,'^'),('right',0,orange,'s')]:
            xs=[a['width_nm'] for a in r[name]]
            ax.scatter(xs,[y]*len(xs),s=85,c=color,marker=marker,zorder=3)
            if name=='host':
                for x in xs:ax.axvline(x,color=blue,alpha=.18,lw=1)
        ax.set_yticks([0,1,2],['End R','End L','Side'] if index==0 else ['','',''])
        ax.set_ylim(-.5,2.6);ax.set_xlim(-6.5,6.5);ax.set_xticks([-6,0,6]);ax.set_xlabel('Common width (nm)',fontsize=9)
        case=r['case'];ax.set_title(f"Side {case['face']+1} · roll {case['roll']}°",fontsize=11,pad=9)
        ax.text(.5,-.48,f"Row counts {len(r['host'])} : {len(r['left'])} : {len(r['right'])}",transform=ax.transAxes,ha='center',fontsize=10)
        for spine in ['top','right','left']:ax.spines[spine].set_visible(False)
        ax.tick_params(axis='y',length=0)
    ax=fig.add_subplot(gs[0,5]);ax.axis('off')
    ax.text(0,1,'A  Width mismatch',fontsize=14,weight='bold',va='top')
    ax.text(0,.8,'Five rectangular cases\n\nSelected half-layer rows\nmust contain equal counts\nat matching widths.\n\nLength cannot correct\nmissing or shifted lanes.',va='top',fontsize=11,linespacing=1.35)
    # Actual six-helix projected row geometry alongside its exact directed rails.
    ax=fig.add_subplot(gs[1,0:2])
    for name,y,color,marker in [('host',2,blue,'o'),('left',1,red,'^'),('right',0,orange,'s')]:
        for a in polarity[name]:
            ax.scatter(a['width_nm'],y,s=140,color=color,marker=marker,zorder=3)
            ax.annotate('H'+a['label'],(a['width_nm'],y),xytext=(0,13),textcoords='offset points',ha='center',fontsize=10)
    for a in polarity['host']:ax.axvline(a['width_nm'],color=blue,alpha=.2)
    ax.set_xlim(-3,3);ax.set_ylim(-.5,2.7);ax.set_yticks([0,1,2],['End R','End L','Side'])
    ax.set_xlabel('Common width (nm)');ax.set_title('B  Hexagonal control: widths align',loc='left',weight='bold')
    ax.text(.5,-.35,'Side 2 · roll 30° · visible helix labels',transform=ax.transAxes,ha='center',fontsize=10)
    for spine in ['top','right']:ax.spines[spine].set_visible(False)
    ax=fig.add_subplot(gs[1,2:6]);ax.axis('off')
    bad=[link for link in polarity['directed_links'] if link['host_role']!=link['stem_role']]
    link=next(link for link in bad if link['arm']=='left' and link['host_role']=='scaffold' and link['host_from'])
    ax.text(0,1,'Directed pairing still swaps strand roles',fontsize=15,weight='bold',va='top')
    ax.text(0,.74,f"Side helix {link['host_label']}   scaffold",color=blue,fontsize=15)
    ax.text(.59,.74,f"End helix {link['stem_label']}   staple",color=red,fontsize=15)
    ax.annotate('',xy=(.55,.76),xytext=(.39,.76),arrowprops=dict(arrowstyle='->',color='#a53b42',lw=2))
    ax.text(.475,.51,"3′ → 5′ is necessary, but these are different strand roles.",ha='center',fontsize=12)
    ax.text(0,.27,'The left arm swaps both roles; the right arm is compatible.\nThis orientation fails the current scaffold/staple continuity rule.',fontsize=12,linespacing=1.5)
    ax.text(0,-.02,'Pairing diagram derived from the native matcher; no rejected bond was created.',fontsize=10,color='#606a75')
    # Native backbone overview, same coordinates as the atom inset.
    ax=fig.add_subplot(gs[2,0:3])
    # Display-only axis permutation puts the crossbar horizontally. Native
    # coordinates and molecular geometry stay unchanged in the evidence.
    allpoints=np.concatenate([np.array(p['points'])[:,[2,0,1]] for p in failure['backbone']])
    origin=allpoints.mean(axis=0)
    screen_x=np.array([1.,.2,0.]);screen_x/=np.linalg.norm(screen_x)
    screen_y=np.array([-.04,.2,1.]);screen_y/=np.linalg.norm(screen_y)
    projection=np.column_stack([screen_x,screen_y])
    for p in failure['backbone']:
        pts=(np.array(p['points'])[:,[2,0,1]]-origin)@projection
        if len(pts)>1:ax.plot(*pts.T,color='#927d62' if p['link'] else blue if p['cluster']=='Crossbar' else red,lw=.65,alpha=.8)
    centers=np.array([np.mean([a['position_nm'] for a in p['atoms']],axis=0) for p in failure['pairs']])
    ax.scatter(*((centers[:,[2,0,1]]-origin)@projection).T,c='#ffc400',edgecolors='black',s=95,zorder=10)
    ax.set_aspect('equal');ax.margins(.06);ax.set_axis_off()
    ax.set_title('C  120° join: native rejected model',loc='left',weight='bold',pad=30)
    ax.text(0,-.1,'Attachment bp143 (former bp80) · two retained-helix clashes\n72.2 s / nine offsets · zero ring piercings in best candidate',transform=ax.transAxes,fontsize=11)
    ax.legend(handles=[Line2D([0],[0],color=blue,label='Crossbar'),Line2D([0],[0],color=red,label='Stem'),
                       Line2D([0],[0],marker='o',color='w',markerfacecolor='#ffc400',markeredgecolor='black',label='Clash sites')],
              loc='upper left',fontsize=10,frameon=False,ncol=3,bbox_to_anchor=(0,1.08))
    ax=fig.add_subplot(gs[2,3:6],projection='3d')
    local=failure['local'];xyz=np.array([a['xyz'] for a in local['atoms']]);origin=centers.mean(0)
    bonds=np.array([[xyz[a]-origin,xyz[b]-origin] for a,b in local['bonds']])
    ax.add_collection3d(Line3DCollection(bonds,colors='#aeb6be',linewidths=1,alpha=.7))
    colors=[blue if a['cluster']=='Crossbar' else red for a in local['atoms']]
    ax.scatter(*(xyz-origin).T,c=colors,s=10,alpha=.7,depthshade=False)
    for i,pair in enumerate(failure['pairs'],1):
        pts=np.array([a['position_nm'] for a in pair['atoms']])-origin
        ax.plot(*pts.T,color='#f6bb00',lw=5)
        ax.scatter(*pts.T,s=95,facecolors='none',edgecolors='#8b6500',linewidths=2,depthshade=False)
    mid=(xyz.max(0)+xyz.min(0))/2-origin;ranges=np.maximum(np.ptp(xyz,axis=0),.5)
    for setter,c,span in zip([ax.set_xlim,ax.set_ylim,ax.set_zlim],mid,ranges):setter(c-span*.6,c+span*.6)
    ax.set_box_aspect(ranges,zoom=1.35);ax.view_init(elev=28,azim=-55);ax.set_axis_off()
    ax.set_title('D  Actual atom contacts (< 0.08 nm cutoff)',loc='left',weight='bold',pad=0)
    text=[]
    for i,pair in enumerate(failure['pairs'],1):
        a,b=pair['atoms'];text.append(f"{pair['distance_nm']:.4f} nm   H{a['helix_label']} bp{a['bp']} {a['atom']} ↔ H{b['helix_label']} bp{b['bp']} {b['atom']}")
    ax.text2D(0,-.08,'\n'.join(text),transform=ax.transAxes,fontsize=10)
    FIGURES.mkdir(exist_ok=True)
    fig.savefig(FIGURES/'join_honeycomb_rejections.png',dpi=180,facecolor='white')
    fig.savefig(FIGURES/'join_honeycomb_rejections.pdf',facecolor='white')
    plt.close(fig)
    import hashlib
    from scripts.benchmark_join_honeycomb import code_state
    baseline=json.loads((INPUT/'code-state.json').read_text())['files']
    current=code_state()['files']
    assert all(current.get(k)==v for k,v in baseline.items() if k.startswith('backend/'))
    process_bytes=(EVIDENCE/'native-processes.json.gz').read_bytes()
    saved=json.loads(gzip.decompress(process_bytes))
    assert len(saved)==14 and all(v['audit']['status']=='verified' for v in saved.values())
    cleanup=json.loads((EVIDENCE/'cleanup.json').read_text())
    assert cleanup['scratch_removed'] and not Path(cleanup['scratch']).exists()
    summary=dict(scope='Native geometry illustration of the seven longer-beam rejections; no solver changes or failed Apply',
                 process_sha256=hashlib.sha256(process_bytes).hexdigest(),native_history_replays_verified=len(saved),
                 backend_unchanged_since_benchmark=True,cleanup_verified=True,
                 records=[{k:v for k,v in row.items() if k not in ('backbone','local')} for row in data],
                 viewing='A/B: measured helix-center widths; C: orthographic projection of native O5-prime backbone samples; D: native heavy atoms and covalent bonds within 1.3 nm of the clashes.',
                 limits='Atomic inset shows the native offset-zero candidate, which is the benchmark best rejected candidate. Failed Join remains unapplied. The projected precheck rows have no invented connectors.',
                 reproduce='OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 bash scripts/validation_guard.sh .venv/bin/python scripts/render_join_honeycomb_rejections.py --capture')
    (FIGURES/'join_honeycomb_rejections.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(dict(width_rows=[{k:r[k] for k in ('case','host','left','right')} for r in width],
                          directed_links=polarity['directed_links'],clashes=failure['pairs']),indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture',action='store_true')
    args=parser.parse_args()
    if args.capture:capture()
    render()
