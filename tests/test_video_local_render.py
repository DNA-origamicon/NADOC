"""Backend-owned local MP4/WebM exports: submission, spec rules, nested native jobs."""
import asyncio
import json
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend.api import routes_video_jobs as routes
from backend.video import local, nested_native, store
from backend.video.models import VideoSpec


def body(**over):
    data = {'document': {'name': 'test'}, 'animation': {'name': 'traj', 'keyframes': [
                {'hold_duration_s': 3, 'trajectory_job_id': 'abc123', 'trajectory_engine': 'oxdna'}]},
            'appearance': {'pathTracing': True, 'pathTraceExportBackend': 'optix', 'pathTraceSamples': 16},
            'width': 1280, 'height': 720, 'fps': 10, 'frame_count': 30, 'format': 'mp4',
            'execution': 'local', 'renderer': 'dedicated'}
    return {**data, **over}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('NADOC_WORKSPACE', str(tmp_path))
    monkeypatch.setattr(local, 'encoder', lambda name: f'/usr/bin/{name}')
    monkeypatch.setattr(routes.shutil, 'which', lambda name: f'/usr/bin/{name}')
    import backend.rendering.optix_service as optix
    monkeypatch.setattr(optix, 'blender_executable', lambda: '/blender')
    import backend.video.job_snapshot as snap
    lineages = []
    def lineage(engine, job_id, workspace):
        lineages.append((engine, job_id))
        if job_id == 'missing':
            raise ValueError('Trajectory job missing is unavailable on this machine')
        return [(job_id, tmp_path)]
    monkeypatch.setattr(snap, '_lineage', lineage)
    launches = []
    monkeypatch.setattr(routes, 'launch', lambda job, local=False: launches.append((job, local)))
    app = FastAPI(); app.include_router(routes.router)
    with TestClient(app) as c:
        yield c, launches, lineages


@pytest.mark.parametrize('representation', ['full', 'surface', 'surface-detail'])
def test_local_render_queues_a_frozen_backend_job_and_launches_the_local_owner(client, representation):
    c, launches, lineages = client
    response = c.post('/video-jobs/local-render', json=body(representation=representation))
    assert response.status_code == 200, response.text
    job = response.json()
    assert job['source'] == 'backend' and job['status'] == 'queued' and job['execution_target'] == 'local'
    assert job['render_backend'] == 'optix-dedicated' and job['frames'] == 30
    assert launches == [(job['id'], True)]
    assert lineages == [('oxdna', 'abc123')]
    frozen = json.loads((store.directory(job['id'])/'input.json').read_text())
    assert frozen['execution'] == 'local' and frozen['renderer'] == 'dedicated'
    assert frozen['representation'] == representation
    assert VideoSpec.model_validate(frozen).representation == representation
    # Shown in the job list; no runtime archive yet (the owner freezes it).
    assert any(j['id'] == job['id'] for j in c.get('/video-jobs').json()['jobs'])


def test_local_render_refuses_concurrent_cloud_and_missing_trajectory(client):
    c, launches, _ = client
    assert c.post('/video-jobs/local-render', json=body()).status_code == 200
    busy = c.post('/video-jobs/local-render', json=body())
    assert busy.status_code == 409 and 'Another local video render' in busy.json()['detail']
    assert len(launches) == 1
    assert c.post('/video-jobs/local-render', json=body(execution='cloud', renderer='session')).status_code == 422


def test_missing_trajectory_is_rejected_before_queueing(client, tmp_path):
    c, launches, _ = client
    missing = body(animation={'keyframes': [{'hold_duration_s': 3, 'trajectory_job_id': 'missing'}]})
    response = c.post('/video-jobs/local-render', json=missing)
    assert response.status_code == 409 and 'unavailable' in response.json()['detail']
    assert launches == [] and not list((tmp_path/'.video_jobs').glob('*/job.json'))


@pytest.mark.parametrize('execution', ['local', 'cloud'])
@pytest.mark.parametrize('renderer', ['session', 'dedicated'])
def test_surface_detail_survives_validation_and_has_distinct_workload_keys(execution, renderer):
    common = body(execution=execution, renderer=renderer,
                  animation={'keyframes': [{'hold_duration_s': 3}]})
    coarse = VideoSpec.model_validate({**common, 'representation': 'surface'})
    detailed = VideoSpec.model_validate({**common, 'representation': 'surface-detail'})
    assert VideoSpec.model_validate_json(detailed.model_dump_json()).representation == 'surface-detail'
    assert coarse.fingerprint() != detailed.fingerprint()
    assert coarse.calibration_key() != detailed.calibration_key()


