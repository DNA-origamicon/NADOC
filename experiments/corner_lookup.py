"""Exact Corner lookup numerics, reused only in the isolated background worker.

Only derived atom coordinates are changed. Misses are explicit; no optimization
is allowed in lookup construction. Complete-model screening is mandatory.
"""
from collections import defaultdict
from contextlib import ExitStack
from hashlib import sha256
import json
import gzip
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scipy.spatial.distance import pdist

from experiments.corner_endpoint_templates import EndpointCloud, NativeEndpointIndex, compare_endpoints

ROOT=Path('.development-artifacts/corner-angle-5deg')
COMPILED=Path('.development-artifacts/corner-lookup/table')


class LookupNeedsNativeFit(ValueError):
    """The whole structure includes geometry that cannot be built by lookup alone."""


def tuples(value):
    return tuple(tuples(v) for v in value) if isinstance(value,list) else value


def signature(keys,xyz):
    return keys,np.round(pdist(xyz),4).tobytes()


def fit_atoms(index,pair,anchor,model):
    fixed=set(anchor.keys); entries=[]
    links=index.pairs[pair]
    for side,hid in enumerate(pair):
        for direction in ('FORWARD','REVERSE'):
            bp=next(getattr(link,role+'_bp') for link in links for role in ('three_prime','five_prime')
                    if getattr(link,role+'_helix_id')==hid and getattr(link,role+'_direction').value==direction)
            for a in index.residues[hid,bp,direction]:
                if (side,direction,a.residue,a.name) not in fixed:
                    entries.append(((0,side,direction,0,a.residue,a.name),a.serial))
    for link in links:
        side=pair.index(link.three_prime_helix_id)
        for a in model.atoms:
            if a.crossover_id==link.id:
                entries.append(((1,side,link.three_prime_direction.value,a.extra_base_k,a.residue,a.name),a.serial))
    entries.sort()
    return tuple(k for k,_ in entries),[i for _,i in entries]


def lookup_screen(source,model):
    """Whole environment veto plus the explicit review bridge-angle envelope."""
    from experiments.corner_fast_fit import whole_model_screen
    from backend.core.corner_seam_closure import _key
    from backend.core.atomistic_helpers import _CANON_C3O3P, _CANON_O3PO5, _CANON_PO5C5
    report=whole_model_screen(source,model)
    residues=defaultdict(dict)
    for atom in model.atoms:
        residues[_key(atom)][atom.name]=atom.serial
    chains=[]
    for i,j in model.bonds:
        a,b=model.atoms[i],model.atoms[j]
        if a.name=='P' and b.name=="O3'":
            a,b=b,a
        if (a.name!="O3'" or b.name!='P'
                or not (a.crossover_id or b.crossover_id or a.helix_id!=b.helix_id)):
            continue
        first,last=residues[_key(a)],residues[_key(b)]
        chains.append([first["C3'"],a.serial,b.serial,last["O5'"],last["C5'"]])
    if not chains:
        return {**report,'passed':False,'reason':'No Corner bridge chains'}
    xyz=np.array([(a.x,a.y,a.z) for a in model.atoms])
    segments=np.diff(xyz[np.array(chains)],axis=1)
    lengths=np.linalg.norm(segments,axis=2)
    cosine=-np.sum(segments[:,:-1]*segments[:,1:],axis=2)/(lengths[:,:-1]*lengths[:,1:])
    angles=np.rad2deg(np.arccos(np.clip(cosine,-1,1)))
    deviation=float(np.max(np.abs(angles-[_CANON_C3O3P,_CANON_O3PO5,_CANON_PO5C5])))
    angle_pass=bool(np.isfinite(deviation) and deviation<=20)
    return {**report,'passed':report['passed'] and angle_pass,
            'bridge_angles_pass':angle_pass,'max_bridge_angle_deviation_deg':deviation}


