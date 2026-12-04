import json
import subprocess
import uuid
from types import SimpleNamespace
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from backend.api.routes_video_jobs import router
from backend.video import store, history
from backend.video.calibration import record_job, calibrated_estimate, workload
from backend.video.models import VideoSpec


def spec():
    return VideoSpec(document={'name':'Design'},animation={'name':'Move','keyframes':[{'hold_duration_s':1}]},appearance={'pathTraceSamples':16},frame_count=3)


@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    from backend.video import local
    monkeypatch.setattr(local,'encoder',lambda name:name)
    app=FastAPI();app.include_router(router)
    with TestClient(app) as c:yield c


def local_body():
    return dict(name='Move',design_name='Design',format='mp4',width=64,height=64,fps=5,frames=3,
                render_backend='optix',render_device='NVIDIA GeForce RTX 2080 SUPER')


def test_streamed_local_history_verifies_and_publishes(client,monkeypatch,tmp_path):
    from backend.video import local
    monkeypatch.setattr(local,'encoder',lambda name:name)
    probe={'streams':[{'width':64,'height':64,'nb_read_frames':'3'}],'format':{'duration':'.6'}}
    monkeypatch.setattr(subprocess,'run',lambda *a,**k:SimpleNamespace(stdout=json.dumps(probe).encode()))
    job=client.post('/video-jobs/local',json=local_body()).json();jid=job['id']
    assert client.put(f'/video-jobs/{jid}/chunk?offset=5',content=b'gap').status_code==409
    assert client.put(f'/video-jobs/{jid}/chunk?offset=0',content=b'12345678').status_code==200
    assert client.put(f'/video-jobs/{jid}/chunk?offset=2',content=b'ab').status_code==200
    result=client.post(f'/video-jobs/{jid}/local-complete',json={'frame_timings':{'0':1,'1':2,'2':3}})
    assert result.status_code==200,result.text
    output=result.json();assert output['has_video']
    assert 'Design_Move_' in output['filename']
    assert client.get(f'/video-jobs/{jid}/download').content==b'12ab5678'
    assert client.get(f'/video-jobs/{jid}/play').content==b'12ab5678'
    assert client.post(f'/video-jobs/{jid}/hide').status_code==200
    assert client.get('/video-jobs').json()['jobs']==[]
    assert history.output(store.read(jid)).exists()  # Hiding does not delete.
    assert client.delete(f'/video-jobs/{jid}/video').status_code==200
    assert not history.output(store.read(jid)).exists()


def test_local_cancel_blocks_further_writes_and_removes_partial(client):
    jid=client.post('/video-jobs/local',json=local_body()).json()['id']
    client.put(f'/video-jobs/{jid}/chunk?offset=0',content=b'partial')
    client.post(f'/video-jobs/{jid}/cancel')
    assert client.put(f'/video-jobs/{jid}/chunk?offset=7',content=b'more').status_code==409
    row=client.post(f'/video-jobs/{jid}/local-progress',json={'completed_frames':1}).json()
    assert row['status']=='cancelled'
    assert not (store.directory(jid)/'video.partial').exists()
    assert client.get(f'/video-jobs/{jid}/play').status_code==409


def test_directory_is_persistent_and_applies_to_future_files(client,tmp_path):
    folder=tmp_path/'my videos'
    assert client.put('/video-jobs/settings',json={'directory':'relative'}).status_code==422
    assert client.put('/video-jobs/settings',json={'directory':str(folder)}).status_code==200
    assert client.get('/video-jobs/settings').json()['directory']==str(folder)


def test_calibration_keeps_device_renderer_and_frame_correspondence(tmp_path,monkeypatch):
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    s=spec()
    for gpu,target,seconds,renderer in [('NVIDIA RTX A6000','runpod',2,'optix'),('NVIDIA GeForce RTX 2080 SUPER','local',4,'optix'),('NVIDIA RTX A6000','local',.1,'webgpu')]:
        jid=uuid.uuid4().hex;store.create(s,{'rate':1,'estimate':{}},gpu,1,jid)
        store.update(jid,status='completed',execution_target=target,timing_target=target,render_device=gpu,render_backend=renderer,
                     frame_timings={'0':seconds,'1':seconds,'2':seconds})
        record_job(store.directory(jid))
    result=calibrated_estimate(s,1,'NVIDIA RTX A6000','ANGLE (NVIDIA GeForce RTX 2080 SUPER, D3D12)')
    assert result['frame_seconds']==2
    assert result['relative_speed']==2
    assert result['calibrated']
    assert calibrated_estimate(s,1,'NVIDIA RTX 4090','NVIDIA GeForce RTX 2080 SUPER')['relative_speed'] is None
    other=s.model_copy(update={'width':1280})
    assert not calibrated_estimate(other,1,'NVIDIA RTX A6000')['calibrated']
    assert workload(s)[0]==workload(s.model_copy(update={'start_frame':1,'frame_count':2,'local_device':'different'}))[0]


def test_local_recovery_never_calibrates_original_rented_gpu(tmp_path,monkeypatch):
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    jid=uuid.uuid4().hex;s=spec();store.create(s,{'rate':1,'estimate':{}},'NVIDIA RTX A6000',1,jid)
    store.update(jid,status='completed',execution_target='local',timing_target='local',render_device='NVIDIA GeForce RTX 2080 SUPER',frame_timings={'1':3,'2':3})
    record_job(store.directory(jid))
    assert not calibrated_estimate(s,1,'NVIDIA RTX A6000')['calibrated']


