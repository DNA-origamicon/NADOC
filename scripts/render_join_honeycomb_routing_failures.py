"""Render measured native atoms before/after F6 in a shared local frame."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np


def render(source, output):
    rows = json.loads(source.read_text())
    fig = plt.figure(figsize=(11, 9), facecolor='white')
    fig.suptitle('HC Join: existing corner atoms change after Autoscaffold', fontsize=16, y=.98)
    for row_number, row in enumerate(rows):
        hit = row['piercings'][0]
        ring = np.array([a['position'] for a in hit['ring']])
        bond = np.array([a['position'] for a in hit['bond']])
        old_ring, old_bond = np.array(hit['before_ring']), np.array(hit['before_bond'])
        center = ring.mean(0)
        _, _, basis = np.linalg.svd(ring-center)
        # Ring-normal is the third coordinate; preserve the native metric scale.
        arrays = [(x-center) @ basis.T for x in (old_ring, old_bond, ring, bond)]
        all_points = np.concatenate(arrays)
        lower, upper = all_points.min(0), all_points.max(0)
        mid = (lower+upper)/2
        radius = max(upper-lower)*.57
        title = ('120° · bp 48 · depth 0.5' if row_number == 0 else '75° · bp 48 · depth 1')
        for column, (rr, bb) in enumerate(((arrays[0], arrays[1]), (arrays[2], arrays[3]))):
            ax = fig.add_subplot(len(rows), 2, 2*row_number+column+1, projection='3d')
            loop = np.vstack([rr, rr[0]])
            ax.plot(*loop.T, color='#2864ba', linewidth=2.3)
            ax.scatter(*rr.T, color='#2864ba', s=27, depthshade=False)
            ax.add_collection3d(Poly3DCollection([rr], facecolor='#2864ba', alpha=.13, edgecolor='none'))
            ax.plot(*bb.T, color='#c53b3b', linewidth=3.5)
            ax.scatter(*bb.T, color='#c53b3b', s=40, depthshade=False)
            for point, atom in zip(bb, hit['bond']):
                ax.text(*point, ' '+atom['name'], color='#9c2222', fontsize=9)
            for i, setter in enumerate((ax.set_xlim, ax.set_ylim, ax.set_zlim)):
                setter(mid[i]-radius, mid[i]+radius)
            ax.set_box_aspect((1, 1, 1))
            ax.view_init(elev=18, azim=-58)
            ax.set_xlabel('Local x (nm)', fontsize=8)
            ax.set_ylabel('Local y (nm)', fontsize=8)
            ax.set_zlabel('Ring normal (nm)', fontsize=8)
            ax.tick_params(labelsize=7)
            ax.set_title(title + ('\nBefore F6: no piercing' if column == 0 else
                f"\nAfter Seamed F6: {len(row['piercings'])} piercing(s)"), fontsize=11, pad=3)
        bond_atom, ring_atom = hit['bond'][0], hit['ring'][0]
        caption = (f"Bond: helix {bond_atom['helix']}, bp {bond_atom['bp']}  ·  "
                   f"Ring: helix {ring_atom['helix']}, bp {ring_atom['bp']}")
        fig.text(.5, .515-row_number*.43, caption, ha='center', fontsize=10)
    fig.text(.5, .025, 'Native atoms in the same frame and scale. Red: bond. Blue: nucleotide ring.\n'
             'Inputs and routed histories independently replay; selected contact shown from each failing case.',
             ha='center', fontsize=9, color='#444444')
    fig.subplots_adjust(top=.91, bottom=.12, hspace=.4, left=.04, right=.96, wspace=.03)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=170)
    fig.savefig(output.with_suffix('.pdf'))
    plt.close(fig)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    render(args.input, args.output)
