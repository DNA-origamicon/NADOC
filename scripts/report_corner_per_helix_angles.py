"""Summarize every completed angle, retaining failures and missing coverage."""
import argparse
import json
from pathlib import Path


def summarize(root):
    manifest=json.loads((root/'manifest.json').read_text())
    rows=[]
    for angle in manifest['angles']:
        folder=root/f'a{angle}'
        if not (folder/'complete.json').exists():
            rows.append(dict(angle=angle,status='incomplete',contexts=[]));continue
        report=json.loads((folder/'report.json').read_text())
        contexts=[]
        for name in sorted({r['case'] for r in report['cases']}):
            before=next(r for r in report['cases'] if r['case']==name and r['variant']=='base')
            after=next((r for r in report['cases'] if r['case']==name and r['variant']=='extension'),None)
            contexts.append(dict(case=name,before=before['matched'],total=before['total'],
                after=None if after is None else after['matched'],passed=False if after is None else after['passed'],
                clashes=None if after is None else after['clashes'],piercings=None if after is None else after['piercings'],
                baseline_passed=before['passed'],regression=bool(before['passed'] and after is not None and not after['passed']),
                replay_max_nm=None if after is None else after['replay_max_nm'],
                build_and_audit_ms=None if after is None else after['build_ms']+after['audit_ms']))
        rows.append(dict(angle=angle,status=report['status'],added=report.get('added_conformers',0),
            solve_ms=report.get('solve_ms'),donor_replayed=(folder/'donor-replay.json').exists(),contexts=contexts,preparation_failures=report['preparation_failures']))
    complete=[r for r in rows if r['status']!='incomplete']
    return dict(label=manifest['label'],scope=manifest['scope'],completed=len(complete),planned=len(rows),
        solved=sum(r['status']=='validated-with-fallbacks' for r in complete),
        replayed_solutions=sum(r.get('donor_replayed',False) for r in complete),
        added_conformers=sum(r.get('added',0) for r in complete),
        passing_contexts=sum(c['passed'] for r in rows for c in r['contexts']),
        regressions=[dict(angle=r['angle'],**c) for r in rows for c in r['contexts'] if c['regression']],rows=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-per-helix-all-angles'))
    args=p.parse_args();report=summarize(args.root)
    (args.root/'review.json').write_text(json.dumps(report,indent=2)+'\n')
    lines=['# Per-helix angle validation', '',report['scope'],'',f"Completed: {report['completed']}/{report['planned']}; solved donors: {report['solved']}; added conformations: {report.get('added_conformers',0)}.",'',
           '| Angle | Context | Coverage before → after | Expanded audit | Clashes / piercings |','| --- | --- | --- | --- | --- |']
    for r in report['rows']:
        if not r['contexts']:
            lines.append(f"| {r['angle']}° | — | — | {r['status']} | — |")
        for c in r['contexts']:
            after='—' if c['after'] is None else str(c['after'])
            verdict='PASS' if c['passed'] else 'NO VALIDATED DONOR' if c['after'] is None else 'FALLBACK'
            lines.append(f"| {r['angle']}° | {c['case']} | {c['before']}/{c['total']} → {after}/{c['total']} | {verdict} | {c['clashes']} / {c['piercings']} |")
    (args.root/'REVIEW.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('rows','scope','label')},indent=2))

if __name__=='__main__':main()
