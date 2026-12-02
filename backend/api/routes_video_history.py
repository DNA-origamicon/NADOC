"""Local browser renders stream into the same persistent video library as RunPod."""
import asyncio
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid
from fastapi import APIRouter, HTTPException, Request, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import Literal
from backend.video import store, history

router=APIRouter()


def job_or_404(job_id):
    try:
        return store.read(job_id)
    except (OSError,ValueError):
        raise HTTPException(404,'Video not found') from None


class LocalRender(BaseModel):
    name: str = Field(max_length=200)
    design_name: str = Field(max_length=200)
    format: Literal['mp4','webm','gif']
    width: int = Field(ge=1,le=16384)
    height: int = Field(ge=1,le=16384)
    fps: int = Field(ge=1,le=60)
    frames: int = Field(ge=1,le=18000)
    render_backend: str = Field(max_length=32)
    render_device: str = Field(max_length=512)
    em_wavelength: float | None = None
    samples: int = Field(default=16,ge=1,le=4096)
    calibration_spec: dict | None = None
    # Background workers read the native frames after completion (checkpoints,
    # resume, a single final encode); keep them instead of cleaning up.
    keep_frames: bool = False


@router.post('/local')
def start_local(body: LocalRender):
    from backend.video.local import encoder
    try:
        encoder('ffprobe')
    except ValueError as exc:
        raise HTTPException(409,str(exc)) from exc
    jid=uuid.uuid4().hex
    data=body.model_dump(exclude={'calibration_spec'})
    job={**data,'id':jid,'status':'rendering','source':'browser','execution_target':'local',
         'created_at':time.time(),'updated_at':time.time(),'completed_frames':0,'spent_usd':0,'budget_usd':0,
         'duration':body.frames/body.fps,'gpu':body.render_device,'timing_target':'local','error':None}
    store.write(store.directory(jid)/'job.json',job)
    if body.calibration_spec:
        store.write(store.directory(jid)/'input.json',body.calibration_spec)
    return job


def writable(job_id):
    job=job_or_404(job_id)
    if job.get('source')!='browser' or job['status'] not in ('rendering','encoding','verifying') or (store.directory(job_id)/'cancel').exists():
        raise HTTPException(409,'Local render is no longer accepting data')
    return job


@router.put('/{job_id}/chunk')
async def chunk(job_id: str, request: Request, offset: int=Query(ge=0,le=100_000_000_000)):
    writable(job_id)
    parts=[];size=0
    async for part in request.stream():
        size+=len(part)
        if size>8*1024*1024:
            raise HTTPException(413,'Video chunks must be at most 8 MiB')
        parts.append(part)
    jd=store.directory(job_id)
    if shutil.disk_usage(jd).free<size+128*1024*1024:
        raise HTTPException(507,'Not enough disk space to save the video')
    path=jd/'video.partial'
    with path.open('r+b' if path.exists() else 'w+b') as file:
        fcntl.flock(file,fcntl.LOCK_EX)
        writable(job_id)
        if offset>file.seek(0,2):
            raise HTTPException(409,'Video chunk leaves a gap')
        file.seek(offset);file.write(b''.join(parts))
    store.update(job_id,updated_at=time.time())
    return {'bytes':size}


class LocalProgress(BaseModel):
    status: Literal['rendering','encoding','failed','cancelled'] = 'rendering'
    completed_frames: int = Field(default=0,ge=0,le=18001)
    detail: str = Field(default='',max_length=1000)
    error: str | None = Field(default=None,max_length=2000)
    measured_frame_seconds: float | None = Field(default=None,gt=0,allow_inf_nan=False)


@router.post('/{job_id}/local-progress')
def local_progress(job_id: str, body: LocalProgress):
    job=job_or_404(job_id)
    if job.get('source')!='browser':
        raise HTTPException(409,'Not a browser render')
    if job['status'] in ('completed','failed','cancelled'):
        return job
    cancelled=(store.directory(job_id)/'cancel').exists()
    status='cancelled' if cancelled else body.status
    row=store.update(job_id,**{**body.model_dump(),'status':status})
    if status in ('failed','cancelled'):
        (store.directory(job_id)/'video.partial').unlink(missing_ok=True)
    return row


class LocalFinish(BaseModel):
    render_device: str | None = Field(default=None,max_length=512)
    frame_timings: dict[str,float] = Field(default_factory=dict,max_length=18001)


