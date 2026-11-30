"""Cluster fixed endpoints and native fitted seams from guarded saved square parts."""
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np

from backend.core.atomistic import build_atomistic_model
from backend.core.models import Design
from experiments.corner_endpoint_templates import NativeEndpointIndex, compare_endpoints
from experiments.corner_solution_clusters import bounded_clusters


def fitted_cloud(index, pair, anchor, model):
    """Only flexible terminal atoms and insert atoms; fixed anchors define alignment."""
    keys, xyz = [], []
    fixed = set(anchor.keys)
    links = index.pairs[pair]
    for side,hid in enumerate(pair):
        for direction in ('FORWARD','REVERSE'):
            bp = next(getattr(link,role+'_bp') for link in links for role in ('three_prime','five_prime')
                      if getattr(link,role+'_helix_id')==hid and getattr(link,role+'_direction').value==direction)
            for atom in index.residues[hid,bp,direction]:
                if (side,direction,atom.residue,atom.name) not in fixed:
                    keys.append((0,side,direction,0,atom.residue,atom.name))
                    xyz.append((atom.x,atom.y,atom.z))
    for link in links:
        side = pair.index(link.three_prime_helix_id)
        for atom in model.atoms:
            if atom.crossover_id == link.id:
                keys.append((1,side,link.three_prime_direction.value,atom.extra_base_k,atom.residue,atom.name))
                xyz.append((atom.x,atom.y,atom.z))
    assert len(keys)==len(set(keys))
    order = sorted(range(len(keys)),key=keys.__getitem__)
    return tuple(keys[i] for i in order),np.asarray(xyz)[order]


