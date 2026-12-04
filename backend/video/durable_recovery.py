"""Recover detached cloud results after host sleep, reboot, or controller loss."""
import asyncio
import fcntl
import json
import time

from backend.video import store
from backend.video.durable import fetch_result, remote_owned


async def reconcile(job):
    from backend.core.runpod_api import RunpodClient, resolve_api_key
    from backend.core.runpod_identity import pod_name
    from backend.core.runpod_oxdna import CampaignLedger
    from backend.core.runpod_watchdog import parse_utc_deadline
    from backend.video.history import complete
    with (store.directory(job['id'])/'controller.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return job
        client=RunpodClient(resolve_api_key().value)
        try:
            # Retrieval comes BEFORE orphan cleanup, even if the deadline has passed.
            result=await asyncio.to_thread(fetch_result,job)
            cancelled=(store.directory(job['id'])/'cancel').exists()
            if result is None and remote_owned(job) and not cancelled:
                pods=await client.list_pods()
                if any(p.id==job.get('pod_id') for p in pods):
                    return store.update(job['id'],status='rendering',detail='Remote supervisor active; waiting for durable video',error=None)
                # Visibility can lag termination; retry storage reads for a short grace.
                since=job.get('durable_absent_since',time.time())
                if time.time()-since<120:
                    return store.update(job['id'],durable_absent_since=since,detail='Checking persistent storage for the finished video')
            pod_id=job.get('pod_id')
            if pod_id:
                pods=await client.list_pods()
                pod=next((p for p in pods if p.id==pod_id),None)
                if pod:
                    if pod.raw.get('name')!=pod_name('video',job['id']):raise ValueError('Remote pod identity mismatch')
                    await client.terminate_pod(pod_id,reason='durable_video_recovered')
                if any(p.id==pod_id for p in await client.list_pods()):
                    return store.update(job['id'],status='termination_unconfirmed',detail='Video retained; waiting for confirmed pod termination')
                ledger=CampaignLedger(store.directory(job['id'])/'spend.json',cap_usd=job['budget_usd'])
                # Host downtime is not GPU runtime. Without a local observation of
                # deletion, conservatively charge through the armed deadline and
                # label this as an estimate; provider billing remains authoritative.
                closed_at=min(time.time(),parse_utc_deadline(job['deadline']).timestamp())
                ledger.close_pod(pod_id,now=closed_at)
                store.update(job['id'],spent_usd=ledger.spent_usd(),spend_estimated=True)
            if result and result['status']=='completed':
                store.update(job['id'],status='completed',completed_frames=job['frames'],rendered_frames=job['frames'],
                    pod_id=None,provider_absent=True,durable_verified=True,error=None,detail='Video recovered from persistent storage')
                await asyncio.to_thread(complete,job['id'])
            else:
                store.update(job['id'],status='cancelled' if cancelled else 'failed',pod_id=None,provider_absent=True,
                    error=(result or {}).get('error','Remote job ended without a durable final video; downloaded frames remain recoverable'))
            return store.read(job['id'])
        except Exception as exc:
            # Retry later. Never discard remote state because storage/auth is temporarily unavailable.
            return store.update(job['id'],detail='Waiting to retrieve persistent cloud video',
                error=f'Cloud recovery will retry ({type(exc).__name__})')
        finally:await client.aclose()


async def recovery_loop():
    from backend.video.recovery import owner_alive
    while True:
        for path in store.root().glob('*/job.json'):
            try:
                job=json.loads(path.read_text())
                if (job.get('remote_supervisor_ready') and job.get('durable_result') and
                        (job.get('pod_id') or job.get('status')=='retrieval_pending') and not owner_alive(job)):
                    await reconcile(job)
            except (OSError,ValueError):pass
        await asyncio.sleep(15)
