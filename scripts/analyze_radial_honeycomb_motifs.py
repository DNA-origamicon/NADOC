"""Read-only exact-subset and nearby-endpoint analysis for native radial 18HB.

No coordinate proposals are installed or persisted as structures. Retreats are
numeric endpoint proposals, not edits or certified insert-topology matches.
"""
import json
import os
from pathlib import Path
import tempfile
from hashlib import sha256

ROOT = Path('workspace/Shared Designs/Corner Studies/HC Lookup')
OUT = Path('.development-artifacts/hc-radial-18/motifs.json')


def coherent_subset(options):
    import numpy as np
    if not options or any(not choices for choices in options):
        return None
    for first, transform in options[0]:
        selected = []
        used = set()
        for choices in options:
            match = next(((entry, m) for entry, m in choices
                          if entry['id'] not in used
                          and entry['source']['review'] == first['source']['review']
                          and np.max(np.abs(m['rotation'] - transform['rotation'])) <= 1e-8
                          and np.linalg.norm(m['translation'] - transform['translation']) <= 1e-6), None)
            if match is None:
                break
            used.add(match[0]['id'])
            selected.append(match[0]['id'])
        if len(selected) == len(options):
            return {'source_review': first['source']['review'], 'templates': selected}
    return None


def run():
    import numpy as np
    from experiments.honeycomb_radial_sources import radial_source
    from experiments.corner_lookup import Lookup, fit_atoms, lookup_screen
    from experiments.corner_endpoint_templates import NativeEndpointIndex, search_templates
    from backend.core.atomistic import build_atomistic_model
    from backend.api.part_proof_commands import dependencies, execute
    from backend.core.part_history_contract import assess_part_history
    from backend.api.corner_fit_review import implementation_digest

    libraries = {name: Lookup(root=ROOT/name, donors=ROOT/'no-donors')
                 for name in ('table-6hb', 'table-platform')}
    result = {'provider_sha256': implementation_digest(),
              'analysis_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
              'inputs': {name: lib.input_hashes for name, lib in libraries.items()},
              'scope': 'Read-only endpoint comparisons. Exact subset anchors/chemistry are necessary, not sufficient for full-environment acceptance. No seed-convergence speed claim.',
              'cases': []}
    for position in (84, 70):
        for direction in (0, 30):
            d = radial_source(60, direction, position=position)
            raw = d.model_dump_json()
            proof = assess_part_history(d, execute=execute, dependencies=dependencies)
            assert proof['status'] == 'verified'
            model = build_atomistic_model(d)
            idx = NativeEndpointIndex(d, model)
            pairs = list(idx.pairs)
            labels = [idx.labels[pair[0]] for pair in pairs]
            assert sorted(labels) == list(range(18))
            row = {'angle':60, 'direction':direction, 'position':position,
                   'source_sha256':sha256(raw.encode()).hexdigest(), 'source_proof':proof,
                   'native_screen':lookup_screen(d, model), 'libraries': {}}
            for name, lib in libraries.items():
                by_label, pair_rows = {}, []
                for pair in pairs:
                    anchor = idx.candidates(pair, max_retreat=0)[0]
                    keys, ids = fit_atoms(idx, pair, anchor, model)
                    matches = lib.matches(anchor, keys)
                    label = idx.labels[pair[0]]
                    by_label[label] = matches
                    # An unadjusted starting seed must have the same movable atoms.
                    compatible = {e['id']:e['anchor'] for e in lib.entries if e['fit_keys'] == keys}
                    unadjusted = search_templates([anchor], compatible)
                    native_xyz = np.array([[model.atoms[i].x, model.atoms[i].y, model.atoms[i].z] for i in ids])
                    exact_geometry = []
                    for entry, transform in matches:
                        delta = entry["xyz"] @ transform["rotation"] + transform["translation"] - native_xyz
                        distance = np.linalg.norm(delta, axis=1)
                        exact_geometry.append({"template": entry["id"], "max_to_native_nm": float(distance.max()), "rmsd_to_native_nm": float(np.sqrt(np.mean(distance**2)))})
                    detail = {'helix_labels':[idx.labels[h] for h in pair],
                              'exact_alternatives':len(matches),
                              'exact_geometry_to_native':exact_geometry,
                              'fixed_topology_seed_search':unadjusted}
                    if not matches and name == 'table-platform':
                        detail['retreat_search'] = search_templates(
                            idx.candidates(pair,max_retreat=8),
                            {e['id']:e['anchor'] for e in lib.entries})
                    pair_rows.append(detail)
                groups = []
                for start in (0,6,12):
                    ring = list(range(start,start+6))
                    edges = [(ring[i],ring[(i+1)%6]) for i in range(6)]
                    groups.append({'helix_labels':ring,
                        'matched_seams':sum(bool(by_label[label]) for label in ring),
                        'coherent_6hb':coherent_subset([by_label[label] for label in ring]),
                        'adjacent_2hb':[
                            {'helix_labels':list(edge),'coherent_match':coherent_subset([by_label[label] for label in edge])}
                            for edge in edges]})
                row['libraries'][name]={'pairs':pair_rows,'six_helix_groups':groups}
            assert d.model_dump_json() == raw
            result['cases'].append(row)
            OUT.parent.mkdir(parents=True,exist_ok=True)
            OUT.write_text(json.dumps(result,indent=2,allow_nan=False))
            print('ANALYZED',position,direction,[(k,[g['matched_seams'] for g in v['six_helix_groups']]) for k,v in row['libraries'].items()],flush=True)
    assert implementation_digest() == result['provider_sha256']


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='nadoc-hc-radial-') as scratch:
        os.environ.update(NADOC_WORKSPACE=str(Path(scratch)/'workspace'),
                          NADOC_DISPLAY_CACHE_DIR=str(Path(scratch)/'cache'),
                          NADOC_DISABLE_SESSION_CACHE='1',NADOC_CORNER_WORKER='1',
                          OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
        run()
