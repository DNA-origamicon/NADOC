"""Video library metadata and managed output files. Molecular inputs stay read-only."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
from backend.video import store


def settings():
    path = store.root().parent/'.video_settings.json'
    return json.loads(path.read_text()) if path.exists() else {'directory':str((store.root().parent/'Videos').resolve())}


def filename(job):
    def clean(text):
        return re.sub(r'[^\w.-]+','_',str(text)).strip('._')[:80] or 'Video'
    date = time.strftime('%Y-%m-%d_%H%M%S',time.localtime(job['created_at']))
    return f"{clean(job.get('design_name','NADOC'))}_{clean(job['name'])}_{date}_{job['id'][:8]}.{job['format']}"


def output(job):
    return Path(job['output_path']) if job.get('output_path') else store.directory(job['id'])/f"video.{job['format']}"


def metadata(job):
    from backend.video.preview import metadata as preview_metadata
    if 'width' not in job:
        try:
            spec=json.loads((store.directory(job['id'])/'input.json').read_text())
            job={**job,**summary(spec)}
        except (OSError,ValueError):
            pass
    job={k:v for k,v in job.items() if k not in ('frame_timings',)}
    if job.get('progress'):
        job['progress']={k:v for k,v in job['progress'].items() if k not in ('frame_timings','metrics','probe')}
    return {**job,**preview_metadata(job),'filename':filename(job),'output_directory':str(output(job).parent),
            'has_video':job['status']=='completed' and output(job).is_file(),
            'has_thumbnail':(store.directory(job['id'])/'thumbnail.jpg').is_file()}


def summary(spec):
    appearance=spec.get('appearance',{})
    return {'design_name':spec.get('document',{}).get('name','NADOC'),
            'width':spec.get('width'),'height':spec.get('height'),'fps':spec.get('fps'),
            'duration':spec.get('frame_count',0)/max(1,spec.get('fps',30)),
            'render_backend':'optix' if appearance.get('pathTracing',True) else 'raster',
            'em_wavelength':(spec.get('em') or {}).get('wavelength_nm'),
            'samples':appearance.get('pathTraceSamples',16)}


def publish(job_id):
    job=store.read(job_id)
    if job.get('benchmark') or job.get('output_path'):
        return
    source=output(job)
    if not source.exists():
        return
    folder=Path(settings()['directory']);folder.mkdir(parents=True,exist_ok=True)
    dest=folder/filename(job)
    if dest.exists():
        raise ValueError('Output filename already exists; original video retained')
    # Cross-filesystem moves use a temporary destination before publishing.
    temporary=dest.with_suffix(dest.suffix+'.partial')
    try:
        shutil.copyfile(source,temporary);os.replace(temporary,dest)
    finally:
        temporary.unlink(missing_ok=True)
    store.update(job_id,output_path=str(dest.resolve()))
    source.unlink()
    try:
        from backend.video.local import encoder
        subprocess.run([encoder('ffmpeg'),'-v','error','-nostdin','-i',str(dest),'-frames:v','1','-vf','scale=240:-1',
                        str(store.directory(job_id)/'thumbnail.jpg')],capture_output=True,timeout=30,check=True)
    except (OSError,ValueError,subprocess.SubprocessError):
        pass  # Playback/download do not depend on a thumbnail.


def complete(job_id):
    """Postprocessing must never turn a verified render into a failed render."""
    from backend.video.calibration import record_job
    try:
        record_job(store.directory(job_id))
        publish(job_id)
    except (OSError,ValueError,KeyError) as exc:
        store.update(job_id,library_warning=f'Video is complete; library preparation needs attention: {exc}')
