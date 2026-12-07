"""Render exact diagnostic atom evidence; no authored molecular structures."""
import argparse
import gzip
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np


def render(folder, output):
    names = ('grid-a120-bp48-d0.5', 'intermediate-a75-d1')
    fig = plt.figure(figsize=(16, 9), facecolor='white')
    fig.suptitle('HC Autoscaffold: preserving an already solved corner', fontsize=17, y=.98)
    for row, name in enumerate(names):
        directory = folder / name
        result = json.loads((directory / 'result.json').read_text())
        identities = json.loads(gzip.decompress((directory / 'identities.json.gz').read_bytes()))
        with np.load(directory / 'coordinates.npz') as data:
            current, candidate = data['current'], data['reuse']
        hit = result['variants']['current']['geometry']['piercing_details'][0]
        ring, bond = hit['ring_serials'], hit['bond_serials']
        selected = sorted(set([*ring, *bond]))
        center = current[ring].mean(0)
        _, _, basis = np.linalg.svd(current[ring]-center)
        aa, bb = (current-center) @ basis.T, (candidate-center) @ basis.T
        local = np.vstack((aa[selected], bb[selected]))
        lower, upper = local.min(0), local.max(0)
        mid, radius = (lower+upper)/2, float(max(upper-lower)*.62)
        case_label = '120° · bp 48 · depth 0.5' if row == 0 else '75° · bp 48 · depth 1'
        for column in range(4):
            ax = fig.add_subplot(2, 4, 4*row+column+1, projection='3d')
            if column < 3:
                def draw(xyz, ring_color, bond_color, alpha=1):
                    loop = xyz[[*ring, ring[0]]]
                    ax.plot(*loop.T, color=ring_color, linewidth=2, alpha=alpha)
                    ax.scatter(*xyz[ring].T, color=ring_color, s=20, alpha=alpha, depthshade=False)
                    ax.plot(*xyz[bond].T, color=bond_color, linewidth=3, alpha=alpha)
                    ax.scatter(*xyz[bond].T, color=bond_color, s=28, alpha=alpha, depthshade=False)
                    ax.add_collection3d(Poly3DCollection([xyz[ring]], facecolor=ring_color, alpha=.10*alpha))
                if column < 2:
                    xyz = aa if column == 0 else bb
                    draw(xyz, '#2864ba', '#b82e35')
                    for i in bond:
                        ax.text(*xyz[i], ' '+identities['atoms'][i]['name'], fontsize=8)
                else:
                    draw(aa, '#6d737b', '#6d737b', .5)
                    draw(bb, '#9a218b', '#9a218b')
                    delta = bb[selected]-aa[selected]
                    ax.quiver(*aa[selected].T, *delta.T, color='#9a218b', linewidth=.8, arrow_length_ratio=.12)
                for i, setter in enumerate((ax.set_xlim, ax.set_ylim, ax.set_zlim)):
                    setter(mid[i]-radius, mid[i]+radius)
                ax.view_init(elev=18, azim=-58)
                ax.set_xlabel('nm', fontsize=8); ax.set_ylabel('nm', fontsize=8); ax.set_zlabel('nm', fontsize=8)
                ax.set_box_aspect((1, 1, 1))
            else:
                # Full current geometry, uniformly subsampled for readability.
                sample = current[::20]
                ax.scatter(*sample.T, s=.2, color='#7c8997', alpha=.28, depthshade=False)
                moved = np.linalg.norm(candidate-current, axis=1) > 1e-6
                ax.scatter(*candidate[moved].T, s=.8, color='#9a218b', alpha=.5, depthshade=False)
                ax.scatter(*current[selected].mean(0), s=65, color='#b82e35', marker='x')
                span = np.ptp(current, axis=0)
                ax.set_box_aspect(span)
                ax.view_init(elev=9, azim=0)
                from matplotlib.ticker import MaxNLocator
                for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
                    axis.set_major_locator(MaxNLocator(3))
                ax.set_xlabel('World x (nm)', fontsize=7); ax.set_ylabel('y (nm)', fontsize=7); ax.set_zlabel('z (nm)', fontsize=7)
            ax.tick_params(labelsize=6)
            titles = ('Current routed atoms', 'Candidate: original corner', 'Displacement overlay', 'Whole joined structure')
            ax.set_title(case_label+'\n'+titles[column], fontsize=10, pad=8)
        source = result['variants']['current']['geometry']
        proposed = result['variants']['reuse']['geometry']
        bond_atom, ring_atom = (identities['atoms'][i] for i in (bond[0], ring[0]))
        fig.text(.5, .535-row*.42,
            f"Bond: helix {bond_atom['helix']}, bp {bond_atom['bp']} · Ring: helix {ring_atom['helix']}, bp {ring_atom['bp']}  |  "
            f"Whole-model piercings {source['ring_piercings']} → {proposed['ring_piercings']}; "
            f"clashes {source['clashes']} → {proposed['clashes']}", ha='center', fontsize=10)
    fig.text(.5, .045, 'Blue: exact ring. Red: intersecting bond. Gray: current. Magenta: candidate and displacement.\n'
        'A/B diagnostic — not an authored design or approved production geometry. Same local frame and scale in columns 1–3.\n'
        'F1 Extrude → F2 Rename Cluster → F3 Extrude → F4 Rename Cluster → F5 Join → F6 Autoscaffold; candidate preserves F6 topology.',
        ha='center', fontsize=9, color='#444')
    fig.subplots_adjust(left=.025, right=.97, bottom=.16, top=.90, wspace=.15, hspace=.45)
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
