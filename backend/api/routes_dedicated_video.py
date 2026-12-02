"""Bounded graphics uploads and detached dedicated local video jobs."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import time
import uuid
from fastapi import APIRouter,HTTPException,Request,Query
from backend.api.routes_video_history import LocalRender,job_or_404
from backend.video import store
from backend.video.dedicated_upload import preparation_lock

router=APIRouter(prefix='/dedicated')
_receipt_written={}


def owned(job_id,upload=False):
    job=job_or_404(job_id)
    if job.get('source')!='dedicated':raise HTTPException(409,'Not a dedicated render')
    if upload and (job['status']!='preparing' or (store.directory(job_id)/'cancel').exists()):
        raise HTTPException(409,'Graphics preparation is no longer accepting data')
    return job


@router.post('')
def create(body:LocalRender):
    if body.format not in ('mp4','webm') or body.width%2 or body.height%2:
        raise HTTPException(422,'Dedicated rendering requires MP4/WebM and even dimensions')
    if any(importlib.util.find_spec(name) is None for name in ('moderngl','imageio_ffmpeg')):
        raise HTTPException(409,'The dedicated renderer dependencies are missing. Update the NADOC installation (uv sync).')
    from backend.rendering.optix_service import blender_executable
    try:blender_executable()
    except RuntimeError as exc:raise HTTPException(409,str(exc)) from exc
    if body.width*body.height*4*body.frames+512*1024**2>shutil.disk_usage(store.root().parent).free*.8:
        raise HTTPException(507,'Insufficient disk space for recoverable video frames')
    jid=uuid.uuid4().hex;jd=store.directory(jid)
    job={**body.model_dump(exclude={'calibration_spec'}),'id':jid,'source':'dedicated',
        'execution_target':'local','timing_target':'local','render_backend':'optix-dedicated',
        'created_at':time.time(),'updated_at':time.time(),'status':'preparing','detail':'Preparing graphics for native rendering',
        'frames':body.frames,'completed_frames':0,'budget_usd':0,'spent_usd':0,'duration':body.frames/body.fps,
        'package_ready':False,'calibration_eligible':bool(body.calibration_spec),'error':None}
    store.write(jd/'job.json',job);(jd/'package/assets').mkdir(parents=True)
    if body.calibration_spec:store.write(jd/'input.json',body.calibration_spec)
    else:store.write(jd/'input.json',{'appearance':{},'frame_count':body.frames,'fps':body.fps})
    shutil.copyfile(Path(__file__).resolve().parents[2]/'native/dedicated_renderer/THREE_LICENSE.txt',jd/'package/THREE_LICENSE.txt')
    return job


@router.put('/{job_id}/asset/{token}')
async def upload(job_id:str,token:str,request:Request,offset:int=Query(ge=0,le=1024**3)):
    owned(job_id,True)
    if not re.fullmatch('[a-f0-9]{32}',token):raise HTTPException(422,'Invalid upload token')
    raw=bytearray()
    async for part in request.stream():
        raw.extend(part)
        if len(raw)>16*1024**2:raise HTTPException(413,'Graphics chunks must be at most 16 MiB')
    jd=store.directory(job_id)
    if shutil.disk_usage(jd).free<len(raw)+128*1024**2:raise HTTPException(507,'Disk full while preparing graphics')
    path=jd/f'upload-{token}'
    with preparation_lock(job_id):
        owned(job_id,True)
        with path.open('ab') as file:
            if file.tell()!=offset:raise HTTPException(409,'Graphics upload offset mismatch')
            file.write(raw)
        # Liveness only: rewriting the receipt for every chunk serialized uploads
        # on job.json I/O. Once per second is ample for the 10-minute watchdog.
        if time.time()-_receipt_written.get(job_id,0)>=1:
            _receipt_written[job_id]=time.time()
            store.update(job_id,updated_at=time.time(),detail='Preparing and saving graphics on this machine')
    return {'bytes':len(raw)}


@router.post('/{job_id}/asset/{token}')
def finish_asset(job_id:str,token:str):
    owned(job_id,True)
    with preparation_lock(job_id):
        owned(job_id,True)
        if not re.fullmatch('[a-f0-9]{32}',token):raise HTTPException(422,'Invalid upload token')
        jd=store.directory(job_id);path=jd/f'upload-{token}'
        if not path.is_file():raise HTTPException(409,'Missing graphics upload')
        with path.open('rb') as file:digest=hashlib.file_digest(file,'sha256').hexdigest()
        target=jd/'package/assets'/digest
        path.replace(target)
        return {'name':f'assets/{digest}','sha256':digest}


@router.post('/{job_id}/start')
async def start(job_id:str,request:Request):
    job=owned(job_id,True);jd=store.directory(job_id)
    raw=bytearray()
    async for part in request.stream():
        raw.extend(part)
        if len(raw)>32*1024**2:raise HTTPException(413,'Graphics manifest is too large')
    with preparation_lock(job_id):
        owned(job_id,True)
        try:
            manifest=json.loads(raw)
            if (manifest['width'],manifest['height'],manifest['fps'],len(manifest['frames']))!=(job['width'],job['height'],job['fps'],job['frames']):raise ValueError('Manifest differs from the requested video')
            store.write(jd/'package/manifest.json',manifest)
            from backend.rendering.dedicated_package import RenderPackage
            package=RenderPackage(jd/'package')
            for name in package.spec['assets']:package.read(name)
        except (ValueError,KeyError,OSError,TypeError) as exc:raise HTTPException(422,str(exc)) from exc
        owned(job_id,True)
        stats=manifest.get('package_stats') if isinstance(manifest.get('package_stats'),dict) else {}
        stored=sum((jd/'package'/name).stat().st_size for name in package.spec['assets'])
        store.update(job_id,package_format=package.spec['format'],package_bytes=stored,
                     package_stats={k:v for k,v in stats.items() if k in ('buffers','reused','raw_bytes','stored_bytes') and type(v) is int})
        store.update(job_id,status='queued',package_ready=True,launch_requested_at=time.time(),
                     em_active=any(tile['post'].get('cells') for frame in manifest['frames'] for tile in frame['tiles']))
        from backend.video.dedicated_job import launch
        try:launch(job_id)
        except Exception as exc:
            store.update(job_id,status='failed',error=str(exc));raise HTTPException(500,'Could not start native renderer') from exc
        return store.read(job_id)


@router.post('/{job_id}/heartbeat')
def heartbeat(job_id:str):
    owned(job_id,True)
    with preparation_lock(job_id):
        owned(job_id,True)
        store.update(job_id,updated_at=time.time())
    return {'ok':True}
