"""Search existing native Corner tips without authoring or saving a candidate."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from backend.core.models import Design
from backend.core.atomistic import build_atomistic_model
from experiments.corner_endpoint_templates import NativeEndpointIndex, search_templates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--max-retreat',type=int,default=8,choices=range(33))
    args = parser.parse_args()
    root = Path('.development-artifacts/corner-endpoint-templates')
    root.mkdir(parents=True,exist_ok=True)
    folder = Path('workspace/Shared Designs/Corner Studies')
    title = 'Square 2x8 - Corner 90deg - direction 0 - bp100'
    inputs = {'depth':folder/(title+'.nadoc'), 'hinge':folder/(title+' - along hinge.nadoc')}
    files = [Path(__file__),Path('experiments/corner_endpoint_templates.py'),Path('experiments/square_corner_units.py')]
    implementation = {str(p):sha256(p.read_bytes()).hexdigest() for p in files}
    from backend.api.corner_fit_review import implementation_digest
    provider = implementation_digest()
    indices, catalogs, manifests, pooled = {}, {}, {}, {}
    for name,path in inputs.items():
        raw = path.read_bytes()
        design = Design.model_validate_json(raw)
        before = design.model_dump_json()
        start = perf_counter()
        model = build_atomistic_model(design)
        native_seconds = perf_counter()-start
        positions = np.array([[a.x,a.y,a.z] for a in model.atoms])
        index = NativeEndpointIndex(design,model)
        indices[name] = index
        catalogs[name] = {}
        records = []
        for pair in index.pairs:
            # Keep both the first 2x2 holdout bank and all native pair classes.
            first_unit = all(v < 2 for v in index.helices[pair[0]].grid_pos)
            key = f'{name}: helices {index.labels[pair[0]]}/{index.labels[pair[1]]}'
            pooled[key] = index.candidates(pair,max_retreat=0)[0]
            if first_unit:
                catalogs[name][key] = pooled[key]
            records.append({'template':key,'tip_bps':[[l.three_prime_bp,l.five_prime_bp]
                for l in index.pairs[pair]],'insert_sequences':[l.extra_bases for l in index.pairs[pair]],
                'anchor_sha256':sha256(pooled[key].xyz.tobytes()).hexdigest()})
        assert len(catalogs[name]) == 4
        assert design.model_dump_json() == before and path.read_bytes() == raw
        np.testing.assert_array_equal([[a.x,a.y,a.z] for a in model.atoms],positions)
        manifests[name] = {'path':str(path),'sha256':sha256(raw).hexdigest(),
            'native_model_seconds':native_seconds,'templates':records}
        print(name,'native catalog ready',flush=True)
    scenarios = []
    for source,target,holdout in [('hinge','hinge',True),('depth','depth',True),('hinge','depth',False),('pooled','depth',False)]:
        index = indices[target]
        rows = []
        started = perf_counter()
        for pair in index.pairs:
            if holdout and all(v < 2 for v in index.helices[pair[0]].grid_pos):
                continue
            before = index.design.model_dump_json()
            candidates = index.candidates(pair,max_retreat=args.max_retreat)
            self_key = f'{target}: helices {index.labels[pair[0]]}/{index.labels[pair[1]]}'
            library = ({key:value for key,value in pooled.items() if key != self_key}
                       if source == 'pooled' else catalogs[source])
            result = search_templates(candidates,library)
            result['helix_labels'] = [index.labels[hid] for hid in pair]
            result['original_tip_bps'] = [[link.three_prime_bp,link.five_prime_bp] for link in index.pairs[pair]]
            result['original_insert_sequences'] = [link.extra_bases for link in index.pairs[pair]]
            original_tips = [next(getattr(link,role+'_bp') for link in index.pairs[pair]
                for role in ('three_prime','five_prime') if getattr(link,role+'_helix_id') == hid) for hid in pair]
            result['tip_bps_by_helix'] = original_tips
            for field in ('selected','closest'):
                if result[field] is not None:
                    result[field]['proposed_tip_bps'] = [bp+offset for bp,offset in zip(original_tips,result[field]['offsets_bp'])]
                    result[field]['duplex_nucleotides_removed'] = 2*sum(result[field]['retreat_bp'])
            assert index.design.model_dump_json() == before
            rows.append(result)
        seconds = perf_counter()-started
        summary = {'source':source,'target':target,'holdout':holdout,'exclude_self':source=='pooled','search_seconds':seconds,
            'pairs':len(rows),'unadjusted_matches':sum(r['unadjusted'] is not None and r['unadjusted']['classification']!='miss' for r in rows),
            'selected_matches':sum(r['selected'] is not None for r in rows),
            'changed_matches':sum(r['selected'] is not None and sum(r['selected']['retreat_bp'])>0 for r in rows)}
        print(json.dumps(summary),flush=True)
        scenarios.append({**summary,'rows':rows})
    assert implementation == {str(p):sha256(p.read_bytes()).hexdigest() for p in files}
    assert provider == implementation_digest()
    result = {'schema':'nadoc.corner-endpoint-search.v1','max_retreat_bp':args.max_retreat,
        'exact_tolerance_nm':1e-6,'seed_tolerance_nm':.05,'seed_phase_tolerance_deg':5,
        'native_provider_digest':provider,
        'implementation':implementation,
        'sources':manifests,'scenarios':scenarios,
        'limitations':['Read-only paired-tip proposals; no edited part or assembled candidate exists.',
            'Only inward retreat within existing ordinary domains; no extension into removed wedges.',
            'An endpoint match requires subsequent native recorded rerouting and whole-model clash/bond/ring checks.',
            '0.05 nm / 5 degree seed thresholds are experimental, not geometry acceptance criteria.',
            'Single square angle and cut; honeycomb and simulations are not qualified.']}
    for name,path in inputs.items():
        assert sha256(path.read_bytes()).hexdigest() == manifests[name]['sha256']
    destination = root/f'retreat-{args.max_retreat}.json'
    destination.write_text(json.dumps(result,indent=2,allow_nan=False))
    print(destination,flush=True)


if __name__ == '__main__':
    main()
