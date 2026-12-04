import json
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from backend.api import routes_video_jobs as routes
from backend.video.models import VideoSpec, estimate
from backend.video import store


def spec():
    return VideoSpec(document={'name':'test'}, animation={'name':'camera', 'keyframes':[{'hold_duration_s':1}]},
                     appearance={'pathTraceSamples':16}, frame_count=3)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    monkeypatch.setattr(routes,'credential',lambda:'test')
    from backend.video import durable
    async def storage(_client):return {'volume_id':'test-volume','data_center_id':'test-dc'}
    monkeypatch.setattr(durable,'available_storage',storage)
    async def resources(s):
        return {'ok':True,'gpus':[{'key':'gpu','rate':.89,'available':True,'estimate':estimate(s,.89,'gpu')}],
                'balance':{'balance':10},'storage_free_bytes':10**12}
    monkeypatch.setattr(routes,'resources',resources)
    launches=[]
    monkeypatch.setattr(routes,'launch',lambda job: launches.append(job))
    app=FastAPI();app.include_router(routes.router)
    with TestClient(app) as client:
        yield client,launches


def test_review_never_launches_submit_idempotent_and_cancel(client):
    c,launches=client
    preview=c.post('/video-jobs/preview',json=spec().model_dump()).json()
    assert launches==[]
    body={'quote_id':preview['quote_id'],'request_id':uuid.uuid4().hex,'gpu':'gpu','budget_usd':1}
    response=c.post('/video-jobs',json=body)
    assert response.status_code==200,response.text
    assert c.post('/video-jobs',json=body).status_code==200
    assert launches==[body['request_id']]
    assert c.post(f"/video-jobs/{body['request_id']}/cancel").status_code==200
    assert (store.directory(body['request_id'])/'cancel').exists()
    assert c.get(f"/video-jobs/{body['request_id']}/download").status_code==409
    assert json.loads((store.directory(body['request_id'])/'input.json').read_text())==spec().model_dump()


def test_budget_and_expired_quotes_never_launch(client):
    c,launches=client
    preview=c.post('/video-jobs/preview',json=spec().model_dump()).json()
    body={'quote_id':preview['quote_id'],'request_id':uuid.uuid4().hex,'gpu':'gpu','budget_usd':.001}
    assert c.post('/video-jobs',json=body).status_code==409
    path=store.root()/'quotes'/f"{preview['quote_id']}.json"
    data=json.loads(path.read_text());data['created_at']=0;path.write_text(json.dumps(data))
    body['budget_usd']=1
    assert c.post('/video-jobs',json=body).status_code==409
    assert not launches


def test_ranges_dependencies_and_estimate():
    s=spec()
    with pytest.raises(ValueError,match='range'):
        VideoSpec.model_validate({**s.model_dump(),'frame_count':31})
    with pytest.raises(ValueError,match='trajectory'):
        VideoSpec.model_validate({**s.model_dump(),'animation':{'keyframes':[{'trajectory_job_id':'x'}]}})
    first=estimate(s,.89,'4090');measured=estimate(s,.89,'4090',2)
    assert first['calibrated'] is False
    assert measured['calibrated'] is True
    assert measured['cost']<first['cost']
    assert estimate(VideoSpec.model_validate({**s.model_dump(),'frame_count':6}),.89,'4090')['cost']>first['cost']
    with pytest.raises(ValueError):store.directory('../outside')


def test_resume_requires_confirmed_termination_and_budget(client):
    c,launches=client
    row={'rate':.89,'estimate':estimate(spec(),.89,'gpu')};jid=uuid.uuid4().hex
    store.create(spec(),row,'gpu',1,jid)
    store.update(jid,status='failed',pod_id='owned')
    assert c.post(f'/video-jobs/{jid}/resume').status_code==409
    store.update(jid,pod_id=None,spent_usd=1)
    assert c.post(f'/video-jobs/{jid}/resume').status_code==409
    store.update(jid,spent_usd=.2)
    assert c.post(f'/video-jobs/{jid}/resume').status_code==200
    assert store.read(jid)['durable_storage']['volume_id']=='test-volume'
    assert launches==[jid]


def test_live_video_owner_is_claimed_across_api_restart(tmp_path,monkeypatch):
    import os
    import psutil
    from backend.video.recovery import claimed_pods
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    jid=uuid.uuid4().hex
    store.create(spec(),{'rate':.89,'estimate':estimate(spec(),.89,'gpu')},'gpu',1,jid)
    store.update(jid,pod_id='video-pod',owner_pid=os.getpid(),owner_created_at=psutil.Process().create_time())
    assert claimed_pods(tmp_path)=={'video-pod'}
    store.update(jid,owner_created_at=0)
    assert claimed_pods(tmp_path)==set()


