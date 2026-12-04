"""Detached cloud video owner: exact-pod watchdog, checkpoints, bounded teardown."""
import asyncio
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
import psutil

from backend.video import store
from backend.video.provisioning import VideoRunpodClient
from backend.video.progress import stage, transfer, observe
from backend.video.models import VideoSpec
from backend.video.package import bundle
from backend.core.runpod_api import build_create_payload, resolve_api_key, ssh_endpoint, termination_deadline
from backend.core.runpod_conn import RunpodConnection
from backend.core.runpod_identity import pod_name
from backend.core.runpod_preflight import fetch_gpu_stock, fetch_balance
from backend.core.runpod_oxdna import CampaignLedger
from backend.core.runpod_watchdog import start_watchdog_service, process_start_ticks, parse_utc_deadline


class BudgetStop(Exception):
    pass


async def worker_snapshot(conn):
    # An exit marker is written AFTER the worker's final atomic progress receipt.
    # Read it first so the pair can never contain an exit with older progress.
    exited = await conn.run('test ! -f /workspace/video-job/exit || cat /workspace/video-job/exit', timeout=20)
    result = await conn.run('test ! -f /workspace/video-job/progress.json || cat /workspace/video-job/progress.json', timeout=20)
    return (json.loads(result.stdout) if result.stdout.strip() else {}), exited.stdout.strip()


async def retain_worker_log(conn, directory):
    """Best-effort diagnostics before teardown; never obscure the render failure."""
    try:
        log = await conn.run('tail -c 16000 /workspace/video-job/worker.log', timeout=10)
        (directory/'worker-tail.log').write_text(log.stdout)
    except Exception as exc:
        (directory/'worker-log-error.txt').write_text(str(exc))


