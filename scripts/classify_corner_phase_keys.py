"""Read-only endpoint-equivalence census, explicitly including helix polarity."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path

from experiments.corner_endpoint_templates import compare_endpoints
from experiments.corner_lookup_fast import FastLookup
from scripts.benchmark_corner_warm_start import LABEL, digest, write


def classes(members):
    representatives=[]
    for entry,description in members:
        found=False
        for old,_ in representatives:
            if entry['fit_keys'] != old['fit_keys']: continue
            match=compare_endpoints(old['anchor'],entry['anchor'])
            if match is not None and match['max_nm'] <= 1e-6:
                found=True;break
        if not found: representatives.append((entry,description))
    return representatives


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    root=parser.parse_args().root
    output=dict(label=LABEL,angle_deg=60,bend_direction_deg=0,tolerance_nm=1e-6,
                definition='Paired duplex endpoints include both reciprocal strand seams. Helix polarity is the native helix.direction, not strand.direction.',families={})
    for family in ('hc','square'):
        library=FastLookup(root=root/'tables'/family,donors=root/'no-donors')
        reports={};inputs={};cursors=defaultdict(int);by_plane=defaultdict(list);by_tips=defaultdict(list)
        for entry in library.entries:
            name=entry['source']['review']
            if name not in reports:
                reports[name]=json.loads((root/f'{name}-report.json').read_text())
                with gzip.open(root/f'{name}-source.json.gz','rt') as f:inputs[name]=json.load(f)['design']
            report=reports[name]; pair=report['pairs'][cursors[name]];cursors[name]+=1
            helices={h['label'] if h['label'] is not None else i:h for i,h in enumerate(inputs[name]['helices'])}
            directions=tuple(helices[label]['direction'] for label in pair['helix_labels'])
            desc=dict(donor=name,helix_labels=pair['helix_labels'],helix_polarities=directions,
                      plane_phase=report['phase'],tip_bps=pair['tip_bps'],tip_phases=pair['tip_phases'],insert_counts=pair['insert_counts'])
            by_plane[(report['phase'],directions)].append((entry,desc))
            by_tips[(tuple(pair['tip_phases']),directions,entry['anchor'].keys,entry['fit_keys'])].append((entry,desc))
        plane_rows=[];tip_collisions=[]
        for (phase,polarity),members in sorted(by_plane.items()):
            groups=classes(members)
            plane_rows.append(dict(phase=phase,helix_polarities=polarity,distinct_configurations=len(groups),
                                   examples=[desc for _,desc in groups]))
        for (tips,polarity,_,_),members in by_tips.items():
            groups=classes(members)
            if len(groups)>1:
                distance=compare_endpoints(groups[0][0]['anchor'],groups[1][0]['anchor'])['max_nm']
                tip_collisions.append(dict(tip_phases=tips,helix_polarities=polarity,distinct_configurations=len(groups),
                    same_chemistry=True,first_two_anchor_residual_nm=distance,examples=[desc for _,desc in groups]))
        output['families'][family]=dict(plane_polarity_rows=plane_rows,tip_polarity_topology_collisions=tip_collisions,
            total_entries=len(library.entries),exact_endpoint_configuration_classes=len(classes([(e,{}) for e in library.entries])))
    write(root/'phase-key-census.json',output)
    (root/'classify_corner_phase_keys.py').write_bytes(Path(__file__).read_bytes())
    write(root/'phase-key-census-provenance.json',dict(script_sha256=digest(Path(__file__).read_bytes()),
        inputs={str(p.relative_to(root)):digest(p.read_bytes()) for p in (root/'tables').rglob('*') if p.is_file()},
        output_sha256=digest((root/'phase-key-census.json').read_bytes())))
    print(json.dumps({family:dict(entries=data['total_entries'],classes=data['exact_endpoint_configuration_classes'],
        plane_polarity_min=min(r['distinct_configurations'] for r in data['plane_polarity_rows']),
        plane_polarity_max=max(r['distinct_configurations'] for r in data['plane_polarity_rows']),
        tip_collisions=len(data['tip_polarity_topology_collisions'])) for family,data in output['families'].items()}))


if __name__=='__main__':main()
