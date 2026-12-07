"""Classify whether remaining defects touch uncovered per-helix joins."""
import argparse
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-per-helix-all-angles'))
    args=p.parse_args();rows=[]
    for path in sorted(args.root.glob('a*/report.json'),key=lambda p:int(p.parent.name[1:])):
        report=json.loads(path.read_text())
        for case in report['cases']:
            if case['variant']!='extension':continue
            audit=json.loads((path.parent/(case['case']+'-extension-audit.json')).read_text())
            misses={tuple(v) for v in case['misses']}
            indices={i for i,t in enumerate(audit['templates']) if tuple(t['helix_labels']) in misses}
            row=dict(angle=report['angle'],case=case['case'],matched=case['matched'],total=case['total'],passed=case['passed'],
                     covered_isolated_failures=sum(not t['passed'] for i,t in enumerate(audit['templates']) if i not in indices))
            for kind in ('clashes','piercings'):
                hits=audit['whole'][kind]
                row[kind]=dict(total=len(hits),touch_uncovered=sum(bool(indices.intersection(h['template_indices'])) for h in hits))
            rows.append(row)
    (args.root/'fallback-classification.json').write_text(json.dumps(rows,indent=2)+'\n')
    print(json.dumps([r for r in rows if r['case']=='square-3x8'],indent=2))

if __name__=='__main__':main()
