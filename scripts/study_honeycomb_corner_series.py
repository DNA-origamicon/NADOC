"""Native 6HB angle series; inspect evidence before guarded part publication.

The two-stage interactive boundary keeps authored parts in memory until review.
Only numeric reports/plots are written before publication, never bypass snapshots.
"""
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter
from unittest.mock import patch

import numpy as np

ROOT = Path('workspace/Shared Designs/Corner Studies/Honeycomb 6HB')
CELLS = [(0,1),(1,1),(1,2),(1,3),(0,3),(0,2)]


def run():
    from backend.api import headless_build as hb, state
    from backend.api.routes_corner import CreateCornerRequest, create_corner
    from backend.core.models import Design, LatticeType
    from backend.core.atomistic import build_atomistic_model
    from experiments.corner_lookup import lookup_screen
    from experiments.corner_endpoint_templates import NativeEndpointIndex, compare_endpoints
    from scripts.cluster_corner_angles import fitted_cloud
    from scripts.agent_bond_review import bond_report
    from scripts.agent_structure_guard import publish, audit
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Line3DCollection
    from hashlib import sha256
    ROOT.mkdir(parents=True, exist_ok=True)
    designs = {}; rows = []; previous = None
    for angle in range(45,91,5):
        title = f'HC 6HB - Corner {angle}deg - direction 0 - bp84'
        target = ROOT / (title + '.nadoc')
        if target.exists():
            raise FileExistsError(target)
        folder = ROOT / 'review' / str(angle)
        folder.mkdir(parents=True, exist_ok=True)
        start = perf_counter()
        # Suppress asynchronous display scheduling only; use the actual native
        # authoring handlers and canonical synchronous model for this study.
        with patch('backend.api.corner_background.ensure', return_value='study-no-worker'):
            with hb.scratch_session(LatticeType.HONEYCOMB):
                hb.create_bundle(CELLS,168,lattice=LatticeType.HONEYCOMB,name=title,
                                 separate_fresh_extrusions=False)
                hb.add_cluster('HC 6HB corner study',[h.id for h in state.get_or_404().helices])
                before, revision = state.copy_for_persist()
                cluster = next(c for c in before.cluster_transforms if c.name=='HC 6HB corner study')
                create_corner(CreateCornerRequest(cluster_id=cluster.id,position_bp=84,
                    angle_deg=angle,direction_deg=0,expected_design_id=before.id,expected_revision=revision))
                design = state.get_or_404().model_copy(deep=True)
        construction_seconds = perf_counter()-start
        start = perf_counter(); model = build_atomistic_model(design)
        fit_seconds = perf_counter()-start
        screen = lookup_screen(design,model)
        report = bond_report(design)
        (folder/'bond-report.json').write_text(json.dumps(report,indent=2))
        index = NativeEndpointIndex(design,model); motifs=[]; current=[]
        for pair in index.pairs:
            anchor = index.candidates(pair,max_retreat=0)[0]
            fitted = fitted_cloud(index,pair,anchor,model)
            links = sorted(index.pairs[pair],key=lambda l:pair.index(l.three_prime_helix_id))
            motif={'helix_labels':[index.labels[h] for h in pair],
                   'tips_bp':[[l.three_prime_bp,l.five_prime_bp] for l in links],
                   'insert_lengths':[len(l.extra_bases) for l in links]}
            current.append((anchor,fitted,motif)); motifs.append(motif)
        comparisons=[]
        for i,(a,fa,ma) in enumerate(current):
            for j,(b,fb,mb) in enumerate(current[:i]):
                match=compare_endpoints(a,b)
                comparisons.append({'motifs':[j,i], 'anchor_max_nm':match['max_nm'] if match else None,
                                    'same_insert_lengths':ma['insert_lengths']==mb['insert_lengths']})
        transitions=[]
        if previous:
            for (a,fa,ma),(b,fb,mb) in zip(previous,current):
                match=compare_endpoints(a,b)
                delta=fa[1]@match['rotation']+match['translation']-fb[1] if match and fa[0]==fb[0] else None
                transitions.append({'helix_labels':mb['helix_labels'],
                    'tips_changed':ma['tips_bp']!=mb['tips_bp'],
                    'inserts_changed':ma['insert_lengths']!=mb['insert_lengths'],
                    'anchor_max_nm':match['max_nm'] if match else None,
                    'fit_rmsd_nm':float(np.sqrt(np.mean(np.sum(delta**2,axis=1)))) if delta is not None else None})
        previous=current
        xyz=np.array([(a.x,a.y,a.z) for a in model.atoms]); labels=index.labels
        seam_ids={l.id for l in design.forced_ligations}
        colors=plt.get_cmap('tab10')
        link_colors={l.id:colors(k) for k,p in enumerate(index.pairs) for l in index.pairs[p]}
        fig=plt.figure(figsize=(12,5),layout='constrained')
        for panel,zoom in enumerate((False,True),1):
            ax=fig.add_subplot(1,2,panel,projection='3d');segments=[];shades=[]
            for i,j in model.bonds:
                a,b=model.atoms[i],model.atoms[j]; seam=a.crossover_id or b.crossover_id
                if zoom and seam not in seam_ids: continue
                if not zoom and not seam and a.name!="O5'" and b.name!="O5'":continue
                segments.append(xyz[[i,j]]);shades.append(link_colors.get(seam,'#999999'))
            ax.add_collection3d(Line3DCollection(segments,colors=shades,linewidths=.6))
            pts=np.concatenate(segments);lo,hi=pts.min(0),pts.max(0);center=(lo+hi)/2;span=max(hi-lo)*.55
            ax.set(xlim=(center[0]-span,center[0]+span),ylim=(center[1]-span,center[1]+span),zlim=(center[2]-span,center[2]+span),title='Seam detail' if zoom else 'Full native bundle')
            ax.set_box_aspect((1,1,1));ax.view_init(elev=24,azim=-60)
        fig.suptitle(title);fig.savefig(folder/'native-inspection.png',dpi=140);plt.close(fig)
        census={'motifs':motifs,'deformations':[d.model_dump(mode='json') for d in design.deformations],
                'connections':[{'from_label':labels[l.three_prime_helix_id],'to_label':labels[l.five_prime_helix_id],
                               'from_bp':l.three_prime_bp,'to_bp':l.five_prime_bp,'insert_length':len(l.extra_bases)} for l in design.forced_ligations]}
        (folder/'junction-census.json').write_text(json.dumps(census,indent=2))
        row={'angle_deg':angle,'construction_seconds':construction_seconds,'native_fit_seconds':fit_seconds,
             'screen':screen,'motifs':motifs,'within_angle_pairs':comparisons,'transition_from_previous':transitions,
             'report_summary':report['report']}
        rows.append(row);designs[angle]=(design,target,folder)
        (ROOT/'analysis.json').write_text(json.dumps({'length_bp':168,'position_bp':84,'direction_deg':0,
            'cases':rows,'limitations':['Native geometry only; no repair candidates applied.','Single phase/direction; unknown sequences; no simulation qualification.']},indent=2))
        print(json.dumps({'angle':angle,'fit_seconds':fit_seconds,'screen':screen,'motifs':motifs}),flush=True)
    print('READY FOR VISUAL AND NUMERIC REVIEW. Write exact receipts, then enter publish.',flush=True)
    if input().strip() != 'publish': raise ValueError('Publication cancelled; no part written')
    results=[]
    for angle,(design,target,folder) in designs.items():
        receipt=folder/'publication-review.json'
        result=publish(design,target,bond_review=receipt)
        reopened=Design.model_validate_json(target.read_text())
        verified=audit(reopened,bond_review=receipt)
        results.append({'angle_deg':angle,'file':target.name,'sha256':sha256(target.read_bytes()).hexdigest(),
                        'publication':result,'reopened_audit':verified})
        print('PUBLISHED AND REPLAYED',target,flush=True)
    (ROOT/'publication.json').write_text(json.dumps(results,indent=2))


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='nadoc-hc-corners-') as scratch:
        os.environ.update(NADOC_WORKSPACE=str(Path(scratch)/'workspace'),NADOC_DISPLAY_CACHE_DIR=str(Path(scratch)/'cache'),NADOC_DISABLE_SESSION_CACHE='1',NADOC_CORNER_WORKER='1')
        print('Scratch:',scratch,flush=True)
        run()
    assert not Path(scratch).exists()
