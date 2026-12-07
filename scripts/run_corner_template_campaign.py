"""Resumable, unattended Corner template enumeration, repair, and exact replay.

Run from the repository root. Serial validation/resource guard is automatic.
"""
import argparse
import csv
import fcntl
from importlib.metadata import distributions
import io
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
from time import perf_counter

from experiments.corner_campaign_io import LABEL, cases, completed, read, seal, sha, verify_files, write

ROOT = Path('.development-artifacts/corner-template-campaign-5deg')


def initialize(args):
    if 'a/b testing authorized' not in args.authorization.lower():
        raise ValueError('AB_TEST_AUTHORIZATION_REQUIRED: record the actual scoped user grant')
    specs = cases(args.angles,args.families,args.directions,args.phase_offsets)
    if not all(30 <= a <= 150 and a % 5 == 0 for a in args.angles):
        raise ValueError('Angles must be 5-degree increments within 30..150')
    if any(d != 0 for d in args.directions):
        raise ValueError('This campaign qualifies bend direction 0 only; strand directions are both included.')
    root = args.root
    if root.resolve().is_relative_to(Path('workspace').resolve()):
        raise ValueError('Diagnostic output must remain outside the user design workspace')
    estimate = len(specs) * args.estimated_case_mb * 1024**2 + 2*1024**3
    root.parent.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(root.parent).free < estimate:
        raise ValueError(f'INSUFFICIENT_STORAGE: estimated {estimate/1024**3:.1f} GiB required')
    root.mkdir(exist_ok=False)
    manifest = dict(schema='nadoc.corner-campaign.v1',label=LABEL,authorization=args.authorization,
        scope='HC6HB/platform14HB and square2x2/4x4; all requested cut phases, angles, direction0; paired FORWARD/REVERSE seams; isolated diagnostic transfer/repair only.',
        cases=specs,seed=args.seed,budget=dict(stored_trials=args.stored_trials,starts=args.starts,rounds=args.rounds,maxiter=args.maxiter),
        timeout_seconds=args.timeout_seconds,min_free_gib=args.min_free_gib,estimated_case_mb=args.estimated_case_mb,
        recipe=['Save and independently replay native base histories; archive implementation, runtime tables, dependencies before evaluation.',
          'For each angle/phase, create recorded Corner inputs, reopen/replay, build both native cross-sections.',
          'Check every reciprocal-strand template and whole model for severe contacts, ring piercing, backbone length and bridge-angle gates.',
          'Repair native failures: bounded compatible replacements then deterministic joint local fits with whole surroundings fixed; widen selected interaction region and retain improving rounds.',
          'Mix qualified small/large placements; apply the same automatic repair workflow to a failed mixture.',
          'Persist all trial parameters, sparse coordinates, exact defects, fixed-atom checks and per-junction comparisons. Never accept optimizer success as a geometry pass.',
          'Fresh subprocess rebuilds all native and trial coordinates, verdicts and extracted numeric tables exactly; only then seal completion.',
          'Summarize coverage, failures and timings; resume verified checkpoints; do not promote diagnostic tables.'],
        runtime=dict(python=sys.version,platform=platform.platform(),machine=platform.machine(),processor=platform.processor(),
                     packages=sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())),
        implementation={},inputs={},status='initializing')
    write(root/'manifest.json',manifest)
    paths = set(Path('backend').rglob('*.py')) | set(Path('experiments').glob('*.py'))
    paths |= {p for directory in ('backend/core/data','backend/data','backend/library/corner_tables') for p in Path(directory).rglob('*') if p.is_file()}
    # Import-time sequences and display-provider identity are needed even for
    # headless native builds; source-only archives cannot run in isolation.
    paths |= set(Path('backend/core').glob('*.txt'))
    paths |= {Path('uv.lock'), Path('pyproject.toml'), Path('scripts/validation_guard.sh')}
    paths |= set(Path('backend').rglob('*.so'))
    paths |= {Path('scripts')/n for n in ['run_corner_template_campaign.py','corner_template_case.py',
        'study_corner_repair_pilot.py','study_corner_phase_library.py','study_corner_angle_library.py',
        'benchmark_corner_warm_start.py','run_corner_angle_campaign_fast.py','render_corner_warm_start.py']}
    manifest['implementation'] = {str(p):sha(p) for p in sorted(paths)}
    write(root/'manifest.json',manifest)
    with tarfile.open(root/'implementation.tar.gz','w:gz') as archive:
        for p in sorted(paths): archive.add(p,arcname=str(p))
    from scripts.study_corner_phase_library import bases, save_input
    base = bases(); (root/'bases').mkdir()
    for family in args.families:
        for size in ('small','large'):
            name=f'{family}-{size}.json.gz'
            save_input(root/'bases'/name,base[family if size=='small' else family+'-large'])
            manifest['inputs']['bases/'+name] = sha(root/'bases'/name)
    manifest['status'] = 'ready'; write(root/'manifest.json',manifest)
    print(f'Prepared {len(specs)} cases; estimated retained storage {estimate/1024**3:.1f} GiB. No campaign solves launched.',flush=True)
    summarize(root)


