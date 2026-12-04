"""A live detached video owner must survive API reload and simulation reaping."""
import json
from pathlib import Path
import psutil


def owner_alive(job):
    try:
        p = psutil.Process(job['owner_pid'])
        if job.get('owner_start_ticks') is not None:
            from backend.core.runpod_watchdog import process_start_ticks
            return process_start_ticks(p.pid) == job['owner_start_ticks'] and p.status() != psutil.STATUS_ZOMBIE
        return p.is_running() and abs(p.create_time()-job['owner_created_at']) < .1 and p.status() != psutil.STATUS_ZOMBIE
    except (KeyError, psutil.Error):
        return False


def claimed_pods(workspace):
    if not workspace:
        return set()
    claimed = set()
    for p in (Path(workspace)/'.video_jobs').glob('*/job.json'):
        try:
            job = json.loads(p.read_text())
            from backend.video.durable import remote_owned
            if job.get('pod_id') and (owner_alive(job) or remote_owned(job)):
                claimed.add(job['pod_id'])
        except (OSError, ValueError):
            continue
    return claimed


async def reconcile(job):
    """A dead owner never licenses another rental until its exact pod is absent."""
    import time
    from backend.video import store
    from backend.core.runpod_api import RunpodClient, resolve_api_key
    from backend.core.runpod_identity import pod_name
    from backend.core.runpod_oxdna import CampaignLedger
    if job.get('source')=='dedicated':
        if job['status'] in ('completed','failed','cancelled'):return job
        if job['status']=='preparing':
            if time.time()-job.get('updated_at',job['created_at'])>600:
                from backend.video.dedicated_upload import cancel_preparation
                cancel_preparation(job['id'],error='Graphics preparation disconnected; start a new render')
                return store.read(job['id'])
            return job
        if owner_alive(job) or time.time()-job.get('launch_requested_at',job['created_at'])<30:return job
        return store.update(job['id'],status='failed',error='Native worker interrupted; completed frames can be resumed locally')
    if job.get('source') == 'browser':
        if job['status'] not in ('completed','failed','cancelled') and time.time()-job.get('updated_at',job['created_at']) > 600:
            return store.update(job['id'],status='failed',error='Browser render disconnected before completion')
        return job
    if job['status'] in ('completed', 'failed', 'cancelled', 'budget_exceeded') and not job.get('pod_id'):
        return job
    if owner_alive(job) or time.time()-max(job['created_at'], job.get('launch_requested_at', 0)) < 30:
        return job
    if job.get('remote_supervisor_ready') and job.get('durable_result'):
        from backend.video.durable_recovery import reconcile as recover_durable
        return await recover_durable(job)
    pod_id = job.get('pod_id')
    if pod_id:
        client = RunpodClient(resolve_api_key().value, audit_dir=store.directory(job['id'])/'audit')
        try:
            pod = next((p for p in await client.list_pods() if p.id == pod_id), None)
            if pod:
                if pod.raw.get('name') != pod_name('video', job['id']):
                    return store.update(job['id'], status='termination_unconfirmed', error='Provider identity does not match this video job')
                await client.terminate_pod(pod_id, reason='video_owner_lost')
            if any(p.id == pod_id for p in await client.list_pods()):
                return store.update(job['id'], status='termination_unconfirmed', error='Pod removal not confirmed')
            ledger = CampaignLedger(store.directory(job['id'])/'spend.json', cap_usd=job['budget_usd'])
            ledger.close_pod(pod_id)
            job['spent_usd'] = ledger.spent_usd()
        except Exception as exc:
            return store.update(job['id'], status='termination_unconfirmed', error=str(exc))
        finally:
            await client.aclose()
    interrupted = ('Local render interrupted. Retry continues from the prepared graphics or saved frames.'
                   if job.get('source') == 'backend' else
                   'Video controller interrupted. Saved frames can be finished locally or resumed on RunPod within the original cap.')
    return store.update(job['id'], status='cancelled' if (store.directory(job['id'])/'cancel').exists() else 'failed',
                        error=interrupted,
                        pod_id=None, provider_absent=True, spent_usd=job.get('spent_usd', 0))