class Lookup:
    def __init__(self,root=None,donors=None):
        root=Path(root) if root is not None else COMPILED if (COMPILED/'scan.json').is_file() else ROOT
        compiled=root.resolve()==COMPILED.resolve()
        donors=Path(donors) if donors is not None else root/'no-donors' if compiled else Path('.development-artifacts/corner-lookup/donors')
        manifest=json.loads((root/'scan.json').read_text())
        from backend.api.corner_fit_review import geometry_digest, implementation_digest
        if compiled and manifest.get('implementation_sha256')!=implementation_digest():
            raise ValueError('Compiled lookup provider changed; independently qualify and rebuild the table')
        self.input_hashes={str(root/n):sha256((root/n).read_bytes()).hexdigest() for n in ('scan.json','numeric-clouds.npz')}
        self.groups=defaultdict(list);self.identities=defaultdict(list);self.entries=[]
        with np.load(root/'numeric-clouds.npz',allow_pickle=False) as clouds:
            for case in manifest['cases']:
                for label,keys in case['numeric_atom_keys'].items():
                    # Independently reproduced native ring defects in these two pairs.
                    if case['case']=='85-depth' and int(label) in (7,15):
                        continue
                    prefix=f"{case['case']}-{label}"
                    anchor=EndpointCloud(tuples(keys['anchors']),clouds[prefix+'-anchors'])
                    entry={'id':prefix,'anchor':anchor,'fit_keys':tuples(keys['fit']),
                           'xyz':clouds[prefix+'-fit'].copy(),'source':case['source']}
                    self.add(entry)
        for path in sorted(donors.glob('*.json.gz')):
            raw=path.read_bytes();evidence=json.loads(gzip.decompress(raw))
            journal=evidence['review_feature_log'][0]
            if (journal['command']['profile']!='repair-piercing-v1'
                    or journal['implementation_sha256']!=implementation_digest()
                    or journal['output_sha256']!=geometry_digest(evidence)
                    or evidence.get('independent_replay',{}).get('status')!='verified'
                    or not evidence['table_screen']['passed']):
                raise ValueError(f'Unqualified lookup donor: {path}')
            self.input_hashes[str(path)]=sha256(raw).hexdigest()
            for row in evidence['lookup_templates']:
                anchor=EndpointCloud(tuples(row['anchor_keys']),np.array(row['anchors']))
                self.add({'id':f'{path.stem}-{row["labels"][0]}','anchor':anchor,
                          'fit_keys':tuples(row['fit_keys']),'xyz':np.array(row['xyz']),
                          'source':{'review':str(path),'source_sha256':journal['source_sha256']}})
        self.events=[]

    def add(self,entry):
        anchor=entry['anchor']
        if (entry['xyz'].shape!=(len(entry['fit_keys']),3)
                or len(set(entry['fit_keys']))!=len(entry['fit_keys'])
                or not np.isfinite(entry['xyz']).all()):
            raise ValueError('Invalid stored flexible atom coordinates or identities')
        self.entries.append(entry)
        self.groups[signature(anchor.keys,anchor.xyz)].append(entry)
        self.identities[anchor.keys].append(entry)

    def matches(self,anchor,fit_keys):
        candidates=self.groups.get(signature(anchor.keys,anchor.xyz),())
        result=[]
        for entry in candidates:
            if fit_keys != entry['fit_keys']:
                continue
            match=compare_endpoints(entry['anchor'],anchor)
            if match is not None and match['max_nm']<=1e-6:
                result.append((entry,match))
        # Rounded fingerprints only accelerate the search. A bin boundary must
        # never reject an otherwise exact endpoint match.
        if not result:
            for entry in self.identities.get(anchor.keys,()):
                if fit_keys == entry['fit_keys']:
                    match=compare_endpoints(entry['anchor'],anchor)
                    if match is not None and match['max_nm']<=1e-6:
                        result.append((entry,match))
        return result

    def place(self,design,model,links):
        from backend.core import corner_seam_placement as placement
        from backend.core import corner_seam_bridge_math as bridges, corner_seam_closure as closure
        # Build native atom identities/bonds without either numerical minimizer.
        # Every flexible coordinate is then replaced by a matching stored solution.
        with patch.object(bridges,'minimize_bridge',lambda *a,**k:None), \
                patch.object(closure,'close_component',lambda *a,**k:None):
            placement._place_corner_seams(design,model,links)
        index=NativeEndpointIndex(design,model)
        plans=[];misses=[]
        for pair in index.pairs:
            anchor=index.candidates(pair,max_retreat=0)[0]
            keys,ids=fit_atoms(index,pair,anchor,model)
            matches=self.matches(anchor,keys)
            if not matches:
                misses.append([index.labels[h] for h in pair]);continue
            entry,match=matches[0]
            plans.append((ids,entry['xyz']@match['rotation']+match['translation']))
            self.events.append({'helix_labels':[index.labels[h] for h in pair],
                                'template':entry['id'],'alternatives':len(matches),'residual_nm':match['max_nm']})
        self.misses = misses
        if misses and not getattr(self, 'allow_misses', False):
            raise ValueError(f'LOOKUP_MISS: {misses}')
        for ids,xyz in plans:
            for i,point in zip(ids,xyz):
                model.atoms[i].x,model.atoms[i].y,model.atoms[i].z=map(float,point)

    def build(self,design, *, sites=None):
        from backend.core import atomistic,corner_seam_placement as placement
        from backend.core import atomistic_minimisers,corner_seam_closure
        from backend.core.corner_seam_cache import clear_fit_cache
        from backend.core.corner_seam_projection import clear_projection_cache
        from backend.core.atomistic_cache import clear_atomistic_cache
        from backend.core.corner_seam_dependencies import clear_dependencies
        clear_fit_cache();clear_projection_cache();clear_atomistic_cache();clear_dependencies()
        before=design.model_dump_json();self.events=[]
        try:
            with ExitStack() as stack:
                stack.enter_context(patch.object(placement,'place_corner_seams',self.place))
                # Guard against accidental hidden optimization on a claimed hit.
                stack.enter_context(patch('scipy.optimize.minimize',side_effect=LookupNeedsNativeFit('LOOKUP_NATIVE_REQUIRED: non-lookup geometry needs native fitting')))
                stack.enter_context(patch.object(atomistic_minimisers,'_scipy_minimize',side_effect=LookupNeedsNativeFit('LOOKUP_NATIVE_REQUIRED: non-lookup geometry needs native fitting')))
                stack.enter_context(patch.object(corner_seam_closure,'minimize',side_effect=LookupNeedsNativeFit('LOOKUP_NATIVE_REQUIRED: non-lookup geometry needs native fitting')))
                model=atomistic.build_atomistic_model(design, _loop_fit_sites=sites)
            assert design.model_dump_json()==before
            return model
        finally:
            clear_fit_cache();clear_projection_cache();clear_atomistic_cache();clear_dependencies()

    def build_validated(self,design):
        model=self.build(design)
        report=lookup_screen(design,model)
        if not report['passed']:
            raise ValueError(f'LOOKUP_INVALID: {report}')
        return model,report