def summarize(root, changed=None):
    manifest = read(root/'manifest.json'); rows=[]
    cached = {r['name']:r for r in read(root/'summary.json')['rows']} if changed is not None and (root/'summary.json').exists() else {}
    for spec in manifest['cases']:
        if spec['name'] in cached and spec['name'] not in changed:
            rows.append(cached[spec['name']]); continue
        folder=root/'cases'/spec['name']; state=read(folder/'state.json') if (folder/'state.json').exists() else {'status':'pending'}
        row=dict(spec,status=state['status'])
        if (folder/'complete.json').exists():
            completed(folder)
            report=read(folder/'report.json'); row['status']='verified'
            row['qualified_placements']=report['qualified_placements']
            for size in ('small','large'):
                result=report['results'][size]
                row[f'{size}_input_status']=result.get('status','built')
                if result.get('status')=='input-rejected':
                    row[f'{size}_input_reason']=result['reason']
                    row[f'{size}_native_pass']=False; row[f'{size}_final_pass']=False
                    row[f'{size}_trials']=0
                    continue
                for stage,audit in [('native',result['native']),('final',result['repair']['final'])]:
                    row[f'{size}_{stage}_pass']=audit['passed']
                    row[f'{size}_{stage}_clashes']=len(audit['whole']['clashes'])
                    row[f'{size}_{stage}_piercings']=len(audit['whole']['piercings'])
                row[f'{size}_trials']=result['repair']['trials']
            mixed=report['results']['mixed']; row['mixed_status']=mixed['status']
            if 'repair' in mixed:
                for stage,audit in [('initial',mixed['repair']['initial']),('final',mixed['repair']['final'])]:
                    row[f'mixed_{stage}_pass']=audit['passed']
                    row[f'mixed_{stage}_clashes']=len(audit['whole']['clashes'])
                    row[f'mixed_{stage}_piercings']=len(audit['whole']['piercings'])
                row['mixed_trials']=mixed['repair']['trials']
            row['timings_seconds']=read(folder/'timings.json')
            row['coverage_pass']=row['small_final_pass'] and row['large_final_pass'] and row['mixed_status']=='pass'
            row['joint_nonconverged_groups']=sum(not parameter['converged'] for name in read(folder/'evaluated.json')['files']
                if name.startswith('trials/') and name.endswith('.json')
                for parameter in read(folder/name)['parameters'] if 'converged' in parameter)
        else:
            row['error']=state.get('error')
        rows.append(row)
    counts={s:sum(r['status']==s for r in rows) for s in sorted({r['status'] for r in rows})}
    summary=dict(label=LABEL,case_count=len(rows),states=counts,coverage_pass=sum(r.get('coverage_pass',False) for r in rows),
        unresolved_verified=sum(r['status']=='verified' and not r.get('coverage_pass',False) for r in rows),rows=rows,
        limitation='Verified means exact replay, not necessarily passing geometry. Diagnostic tables require whole-target screening.')
    write(root/'summary.json',summary)
    fields=sorted({k for row in rows for k in row if k!='timings_seconds'})
    output=io.StringIO(); writer=csv.DictWriter(output,fieldnames=fields); writer.writeheader()
    writer.writerows({k:v for k,v in row.items() if k!='timings_seconds'} for row in rows)
    temporary=root/f'coverage.csv.{os.getpid()}.tmp'; temporary.write_text(output.getvalue()); temporary.replace(root/'coverage.csv')
    # Index only verified, qualified tables; never include unverified worker files.
    write(root/'catalog.json',dict(label=LABEL,schema='nadoc.corner-campaign-catalog.v1',
        restriction='Use explicit table paths and donors=<table>/no-donors. Whole-target validation mandatory; no automatic production integration.',
        tables=[dict(case=row['name'],path=f"cases/{row['name']}",placements=row['qualified_placements']) for row in rows if row['status']=='verified' and row['qualified_placements']]))
    print({k:v for k,v in summary.items() if k not in ('rows','label','limitation')},flush=True)
    return summary


def worker(root, spec, mode, timeout):
    folder=root/'cases'/spec['name']; folder.mkdir(parents=True,exist_ok=True)
    started=perf_counter()
    with (folder/f'{mode}.log').open('a') as log:
        result=subprocess.run([sys.executable,'-m','scripts.corner_template_case',str(root),spec['name'],mode],
                              stdout=log,stderr=subprocess.STDOUT,timeout=timeout,check=False)
    if result.returncode:
        raise RuntimeError(f'{mode} worker exited {result.returncode}; see {mode}.log')
    return perf_counter()-started


