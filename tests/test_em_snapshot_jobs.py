"""Real isolated worker progress, archive precision, cancellation and cleanup."""
import asyncio
import io
import json
import shutil
import time
import zipfile

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from backend.api.em_snapshot_jobs import mount_snapshot_routes
from backend.api.routes_em_analysis import EMRequest, solver_python, ROOT


@pytest.fixture(autouse=True)
def cleanup_scratch(tmp_path):
    yield
    for path in tmp_path.iterdir():
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()


@pytest.mark.parametrize('sampling', ['uniform', 'adaptive'])
def test_snapshot_job_tiles_download_and_cleanup(tmp_path, monkeypatch, sampling):
    executable=solver_python()
    if not executable:
        pytest.skip('Optional isolated EM engine unavailable')
    monkeypatch.setenv('NADOC_TEST_SCRATCH_ROOT',str(tmp_path))
    router=APIRouter()
    mount_snapshot_routes(router,EMRequest,lambda:executable,ROOT,asyncio.Lock())
    app=FastAPI();app.include_router(router)
    payload={'prepare_smooth':True,'particles':[{'id':f'optical-test-{i}','center_nm':[300*i,0,0],'diameter_nm':5} for i in range(2)], 'resolution':25,'sampling':sampling}
    with TestClient(app) as client:
        response=client.post('/maps',json=payload)
        assert response.status_code==200,response.text
        identity=response.json()['id']
        deadline=time.monotonic()+60
        stages=[]
        while time.monotonic()<deadline:
            state=client.get(f'/maps/{identity}').json()
            stages.append(state['progress']['stage'])
            if state['status']!='running':break
            time.sleep(.1)
        assert state['status']=='complete',state
        result=state['result']
        assert result['sampling']['layout']=='tiled'
        assert result['probe_relative_error']<.01
        response=client.get(f'/maps/{identity}/tiles/0')
        assert response.status_code==200,response.text
        tile=response.json()
        assert len(tile['intensity'])==tile['sampling']['sample_count']
        assert len(tile['inputs']['particles'])==2
        assert result['tile_count'] > 2
        previous = -float('inf')
        for ordinal in range(result['tile_count']):
            saved = client.get(f'/maps/{identity}/tiles/{ordinal}').json()
            assert saved['frame_index'] == ordinal
            assert saved['lower_nm'][0] >= previous
            previous = saved['lower_nm'][0]
        smooth=client.get(f'/maps/{identity}/tiles/0?smooth=true&minimum=3')
        assert smooth.status_code==200,smooth.text
        if sampling == 'adaptive':
            assert smooth.json()['display_connectivity']['cache_hit']
            assert smooth.json()['display_connectivity']['minimum']==3
            assert list(tmp_path.glob('nadoc-em-map-*/smooth-*.npy'))
        else:
            assert 'display_connectivity' not in smooth.json()
            assert not list(tmp_path.glob('nadoc-em-map-*/smooth-*.npy'))
        archive=client.get(f'/maps/{identity}/download')
        assert archive.status_code==200
        with zipfile.ZipFile(io.BytesIO(archive.content)) as z:
            manifest=json.loads(z.read('manifest.json'))
            assert manifest['status']=='complete'
            assert manifest['precision']=='unrounded-float64'
        assert client.delete(f'/maps/{identity}').status_code==200
        assert client.get(f'/maps/{identity}').status_code==404
        assert not list(tmp_path.iterdir())
        identity=client.post('/maps',json=payload).json()['id']
        assert client.delete(f'/maps/{identity}').status_code==200
    assert not list(tmp_path.iterdir())


@pytest.mark.slow
def test_hundred_particle_tiled_worker(tmp_path):
    """Count/extent scaling check; Fine density is independently checked above."""
    import os
    import subprocess
    executable=solver_python()
    if not executable:
        pytest.skip('Optional isolated EM engine unavailable')
    payload={'particles':[{'id':f'optical-{i}','center_nm':[i*42.084,0,0],'diameter_nm':30} for i in range(100)],
             'resolution':25,'sampling':'uniform','shell':{'model':'none'}}
    process=subprocess.run([executable,'-m','backend.physics.em_snapshot_worker',str(tmp_path)],
        input=json.dumps(payload),capture_output=True,text=True,timeout=300,
        env={**os.environ,'TMPDIR':str(tmp_path),'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','NUMBA_NUM_THREADS':'1'})
    error=tmp_path/'error.json'
    assert process.returncode==0, (error.read_text() if error.exists() else process.stderr)
    result=json.loads((tmp_path/'result.json').read_text())
    assert result['sampling']['particle_count']==100
    assert result['upper_nm'][0]-result['lower_nm'][0]>4000
    assert result['tile_count']>40
    assert result['probe_relative_error']<.01
    assert result['peak_intensity']>1
    assert not list(tmp_path.glob('nadoc-em-coupling-*'))


def test_cancel_smooth_map_retires_all_meshing_processes(tmp_path, monkeypatch):
    import os
    import psutil
    from backend.physics.em_resources import observe
    executable = solver_python()
    if not executable or os.name != 'posix' or observe()['cpu_workers'] < 2:
        pytest.skip('Isolated engine and two available POSIX workers required')
    monkeypatch.setenv('NADOC_TEST_SCRATCH_ROOT', str(tmp_path))
    monkeypatch.setenv('NADOC_EM_MAP_WORKERS', '2')
    captured = []
    original = asyncio.create_subprocess_exec
    async def spawn(*args, **kwargs):
        process = await original(*args, **kwargs)
        captured.append(process.pid)
        return process
    monkeypatch.setattr(asyncio, 'create_subprocess_exec', spawn)
    router = APIRouter()
    mount_snapshot_routes(router, EMRequest, lambda: executable, ROOT, asyncio.Lock())
    app = FastAPI()
    app.include_router(router)
    payload = dict(prepare_smooth=True, particles=[dict(id=str(i), center_nm=[i*50,0,0], diameter_nm=30)
                                                  for i in range(3)],
                   resolution=49, sampling='field_adaptive', shell={'model':'none'})
    with TestClient(app) as client:
        response = client.post('/maps', json=payload)
        assert response.status_code == 200, response.text
        identity = response.json()['id']
        children = []
        deadline = time.monotonic()+30
        while time.monotonic() < deadline:
            state = client.get(f'/maps/{identity}').json()
            assert state['status'] != 'failed', state
            if captured:
                children = psutil.Process(captured[0]).children(recursive=True)
                if len(children) >= 2:  # resource tracker plus at least one mesher
                    break
            time.sleep(.05)
        assert len(children) >= 2, state
        assert os.getpgid(captured[0]) == captured[0]
        assert client.delete(f'/maps/{identity}').status_code == 200
        deadline = time.monotonic()+2
        while time.monotonic() < deadline and any(child.is_running() and child.status() != psutil.STATUS_ZOMBIE for child in children):
            time.sleep(.01)
        for child in children:
            assert not child.is_running() or child.status() == psutil.STATUS_ZOMBIE
        assert not list(tmp_path.iterdir())
