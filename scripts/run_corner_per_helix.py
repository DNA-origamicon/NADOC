"""Run the bounded per-helix consolidation pilot and independent verification.

Restarts skip completed stages only after verifying their saved completion hashes.
Use a new --root after changing the implementation or input.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from experiments.corner_per_helix_package import sha


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-per-helix-80'))
    p.add_argument('--target',type=Path,default=Path('.nadoc-workspace/corner_sq_testing.nadoc'))
    args=p.parse_args()
    if os.environ.get('NADOC_VALIDATION_SCOPE')!='1':
        return subprocess.call(['scripts/validation_guard.sh',sys.executable,'-m','scripts.run_corner_per_helix',*sys.argv[1:]])
    manifest_path=args.root/'manifest.json'
    if manifest_path.exists():
        manifest=json.loads(manifest_path.read_text())
        if sha(args.target)!=manifest['source']['sha256']:
            raise ValueError('Target differs from prepared source; use a new root')
        for name,digest in manifest['code'].items():
            if sha(name)!=digest:raise ValueError(f'Changed implementation: {name}; use a new root')
        for name,digest in manifest['inputs'].items():
            if sha(args.root/'inputs'/name)!=digest:raise ValueError(f'Changed input: {name}')
    stages=[('solve','scripts.consolidate_corner_per_helix',[],['report.json','coordinates.npz','source-atoms.json.gz']),
            ('replay','scripts.consolidate_corner_per_helix',['--replay'],['replay.json']),
            ('finalize','scripts.finalize_corner_per_helix',[],['finalization.json'])]
    for name,module,extra,outputs in stages:
        seal=args.root/(name+'-complete.json')
        if seal.exists():
            receipt=json.loads(seal.read_text())
            for path,digest in receipt['files'].items():
                if sha(args.root/path)!=digest:raise ValueError(f'Changed completed stage: {path}')
            for path,digest in receipt['implementation'].items():
                if sha(path)!=digest:raise ValueError(f'Changed implementation: {path}; use a new root')
            print(name+': already complete',flush=True);continue
        cmd=[sys.executable,'-m',module,'--root',str(args.root),*extra]
        if name!='finalize':cmd+=['--target',str(args.target)]
        subprocess.run(cmd,check=True)
        if name=='finalize':
            result=json.loads((args.root/'finalization.json').read_text())
            assert result['verified']
            outputs += ['extension-only/'+n for n in result['package_sha256']]
        sources=['scripts/'+module.rsplit('.',1)[-1]+'.py','experiments/corner_per_helix_package.py']
        receipt=dict(files={n:sha(args.root/n) for n in ['manifest.json',*outputs]},implementation={n:sha(n) for n in sources})
        seal.write_text(json.dumps(receipt,indent=2)+'\n')
    print('Consolidation, independent replay and minimal-extension validation complete.',flush=True)

if __name__=='__main__':main()
