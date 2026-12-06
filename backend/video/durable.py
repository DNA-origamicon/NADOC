"""Podless video result storage. Account/S3 credentials never enter job receipts."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import uuid

from backend.video import store
from backend.core import runpod_s3


def storage_client(config):
    import boto3
    from botocore.config import Config
    credentials = runpod_s3.resolve_credentials()
    if not credentials:
        raise ValueError('Configure RunPod S3 credentials in Clusters before offline video export')
    return boto3.client('s3', aws_access_key_id=credentials.access_key,
        aws_secret_access_key=credentials.secret_key, region_name=config['data_center_id'],
        endpoint_url=runpod_s3.endpoint_for(config['data_center_id']),
        config=Config(connect_timeout=10, read_timeout=30, retries={'max_attempts':3}))


async def available_storage(client):
    volumes = await client.list_network_volumes()
    selected = os.environ.get('RUNPOD_NETWORK_VOLUME_ID')
    if not selected:
        from backend.api.routes_runpod import _SESSION
        selected = _SESSION.network_volume_id
    volume = next((v for v in volumes if v['id'] == selected), None) if selected else (volumes[0] if len(volumes) == 1 else None)
    if not volume:
        raise ValueError('Select an existing RunPod network volume in Clusters for durable video results')
    config = {'volume_id': volume['id'], 'data_center_id': volume['data_center_id']}
    def validate():
        s3 = storage_client(config)
        try:s3.head_bucket(Bucket=config['volume_id'])
        finally:s3.close()
    await asyncio.to_thread(validate)
    return config


def supervisor_config(job, api_key):
    destination = {**job['durable_storage'], 'pod_id':job['pod_id'], 'prefix':f"nadoc-video/{job['id']}/{uuid.uuid4().hex}"}
    credentials = runpod_s3.resolve_credentials()
    if not credentials:raise ValueError('RunPod S3 credentials unavailable')
    # Same independently revocable kill-key convention as the simulation deadman.
    key_path = Path.home()/'.runpod_key_kill'
    kill_key = key_path.read_text().strip() if key_path.exists() else api_key
    return destination, {'storage':destination,
        's3_access_key':credentials.access_key, 's3_secret_key':credentials.secret_key,
        'kill_key':kill_key, 'pod_id':job['pod_id'],
        'job_id':job['id'], 'input_sha256':job['input_sha256'], 'frames':job['frames'],
        'format':job['format'], 'deadline':job['deadline']}


async def arm(conn, job, api_key):
    destination, config = await asyncio.to_thread(supervisor_config, job, api_key)
    store.update(job['id'], durable_result=destination, remote_supervisor_ready=False)
    # Existing mode-0600 destination prevents a permissive creation during SFTP.
    result = await conn.run('umask 077; mkdir -p /workspace/video-job; touch /workspace/video-job/.supervisor.json; chmod 600 /workspace/video-job/.supervisor.json', timeout=10)
    if result.rc:raise RuntimeError('Cannot create protected remote supervisor configuration')
    with tempfile.NamedTemporaryFile(mode='w', prefix='nadoc-video-supervisor-', suffix='.json') as f:
        json.dump(config, f);f.flush()
        await conn.sftp_put(f.name, '/workspace/video-job/.supervisor.json')
    await conn.sftp_put(str(Path(__file__).with_name('remote_supervisor.py')), '/workspace/video-job/remote_supervisor.py')
    result = await conn.run("cd /workspace/nadoc && (nohup python3 /workspace/video-job/remote_supervisor.py /workspace/video-job/.supervisor.json > /workspace/video-job/supervisor.log 2>&1 < /dev/null &)", timeout=15)
    if result.rc:raise RuntimeError('Remote video supervisor failed to launch')
    for _ in range(30):
        r = await conn.run('cat /workspace/video-job/supervisor-ready.json 2>/dev/null', timeout=10)
        if r.stdout.strip():
            ready = json.loads(r.stdout)
            if ready.get('pod_id') != job['pod_id'] or ready.get('deadline') != job['deadline']:
                raise RuntimeError('Remote supervisor identity mismatch')
            store.update(job['id'], remote_supervisor_ready=True)
            return
        await asyncio.sleep(1)
    raise RuntimeError('Remote video supervisor did not confirm readiness')


def fetch_result(job):
    """Download into a temporary file; expose only a checksum-verified video."""
    config = job['durable_result'];s3 = storage_client(config)
    try:
        try:
            obj = s3.get_object(Bucket=config['volume_id'], Key=config['prefix']+'/result.json')
        except Exception as exc:
            code = getattr(exc, 'response', {}).get('Error', {}).get('Code')
            if code in ('NoSuchKey','404','NotFound'):return None
            raise
        with obj['Body'] as body:raw = body.read(65537)
        if len(raw)>65536:raise ValueError('Remote video receipt too large')
        result = json.loads(raw)
        if any(result.get(k) != job[k] for k in ('input_sha256','frames')) or result.get('job_id') != job['id'] or result.get('pod_id') != config['pod_id']:
            raise ValueError('Remote video receipt does not match the frozen export')
        if result.get('status') != 'completed':return result
        if result.get('format') != job['format']:raise ValueError('Remote video format changed')
        dest = store.directory(job['id'])/('video.'+job['format'])
        temporary = dest.with_name(dest.name+'.'+uuid.uuid4().hex+'.tmp')
        try:
            s3.download_file(config['volume_id'], config['prefix']+'/video.'+job['format'], str(temporary))
            with temporary.open('rb') as f:actual = hashlib.file_digest(f,'sha256').hexdigest()
            if actual != result['video_sha256']:raise ValueError('Durable video checksum mismatch')
            os.replace(temporary,dest)
        finally:temporary.unlink(missing_ok=True)
        return result
    finally:s3.close()


def remote_owned(job):
    from backend.core.runpod_watchdog import parse_utc_deadline
    try:
        return bool(job.get('remote_supervisor_ready') and job.get('durable_result') and job.get('pod_id') and
                    time.time() < parse_utc_deadline(job['deadline']).timestamp())
    except (KeyError,ValueError):return False
