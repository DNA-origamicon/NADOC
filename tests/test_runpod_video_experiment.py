import pytest
from fastapi.testclient import TestClient

from experiments.runpod_video.compare import compare
from experiments.runpod_video.service import app


def reports():
    common = {'config_sha256': 'config', 'source_sha256': 'source', 'width': 960,
              'height': 540, 'settings': {'samples': 64}, 'export_ms': 6000,
              'rows': [{'animationTime': t, 'frame_ms': 2000} for t in (1.5, 46 / 30, 47 / 30)]}
    local = {**common, 'target': 'local'}
    remote = {**common, 'target': 'runpod-hybrid', 'export_ms': 4000,
              'rows': [{**row, 'frame_ms': 1000} for row in common['rows']]}
    return local, remote


def test_comparison_accounts_for_overhead_and_rejects_mismatches():
    local, remote = reports()
    result = compare(local, remote, 20)
    assert result['warm_speedup'] == 2
    assert result['estimated_break_even_frames'] == 20
    with pytest.raises(ValueError, match='source_sha256'):
        compare(local, {**remote, 'source_sha256': 'other'})
    slow = {**remote, 'rows': [{**row, 'frame_ms': 3000} for row in remote['rows']]}
    assert compare(local, slow, 20)['estimated_break_even_frames'] is None


def test_service_does_not_expose_document_routes():
    with TestClient(app) as client:
        assert client.post('/api/design/save').status_code == 404
        assert client.get('/api/render/optix/nonexistent/progress').status_code == 404
        assert client.delete('/api/render/optix/nonexistent').json() == {'closed': True}
