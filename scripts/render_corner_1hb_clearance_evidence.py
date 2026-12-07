"""Shared intersection-frame comparison of original failures and recorded repairs."""
import json
import os
from pathlib import Path
import tempfile

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from scripts.study_corner_1hb_neighbor_interpolation import load
from scripts.benchmark_corner_warm_start import coordinates

ROOT=Path('.development-artifacts/corner-1hb-clearance-repairs-v1')
NAMES=['square-a40-FORWARD-in30-out2','hc-a120-FORWARD-in5-out0','hc-a150-FORWARD-in5-out7']


def main():
    fig=plt.figure(figsize=(12,12));evidence=[]
    for row,name in enumerate(NAMES):
        selected=json.loads((ROOT/'cases'/name/'complete.json').read_text())['attempts'][-1]
        target=ROOT/'cases'/name/f"attempt-{selected['attempt']}"
        states=[]
        for folder in (ROOT/'originals'/name,target):
            _,model,r,z,_=load(folder)
            construction=json.loads((folder/'recipe.json').read_text())['construction']
            if r['status']=='solved':tag='accepted_local';audit=r['final_audit']
            else:
                def rank(t):
                    s=t['audit']['strict'];w=t['audit']['whole']
                    return int(not s['backbone_bonds_pass'])+int(not s['bridge_angles_pass']),len(w['clashes'])+len(w['piercings']),len(w['piercings'])
                trial=min(r['trials'],key=rank);tag=trial['tag'];audit=trial['audit']
            xyz=coordinates(model);xyz[r['local_atom_serials']]=z[tag]
            states.append((model,r,xyz,audit,construction))
        all_local=np.concatenate([s[2][s[1]['local_atom_serials']] for s in states]);center=all_local.mean(0);radius=np.ptp(all_local,axis=0).max()/2+.7
        for col,(model,r,xyz,audit,construction) in enumerate(states):
            ax=fig.add_subplot(3,2,row*2+col+1,projection='3d')
            visible=set(np.flatnonzero(np.max(np.abs(xyz-center),axis=1)<=radius))
            for a,b in model.bonds:
                if a in visible and b in visible:ax.plot(*xyz[[a,b]].T,color='#82929a',lw=.6)
            moving=sorted(set(r['movable_atom_serials'])&visible);ax.scatter(*xyz[moving].T,s=6,color='#167a9b')
            for hit in audit['whole']['clashes']:
                ids=hit['serials'];ax.plot(*xyz[ids].T,color='#d62728',lw=3);ax.scatter(*xyz[ids].T,color='#d62728',s=20)
            for hit in audit['whole']['piercings']:
                ax.plot(*xyz[hit['bond_serials']].T,color='#d62728',lw=3)
                ring=hit['ring_serials'];ax.plot(*xyz[ring+[ring[0]]].T,color='#d62728',lw=1.5)
            ax.set(xlim=(center[0]-radius,center[0]+radius),ylim=(center[1]-radius,center[1]+radius),zlim=(center[2]-radius,center[2]+radius))
            ax.set_box_aspect((1,1,1));ax.view_init(22,-65);ax.set_axis_off()
            ax.set_title(name+'\n'+('Previous failed fit' if col==0 else 'Recorded clearance repair')+f"\nTip offsets {construction['retained_offsets_bp']} bp; inserts {construction['insert_counts']}",fontsize=9)
        evidence.append(dict(name=name,before=states[0][3],after=states[1][3],before_construction=states[0][4],after_construction=states[1][4],source=str(target)))
    fig.suptitle('A/B diagnostic — not an authored design or approved production geometry\nSame intersection frame and camera. Blue: movable join atoms; red: detected clashes/piercings.\nNative recorded tip resizing and insert changes;32bp duplex retained on each arm.',fontsize=11)
    fig.tight_layout(rect=(0,0,1,.93));fig.savefig(ROOT/'comparison.png',dpi=150)
    (ROOT/'comparison.json').write_text(json.dumps(evidence,indent=2)+'\n')


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='nadoc-clearance-review-') as cache:
        os.environ['NADOC_DISPLAY_CACHE_DIR']=cache;main()
