"""Streaming uses the same pixels and retained scene, with bounded immutable input."""
import asyncio
import hashlib
import json
import time

import pytest

from backend.rendering import dedicated_renderer as runner
from backend.rendering.dedicated_stream import FrameStream
from backend.video import store
from tests.test_dedicated_renderer import fixture_package, mock_runtime
from tests.test_dedicated_video_jobs import client, create, package  # noqa: F401


def stream_fixture(tmp_path):
    path = tmp_path/'package'
    spec = fixture_package(path)
    store.write(path/'stream.json', {'width':2,'height':2,'fps':30,'frame_count':2})
    store.write(tmp_path/'job.json', {'status':'rendering','producer_updated_at':time.time()})
    store.write(path/'frame-000000.json', {**spec,'frames':spec['frames'][:1]})
    return path, spec


def seal(path):
    store.write(path/'sealed.json', [hashlib.sha256((path/f'frame-{i:06d}.json').read_bytes()).hexdigest() for i in range(2)])


def test_render_starts_before_second_frame_and_waits_for_seal(tmp_path, monkeypatch):
    sessions = mock_runtime(monkeypatch)
    path,spec = stream_fixture(tmp_path)
    encoded = []
    monkeypatch.setattr(runner,'encode',lambda directory,spec,*args:encoded.append(len(spec['frames'])))
    async def run():
        task=asyncio.create_task(runner.render(path,tmp_path/'out'))
        async def first():
            while not (tmp_path/'out/frame-000000.png').exists():await asyncio.sleep(.01)
        await asyncio.wait_for(first(),2)
        assert not task.done() and len(sessions)==1 and len(sessions[0].requests)==1
        store.write(path/'frame-000001.json',{**spec,'frames':spec['frames'][1:]})
        async def second():
            while not (tmp_path/'out/frame-000001.png').exists():await asyncio.sleep(.01)
        await asyncio.wait_for(second(),2)
        assert not task.done() and not encoded
        seal(path)
        result=await asyncio.wait_for(task,2)
        assert result['status']=='complete' and encoded==[2]
        assert len(sessions)==1 and sessions[0].requests[1]['reuse_scene'] is True
        return result
    streamed=asyncio.run(run())
    (path/'stream.json').unlink()
    ordinary=asyncio.run(runner.render(path,tmp_path/'serial'))
    assert [r['sha256'] for r in streamed['frames']]==[r['sha256'] for r in ordinary['frames']]


def test_wait_is_cancellable_and_abandoned_producer_fails(tmp_path, monkeypatch):
    mock_runtime(monkeypatch)
    path,_=stream_fixture(tmp_path)
    cancel=tmp_path/'cancel'
    async def run():
        task=asyncio.create_task(runner.render(path,tmp_path/'out',cancel_file=cancel))
        while not (tmp_path/'out/frame-000000.png').exists():await asyncio.sleep(.01)
        cancel.touch()
        assert (await asyncio.wait_for(task,2))['status']=='cancelled'
        cancel.unlink()
        store.write(tmp_path/'job.json',{'status':'rendering','producer_updated_at':0})
        with pytest.raises(RuntimeError,match='disconnected'):
            await asyncio.wait_for(FrameStream(path).wait(path/'missing',cancel),2)
    asyncio.run(run())


def test_stream_upload_order_immutability_seal_and_cancel(client,tmp_path):  # noqa: F811
    jid=create(client);spec=package(client,jid,tmp_path)
    base=f'/video-jobs/dedicated/{jid}'
    first={**spec,'frames':spec['frames'][:1]}
    assert client.post(base+'/frame/1',json=first).status_code==409
    assert client.post(base+'/frame/0',json=first).status_code==200
    assert store.read(jid)['prepared_frames']==1 and store.read(jid)['package_ready']
    assert client.post(base+'/frame/0',json=first).status_code==409
    assert client.post(base+'/seal').status_code==409
    store.update(jid,status='rendering')
    assert client.post(base+'/heartbeat').status_code==200
    assert client.post(base+'/frame/1',json={**spec,'frames':spec['frames'][1:]}).status_code==200
    assert client.post(base+'/seal').status_code==200
    assert store.read(jid)['stream_complete']
    assert client.post(base+'/heartbeat').status_code==409
    assert (store.directory(jid)/'package/manifest.json').exists()
    client.post(f'/video-jobs/{jid}/cancel')
    assert (store.directory(jid)/'cancel').exists()
    assert (store.directory(jid)/'package/frame-000000.json').exists()


def test_stream_queue_is_bounded_and_assets_verified(client,tmp_path):  # noqa: F811
    jid=create(client);spec=package(client,jid,tmp_path);store.update(jid,frames=6)
    base=f'/video-jobs/dedicated/{jid}'
    for i in range(4):
        frame={**spec['frames'][0],'index':45+i}
        assert client.post(base+f'/frame/{i}',json={**spec,'frames':[frame]}).status_code==200
    assert client.post(base+'/frame/4',json={**spec,'frames':[{**frame,'index':49}]}).status_code==429
    store.update(jid,completed_frames=1)
    (store.directory(jid)/'package'/frame['tiles'][0]['request']).write_text('corrupt')
    assert client.post(base+'/frame/4',json={**spec,'frames':[{**frame,'index':49}]}).status_code==422
    assert not (store.directory(jid)/'package/frame-000004.json').exists()


def test_concurrent_producer_and_renderer_receipts_preserve_fields(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    jid='a'*32
    store.write(store.directory(jid)/'job.json',{'id':jid})
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda i:store.update(jid,**{f'field_{i}':i}),range(40)))
    job=store.read(jid)
    assert all(job[f'field_{i}']==i for i in range(40))


def test_seal_rejects_mutation_after_frame_was_consumed(tmp_path):
    path,spec=stream_fixture(tmp_path)
    store.write(path/'frame-000001.json',{**spec,'frames':spec['frames'][1:]})
    async def run():
        frames=FrameStream(path).frames(None)
        await anext(frames)
        changed=json.loads((path/'frame-000000.json').read_text())
        changed['unexpected_change']=True
        store.write(path/'frame-000000.json',changed)
        await anext(frames)
        seal(path)
        with pytest.raises(ValueError,match='changed'):await anext(frames)
    asyncio.run(run())


def test_sealed_stream_resumes_prefix_without_rerendering_it(tmp_path,monkeypatch):
    path,spec=stream_fixture(tmp_path)
    store.write(path/'frame-000001.json',{**spec,'frames':spec['frames'][1:]});seal(path)
    cancel=tmp_path/'cancel'
    mock_runtime(monkeypatch,cancel)
    first=asyncio.run(runner.render(path,tmp_path/'out',cancel_file=cancel))
    assert first['status']=='cancelled' and len(first['frames'])==1
    before=(tmp_path/'out/frame-000000.png').read_bytes()
    cancel.unlink();sessions=mock_runtime(monkeypatch)
    second=asyncio.run(runner.render(path,tmp_path/'out',resume=True))
    assert second['status']=='complete' and len(sessions[0].requests)==1
    assert 'meshes' in sessions[0].requests[0]
    assert (tmp_path/'out/frame-000000.png').read_bytes()==before
