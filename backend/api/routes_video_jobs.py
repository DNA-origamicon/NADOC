"""Reviewed cloud video submission, persistent status, cancellation and downloads."""
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from backend.video import store
from backend.video.models import VideoSpec
from backend.core.runpod_api import RunpodClient, resolve_api_key
from backend.core.runpod_preflight import fetch_balance, fetch_gpu_stock

router = APIRouter(prefix='/video-jobs', tags=['cloud video'])
from backend.api.routes_video_history import router as history_router
router.include_router(history_router)
from backend.api.routes_dedicated_video import router as dedicated_router
router.include_router(dedicated_router)


def credential():
    key = resolve_api_key().value
    if not key:
        raise HTTPException(409, 'Configure the RunPod key in Clusters and save it locally for the independent watchdog')
    return key


async def resources(spec):
    key = credential()
    stock, balance = await asyncio.gather(fetch_gpu_stock(key), fetch_balance(key))
    client = RunpodClient(key)
    try:
        pods = await client.list_pods()
    finally:
        await client.aclose()
    rows = []
    from backend.video.calibration import calibrated_estimate
    for gpu, entry in stock.items():
        rate = entry.get('on_demand')
        if not rate or 'NVIDIA' not in gpu or (entry.get('vram_gb') or 0) < 8:
            continue
        rows.append({'key': gpu, 'label': entry.get('display', gpu), 'vram_gb': entry['vram_gb'],
            'rate': rate, 'available': entry.get('stock') in ('High', 'Medium', 'Low'),
            'estimate': calibrated_estimate(spec, rate, gpu, spec.local_device)})
    rows.sort(key=lambda r: (not r['available'], '4090' not in r['key'], r['rate']))
    ssh = all((Path.home()/'.ssh'/name).is_file() for name in ('id_ed25519', 'id_ed25519.pub'))
    watchdog = False
    if sys.platform == 'linux' and shutil.which('systemd-run'):
        try:
            result = await asyncio.to_thread(subprocess.run, ['systemctl', '--user', 'show-environment'],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            watchdog = result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            pass
    return {'gpus': rows, 'balance': balance, 'live_pods': [{'id': p.id, 'status': p.desired_status, 'cost_per_hr': p.cost_per_hr} for p in pods],
        'checks': [{'key': 'api_key', 'ok': True, 'label': 'RunPod account', 'detail': 'Connected'},
                   {'key': 'ssh', 'ok': ssh, 'label': 'SSH key', 'detail': 'Available' if ssh else 'Create ~/.ssh/id_ed25519 and its public key'},
                   {'key':'watchdog', 'ok':watchdog, 'label':'Independent job supervision', 'detail':'Available' if watchdog else 'Requires Linux/WSL with user-systemd for the independent spending watchdog'}],
        'ok': ssh and watchdog and balance.get('available', False), 'connected': True,
        'storage_free_bytes': shutil.disk_usage(store.root().parent).free}


@router.post('/preview')
async def preview(spec: VideoSpec):
    result = await resources(spec)
    for old in (store.root()/'quotes').glob('*.json'):
        if time.time()-old.stat().st_mtime > 600:
            old.unlink(missing_ok=True)
    token = uuid.uuid4().hex
    store.write(store.root() / 'quotes' / f'{token}.json', {'created_at': time.time(), 'spec': spec.model_dump(), 'preview': result})
    return {**result, 'quote_id': token, 'frames': spec.frame_count, 'width': spec.width, 'height': spec.height,
            'format': spec.format, 'name': spec.animation.get('name', 'Video'), 'expires_in': 600}


class Submit(BaseModel):
    quote_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    request_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    gpu: str
    budget_usd: float = Field(gt=0, le=1000, allow_inf_nan=False)


def launch(job_id, local=False):
    jd = store.directory(job_id)
    # A user service survives API reload AND the parent service's cgroup exit.
    # No secret values appear in argv: --setenv=NAME inherits that variable.
    if shutil.which('systemd-run') and subprocess.run(['systemctl', '--user', 'show-environment'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        command = ['systemd-run', '--user', '--collect', '--quiet', '--unit', f'nadoc-video-{job_id}',
            '--working-directory', str(Path(__file__).resolve().parents[2]),
            '--property', f'StandardOutput=append:{jd}/controller.log',
            '--property', 'StandardError=inherit', '--property', 'MemoryMax=8G' if local else 'MemoryMax=1G',
            '--setenv', f'NADOC_WORKSPACE={store.root().parent}']
        for name in ('DISPLAY','WAYLAND_DISPLAY','XDG_RUNTIME_DIR','NADOC_VIDEO_FFMPEG','NADOC_VIDEO_FFPROBE','GALLIUM_DRIVER','MESA_D3D12_DEFAULT_ADAPTER_NAME','LD_LIBRARY_PATH'):
            if os.environ.get(name):
                command += [f'--setenv={name}']
        if os.environ.get('RUNPOD_API_KEY'):
            command += ['--setenv=RUNPOD_API_KEY']
        if os.environ.get('NADOC_INSTANCE_ID'):
            command += ['--setenv=NADOC_INSTANCE_ID']
        subprocess.run([*command, sys.executable, '-m', 'backend.video.controller', job_id, *(['--local'] if local else [])], check=True, timeout=15)
        return None
    with (jd/'controller.log').open('ab') as log:
        process = subprocess.Popen([sys.executable, '-m', 'backend.video.controller', job_id, *(['--local'] if local else [])],
            cwd=Path(__file__).resolve().parents[2], stdout=log, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL, start_new_session=True, env=os.environ.copy())
    return process.pid


@router.post('')
async def submit(body: Submit):
    credential()
    if (store.directory(body.request_id)/'job.json').exists():
        return store.read(body.request_id)
    try:
        quote = json.loads((store.root()/'quotes'/f'{body.quote_id}.json').read_text())
    except FileNotFoundError:
        raise HTTPException(409, 'Refresh the export estimate') from None
    if time.time() - quote['created_at'] > 600:
        raise HTTPException(409, 'Quote expired; refresh the estimate')
    spec = VideoSpec.model_validate(quote['spec'])
    row = next((r for r in quote['preview']['gpus'] if r['key'] == body.gpu and r['available']), None)
    if not row or not quote['preview']['ok']:
        raise HTTPException(409, 'Select an available GPU and resolve preflight checks')
    if body.budget_usd < (row['rate']+row['estimate'].get('disk_allowance_per_hour',.05))*7/60 or body.budget_usd > quote['preview']['balance'].get('balance', 0):
        raise HTTPException(409, 'Budget must cover at least seven minutes of startup/shutdown and fit the account balance')
    if row['estimate']['storage_bytes'] > shutil.disk_usage(store.root().parent).free * .8:
        raise HTTPException(409, 'Insufficient local space for recoverable video frames')
    try:
        store.create(spec, row, body.gpu, body.budget_usd, body.request_id)
    except FileExistsError:
        raise HTTPException(409, 'Submission already in progress; refresh jobs') from None
    try:
        launch(body.request_id)
    except Exception as exc:
        store.update(body.request_id, status='failed', error=str(exc))
        raise HTTPException(500, 'Could not start video controller') from exc
    return store.read(body.request_id)


@router.get('')
async def list_jobs():
    from backend.video.recovery import reconcile
    jobs = [await reconcile(json.loads(p.read_text())) for p in store.root().glob('*/job.json')]
    from backend.video.history import metadata
    return {'jobs': [metadata(store.present(j)) for j in sorted(jobs, key=lambda j: j['created_at'], reverse=True) if not j.get('hidden')]}


@router.get('/{job_id}')
def get_job(job_id: str):
    try:
        return store.present(store.read(job_id))
    except (ValueError, FileNotFoundError):
        raise HTTPException(404, 'Video job not found') from None


@router.post('/{job_id}/cancel')
def cancel(job_id: str):
    job = get_job(job_id)
    if job.get('source')=='dedicated':
        from backend.video.dedicated_upload import cancel_preparation
        cancel_preparation(job_id)
    elif job['status'] not in ('completed', 'cancelled', 'failed', 'budget_exceeded'):
        (store.directory(job_id)/'cancel').touch()
    return get_job(job_id)


@router.post('/{job_id}/resume')
def resume(job_id: str):
    from backend.video.recovery import owner_alive
    job = get_job(job_id)
    if owner_alive(job):
        raise HTTPException(409, 'Wait for the previous controller to finish cleanup')
    if job['status'] not in ('failed', 'cancelled', 'budget_exceeded') or job.get('pod_id'):
        raise HTTPException(409, 'Wait for confirmed pod termination before resuming')
    if job.get('spent_usd', 0) >= job['budget_usd']:
        raise HTTPException(409, 'Original cumulative budget exhausted; create a new reviewed export')
    if job['budget_usd']-job.get('spent_usd',0) < (job['quoted_rate']+.05)*7/60:
        raise HTTPException(409,'Remaining cap cannot cover cloud startup; finish locally instead')
    (store.directory(job_id)/'cancel').unlink(missing_ok=True)
    store.update(job_id, status='queued', error=None, launch_requested_at=time.time())
    launch(job_id)
    return get_job(job_id)


@router.get('/{job_id}/download')
def download(job_id: str):
    job = get_job(job_id)
    from backend.video.history import output, filename, metadata
    job = metadata(job)
    path = output(job)
    if job['status'] != 'completed' or not path.is_file():
        raise HTTPException(409, 'Video is not ready')
    return FileResponse(path, filename=filename(job), media_type='image/gif' if job['format']=='gif' else f"video/{job['format']}")


@router.post('/{job_id}/finish-local')
def finish_local(job_id: str):
    from backend.video.local import validate
    from backend.video.recovery import owner_alive as owner_alive_dedicated
    job=get_job(job_id)
    if job.get('source')=='dedicated':
        if job['status'] not in ('failed','cancelled') or owner_alive_dedicated(job) or not job.get('package_ready'):
            raise HTTPException(409,'Wait for cleanup; a complete graphics package is required to resume')
        from backend.video.dedicated_job import launch as launch_dedicated
        (store.directory(job_id)/'cancel').unlink(missing_ok=True)
        store.update(job_id,status='queued',error=None,launch_requested_at=time.time())
        try:launch_dedicated(job_id)
        except Exception as exc:
            store.update(job_id,status='failed',error=str(exc))
            raise HTTPException(500,'Could not resume native renderer') from exc
        return get_job(job_id)
    try:
        validate(job_id)
    except (ValueError, OSError) as exc:
        raise HTTPException(409,str(exc)) from exc
    (store.directory(job_id)/'cancel').unlink(missing_ok=True)
    store.update(job_id,status='queued',execution_target='local',error=None,launch_requested_at=time.time())
    try:
        launch(job_id,local=True)
    except Exception as exc:
        store.update(job_id,status='failed',error=str(exc))
        raise HTTPException(500,'Could not start local recovery') from exc
    return get_job(job_id)