def test_spec_rules_for_local_trajectories_and_dedicated_renderer():
    assert VideoSpec.model_validate(body()).renderer == 'dedicated'
    with pytest.raises(ValueError, match='trajectory'):
        VideoSpec.model_validate(body(execution='cloud', renderer='session'))
    # RunPod uses the compiled renderer too; cloud portability rules still apply.
    camera = {'keyframes': [{'hold_duration_s': 3}]}
    assert VideoSpec.model_validate(body(execution='cloud', animation=camera)).renderer == 'dedicated'
    with pytest.raises(ValueError, match='trajectory'):
        VideoSpec.model_validate(body(execution='cloud'))
    with pytest.raises(ValueError, match='Native OptiX'):
        VideoSpec.model_validate(body(appearance={'pathTracing': False}))
    with pytest.raises(ValueError, match='Assembly'):
        VideoSpec.model_validate(body(document={'instances': [{}]}))


def test_session_calibration_key_is_unchanged_by_the_new_fields():
    base = {'document': {'name': 't'}, 'animation': {'keyframes': [{'hold_duration_s': 1}]}, 'appearance': {}, 'frame_count': 3}
    s = VideoSpec.model_validate(base)
    # Records made before execution/renderer/em_settings existed.
    data = s.model_dump(exclude={'start_frame', 'frame_count', 'format', 'local_device', 'execution', 'renderer', 'em_settings', 'em_colors'})
    import hashlib
    legacy = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    assert s.calibration_key() == legacy
    assert VideoSpec.model_validate({**base, 'execution': 'local'}).calibration_key() == legacy
    dedicated = VideoSpec.model_validate({**base, 'execution': 'local', 'renderer': 'dedicated',
                                          'appearance': {'pathTraceExportBackend': 'optix'}})
    assert dedicated.calibration_key() != VideoSpec.model_validate({**base, 'appearance': {'pathTraceExportBackend': 'optix'}}).calibration_key()


def _inner(job_dir, status, package_ready=True, manifest=True, owner=None):
    folder = nested_native.inner_root(job_dir)/uuid.uuid4().hex
    (folder/'package').mkdir(parents=True)
    if manifest:
        (folder/'package'/'manifest.json').write_text('{}')
    (folder/'job.json').write_text(json.dumps({'id': folder.name, 'status': status, 'package_ready': package_ready,
                                               **({'owner_pid': owner} if owner else {})}))
    return folder


def test_prepared_native_package_survives_interruption_and_unprepared_is_dropped(tmp_path):
    prepared = _inner(tmp_path, 'rendering')
    unprepared = _inner(tmp_path, 'preparing', package_ready=False, manifest=False)
    assert nested_native.retain(tmp_path)
    assert (nested_native.retained_root(tmp_path)/prepared.name/'package'/'manifest.json').exists()
    assert not (nested_native.retained_root(tmp_path)/unprepared.name).exists()
    (nested_native.retained_root(tmp_path)/prepared.name/'cancel').touch()
    assert nested_native.restore(tmp_path)
    assert (nested_native.inner_root(tmp_path)/prepared.name).is_dir()
    assert not (nested_native.inner_root(tmp_path)/prepared.name/'cancel').exists()
    assert not nested_native.retained_root(tmp_path).exists()


def test_nothing_is_retained_without_a_prepared_package_or_after_completion(tmp_path):
    _inner(tmp_path, 'preparing', package_ready=False, manifest=False)
    assert not nested_native.retain(tmp_path)
    other = tmp_path/'other'
    _inner(other, 'completed')
    assert not nested_native.retain(other)


def test_stop_cancels_live_inner_jobs_and_waits_for_their_owner(tmp_path):
    live = _inner(tmp_path, 'rendering', owner=4242)
    done = _inner(tmp_path, 'completed', owner=4243)
    polls = []
    def owner_alive(job):
        polls.append(job['id'])
        return len(polls) < 3
    stopped = nested_native.stop(tmp_path, timeout=5, owner_alive=owner_alive)
    assert stopped == [live.name]
    assert (live/'cancel').exists() and not (done/'cancel').exists()
    assert len(polls) >= 3


def test_local_owner_retains_native_package_on_failure_and_freezes_runtime_once(tmp_path, monkeypatch):
    monkeypatch.setenv('NADOC_WORKSPACE', str(tmp_path))
    jid = uuid.uuid4().hex
    jd = store.directory(jid); jd.mkdir(parents=True)
    store.write(jd/'input.json', body())
    store.write(jd/'job.json', {'id': jid, 'source': 'backend', 'status': 'queued', 'created_at': 0, 'frames': 30,
                                'completed_frames': 0, 'format': 'mp4'})
    bundled = []
    import backend.video.package as package
    monkeypatch.setattr(package, 'bundle', lambda path: (bundled.append(path), path.write_bytes(b'runtime')))
    _inner(jd, 'rendering')
    def unavailable(*args, **kwargs):
        raise ValueError('worker could not start')
    monkeypatch.setattr(local, 'validate', unavailable)
    asyncio.run(local.run(jid))
    job = store.read(jid)
    assert job['status'] == 'failed' and 'worker could not start' in job['error']
    assert len(bundled) == 1 and job['runtime_sha256']
    assert job.get('native_package_retained') is True
    assert any(nested_native.retained_root(jd).glob('*/package/manifest.json'))
    assert not (jd/'workspace').exists()
    asyncio.run(local.run(jid))
    assert len(bundled) == 1  # the frozen runtime is reused on retry