def test_worker_finishing_between_polls_is_not_a_failed_exit():
    import asyncio
    from backend.video.controller import worker_snapshot
    class Connection:
        done=False
        async def run(self,command,**kwargs):
            if '/video-job/exit' in command:
                previous='0' if self.done else ''
                self.done=True  # Worker completes just after this read.
                return SimpleNamespace(stdout=previous)
            return SimpleNamespace(stdout=json.dumps({'status':'completed' if self.done else 'rendering'}))
    connection=Connection()
    progress,exited=asyncio.run(worker_snapshot(connection))
    assert progress['status']=='completed' and not exited
    progress,exited=asyncio.run(worker_snapshot(connection))
    assert progress['status']=='completed' and exited=='0'


def test_one_cloud_render_projects_other_tested_cards_but_labels_inference(tmp_path,monkeypatch):
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    baseline=spec()
    def sample(s,gpu,seconds,target='runpod'):
        jid=uuid.uuid4().hex;store.create(s,{'rate':1,'estimate':{}},gpu,1,jid)
        store.update(jid,status='completed',execution_target=target,timing_target=target,render_device=gpu,
                     frame_timings={'0':seconds,'1':seconds,'2':seconds})
        record_job(store.directory(jid))
    sample(baseline,'NVIDIA RTX 2080 SUPER',4,'local')
    sample(baseline,'NVIDIA RTX A6000',2)
    sample(baseline,'NVIDIA RTX 4090',1)
    new=baseline.model_copy(update={'width':1280})
    sample(new,'NVIDIA RTX A6000',10)
    result=calibrated_estimate(new,1,'NVIDIA RTX 4090','NVIDIA RTX 2080 SUPER')
    assert result['frame_seconds']==5
    assert result['relative_speed']==4
    assert result['relative_projected'] and result['projected']
    assert not result['calibrated']
    assert calibrated_estimate(new,1,'NVIDIA RTX 5090','NVIDIA RTX 2080 SUPER')['relative_speed'] is None
    em_mode=baseline.model_copy(update={'em':{'wavelength_nm':520}})
    assert calibrated_estimate(em_mode,1,'NVIDIA RTX 4090','NVIDIA RTX 2080 SUPER')['relative_speed'] is None


def test_median_estimates_and_relative_speed_resist_slow_frames(tmp_path,monkeypatch):
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    s=spec()
    for gpu,target,times in [('NVIDIA RTX A6000','runpod',[80,2,3]),
                             ('NVIDIA RTX 2080 SUPER','local',[20,6,8])]:
        jid=uuid.uuid4().hex
        store.create(s,{'rate':1,'estimate':{}},gpu,1,jid)
        store.update(jid,status='completed',timing_target=target,render_device=gpu,
                     frame_timings={str(i):t for i,t in enumerate(times)})
        record_job(store.directory(jid))
    result=calibrated_estimate(s,1,'NVIDIA RTX A6000','NVIDIA RTX 2080 SUPER')
    assert result['frame_seconds']==3
    assert result['relative_speed']==pytest.approx(8/3)
    assert result['timing_statistic']=='median'
    assert result['hours']==pytest.approx((300+3*3)/3600)
    assert 'Median' in result['basis']


def test_median_comparison_uses_only_matching_frame_indices():
    from backend.video.calibration import comparison
    remote={'samples':{'0':100,'1':2,'2':4,'3':1000}}
    local={'samples':{'0':200,'1':8,'2':12,'4':.1}}
    assert comparison(remote,local)==3
    assert comparison(remote,{'samples':{'0':1}}) is None


def test_latest_paired_benchmark_wins_independent_of_file_order(tmp_path,monkeypatch):
    from backend.video.calibration import hardware_reference, family
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    s=spec();folder=tmp_path/'.video_calibration'
    for name,work,device,seconds,created in [
        ('new-local','new','rtx 2080 super',4,20),
        ('new-cloud','new','rtx 4090',1,21),
        ('old-local','old','rtx 2080 super',3,10),
        ('old-cloud','old','rtx 4090',6,11),
        ('older-same-cloud','new','rtx 4090',10,5),
    ]:
        store.write(folder/f'{name}.json',{'workload':work,'device':device,'created_at':created,
                    'family':family(s,'optix'),'samples':{'0':seconds,'1':seconds}})
    assert hardware_reference(s,'NVIDIA RTX 2080 SUPER')['rtx 4090']==4


def test_failed_worker_log_is_retained_before_pod_teardown(tmp_path):
    import asyncio
    from backend.video.controller import retain_worker_log
    class Connection:
        async def run(self, command, **kwargs):
            assert command == 'tail -c 16000 /workspace/video-job/worker.log'
            assert kwargs['timeout'] == 10
            return SimpleNamespace(stdout='underlying preparation failure')
    asyncio.run(retain_worker_log(Connection(), tmp_path))
    assert (tmp_path/'worker-tail.log').read_text() == 'underlying preparation failure'
    class Disconnected:
        async def run(self, *args, **kwargs):
            raise RuntimeError('SSH disconnected')
    asyncio.run(retain_worker_log(Disconnected(), tmp_path))
    assert (tmp_path/'worker-log-error.txt').read_text() == 'SSH disconnected'
