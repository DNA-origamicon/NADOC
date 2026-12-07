"""Shared-frame scientific review of the isolated HC2 Corner repair."""
import argparse
import gzip
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


FIELDS=('helix_id','bp_index','direction','strand_id','copy_k','crossover_id','extra_base_k','extension_id','ext_k','name')
def key(atom): return tuple(atom.get(k) for k in FIELDS)


def render(folder,output):
    report=json.loads((folder/'report.json').read_text())
    with gzip.open(folder/'atoms.json.gz','rt') as stream: atoms=json.load(stream)
    with np.load(folder/'coordinates.npz') as z: before=z['baseline'];after=z['candidate'];bonds=z['bonds']
    lookup={key(a):i for i,a in enumerate(atoms)}
    hits=report['baseline']['piercing']['hits']
    def index(a):
        k=list(key(a));k[2]=str(k[2]).replace('Direction.','')
        for direction in (k[2],'Direction.'+k[2]):
            k[2]=direction
            if tuple(k) in lookup: return lookup[tuple(k)]
        raise KeyError(a)
    rings=[[index(a) for a in h['ring']] for h in hits]
    crossing=[[index(a) for a in h['bond']] for h in hits]
    implicated=set(i for row in rings+crossing for i in row)
    # Show the two full implicated residues, not a misleading isolated bond.
    residue=lambda a:(a['helix_id'],a['bp_index'],a['direction'],a.get('crossover_id'),a.get('extra_base_k'))
    residues={residue(atoms[i]) for i in implicated}
    selected=[i for i,a in enumerate(atoms) if residue(a) in residues]
    chosen=set(selected);edges=[(i,j) for i,j in bonds if i in chosen and j in chosen]
    center=np.mean(before[sorted(implicated)],axis=0)
    shifted0,shifted1=before-center,after-center
    bound=float(np.max(np.abs(np.r_[shifted0[selected],shifted1[selected]])))+.12
    fig=plt.figure(figsize=(13,4.7),facecolor='white')
    for number,(title,xyz) in enumerate([('Current: 2 ring hits',shifted0),('Candidate: 0 ring hits',shifted1),('Same-frame displacement',shifted1)],1):
        ax=fig.add_subplot(1,3,number,projection='3d')
        if number==3:
            for i,j in edges: ax.plot(*shifted0[[i,j]].T,color='#aeb5bf',lw=1,alpha=.45)
        for i,j in edges:
            moving=bool(atoms[i].get('crossover_id') or atoms[j].get('crossover_id'))
            ax.plot(*xyz[[i,j]].T,color='#257baf' if moving else '#a97c1c',lw=1.7)
        for ids in rings:
            ax.add_collection3d(Poly3DCollection([xyz[ids]],alpha=.17,facecolor='#43a779' if number>1 else '#d85757'))
        colors=[{'O':'#c94545','N':'#4162b1','P':'#8f579b'}.get(atoms[i]['element'],'#606b79') for i in selected]
        ax.scatter(*xyz[selected].T,s=14,c=colors,depthshade=False)
        if number==1:
            for ids in crossing: ax.plot(*xyz[ids].T,color='#e12e38',lw=3.8)
        if number==3:
            for i in sorted(implicated):
                d=shifted1[i]-shifted0[i]
                if np.linalg.norm(d)>.04: ax.quiver(*shifted0[i],*d,color='#279765',arrow_length_ratio=.2,lw=1)
        ax.set(xlim=(-bound,bound),ylim=(-bound,bound),zlim=(-bound,bound),title=title)
        ax.view_init(elev=22,azim=-55);ax.set_box_aspect((1,1,1),zoom=1.45);ax.set_axis_off()
    displacement=np.linalg.norm(after-before,axis=1)
    moved=np.flatnonzero(displacement>1e-12)
    stats=dict(max_displacement_nm=float(displacement.max()),moved_atoms=len(moved),
        allowed_atoms=len(report['repair']['allowed_atoms']),outside_exact=report['repair']['outside_exact'],
        raw_toggle_clashes_before=report['baseline']['toggle']['count'],raw_toggle_clashes_after=report['candidate']['toggle']['count'],
        diagnostic_atomic_contacts_before=report['baseline']['raw_atomic_contacts_diagnostic_only'],
        diagnostic_atomic_contacts_after=report['candidate']['raw_atomic_contacts_diagnostic_only'],
        selected_trial=next(e for e in report['repair']['events'] if e['accepted']),
        independent_regeneration=report['independent_regeneration'])
    fig.suptitle('HC2: Helix 10 bp 59 cytosine / third Corner insert',fontsize=14,y=.96)
    fig.text(.5,.07,'Blue: Corner insert · ochre: fixed duplex residue · red: piercing bonds · green: displacement',ha='center',fontsize=10)
    fig.text(.5,.025,'A/B diagnostic — not an authored design or approved production geometry. Topology and bonds unchanged; two raw Clash markers remain.',ha='center',fontsize=9)
    fig.subplots_adjust(left=.01,right=.99,top=.88,bottom=.12,wspace=0)
    output.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(output,dpi=180)
    output.with_suffix('.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(json.dumps(stats))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();render(a.folder,a.output)
