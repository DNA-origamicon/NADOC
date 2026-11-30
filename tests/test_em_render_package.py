"""Portable EM dependency and real compiled/native protocol boundary."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

import numpy as np
import pytest

from backend.physics.em_volume_archive import VolumeArchive, read_frame
from backend.rendering.em_native_volume import prepare_volume
from backend.rendering.em_package import EMRenderPackage, pack, timeline
from backend.rendering.optix_volumes import decode_volume
from scripts.package_em_renderer import bundle

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def compiled(tmp_path_factory):
    path = tmp_path_factory.mktemp('em-runtime')/'libsmooth_em.so'
    subprocess.run([sys.executable, 'scripts/build_smooth_em.py', '--output', str(path)],
                   cwd=ROOT, check=True, timeout=90)
    return path


@pytest.fixture(autouse=True)
def native(monkeypatch, compiled):
    monkeypatch.setenv('NADOC_EM_NATIVE_LIBRARY', str(compiled))
    monkeypatch.setenv('NADOC_EM_NATIVE', 'required')


def field(adaptive=True, shift=0):
    value = {'shape': [4] if adaptive else [2, 2, 2],
             'origin_nm': [shift, 2, 3], 'basis': [[0, 1, 0], [-1, 0, 0], [0, 0, 1]],
             'lower_nm': [0, 0, 0], 'upper_nm': [1, 1, 1],
             'intensity': np.arange(4 if adaptive else 8, dtype=float)+10.1234567890123,
             'outside': np.ones(4 if adaptive else 8, dtype=bool)}
    if adaptive:
        value.update(sampling={'layout': 'octree'},
                     sample_positions_nm=np.array([[0,0,0], [1,0,0], [0,1,0], [0,0,1]], float),
                     cell_sizes_nm=np.ones((4,3)))
    return value


def package(tmp_path):
    source = tmp_path/'source'
    archive = VolumeArchive(source)
    archive.append(field(), frame_index=5, time_ps=10)
    archive.append(field(shift=4), frame_index=9, time_ps=20)
    archive.finish()
    schedule = [{'frame_index': 0, 'fields': [{'source_frame_index': 5, 'weight': 1}]},
                {'frame_index': 1, 'fields': [{'source_frame_index': 5, 'weight': .25},
                                              {'source_frame_index': 9, 'weight': .75}]},
                {'frame_index': 2, 'fields': []}]
    target = tmp_path/'package'
    pack(source, target, schedule, np.ones((256,4)))
    return source, target


def test_portable_fields_crossfade_and_native_decode(tmp_path):
    source, target = package(tmp_path)
    original = read_frame(source, 0)['intensity'].copy()
    relocated = tmp_path/'relocated'
    target.rename(relocated)
    shutil.rmtree(source)  # Owned fixture only; original workspace is never used.
    np.testing.assert_array_equal(read_frame(relocated/'fields', 0)['intensity'], original)
    consumer = EMRenderPackage(relocated)
    first = consumer.native_frame(0)
    blend = consumer.native_frame(1)
    assert first['smoothEM'] and len(first['volumes']) == 1
    assert [v['weight'] for v in blend['volumes']] == [.25, .75]
    points, values, palette = decode_volume(blend['volumes'][0])
    assert values.shape == (1, 4) and palette.shape == (256,4)
    np.testing.assert_allclose(sorted(values[0]), original, rtol=1e-7)
    expected = field()['sample_positions_nm'] @ np.array(field()['basis']) + field()['origin_nm']
    assert sorted(tuple(p[0]) for p in points) == sorted(map(tuple, expected))
    next_points, _, _ = decode_volume(blend['volumes'][1])
    for p, q in zip(points, next_points):
        np.testing.assert_allclose(q-p, [[4,0,0]])
    assert consumer.native_frame(2) == {'volumes': [], 'smoothEM': False}
    assert consumer.native_frame(0) == first  # Crossfade did not mutate cached data.
    assert len(consumer.cache) == 2
    assert not consumer.prepare(5)['values'].flags.writeable


def test_uniform_mask_and_cutoff():
    value = field(adaptive=False)
    value['outside'][0] = False
    arrays = prepare_volume(value)
    assert arrays['values'].shape == (6,4)
    assert np.all(np.count_nonzero(arrays['values'] == 0, axis=1) == 1)
    assert prepare_volume(value, minimum=100)['values'].shape == (0,4)


def test_uniform_memory_preflight(monkeypatch):
    value = field(adaptive=False)
    value.update(shape=[80,80,80], intensity=np.ones(80**3), outside=np.ones(80**3, bool))
    monkeypatch.setattr(np, 'meshgrid', lambda *a, **k: pytest.fail('allocated grid before memory check'))
    with pytest.raises(ValueError, match='working-buffer'):
        prepare_volume(value)


@pytest.mark.parametrize('fields', [
    [{'source_frame_index': 5, 'weight': .5}],
    [{'source_frame_index': 5, 'weight': float('nan')}],
    [{'source_frame_index': 6, 'weight': 1}],
    [{'source_frame_index': 5, 'weight': .5}]*2,
])
def test_invalid_timeline(fields):
    with pytest.raises(ValueError):
        timeline([{'frame_index': 0, 'fields': fields}], {5})


def test_corruption_and_no_overwrite(tmp_path):
    source, target = package(tmp_path)
    with pytest.raises(FileExistsError):
        pack(source, target, [], np.ones((256,4)))
    with (target/'palette.npy').open('ab') as stream:
        stream.write(b'corruption')
    with pytest.raises(ValueError, match='checksum'):
        EMRenderPackage(target)


def test_path_rejected(tmp_path):
    _, target = package(tmp_path)
    manifest = json.loads((target/'manifest.json').read_text())
    manifest['files']['../outside'] = 'anything'
    (target/'manifest.json').write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='asset path'):
        EMRenderPackage(target)


def test_minimal_runtime_build_and_cli_without_checkout(tmp_path):
    _, target = package(tmp_path)
    runtime = tmp_path/'runtime'
    archive = tmp_path/'runtime.tar.gz'
    receipt = bundle(archive)
    assert all(not p.startswith(('frontend/', 'workspace/')) for p in receipt)
    with tarfile.open(archive) as source:
        source.extractall(runtime, filter='data')
    env = {**os.environ, 'PYTHONPATH': str(runtime),
           'NADOC_EM_NATIVE_LIBRARY': str(runtime/'libsmooth_em.so')}
    subprocess.run([sys.executable, 'scripts/build_smooth_em.py', '--output', 'libsmooth_em.so'],
                   cwd=runtime, env=env, check=True, timeout=90, capture_output=True)
    output = tmp_path/'frame.json'
    result = subprocess.run([sys.executable, '-m', 'backend.rendering.em_package',
        'prepare', str(target), '--frame', '1', '--output', str(output)],
        cwd=runtime, env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    data = json.loads(output.read_text())
    assert len(data['volumes']) == 2
    assert decode_volume(data['volumes'][0])[1].shape == (1,4)


def test_cloud_bundle_contains_compiled_sources(tmp_path, monkeypatch):
    from backend.video import package as cloud
    root = tmp_path/'fake-repo'
    names = ['native/smooth_em/volume.cpp', 'native/smooth_em/field.cpp',
             'pyproject.toml', 'uv.lock', 'README.md', 'native/vr_viewer/src/annotation_glyph_shader.inc']
    for name in names:
        path = root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('fixture')
    monkeypatch.setattr(cloud, 'ROOT', root)
    output = tmp_path/'cloud.tar.gz'
    cloud.bundle(output)
    with tarfile.open(output) as archive:
        assert set(names) <= set(archive.getnames())
    subprocess.run(['bash', '-n', str(ROOT/'backend/video/bootstrap.sh')], check=True)


@pytest.mark.skipif(os.environ.get('NADOC_TEST_EM_OPTIX') != '1', reason='Explicit local OptiX integration check')
def test_package_persistent_optix_session(tmp_path, monkeypatch):
    import asyncio
    import base64
    from backend.rendering.optix_service import OptixSession
    _, target = package(tmp_path)
    consumer = EMRenderPackage(target)
    monkeypatch.setenv('NADOC_RENDER_SCRATCH_ROOT', str(tmp_path))
    identity = np.eye(4)
    camera = identity.copy()
    camera[:3,3] = [0,0,20]
    common = {'width': 32, 'height': 32, 'samples': 2,
              'camera': {'matrix': camera.T.ravel().tolist(),
                         'projection': identity.T.ravel().tolist(), 'orthographic': True}}
    scene = {'meshes': [], 'lights': [], 'rotation': [0,0,0],
             'transparent': False, 'background': '#000000',
             'environment': {'width': 2, 'height': 1,
                 'data': base64.b64encode(np.ones(8, dtype='<f4').tobytes()).decode()}}
    async def run():
        session = OptixSession()
        rows = []
        try:
            await session.start()
            for index, count in [(0,1), (1,2), (2,0)]:
                data = {**common, **(scene if index == 0 else {'reuse_scene': True}),
                        **consumer.native_frame(index)}
                pixels = await session.render(data)
                assert np.isfinite(np.frombuffer(pixels, dtype='<f4')).all()
                assert session.stats['em_volume_cells'] == count
                assert session.stats['scene_reused'] is (index != 0)
                rows.append({'frame': index, **session.stats})
            print(json.dumps({'device': session.device, 'frames': rows}))
        finally:
            await session.close()
        assert not session.root.exists()
    asyncio.run(run())
