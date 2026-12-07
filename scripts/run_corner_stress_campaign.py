"""Run the complete primary matrix, report, then conditionally test azimuths."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

from scripts.stress_corner_cross_sections import prepare,write
from scripts.report_corner_cross_section_stress import report


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-cross-section-stress-v3'))
    p.add_argument('--workers',type=int,choices=(1,2,4,8,14,16),default=4);p.add_argument('--adaptive-memory',action='store_true');args=p.parse_args()
    scheduling=['--adaptive-memory'] if args.adaptive_memory else []
    assert os.environ.get('NADOC_VALIDATION_SCOPE')=='1','Run via validation_guard.sh'
    root=args.root
    subprocess.run([sys.executable,'-m','scripts.stress_corner_cross_sections','--root',str(root),'--workers',str(args.workers)]+scheduling,check=True)
    first=report(root)
    if not first['azimuth_eligible']:
        write(root/'campaign-complete.json',dict(primary_counts=first['counts'],azimuth='not run: primary matrix did not entirely pass',report=str(root/'report.html')))
        print('REPORT COMPLETE:',root/'report.html',flush=True);return
    azimuth=root.with_name(root.name+'-azimuth')
    if not (azimuth/'manifest.json').exists():
        manifest=prepare(azimuth);rng=np.random.default_rng(20261204)
        manifest['cases']={name+'-random-azimuth':{**spec,'azimuth':float(rng.uniform(0,360))} for name,spec in manifest['cases'].items()}
        manifest['azimuth_seed']=20261204;manifest['primary_report']=str(root/'report.json');write(azimuth/'manifest.json',manifest)
    subprocess.run([sys.executable,'-m','scripts.stress_corner_cross_sections','--root',str(azimuth),'--workers',str(args.workers)]+scheduling,check=True)
    second=report(azimuth);write(root/'campaign-complete.json',dict(primary_counts=first['counts'],azimuth_counts=second['counts'],reports=[str(root/'report.html'),str(azimuth/'report.html')]))
    print('REPORTS COMPLETE:',root/'report.html',azimuth/'report.html',flush=True)


if __name__=='__main__':main()
