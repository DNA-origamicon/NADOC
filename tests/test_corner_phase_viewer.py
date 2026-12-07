"""Read-only evidence API: no document state or geometry generation."""
import gzip
import hashlib
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.routes_corner_phase_viewer import router


def test_packets_are_allowlisted_and_hash_verified(tmp_path, monkeypatch):
    monkeypatch.setenv('NADOC_CORNER_PHASE_VIEWER', str(tmp_path))
    app = FastAPI(); app.include_router(router)
    client = TestClient(app)
    assert client.get('/help/corner-phases/catalog').status_code == 503
    data = gzip.compress(b'{"frames":[]}')
    path = tmp_path / 'hc-small-a90-d0.json.gz'; path.write_bytes(data)
    (tmp_path / 'catalog.json').write_text(json.dumps({'datasets': [dict(id='hc-small-a90-d0', sha256=hashlib.sha256(data).hexdigest())]}))
    assert client.get('/help/corner-phases/dataset/hc-small-a90-d0').json() == {'frames': []}
    assert client.get('/help/corner-phases/dataset/unknown').status_code == 404
    path.write_bytes(data + b'changed')
    assert client.get('/help/corner-phases/dataset/hc-small-a90-d0').status_code == 409
