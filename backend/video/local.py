"""Backend-owned local video renders and recovery of frozen cloud checkpoints.

No provider credential is used. Fresh local jobs freeze the application runtime
here; the live editor tab is not needed once a job is submitted.
"""
import asyncio
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import tarfile
import tempfile
import time
import psutil
from backend.video import store, nested_native
from backend.video.models import VideoSpec
from backend.video.progress import stage, observe
from backend.core.runpod_watchdog import process_start_ticks

ROOT = Path(__file__).resolve().parents[2]


def encoder(name):
    configured = os.environ.get('NADOC_VIDEO_'+name.upper())
    path = configured or shutil.which(name) or str(Path.home()/'.local/share/nadoc/engines/video/bin'/name)
    if not Path(path).is_file():
        raise ValueError('Local video rendering needs ffmpeg and ffprobe. Install FFmpeg or set NADOC_VIDEO_FFMPEG / NADOC_VIDEO_FFPROBE.')
    return path


def validate(job_id, *, starting=False):
    job = store.read(job_id)
    jd = store.directory(job_id)
    from backend.video.recovery import owner_alive
    if not starting and owner_alive(job):
        raise ValueError('Wait for the previous controller to finish cleanup')
    if job.get('pod_id') or job['status'] not in (('failed', 'cancelled', 'budget_exceeded', 'queued') if starting else ('failed', 'cancelled', 'budget_exceeded')):
        raise ValueError('Wait for confirmed cloud termination before finishing locally')
    spec = VideoSpec.model_validate_json((jd/'input.json').read_text())
    if job.get('input_sha256') and hashlib.sha256((jd/'input.json').read_bytes()).hexdigest() != job['input_sha256']:
        raise ValueError('Frozen scene inputs changed')
    archive = jd/'runtime.tar.gz'
    if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest() != job.get('runtime_sha256'):
        raise ValueError('Frozen runtime unavailable or changed; start a new reviewed export')
    with tarfile.open(archive) as tar:
        worker = tar.extractfile('backend/video/worker.mjs').read()
        if b'NADOC_VIDEO_LOCAL' not in worker:
            raise ValueError('This older job predates local recovery. Start a new export to enable recovery.')
        for name in ('uv.lock', 'frontend/package-lock.json', 'frontend/trace_webgpu/package-lock.json'):
            if tar.extractfile(name).read() != (ROOT/name).read_bytes():
                raise ValueError('Local dependency versions differ from the frozen job; restore its application version first')
    if not shutil.which('node'):
        raise ValueError('Local recovery requires Node.js')
    for name in ('ffmpeg','ffprobe'):
        encoder(name)
    from PIL import Image
    for p in (jd/'frames').glob('*.png'):
        if not p.stem.isdigit() or not 0 <= int(p.stem) < spec.frame_count:
            raise ValueError('Invalid saved frame index')
        with Image.open(p) as image:
            if image.size != (spec.width, spec.height):
                raise ValueError('Saved frame dimensions differ from the job')
            image.verify()
    return spec


def ports():
    sockets = [socket.socket(), socket.socket()]
    try:
        for s in sockets:
            s.bind(('127.0.0.1',0))
        return [str(s.getsockname()[1]) for s in sockets]
    finally:
        for s in sockets:
            s.close()


