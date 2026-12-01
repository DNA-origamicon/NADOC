"""On-demand, CPU-only previews of completed frame checkpoints."""
import fcntl
import json
import os
import subprocess
import tempfile
from pathlib import Path
from backend.video import store


def metadata(job, *, full_resolution=False):
    stem = 'partial' if full_resolution else 'preview'
    jd = store.directory(job['id'])
    try:
        receipt = json.loads((jd / f'{stem}.json').read_text())
        count = receipt['frames'] if (jd / f'{stem}.mp4').is_file() else 0
    except (OSError, ValueError, KeyError):
        count = 0
    available = 0
    if job.get('source') != 'browser' and job['status'] != 'completed':
        folder = jd / ('render' if job.get('source') == 'dedicated' else 'frames')
        prefix = 'frame-' if job.get('source') == 'dedicated' else ''
        while available < job.get('completed_frames', 0) and (folder / f'{prefix}{available:06d}.png').is_file():
            available += 1
    return {'preview_frames': count, 'preview_available_frames': available}


def create(job_id, *, full_resolution=False):
    stem = 'partial' if full_resolution else 'preview'
    from backend.video.local import encoder
    jd = store.directory(job_id)
    with (jd / 'preview.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('A preview is already being encoded') from None
        job = store.read(job_id)
        state = metadata(job, full_resolution=full_resolution)
        count = state['preview_available_frames']
        if count <= state['preview_frames']:
            if state['preview_frames']:
                return state
            raise ValueError('No completed frames are available for preview yet')
        folder = jd / ('render' if job.get('source') == 'dedicated' else 'frames')
        prefix = 'frame-' if job.get('source') == 'dedicated' else ''
        # Links keep the captured prefix alive if the renderer finishes and cleans up.
        # Nothing writes to the renderer's frames, job receipt, or cancellation marker.
        with tempfile.TemporaryDirectory(prefix='preview-', dir=jd) as scratch:
            scratch = Path(scratch)
            for index in range(count):
                os.link(folder / f'{prefix}{index:06d}.png', scratch / f'{index:06d}.png')
            target = scratch / 'preview.mp4'
            subprocess.run([encoder('ffmpeg'), '-nostdin', '-v', 'error', '-threads', '1',
                            '-framerate', str(job['fps']), '-i', str(scratch / '%06d.png'),
                            '-frames:v', str(count), '-vf', ("pad=ceil(iw/2)*2:ceil(ih/2)*2" if full_resolution else "scale=w='min(1280,iw)':h='min(720,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2"),
                            '-filter_threads', '1', '-c:v', 'libx264', '-threads', '1',
                            '-preset', 'veryfast' if full_resolution else 'ultrafast', '-crf', '18' if full_resolution else '25', '-pix_fmt', 'yuv420p',
                            '-movflags', '+faststart', str(target)],
                           capture_output=True, timeout=600, check=True)
            os.replace(target, jd / f'{stem}.mp4')
            store.write(jd / f'{stem}.json', {'frames': count})
        return {**metadata(store.read(job_id), full_resolution=full_resolution), 'preview_frames': count}
