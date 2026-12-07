"""Static scientific review chart for the isolated angle campaign."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
import numpy as np

from scripts.report_corner_per_helix_angles import summarize


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-per-helix-all-angles'))
    args=p.parse_args();r=summarize(args.root)
    names=['square-3x6','square-2x6','square-4x6','square-3x8','square-2x2','square-4x4']
    colors=['#e5e5e5','#ccebc5','#fee0a5','#f6bdc0']
    values=np.zeros((len(r['rows']),len(names)),int);labels={}
    for y,row in enumerate(r['rows']):
        for x,name in enumerate(names):
            c=next((c for c in row['contexts'] if c['case']==name),None)
            if c is None or c['after'] is None:
                labels[y,x]='—';continue
            values[y,x]=3 if c['regression'] else 1 if c['passed'] else 2
            labels[y,x]=f"{c['before']} → {c['after']}/{c['total']}"
    fig,ax=plt.subplots(figsize=(11,12))
    ax.imshow(values,cmap=ListedColormap(colors),vmin=0,vmax=3,aspect='auto')
    ax.set_xticks(range(len(names)),['3×6 target','2×6 transfer','4×6 transfer','3×8 wider','2×2 control','4×4 control'])
    ax.xaxis.tick_top();ax.set_yticks(range(len(r['rows'])),[f"{a['angle']}°" for a in r['rows']])
    ax.tick_params(length=0,pad=8)
    for (y,x),label in labels.items():ax.text(x,y,label,ha='center',va='center',fontsize=9)
    for spine in ax.spines.values():spine.set_visible(False)
    ax.set_title('Exact seam coverage before → after / total\nSquare lattice · BP phase 0 · bend direction 0°',pad=40)
    fig.legend(handles=[Patch(color=colors[1],label='Pass: isolated + whole-model checks'),
        Patch(color=colors[2],label='Fallback required'),Patch(color=colors[3],label='Regression'),
        Patch(color=colors[0],label='No validated extension / incomplete')],loc='lower center',ncol=2,frameon=False)
    fig.suptitle('Per-helix library: 30–150° validation',y=.99)
    fig.text(.5,.065,'A/B diagnostic — not an authored design or approved production geometry',ha='center',fontsize=9)
    fig.subplots_adjust(top=.88,bottom=.09,left=.07,right=.98)
    fig.savefig(args.root/'coverage.png',dpi=160);fig.savefig(args.root/'coverage.pdf');plt.close(fig)
    (args.root/'review.json').write_text(json.dumps(r,indent=2)+'\n')

if __name__=='__main__':main()
