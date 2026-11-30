"""Serial qualification of the reviewed odd-depth Corner lookup extension.

Run under just validate-safe. Writes numeric evidence only; each constituent
benchmark owns and removes its isolated native-authoring scratch workspace.
"""
from pathlib import Path
import argparse
import subprocess
import sys


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preferred',action='store_true',help='Run only the consistent 2x3 donor preference qualification')
    args=parser.parse_args()
    root=Path('.development-artifacts/corner-lookup')
    table=root/'table-subunits'
    commands=[
        ('compile-subunits', ['scripts.compile_corner_lookup','--base',str(root/'table'),
            '--donors',str(root/'donors-subunits'),'--output',str(table)]),
        ('catalog-subunits',['scripts.catalog_corner_lookup','--table',str(table),
            '--output',str(root/'sources-subunits.json'),'--id','square-45-90-bp100-subunits']),
        ('qualified-2x3',['scripts.benchmark_corner_lookup','--shapes','2x3',
            '--table',str(table),'--output','qualified-2x3.json']),
        ('odd-depth-transfer',['scripts.benchmark_corner_lookup','--odd-holdouts',
            '--angles','50','60','80','--table',str(table),'--output','odd-depth-transfer.json']),
        ('repaired-alternatives',['scripts.benchmark_corner_lookup','--shapes','2x6','3x6',
            '--angles','50','60','--prefer-source=-3x6.json.gz',
            '--table',str(table),'--output','repaired-alternatives.json']),
        ('repaired-80-transfer',['scripts.benchmark_corner_lookup','--shapes','2x3','3x3',
            '--angles','80','--prefer-source=-2x3.json.gz',
            '--table',str(table),'--output','repaired-80-transfer.json']),
    ]
    preferred=root/'table-subunits-preferred'
    preferred_commands=[
        ('compile-subunits-preferred',['scripts.compile_corner_lookup','--base',str(table),
            '--donors',str(table/'no-donors'),'--prefer-source=-2x3.json.gz','--output',str(preferred)]),
        ('catalog-subunits-preferred',['scripts.catalog_corner_lookup','--table',str(preferred),
            '--output',str(root/'sources-subunits-preferred.json'),'--id','square-45-90-bp100-subunits-preferred']),
        ('qualified-2x3-preferred',['scripts.benchmark_corner_lookup','--shapes','2x3',
            '--table',str(preferred),'--output','qualified-2x3-preferred.json']),
        ('odd-depth-preferred',['scripts.benchmark_corner_lookup','--shapes','3x3',
            '--angles','50','55','60','80','--table',str(preferred),'--output','odd-depth-preferred.json']),
    ]
    commands=preferred_commands if args.preferred else commands+preferred_commands
    for name,args in commands:
        print(name,'started',flush=True)
        with (root/(name+'.log')).open('w') as stream:
            subprocess.run([sys.executable,'-m',*args],stdout=stream,
                           stderr=subprocess.STDOUT,check=True)
        print(name,'finished',flush=True)


if __name__=='__main__':
    main()
