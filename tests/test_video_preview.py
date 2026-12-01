"""Small actual encodes verify on-demand checkpoint previews without a GPU."""
import json
from unittest.mock import patch
import pytest
from PIL import Image
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.api.routes_video_jobs import router
from backend.video import store, preview


@pytest.mark.parametrize('source', ['dedicated', 'runpod'])
def test_preview_snapshot_cache_and_new_frames(tmp_path, monkeypatch, source):
    monkeypatch.setenv('NADOC_WORKSPACE', str(tmp_path))
    jid = 'a' * 32
    jd = store.directory(jid)
    job = dict(id=jid, source=source, status='rendering', completed_frames=2, fps=30, name='Cancelled render', created_at=1, format='mp4')
    store.write(jd / 'job.json', job)
    frames = jd / ('render' if source == 'dedicated' else 'frames')
    frames.mkdir()
    prefix = 'frame-' if source == 'dedicated' else ''
    for i in range(3):
        Image.new('RGB', (32, 32), (i * 80, 0, 0)).save(frames / f'{prefix}{i:06d}.png')
    app = FastAPI(); app.include_router(router)
    with TestClient(app) as client:
        assert client.get(f'/video-jobs/{jid}/preview').status_code == 404
        assert preview.metadata(job)['preview_frames'] == 0
        assert not (jd / 'preview.mp4').exists()
        result = client.post(f'/video-jobs/{jid}/preview')
        assert result.status_code == 200, result.text
        assert result.json()['preview_frames'] == 2
        import imageio_ffmpeg
        def count_frames():
            reader = imageio_ffmpeg.read_frames(str(jd / 'preview.mp4'))
            next(reader)
            return sum(1 for _ in reader)
        assert count_frames() == 2
        with patch('backend.video.preview.subprocess.run', side_effect=AssertionError('cached request encoded')):
            assert client.post(f'/video-jobs/{jid}/preview').json()['preview_frames'] == 2
        store.update(jid, completed_frames=3)
        assert client.post(f'/video-jobs/{jid}/preview').json()['preview_frames'] == 3
        assert count_frames() == 3
        assert client.get(f'/video-jobs/{jid}/preview').headers['content-type'] == 'video/mp4'
        store.update(jid, status='cancelled')
        response=client.get(f'/video-jobs/{jid}/preview?download=true')
        assert response.status_code == 200
        assert 'attachment;' in response.headers['content-disposition']
        assert 'partial_' in response.headers['content-disposition']
        assert response.content == (jd / 'preview.mp4').read_bytes()
    assert len(list(frames.glob('*.png'))) == 3
    assert store.read(jid)['status'] == 'cancelled'
    assert not list(jd.glob('preview-*'))


def test_empty_and_failed_encoding_preserve_previous_preview(tmp_path, monkeypatch):
    monkeypatch.setenv('NADOC_WORKSPACE', str(tmp_path))
    jid = 'b' * 32; jd = store.directory(jid)
    job = dict(id=jid, source='dedicated', status='rendering', completed_frames=0, fps=30)
    store.write(jd / 'job.json', job)
    with pytest.raises(ValueError, match='No completed frames'):
        preview.create(jid)
    (jd / 'preview.mp4').write_bytes(b'old')
    store.write(jd / 'preview.json', {'frames': 1})
    (jd / 'render').mkdir()
    for i in range(2):
        Image.new('RGB', (32, 32)).save(jd / 'render' / f'frame-{i:06d}.png')
    store.update(jid, completed_frames=2)
    with patch('backend.video.preview.subprocess.run', side_effect=OSError('encoder failed')):
        with pytest.raises(OSError): preview.create(jid)
    assert (jd / 'preview.mp4').read_bytes() == b'old'
    assert json.loads((jd / 'preview.json').read_text())['frames'] == 1
    assert not list(jd.glob('preview-*'))


def test_partial_download_preserves_resolution_and_uses_separate_cache(tmp_path, monkeypatch):
    monkeypatch.setenv('NADOC_WORKSPACE', str(tmp_path))
    jid='c'*32; jd=store.directory(jid)
    store.write(jd/'job.json', dict(id=jid,source='dedicated',status='cancelled',completed_frames=1,fps=30))
    (jd/'render').mkdir()
    Image.new('RGB',(1440,32),(100,50,0)).save(jd/'render/frame-000000.png')
    preview.create(jid)
    preview.create(jid,full_resolution=True)
    import imageio_ffmpeg
    for name,width in [('preview',1280),('partial',1440)]:
        reader=imageio_ffmpeg.read_frames(str(jd/f'{name}.mp4'))
        try: assert next(reader)['size'][0]==width
        finally: reader.close()
    with patch('backend.video.preview.subprocess.run', side_effect=AssertionError('re-encoded')):
        preview.create(jid,full_resolution=True)
    assert preview.metadata(store.read(jid))['preview_frames']==1
