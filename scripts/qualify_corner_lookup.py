"""Serial qualification campaign; invoke through just validate-safe."""
from pathlib import Path
import subprocess
import sys


if __name__=='__main__':
    root=Path('.development-artifacts/corner-lookup')
    if not (root/'donors/85-depth-repair.json.gz').is_file():
        raise RuntimeError('Prepare and independently replay the repaired donor first')
    commands=[
        ['scripts.compile_corner_lookup'],
        ['scripts.benchmark_corner_lookup','--output','qualified.json'],
        ['scripts.benchmark_corner_lookup','--phase-sweep','--output','phase-sweep.json'],
        ['scripts.benchmark_corner_lookup','--large','--output','large.json'],
        ['scripts.benchmark_corner_lookup','--direction-sweep','--output','directions.json'],
        ['scripts.prepare_corner_lookup_reviews'],
        ['scripts.benchmark_corner_lookup_cold',str(root/'lookup-2hb.json.gz')],
        ['scripts.benchmark_corner_lookup_cold',str(root/'lookup-85.json.gz')],
    ]
    for command in commands:
        print('QUALIFICATION',*command,flush=True)
        subprocess.run([sys.executable,'-m',*command],check=True)