def test_frozen_runtime_carries_dedicated_renderer_files(tmp_path, monkeypatch):
    import tarfile
    from backend.video import package
    root = tmp_path/'repo'
    for rel in ('backend/video/worker.mjs', 'backend/video/worker_startup.mjs', 'native/dedicated_renderer/THREE_LICENSE.txt', 'native/smooth_em/x.cpp',
                'native/surface_motion/motion.cpp', 'frontend/public/surface-motion.wasm',
                'pyproject.toml', 'uv.lock', 'README.md', 'native/vr_viewer/src/annotation_glyph_shader.inc'):
        (root/rel).parent.mkdir(parents=True, exist_ok=True); (root/rel).write_text('x')
    monkeypatch.setattr(package, 'ROOT', root)
    package.bundle(tmp_path/'runtime.tar.gz')
    with tarfile.open(tmp_path/'runtime.tar.gz') as tar:
        names = set(tar.getnames())
    assert 'native/dedicated_renderer/THREE_LICENSE.txt' in names and 'backend/video/worker.mjs' in names
    assert 'backend/video/worker_startup.mjs' in names
    assert {'native/surface_motion/motion.cpp', 'frontend/public/surface-motion.wasm'} <= names


def test_em_settings_travel_with_local_specs_and_only_change_keys_when_present():
    base = {'document': {'name': 't'}, 'animation': {'keyframes': [{'hold_duration_s': 1}]}, 'appearance': {}, 'frame_count': 3}
    plain = VideoSpec.model_validate(base)
    voxel = VideoSpec.model_validate({**base, 'em_settings': {'native-volume': 'voxel', 'native-voxel-dim': 256}})
    assert voxel.em_settings['native-volume'] == 'voxel'
    assert voxel.calibration_key() != plain.calibration_key()
    with pytest.raises(ValueError, match='too large'):
        VideoSpec.model_validate({**base, 'em_settings': {'x': 'y' * 20000}})


def test_native_volume_key_includes_representation():
    import numpy as np
    from backend.rendering.optix_volume_updates import volume_keys
    spec = {'positions': [np.zeros(3, '<f4')] * 4, 'values': np.zeros(4, '<f4'), 'palette': np.zeros(4, '<f4'),
            'minimum': 3, 'colorLow': .1, 'colorHigh': 100, 'weight': 1}
    tetra = volume_keys(spec)
    assert volume_keys({**spec, 'representation': 'tetra'})[0] == tetra[0]
    assert volume_keys({**spec, 'representation': 'voxel', 'voxel_dim': 256})[0] != tetra[0]
    assert volume_keys({**spec, 'representation': 'voxel', 'voxel_dim': 128})[0] != volume_keys({**spec, 'representation': 'voxel', 'voxel_dim': 256})[0]


def test_stage_plan_lists_trajectory_and_em_only_when_used(client):
    c, _, _ = client
    def plan(**over):
        job = c.post('/video-jobs/local-render', json=body(**over)).json()
        store.update(job['id'], status='cancelled')          # free the single local slot
        return job['stage_plan']
    assert plan() == ['trajectory', 'prepare', 'render', 'finish']
    with_em = {'keyframes': [{'hold_duration_s': 3, 'trajectory_job_id': 'abc123', 'trajectory_include_em': True}]}
    assert plan(animation=with_em) == ['trajectory', 'em', 'prepare', 'render', 'finish']
    camera = {'keyframes': [{'hold_duration_s': 3}]}
    assert plan(animation=camera, renderer='session', appearance={'pathTracing': False}) == ['render', 'finish']


def test_em_colormap_travels_with_the_spec_and_only_keys_when_present():
    base = {'document': {'name': 't'}, 'animation': {'keyframes': [{'hold_duration_s': 1}]}, 'appearance': {}, 'frame_count': 3}
    colors = {'colormap': 'magma', 'colorMinimum': .5, 'maximum': 60}
    spec = VideoSpec.model_validate({**base, 'em_colors': colors})
    assert spec.em_colors == colors
    assert spec.calibration_key() != VideoSpec.model_validate(base).calibration_key()
