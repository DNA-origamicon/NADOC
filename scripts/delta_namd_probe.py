"""Bounded NAMD smoke run through the authenticated Delta worker.

Uses an existing prepared package without editing molecular inputs or configs.
A new isolated remote directory and a hash manifest record every uploaded input.
This verifies startup/minimization; it is not a production/convergence benchmark.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
from pathlib import Path
import re
import shlex
import tarfile
import uuid

from backend.core.delta_connection import HOST, manager


def batch_script(*, account, partition, remote_dir, modules, binary, config, constraint=''):
    for value in (account, partition):
        if not re.fullmatch(r'[A-Za-z0-9_.-]+', value):
            raise ValueError('Account and partition must be Slurm names')
    if constraint and not re.fullmatch(r'[A-Za-z0-9_&|.-]+', constraint):
        raise ValueError('Invalid filesystem constraint')
    lines = ['#!/bin/bash', f'#SBATCH --account={account}', f'#SBATCH --partition={partition}',
             '#SBATCH --nodes=1', '#SBATCH --ntasks=1', '#SBATCH --cpus-per-task=4',
             '#SBATCH --gpus-per-node=1', '#SBATCH --mem=16G', '#SBATCH --time=00:05:00',
             '#SBATCH --job-name=nadoc-namd-probe', '#SBATCH --output=slurm-%j.out']
    if constraint:
        lines.append(f'#SBATCH --constraint={constraint}')
    lines += ['set -euo pipefail', 'cd ' + shlex.quote(remote_dir),
              'sha256sum -c SHA256SUMS', 'mkdir -p output',
              'module purge']
    if modules:
        lines.append('module load ' + ' '.join(shlex.quote(value) for value in modules))
    lines += ['module list 2>&1', 'hostname -f', 'nvidia-smi',
              'srun ' + shlex.quote(binary) + ' +p4 +devices 0 ' + shlex.quote(config) + ' > namd-probe.log 2>&1',
              'test -s namd-probe.log', "grep -E 'End of program|WallClock:' namd-probe.log"]
    return '\n'.join(lines) + '\n'


def package_inputs(package: Path, config: str):
    """Only upload immutable input classes, excluding trajectories and prior logs."""
    package = package.resolve(strict=True)
    if Path(config).name != config or not (package / config).is_file():
        raise ValueError('Choose one existing config directly inside the prepared package')
    paths = []
    for path in sorted(package.rglob('*')):
        relative = path.relative_to(package)
        if relative.parts[0] in {'output', 'scripts'} or not path.is_file():
            continue
        if path.suffix.lower() not in {'.psf', '.pdb', '.conf', '.prm', '.str', '.rtf', '.extra', '.json', '.txt', '.inp'}:
            continue
        resolved = path.resolve(strict=True)
        if not resolved.is_relative_to(package):
            raise ValueError(f'Input points outside package: {relative}; provide portable dependencies first')
        paths.append((path, relative.as_posix()))
    if sum(path.stat().st_size for path, _ in paths) > 128 * 1024 * 1024:
        raise ValueError('Probe input exceeds the 128 MiB small-test limit')
    return paths


async def submit(args):
    if not manager.is_connected() or manager.host != HOST:
        raise RuntimeError('Connect to Delta in NADOC first')
    source = Path(args.package).resolve(strict=True)
    paths = package_inputs(source, args.config)
    token = uuid.uuid4().hex[:12]
    evidence = Path('.development-artifacts/delta-namd') / token
    evidence.mkdir(parents=True)
    remote = str(Path(args.remote_root) / f'nadoc-probe-{token}')
    if not remote.startswith('/') or '\n' in remote:
        raise ValueError('Choose a confirmed absolute Delta work directory')
    hashes = {name: hashlib.sha256(path.read_bytes()).hexdigest() for path, name in paths}
    manifest = {'host': HOST, 'user': manager.user, 'source_package': str(source),
                'inputs_sha256': hashes, 'config': args.config, 'account': args.account,
                'partition': args.partition, 'modules': args.module, 'binary': args.binary,
                'remote_directory': remote, 'resources': {'gpus': 1, 'cpus': 4, 'mem_gb': 16, 'minutes': 5}}
    (evidence / 'recipe.json').write_text(json.dumps(manifest, indent=2) + '\n')
    checksums = evidence / 'SHA256SUMS'
    checksums.write_text(''.join(f'{digest}  {name}\n' for name, digest in hashes.items()))
    batch = evidence / 'probe.sbatch'
    batch.write_text(batch_script(account=args.account, partition=args.partition, remote_dir=remote,
                                  modules=args.module, binary=args.binary, config=args.config, constraint=args.constraint))
    archive = evidence / 'inputs.tar.gz'
    with tarfile.open(archive, 'w:gz') as tar:
        for path, name in paths:
            tar.add(path, arcname=name, recursive=False)
        tar.add(checksums, arcname='SHA256SUMS')
        tar.add(batch, arcname='probe.sbatch')
    # Refuse existing destinations. Never overwrite an earlier test or user job.
    result = await manager.run('mkdir ' + shlex.quote(remote))
    if result.rc:
        raise RuntimeError(result.stderr)
    await manager.sftp_put(str(archive.resolve()), remote + '/inputs.tar.gz')
    command = 'cd ' + shlex.quote(remote) + ' && tar -xzf inputs.tar.gz && sha256sum -c SHA256SUMS && sbatch --test-only probe.sbatch'
    result = await manager.run('bash -lc ' + shlex.quote(command), timeout=60)
    (evidence / 'scheduler-check.txt').write_text(result.stdout + result.stderr)
    if result.rc:
        raise RuntimeError('Slurm preflight failed; see ' + str(evidence))
    result = await manager.run('cd ' + shlex.quote(remote) + ' && sbatch --parsable probe.sbatch')
    if result.rc or not re.fullmatch(r'\d+(;[^\s]+)?', result.stdout.strip()):
        (evidence / 'submission-error.txt').write_text(result.stdout + result.stderr)
        raise RuntimeError('Submission response needs inspection; do not retry blindly: ' + str(evidence))
    manifest['slurm_job_id'] = result.stdout.strip().split(';')[0]
    (evidence / 'recipe.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'evidence': str(evidence), **manifest}, indent=2))


def analyze_log(text):
    energies = []
    for line in text.splitlines():
        if line.startswith('ENERGY:'):
            try:
                values = [float(value) for value in line.split()[1:]]
            except ValueError:
                return {'passed': False, 'reason': 'Unparseable ENERGY record'}
            if not values or not all(math.isfinite(value) for value in values):
                return {'passed': False, 'reason': 'Nonfinite ENERGY record'}
            energies.append(values)
    finished = 'End of program' in text
    gpu = bool(re.search(r'(CUDA device|CUDA.*GPU|GPU.*CUDA)', text, re.I))
    fatal = bool(re.search(r'FATAL ERROR|CUDA error|Segmentation fault', text, re.I))
    return {'passed': finished and gpu and bool(energies) and not fatal,
            'completed': finished, 'gpu_evidence': gpu, 'fatal_error': fatal,
            'energy_records': len(energies), 'last_step': energies[-1][0] if energies else None}


async def collect(evidence):
    evidence = Path(evidence).resolve(strict=True)
    manifest = json.loads((evidence / 'recipe.json').read_text())
    if manifest['host'] != HOST or manager.host != HOST or manager.user != manifest['user']:
        raise RuntimeError('Reconnect to the same Delta account that submitted this probe')
    job_id = manifest['slurm_job_id']
    if not re.fullmatch(r'\d+', job_id):
        raise ValueError('Invalid recorded Slurm job ID')
    result = await manager.run(f'sacct -n -P -j {job_id} --format=JobIDRaw,State,ExitCode,Elapsed,AllocTRES')
    (evidence / 'accounting.txt').write_text(result.stdout + result.stderr)
    rows = [line.split('|') for line in result.stdout.splitlines()]
    row = next((row for row in rows if row[0] == job_id), None)
    if result.rc or not row:
        print('Scheduler accounting unavailable; retry collection later.')
        return
    if row[1] in {'PENDING', 'RUNNING', 'CONFIGURING', 'COMPLETING'}:
        print('Probe ' + job_id + ': ' + row[1])
        return
    remote = manifest['remote_directory']
    errors = []
    for name in ('namd-probe.log', f'slurm-{job_id}.out'):
        try:
            await manager.sftp_get(remote + '/' + name, str(evidence / name))
        except Exception as exc:
            errors.append(f'{name}: {exc}')
    log = evidence / 'namd-probe.log'
    verdict = analyze_log(log.read_text(errors='replace') if log.exists() else '')
    verdict.update(slurm_state=row[1], slurm_exit=row[2], download_errors=errors)
    verdict['passed'] = verdict['passed'] and row[1] == 'COMPLETED' and row[2] == '0:0' and not errors
    (evidence / 'verdict.json').write_text(json.dumps(verdict, indent=2) + '\n')
    print(json.dumps(verdict, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collect', help='Collect logs from a previously submitted evidence directory')
    parser.add_argument('--package')
    parser.add_argument('--config', default='namd.conf')
    parser.add_argument('--account')
    parser.add_argument('--partition')
    parser.add_argument('--remote-root')
    parser.add_argument('--module', action='append', default=[])
    parser.add_argument('--binary', default='namd3')
    parser.add_argument('--constraint', default='')
    args = parser.parse_args()
    if args.collect:
        asyncio.run(collect(args.collect))
    else:
        if not all([args.package, args.account, args.partition, args.remote_root]):
            parser.error('Submission requires --package, --account, --partition and --remote-root')
        asyncio.run(submit(args))


if __name__ == '__main__':
    main()
