"""Bounded angle workers with independent donor replay and one checkpoint owner."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import subprocess
import signal
import sys
import threading
from unittest.mock import patch

import numpy as np

from experiments.corner_per_helix_package import sha
from scripts.consolidate_corner_per_helix import write
from scripts.run_corner_campaign_parallel import child_environment, run_child


def check_manifest(root):
    m=json.loads((root/'manifest.json').read_text())
    for name,digest in m['code'].items():assert sha(name)==digest,name
    from backend.library.corner_preview_library import library_root
    base=library_root();assert sha(base/'manifest.json')==m['base_manifest_sha256']
    return m,base


def worker(root,angle):
    from scripts.validate_corner_per_helix_angles import run_case
    from scripts.study_corner_phase_library import load_input
    from scripts.benchmark_corner_warm_start import coordinates
    from backend.api.corner_library_preview import run as pipeline
    m,base=check_manifest(root)
    assert angle in m['angles']
    case=root/f'a{angle}';case.mkdir(exist_ok=True)
    seal=case/'complete.json'
    if seal.exists():
        for name,digest in json.loads(seal.read_text())['files'].items():assert sha(case/name)==digest,name
    else:run_case(case,angle,base)
    report=json.loads((case/'report.json').read_text())
    if report['status']=='validated-with-fallbacks' and not (case/'donor-replay.json').exists():
        design=load_input(case/'inputs/square-3x6.json.gz');captured={}
        def accept(model,verdict,provenance):captured.update(model=model,verdict=verdict)
        with patch.dict(os.environ,{'NADOC_CORNER_PREVIEW_LIBRARY':str(base.resolve())}), \
             patch('backend.library.corner_runtime_store.validated_model',return_value=None):
            result=pipeline(design,angle,lambda _:None,on_validated=accept,preview=False)
        assert result['status']=='verified'
        with np.load(case/'coordinates.npz',allow_pickle=False) as z:
            xyz=coordinates(captured['model']);np.testing.assert_allclose(xyz,z['solved'],rtol=0,atol=1e-8)
            delta=float(np.max(np.abs(xyz-z['solved'])))
        write(case/'donor-replay.json',dict(verified=True,max_coordinate_delta_nm=delta,
            result=result,source_coordinates_sha256=sha(case/'coordinates.npz')))
    files={str(p.relative_to(case)):sha(p) for p in case.rglob('*') if p.is_file() and p.name not in ('complete.json','worker.log')}
    write(seal,dict(files=files,donor_replayed=(case/'donor-replay.json').exists()))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-per-helix-all-angles'))
    p.add_argument('--worker-angle',type=int)
    p.add_argument('--workers',type=int,default=4,choices=(1,2,3,4))
    args=p.parse_args()
    if os.environ.get('NADOC_VALIDATION_SCOPE')!='1':
        return subprocess.call(['scripts/validation_guard.sh',sys.executable,'-m','scripts.run_corner_per_helix_angle_workers',*sys.argv[1:]])
    if args.worker_angle is not None:return worker(args.root,args.worker_angle)
    if not (args.root/'manifest.json').exists():
        subprocess.run([sys.executable,'-m','scripts.validate_corner_per_helix_angles',
            '--root',str(args.root),'--prepare-only'],check=True)
    m,base=check_manifest(args.root);stop=threading.Event()
    def interrupt(signum,frame):
        stop.set()
        raise KeyboardInterrupt
    signal.signal(signal.SIGINT,interrupt)
    signal.signal(signal.SIGTERM,interrupt)
    (args.root/'parallel-worker.py').write_bytes(Path(__file__).read_bytes())
    (args.root/'parallel-report.py').write_bytes(Path('scripts/report_corner_per_helix_angles.py').read_bytes())
    write(args.root/'parallel-execution.json',dict(workers=args.workers,worker_sha256=sha(__file__),
        numerical_threads={'30':'inherited original settings','others':1},
        scope='Distinct angles, unchanged fitting/audit code; independently repeat donor solve and every placement; existing 8GiB validation scope.'))
    def task(angle):
        case=args.root/f'a{angle}';case.mkdir(exist_ok=True)
        env=child_environment(0 if angle==30 else 1,case/'worker-cache')
        code,elapsed=run_child([sys.executable,'-m','scripts.run_corner_per_helix_angle_workers',
            '--root',str(args.root),'--worker-angle',str(angle)],Path.cwd(),env,case/'worker.log',1800,stop)
        return dict(angle=angle,exit_code=code,seconds=elapsed)
    results=[]
    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            jobs={pool.submit(task,a):a for a in m['angles']}
            for future in as_completed(jobs):
                result=future.result();results.append(result)
                write(args.root/'worker-results.json',results)
                print(json.dumps(result),flush=True)
                from scripts.report_corner_per_helix_angles import summarize
                write(args.root/'review.json',summarize(args.root))
    except BaseException:
        stop.set();raise
    if any(r['exit_code'] for r in results):raise SystemExit('Some angle workers failed; inspect worker-results.json')
    for module in ('report_corner_per_helix_angles','classify_corner_angle_fallbacks','render_corner_per_helix_angles'):
        subprocess.run([sys.executable,'-m','scripts.'+module,'--root',str(args.root)],check=True)
    if not (args.root/'review-package.json').exists():
        subprocess.run([sys.executable,'-m','scripts.package_corner_angle_review','--root',str(args.root)],check=True)
    else:
        receipt=json.loads((args.root/'review-package.json').read_text())
        for name,digest in receipt['files'].items():
            assert sha(args.root/'review-replacement-files'/name)==digest,name

if __name__=='__main__':main()
