"""Offline video completion: durable data before deletion, exact identity on recovery."""
import asyncio
import hashlib
import io
import json
import time
import uuid
from types import SimpleNamespace
from pathlib import Path
import pytest
from backend.video import store, durable, remote_supervisor as remote
from backend.video.models import VideoSpec


def make_job(tmp_path,monkeypatch):
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    spec=VideoSpec(document={},animation={'keyframes':[{'hold_duration_s':1}]},appearance={},frame_count=3)
    jid=uuid.uuid4().hex;store.create(spec,{'rate':1,'estimate':{}},'gpu',3,jid)
    return store.update(jid,status='rendering',created_at=time.time()-100,remote_supervisor_ready=True,
        pod_id='owned',deadline='2099-01-01T00:00:00Z',
        durable_result={'volume_id':'volume','data_center_id':'EU-RO-1','prefix':'owned/prefix','pod_id':'owned'})


class Storage:
    def __init__(self,objects):self.objects=objects
    def get_object(self,**kwargs):return {'Body':io.BytesIO(self.objects[kwargs['Key']])}
    def download_file(self,bucket,key,path):Path(path).write_bytes(self.objects[key])
    def close(self):pass


def receipt(job,data=b'video'):
    return {'job_id':job['id'],'pod_id':'owned','input_sha256':job['input_sha256'],'frames':3,
            'format':'mp4','status':'completed','video_sha256':hashlib.sha256(data).hexdigest()}


def test_download_requires_matching_identity_and_checksum(tmp_path,monkeypatch):
    job=make_job(tmp_path,monkeypatch);result=receipt(job)
    objects={'owned/prefix/result.json':json.dumps(result).encode(),'owned/prefix/video.mp4':b'video'}
    monkeypatch.setattr(durable,'storage_client',lambda _:Storage(objects))
    assert durable.fetch_result(job)==result
    dest=store.directory(job['id'])/'video.mp4';assert dest.read_bytes()==b'video'
    objects['owned/prefix/video.mp4']=b'corrupt'
    with pytest.raises(ValueError,match='checksum'):durable.fetch_result(job)
    assert dest.read_bytes()==b'video' and not dest.with_suffix('.mp4.tmp').exists()
    objects['owned/prefix/result.json']=json.dumps({**result,'pod_id':'other'}).encode()
    with pytest.raises(ValueError,match='frozen'):durable.fetch_result(job)


def test_publication_reads_video_back_before_committing_receipt(tmp_path,monkeypatch):
    data=b'video';(tmp_path/'video.mp4').write_bytes(data);events=[];objects={}
    config={'job_id':'job','pod_id':'owned','input_sha256':'sha','frames':3,'format':'mp4',
            'storage':{'volume_id':'bucket','prefix':'prefix'}}
    class S3:
        corrupt=False
        def upload_file(self,path,bucket,key):objects[key]=Path(path).read_bytes();events.append(('put',key))
        def put_object(self,**kw):objects[kw['Key']]=kw['Body'];events.append(('put',kw['Key']))
        def get_object(self,**kw):
            events.append(('get',kw['Key']))
            return {'Body':io.BytesIO(b'bad' if self.corrupt else objects[kw['Key']])}
        def close(self):pass
    sdk=S3();monkeypatch.setattr(remote,'storage_client',lambda _:sdk)
    result=remote.publish(config,tmp_path,{'status':'completed','video_sha256':hashlib.sha256(data).hexdigest()})
    assert result['status']=='completed'
    assert events==[('put','prefix/video.mp4'),('get','prefix/video.mp4'),('put','prefix/result.json'),('get','prefix/result.json')]
    events.clear();sdk.corrupt=True
    with pytest.raises(ValueError,match='readback'):remote.publish(config,tmp_path,{'status':'completed','video_sha256':hashlib.sha256(data).hexdigest()})
    assert events==[('put','prefix/video.mp4'),('get','prefix/video.mp4')]


def test_deadline_guard_deletes_only_its_pod_and_retries(monkeypatch):
    from urllib.error import HTTPError
    seen=[]
    def urlopen(req,timeout):
        seen.append((req.full_url,req.get_method()))
        if len(seen)==1:raise OSError('network unavailable')
        raise HTTPError(req.full_url,404,'gone',{},None)
    monkeypatch.setattr(remote.urllib.request,'urlopen',urlopen)
    monkeypatch.setattr(remote.time,'sleep',lambda _:None)
    remote.terminate_until_confirmed({'pod_id':'owned','kill_key':'secret'})
    assert seen==[('https://api.runpod.io/v2/pods/owned','DELETE')]*2


