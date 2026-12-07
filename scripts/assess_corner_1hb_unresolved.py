"""Read-only snapshot of campaign failures; no fitting or source edits."""
from collections import Counter
from datetime import datetime,timezone
import json
from pathlib import Path
import sqlite3

ROOT=Path('.development-artifacts/corner-1hb-intersection-v2')


def assess():
    with sqlite3.connect(f'file:{ROOT/"queue.sqlite3"}?mode=ro',uri=True) as con:
        con.execute('BEGIN')
        counts=dict(con.execute('SELECT status,COUNT(*) FROM cases GROUP BY status'))
        cases=con.execute("SELECT name,spec,status,detail FROM cases WHERE status IN ('unresolved','error') ORDER BY rowid").fetchall()
        angles=list(con.execute("SELECT json_extract(spec,'$.angle'),status,COUNT(*) FROM cases GROUP BY 1,2"))
    rows=[]
    for name,spec,status,detail in cases:
        row=dict(name=name,condition=json.loads(spec),status=status)
        if status=='error':row['detail']=json.loads(detail);rows.append(row);continue
        folder=ROOT/'cases'/name;r=json.loads((folder/'report.json').read_text())
        moving=set(r['movable_atom_serials']);trials=[]
        for trial in r['trials']:
            a=trial['audit'];s=a['strict'];w=a['whole']
            fixed_clashes=[hit for hit in w['clashes'] if moving.isdisjoint(hit['serials'])]
            fixed_piercings=[hit for hit in w['piercings'] if moving.isdisjoint(hit['bond_serials']+hit['ring_serials'])]
            trials.append(dict(tag=trial['tag'],bonds_pass=s['backbone_bonds_pass'],angles_pass=s['bridge_angles_pass'],
                max_angle_deviation_deg=s['max_bridge_angle_deviation_deg'],min_bond_nm=s['min_backbone_bond_nm'],max_bond_nm=s['max_backbone_bond_nm'],
                clashes=len(w['clashes']),piercings=len(w['piercings']),fixed_only_clashes=len(fixed_clashes),fixed_only_piercings=len(fixed_piercings),
                envelope_excess_nm=trial.get('max_envelope_excess_nm'),volume_nm3=trial['volume_nm3']))
        rank=lambda t:(int(not t['bonds_pass'])+int(not t['angles_pass']),t['clashes']+t['piercings'],t['piercings'],t['clashes'])
        best=min(trials,key=rank);repairs=[t for t in trials if t['tag'].startswith('repair-')]
        recipe=json.loads((folder/'recipe.json').read_text())['construction']
        row.update(best=best,best_unconstrained_repair=min(repairs,key=rank),
            any_trial_piercing_free=any(t['piercings']==0 for t in trials),
            any_trial_contact_free=any(t['clashes']==0 for t in trials),
            any_trial_sterically_clear=any(t['clashes']==t['piercings']==0 for t in trials),
            any_trial_chemically_valid=any(t['bonds_pass'] and t['angles_pass'] for t in trials),
            all_trials_have_fixed_only_defect=all(t['fixed_only_clashes'] or t['fixed_only_piercings'] for t in trials),
            inserted_bases=recipe['insert_counts'],retained_offsets_bp=recipe['retained_offsets_bp'],
            replay=json.loads((folder/'replay.json').read_text()),trials=trials)
        rows.append(row)
    return dict(snapshot_utc=datetime.now(timezone.utc).isoformat(),counts=counts,angle_status_counts=angles,
                best_trial_ranking='Fewest chemical gate failures, then fewest total clash+piercing reports, then fewer piercings.',rows=rows)


def main():
    report=assess();path=ROOT/'unresolved-assessment.json';path.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report['counts']))
    for r in report['rows']:
        print(json.dumps({k:v for k,v in r.items() if k not in ('trials','replay')}))
    print('grouped',dict(Counter((r['condition']['family'],r['condition']['angle']) for r in report['rows'])))


if __name__=='__main__':main()
