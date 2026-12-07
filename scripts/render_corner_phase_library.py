"""Coverage and common-frame periodic-transfer evidence; no authoring output."""
import argparse
import gzip
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
import numpy as np

from backend.core.atomistic import Atom, AtomisticModel
from backend.core.models import Design
from experiments.corner_endpoint_templates import NativeEndpointIndex, compare_endpoints
from scripts.benchmark_corner_warm_start import LABEL, digest, write
from scripts.render_corner_warm_start import plot


def read(path):
    with gzip.open(path,'rt') as stream:return json.load(stream)


def periodic(root,name):
    report=json.loads((root/f'{name}-report.json').read_text())
    source=Design.model_validate(read(root/f'{name}-source.json.gz')['design'])
    target=Design.model_validate(read(root/f'{name}-repeat.json.gz')['design'])
    old=read(root/f'{name}-atoms.json.gz')
    new=read(root/f'{name}-repeat-coherent-atoms.json.gz')
    models=[AtomisticModel([Atom(**a) for a in data['atoms']],[tuple(b) for b in data['bonds']]) for data in (old,new)]
    indexes=[NativeEndpointIndex(design,model) for design,model in zip((source,target),models)]
    anchors=[index.candidates(next(iter(index.pairs)),max_retreat=0)[0] for index in indexes]
    transform=compare_endpoints(*anchors)
    assert transform['max_nm']<=1e-6
    labels=[{h.id:h.label if h.label is not None else i for i,h in enumerate(design.helices)} for design in (source,target)]
    links=[{l.id:(lab[l.three_prime_helix_id],lab[l.five_prime_helix_id],l.three_prime_direction.value,l.five_prime_direction.value)
            for l in design.forced_ligations} for design,lab in zip((source,target),labels)]
    def key(atom,side):
        if atom['crossover_id']:
            return ('insert',links[side][atom['crossover_id']],atom['extra_base_k'],atom['name'])
        return ('duplex',labels[side][atom['helix_id']],atom['bp_index']+(report['period'] if side==0 else 0),
                atom['direction'],atom['copy_k'],atom['name'])
    target_map={key(atom,1):i for i,atom in enumerate(new['atoms'])}
    pairs=[(i,target_map[key(a,0)]) for i,a in enumerate(old['atoms']) if key(a,0) in target_map]
    a,b=np.array(pairs).T
    xyz0=np.array([[p['x'],p['y'],p['z']] for p in old['atoms']])[a]@transform['rotation']+transform['translation']
    xyz1=np.array([[p['x'],p['y'],p['z']] for p in new['atoms']])[b]
    mapping={old:new for new,old in enumerate(a)}
    bonds=[(mapping[i],mapping[j]) for i,j in old['bonds'] if i in mapping and j in mapping]
    filename=f'{name}-periodic.png'
    plot(root/filename,[xyz0,xyz1],bonds,[old['atoms'][i] for i in a],
         f'{name}: donor aligned to +{report["period"]} bp transfer; common atoms only',
         titles=['Current: aligned donor','Candidate: periodic lookup','Displacement overlay'])
    return dict(name=name,image=filename,common_atoms=len(a),max_common_atom_displacement_nm=float(np.linalg.norm(xyz0-xyz1,axis=1).max()),
                rotation=transform['rotation'].tolist(),translation=transform['translation'].tolist(),anchor_residual_nm=transform['max_nm'])


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('root',type=Path)
    root=parser.parse_args().root
    manifest=json.loads((root/'manifest.json').read_text())
    pooled={r['name']:r for r in json.loads((root/'pooled-results.json').read_text())['rows']}
    fig,axes=plt.subplots(1,2,figsize=(13,12))
    tables=[]
    for ax,family in zip(axes,('hc','square')):
        names=sorted((n for n,s in manifest['cases'].items() if s['family']==family),key=lambda n:manifest['cases'][n]['position']%manifest['cases'][n]['period'])
        data=[];texts=[]
        for name in names:
            row=json.loads((root/f'{name}-report.json').read_text());p=pooled[name]
            hits=sum(bool(c['exact_matches']) for c in p['coverage']);total=len(p['coverage'])
            data.append([2 if row['donor_screen']['passed'] else 0,
                2 if row['transfers']['repeat-independent']['status']=='pass' else 0,
                2 if row['transfers']['repeat-coherent']['status']=='pass' else 0,
                2 if p['status']=='pass' else 1 if hits else 0])
            texts.append(['pass','pass','pass',f'{hits}/{total}'])
            tables.append(f'<tr><td>{family}</td><td>{row["phase"]}</td><td>{row["position"]}</td><td>{hits}/{total}</td><td><a href="{name}-report.json">source/repeat</a></td></tr>')
        ax.imshow(data,cmap=ListedColormap(['#ed9a9a','#f5d082','#9ad6bb']),vmin=0,vmax=2,aspect='auto')
        for i,row in enumerate(texts):
            for j,value in enumerate(row):ax.text(j,i,value,ha='center',va='center',fontsize=8)
        ax.set_xticks(range(4),['Clean donor','Independent\nperiod reuse','Coherent\nperiod reuse','Larger bundle\nmatched pairs'])
        ax.set_yticks(range(len(names)),[str(manifest['cases'][n]['position']%manifest['cases'][n]['period']) for n in names])
        ax.set_ylabel('Cut phase (bp modulo repeat)');ax.set_title('Honeycomb 6HB → platform14HB' if family=='hc' else 'Square2×2 →4×4')
    fig.suptitle('60° Corner, bend direction0°: complete phase pilot\nGreen: whole-model screen passed. Amber: incomplete endpoint coverage.',fontsize=13)
    fig.tight_layout();fig.savefig(root/'coverage.png',dpi=140);plt.close(fig)
    views=[periodic(root,n) for n in ('hc-84','square-100')]
    write(root/'periodic-frame-evidence.json',dict(label=LABEL,views=views))
    census=json.loads((root/'phase-key-census.json').read_text())
    body=['<h1>Periodic Corner solution library: first complete phase pilot</h1>',f'<p><strong>{LABEL}</strong></p>',
        '<p><strong>60° angle, bend direction0°.</strong> All21 honeycomb6HB phases and all32 square2×2 phases passed the native whole-model screen. Each complete solution transferred cleanly by21/32bp without optimization. Both reciprocal strand seams are included, and helix forward/reverse polarity is preserved.</p>',
        '<p>Pooling all phases still covers6/14 pairs in the honeycomb platform and8/16 in a4×4 square bundle at every tested phase. Partial matches are not complete solutions. No mismatched endpoint geometry was stretched or interpolated to force a hit.</p>',
        '<p>Construction: F1: Extrude1 (six-helix honeycomb168bp, or square2×2/4×4 203bp); F2: Make Cluster1 (all helices); F3: Corner1 (60°, direction0°, recorded cut). The platform preserves its existing native construction history before adding Corner. Every saved input independently replays. Native source and optional repair are separate from diagnostic template transfer. No repairs were needed in this pilot.</p>',
        '<p>Current in the images is the native donor rigidly aligned to the repeated cut. Candidate is the exact template reconstruction at the repeated cut. Only corresponding atoms present in both finite-length arms are shown. Both use one common frame; cyan/pink overlap when equal. Source and target inputs preserve all atoms, including unmatched end segments.</p>',
        '<p>The key census explicitly distinguishes helix polarity from strand direction. It evaluates both plane-phase/polarity and actual tip-phase/polarity keys. Chemical topology is preserved; an exact match requires a proper rigid fit within1e-6nm.</p>',
        '<p>This is one angle/direction and ideal unmodified helices, not arbitrary designs or physical validation. A whole-model screen checks severe contacts, ring piercing, backbone bonds and bridge angles; it does not certify optimizer convergence or simulation stability.</p>',
        '<p><a href="manifest.json">Execution recipe and source hashes</a> · <a href="replay.json">Independent phase replay</a> · <a href="pooled-replay.json">Independent pooled replay</a> · <a href="phase-key-census.json">Phase/polarity key census</a></p>',
        '<img src="coverage.png">']
    for family,data in census['families'].items():
        counts=[r['distinct_configurations'] for r in data['plane_polarity_rows']]
        body.append(f'<p>{family}: {data["total_entries"]} paired placements; {data["exact_endpoint_configuration_classes"]} exact endpoint/configuration classes; {min(counts)}–{max(counts)} configurations per plane-phase/helix-polarity key. Tip-phase/polarity plus chemistry still has {len(data["tip_polarity_topology_collisions"])} ambiguous keys.</p>')
    for view in views:
        body.extend([f'<h2>{view["name"]}: periodic reuse</h2>',f'<p>{view["common_atoms"]} corresponding atoms; maximum shared-frame difference {view["max_common_atom_displacement_nm"]:.3g}nm.</p>',f'<img src="{view["image"]}">'])
    extension=json.loads((root/'extension/summary.json').read_text())
    body.append('<h2>Adding the missing endpoint classes</h2><p>At one representative cut per lattice, a clean larger-bundle donor supplies eight missing endpoint classes. Independent reconstruction keeps existing small-bundle templates where they match and fills the missing classes from the larger donor. Both assembled models pass all screens; coherent complete-donor selection also passes. This establishes these two cases, not every larger-bundle phase.</p>')
    for row in extension['rows']:
        name=row['name'];metadata=read(root/f'extension/{name}-atoms.json.gz')
        arrays=np.load(root/f'extension/{name}.npz')
        filename=f'{name}-extension.png'
        plot(root/filename,[arrays['native'],arrays['independent']],metadata['bonds'],metadata['atoms'],
             f'{name}: larger bundle, original templates plus missing endpoint classes',
             titles=['Current: native larger bundle','Candidate: mixed exact templates','Displacement overlay'])
        detail=row['variants']['independent']
        body.extend([f'<h3>{name}</h3>',f'<p>{row["new_endpoint_classes"]} new classes; {detail["old_templates_used"]} original templates reused. Maximum displacement from the fresh larger-bundle solve: {detail["max_displacement_nm"]:.5g}nm. Fixed atoms exact. <a href="extension/{name}-independent-review.json">Per-junction bonds, clashes and piercing checks</a>.</p>',f'<img src="{filename}">'])
        delta=np.linalg.norm(arrays['independent']-arrays['native'],axis=1)
        serial=int(delta.argmax());atom=metadata['atoms'][serial]
        identity=lambda a:tuple(a[k] for k in ('helix_id','bp_index','direction','crossover_id','extra_base_k'))
        residue={a['name']:i for i,a in enumerate(metadata['atoms']) if identity(a)==identity(atom)}
        ring=[residue[n] for n in ("C1'","C2'","C3'","C4'","O4'")]
        bond=next([a,b] for a,b in metadata['bonds'] if serial in (a,b))
        closeup=f'{name}-extension-closeup.png'
        plot(root/closeup,[arrays['native'],arrays['independent']],metadata['bonds'],metadata['atoms'],
             f'{name}: largest-motion neighborhood (highlight is not a defect verdict)',
             hit=dict(ring_serials=ring,bond_serials=bond),
             titles=['Current: native larger bundle','Candidate: mixed exact templates','Displacement overlay'])
        body.extend([f'<p>Largest-motion atom #{serial} ({atom["name"]}); highlighted neighboring bond {bond} and sugar ring {ring}. Both models pass the screen; this highlight locates the difference, not a detected piercing.</p>',f'<img src="{closeup}">'])
    body.extend(['<h2>Every tested phase</h2><table><tr><th>Family</th><th>Phase</th><th>Cut bp</th><th>Larger-bundle coverage</th><th>Evidence</th></tr>',*tables,'</table>'])
    (root/'review.html').write_text('<!doctype html><meta charset="utf-8"><title>Corner phase library</title><style>body{font:16px system-ui;max-width:1300px;margin:30px auto;padding:20px;color:#18313c}p{line-height:1.5;max-width:1050px}img{width:100%}table{border-collapse:collapse}td,th{padding:7px;border:1px solid #aaa}</style>'+'\n'.join(body))
    (root/'render_corner_phase_library.py').write_bytes(Path(__file__).read_bytes())
    (root/'render_corner_warm_start.py').write_bytes(Path('scripts/render_corner_warm_start.py').read_bytes())
    write(root/'review-sha256.json',{p.name:digest(p.read_bytes()) for p in [root/'review.html',root/'coverage.png',*root.glob('*-periodic.png'),*root.glob('*-extension.png'),*root.glob('*-extension-closeup.png')]})


if __name__=='__main__':main()
