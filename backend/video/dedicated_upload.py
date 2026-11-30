"""Serialize graphics preparation against cancel/start; no running-worker lock."""
from contextlib import contextmanager
import fcntl
import shutil
import time
from backend.video import store


@contextmanager
def preparation_lock(job_id):
    with (store.directory(job_id)/'preparation.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        yield


def cancel_preparation(job_id,*,error=None):
    with preparation_lock(job_id):
        job=store.read(job_id)
        if job['status'] in ('completed','cancelled','failed'):return
        if error and time.time()-job.get('updated_at',job['created_at'])<=600:return
        jd=store.directory(job_id);(jd/'cancel').touch()
        if job.get('package_ready'):return
        store.update(job_id,status='failed' if error else 'cancelled',
                     detail='Graphics preparation stopped',error=error)
        shutil.rmtree(jd/'package',ignore_errors=True)
        for partial in jd.glob('upload-*'):partial.unlink(missing_ok=True)
