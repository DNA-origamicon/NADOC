"""Stdlib-only pod-side video supervisor, armed before installing dependencies.

Follows simulation deadman protections: independent process, exact pod identity,
absolute deadline, separately revocable kill key, repeat DELETE until acknowledged.
Unlike a controller-heartbeat deadman, healthy rendering survives host sleep.
"""
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request
import urllib.error


def deadline(config):
    return datetime.datetime.fromisoformat(config['deadline'].replace('Z','+00:00')).timestamp()


def terminate(config):
    request = urllib.request.Request('https://api.runpod.io/v2/pods/'+config['pod_id'], method='DELETE',
        headers={'Authorization':'Bearer '+config['kill_key'], 'User-Agent':'NADOC-video-supervisor'})
    try:
        with urllib.request.urlopen(request,timeout=20) as response:return 200 <= response.status < 300
    except urllib.error.HTTPError as exc:return exc.code == 404
    except Exception:return False


def terminate_until_confirmed(config):
    while not terminate(config):time.sleep(5)


def storage_client(config):
    import boto3
    from botocore.config import Config
    storage=config['storage'];region=storage['data_center_id']
    return boto3.client('s3',aws_access_key_id=config['s3_access_key'],
        aws_secret_access_key=config['s3_secret_key'],region_name=region,
        endpoint_url=f"https://s3api-{region.lower()}.runpod.io/",
        config=Config(connect_timeout=10,read_timeout=30,retries={'max_attempts':3}))


def publish(config, root, progress):
    storage=config['storage'];bucket=storage['volume_id'];prefix=storage['prefix']
    s3=storage_client(config)
    try:
        result = {k:config[k] for k in ('job_id','pod_id','input_sha256','frames','format')}
        result.update(status=progress.get('status','failed'), finished_at=time.time())
        if result['status'] == 'completed':
            video=root/('video.'+config['format']);key=prefix+'/video.'+config['format']
            with video.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
            if digest != progress.get('video_sha256'):raise ValueError('Worker video checksum mismatch')
            s3.upload_file(str(video),bucket,key)
            check=hashlib.sha256()
            with s3.get_object(Bucket=bucket,Key=key)['Body'] as body:
                while chunk := body.read(1024*1024):check.update(chunk)
            if check.hexdigest()!=digest:raise ValueError('Durable video readback checksum mismatch')
            result.update(video_sha256=digest, bytes=video.stat().st_size, probe=progress.get('probe'))
        else:result['error']='Remote rendering stopped before a verified video was available'
        raw=json.dumps(result).encode();s3.put_object(Bucket=bucket,Key=prefix+'/result.json',Body=raw)
        with s3.get_object(Bucket=bucket,Key=prefix+'/result.json')['Body'] as body:
            if body.read(65537)!=raw:raise ValueError('Durable receipt readback mismatch')
        return result
    finally:s3.close()


def watch(config, parent):
    while time.time()<deadline(config):
        try:os.kill(parent,0)
        except ProcessLookupError:break
        time.sleep(2)
    terminate_until_confirmed(config)


def run(config, root):
    child=None
    try:
        child=subprocess.Popen(['bash','backend/video/bootstrap.sh'],stdout=(root/'worker.log').open('ab'),stderr=subprocess.STDOUT,start_new_session=True)
        while child.poll() is None and time.time()<deadline(config)-120:time.sleep(1)
        if child.poll() is None:
            os.killpg(child.pid,signal.SIGTERM)
            progress={'status':'budget_exceeded'}
        else:
            try:progress=json.loads((root/'progress.json').read_text())
            except (OSError,ValueError):progress={'status':'failed'}
            if child.returncode and progress.get('status')=='completed':progress={'status':'failed'}
        publish_until=min(time.time()+120,deadline(config)-20)
        while time.time()<publish_until:
            try:
                (root/'publication.json').write_text(json.dumps(progress))
                result=subprocess.run(['/workspace/nadoc/.venv/bin/python',__file__,str(root/'.supervisor.json'),'--publish'],
                    timeout=max(1,publish_until-time.time()),check=False)
                if result.returncode:raise RuntimeError('Durable publication failed')
                break
            except Exception as exc:
                # Never log signed URLs, credentials, or exception messages containing them.
                print('Durable publication retry:',type(exc).__name__,flush=True);time.sleep(5)
    finally:
        if child and child.poll() is None:
            try:os.killpg(child.pid,signal.SIGTERM)
            except ProcessLookupError:pass
        terminate_until_confirmed(config)


def main():
    path=Path(sys.argv[1]);config=json.loads(path.read_text());root=path.parent
    if '--publish' in sys.argv:
        try:publish(config,root,json.loads((root/'publication.json').read_text()))
        except Exception as exc:
            print('Durable publication failed:',type(exc).__name__,flush=True);sys.exit(1)
        return
    if '--watch' in sys.argv:
        watch(config,int(sys.argv[-1]));return
    watcher=subprocess.Popen([sys.executable,__file__,str(path),'--watch',str(os.getpid())],start_new_session=True)
    time.sleep(.1)
    if watcher.poll() is not None:raise RuntimeError('Remote deadline watchdog failed')
    ready=root/'supervisor-ready.json';temporary=ready.with_suffix('.tmp')
    temporary.write_text(json.dumps({'pod_id':config['pod_id'],'deadline':config['deadline']}));os.replace(temporary,ready)
    run(config,root)


if __name__=='__main__':main()