@router.post('/{job_id}/local-complete')
async def local_complete(job_id: str, body: LocalFinish):
    job=writable(job_id);jd=store.directory(job_id);path=jd/'video.partial'
    if not path.is_file():
        raise HTTPException(409,'No encoded video received')
    from backend.video.local import encoder
    try:
        result=await asyncio.to_thread(subprocess.run,[encoder('ffprobe'),'-v','error','-count_frames','-select_streams','v:0',
            '-show_entries','stream=width,height,nb_read_frames:format=duration','-of','json',str(path)],capture_output=True,timeout=120,check=True)
        probe=json.loads(result.stdout);video=probe['streams'][0]
        expected=job['frames']+(1 if job['format']=='gif' else 0)
        if int(video['nb_read_frames'])!=expected or video['width']!=job['width']+(job['width']%2 if job['format']=='mp4' else 0) or video['height']!=job['height']+(job['height']%2 if job['format']=='mp4' else 0):
            raise ValueError('Encoded frame count or dimensions do not match the render')
    except (ValueError,KeyError,IndexError,subprocess.SubprocessError) as exc:
        raise HTTPException(422,f'Video validation failed: {exc}') from exc
    writable(job_id)
    target=jd/f"video.{job['format']}";path.replace(target)
    with target.open('rb') as f:
        checksum=hashlib.file_digest(f,'sha256').hexdigest()
    store.update(job_id,status='completed',completed_frames=job['frames'],finished_at=time.time(),
                 duration=float(probe['format']['duration']),frame_timings=body.frame_timings,render_device=body.render_device or job['render_device'],video_sha256=checksum,probe=probe)
    await asyncio.to_thread(history.complete,job_id)
    return history.metadata(store.read(job_id))


@router.get('/settings')
def settings():
    return history.settings()


class OutputSettings(BaseModel):
    directory: str = Field(min_length=1,max_length=4096)


@router.put('/settings')
def set_settings(body: OutputSettings):
    path=Path(body.directory).expanduser()
    if not path.is_absolute():
        raise HTTPException(422,'Choose an absolute output directory on the NADOC server')
    try:
        path.mkdir(parents=True,exist_ok=True)
        if not os.access(path,os.W_OK):
            raise OSError('Directory is not writable')
    except OSError as exc:
        raise HTTPException(422,str(exc)) from exc
    value={'directory':str(path.resolve())};store.write(store.root().parent/'.video_settings.json',value)
    return value


@router.get('/{job_id}/play')
def play(job_id: str):
    job=job_or_404(job_id);path=history.output(job)
    if job['status']!='completed' or not path.is_file():
        raise HTTPException(409,'Video unavailable')
    return FileResponse(path,media_type='image/gif' if job['format']=='gif' else f"video/{job['format']}")


@router.get('/{job_id}/thumbnail')
def thumbnail(job_id: str):
    job_or_404(job_id);path=store.directory(job_id)/'thumbnail.jpg'
    if not path.is_file():
        raise HTTPException(404,'No thumbnail')
    return FileResponse(path,media_type='image/jpeg')


@router.post('/{job_id}/open-folder')
def open_folder(job_id: str):
    folder=history.output(job_or_404(job_id)).parent.resolve()
    try:
        if sys.platform=='win32':
            os.startfile(str(folder))
        elif Path('/proc/sys/kernel/osrelease').exists() and 'microsoft' in Path('/proc/sys/kernel/osrelease').read_text().lower() and shutil.which('explorer.exe'):
            converted=subprocess.check_output(['wslpath','-w',str(folder)],text=True,timeout=5).strip()
            subprocess.Popen(['explorer.exe',converted],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        else:
            subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(folder)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except (OSError,subprocess.SubprocessError) as exc:
        raise HTTPException(409,f'Open this folder on the NADOC server: {folder}') from exc
    return {'directory':str(folder)}


@router.post('/{job_id}/hide')
def hide(job_id: str):
    job=job_or_404(job_id)
    if job['status'] not in ('completed','failed','cancelled','budget_exceeded'):
        raise HTTPException(409,'Stop the render before removing it from history')
    return store.update(job_id,hidden=True)


@router.delete('/{job_id}/video')
def delete_video(job_id: str):
    job=job_or_404(job_id)
    if job['status']!='completed':
        raise HTTPException(409,'Only completed videos can be deleted')
    history.output(job).unlink(missing_ok=True)
    (store.directory(job_id)/'thumbnail.jpg').unlink(missing_ok=True)
    return store.update(job_id,hidden=True,video_deleted=True)


@router.post('/{job_id}/preview')
async def preview_video(job_id: str, full_resolution: bool = False):
    job_or_404(job_id)
    from backend.video.preview import create
    try:
        return await asyncio.to_thread(create, job_id, full_resolution=full_resolution)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        raise HTTPException(409, f'Preview unavailable: {exc}') from exc


@router.get('/{job_id}/preview')
def play_preview(job_id: str, download: bool = False, full_resolution: bool = False):
    job_or_404(job_id)
    path = store.directory(job_id) / ('partial.mp4' if full_resolution else 'preview.mp4')
    if not path.is_file():
        raise HTTPException(404, 'No preview has been requested yet')
    name = history.filename({**store.read(job_id), 'format': 'mp4'})
    return FileResponse(path, media_type='video/mp4', filename=f'partial_{name}' if download else None,
                        headers={'Cache-Control': 'no-store'})
