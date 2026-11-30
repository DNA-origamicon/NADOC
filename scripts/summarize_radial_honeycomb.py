"""Plot radial subunit coverage from completed numerical evidence."""
import csv
import json
from pathlib import Path

OUT = Path('.development-artifacts/hc-radial-18')


def main():
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle
    from backend.core.lattice import honeycomb_position
    from experiments.honeycomb_radial_sources import RADIAL_18_CELLS

    motifs = json.loads((OUT/'motifs.json').read_text())
    rows = []
    for filename in ('transfer.json','transfer-bp70.json'):
        for case in json.loads((OUT/filename).read_text())['cases']:
            rows.append({k:case.get(k) for k in ['angle','direction','position','matched_pairs','total_pairs','native_seconds','native_screen_seconds','lookup_seconds','lookup_screen_seconds','error']} | {'native_pass':case['native_screen']['passed'],'lookup_pass':case.get('lookup_screen',{}).get('passed',False)})
    with (OUT/'benchmarks.csv').open('w') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    fig,axes=plt.subplots(2,2,figsize=(9,8),layout='constrained')
    xy=np.array([honeycomb_position(*cell) for cell in RADIAL_18_CELLS])
    summary=[]
    for ax,case in zip(axes.flat,motifs['cases']):
        table=case['libraries']['table-platform']
        exact={p['helix_labels'][0] for p in table['pairs'] if p['exact_alternatives']}
        coherent=[];partitions=[]
        for group in table['six_helix_groups']:
            edges=group['adjacent_2hb']
            for edge in edges:
                a,b=edge['helix_labels'];matched=bool(edge['coherent_match'])
                ax.plot(xy[[a,b],0],xy[[a,b],1],color='#2166ac' if matched else '#cccccc',lw=3 if matched else 1,zorder=1)
            counts=[sum(bool(edges[i]['coherent_match']) for i in range(offset,6,2)) for offset in (0,1)]
            partitions.append(max(counts))
            if group['coherent_6hb']:coherent.append(group['helix_labels'])
        for label,(x,y) in enumerate(xy):
            ax.add_patch(Circle((x,y),0.8,color='#b8e0c3' if label in exact else '#f4b7a7',zorder=2))
            ax.text(x,y,str(label),ha='center',va='center',fontsize=10,zorder=3)
        ax.set_aspect('equal');ax.autoscale_view();ax.margins(.12);ax.axis('off')
        ax.set_title(f"Cut bp{case['position']}, direction {case['direction']}°\n{len(exact)}/18 exact seams; {len(coherent)}/3 coherent 6HB")
        summary.append({'position':case['position'],'direction':case['direction'],'exact_seams':len(exact),'coherent_6hb_labels':coherent,'best_disjoint_2hb_per_ring':partitions})
    fig.suptitle('Radial 18HB at 60°: existing HC library coverage\nGreen: exact seam match; blue edges: coherent adjacent 2HB match',fontsize=13)
    fig.savefig(OUT/'subunit-coverage.png',dpi=160);plt.close(fig)
    (OUT/'subunit-summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    main()