async def run(job_id):
    jd = store.directory(job_id)
    runtime = jd/'local-runtime'
    process = None
    ui_port = None
    completed = False
    with (store.root()/'local.lock').open('w') as lock:
        try:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError('Another local video render is running. Retry this job when it finishes.') from None
            fresh = store.read(job_id).get('source') == 'backend'
            owner = dict(owner_pid=os.getpid(),owner_created_at=psutil.Process().create_time(),owner_start_ticks=process_start_ticks(os.getpid()))
            if fresh and not store.read(job_id).get('runtime_sha256'):
                # Freeze the application once: edits/HMR in the live checkout cannot
                # change a running or resumed render.
                # Status stays queued until the frozen payload is validated below.
                store.update(job_id,detail='Freezing the rendering runtime',execution_target='local',error=None,**owner)
                from backend.video.package import bundle
                await asyncio.to_thread(bundle, jd/'runtime.tar.gz')
                with (jd/'runtime.tar.gz').open('rb') as archive:
                    store.update(job_id,runtime_sha256=hashlib.file_digest(archive,'sha256').hexdigest())
            # API validates before queueing; recheck the immutable payload in the owner.
            spec = validate(job_id, starting=True)
            stage(job_id,'preparing','Preparing local render' if fresh else 'Preparing local recovery',
                  execution_target='local',error=None,**owner)
            with tarfile.open(jd/'runtime.tar.gz') as tar:
                tar.extractall(runtime, filter='data')
            nested_native.restore(jd)
            if spec.execution == 'local':
                from backend.video.job_snapshot import snapshot
                stage(job_id,'preparing','Linking simulation trajectories (read-only)')
                receipts = await asyncio.to_thread(snapshot, spec.animation, store.root().parent, jd/'workspace')
                store.update(job_id,dependencies=[{k:r[k] for k in ('engine','job_id','copied','linked','symlinked','bytes_copied')} for r in receipts])
            (runtime/'.venv').symlink_to(ROOT/'.venv',target_is_directory=True)
            (runtime/'frontend/node_modules').symlink_to(ROOT/'frontend/node_modules',target_is_directory=True)
            (runtime/'frontend/trace_webgpu/node_modules').symlink_to(ROOT/'frontend/trace_webgpu/node_modules',target_is_directory=True)
            api_port,ui_port=ports()
            env={**os.environ,'NADOC_VIDEO_LOCAL':'1','NADOC_VIDEO_API_PORT':api_port,'NADOC_VIDEO_UI_PORT':ui_port,
                 'NADOC_VIDEO_FFMPEG':encoder('ffmpeg'),'NADOC_VIDEO_FFPROBE':encoder('ffprobe')}
            if Path('/usr/lib/wsl/lib').is_dir():
                env.setdefault('GALLIUM_DRIVER','d3d12')
                env.setdefault('MESA_D3D12_DEFAULT_ADAPTER_NAME','NVIDIA')
                env['LD_LIBRARY_PATH']='/usr/lib/wsl/lib:'+env.get('LD_LIBRARY_PATH','')
            (jd/'progress.json').unlink(missing_ok=True)
            with (jd/'local-worker.log').open('ab') as log:
                process=await asyncio.create_subprocess_exec(shutil.which('node'), 'backend/video/worker.mjs', str(jd),
                    cwd=runtime,env=env,stdout=log,stderr=log,start_new_session=True)
                while process.returncode is None:
                    if (jd/'cancel').exists():
                        raise asyncio.CancelledError()
                    if (jd/'progress.json').exists():
                        receipt=json.loads((jd/'progress.json').read_text())
                        observe(job_id,receipt,'local')
                        store.update(job_id,completed_frames=max(store.read(job_id).get('completed_frames',0),receipt['completed_frames']))
                    await asyncio.sleep(.5)
                await process.wait()
            receipt=json.loads((jd/'progress.json').read_text())
            if process.returncode or receipt['status']!='completed':
                raise RuntimeError(receipt.get('error','Local worker failed; completed frames are retained'))
            observe(job_id,receipt,'local')
            with (jd/f'video.{spec.format}').open('rb') as video:
                if hashlib.file_digest(video,'sha256').hexdigest()!=receipt['video_sha256']:
                    raise ValueError('Local video checksum mismatch')
            store.update(job_id,status='completed',completed_frames=spec.frame_count,error=None,finished_at=time.time(),detail='Video ready')
            from backend.video.history import complete
            await asyncio.to_thread(complete,job_id)
            for p in (jd/'frames').glob('*.png'):
                p.unlink()
            (jd/'runtime.tar.gz').unlink(missing_ok=True)
            completed = True
        except asyncio.CancelledError:
            store.update(job_id,status='cancelled',error='Local render cancelled; completed frames retained')
        except Exception as exc:
            store.update(job_id,status='failed',error=str(exc))
        finally:
            # The nested native renderer runs in its own session; stop it before
            # its private API and workspace disappear.
            await asyncio.to_thread(nested_native.stop, jd)
            if process:
                try:
                    os.killpg(process.pid,signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    await asyncio.wait_for(process.wait(),10)
                except asyncio.TimeoutError:
                    os.killpg(process.pid,signal.SIGKILL)
                    await process.wait()
            if ui_port:
                token = hashlib.sha256(str(runtime/'frontend').encode()).hexdigest()[:12]
                (Path(tempfile.gettempdir())/f'nadoc-viewer-test-{token}-{ui_port}.json').unlink(missing_ok=True)
            shutil.rmtree(runtime,ignore_errors=True)
            if completed:
                nested_native.discard(jd)
            elif nested_native.retain(jd):
                store.update(job_id,native_package_retained=True)
            for name in ('vite-cache','workspace'):
                shutil.rmtree(jd/name,ignore_errors=True)
            for name in ('document.json','video-vite.config.mjs'):
                (jd/name).unlink(missing_ok=True)
