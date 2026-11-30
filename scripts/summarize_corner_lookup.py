"""Summarize measured lookup coverage and scaling; no structural outputs."""
from collections import defaultdict
import csv
import json
from pathlib import Path
from statistics import median


def main():
    root=Path('.development-artifacts/corner-lookup')
    data={name:json.loads((root/(name+'.json')).read_text())
          for name in ('qualified','large','phase-sweep','directions')}
    table_inputs=data['qualified']['library_inputs']
    assert all(payload['library_inputs']==table_inputs for payload in data.values())
    grouped=defaultdict(list)
    for name in ('qualified','large'):
        for case in data[name]['cases']:
            grouped[case['rows'],case['cols']].append(case)
    rows=[]
    for (r,c),cases in sorted(grouped.items(),key=lambda item:(item[0][0]*item[0][1],item[0])):
        hits=[x for x in cases if 'lookup_screen' in x]
        row={'cross_section':f'{r}x{c}','starting_helices':r*c,'cases':len(cases),
             'matches':len(hits),'valid':sum(x['lookup_screen']['passed'] for x in hits),
             'native_build_median_s':median(x['native_build_seconds'] for x in cases if 'native_build_seconds' in x)}
        for field in ('lookup_build_seconds','screen_seconds'):
            row[field+'_median']=median(x[field] for x in hits) if hits else None
        totals=[x['lookup_build_seconds']+x['screen_seconds'] for x in hits]
        row['lookup_plus_screen_median_s']=median(totals) if totals else None
        row['lookup_plus_screen_max_s']=max(totals) if totals else None
        fast=[x for x in hits if x.get('fast_identical_atoms_bonds')]
        row['fast_equivalent_build_median_s']=median(x['fast_lookup_build_seconds'] for x in fast) if fast else None
        rows.append(row)
    verdicts={}
    failures=[]
    for name,payload in data.items():
        cases=payload['cases']
        verdicts[name]={'cases':len(cases),
                       'valid_hits':sum(x.get('lookup_screen',{}).get('passed',False) for x in cases),
                       'misses':sum('LOOKUP_MISS' in x.get('error','') for x in cases),
                       'invalid_hits':sum('lookup_screen' in x and not x['lookup_screen']['passed'] for x in cases),
                       'native_display_failures':sum(bool(x.get('native_display_error')) for x in cases),
                       'native_flagged':sum('native_screen' in x and not x['native_screen']['passed'] for x in cases)}
        for case in cases:
            if case.get('error') or ('lookup_screen' in case and not case['lookup_screen']['passed']):
                failures.append({'campaign':name,**{k:v for k,v in case.items() if k not in ('source_proof','matches','command')}})
    result={'table_inputs':table_inputs,'coverage':verdicts,'scaling':rows,'failures':failures,
            'scope':'Square 45–90 degrees, exact endpoints/chemistry. Timings exclude Corner authoring, Python startup and UI; native and lookup atom builds have cold geometry caches. Screening is separate.'}
    (root/'summary.json').write_text(json.dumps(result,indent=2))
    with (root/'scaling.csv').open('w') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(11,4.5),layout='constrained')
    for row in rows:
        if row['matches']==0:
            continue
        n=row['starting_helices']
        axes[0].scatter(n,row['native_build_median_s'],color='#d55e00',marker='x')
        axes[0].scatter(n,row['lookup_build_seconds_median'],color='#0077b6')
        axes[1].scatter(n,row['lookup_plus_screen_median_s'],color='#0077b6')
        axes[1].annotate(row['cross_section'],(n,row['lookup_plus_screen_median_s']),xytext=(4,3),textcoords='offset points',fontsize=8)
    axes[0].plot([],[],color='#d55e00',marker='x',ls='',label='Native solve + atom build')
    axes[0].plot([],[],color='#0077b6',marker='o',ls='',label='Lookup + atom build')
    axes[0].legend()
    axes[1].axhline(5,color='#d55e00',ls='--',label='5 s target');axes[1].legend()
    for ax in axes:
        ax.set(xlabel='Starting duplex count',ylabel='Median seconds',ylim=(0,None));ax.grid(alpha=.2)
    axes[0].set_title('Cold geometry caches; warm Python / JIT')
    axes[1].set_title('Lookup placement + complete geometry screen')
    fig.savefig(root/'scaling.png',dpi=170)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
