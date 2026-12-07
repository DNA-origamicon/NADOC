"""Preserve checkpoints, record scheduling revision, resume the measured winner."""
from collections import Counter
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from experiments.corner_per_helix_package import sha
from scripts.stress_corner_cross_sections import write

ROOT=Path('.development-artifacts/corner-cross-section-stress-v3')
BENCH=Path('.development-artifacts/corner-stress-worker-comparison-v1')


def main():
    assert os.environ.get('NADOC_VALIDATION_SCOPE')=='1'
    relative=Path('/proc/self/cgroup').read_text().split('0::')[-1].strip()
    assert int((Path('/sys/fs/cgroup')/relative.lstrip('/')/'memory.max').read_text())==16*1024**3
    winner=json.loads((BENCH/'winner.json').read_text());workers=winner['workers']
    selected=next(r for r in winner['results'] if r['workers']==workers)
    assert selected['stable'] and selected['scientific_matches_reference']
    # Aborted benchmark processes cannot run TemporaryDirectory finalizers.
    # Only this serialized benchmark created this prefix in the recorded interval.
    followup=Path('.development-artifacts/corner-stress-worker-comparison-v2')
    begin=(followup/'plan.json').stat().st_mtime
    end=(BENCH/'winner.json').stat().st_mtime
    removed=[]
    for temporary in Path('/tmp').glob('nadoc-corner-stress-*'):
        stat=temporary.stat()
        if temporary.is_dir() and stat.st_uid==os.getuid() and begin<=stat.st_mtime<=end:
            removed.append(str(temporary));shutil.rmtree(temporary)
    write(followup/'aborted-cache-cleanup.json',removed)
    manifest=json.loads((ROOT/'manifest.json').read_text());allowed={'scripts/stress_corner_cross_sections.py','scripts/run_corner_stress_campaign.py'}
    differences={path for path,digest in manifest['code'].items() if sha(path)!=digest}
    assert differences<=allowed,differences
    revision=ROOT/'execution-revision-workers'
    original_rows={p.parent.name:json.loads(p.read_text()) for p in (ROOT/'cases').glob('*/result.json')}
    adopted=[]
    benchmark_source=Path(winner.get('evidence_root',str(BENCH/f'workers-{workers}')))
    for path in (benchmark_source/'cases').glob('*/complete.json'):
        source=path.parent;name=source.name;target=ROOT/'cases'/name
        receipt=json.loads(path.read_text())
        for file,digest in receipt['files'].items():assert sha(source/file)==digest
        result=json.loads((source/'result.json').read_text())
        assert result['spec']==manifest['cases'][name]
        if target.exists():continue
        shutil.copytree(source,target);adopted.append(name)
    for path in allowed:
        manifest['code'][path]=sha(path)
        shutil.copy2(path,revision/(Path(path).name+'.after'))
    shutil.copy2(__file__,revision/Path(__file__).name)
    shutil.copy2('scripts/corner_stress_resource_guard.sh',revision/'corner_stress_resource_guard.sh')
    change=dict(time_utc=datetime.now(timezone.utc).isoformat(),reason='User-authorized8/14/16worker comparison; resume fastest stable measured configuration under run-specific16GiB budget.',
                previous_workers=4,workers=workers,memory_high_gib=16,memory_max_gib=16,
                benchmark=str(BENCH/'winner.json'),benchmark_sha256=sha(BENCH/'winner.json'),
                preserved_cases=len(original_rows),preserved_counts=dict(Counter(r['status'] for r in original_rows.values())),
                adopted_benchmark_cases=adopted,adopted_from=str(benchmark_source),
                numerical_algorithm_changed=False,archive=str(revision))
    manifest.setdefault('execution_revisions',[]).append(change)
    manifest['limits']+=f' Scheduling revision: initial cases used4workers; resumed with{workers}workers under16GiB; see execution_revisions for preserved/adopted cases. Timings span these concurrency settings.'
    write(ROOT/'manifest.json',manifest);write(revision/'resume.json',change)
    report=Path('docs/performance/raw/corner-stress-workers-2026-12-04.json');report.parent.mkdir(parents=True,exist_ok=True);write(report,winner)
    print(json.dumps(change),flush=True)
    subprocess.run([sys.executable,'-m','scripts.run_corner_stress_campaign','--root',str(ROOT),'--workers',str(workers)],check=True)


if __name__=='__main__':main()
