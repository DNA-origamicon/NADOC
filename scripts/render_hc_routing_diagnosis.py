"""Render measured native atom contacts from inspect_hc_join_routing receipts."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('receipt', type=Path)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    data = json.loads(args.receipt.read_text())
    g = data['stages']['current-manual']['geometry']
    fig = plt.figure(figsize=(12, 6), layout='constrained')
    fig.suptitle('HC2: two different sources of geometry errors', fontsize=17, weight='bold')
    for k, example in enumerate(g['examples']):
        ax = fig.add_subplot(1, 2, k+1, projection='3d')
        atoms = {a['serial']: a for a in example['atoms']}
        points = {i: np.array(a['xyz_nm']) for i, a in atoms.items()}
        center = np.mean(list(points.values()), axis=0)
        points = {i: v-center for i, v in points.items()}
        groups = sorted({a['helix'] for a in atoms.values()})
        colors = dict(zip(groups, ['#2166ac', '#d6604d']))
        for i, j in example['bonds']:
            x = np.array([points[i], points[j]])
            ax.plot(*x.T, color=colors[atoms[i]['helix']], linewidth=2, alpha=.75)
        for group in groups:
            ids = [i for i, a in atoms.items() if a['helix'] == group]
            x = np.array([points[i] for i in ids])
            ax.scatter(*x.T, color=colors[group], s=28, depthshade=False, label=f'Helix {group}')
        if k == 0:
            ids = example['implicated']
            x = np.array([points[i] for i in ids])
            ax.plot(*x.T, color='#d01c8b', linewidth=3, linestyle='--')
            for label_row, i in enumerate(ids):
                a=atoms[i]
                ax.text2D(.04, .94-label_row*.055, f"Helix {a['helix']} bp {a['bp']}: {a['name']}",
                          color=colors[a['helix']], transform=ax.transAxes, fontsize=10)
            distance = np.linalg.norm(x[0]-x[1])
            ax.set_title(f'Ordinary staple phosphate contact\n{distance:.4f} nm separation; screen <0.080 nm', fontsize=11)
            ax.view_init(elev=24, azim=-48)
        else:
            pierce = g['piercings_detail'][0]
            polygon = [points[i] for i in pierce['ring_serials']]
            ax.add_collection3d(Poly3DCollection([polygon], facecolor='#d6604d', alpha=.22))
            i,j = pierce['bond_serials']
            x = np.array([points[i], points[j]])
            ax.plot(*x.T, color='#d01c8b', linewidth=4)
            crossing = x[0] + pierce['t']*(x[1]-x[0])
            ax.scatter(*crossing, marker='x', s=90, linewidths=3, color='#d01c8b', depthshade=False)
            ax.set_title('One corner-local ring interpenetration\nHelix 10 bp 59 cytosine / third Join insert', fontsize=11)
            ax.view_init(elev=18, azim=-82)
        lim = max(np.ptp(np.array(list(points.values())), axis=0))*.6
        ax.set(xlim=(-lim,lim), ylim=(-lim,lim), zlim=(-lim,lim), xlabel='nm', ylabel='nm', zlabel='nm')
        ax.set_box_aspect((1,1,1))
        ax.tick_params(labelsize=8)
        ax.legend(loc='lower left', fontsize=9)
    fig.supxlabel('Native coordinates from the current saved routing. Atom centers shown; no candidate placement or relaxation.', fontsize=10)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=180)
    plt.close(fig)


if __name__ == '__main__':
    main()