async def run(job_id):
    jd = store.directory(job_id)
    job = store.read(job_id)
    spec = VideoSpec.model_validate_json((jd/'input.json').read_text())
    client = VideoRunpodClient(resolve_api_key().value, audit_dir=jd/'audit',
        waiting=lambda detail: stage(job_id, 'preparing', detail))
    ledger = CampaignLedger(jd/'spend.json', cap_usd=job['budget_usd'])
    conn = None
    pod_id = None
    succeeded = False
    budget_stopped = False
    store.update(job_id, status='preparing', execution_target='runpod', remote_supervisor_ready=False, stage_started_at=time.time(), detail='Preparing frozen rendering runtime', error=None, owner_pid=os.getpid(), owner_created_at=psutil.Process().create_time(), owner_start_ticks=process_start_ticks(os.getpid()), attempts=job['attempts']+1)

    async def work():
        nonlocal conn, pod_id, succeeded
        if job.get('input_sha256') and hashlib.sha256((jd/'input.json').read_bytes()).hexdigest() != job['input_sha256']:
            raise ValueError('Frozen export inputs changed; create a new reviewed job')
        quote = (await fetch_gpu_stock(resolve_api_key().value)).get(job['gpu'], {})
        rate = float(quote.get('on_demand') or 0)
        if rate <= 0 or rate > job['quoted_rate'] or quote.get('stock') not in ('High', 'Medium', 'Low'):
            raise ValueError('GPU capacity or price changed. Refresh resources; no pod was rented')
        balance = await fetch_balance(resolve_api_key().value)
        if not balance.get('available') or balance.get('balance', 0) < ledger.remaining_usd():
            raise ValueError('Account balance no longer covers the remaining cap; no pod was rented')
        disk_gb = max(60, math.ceil(job['estimate']['storage_bytes']/1e9)+20)
        if disk_gb > 500:
            raise ValueError('This export exceeds the 500 GB worker disk limit; shorten the frame range')
        disk_rate = max(.05, disk_gb*.00025)
        lifetime = min(86400, int((ledger.remaining_usd()/(rate+disk_rate))*3600)-60)
        if lifetime < 360:
            raise ValueError('Remaining budget cannot cover startup and shutdown')
        ledger.authorize(rate+disk_rate, lifetime+60)
        archive = jd/'runtime.tar.gz'
        if job.get('runtime_sha256'):
            if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest() != job['runtime_sha256']:
                raise ValueError('Frozen rendering runtime is missing or changed; create a new reviewed export')
        else:
            await asyncio.to_thread(bundle, archive)
            store.update(job_id, runtime_sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
        dependencies = jd/'trajectory.tar.gz'
        if any(k.get('trajectory_job_id') for k in spec.animation['keyframes']):
            from backend.video.compact_trajectory import build, digest
            frozen = job.get('trajectory_package')
            if frozen:
                if not dependencies.is_file() or digest(dependencies) != frozen['sha256']:
                    raise ValueError('Frozen trajectory package is missing or changed')
            else:
                stage(job_id, 'preparing', 'Extracting compact trajectory coordinates')
                frozen = await asyncio.to_thread(build, spec, store.root().parent, dependencies)
                store.update(job_id, trajectory_package=frozen)
            disk_gb = max(disk_gb, math.ceil((job['estimate']['storage_bytes'] + frozen.get('expanded_bytes', frozen['bytes'])) / 1e9) + 20)
            if disk_gb > 500:
                raise ValueError('Video and trajectory dependencies exceed the 500 GB worker disk limit')
            disk_rate = max(.05, disk_gb * .00025)
            lifetime = min(86400, int(ledger.remaining_usd() / (rate + disk_rate) * 3600) - 60)
            if lifetime < 360:
                raise ValueError('Remaining budget cannot cover startup and shutdown')
            ledger.authorize(rate + disk_rate, lifetime + 60)
        payload = build_create_payload(name=pod_name('video', job_id), gpu_type_ids=[job['gpu']], network_volume_id=None,
            cloud_type='SECURE', container_disk_gb=disk_gb, terminate_after=termination_deadline(lifetime),
            env={'PUBLIC_KEY': (Path.home()/'.ssh/id_ed25519.pub').read_text().strip(), 'NVIDIA_DRIVER_CAPABILITIES':'all'})
        payload.update(minMemoryInGb=32, minVcpuCount=16)
        def created(pod):
            nonlocal pod_id
            pod_id = pod.id
            actual = float(pod.cost_per_hr or rate)
            ledger.open_pod(pod.id, actual+disk_rate, note='Cloud video including disk allowance')
            store.update(job_id, pod_id=pod.id, provider_absent=False, status='provisioning', rate_usd_per_hour=actual,
                         deadline=payload['terminateAfter'])
            start_watchdog_service(pod_id=pod.id, owner_pid=os.getpid(), deadline=payload['terminateAfter'],
                audit_dir=jd/'watchdog', campaign_ledger=ledger.path, campaign_cap_usd=job['budget_usd'], poll_seconds=15,
                **({'remote_owner_record':jd/'job.json'} if job.get('durable_storage') else {}))
            if actual > job['quoted_rate']:
                raise ValueError('Provider price exceeds accepted quote')
        async with client.pod(payload, on_created=created, wait_timeout_s=600) as pod:
            host, port = ssh_endpoint(pod)
            conn = RunpodConnection(host=host, port=port, pod_id=pod.id, client_keys=[str(Path.home()/'.ssh/id_ed25519')])
            await conn.connect()
            stage(job_id, 'uploading', 'Uploading runtime and frozen inputs')
            await asyncio.wait_for(conn.sftp_put(str(archive), '/workspace/runtime.tar.gz', on_progress=transfer(job_id,'uploading','Uploading runtime')), 300)
            await asyncio.wait_for(conn.sftp_put(str(jd/'input.json'), '/workspace/video-job/input.json', on_progress=transfer(job_id,'uploading','Uploading scene inputs')), 120)
            if dependencies.is_file():
                await asyncio.wait_for(conn.sftp_put(str(dependencies), '/workspace/video-job/trajectory.tar.gz', on_progress=transfer(job_id,'uploading','Uploading compact trajectory')), 600)
            store.write(jd/'control.json', {'stop_at':parse_utc_deadline(payload['terminateAfter']).timestamp()-90})
            await conn.sftp_put(str(jd/'control.json'), '/workspace/video-job/control.json')
            for frame in sorted((jd/'frames').glob('*.png')):
                await asyncio.wait_for(conn.sftp_put(str(frame), '/workspace/video-job/frames/'+frame.name, on_progress=transfer(job_id,'uploading','Uploading saved frame '+frame.name)), 90)
            stage(job_id,'extracting','Unpacking rendering runtime',transfer=None)
            result = await conn.run('mkdir -p /workspace/nadoc && tar --no-same-owner -xzf /workspace/runtime.tar.gz -C /workspace/nadoc', timeout=120)
            if result.rc:
                raise RuntimeError('Runtime extraction failed')
            stage(job_id, 'installing', 'Installing rendering dependencies')
            command = "cd /workspace/nadoc && (nohup bash -c 'bash backend/video/bootstrap.sh > /workspace/video-job/worker.log 2>&1; echo $? > /workspace/video-job/exit' < /dev/null > /dev/null 2>&1 &)"
            if job.get('durable_storage'):
                from backend.video.durable import arm
                await arm(conn, store.read(job_id), resolve_api_key().value)
            else:
                result = await conn.run(command, timeout=30)
                if result.rc:
                    raise RuntimeError('Worker launch failed')
            downloaded = len(list((jd/'frames').glob('*.png')))
            durable_absent_since = None
            while True:
                if job.get('durable_storage'):
                    from backend.video.durable import fetch_result
                    try:remote = await asyncio.to_thread(fetch_result, store.read(job_id))
                    except Exception:
                        remote = None  # Reconnect/retry; the pod has its own deadline.
                    if remote:
                        if remote['status'] != 'completed':raise RuntimeError(remote.get('error','Remote video failed'))
                        store.update(job_id, completed_frames=spec.frame_count, durable_verified=True,
                                     progress={**remote,'completed_frames':spec.frame_count})
                        succeeded = True
                        break
                    try:progress, exited = await worker_snapshot(conn)
                    except Exception:
                        progress, exited = {}, ''
                        try:
                            if all(p.id != pod_id for p in await client.list_pods()):
                                durable_absent_since = durable_absent_since or time.time()
                        except Exception:pass
                        if durable_absent_since and time.time()-durable_absent_since > 120:
                            raise RuntimeError('Pod terminated; durable video retrieval will retry on reconnect')
                else:
                    progress, exited = await worker_snapshot(conn)
                count = progress.get('completed_frames', 0)
                if not isinstance(count, int) or not 0 <= count <= spec.frame_count:
                    raise RuntimeError('Invalid remote progress receipt')
                for i in range(downloaded, count):
                    name = f'{i:06d}.png'
                    dest = jd/'frames'/name
                    try:
                        await asyncio.wait_for(conn.sftp_get('/workspace/video-job/frames/'+name, str(dest)+'.tmp', on_progress=transfer(job_id,'checkpointing','Downloading completed frame '+str(i+1))), 90)
                    except Exception:
                        if job.get('durable_storage'):break
                        raise
                    # A partially transferred frame is never a checkpoint.
                    from PIL import Image
                    with Image.open(str(dest)+'.tmp') as image:
                        image.verify()
                    os.replace(str(dest)+'.tmp', dest)
                    downloaded += 1
                    store.update(job_id, completed_frames=downloaded)
                if progress:
                    observe(job_id, progress)
                    store.update(job_id, spent_usd=ledger.spent_usd())
                if job.get('durable_storage'):
                    await asyncio.sleep(3)
                    continue  # Only the verified durable receipt declares completion.
                if progress.get('status') == 'budget_exceeded':
                    raise BudgetStop('Budget reserve reached. Finish locally using downloaded checkpoints.')
                if progress.get('status') == 'failed':
                    await retain_worker_log(conn, jd)
                    raise RuntimeError(progress.get('error', 'Remote worker failed'))
                if progress.get('status') == 'completed':
                    await asyncio.wait_for(conn.sftp_get(f'/workspace/video-job/video.{spec.format}', str(jd/f'video.{spec.format}.tmp'), on_progress=transfer(job_id,'downloading','Downloading final video')), 180)
                    stage(job_id,'verifying','Verifying downloaded video checksum',transfer=None)
                    with (jd/f'video.{spec.format}.tmp').open('rb') as video:
                        if hashlib.file_digest(video, 'sha256').hexdigest() != progress.get('video_sha256'):
                            raise RuntimeError('Downloaded video checksum mismatch')
                    os.replace(jd/f'video.{spec.format}.tmp', jd/f'video.{spec.format}')
                    succeeded = True
                    break
                if exited:
                    await retain_worker_log(conn, jd)
                    raise RuntimeError('Remote setup/render process exited; see worker-tail.log')
                await asyncio.sleep(3)
    task = asyncio.create_task(work())
    try:
        while not task.done():
            if pod_id and ledger.remaining_usd() <= (store.read(job_id).get('rate_usd_per_hour', job['quoted_rate'])+.05)*90/3600:
                task.cancel()
                raise BudgetStop('Budget reserve reached. Completed local frames are safe; finish locally.')
            if (jd/'cancel').exists():
                task.cancel()
                raise asyncio.CancelledError()
            await asyncio.sleep(1)
        await task
    except BudgetStop as exc:
        budget_stopped = True
        store.update(job_id, error=str(exc))
    except asyncio.CancelledError:
        store.update(job_id, status='cancelling', error='Cancelled by user')
    except Exception as exc:
        store.update(job_id, status='failed', error=str(exc))
    finally:
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        stage(job_id,'stopping','Stopping worker and confirming pod termination',transfer=None)
        if conn:
            await conn.close()
        absent = pod_id is None
        if pod_id:
            for _ in range(3):
                try:
                    await client.terminate_pod(pod_id, reason='video_job_teardown')
                    absent = not any(p.id == pod_id for p in await client.list_pods())
                    if absent:
                        ledger.close_pod(pod_id)
                        break
                except Exception as exc:
                    store.update(job_id, error=f'Pod teardown not confirmed: {exc}')
                await asyncio.sleep(2)
        if absent:
            status = 'completed' if succeeded else 'budget_exceeded' if budget_stopped else 'cancelled' if (jd/'cancel').exists() else 'failed'
            if not succeeded and job.get('durable_storage') and store.read(job_id).get('remote_supervisor_ready') and not (jd/'cancel').exists():
                status = 'retrieval_pending'
            store.update(job_id, status=status, pod_id=None, provider_absent=True, spent_usd=ledger.spent_usd())
            if succeeded:
                store.update(job_id, error=None)
                from backend.video.history import complete
                await asyncio.to_thread(complete,job_id)
                # The verified final video replaces intermediate recovery images.
                for frame in (jd/'frames').glob('*.png'):
                    frame.unlink()
        else:
            store.update(job_id, status='termination_unconfirmed', error='Independent watchdog remains active; do not resume')
        await client.aclose()
        if succeeded:
            (jd/'runtime.tar.gz').unlink(missing_ok=True)


def main():
    job_id = sys.argv[1]
    with (store.directory(job_id)/'controller.lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        if '--local' in sys.argv:
            from backend.video.local import run as run_local
            asyncio.run(run_local(job_id))
        else:
            asyncio.run(run(job_id))


if __name__ == '__main__':
    main()
