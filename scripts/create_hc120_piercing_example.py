"""Author the requested native 120-degree Join example and audit publication."""
import json
import os
from pathlib import Path
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.benchmark_hc_join_full_panel import CELLS,dump,geometry
from scripts.run_deformation_history_e2e import storage_parent

def main():
    output=ROOT/'.development-artifacts/hc120-piercing-example'
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='nadoc-hc120-author-',dir=storage_parent()) as scratch:
        os.environ.update(NADOC_WORKSPACE=scratch+'/workspace',NADOC_DISPLAY_CACHE_DIR=scratch+'/cache',NADOC_DISABLE_SESSION_CACHE='1',NADOC_CORNER_WORKER='1',NADOC_RUNPOD_AUTOCONNECT='0',NADOC_SHARE_AUTOSTART='0')
        from backend.api import headless_build as hb,state
        from backend.api.doc_context import _skip_geometry
        from backend.core.models import LatticeType,Design
        from backend.api.headless_join import EndToSide
        from scripts.agent_structure_guard import publish,audit
        with hb.scratch_session(LatticeType.HONEYCOMB):
            token=_skip_geometry.set(True)
            try:
                d=hb.create_bundle(CELLS,224,lattice=LatticeType.HONEYCOMB,name='T-shape_HC_120deg_pierce')
                host=d.cluster_transforms[0].id
                hb.rename_cluster(host,'Crossbar')
                d=hb.extrude_segment([(r,c+12) for r,c in CELLS],189,0)
                stem=next(c.id for c in d.cluster_transforms if c.id!=host)
                hb.rename_cluster(stem,'Stem')
                join=(EndToSide().select_side_cluster(host).select_side('hc-6').select_end_cluster(stem).select_end('end').set_attachment_bp(111).set_corner_depth(1).set_rotation_deg(0).set_intersection_angle(120))
                choices=join.arrangements();join.select_arrangement(choices['arrangements'][0]['id'])
                preview=join.preview();assert preview['valid'],preview.get('errors')
                join.apply()
                stages={'joined':geometry(state.get_or_404(),output,'joined')}
                hb.auto_scaffold();stages['scaffold']=geometry(state.get_or_404(),output,'scaffold')
                hb.full_autostaple();stages['staple']=geometry(state.get_or_404(),output,'staple')
                dump(output/'stages.json',stages)
                assert [stages[k]['piercings'] for k in ('joined','scaffold','staple')]==[0,0,1],stages
                d,_=state.copy_for_persist()
                from scripts.agent_bond_review import bond_report
                envelope=bond_report(d)
                dump(output/'bond-report.json',envelope)
                inventory={'clusters':[c.model_dump(mode='json') for c in d.cluster_transforms],
                    'forced_ligations':[c.model_dump(mode='json') for c in d.forced_ligations],
                    'join_bridges':preview['bridges']}
                dump(output/'junction-inventory.json',inventory)
                from backend.api.routes_display_geometry import _display_atomistic_model
                import matplotlib
                matplotlib.use('Agg')
                import matplotlib.pyplot as plt
                model=_display_atomistic_model(d)
                fig=plt.figure(figsize=(12,6));ax=fig.add_subplot(121,projection='3d');detail=fig.add_subplot(122,projection='3d')
                ordinary=[a for a in model.atoms if a.name=="O5'" and not a.crossover_id]
                ax.scatter([a.x for a in ordinary],[a.y for a in ordinary],[a.z for a in ordinary],s=.5,c='#aaaaaa',alpha=.4)
                for bridge in preview['bridges']:
                    aa=[a for a in model.atoms if a.crossover_id==bridge['id'] and a.name=="O5'"]
                    aa.sort(key=lambda a:a.extra_base_k)
                    ax.plot([a.x for a in aa],[a.y for a in aa],[a.z for a in aa],lw=2)
                hit=json.loads((output/'staple-toggle.json').read_text())['piercing']['hits'][0]
                for atoms,color in [(hit['ring'],'#2875b5'),(hit['bond'],'#cc3333')]:
                    pts=[a['position'] for a in atoms]
                    if color=='#2875b5':pts=pts+[pts[0]]
                    detail.plot(*zip(*pts),color=color,marker='o')
                ax.set_title('Native HC120: full backbone and Join inserts')
                detail.set_title('Known inspection defect: H27 insert / H10 bp101')
                for axis in (ax,detail):
                    axis.set_xlabel('x (nm)');axis.set_ylabel('y (nm)');axis.set_zlabel('z (nm)')
                fig.tight_layout();fig.savefig(output/'bond-review.png',dpi=160);plt.close(fig)
                print('REVIEW_READY',flush=True)
                import time
                deadline=time.monotonic()+1800
                receipt=output/'bond-review-receipt.json'
                while not receipt.exists():
                    if time.monotonic()>deadline:raise TimeoutError('Bond review receipt not supplied')
                    time.sleep(1)
                target=ROOT/'.nadoc-workspace/Join Tests/T-shape_HC_120deg_pierce.nadoc'
                proof=publish(d,target,bond_review=receipt)
                reopened=Design.model_validate_json(target.read_text())
                proof['reopened_audit']=audit(reopened,bond_review=receipt)
                dump(output/'publication.json',proof)
                print(json.dumps(dict(path=str(target),stages=stages,publication=proof),default=str),flush=True)
            finally:_skip_geometry.reset(token)
if __name__=='__main__':main()