def main():
    root = Path('.development-artifacts/corner-angle-clusters')
    root.mkdir(parents=True,exist_ok=True)
    folder = Path('workspace/Shared Designs/Corner Studies')
    implementation_files = [Path(__file__), Path('experiments/corner_endpoint_templates.py'),
                            Path('experiments/corner_solution_clusters.py')]
    implementation = {str(p): sha256(p.read_bytes()).hexdigest() for p in implementation_files}
    from backend.api.corner_fit_review import implementation_digest
    provider = implementation_digest()
    records, anchors, fits, sources = [], [], [], []
    files = sorted(folder.glob('Square 2x8 - Corner *deg - direction 0 - bp100*.nadoc'),
        key=lambda p:(int(re.search(r'Corner (\d+)deg',p.name)[1]),'along hinge' in p.name))
    for path in files:
        angle = int(re.search(r'Corner (\d+)deg',path.name)[1])
        if angle not in (45,60,75,90):
            continue
        raw = path.read_bytes()
        design = Design.model_validate_json(raw)
        before = design.model_dump_json()
        model = build_atomistic_model(design)
        index = NativeEndpointIndex(design,model)
        along = 'along hinge' in path.name
        case = f'{angle}° '+('hinge' if along else 'depth')
        sources.append({'case':case,'path':str(path),'sha256':sha256(raw).hexdigest()})
        for pair in index.pairs:
            anchor = index.candidates(pair,max_retreat=0)[0]
            anchors.append(anchor)
            fits.append(fitted_cloud(index,pair,anchor,model))
            h = index.helices[pair[0]]
            records.append({'case':case,'angle_deg':angle,'along_hinge':along,
                'block':h.grid_pos[0 if along else 1]//2+1,
                'helix_labels':[index.labels[hid] for hid in pair],
                'insert_sequences':[l.extra_bases for l in index.pairs[pair]]})
        assert path.read_bytes()==raw
        assert design.model_dump_json()==before
        print(case,'native fitted seams indexed',flush=True)
    n = len(records)
    expected = {f'{angle}° {orientation}' for angle in (45,60,75,90)
                for orientation in ('depth','hinge')}
    assert {s['case'] for s in sources} == expected, 'Incomplete angle/orientation study'
    assert n == 128, 'Expected sixteen duplex pairs per case'
    anchor_max, phase, rmsd, maximum = [np.full((n,n),np.inf) for _ in range(4)]
    for matrix in (anchor_max,phase,rmsd,maximum):
        np.fill_diagonal(matrix,0)
    for i in range(n):
        for j in range(i):
            match = compare_endpoints(anchors[i],anchors[j])
            if match is None:
                continue
            anchor_max[i,j]=anchor_max[j,i]=match['max_nm']
            phase[i,j]=phase[j,i]=match['phase_error_deg']
            if fits[i][0] != fits[j][0]:
                continue
            distances = np.linalg.norm(fits[i][1]@match['rotation']+match['translation']-fits[j][1],axis=1)
            rmsd[i,j]=rmsd[j,i]=np.sqrt(np.mean(distances**2))
            maximum[i,j]=maximum[j,i]=distances.max()
    profiles = {
        'exact_endpoints':anchor_max/1e-6,
        'strict_seed':np.maximum.reduce([anchor_max/.05,phase/5,rmsd/.10,maximum/.30]),
        'exploratory_family':np.maximum.reduce([anchor_max/.25,phase/15,rmsd/.25,maximum/.50]),
    }
    results = {}
    for name,matrix in profiles.items():
        groups = bounded_clusters(matrix)
        rows = []
        for members in groups:
            sub = matrix[np.ix_(members,members)]
            medoid = members[int(np.argmin(sub.mean(1)))]
            rows.append({'members':members,'representative':medoid,
                'max_anchor_nm':float(anchor_max[np.ix_(members,members)].max()),
                'angles':sorted({records[i]['angle_deg'] for i in members}),
                'cases':sorted({records[i]['case'] for i in members})})
        results[name]={'count':len(groups),'nonsingleton':sum(len(g)>1 for g in groups),
            'cross_angle':sum(len(r['angles'])>1 for r in rows),'groups':rows}
        print(name,{k:v for k,v in results[name].items() if k!='groups'},flush=True)
    per_case = {}
    for source in sources:
        ids = [i for i,r in enumerate(records) if r['case'] == source['case']]
        per_case[source['case']] = {name:len(bounded_clusters(matrix[np.ix_(ids,ids)]))
                                   for name,matrix in profiles.items()}
    assert implementation == {str(p):sha256(p.read_bytes()).hexdigest() for p in implementation_files}
    assert provider == implementation_digest()
    output = {'sources':sources,'implementation':implementation,'native_provider_digest':provider,
        'duplex_pairs':records,'profiles':results,'per_case_cluster_counts':per_case,
        'thresholds':{'exact_endpoints_max_nm':1e-6,'strict_seed':[.05,5,.10,.30],
            'exploratory_family':[.25,15,.25,.50]},
        'threshold_order':['anchor_max_nm','phase_deg','fitted_flexible_atom_rmsd_nm','fitted_flexible_atom_max_nm'],
        'method':'Complete linkage; every member pair satisfies every stated threshold. No chain-connected merging.',
        'limitations':['Native fitted solutions, not proofs of global optima or simulation stability.',
            'Exact endpoints do not imply matching insert topology or identical fitted atoms.',
            'Seed/family thresholds are exploratory grouping criteria, not geometry approval.',
            'No interpolation, replacement coordinates or production placement change.']}
    (root/'clusters.json').write_text(json.dumps(output,indent=2,allow_nan=False))
    np.savez_compressed(root/'distances.npz',anchor_max_nm=anchor_max,phase_deg=phase,
                        solution_rmsd_nm=rmsd,solution_max_nm=maximum)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axs=plt.subplots(1,2,figsize=(13,6),layout='constrained')
    for ax,matrix,title,limit in [(axs[0],anchor_max,'Fixed endpoint mismatch (maximum nm)',1),
                                (axs[1],rmsd,'Fitted seam RMSD (nm); gray = different topology',.5)]:
        cmap=plt.get_cmap('viridis').copy();cmap.set_bad('#dddddd')
        im=ax.imshow(np.ma.masked_invalid(matrix),vmin=0,vmax=limit,cmap=cmap,interpolation='nearest')
        ticks=list(range(7,n,16));labels=[sources[i]['case'] for i in range(len(sources))]
        ax.set_xticks(ticks,labels,rotation=60,ha='right');ax.set_yticks(ticks,labels)
        ax.set_title(title);fig.colorbar(im,ax=ax,shrink=.7)
    fig.savefig(root/'solution-clusters.png',dpi=160)
    print(root/'clusters.json',flush=True)


if __name__=='__main__':
    main()
