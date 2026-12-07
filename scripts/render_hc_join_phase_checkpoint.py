"""Static phase map from a sealed benchmark CSV; no molecular construction."""
import argparse
import csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap,BoundaryNorm
from matplotlib.patches import Patch


def render(source,output):
    with source.open(newline='') as stream: rows=list(csv.DictReader(stream))
    angles=list(range(30,151,5))
    colors=['#edf0f4','#72b8ad','#b08ac8','#e5b66b','#c86262']
    labels=['Pending','Routed: no ring hits','Routed: ring hits','Join rejected','Routing failed']
    cmap=ListedColormap(colors);norm=BoundaryNorm(np.arange(-.5,5),5)
    fig,axes=plt.subplots(1,2,figsize=(14,6.5),sharey=True,facecolor='white')
    for depth,ax in zip((.5,1),axes):
        values=np.zeros((21,25));notes={}
        for row in rows:
            if float(row['depth'])!=depth: continue
            x=angles.index(int(row['angle_deg']));y=int(row['phase'])
            if row['status']=='routed':
                rings=int(row['post_staple_ring_hits']);values[y,x]=2 if rings else 1
                if rings: notes[x,y]=str(rings)
            elif row['status']=='join-rejected': values[y,x]=3;notes[x,y]='×'
            else: values[y,x]=4;notes[x,y]='R'
        ax.imshow(values,cmap=cmap,norm=norm,aspect='auto',interpolation='nearest')
        ax.set_xticks(range(0,25,2),angles[::2]);ax.set_yticks(range(0,21,2))
        ax.set_xticks(np.arange(-.5,25),minor=True);ax.set_yticks(np.arange(-.5,21),minor=True)
        ax.grid(which='minor',color='white',linewidth=.8);ax.tick_params(which='minor',bottom=False,left=False)
        for (x,y),label in notes.items(): ax.text(x,y,label,ha='center',va='center',fontsize=7,color='#262431')
        ax.set_title(f'Corner depth {depth:g}',fontsize=13,pad=10)
        ax.set_xlabel('Beam intersection angle (degrees)')
        for spine in ax.spines.values(): spine.set_visible(False)
    axes[0].set_ylabel('Attachment phase (bp modulo 21)')
    fig.suptitle(f'HC Join phase screen — {len(rows):,} / 1,050 combinations',fontsize=16,y=.98)
    fig.legend([Patch(facecolor=c) for c in colors],labels,loc='upper center',bbox_to_anchor=(.5,.935),ncol=5,frameon=False,fontsize=10)
    fig.text(.5,.025,'Join → seamed Autoscaffold → Full Autostaple. Numbers are final ring hits; raw Clash-toggle counts remain in the CSV.\n'
             'Isolated expanded-angle diagnostic; pending cells and routed cases are not blanket geometry approvals.',ha='center',fontsize=9)
    fig.subplots_adjust(left=.06,right=.985,top=.84,bottom=.145,wspace=.08)
    output.parent.mkdir(parents=True,exist_ok=True);fig.savefig(output,dpi=170);plt.close(fig)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();render(a.source,a.output)
