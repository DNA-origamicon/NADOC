"""Summarize and render retained angle-campaign evidence without molecular edits."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
from statistics import median

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from mpl_toolkits.mplot3d.art3d import Line3DCollection

from scripts.benchmark_corner_warm_start import LABEL, digest, write
from scripts.render_corner_warm_start import plot


def plot_clash(path, xyz, bonds, hit, title):
    focus=hit['serials']; center=np.concatenate([p[focus] for p in xyz]).mean(0)
    bound=max(.8,float(np.abs(np.concatenate([p[focus] for p in xyz])-center).max())+.25)
    ids=np.flatnonzero(np.minimum(*[np.linalg.norm(p-center,axis=1) for p in xyz])<bound)
    selected=set(ids); edges=np.array([(a,b) for a,b in bonds if a in selected and b in selected])
    fig=plt.figure(figsize=(15,5))
    for i,label in enumerate(['Native larger donor','Mixed templates: rejected','Displacement overlay']):
        ax=fig.add_subplot(1,3,i+1,projection='3d')
        for side in ([i] if i<2 else [0,1]):
            p=xyz[side];color=['#007a94','#c13d69'][side]
            ax.scatter(*p[ids].T,s=8,color=color)
            if len(edges):ax.add_collection3d(Line3DCollection(p[edges],colors=color,linewidths=.6))
            ax.scatter(*p[focus].T,s=45,color='red')
            ax.plot(*p[focus].T,linestyle=':',color='red',label='Nonbonded contact')
        ax.set(xlim=(center[0]-bound,center[0]+bound),ylim=(center[1]-bound,center[1]+bound),zlim=(center[2]-bound,center[2]+bound),title=label,xlabel='x (nm)',ylabel='y (nm)',zlabel='z (nm)')
        ax.set_box_aspect((1,1,1));ax.view_init(elev=20,azim=-55)
    fig.suptitle(title+' — red dotted line is a nonbonded contact, not a bond\n'+LABEL,fontsize=10)
    fig.tight_layout();fig.savefig(path,dpi=150);plt.close(fig)


def coverage(root, manifest, groups):
    fig,axes=plt.subplots(2,1,figsize=(16,6))
    for ax,(family,period) in zip(axes,[('hc',21),('square',32)]):
        cells=np.zeros((len(manifest['angles']),period),dtype=int)
        for i,angle in enumerate(manifest['angles']):
            for row in groups[(angle,family)]:
                phase=manifest['cases'][row['name']]['position']%period
                cells[i,phase]={'rejected-donor':0,'invalid':1,'pass':2}[row['transfer']['status']]
        ax.imshow(cells,cmap=ListedColormap(['#e7a0a0','#f0cb76','#91cdb5']),vmin=0,vmax=2,aspect='auto')
        for i in range(cells.shape[0]):
            for j in range(period):ax.text(j,i,['D','X','P'][cells[i,j]],ha='center',va='center',fontsize=9)
        ax.set_xticks(range(period));ax.set_xlabel('Cut-plane bp index modulo period')
        ax.set_yticks(range(len(manifest['angles'])),[str(a)+'°' for a in manifest['angles']])
        ax.set_title('Honeycomb 6HB → platform14HB' if family=='hc' else 'Square2×2 →4×4')
    fig.suptitle('P: mixed model passes · X: clean donors, mixing fails · D: donor fails, transfer skipped\n'+LABEL,fontsize=11)
    fig.tight_layout();fig.savefig(root/'coverage.png',dpi=150);plt.close(fig)


def chemical_failures(root, groups):
    from backend.core.atomistic import Atom
    from backend.core.corner_seam_closure import _key
    from backend.core.atomistic_helpers import _CANON_C3O3P, _CANON_O3PO5, _CANON_PO5C5
    result=[]
    for rows in groups.values():
        for row in rows:
            checks=[(size,audit['strict']) for size,audit in row['native'].items()]
            if 'audit' in row['transfer']:checks.append(('mixed',row['transfer']['audit']['strict']))
            for side,gate in checks:
                if gate.get('backbone_bonds_pass',True) and gate.get('bridge_angles_pass',True):continue
                size='large' if side=='mixed' else side;name=row['name']
                metadata_path=root/f'{name}-{size}-atoms.json.gz'
                with gzip.open(metadata_path,'rt') as stream:metadata=json.load(stream)
                atoms=[Atom(**a) for a in metadata['atoms']]
                with np.load(root/f'{name}-coordinates.npz') as arrays:xyz=arrays[side]
                bonds=np.array([(a,b) for a,b in metadata['bonds'] if {atoms[a].name,atoms[b].name}&{"O3'",'P','OP1','OP2',"O5'"}])
                lengths=np.linalg.norm(xyz[bonds[:,0]]-xyz[bonds[:,1]],axis=1)
                assert float(lengths.min())==gate['min_backbone_bond_nm']
                assert float(lengths.max())==gate['max_backbone_bond_nm']
                residues=defaultdict(dict)
                for atom in atoms:residues[_key(atom)][atom.name]=atom.serial
                chains=[]
                for i,j in metadata['bonds']:
                    a,b=atoms[i],atoms[j]
                    if a.name=='P' and b.name=="O3'":a,b=b,a
                    if a.name!="O3'" or b.name!='P' or not (a.crossover_id or b.crossover_id or a.helix_id!=b.helix_id):continue
                    first,last=residues[_key(a)],residues[_key(b)]
                    chains.append([first["C3'"],a.serial,b.serial,last["O5'"],last["C5'"]])
                chains=np.array(chains);segments=np.diff(xyz[chains],axis=1);norm=np.linalg.norm(segments,axis=2)
                angles=np.rad2deg(np.arccos(np.clip(-np.sum(segments[:,:-1]*segments[:,1:],axis=2)/(norm[:,:-1]*norm[:,1:]),-1,1)))
                reference=np.array([_CANON_C3O3P,_CANON_O3PO5,_CANON_PO5C5]);delta=np.abs(angles-reference)
                assert float(delta.max())==gate['max_bridge_angle_deviation_deg']
                bad_bonds=[dict(atom_serials=bonds[i].tolist(),length_nm=float(lengths[i])) for i in np.flatnonzero((lengths<.10)|(lengths>.20))]
                bad_angles=[dict(atom_serials=chains[i,j:j+3].tolist(),angle_deg=float(angles[i,j]),reference_deg=float(reference[j]),deviation_deg=float(delta[i,j])) for i,j in np.argwhere(delta>20)]
                result.append(dict(case=name,side=side,bad_bonds=bad_bonds,bad_angles=bad_angles,original_gate_extrema_exact=True,
                    atoms_sha256=digest(metadata_path.read_bytes()),coordinates_sha256=digest((root/f'{name}-coordinates.npz').read_bytes())))
    write(root/'chemistry-defects.json',dict(label=LABEL,rows=result))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('root',type=Path)
    root=parser.parse_args().root
    manifest=json.loads((root/'manifest.json').read_text());groups=defaultdict(list)
    for name,spec in manifest['cases'].items():
        groups[(spec['angle'],spec['family'])].append(json.loads((root/f'{name}-report.json').read_text()))
    summary=[]; views=[]
    body=[f'<h1>Corner angle and phase sweep</h1><p>{LABEL}</p>',
        '<p>Direction 0°. HC 6HB → 14HB platform; square 2×2 → 4×4. Each template includes both reciprocal strands and complete terminal residues. All native and mixed models receive whole-environment clash and ring-piercing checks. Severe-contact threshold: 0.08 nm; this is not a physical qualification.</p>',
        '<p><a href="manifest.json">Recipe, source hashes and scope</a> · <a href="replay.json">Independent replay</a> · <a href="table-inventory.json">Screened donor tables</a> · <a href="table-replay.json">Table replay</a></p>',
        '<table border="1"><tr><th>Angle</th><th>Family</th><th>Small pass</th><th>Large pass</th><th>Mixed pass</th><th>Large native median s</th><th>Lookup median s</th></tr>']
    for (angle,family),rows in sorted(groups.items()):
        count=len(rows)
        result=dict(angle_deg=angle,family=family,cases=count,
            small_pass=sum(r['native']['small']['passed'] for r in rows),
            large_pass=sum(r['native']['large']['passed'] for r in rows),
            mixed_pass=sum(r['transfer']['status']=='pass' for r in rows),
            mixed_rejected=sum(r['transfer']['status']=='invalid' for r in rows),
            donor_rejected=sum(r['transfer']['status']=='rejected-donor' for r in rows),
            mixed_clashes=sum(len(r['transfer']['audit']['whole']['clashes']) for r in rows if 'audit' in r['transfer']),
            mixed_piercings=sum(len(r['transfer']['audit']['whole']['piercings']) for r in rows if 'audit' in r['transfer']),
            mixed_between_template_clashes=sum(not h['within_one_template'] and len(h['template_indices'])>1 for r in rows if 'audit' in r['transfer'] for h in r['transfer']['audit']['whole']['clashes']),
            mixed_between_template_piercings=sum(not h['within_one_template'] and len(h['template_indices'])>1 for r in rows if 'audit' in r['transfer'] for h in r['transfer']['audit']['whole']['piercings']),
            native_large_median_s=median(r['build_seconds']['large'] for r in rows),
            native_small_median_s=median(r['build_seconds']['small'] for r in rows),
            native_large_phase_p95_s=float(np.percentile([r['build_seconds']['large'] for r in rows],95)),
            native_large_max_s=max(r['build_seconds']['large'] for r in rows),
            lookup_median_s=median([r['build_seconds']['lookup'] for r in rows if 'lookup' in r['build_seconds']]) if any('lookup' in r['build_seconds'] for r in rows) else None,
            local_piercings={s:sum(len(t['piercings']) for r in rows for t in r['native'][s]['templates']) for s in ('small','large')},
            whole_piercings={s:sum(len(r['native'][s]['whole']['piercings']) for r in rows) for s in ('small','large')},
            whole_clashes={s:sum(len(r['native'][s]['whole']['clashes']) for r in rows) for s in ('small','large')},
            cross_strand_piercings={s:sum(h['between_strands'] for r in rows for h in r['native'][s]['whole']['piercings']) for s in ('small','large')},
            between_template_piercings={s:sum(not h['within_one_template'] and len(h['template_indices'])>1 for r in rows for h in r['native'][s]['whole']['piercings']) for s in ('small','large')})
        summary.append(result)
        lookup='—' if result['lookup_median_s'] is None else f"{result['lookup_median_s']:.3f}"
        body.append(f'<tr><td>{angle}°</td><td>{family}</td><td>{result["small_pass"]}/{count}</td><td>{result["large_pass"]}/{count}</td><td>{result["mixed_pass"]}/{count}</td><td>{result["native_large_median_s"]:.3f}</td><td>{lookup}</td></tr>')
        invalid=next((r for r in rows if r['transfer']['status']=='invalid' and r['transfer']['audit']['whole']['clashes']),None)
        if invalid:
            name=invalid['name']
            with gzip.open(root/f'{name}-large-atoms.json.gz','rt') as stream:data=json.load(stream)
            with np.load(root/f'{name}-coordinates.npz') as arrays:
                filename=f'{name}-mixed-clash.png'
                plot_clash(root/filename,[arrays['large'],arrays['mixed']],data['bonds'],invalid['transfer']['audit']['whole']['clashes'][0],name)
            views.append(f'<h2>{name}: mixing clean donors introduces a clash</h2><img width="1200" src="{filename}"><p><a href="{name}-report.json">Exact contact and per-site deltas</a></p>')
        pierced_mix=next((r for r in rows if r['transfer']['status']=='invalid' and r['transfer']['audit']['whole']['piercings']),None)
        if pierced_mix:
            name=pierced_mix['name']
            with gzip.open(root/f'{name}-large-atoms.json.gz','rt') as stream:data=json.load(stream)
            with np.load(root/f'{name}-coordinates.npz') as arrays:
                filename=f'{name}-mixed-piercing.png'
                plot(root/filename,[arrays['large'],arrays['mixed']],data['bonds'],data['atoms'],name,
                    hit=pierced_mix['transfer']['audit']['whole']['piercings'][0],
                    titles=['Native larger donor','Mixed templates: rejected','Displacement overlay'])
            views.append(f'<h2>{name}: mixing clean donors introduces a piercing</h2><img width="1200" src="{filename}"><p><a href="{name}-report.json">Exact pierced ring, bond and per-site deltas</a></p>')
        chosen=[]
        passed=next((r for r in rows if r['transfer']['status']=='pass'),None)
        if passed:chosen.append((passed,'large',None))
        failed=next(((r,s,r['native'][s]['whole']['piercings'][0]) for r in rows for s in ('small','large') if r['native'][s]['whole']['piercings']),None)
        if failed:chosen.append(failed)
        for row,size,hit in chosen:
            name=row['name']
            with gzip.open(root/f'{name}-{size}-atoms.json.gz','rt') as stream:data=json.load(stream)
            with np.load(root/f'{name}-coordinates.npz') as arrays:
                xyz=arrays[size]; candidate=arrays['mixed'] if hit is None else xyz
                image=f'{name}-{size}-'+('mixed' if hit is None else 'piercing')+'.png'
                plot(root/image,[xyz,candidate],data['bonds'],data['atoms'],name,hit=hit,
                    titles=['Native '+size,'Mixed lookup' if hit is None else 'Same rejected geometry','Displacement overlay'])
            views.append(f'<h2>{name}: {"mixed transfer" if hit is None else "native piercing (no candidate)"}</h2><img width="1200" src="{image}"><p><a href="{name}-report.json">Exact atoms, bonds, rings and per-site deltas</a></p>')
    body.append('</table><p>Timings are single builds per phase, not repeated latency trials. Lookup timings exclude validation. Failed donors are not repaired or transferred. The candidate uses matching small-donor templates first and larger-donor templates for missing endpoint classes; it is not a small-donor-only generalization.</p>')
    chemistry=chemical_failures(root,groups)
    if chemistry:body.append('<p><a href="chemistry-defects.json">Exact bonds and angle triplets behind chemical-gate failures</a></p>')
    coverage(root,manifest,groups)
    body.append('<h2>Every angle and phase</h2><img width="1200" src="coverage.png">')
    body.extend(views)
    body.append('<h2>Every phase</h2><ul>')
    for name in manifest['cases']:
        body.append(f'<li><a href="{name}-report.json">{name}</a></li>')
    body.append('</ul>')
    (root/'review.html').write_text('<!doctype html><html><meta charset="utf-8"><title>Corner angle review</title><body>'+''.join(body)+'</body></html>')
    write(root/'metrics.json',dict(label=LABEL,rows=summary))
    source_paths=[Path(__file__),Path('scripts/render_corner_warm_start.py')]
    for source in source_paths:
        (root/source.name).write_bytes(source.read_bytes())
    write(root/'render-receipt.json',dict(label=LABEL,
        source_sha256={str(p):digest(p.read_bytes()) for p in source_paths},
        image_sha256={p.name:digest(p.read_bytes()) for p in root.glob('*.png')}))
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
