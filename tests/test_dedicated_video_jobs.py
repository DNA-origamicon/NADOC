"""Managed sidebar graphics upload, cancellation and local recovery contracts."""
import asyncio
import hashlib
import time
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from backend.api.routes_video_jobs import router
from backend.video import store, recovery, dedicated_job
from tests.test_dedicated_renderer import fixture_package


@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    monkeypatch.setattr('backend.rendering.optix_service.blender_executable',lambda:'blender')
    monkeypatch.setattr(dedicated_job,'launch',lambda jid:42)
    app=FastAPI();app.include_router(router)
    with TestClient(app) as client:yield client


def create(client):
    response=client.post('/video-jobs/dedicated',json=dict(name='Animation',design_name='Design',format='mp4',
        width=2,height=2,fps=30,frames=2,render_backend='optix',render_device='local'))
    assert response.status_code==200,response.text
    return response.json()['id']


def package(client,jid,tmp_path):
    spec=fixture_package(tmp_path/'fixture')
    for ordinal,(name,digest) in enumerate(list(spec['assets'].items())):
        token=f'{ordinal:032x}';data=(tmp_path/'fixture'/name).read_bytes()
        url=f'/video-jobs/dedicated/{jid}/asset/{token}'
        assert client.put(url+'?offset=0',content=data[:2]).status_code==200
        assert client.put(url+'?offset=0',content=b'bad').status_code==409
        assert client.put(url+'?offset=2',content=data[2:]).status_code==200
        saved=client.post(url).json();assert saved['sha256']==hashlib.sha256(data).hexdigest()==digest
        del spec['assets'][name];spec['assets'][saved['name']]=digest
        for frame in spec['frames']:
            for tile in frame['tiles']:
                if tile['request']==name:tile['request']=saved['name']
                if tile['post']['shaders']==name:tile['post']['shaders']=saved['name']
    return spec


def test_chunked_upload_start_and_resume(client,tmp_path):
    jid=create(client);spec=package(client,jid,tmp_path)
    url=f'/video-jobs/dedicated/{jid}/start'
    assert client.post(url,json={**spec,'fps':5}).status_code==422
    assert client.post(url,json=spec).json()['status']=='queued'
    assert client.post(url,json=spec).status_code==409
    assert client.post(f'/video-jobs/{jid}/finish-local').status_code==409
    client.post(f'/video-jobs/{jid}/cancel')
    store.update(jid,status='cancelled')
    assert client.post(f'/video-jobs/{jid}/finish-local').json()['status']=='queued'
    assert not (store.directory(jid)/'cancel').exists()


def test_preparation_cancel_cleans_data_and_blocks_start(client,tmp_path):
    jid=create(client);spec=package(client,jid,tmp_path)
    url=f'/video-jobs/dedicated/{jid}'
    assert client.post(f'/video-jobs/{jid}/cancel').json()['status']=='cancelled'
    assert not (store.directory(jid)/'package').exists()
    assert client.post(url+'/start',json=spec).status_code==409
    assert client.put(url+'/asset/'+('a'*32)+'?offset=0',content=b'x').status_code==409
    assert client.post(f'/video-jobs/{jid}/finish-local').status_code==409


def test_checksum_rejects_changed_assets(client,tmp_path):
    jid=create(client);spec=package(client,jid,tmp_path)
    (store.directory(jid)/'package'/next(iter(spec['assets']))).write_bytes(b'broken')
    assert client.post(f'/video-jobs/dedicated/{jid}/start',json=spec).status_code==422
    assert store.read(jid)['status']=='preparing'


def test_interrupted_owner_is_recoverable_without_cloud(client,tmp_path):
    jid=create(client);package(client,jid,tmp_path)
    store.update(jid,status='rendering',package_ready=True,created_at=time.time()-100,completed_frames=1)
    row=asyncio.run(recovery.reconcile(store.read(jid)))
    assert row['status']=='failed' and row['completed_frames']==1
    assert client.post(f'/video-jobs/{jid}/finish-local').status_code==200


def test_resume_launch_failure_does_not_stick_queued(client,monkeypatch):
    jid=create(client);store.update(jid,status='failed',package_ready=True)
    def fail(_):raise OSError('launch failed')
    monkeypatch.setattr(dedicated_job,'launch',fail)
    assert client.post(f'/video-jobs/{jid}/finish-local').status_code==500
    assert store.read(jid)['status']=='failed'


def test_owner_identity_survives_wall_clock_boot_time_shift(client,monkeypatch):
    import os
    from backend.core.runpod_watchdog import process_start_ticks
    jid=create(client)
    store.update(jid,status='rendering',owner_pid=os.getpid(),owner_created_at=0,
                 owner_start_ticks=process_start_ticks(os.getpid()),created_at=time.time()-100)
    assert recovery.owner_alive(store.read(jid))
    assert asyncio.run(recovery.reconcile(store.read(jid)))['status']=='rendering'


def test_preparation_heartbeat_and_abandoned_data_cleanup(client,tmp_path):
    jid=create(client);package(client,jid,tmp_path)
    store.update(jid,created_at=time.time()-1000)
    assert client.post(f'/video-jobs/dedicated/{jid}/heartbeat').status_code==200
    assert asyncio.run(recovery.reconcile(store.read(jid)))['status']=='preparing'
    job=store.read(jid);job['updated_at']=time.time()-1000;store.write(store.directory(jid)/'job.json',job)
    assert asyncio.run(recovery.reconcile(store.read(jid)))['status']=='failed'
    assert not (store.directory(jid)/'package').exists()
    assert client.post(f'/video-jobs/dedicated/{jid}/heartbeat').status_code==409


def test_unidentified_live_workload_does_not_create_false_calibration(client):
    from backend.video.calibration import record_job
    jid=create(client)
    store.update(jid,status='completed',frame_timings={'0':1,'1':2},render_device='RTX 2080 SUPER')
    assert record_job(store.directory(jid)) is None


def test_background_worker_jobs_keep_native_frames(client, tmp_path):
    response=client.post('/video-jobs/dedicated',json=dict(name='Animation',design_name='Design',format='mp4',
        width=2,height=2,fps=30,frames=2,render_backend='optix',render_device='local',keep_frames=True))
    assert response.status_code==200, response.text
    assert store.read(response.json()['id'])['keep_frames'] is True
    assert store.read(create(client))['keep_frames'] is False