def test_watchdog_start_failure_still_terminates_pod(tmp_path,monkeypatch):
    import asyncio
    from contextlib import asynccontextmanager
    from types import SimpleNamespace
    from backend.video import controller
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    home=tmp_path/'home';(home/'.ssh').mkdir(parents=True);(home/'.ssh/id_ed25519.pub').write_text('public')
    monkeypatch.setattr(controller.Path,'home',lambda:home)
    monkeypatch.setattr(controller,'resolve_api_key',lambda:SimpleNamespace(value='key'))
    async def stock(key):return {'gpu':{'stock':'High','on_demand':.89}}
    monkeypatch.setattr(controller,'fetch_gpu_stock',stock)
    async def balance(key):return {'available':True,'balance':10}
    monkeypatch.setattr(controller,'fetch_balance',balance)
    monkeypatch.setattr(controller,'bundle',lambda path:path.write_bytes(b'test'))
    def fail(**kwargs):raise RuntimeError('watchdog unavailable')
    monkeypatch.setattr(controller,'start_watchdog_service',fail)
    terminated=[]
    class Client:
        def __init__(self,*args,**kwargs):pass
        @asynccontextmanager
        async def pod(self,payload,on_created,**kwargs):
            assert payload["minVcpuCount"] == 16
            try:
                on_created(SimpleNamespace(id='owned',cost_per_hr=.89));yield None
            finally:terminated.append('owned')
        async def terminate_pod(self,pod_id,**kwargs):terminated.append(pod_id)
        async def list_pods(self):return []
        async def aclose(self):pass
    monkeypatch.setattr(controller,'VideoRunpodClient',Client)
    jid=uuid.uuid4().hex
    store.create(spec(),{'rate':.89,'estimate':estimate(spec(),.89,'gpu')},'gpu',1,jid)
    asyncio.run(controller.run(jid))
    job=store.read(jid)
    assert job['status']=='failed'
    assert job['provider_absent'] is True and job['pod_id'] is None
    assert set(terminated)=={'owned'}
    assert 'watchdog unavailable' in job['error']


def test_simulation_reaper_preserves_live_video_pod(tmp_path,monkeypatch):
    import asyncio
    import os
    import psutil
    from types import SimpleNamespace
    from backend.core.runpod_supervisor import reap_orphan_pods
    from backend.core.runpod_identity import pod_name
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    jid=uuid.uuid4().hex
    store.create(spec(),{'rate':.89,'estimate':estimate(spec(),.89,'gpu')},'gpu',1,jid)
    store.update(jid,pod_id='owned-video',owner_pid=os.getpid(),owner_created_at=psutil.Process().create_time())
    class Client:
        async def list_pods(self):return [SimpleNamespace(id='owned-video',raw={'name':pod_name('video',jid)},is_destroyed=False)]
        async def terminate_pod(self,*args,**kwargs):pytest.fail('Live video pod must not be reaped')
    assert asyncio.run(reap_orphan_pods(Client(),tmp_path))==([],[])
    # A second isolated backend must not destroy a pod claimed in another workspace.
    assert asyncio.run(reap_orphan_pods(Client(),tmp_path/'isolated'))==([],[])


def test_resume_grace_prevents_startup_recovery_race(client):
    import asyncio
    import time
    from backend.video.recovery import reconcile
    c,_=client;jid=uuid.uuid4().hex
    store.create(spec(),{'rate':.89,'estimate':estimate(spec(),.89,'gpu')},'gpu',1,jid)
    store.update(jid,status='failed',pod_id=None,created_at=time.time()-500)
    assert c.post(f'/video-jobs/{jid}/resume').status_code==200
    assert asyncio.run(reconcile(store.read(jid)))['status']=='queued'


def test_video_owner_identity_uses_stable_kernel_ticks(monkeypatch):
    import os
    from backend.video.recovery import owner_alive
    from backend.core.runpod_watchdog import process_start_ticks
    job = {'owner_pid':os.getpid(), 'owner_created_at':0, 'owner_start_ticks':process_start_ticks(os.getpid())}
    assert owner_alive(job)
    assert not owner_alive({**job, 'owner_start_ticks':job['owner_start_ticks']+1})


def test_progress_average_deduplicates_polls_and_resets_for_local(tmp_path,monkeypatch):
    from backend.video.progress import observe,transfer
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    jid=uuid.uuid4().hex
    store.create(spec(),{'rate':.89,'estimate':estimate(spec(),.89,'gpu')},'gpu',1,jid)
    receipt={'status':'rendering','completed_frames':2,'frame_timings':{'0':1000,'1':3000}}
    observe(jid,receipt);observe(jid,receipt)
    assert store.read(jid)['measured_frame_seconds']==2
    transfer(jid,'uploading','scene')(50,100)
    assert store.read(jid)['transfer']['done']==50
    observe(jid,{'status':'rendering','frame_timings':{'2':6000}},'local')
    assert store.read(jid)['measured_frame_seconds']==6


