"""Shared-frame diagnostic comparison of failed fits and neighbor-seeded repairs."""
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def main(root):
    summary=json.loads((root/'summary.json').read_text()); metrics=[]
    fig=plt.figure(figsize=(15,3.2*len(summary)))
    for row,entry in enumerate(summary):
        name=entry['name']; r=json.loads((root/name/'report.json').read_text())
        old=json.loads((root/'inputs'/name/'report.json').read_text())
        old_arrays=np.load(root/'inputs'/name/'coordinates.npz'); arrays=np.load(root/name/'coordinates.npz')
        def rank(t):
            a=t['audit'];s=a['strict'];w=a['whole']
            return (int(not s['backbone_bonds_pass'])+int(not s['bridge_angles_pass']),len(w['clashes'])+len(w['piercings']),len(w['piercings']))
        baseline=min(old['trials'],key=rank)
        passing=[t for t in r['trials'] if t['audit']['passed']]
        if not passing:
            metrics.append(dict(name=name,repaired=False,reason='No passing compatible interpolation'));continue
        best=min(passing,key=lambda t:t['volume_nm3'])
        before=old_arrays[baseline['tag']]; after=arrays[best['tag']]
        axis=best['tag'].split('-refit')[0]; mid=arrays[axis+'-interpolated']
        ids=r['local_atom_serials']; moving=[i for i,s in enumerate(ids) if s in r['movable_atom_serials']]
        defective=set()
        for hit in baseline['audit']['whole']['piercings']:
            defective.update(hit['bond_serials']+hit['ring_serials'])
        marked=[i for i,s in enumerate(ids) if s in defective]
        center=np.mean(np.vstack([before,after]),axis=0);extent=max(np.ptp(np.vstack([before,after]),axis=0))/2+.2
        for col,(title,xyz) in enumerate([('Previous failed fit',before),('Interpolated seed',mid),('Validated local refit',after)]):
            ax=fig.add_subplot(len(summary),3,row*3+col+1,projection='3d')
            for a,b in r['local_bonds']:
                ax.plot(*xyz[[a,b]].T,color='#aaaaaa',lw=.45)
            ax.scatter(*xyz[moving].T,s=3,color='#167a9b')
            if col==0:ax.scatter(*xyz[marked].T,s=7,color='#d62728')
            if col==2:
                for a,b in zip(before[moving],after[moving]):ax.plot(*np.array([a,b]).T,color='#d18a19',alpha=.3,lw=.45)
            ax.set(xlim=(center[0]-extent,center[0]+extent),ylim=(center[1]-extent,center[1]+extent),zlim=(center[2]-extent,center[2]+extent))
            ax.set_box_aspect((1,1,1));ax.view_init(22,-60);ax.set_axis_off()
            ax.set_title(name+'\n'+title,fontsize=8)
        metrics.append(dict(name=name,repaired=True,selected=best['tag'],baseline_tag=baseline['tag'],
            before_audit=baseline['audit'],after_audit=best['audit'],
            max_displacement_nm=float(np.linalg.norm(after-before,axis=1).max()),
            rms_displacement_nm=float(np.sqrt(np.mean(np.sum((after[moving]-before[moving])**2,axis=1)))),
            before_volume_nm3=baseline['volume_nm3'],after_volume_nm3=best['volume_nm3'],
            replay_max_delta_nm=r['replay_max_delta_nm']))
    fig.suptitle('A/B diagnostic — not an authored design or approved production geometry\nBlue: movable join atoms. Red: atoms in prior piercing reports. Gold: displacement from prior failed fit.\nFixed duplex geometry and connectivity unchanged. Full atom identities and defect records accompany this image.',fontsize=11)
    fig.tight_layout(rect=(0,0,1,.97));fig.savefig(root/'comparison.png',dpi=140);plt.close(fig)
    (root/'comparison.json').write_text(json.dumps(metrics,indent=2)+'\n')


if __name__=='__main__':main(Path(sys.argv[1]))
