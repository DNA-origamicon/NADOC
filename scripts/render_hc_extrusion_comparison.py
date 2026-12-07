"""Scientific figure from the measured native HC Join/control receipt."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np


CONTACT = '#bd2864'
BLUE = '#2476ac'
ORANGE = '#e08b28'
INK = '#243548'


def axes_lines(ax, data, project, color='#b6c3cc'):
    for h in data['axes']:
        segments = h.get('segments') or [h]
        for segment in segments:
            points = np.array(segment.get('samples') or [segment['start'],segment['end']])
            xy = project(points)
            ax.plot(xy[:,0],xy[:,1],color=color,lw=1.5,alpha=.65,zorder=1)


def contacts(ax, data, project):
    points = np.array([np.mean([a['xyz_nm'] for a in c['atoms']],axis=0) for c in data['contacts']])
    xy = project(points)
    ax.scatter(xy[:,0],xy[:,1],s=14,color=CONTACT,alpha=.85,zorder=4)


def clean(ax):
    ax.set_aspect('equal', adjustable='datalim')
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)


def render(data, output):
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'text.color':INK,
                         'axes.titlecolor':INK,'axes.labelcolor':INK,'savefig.facecolor':'white'})
    fig,axs = plt.subplots(2,2,figsize=(14,11),gridspec_kw={'height_ratios':[1.05,1]})
    fig.subplots_adjust(left=.055,right=.975,top=.86,bottom=.075,wspace=.2,hspace=.28)
    fig.suptitle('HC2: contact measurements also occur in the straight HC baseline',x=.055,y=.975,
                 ha='left',fontsize=18,fontweight='bold')
    fig.text(.055,.935,'Measured production atoms • no relaxation or alternative placement • all distances in nm',fontsize=11)
    fig.text(.055,.906,'Magenta marks nonbonded heavy-atom pairs closer than 0.08 nm; these are not the Clash-toggle bead counts.',fontsize=10)

    # An orthographic camera slightly off the join plane exposes the helix layers.
    u=np.array([.18,0,1.]);u/=np.linalg.norm(u)
    v=np.array([.25,-1.,0.]);v-=u*np.dot(u,v);v/=np.linalg.norm(v)
    basis=np.array([u,v]).T
    project=lambda p: np.asarray(p)@basis
    ax=axs[0,0]
    ax.set_title('A  Current HC2: 118 close atom pairs',loc='left',fontweight='bold',pad=14)
    axes_lines(ax,data['current'],project)
    contacts(ax,data['current'],project)
    worst=data['matched_local_control']['current_contact']
    center=np.mean([a['xyz_nm'] for a in worst['atoms']],axis=0)
    xy=project(center)
    ax.scatter(*xy,s=170,facecolors='none',edgecolors=INK,lw=1.2,zorder=6)
    ax.annotate('Worst: H22–H23\nbp 48/49 • 0.05963 nm',xy=xy,xytext=(xy[0]+12,xy[1]-5),
                fontsize=10,arrowprops={'arrowstyle':'-','color':INK},va='center',zorder=7,
                bbox={'fc':'white','ec':'none','alpha':.9,'pad':3})
    ax.text(.02,.98,'Side beam: 64',transform=ax.transAxes,va='top',fontsize=10,
            bbox={'fc':'white','ec':'none','pad':2})
    ax.text(.65,.04,'End beam: 54',transform=ax.transAxes,va='bottom',fontsize=10)
    ax.plot([0,10],[-34,-34],color=INK,lw=2)
    ax.text(5,-36,'10 nm',ha='center',fontsize=9)
    clean(ax)

    ax=axs[0,1]
    ax.set_title('B  Standard HC beams, never joined',loc='left',fontweight='bold',pad=14)
    for i,(name,label) in enumerate([('side','140 bp extrusion'),('end','105 bp extrusion')]):
        c=data['controls'][name]['routed']
        allpoints=np.array([a['start'] for a in c['axes']]+[a['end'] for a in c['axes']])
        origin=allpoints.min(axis=0)
        # End-on cross-section spread along X; global helix axes run along Z.
        def straight(p,origin=origin,i=i):
            q=np.asarray(p)-origin
            return np.column_stack([q[...,2],(q[...,0]+.28*q[...,1])/np.sqrt(1+.28**2)-i*25])
        axes_lines(ax,c,straight)
        contacts(ax,c,straight)
        ax.text(0,17-i*25,f'14 helices, {label}: {len(c["contacts"])} contacts',fontsize=10)
    ax.text(0,-35,'Native Extrude → Autoscaffold → Autostaple\nBoth bare extrusions had zero contacts.',fontsize=10,linespacing=1.6)
    ax.set_ylim(-39,22)
    clean(ax)
    ax.set_aspect('equal', adjustable='box')

    ax=axs[1,0]
    ax.set_title('C  Same crossover, same local sequence',loc='left',fontweight='bold',pad=14)
    example=data['matched_local_control']
    keys={tuple(a['key']) for a in example['current_contact']['atoms']}
    graphs=example['graphs']
    atoms={tuple(a['key']):a for a in graphs['current']['atoms']}
    pts=np.array([a['xyz_nm'] for a in atoms.values()])
    origin=pts.mean(axis=0)
    paired=np.array([atoms[k]['xyz_nm'] for k in sorted(keys)])
    vertical=paired[1]-paired[0];vertical/=np.linalg.norm(vertical)
    _,_,vt=np.linalg.svd(pts-origin)
    horizontal=vt[0]-vertical*np.dot(vt[0],vertical);horizontal/=np.linalg.norm(horizontal)
    localbasis=np.array([horizontal,vertical]).T
    for title,color in [('control',BLUE),('current',ORANGE)]:
        graph=graphs[title]
        coords={a['serial']:(np.array(a['xyz_nm'])-origin)@localbasis for a in graph['atoms']}
        for i,j in graph['bonds']:
            p=np.array([coords[i],coords[j]])
            ax.plot(p[:,0],p[:,1],color=color,lw=2.4 if title=='control' else .9,
                    ls='-' if title=='control' else '--',alpha=.8,zorder=1)
        p=np.array(list(coords.values()))
        if title=='control':
            ax.scatter(p[:,0],p[:,1],s=45,facecolors='white',edgecolors=color,lw=1.4,zorder=2)
        else:
            ax.scatter(p[:,0],p[:,1],s=10,color=color,zorder=3)
    endpoints=(paired-origin)@localbasis
    ax.plot(endpoints[:,0],endpoints[:,1],color=CONTACT,lw=3,zorder=5)
    for i,k in enumerate(sorted(keys)):
        h=data['current']['helix_labels'][k[0]]
        xy=endpoints[i]
        offset=(.06,.30) if i==0 else (.06,.79)
        ax.annotate(f'H{h} bp {k[1]}\n{k[3]}',xy=xy,xytext=offset,textcoords='axes fraction',
                    fontsize=10,color=CONTACT,arrowprops={'arrowstyle':'-','color':CONTACT},
                    bbox={'fc':'white','ec':'none','alpha':.9,'pad':2},zorder=8)
    ax.text(.03,.04,'0.05963 nm in both models\n79 junction atoms coincide after rigid alignment',
            transform=ax.transAxes,fontsize=10,va='bottom',linespacing=1.5,
            bbox={'fc':'white','ec':'none','alpha':.95,'pad':4},zorder=9)
    ax.legend(handles=[Line2D([],[],marker='o',mfc='white',mec=BLUE,color=BLUE,label='Straight HC control'),
                       Line2D([],[],marker='.',color=ORANGE,ls='--',label='Current HC2')],
              loc='upper right',frameon=False,fontsize=9)
    ax.margins(.2)
    clean(ax)

    ax=axs[1,1]
    ax.set_title('D  What changed during Join?',loc='left',fontweight='bold',pad=14)
    ax.axis('off')
    table=[['Common atoms outside new linkers','122,680'],
           ['Changed outside those linkers','0'],
           ['New Join connections','48'],
           ['Changed linker atoms','240 (5 per connection)'],
           ['Heavy contacts before / after Join','0 / 0'],
           ['Pre-Join crossover records','0']]
    tab=ax.table(cellText=table,colWidths=[.65,.35],bbox=[0,.36,1,.57],cellLoc='left')
    tab.auto_set_font_size(False);tab.set_fontsize(10)
    for (r,c),cell in tab.get_celld().items():
        cell.set_edgecolor('white');cell.set_facecolor('#edf2f6' if r%2==0 else '#f7f9fb')
        cell.set_text_props(color=INK)
    ax.text(0,.28,'These counts alone do not establish a regression\nor justify changing accepted native placement.',
            fontsize=12,fontweight='bold',va='top',linespacing=1.5)
    ax.text(0,.10,'The two Corner ring-piercing hits are a separate defect.\nControls have different global routes/sequences; panel C\nuses the exact local junction topology and chemistry.',
            fontsize=9,va='top',linespacing=1.5)
    fig.text(.055,.025,f'Input: T-shape_HC2.nadoc • SHA256 {data["sha256"][:16]}… • saved input unchanged • controls independently replayed',fontsize=9)
    output.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(output,dpi=180)
    plt.close(fig)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    render(json.loads(args.receipt.read_text()),args.output)
