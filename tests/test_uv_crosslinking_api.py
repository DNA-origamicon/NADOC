import asyncio
from types import SimpleNamespace

import pytest

from backend.api import md_uv_crosslinking as api


def test_complete_cache_does_not_start_worker(monkeypatch):
    from backend.core import md_analysis_runner
    monkeypatch.setattr(api,'inputs',lambda job,*args:('psf',['dcd'],None,'cache',{}))
    monkeypatch.setattr(api.uv,'read_result',lambda folder:{'complete':True,'ready':True})
    async def forbidden(*args,**kwargs):
        pytest.fail('complete cache started a trajectory worker')
    monkeypatch.setattr(md_analysis_runner,'run_analysis',forbidden)
    assert asyncio.run(api.result('job',None))['cached']


def test_disconnect_cancels_only_its_own_request(monkeypatch):
    from backend.core import md_analysis_runner
    monkeypatch.setattr(api,'inputs',lambda job,*args:('psf',['dcd'],None,'cache',{}))
    monkeypatch.setattr(api.uv,'read_result',lambda folder:None)
    monkeypatch.setattr(md_analysis_runner,'cancel',lambda *args:pytest.fail('broad cancellation can kill a replacement'))
    async def worker(*args,**kwargs):
        await asyncio.sleep(100)
    async def disconnected():return True
    monkeypatch.setattr(md_analysis_runner,'run_analysis',worker)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(api.result('job',SimpleNamespace(is_disconnected=disconnected)))
    assert 'job' not in api._ACTIVE


def test_progress_follows_active_snapshot_when_trajectory_grows(monkeypatch):
    monkeypatch.setattr(api,'_ACTIVE',{'job':(object(),'original-cache',None)})
    monkeypatch.setattr(api,'inputs',lambda job,*args:pytest.fail('progress recomputed changing fingerprint'))
    monkeypatch.setattr(api.uv,'progress',lambda folder:{'folder':folder,'done':10})
    assert asyncio.run(api.progress('job'))=={'folder':'original-cache','done':10}


def test_progress_for_another_selection_does_not_report_old_worker(monkeypatch):
    monkeypatch.setattr(api,'_ACTIVE',{'job':(object(),'old-cache',dict(start=1,end=20,interval=1))})
    selected=dict(start=21,end=40,interval=2)
    seen=[]
    monkeypatch.setattr(api,'inputs',lambda job,selection:(seen.append(selection) or ('psf',[],None,'new-cache',{})))
    monkeypatch.setattr(api.uv,'progress',lambda folder:{'folder':folder})
    assert asyncio.run(api.progress('job',selected))=={'folder':'new-cache'}
    assert seen==[selected]


def test_routes_validate_and_forward_range_without_starting_real_analysis(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.api.routes_md import router
    app=FastAPI(); app.include_router(router)
    async def result(job,request,selection): return {'selection':selection}
    monkeypatch.setattr(api,'result',result)
    client=TestClient(app)
    prefix='/api' if any(r.path.startswith('/api/md/jobs') for r in app.routes) else ''
    path=prefix+'/md/jobs/job/photoproduct-likelihood'
    response=client.get(path+'?start=3&end=10&interval=3')
    assert response.status_code==200
    assert response.json()['selection']==dict(start=3,end=10,interval=3)
    for query in ('start=0','interval=0','start=4&end=2','interval=1.5'):
        assert client.get(path+'?'+query).status_code==422
