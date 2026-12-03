"""Atomic job receipts and immutable input bundles; no document authoring."""
import fcntl
import json
import hashlib
import os
from pathlib import Path
import re
import time
import uuid


def root():
    return Path(os.environ.get('NADOC_WORKSPACE', str(Path(__file__).resolve().parents[2] / 'workspace'))) / '.video_jobs'


def directory(job_id):
    if not re.fullmatch(r'[a-f0-9]{32}', job_id):
        raise ValueError('Invalid video job identifier')
    return root() / job_id


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    tmp.write_text(json.dumps(data, indent=2))
    os.replace(tmp, path)


def read(job_id):
    return json.loads((directory(job_id) / 'job.json').read_text())


def present(job):
    from backend.core.runpod_oxdna import CampaignLedger
    ledger = directory(job['id'])/'spend.json'
    if ledger.exists():
        job = {**job, 'spent_usd': CampaignLedger(ledger, cap_usd=job['budget_usd']).spent_usd()}
    return job


def update(job_id, **changes):
    # Preparation and rendering may publish independent fields concurrently.
    with (directory(job_id)/'receipt.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        job = read(job_id)
        job.update(changes, updated_at=time.time())
        write(directory(job_id) / 'job.json', job)
        return job



def create(spec, quote, gpu, budget, request_id):
    from backend.video.history import summary
    jd = directory(request_id)
    jd.mkdir(parents=True, exist_ok=False)
    write(jd / 'input.json', spec.model_dump())
    write(jd / 'job.json', {**summary(spec.model_dump()), 'id': request_id, 'name': spec.animation.get('name', 'Video'),
        'input_sha256': hashlib.sha256((jd/'input.json').read_bytes()).hexdigest(),
        'status': 'queued', 'created_at': time.time(), 'fingerprint': spec.fingerprint(),
        'calibration_key': spec.calibration_key(),
        'gpu': gpu, 'budget_usd': budget, 'quoted_rate': quote['rate'],
        'estimate': quote['estimate'], 'frames': spec.frame_count, 'completed_frames': 0,
        'format': spec.format, 'attempts': 0, 'spent_usd': 0, 'error': None})
    return read(request_id)
