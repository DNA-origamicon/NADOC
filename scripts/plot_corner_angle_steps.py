"""Plot saved numeric angle observations without rebuilding any molecular model."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def main():
    root=Path('.development-artifacts/corner-angle-5deg')
    scan=json.loads((root/'scan.json').read_text())
    fig,axes=plt.subplots(2,2,figsize=(13,8),layout='constrained',sharex='col')
    for col,orientation in enumerate(('depth','hinge')):
        rows=[r for r in scan['transitions'] if r['orientation']==orientation]
        x=np.array([r['to_angle']-2.5 for r in rows])
        for key,label,color in [('tips_changed','Tip bases changed','#0077b6'),
                                ('inserts_changed','Insert lengths changed','#d55e00'),
                                ('either_discrete_change','Either changed','#222222')]:
            axes[0,col].plot(x,[r['summary'][key] for r in rows],'o-',label=label,color=color)
        axes[0,col].set(title=f'{orientation.capitalize()} orientation: adjacent 5° intervals',
                        ylabel='Duplex pairs affected (of 16)',ylim=(-.5,16.5))
        axes[0,col].legend(fontsize=8)
        for key,label,color in [('fit_rmsd_median_nm','Adjacent-angle median','#0077b6'),
                                ('fit_rmsd_max_nm','Adjacent-angle maximum','#d55e00')]:
            axes[1,col].plot(x,[r['summary'][key] for r in rows],'o-',label=label,color=color)
        for r,px in zip(rows,x):
            y=r['summary']['fit_rmsd_max_nm']
            if y is not None:
                axes[1,col].annotate(f"n={r['summary']['fit_comparable']}",(px,y),xytext=(0,7),
                                     textcoords='offset points',ha='center',fontsize=7)
        if orientation=='hinge':
            repeat=scan['hinge_repeat_variation']
            axes[1,col].plot([r['angle'] for r in repeat],
                             [r['summary']['fit_rmsd_median_nm'] for r in repeat],
                             's--',label='Same-angle repeat median',color='#009e73')
        axes[1,col].axhline(.1,color='gray',ls=':',lw=.8)
        axes[1,col].axhline(.2,color='gray',ls=':',lw=.8)
        axes[1,col].set(ylabel='Flexible-atom RMSD (nm)',xlabel='Corner angle (°)')
        axes[1,col].legend(fontsize=8)
        for ax in axes[:,col]:
            ax.set_xticks(range(45,91,5));ax.grid(alpha=.2)
    fig.suptitle('Native square 2×8 Corner, bp100 — routing transitions and fitted seam variation\n'
                 'Adjacent-angle values plotted at interval midpoints; n = pairs with matching atom topology')
    fig.savefig(root/'angle-transitions.png',dpi=180)
    print(root/'angle-transitions.png')


if __name__=='__main__':
    main()
