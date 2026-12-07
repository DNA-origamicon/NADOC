"""Offline shared-frame molecular review of retained plane-movement evidence."""
import argparse
import gzip
from html import escape
import json
from pathlib import Path
from statistics import median

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection
import numpy as np

from scripts.benchmark_corner_warm_start import LABEL, digest, write


def hit_key(hit):
    return tuple(sorted(hit['bond_serials'])), tuple(sorted(hit['ring_serials']))


def plot(path, positions, bonds, atoms, title, hit=None, titles=None):
    fig = plt.figure(figsize=(16, 5.5))
    colors = ['#007a94', '#c13d69']
    if hit:
        focus = hit['bond_serials'] + hit['ring_serials']
        center = np.concatenate([p[focus] for p in positions]).mean(axis=0)
        nearby = np.flatnonzero(np.minimum(*[np.linalg.norm(p-center, axis=1) for p in positions]) < 1.25)
        selected = np.unique(np.r_[nearby, focus])
    else:
        selected = np.array([i for i, atom in enumerate(atoms) if atom['name'] == "O5'"])
        center = np.concatenate([p[selected] for p in positions]).mean(axis=0)
    bound = np.abs(np.concatenate([p[selected] for p in positions]) - center).max() * 1.06
    selected_set = set(selected)
    edges = np.array([(a,b) for a,b in bonds if a in selected_set and b in selected_set], dtype=int)
    for index, name in enumerate(titles or ['Current: fresh solve', 'Candidate: warm start', 'Displacement overlay']):
        ax = fig.add_subplot(1,3,index+1, projection='3d')
        sides = [index] if index < 2 else [0,1]
        for side in sides:
            xyz = positions[side]
            ax.scatter(*xyz[selected].T, s=3 if hit else 2, c=colors[side], alpha=.35)
            if len(edges):
                ax.add_collection3d(Line3DCollection(xyz[edges], colors=colors[side], alpha=.2, linewidths=.6))
            if hit:
                ring = xyz[hit['ring_serials']]
                bond = xyz[hit['bond_serials']]
                ax.add_collection3d(Poly3DCollection([ring], facecolors='#8134b0', alpha=.16))
                ax.plot(*np.vstack([ring, ring[0]]).T, color=colors[side] if index == 2 else '#8134b0', lw=2)
                ax.plot(*bond.T, color=colors[side] if index == 2 else '#e27600', lw=3)
                if index < 2:
                    for serial in hit['bond_serials']:
                        ax.text(*xyz[serial], f" {atoms[serial]['name']} #{serial}", fontsize=8)
        if index == 2:
            delta = np.linalg.norm(positions[1][selected]-positions[0][selected], axis=1)
            changed = selected[delta > 1e-5]
            ax.add_collection3d(Line3DCollection(np.stack([positions[0][changed], positions[1][changed]],axis=1),
                                               colors='#555555', alpha=.3, linewidths=.5))
        ax.set(xlim=(center[0]-bound,center[0]+bound), ylim=(center[1]-bound,center[1]+bound),
               zlim=(center[2]-bound,center[2]+bound), xlabel='x (nm)', ylabel='y (nm)', zlabel='z (nm)', title=name)
        ax.set_box_aspect((1,1,1))
        ax.view_init(elev=20, azim=-55)
    fig.suptitle(title + '\n' + LABEL, fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    root = parser.parse_args().root
    summary = json.loads((root / 'summary.json').read_text())
    body = ['<h1>Corner plane movement: warm-start review</h1>', f'<p><strong>{LABEL}</strong></p>',
        '<p><strong>Result: do not promote this method.</strong> Warm-started fits introduced new ring piercings and did not provide a useful speedup. The fresh +3 bp solve also contains a piercing.</p>',
        '<p>Current means a fresh native solve at the destination plane. Candidate uses the plane-84 solution as the first-pass initial guess, after rigid alignment of fixed endpoint atoms. Incompatible atom/connectivity layouts start fresh. The second pass, objective reference, topology and tolerances are unchanged.</p>',
        '<p>Native construction: F1: Extrude 1 — six-helix honeycomb bundle, 168 bp. F2: Make Cluster 1 — all six helices. F3: Corner 1 — 90°, direction 0°, plane 84 for the donor or 85/86/87 for each independently recorded destination. Each saved input history independently replays. The diagnostic transfer is a separate experimental calculation, not an authored feature.</p>',
        '<p>Both atomic models use the same world frame and axis limits. Cyan is Current; pink is Candidate; gray overlay lines are displacements. Close-ups highlight the tested bond in orange and ring in purple. Atom serials refer to the exact report and retained atom metadata. Whole views show O5′ sites; close-ups show nearby heavy atoms and bonds.</p>',
        '<p>These are geometry screens, not simulations or physical-validity certificates. Three timing samples per case exclude validation and rendering. <a href="manifest.json">Execution record</a> · <a href="replay.json">Independent replay</a></p>',
        '<table><tr><th>Plane shift</th><th>Fresh / warm median ms</th><th>Piercings fresh / warm</th><th>Transferred / fallback</th></tr>']
    for row in summary['rows']:
        body.append(f"<tr><td>+{row['station']-84} bp</td><td>{median(row['timings_ms']['current']):.1f} / {median(row['timings_ms']['candidate']):.1f}</td><td>{row['current_piercings']} / {row['candidate_piercings']}</td><td>{row['transferred']} / {row['fallbacks']}</td></tr>")
    body.append('</table>')
    for station in (85,86,87):
        report = json.loads((root / f'report-{station}.json').read_text())
        with gzip.open(root / f'atoms-{station}.json.gz', 'rt') as stream:
            metadata = json.load(stream)
        positions = [np.load(root / f'{station}-{side}.npz')['xyz'] for side in ('current','candidate')]
        whole = f'plane-{station}-whole.png'
        plot(root / whole, positions, metadata['bonds'], metadata['atoms'], f'Plane {station}: whole Corner')
        body.extend([f'<h2>Plane {station}: +{station-84} bp</h2>', f'<img src="{whole}">',
                     f'<p><a href="report-{station}.json">All exact bond deltas, solver traces and defect atoms</a>. Fixed atoms outside seam motion are byte-identical.</p>'])
        body.append('<table><tr><th>Junction (viewer labels)</th><th>Inserted bases</th><th>Maximum displacement, nm</th><th>Longest local bond fresh / warm, nm</th><th>Clashes fresh / warm</th><th>Piercings fresh / warm</th></tr>')
        for junction in report['junctions']:
            lengths = [max(b[side+'_nm'] for b in junction['bond_deltas']) for side in ('current','candidate')]
            body.append(f"<tr><td>{escape(junction['label'])}</td><td>{junction['insert_bases']}</td><td>{junction['max_displacement_nm']:.4f}</td><td>{lengths[0]:.4f} / {lengths[1]:.4f}</td><td>{len(junction['current']['clashes'])} / {len(junction['candidate']['clashes'])}</td><td>{len(junction['current']['piercings'])} / {len(junction['candidate']['piercings'])}</td></tr>")
        body.append('</table><p>Defects involving two junctions appear in both rows; whole-model counts above are unique.</p>')
        old = {hit_key(h) for h in report['current']['piercings']}
        new = {hit_key(h) for h in report['candidate']['piercings']}
        union = {hit_key(h):h for side in ('current','candidate') for h in report[side]['piercings']}
        for index, (key, hit) in enumerate(union.items(), 1):
            status = 'New in Candidate' if key not in old else 'Resolved in Candidate' if key not in new else 'Present in both'
            filename = f'plane-{station}-defect-{index}.png'
            plot(root / filename, positions, metadata['bonds'], metadata['atoms'],
                 f'Plane {station} — {status}: bond {hit["bond_serials"]}, ring {hit["ring_serials"]}', hit)
            body.extend([f'<h3>{status}</h3>', f'<p>Bond atoms {hit["bond_serials"]}; {escape(hit["ring_kind"])} ring atoms {hit["ring_serials"]}. Inspect the bond passing through the ring face, not just endpoint distance.</p>', f'<img src="{filename}">'])
    html = '<!doctype html><meta charset="utf-8"><title>Corner warm-start review</title><style>body{font:16px system-ui;margin:32px auto;max-width:1400px;padding:0 24px;color:#182c36}p{max-width:1000px;line-height:1.5}img{width:100%}table{border-collapse:collapse}th,td{border:1px solid #bccbd2;padding:8px;text-align:left}h2{margin-top:60px}</style>' + '\n'.join(body)
    (root / 'review.html').write_text(html)
    (root / 'render_corner_warm_start.py').write_bytes(Path(__file__).read_bytes())
    write(root / 'review-files.json', {p.name:digest(p.read_bytes()) for p in [root / 'review.html', *root.glob('plane-*.png')]})


if __name__ == '__main__':
    main()
