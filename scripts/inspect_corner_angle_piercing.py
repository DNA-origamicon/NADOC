"""Reproduce the native 85-degree depth screening flag without publishing a part."""
import json
import os
from pathlib import Path
import tempfile


def main():
    from scripts.scan_corner_angle_steps import native_design
    from backend.core.atomistic import build_atomistic_model
    from backend.core.ring_piercing import piercing_report
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    root=Path('.development-artifacts/corner-angle-5deg')
    design,source=native_design(85,False)
    model=build_atomistic_model(design)
    report=piercing_report(design,model=model,max_report=100)
    labels={h.id:h.label if h.label is not None else i for i,h in enumerate(design.helices)}
    xyz=np.array([(a.x,a.y,a.z) for a in model.atoms])
    def identify(serial):
        a=model.atoms[serial]
        return {'helix_label':labels.get(a.helix_id),'bp':a.bp_index,'direction':a.direction,
                'atom':a.name,'insert_index':a.extra_base_k,'xyz_nm':xyz[serial].tolist()}
    details=[]
    fig=plt.figure(figsize=(10,5),layout='constrained')
    for i,row in enumerate(report['pierced']):
        details.append({'bond':[identify(s) for s in row['bond_serials']],
                        'ring':[identify(s) for s in row['ring_serials']]})
        ax=fig.add_subplot(1,max(1,len(report['pierced'])),i+1,projection='3d')
        ring=row['ring_serials'];bond=row['bond_serials']
        rp=xyz[ring+[ring[0]]];bp=xyz[bond]
        ax.plot(*rp.T,color='#0077b6',marker='o',label=row['ring_kind']+' ring')
        ax.plot(*bp.T,color='#d55e00',marker='o',lw=3,label='Piercing bond')
        for s in ring+bond:
            a=model.atoms[s];ax.text(*xyz[s],a.name,fontsize=7)
        points=xyz[ring+bond];center=points.mean(0);span=max(np.ptp(points,axis=0))*.65
        ax.set(xlim=(center[0]-span,center[0]+span),ylim=(center[1]-span,center[1]+span),
               zlim=(center[2]-span,center[2]+span),xlabel='x (nm)',ylabel='y (nm)',zlabel='z (nm)',
               title=f'Native 85° depth — flag {i+1}')
        ax.set_box_aspect((1,1,1));ax.legend(fontsize=7)
    fig.savefig(root/'85-depth-ring-flags.png',dpi=160)
    (root/'85-depth-ring-flags.json').write_text(json.dumps({'source':source,'report':report,'visible_details':details},indent=2))
    print(json.dumps({'count':report['n_pierced'],'details':details}),flush=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='nadoc-angle-flag-') as scratch:
        os.environ['NADOC_WORKSPACE']=str(Path(scratch)/'workspace')
        os.environ['NADOC_DISPLAY_CACHE_DIR']=str(Path(scratch)/'display')
        os.environ['NADOC_DISABLE_SESSION_CACHE']='1'
        main()
    assert not Path(scratch).exists()
