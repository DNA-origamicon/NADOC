"""Atomic design/geometry refresh retains its wire contract with direct encoding."""
from types import SimpleNamespace
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

pytestmark = pytest.mark.headless


@pytest.mark.parametrize('compact', [False, True])
def test_design_geometry_wire_preserves_validation_revision_and_geometry(monkeypatch, compact):
    from backend.api import crud
    from backend.core import validator
    from backend.api.json_response import ORJSONResponse
    design = SimpleNamespace(id='document')
    report = object()
    packet = {'design': {'id': 'document', 'feature_log': [{'id': 'f', 'label': 'α'}]},
              'revision': 17, 'validation': {'passed': False, 'messages': ['existing finding']},
              'nucleotides': [{'helix_id': 'h', 'bp_index': 0, 'direction': 'FORWARD',
                               'backbone_position': [1.25, -0.0, 3.5]}],
              'helix_axes': [], 'straight_positions_by_helix': {'h': [[1, 2, 3]]}}
    monkeypatch.setattr(crud.design_state, 'get_or_404', lambda: design)
    seen = []
    monkeypatch.setattr(validator, 'validate_design', lambda source: seen.append(source) or report)
    def geometry(source, validation, **kwargs):
        assert source is design and validation is report
        assert kwargs == {'full_feature_log': False, 'compact_deformed': compact}
        return packet
    monkeypatch.setattr(crud, '_design_response_with_geometry', geometry)
    response = crud.get_active_design(include_geometry=True, compact_geometry=compact)
    assert isinstance(response, ORJSONResponse)
    assert json.loads(response.body) == {**packet, 'design_id': 'document'}
    assert seen == [design]
    app = FastAPI()
    app.add_api_route('/design', crud.get_active_design, methods=['GET'])
    with TestClient(app) as client:
        wire = client.get('/design?include_geometry=true&compact_geometry=' + str(compact).lower())
        assert wire.status_code == 200
        assert wire.headers['content-type'] == 'application/json'
        assert wire.json() == {**packet, 'design_id': 'document'}