@pytest.mark.parametrize('finished,cancel',[(True,False),(False,False),(False,True)])
def test_reconnect_retrieves_before_cleanup_or_leaves_healthy_worker(tmp_path,monkeypatch,finished,cancel):
    from backend.video import durable_recovery,history
    from backend.core import runpod_api
    from backend.core.runpod_identity import pod_name
    job=make_job(tmp_path,monkeypatch);events=[];present=True
    def fetch(j):events.append('fetch');return receipt(j) if finished else None
    monkeypatch.setattr(durable_recovery,'fetch_result',fetch)
    monkeypatch.setattr(history,'complete',lambda jid:events.append('publish'))
    class Client:
        def __init__(self,*a,**k):pass
        async def list_pods(self):return [SimpleNamespace(id='owned',raw={'name':pod_name('video',job['id'])})] if present else []
        async def terminate_pod(self,*a,**k):
            nonlocal present
            events.append('terminate');present=False
        async def aclose(self):pass
    monkeypatch.setattr(runpod_api,'RunpodClient',Client)
    if cancel:(store.directory(job['id'])/'cancel').touch()
    result=asyncio.run(durable_recovery.reconcile(job))
    if finished:
        assert events==['fetch','terminate','publish'];assert result['status']=='completed'
    elif cancel:
        assert events==['fetch','terminate'];assert result['status']=='cancelled'
    else:
        assert events==['fetch'];assert result['status']=='rendering' and result['pod_id']=='owned'


def test_remote_claim_requires_confirmed_handoff_and_live_deadline(tmp_path,monkeypatch):
    job=make_job(tmp_path,monkeypatch)
    assert durable.remote_owned(job)
    assert not durable.remote_owned({**job,'remote_supervisor_ready':False})
    assert not durable.remote_owned({**job,'deadline':'2000-01-01T00:00:00Z'})


def test_remote_guard_fires_when_supervisor_disappears(monkeypatch):
    deleted=[]
    monkeypatch.setattr(remote,'deadline',lambda _:100)
    monkeypatch.setattr(remote.time,'time',lambda:1)
    def gone(*_):raise ProcessLookupError()
    monkeypatch.setattr(remote.os,'kill',gone)
    monkeypatch.setattr(remote,'terminate_until_confirmed',lambda cfg:deleted.append(cfg['pod_id']))
    remote.watch({'pod_id':'owned'},123)
    assert deleted==['owned']


def test_publication_failure_is_bounded_and_still_terminates(tmp_path,monkeypatch):
    clock=[0];deleted=[]
    monkeypatch.setattr(remote.time,'time',lambda:clock[0])
    monkeypatch.setattr(remote.time,'sleep',lambda seconds:clock.__setitem__(0,clock[0]+seconds))
    monkeypatch.setattr(remote,'deadline',lambda _:1000)
    monkeypatch.setattr(remote.subprocess,'Popen',lambda *a,**k:SimpleNamespace(poll=lambda:0,returncode=1))
    monkeypatch.setattr(remote.subprocess,'run',lambda *a,**k:SimpleNamespace(returncode=1))
    monkeypatch.setattr(remote,'terminate_until_confirmed',lambda cfg:deleted.append(cfg['pod_id']))
    remote.run({'pod_id':'owned'},tmp_path)
    assert deleted==['owned'] and clock[0]<=125


def test_storage_outage_keeps_recovery_retryable(tmp_path,monkeypatch):
    from backend.video import durable_recovery
    from backend.core import runpod_api
    job=make_job(tmp_path,monkeypatch)
    def unavailable(_):raise OSError('temporary storage outage')
    monkeypatch.setattr(durable_recovery,'fetch_result',unavailable)
    class Client:
        def __init__(self,*a,**k):pass
        async def aclose(self):pass
    monkeypatch.setattr(runpod_api,'RunpodClient',Client)
    result=asyncio.run(durable_recovery.reconcile(job))
    assert result['pod_id']=='owned' and result['status']=='rendering'
    assert 'retry' in result['error']


def test_startup_loop_recovers_pending_results_without_ui_polling(tmp_path,monkeypatch):
    from backend.video import durable_recovery,recovery
    job=make_job(tmp_path,monkeypatch)
    store.update(job['id'],pod_id=None,status='retrieval_pending')
    seen=[]
    async def recover(j):seen.append(j['id'])
    async def stop(_):raise asyncio.CancelledError()
    monkeypatch.setattr(recovery,'owner_alive',lambda _:False)
    monkeypatch.setattr(durable_recovery,'reconcile',recover)
    monkeypatch.setattr(durable_recovery.asyncio,'sleep',stop)
    with pytest.raises(asyncio.CancelledError):asyncio.run(durable_recovery.recovery_loop())
    assert seen==[job['id']]