def test_local_recovery_never_rents_and_requires_cloud_absence(client,monkeypatch):
    from backend.video import local
    c,_=client;jid=uuid.uuid4().hex
    store.create(spec(),{'rate':.89,'estimate':estimate(spec(),.89,'gpu')},'gpu',1,jid)
    store.update(jid,status='budget_exceeded',pod_id='still-billing')
    assert c.post(f'/video-jobs/{jid}/finish-local').status_code==409
    store.update(jid,pod_id=None,spent_usd=1)
    monkeypatch.setattr(local,'validate',lambda job:spec())
    calls=[]
    monkeypatch.setattr(routes,'launch',lambda job,local=False:calls.append((job,local)))
    assert c.post(f'/video-jobs/{jid}/finish-local').status_code==200
    assert calls==[(jid,True)]
    assert store.read(jid)['execution_target']=='local'


def test_budget_reserve_stops_owner_and_retains_checkpoint(tmp_path,monkeypatch):
    import asyncio
    from contextlib import asynccontextmanager
    from types import SimpleNamespace
    from backend.video import controller
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    home=tmp_path/'home';(home/'.ssh').mkdir(parents=True);(home/'.ssh/id_ed25519.pub').write_text('public')
    monkeypatch.setattr(controller.Path,'home',lambda:home)
    monkeypatch.setattr(controller,'resolve_api_key',lambda:SimpleNamespace(value='key'))
    async def stock(key):return {'gpu':{'stock':'High','on_demand':.89}}
    async def balance(key):return {'available':True,'balance':10}
    monkeypatch.setattr(controller,'fetch_gpu_stock',stock);monkeypatch.setattr(controller,'fetch_balance',balance)
    monkeypatch.setattr(controller,'bundle',lambda path:path.write_bytes(b'runtime'))
    monkeypatch.setattr(controller,'start_watchdog_service',lambda **kw:None)
    class Ledger:
        def __init__(self,path,**kw):self.path=path;self.open=False
        def remaining_usd(self):return .001 if self.open else 1
        def authorize(self,*args):pass
        def open_pod(self,*args,**kw):self.open=True
        def close_pod(self,*args):pass
        def spent_usd(self):return .999
    monkeypatch.setattr(controller,'CampaignLedger',Ledger)
    terminated=[]
    class Client:
        def __init__(self,*args,**kwargs):pass
        @asynccontextmanager
        async def pod(self,payload,on_created,**kwargs):
            assert payload["minVcpuCount"] == 16
            try:
                on_created(SimpleNamespace(id='owned',cost_per_hr=.89))
                await asyncio.Future()
                yield
            finally:terminated.append('owned')
        async def terminate_pod(self,pod_id,**kw):terminated.append(pod_id)
        async def list_pods(self):return []
        async def aclose(self):pass
    monkeypatch.setattr(controller,'VideoRunpodClient',Client)
    jid=uuid.uuid4().hex;store.create(spec(),{'rate':.89,'estimate':estimate(spec(),.89,'gpu')},'gpu',1,jid)
    frame=store.directory(jid)/'frames/000000.png';frame.parent.mkdir();frame.write_bytes(b'known checkpoint')
    asyncio.run(controller.run(jid));job=store.read(jid)
    assert job['status']=='budget_exceeded' and job['pod_id'] is None
    assert frame.read_bytes()==b'known checkpoint'
    assert (store.directory(jid)/'runtime.tar.gz').exists()
    assert set(terminated)=={'owned'}


def test_local_failure_cleans_temporary_runtime_but_keeps_recovery_inputs(tmp_path,monkeypatch):
    import asyncio
    from backend.video import local
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    jid=uuid.uuid4().hex;store.create(spec(),{'rate':.89,'estimate':estimate(spec(),.89,'gpu')},'gpu',1,jid)
    jd=store.directory(jid)
    for name in ('local-runtime','vite-cache','workspace','frames'):
        (jd/name).mkdir();(jd/name/'marker').write_text('test')
    def unavailable(*args,**kwargs):raise ValueError('dependency mismatch')
    monkeypatch.setattr(local,'validate',unavailable)
    asyncio.run(local.run(jid))
    assert store.read(jid)['status']=='failed'
    assert (jd/'input.json').exists() and (jd/'frames/marker').exists()
    assert not any((jd/name).exists() for name in ('local-runtime','vite-cache','workspace'))
