"""Read-only summary of completed neighbor repair evidence and fixed defects."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys


def main(root):
    recipe=json.loads((root/'recipe.json').read_text());summary=json.loads((root/'summary.json').read_text())
    assert len(summary)==len(recipe['plans']), 'Repair run incomplete'
    rows=[];groups=defaultdict(Counter);raw_attempts=raw_passes=0
    for entry in summary:
        name=entry['name'];spec=recipe['specs'][name]
        original=json.loads((root/'inputs'/name/'report.json').read_text())
        report=json.loads((root/name/'report.json').read_text())
        def rank(t):
            a=t['audit'];s=a['strict'];w=a['whole']
            return (int(not s['backbone_bonds_pass'])+int(not s['bridge_angles_pass']),len(w['clashes'])+len(w['piercings']),len(w['piercings']))
        before=min(original['trials'],key=rank);moving=set(original['movable_atom_serials'])
        fixed_clashes=[h for h in before['audit']['whole']['clashes'] if moving.isdisjoint(h['serials'])]
        fixed_piercings=[h for h in before['audit']['whole']['piercings'] if moving.isdisjoint(h['bond_serials']+h['ring_serials'])]
        raw=[t for t in report['trials'] if t['tag'].endswith('-interpolated')]
        raw_attempts+=len(raw);raw_passes+=sum(t['audit']['passed'] for t in raw)
        skips=[]
        for skip in report['skipped']:
            target=json.loads((root/'inputs'/name/'recipe.json').read_text())['construction']['insert_counts']
            reasons=[]
            for donor in skip['donors']:
                dr=json.loads((root/'inputs'/donor/'report.json').read_text())
                dc=json.loads((root/'inputs'/donor/'recipe.json').read_text())['construction']['insert_counts']
                if dr['status']!='solved':reasons.append('unsolved donor')
                if dc!=target:reasons.append('insert count mismatch')
            skips.append(dict(axis=skip['axis'],reasons=sorted(set(reasons))))
        row=dict(name=name,condition=spec,status=entry['status'],best_original_tag=before['tag'],selected=entry['selected'],
                 fixed_clashes=fixed_clashes,fixed_piercings=fixed_piercings,skips=skips,
                 replay_max_delta_nm=report['replay_max_delta_nm'])
        if entry['selected']:
            selected=next(t for t in report['trials'] if t['tag']==entry['selected'])
            row.update(before_volume_nm3=before['volume_nm3'],after_volume_nm3=selected['volume_nm3'],audit=selected['audit'])
        rows.append(row);groups[spec['angle']][entry['status']]+=1
    counts=Counter(r['status'] for r in rows)
    result=dict(counts=dict(counts),original_solved=recipe['source_counts']['solved'],
                combined_solved=recipe['source_counts']['solved']+counts['repaired'],
                raw_midpoints=raw_attempts,raw_midpoint_passes=raw_passes,
                fixed_defect_cases=sum(bool(r['fixed_clashes'] or r['fixed_piercings']) for r in rows),
                remaining_without_fixed_defect=[r['name'] for r in rows if r['status']!='repaired' and not(r['fixed_clashes'] or r['fixed_piercings'])],
                angles={k:dict(v) for k,v in sorted(groups.items())},rows=rows)
    (root/'assessment.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2))


if __name__=='__main__':main(Path(sys.argv[1]))
