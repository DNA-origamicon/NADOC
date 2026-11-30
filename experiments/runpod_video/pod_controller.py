"""Bounded attended pilot lease; exact-pod watchdog and verified teardown.

Creates ONE pod, stages the allowlisted renderer bundle, starts its service and
keeps an SSH tunnel alive until the finish sentinel or deadline. No auto-retry.
"""
import argparse
import asyncio
import json
import os
from pathlib import Path
import tarfile
import time

from backend.core.runpod_api import RunpodClient, build_create_payload, resolve_api_key, ssh_endpoint, termination_deadline
from backend.core.runpod_conn import RunpodConnection
from backend.core.runpod_oxdna import CampaignLedger
from backend.core.runpod_preflight import fetch_gpu_stock
from backend.core.runpod_watchdog import start_watchdog_service


async def main(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    key = resolve_api_key().value
    if not key:
        raise RuntimeError('RunPod credential unavailable')
    quote = (await fetch_gpu_stock(key)).get(args.gpu, {})
    rate = quote.get('on_demand')
    if quote.get('stock') not in ('High', 'Medium', 'Low') or not rate or rate > 1:
        raise RuntimeError('Selected GPU unavailable or above $1/hour pilot limit')
    ledger_path = root.parent / 'video-campaign-ledger.json'
    ledger = CampaignLedger(ledger_path, cap_usd=3)
    if ledger.open_pod_ids():
        raise RuntimeError('Campaign already has an open pod')
    # Include a conservative disk allowance and limit this attended lease to 90m.
    lifetime = min(5400, int(max(0, ledger.remaining_usd()-.05) / 1.05 * 3600))
    if lifetime < 900:
        raise RuntimeError('Campaign remainder insufficient for a bounded setup attempt')
    ledger.authorize(1.05, lifetime)
    archive = root / 'renderer.tar.gz'
    with tarfile.open(archive, 'w:gz') as tar:
        for file in args.bundle.resolve().rglob('*'):
            if file.is_file():
                tar.add(file, arcname=file.relative_to(args.bundle.resolve()))
    payload = build_create_payload(name='nadoc-video-pilot', gpu_type_ids=[args.gpu],
        network_volume_id=None, cloud_type='SECURE', container_disk_gb=60,
        env={'PUBLIC_KEY': (Path.home()/'.ssh/id_ed25519.pub').read_text().strip(),
             'NVIDIA_DRIVER_CAPABILITIES': 'all'}, terminate_after=termination_deadline(lifetime))
    payload.update(minMemoryInGb=32, minVcpuCount=8)
    client = RunpodClient(key, audit_dir=root)
    state = {'quote':quote, 'budget_usd':3, 'maximum_seconds':lifetime, 'started_at':time.time()}
    def save():
        (root/'state.json').write_text(json.dumps(state,indent=2))
    def created(pod):
        state.update(pod_id=pod.id, actual_rate=pod.cost_per_hr)
        actual = float(pod.cost_per_hr or rate)
        ledger.open_pod(pod.id, actual+.05, note='Video pilot including conservative disk allowance')
        save()
        ledger.authorize(0, 0)
        if actual > 1:
            raise RuntimeError('Actual GPU quote exceeds pilot rate limit')
        state['watchdog'] = start_watchdog_service(pod_id=pod.id,owner_pid=os.getpid(),
            deadline=payload['terminateAfter'],audit_dir=root,campaign_ledger=ledger_path,
            campaign_cap_usd=3,poll_seconds=15)
        save()
    save()
    try:
        async with client.pod(payload,on_created=created,wait_timeout_s=600) as pod:
            host, port = ssh_endpoint(pod)
            conn = RunpodConnection(host=host,port=port,pod_id=pod.id,
                client_keys=[str(Path.home()/'.ssh/id_ed25519')])
            await conn.connect()
            try:
                public = conn._require().get_server_host_key().export_public_key('openssh').decode().strip()
                (root/'known_hosts').write_text(f'[{host}]:{port} {public}\n')
                state.update(host=host,port=port,ssh_ready_at=time.time());save()
                await asyncio.wait_for(conn.sftp_put(str(archive),'/workspace/video-renderer.tar.gz'),300)
                result = await conn.run('mkdir -p /workspace/nadoc-video && tar -xzf /workspace/video-renderer.tar.gz -C /workspace/nadoc-video && cd /workspace/nadoc-video && (nohup bash experiments/runpod_video/bootstrap.sh > /workspace/video-bootstrap.log 2>&1 < /dev/null &)' ,timeout=30)
                if result.rc:
                    raise RuntimeError(result.stderr)
                listener = await conn._require().forward_local_port('127.0.0.1',8010,'127.0.0.1',8010)
                state.update(tunnel='http://127.0.0.1:8010',status='staged');save()
                print(json.dumps({'status':'staged','pod_id':pod.id,'state':str(root/'state.json')}),flush=True)
                deadline = time.monotonic()+max(0,lifetime-(time.time()-state['started_at']))
                while not (root/'finish').exists() and time.monotonic()<deadline:
                    if not conn.is_connected():
                        raise RuntimeError('Lost SSH connection')
                    await asyncio.sleep(2)
                listener.close()
            finally:
                await conn.close()
    finally:
        if state.get('pod_id'):
            # Do not mark billing closed unless provider confirms exact pod absent.
            for _ in range(3):
                await client.terminate_pod(state['pod_id'],reason='video_pilot_complete')
                if not any(p.id==state['pod_id'] for p in await client.list_pods()):
                    state['provider_absent']=True
                    ledger.close_pod(state['pod_id'])
                    break
                await asyncio.sleep(3)
            state.update(ended_at=time.time(),estimated_campaign_usd=ledger.spent_usd())
        save()
        await client.aclose()
        if state.get('pod_id') and not state.get('provider_absent'):
            raise RuntimeError('Exact pod absence not confirmed; independent watchdog remains active')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--gpu',default='NVIDIA GeForce RTX 4090')
    args=parser.parse_args()
    asyncio.run(main(args))
