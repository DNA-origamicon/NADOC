"""Full per-case CSV/HTML report; pending cases are never treated as passes."""
import csv
from collections import Counter
import html
import json
from pathlib import Path
import sys
import numpy as np


def report(root):
    manifest=json.loads((root/'manifest.json').read_text());rows=[]
    for name,spec in manifest['cases'].items():
        path=root/'cases'/name/'result.json'
        r=json.loads(path.read_text()) if path.exists() else dict(status='pending')
        lookup=r.get('lookup') or {}
        rows.append(dict(name=name,**spec,status=r['status'],apply_ms=r.get('apply_ms'),total_resolve_ms=r.get('total_resolve_ms'),
                         matched=r.get('matched'),total_pairs=r.get('total_pairs'),local_refit=r.get('local_refit'),native_fallback=r.get('fallback'),
                         clashes=r.get('clashes'),piercings=r.get('piercings'),retained_domain_min_bp=r.get('retained_domain_min_bp'),
                         detail=r.get('runtime_detail') or r.get('error',''),lookup_ms=lookup.get('timings',{}).get('total_ms')))
    def stats(values):
        values=[v for v in values if v is not None]
        return dict(n=len(values),median=float(np.median(values)),p95=float(np.percentile(values,95)),maximum=float(max(values))) if values else None
    groups=[]
    for family in ('hc','square'):
        for size in (6,12,24):
            selected=[r for r in rows if r['family']==family and r['size']==size]
            groups.append(dict(family=family,helices=size,counts=dict(Counter(r['status'] for r in selected)),
                apply_ms=stats([r['apply_ms'] for r in selected]),validated_ms=stats([r['total_resolve_ms'] for r in selected if r['status']=='passed']),
                terminal_ms=stats([r['total_resolve_ms'] for r in selected]),
                any_lookup_miss=sum(r['matched'] is not None and r['total_pairs'] is not None and r['matched']<r['total_pairs'] for r in selected),
                local_refits=sum(r['local_refit'] is True for r in selected),native_fallbacks=sum(r['native_fallback'] is True for r in selected),
                exact_library_only=sum(r['matched'] is not None and r['matched']==r['total_pairs'] and r['local_refit'] is False and r['native_fallback'] is False for r in selected)))
    counts=dict(Counter(r['status'] for r in rows));complete=not counts.get('pending',0)
    result=dict(complete=complete,counts=counts,groups=groups,rows=rows,scope=manifest['limits'],
                azimuth_eligible=complete and counts.get('passed',0)==len(rows),
                times='Milliseconds. Apply: native route return. Validated: Apply start through background accepted result. Failed total_resolve_ms is time to failure, not time to valid geometry.')
    (root/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    with (root/'report.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    lines=['Corner cross-section stress report',f'Complete: {complete}; outcomes: {counts}',manifest['limits'],result['times'],'']
    for g in groups:
        lines.append(f"{g['family']} / {g['helices']} helices: {g['counts']}")
        lines.append(f"  Apply ms: {g['apply_ms']}; validated ms: {g['validated_ms']}")
        lines.append(f"  Lookup misses: {g['any_lookup_miss']}; local refits: {g['local_refits']}; native fallback: {g['native_fallbacks']}; exact library only: {g['exact_library_only']}")
    failures=[r for r in rows if r['status'] in ('failed','error')]
    lines+=['','Failures:']+[f"{r['name']}: {r['detail']}; clashes={r['clashes']}, piercings={r['piercings']}" for r in failures]
    (root/'report.txt').write_text('\n'.join(lines)+'\n')
    columns=['name','status','apply_ms','total_resolve_ms','matched','total_pairs','local_refit','native_fallback','clashes','piercings','detail']
    def cell(v):return html.escape(f'{v:.2f}' if isinstance(v,float) else '' if v is None else str(v))
    table=''.join('<tr>'+''.join('<td>'+cell(r[k])+'</td>' for k in columns)+'</tr>' for r in rows)
    document='''<!doctype html><meta charset="utf-8"><title>Corner stress report</title><style>body{font:14px system-ui;margin:30px;color:#17252d}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccd3d7;padding:6px;text-align:left}th{position:sticky;top:0;background:#e5edf0}pre{white-space:pre-wrap}input{padding:10px;width:420px;margin:15px 0}tr:has(td:nth-child(2):empty){color:#999}</style><h1>Corner cross-section stress report</h1><p>A/B diagnostic — not an authored design or approved production geometry.</p><pre>'''+html.escape('\n'.join(lines[:lines.index('Failures:')-1]))+'''</pre><p><a href="report.csv">Full CSV</a> · <a href="report.json">Machine-readable results</a> · <a href="report.txt">Summary and failures</a></p><input id="filter" placeholder="Filter by lattice, size, angle, phase, or status"><table><thead><tr>'''+''.join('<th>'+k+'</th>' for k in columns)+'''</tr></thead><tbody>'''+table+'''</tbody></table><script>document.querySelector('#filter').oninput=e=>{const q=e.target.value.toLowerCase();document.querySelectorAll('tbody tr').forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(q));};</script>'''
    (root/'report.html').write_text(document)
    return result


if __name__=='__main__':print(json.dumps({k:v for k,v in report(Path(sys.argv[1])).items() if k!='rows'},indent=2))
