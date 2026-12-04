"""Durable phase/transfer telemetry shared by cloud and local video owners."""
import time
from backend.video import store


def stage(job_id, name, detail='', **extra):
    job = store.read(job_id)
    started = job.get('stage_started_at') if job.get('status') == name else time.time()
    return store.update(job_id, status=name, stage_started_at=started, detail=detail, **extra)


def transfer(job_id, name, label):
    """Same transferred/total callback contract as simulation SFTP transfers."""
    started = time.monotonic()
    last = 0
    def update(done, total):
        nonlocal last
        now = time.monotonic()
        if now-last < .5 and done != total:
            return
        last = now
        stage(job_id, name, label, transfer={'done':done, 'total':total,
            'bytes_per_second':done/max(.001, now-started)})
    return update


def observe(job_id, receipt, target='runpod'):
    from backend.video.pipeline_timing import observe_pipeline
    job = store.read(job_id)
    timings = job.get('frame_timings', {}) if job.get('timing_target') == target else {}
    for index, ms in receipt.get('frame_timings', {}).items():
        if str(index).isdigit() and 0 <= int(index) < job['frames'] and isinstance(ms, (int, float)) and 0 < ms < 86400000:
            timings[str(index)] = ms/1000
    average = sum(timings.values())/len(timings) if timings else None
    status = receipt['status']
    if status in ('completed', 'failed', 'budget_exceeded'):
        status = 'verifying' if status == 'completed' else 'stopping'
    return stage(job_id, status, receipt.get('detail', ''), progress=receipt,
        frame_timings=timings, timing_target=target, measured_frame_seconds=average,
        rendered_frames=receipt.get('completed_frames', 0), render_device=receipt.get('metrics',{}).get('diagnostics',{}).get('device') or receipt.get('metrics',{}).get('gpu',job.get('render_device')), transfer=None,
        **observe_pipeline(job, receipt))
