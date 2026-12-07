"""Render recorded envelope benchmark coordinates; no geometry calculation."""
import gzip
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np

from experiments.corner_per_helix_package import sha

ROOT=Path('.development-artifacts/corner-envelope-benchmark-2000')


def main():
    report=json.loads((ROOT/'report.json').read_text())
    arrays=np.load(ROOT/'coordinates.npz',allow_pickle=False)
    fig,axes=plt.subplots(len(report['rows']),2,figsize=(11,13))
    for row,panels in zip(report['rows'],axes):
        case=row['case'];before=arrays[case+'-before'];after=arrays[case+'-progressive-accepted']
        audit=json.loads((ROOT/case/'baseline-audit.json').read_text())
        ids=audit['templates'][0]['atom_serials'];keep=set(ids)
        raw=json.loads(gzip.decompress((ROOT/case/'before-atoms.json.gz').read_bytes()))
        bonds=[(a,b) for a,b in raw['bonds'] if a in keep and b in keep]
        lo=before[ids].min(0)-.4;hi=before[ids].max(0)+.4
        for ax,dims,view in zip(panels,[(0,2),(1,2)],['bend plane: X/Z','across bend: Y/Z']):
            x,y=dims
            for xyz,color,label in [(before,'#929292','Before'),(after,'#0072b2','After staged tightening')]:
                for a,b in bonds:
                    ax.plot(xyz[[a,b],x],xyz[[a,b],y],color=color,linewidth=.6,alpha=.7)
                ax.scatter(xyz[ids,x],xyz[ids,y],s=3,color=color,label=label)
            lower,upper=np.array(row['before']['lower']),np.array(row['before']['upper'])
            ax.add_patch(Rectangle((lower[x],lower[y]),upper[x]-lower[x],upper[y]-lower[y],
                                  fill=False,edgecolor='#777777',linestyle='--'))
            ax.set(xlim=(lo[x],hi[x]),ylim=(lo[y],hi[y]),xlabel='XYZ'[x]+' (nm)',ylabel='XYZ'[y]+' (nm)')
            ax.set_aspect('equal');ax.set_title(view,fontsize=10)
        label=case.replace('hc','HC').replace('square','Square').replace('-a',' / ').replace('-',' ')
        panels[0].text(0,1.17,f"{label}°: {row['before']['volume_nm3']:.2f} → {row['methods']['progressive']['volume_nm3']:.2f} nm³",
                       transform=panels[0].transAxes,fontweight='bold')
    axes[0,1].legend(loc='upper left',fontsize=8)
    fig.suptitle('1HB join envelope tightening — same atoms and fixed coordinate frame\nA/B diagnostic — not an authored design or approved production geometry',fontsize=12)
    fig.tight_layout(rect=(0,0,1,.95),h_pad=3)
    fig.savefig(ROOT/'comparison.png',dpi=150);fig.savefig(ROOT/'comparison.pdf')
    (ROOT/'render-receipt.json').write_text(json.dumps(dict(script_sha256=sha(__file__),
        inputs={p:sha(ROOT/p) for p in ['report.json','coordinates.npz']},
        recipe='Plot both reciprocal seams and terminal residues from stored baseline atom/bond identities; grey before, blue accepted progressive candidate, dashed original atomic envelope; fixed XZ/YZ projections.'),indent=2)+'\n')


if __name__=='__main__':main()
