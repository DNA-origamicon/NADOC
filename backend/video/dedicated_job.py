"""Detached local video owner. Inputs are derived graphics, never molecular edits."""
import asyncio
import fcntl
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import psutil
from backend.video import store, history
from backend.video.progress import stage
from backend.core.runpod_watchdog import process_start_ticks


def environment():
    env=os.environ.copy()
    if Path('/usr/lib/wsl/lib').is_dir():
        env.setdefault('GALLIUM_DRIVER','d3d12')
        env.setdefault('MESA_D3D12_DEFAULT_ADAPTER_NAME','NVIDIA')
        env['LD_LIBRARY_PATH']='/usr/lib/wsl/lib:'+env.get('LD_LIBRARY_PATH','')
    return env


def launch(job_id):
    jd=store.directory(job_id)
    with (jd/'controller.log').open('ab') as log:
        process=subprocess.Popen([sys.executable,'-m','backend.video.dedicated_job',job_id],
            cwd=Path(__file__).resolve().parents[2],env=environment(),stdin=subprocess.DEVNULL,
            stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    return process.pid


async def run(job_id):
    from backend.rendering.dedicated_renderer import render
    jd=store.directory(job_id);out=jd/'render';last=0
    def progress(event):
        nonlocal last
        now=time.monotonic()
        if now-last<.5 and not event.get('checkpoint'):return
        last=now
        stage(job_id,event['stage'],event.get('detail',''),
              progress={'partial':{'frameFraction':event.get('fraction',0)}},
              completed_frames=event['completed'],rendered_frames=event['completed'])
    with (store.root()/'local.lock').open('w') as lock:
        try:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise ValueError('Another local video worker is running. Wait for it to finish.') from None
            stage(job_id,'starting','Starting dedicated Native OptiX',owner_pid=os.getpid(),
                  owner_created_at=psutil.Process().create_time(),owner_start_ticks=process_start_ticks(os.getpid()),error=None)
            task=asyncio.create_task(render(jd/'package',out,resume=(out/'report.json').exists(),
                format=store.read(job_id)['format'],cancel_file=jd/'cancel',on_progress=progress))
            try:
                while not task.done():
                    if (out/'report.json').exists():
                        import json
                        report=json.loads((out/'report.json').read_text())
                        timings={str(r['ordinal']):r['frame_ms']/1000 for r in report['frames']}
                        store.update(job_id,frame_timings=timings,
                            measured_frame_seconds=sum(timings.values())/len(timings) if timings else None,
                            render_device=report.get('device'),updated_at=time.time())
                    await asyncio.wait({task},timeout=.5)
                report=await task
            finally:
                if not task.done():task.cancel();await asyncio.gather(task,return_exceptions=True)
            if report['status']!='complete':
                stage(job_id,'cancelled','Cancelled; completed frames retained',completed_frames=len(report['frames']))
                return
            stage(job_id,'verifying','Verifying encoded video',completed_frames=len(report['frames']))
            # Decode every frame before publishing, independently of the encoder exit status.
            import imageio_ffmpeg
            video=out/f"video.{store.read(job_id)['format']}"
            reader=imageio_ffmpeg.read_frames(str(video))
            try:
                meta=next(reader);count=0
                for _ in reader:
                    if (jd/'cancel').exists():raise asyncio.CancelledError()
                    count+=1
            finally:reader.close()
            job=store.read(job_id)
            if count!=job['frames'] or tuple(meta['size'])!=(job['width'],job['height']):
                raise ValueError('Encoded video frame count or dimensions do not match')
            target=jd/video.name;video.replace(target)
            with target.open('rb') as file:checksum=hashlib.file_digest(file,'sha256').hexdigest()
            store.update(job_id,status='completed',completed_frames=count,finished_at=time.time(),
                render_device=report['device'],probe=meta,video_sha256=checksum,detail='Video ready',progress=None,
                frame_timings={str(r['ordinal']):r['frame_ms']/1000 for r in report['frames']})
            await asyncio.to_thread(history.complete,job_id)
            if not store.read(job_id).get('keep_frames'):
                for p in out.glob('frame-*.png'):p.unlink()
            shutil.rmtree(jd/'package',ignore_errors=True)
        except asyncio.CancelledError:
            stage(job_id,'cancelled','Cancelled; completed frames retained')
        except Exception as exc:
            store.update(job_id,status='failed',error=str(exc))


if __name__=='__main__':asyncio.run(run(sys.argv[1]))
