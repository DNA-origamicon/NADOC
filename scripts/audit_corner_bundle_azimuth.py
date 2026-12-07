"""Check implicit azimuth reuse in the existing runtime catalog, without fitting."""
import json
from pathlib import Path

import numpy as np

from backend.api import headless_build as hb, state
from backend.api.corner_preview import evaluate_corner_preview
from backend.core.models import LatticeType
from backend.library.corner_preview_library import PreviewLookup, library_root
from experiments.corner_per_helix_package import sha
from scripts.study_corner_phase_library import HC, save_input
from scripts.study_corner_angle_library import audit
from scripts.finalize_corner_per_helix import build_uncached
from scripts.benchmark_corner_warm_start import coordinates, LABEL


def main():
    root=Path('.development-artifacts/corner-bundle-azimuth');root.mkdir(parents=True,exist_ok=False)
    cases=[('hc',LatticeType.HONEYCOMB,HC,168,84,[(0,0),(7,240)]),
           ('square',LatticeType.SQUARE,[[r,c] for r in range(4) for c in range(4)],203,128,[(0,0),(16,180),(7,240),(7,236.25)])]
    (root/'manifest.json').write_text(json.dumps(dict(label=LABEL,authorization='A/B testing authorized',
        scope='Existing HC6 and square4x4 donor families,80degree bend; test d0 baseline and coupled BP/azimuth shifts using original library only. No fitting, no production changes.',
        script_sha256=sha(__file__),script_source=Path(__file__).read_text(),library_manifest_sha256=sha(library_root()/'manifest.json'),
        parent_implementation_archive_sha256=sha(Path('.development-artifacts/corner-azimuth-symmetry/implementation.tar.gz')),
        recipe='Create recorded native inputs, independently replay histories; build from original library without cache or optimizer; audit isolated and whole models; rebuild again and compare coordinates.'),indent=2)+'\n')
    rows=[];arrays={}
    for family,lattice,cells,length,position,configs in cases:
        with hb.scratch_session(lattice):
            hb.create_bundle(cells,length,lattice=lattice,separate_fresh_extrusions=False)
            base,_=state.copy_for_persist()
        for shift,azimuth in configs:
            name=f'{family}-bp{shift}-d{azimuth}'
            _,design=evaluate_corner_preview(base,dict(cluster_id=base.cluster_transforms[0].id,
                position_bp=position+shift,angle_deg=80,direction_deg=azimuth))
            path=root/(name+'-input.json.gz');save_input(path,design)
            lookup=PreviewLookup(design,80);model=build_uncached(lookup,design);verdict=audit(design,model)
            repeat=build_uncached(PreviewLookup(design,80),design)
            np.testing.assert_allclose(coordinates(model),coordinates(repeat),rtol=0,atol=1e-8)
            assert model.bonds==repeat.bonds
            arrays[name]=coordinates(model)
            row=dict(name=name,matched=len(lookup.events),total=len(lookup.events)+len(lookup.misses),
                passed=bool(verdict['passed']),clashes=len(verdict['whole']['clashes']),piercings=len(verdict['whole']['piercings']),
                input_sha256=sha(path),solver_calls=0,replay_max_nm=float(np.max(np.abs(coordinates(model)-coordinates(repeat)))))
            rows.append(row);print(json.dumps(row),flush=True)
            (root/(name+'-audit.json')).write_text(json.dumps(verdict,indent=2)+'\n')
    np.savez_compressed(root/'coordinates.npz',**arrays)
    (root/'report.json').write_text(json.dumps(dict(label=LABEL,rows=rows),indent=2)+'\n')

if __name__=='__main__':main()
