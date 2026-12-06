"""Delta profile and launch validation; reuses the shared NAMD/Slurm executor."""
from dataclasses import replace
import math
import re
import shlex

from backend.core.cluster_config import ClusterProfile, Partition, QoS


def delta_profile():
    parts = []
    for name, model, count, cores, vram in (
        ('gpuA100x4', 'NVIDIA A100', 4, 64, 40),
        ('gpuA100x8', 'NVIDIA A100', 8, 128, 80),
        ('gpuA40x4', 'NVIDIA A40', 4, 64, 48),
        ('gpuH200x8', 'NVIDIA H200', 8, 192, 141),
    ):
        for suffix in (('', '-interactive', '-preempt') if count == 4 else ('', '-interactive')):
            parts.append(Partition(name + suffix, 'gpu', max_cores=cores // count, mem_per_core_gb=4,
                                   gpus=count, gpu_model=model, gpu_vram_gb=vram,
                                   su_per_gpu_hour={'gpuA100x4': 1, 'gpuA100x8': 1.5, 'gpuA40x4': .5, 'gpuH200x8': 3}[name] * (2 if suffix == '-interactive' else .5 if suffix == '-preempt' else 1)))
    return ClusterProfile(name='delta', host='login.delta.ncsa.illinois.edu', scheduler='slurm',
                          project_base='/projects/$PROJECT/nadoc/$USER',
                          scratch_base='/work/nvme/$PROJECT/nadoc/$USER',
                          module_loads=['namd/3.0.2-singlenode'],
                          default_partition='gpuA100x4', default_qos='',
                          partitions=parts, qos_tiers=[QoS('normal', 48)],
                          su_per_core_hour=0, su_per_gpu_hour=1)


def account_project(account):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*-delta-gpu', account or ''):
        raise ValueError('Select an exact Delta GPU allocation account')
    return account[:-len('-delta-gpu')]


def launch_profile(profile, resources):
    project = account_project(resources.get('account'))
    return replace(profile, project_base=profile.project_base.replace('$PROJECT', project),
                   scratch_base=profile.scratch_base.replace('$PROJECT', project))


def time_seconds(value):
    if not isinstance(value, str) or not re.fullmatch(r'(?:\d+-)?\d+:\d\d:\d\d', value):
        raise ValueError('Wall time must use [days-]hours:minutes:seconds')
    day, clock = value.split('-', 1) if '-' in value else ('0', value)
    h, m, s = map(int, clock.split(':'))
    if m >= 60 or s >= 60:
        raise ValueError('Invalid wall time')
    return int(day)*86400 + h*3600 + m*60 + s


async def validate_launch(conn, profile, resources):
    from backend.core.delta_discovery import availability, checked_run
    account = resources.get('account')
    project = account_project(account)
    associations = await checked_run(conn, 'sacctmgr -n -P show assoc where user="$USER" format=Account')
    if account not in {line.split('|')[0].strip() for line in associations.splitlines()}:
        raise ValueError('The connected Delta user does not have this allocation')
    rows = (await availability(conn, force=True))['partitions']
    row = next((r for r in rows if r['partition'] == resources.get('partition')), None)
    if not row or not row['selectable']:
        raise ValueError('Selected Delta NVIDIA partition is unavailable')
    allowed = row.get('allow_accounts')
    if allowed and allowed != 'ALL' and account not in allowed.split(','):
        raise ValueError('Selected Delta partition does not allow this allocation')
    wall = time_seconds(resources.get('walltime'))
    limit = row.get('max_time')
    if wall <= 0 or (limit and limit != 'UNLIMITED' and wall > time_seconds(limit)):
        raise ValueError(f"Wall time exceeds {row['partition']} limit ({limit})")
    for field in ('cores', 'gpus', 'mem_gb'):
        value = resources.get(field)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0 or int(value) != value:
            raise ValueError(f'Invalid Delta {field}')
    partition = profile.partition(resources['partition'])
    if not partition or resources['gpus'] > partition.gpus:
        raise ValueError('GPU count exceeds the selected Delta node capacity')
    if resources['cores'] > partition.max_cores * resources['gpus']:
        raise ValueError('CPU count exceeds the selected Delta GPU share')
    # Use the allocation's default QoS; Alpine gpu-normal/gpu-long are invalid here.
    resources['qos'] = ''
    resources['gres_type'] = ''
    await checked_run(conn, 'test -w ' + shlex.quote('/work/nvme/' + project))
    return launch_profile(profile, resources)
