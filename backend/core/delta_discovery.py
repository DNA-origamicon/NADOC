"""Read-only Delta discovery. Shared Slurm parsers; no Alpine rates or assumptions."""
import asyncio
from datetime import datetime, timezone
import shlex
import time

from backend.core.cluster_queue import parse_scontrol_nodes, aggregate_nodes_by_partition, parse_sacct_waits
from backend.core.cluster_ssh import ClusterSSHError

_CACHE = {}
_LOCK = asyncio.Lock()


def partition_rows(node_text, partition_text):
    nodes = parse_scontrol_nodes(node_text)
    definitions = {}
    for line in partition_text.splitlines():
        fields = dict(token.split('=', 1) for token in line.split() if '=' in token)
        if fields.get('PartitionName'):
            definitions[fields['PartitionName']] = fields
    names = sorted({p for node in nodes if node['gpus_total'] for p in node['partitions']})
    counts = aggregate_nodes_by_partition(nodes, names)
    rows = []
    for name in names:
        fields = definitions.get(name, {})
        row = counts[name]
        # Only NVIDIA nodes can run the CUDA NAMD binary used by this integration.
        cuda = any(token in (name + ' ' + row['gpu_model']).lower()
                   for token in ('a100', 'a40', 'h200', 'h100', 'nvidia'))
        rows.append({**row, 'partition': name, 'state': fields.get('State', 'UNKNOWN'),
                     'max_time': fields.get('MaxTime'), 'allow_accounts': fields.get('AllowAccounts'),
                     'allow_qos': fields.get('AllowQos'), 'cuda': cuda,
                     'selectable': cuda and fields.get('State') == 'UP',
                     'wait_min': None, 'speed_factor': None})
    return rows


async def checked_run(conn, command, timeout=25):
    result = await conn.run('bash -lc ' + shlex.quote(command), timeout=timeout)
    if result.rc:
        raise ClusterSSHError(f'Delta discovery failed: {result.stderr.strip() or result.stdout.strip()}')
    return result.stdout


async def availability(conn, force=False):
    if not conn.is_connected():
        raise ClusterSSHError('Connect to Delta first')
    key = (conn.host, conn.user)
    async with _LOCK:
        cached = _CACHE.get(key)
        if cached and not force and time.monotonic() - cached[0] < 60:
            return cached[1]
        nodes = await checked_run(conn, 'scontrol -o show nodes')
        partitions = await checked_run(conn, 'scontrol -o show partition')
        # Historical medians are estimates, not a reservation for the selected job.
        # Keep fleet discovery usable when accounting is unavailable.
        try:
            history = parse_sacct_waits(await checked_run(
                conn, 'sacct -X -P -n -S now-7days -o Partition,Submit,Start,State'))
        except (ClusterSSHError, TimeoutError):
            history = {}
        rows = partition_rows(nodes, partitions)
        for row in rows:
            past = history.get(row['partition'], {})
            row['wait_min'] = past.get('median_wait_min')
            row['wait_basis'] = (
                f"Median of your {past.get('n_samples', 0)} job starts in the last 7 days; not a start-time guarantee"
                if row['wait_min'] is not None else 'Insufficient recent job history')
        associations = await checked_run(conn, 'sacctmgr -n -P show assoc where user="$USER" format=Account')
        accounts = sorted({line.split('|')[0].strip() for line in associations.splitlines()
                           if line.split('|')[0].strip().endswith('-delta-gpu')})
        from backend.core.delta_execution import delta_profile
        supported = {part.name for part in delta_profile().partitions}
        for row in rows:
            allowed = row.get('allow_accounts') or 'ALL'
            row['selectable'] = row['selectable'] and row['partition'] in supported and bool(accounts) and (
                allowed == 'ALL' or bool(set(accounts) & set(allowed.split(','))))
        result = {'cluster_name': 'delta', 'host': conn.host, 'accounts': accounts,
                  'checked_at': datetime.now(timezone.utc).isoformat(),
                  'partitions': rows,
                  'note': 'Free GPUs are fleet occupancy, not a start-time or account-access guarantee. Partitions may share nodes.'}
        _CACHE[key] = (time.monotonic(), result)
        return result


async def preflight(conn):
    if not conn.is_connected():
        raise ClusterSSHError('Connect to Delta first')
    commands = {
        'identity': 'hostname -f; id -un',
        'accounts': 'accounts',
        'associations': 'sacctmgr -n -P show assoc where user="$USER" format=Account,Partition,QOS,DefaultQOS',
        'storage': 'quota; printf "\\nHOME=%s\\n" "$HOME"; ls -ld /projects /work/hdd',
        'namd': 'module spider namd 2>&1',
        'cuda': 'module spider cuda 2>&1',
        'tools': 'command -v python3; command -v rsync; command -v namd3; command -v namd2',
    }
    result = {'cluster_name': 'delta', 'host': conn.host, 'user': conn.user, 'checks': {}}
    for label, command in commands.items():
        response = await conn.run('bash -lc ' + shlex.quote(command), timeout=30)
        result['checks'][label] = {'rc': response.rc, 'stdout': response.stdout[-24000:], 'stderr': response.stderr[-8000:]}
    return result
