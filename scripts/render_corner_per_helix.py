"""Shared-frame inspection of the pilot's regenerated endpoint transfers."""
import argparse
import gzip
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from backend.core.atomistic import Atom, AtomisticModel
from experiments.corner_endpoint_templates import NativeEndpointIndex
from experiments.corner_lookup import fit_atoms
from scripts.study_corner_phase_library import load_input
from scripts.benchmark_corner_warm_start import compare
from scripts.finalize_corner_per_helix import build_uncached
from backend.library.corner_preview_library import PreviewLookup


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-per-helix-80'))
    args=p.parse_args();root=args.root
    d=load_input(root/'inputs/target.json.gz')
    raw=json.loads(gzip.decompress((root/'source-atoms.json.gz').read_bytes()))
    model=AtomisticModel([Atom(**a) for a in raw['atoms']],[tuple(b) for b in raw['bonds']])
    index=NativeEndpointIndex(d,model)
    with np.load(root/'coordinates.npz',allow_pickle=False) as z:
        current=z['source-solved']
    assert json.loads((root/'finalization.json').read_text())['verified']
    fitted=build_uncached(PreviewLookup(d,80,root=root/'extension-only'),d)
    candidate=np.array([[a.x,a.y,a.z] for a in fitted.atoms])
    detail=compare(d,model,fitted)
    (root/'comparison-details.json').write_text(json.dumps(detail,indent=2)+'\n')
    fig=plt.figure(figsize=(12,12));rows=[];movable=set()
    for pair in index.pairs:
        anchor=index.candidates(pair,max_retreat=0)[0];_,ids=fit_atoms(index,pair,anchor,model);movable.update(ids)
        delta=np.linalg.norm(candidate[ids]-current[ids],axis=1)
        rows.append(dict(helix=index.labels[pair[0]],fit_atom_serials=ids,max_displacement_nm=float(delta.max())))
    missing=[0,5,6,11,12,17]
    for number,label in enumerate(missing):
        row=next(r for r in rows if r['helix']==label);ids=row['fit_atom_serials']
        origin=candidate[ids].mean(axis=0)
        ax=fig.add_subplot(2,3,number+1,projection='3d')
        for xyz,color,marker,title in [(current,'#2166ac','o','Existing validated fallback'),(candidate,'#d6604d','x','Library reuse')]:
            points=xyz[ids]-origin
            ax.scatter(*points.T,c=color,marker=marker,s=6,alpha=.7,label=title)
        ax.set_title(f'Helix {label}: max Δ {row["max_displacement_nm"]:.2g} nm')
        ax.set_xlabel('x (nm)');ax.set_ylabel('y (nm)');ax.set_zlabel('z (nm)')
        ax.set_box_aspect((1,1,1))
        ax.locator_params(nbins=3);ax.tick_params(labelsize=8)
        if number==0:ax.legend(fontsize=7,loc='upper left')
    fixed=sorted(set(range(len(current)))-movable)
    np.testing.assert_array_equal(current[fixed],candidate[fixed])
    report=dict(label='A/B diagnostic — not an authored design or approved production geometry',
        current='Regenerated existing production pipeline, including validated local repair',
        candidate='Exact template reuse with old entries preferred; no fitting',
        fixed_atoms_exact=True,n_fixed=len(fixed),max_displacement_nm=float(np.max(np.linalg.norm(candidate-current,axis=1))),
        junctions=rows)
    (root/'displacements.json').write_text(json.dumps(report,indent=2)+'\n')
    fig.suptitle('80° corner: existing validated solution vs per-helix library reuse\nA/B diagnostic — not an authored design or approved production geometry')
    fig.subplots_adjust(top=.9,bottom=.06,hspace=.3,wspace=.12);fig.savefig(root/'comparison.png',dpi=150);plt.close(fig)
    print(json.dumps({k:v for k,v in report.items() if k!='junctions'}))

if __name__=='__main__':main()