def run(args):
    root=args.root; manifest=read(root/'manifest.json')
    if manifest['status']!='ready': raise ValueError('Campaign initialization incomplete; use a fresh root')
    verify_files(Path('.'),manifest['implementation']); verify_files(root,manifest['inputs'])
    if sys.version!=manifest['runtime']['python']:
        raise ValueError('Python runtime changed; use a new campaign root')
    current=sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())
    if current!=manifest['runtime']['packages']:
        raise ValueError('Dependency environment changed; restore recorded environment or use a new campaign root')
    if args.only and not set(args.only) <= {s['name'] for s in manifest['cases']}:
        raise ValueError('Unknown --only case; see manifest.json')
    processed=0
    for spec in manifest['cases']:
        folder=root/'cases'/spec['name']
        if args.only and spec['name'] not in args.only: continue
        if args.limit is not None and processed>=args.limit: break
        done=completed(folder)
        if done and args.command!='replay': continue
        if args.command=='replay' and not done: continue
        state=read(folder/'state.json') if (folder/'state.json').exists() else {}
        if state.get('status') in ('error','timeout') and not args.retry_failed: continue
        if shutil.disk_usage(root).free < manifest['min_free_gib']*1024**3:
            raise RuntimeError('LOW_DISK: retained evidence preserved; resume after making space')
        folder.mkdir(parents=True,exist_ok=True)
        if state.get('status') in ('error','timeout') and args.retry_failed:
            archive=root/'failed'/spec['name']/str(state.get('attempt',1)); archive.parent.mkdir(parents=True,exist_ok=True)
            folder.rename(archive); folder.mkdir()
            for name in ('small-input.json.gz','large-input.json.gz','input-rejections.json','inputs.json'):
                if (archive/name).exists(): shutil.copy2(archive/name,folder/name)
        attempt=state.get('attempt',0)+1
        write(folder/'state.json',dict(status='running',attempt=attempt,phase='prepare'))
        processed+=1
        try:
            wall={}
            if args.command!='replay':
                wall['prepare']=worker(root,spec,'prepare',manifest['timeout_seconds'])
                # A completed evaluation from a previous interrupted run can go
                # straight to independent replay, after checking every output hash.
                if (folder/'evaluated.json').exists():
                    verify_files(folder,read(folder/'evaluated.json')['files'])
                else:
                    write(folder/'state.json',dict(status='running',attempt=attempt,phase='evaluate'))
                    wall['evaluate']=worker(root,spec,'evaluate',manifest['timeout_seconds'])
            write(folder/'state.json',dict(status='running',attempt=attempt,phase='replay'))
            wall['replay']=worker(root,spec,'replay',manifest['timeout_seconds'])
            files=[folder/'inputs.json',folder/'evaluated.json',folder/'replay.json']
            files += [folder/p for p in read(folder/'inputs.json')['files']]
            files += [folder/p for p in read(folder/'evaluated.json')['files']]
            seal(folder,'complete.json',files,replay_exact=True)
            write(folder/'state.json',dict(status='verified',attempt=attempt,worker_wall_seconds=wall))
        except (subprocess.TimeoutExpired,RuntimeError,ValueError,AssertionError) as error:
            write(folder/'state.json',dict(status='timeout' if isinstance(error,subprocess.TimeoutExpired) else 'error',attempt=attempt,error=str(error)))
            if args.command=='replay':
                # Preserve the old evidence but revoke its admission on replay failure.
                (folder/'complete.json').rename(folder/f'complete-replay-failed-{attempt}.json')
        except KeyboardInterrupt:
            write(folder/'state.json',dict(status='interrupted',attempt=attempt)); raise
        summarize(root, changed={spec['name']})
    summary=summarize(root)
    return 1 if any(r['status'] in ('error','timeout') for r in summary['rows']) else 0


def main():
    if not __debug__: raise RuntimeError('Python -O is unsupported: verification assertions are required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['init','run','status','replay'])
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--authorization',default='')
    parser.add_argument('--angles',nargs='+',type=int,default=list(range(30,151,5)))
    parser.add_argument('--families',nargs='+',choices=['hc','square'],default=['hc','square'])
    parser.add_argument('--directions',nargs='+',type=int,default=[0])
    parser.add_argument('--phase-offsets',nargs='+',type=int)
    parser.add_argument('--seed',type=int,default=20261130)
    parser.add_argument('--stored-trials',type=int,default=32)
    parser.add_argument('--starts',type=int,default=4); parser.add_argument('--rounds',type=int,default=3)
    parser.add_argument('--maxiter',type=int,default=800); parser.add_argument('--timeout-seconds',type=int,default=1800)
    parser.add_argument('--min-free-gib',type=float,default=5); parser.add_argument('--estimated-case-mb',type=float,default=100)
    parser.add_argument('--limit',type=int); parser.add_argument('--only',nargs='+'); parser.add_argument('--retry-failed',action='store_true')
    args=parser.parse_args()
    for key in ('starts','rounds','maxiter','timeout_seconds','min_free_gib','estimated_case_mb'):
        if getattr(args,key)<=0: parser.error(f'--{key.replace("_","-")} must be positive')
    if args.stored_trials<0 or (args.limit is not None and args.limit<1): parser.error('Invalid trial or case limit')
    if args.command!='status' and os.environ.get('NADOC_VALIDATION_SCOPE')!='1':
        os.execv('scripts/validation_guard.sh',['scripts/validation_guard.sh',sys.executable,'-m','scripts.run_corner_template_campaign',*sys.argv[1:]])
    if args.command=='init': initialize(args); return
    if args.command=='status': summarize(args.root); return
    with (args.root/'campaign.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        raise SystemExit(run(args))


if __name__=='__main__': main()
