"""Revolute contracts: native authoring, analytic circular axes and recipe replay."""
import math
import numpy as np
import pytest
from fastapi.testclient import TestClient
from backend.api.main import app
from backend.api import state, part_proof_commands
from backend.core.models import Design
from backend.core.part_history_contract import create_empty_part, assess_part_history
from backend.core.deformation import deformed_nucleotide_arrays
from backend.core.revolute import RevoluteRequest, revolute_dimensions
from backend.core.constants import BDNA_RISE_PER_BP as RISE


@pytest.mark.parametrize('lattice', ['HONEYCOMB', 'SQUARE'])
@pytest.mark.parametrize('plane', ['XY', 'XZ', 'YZ'])
@pytest.mark.parametrize('degrees', [90, 360])
def test_native_revolute_preview_creation_replay(lattice, plane, degrees):
    state.load_design(create_empty_part('Revolute test', lattice))
    client = TestClient(app)
    body = dict(cells=[[0, 0], [0, 1]], plane=plane, radius_nm=12, degrees=degrees)
    before = state.get_or_404().model_dump_json()
    preview = client.post('/api/design/revolute/preview', json=body)
    assert preview.status_code == 200, preview.text
    assert state.get_or_404().model_dump_json() == before
    response = client.post('/api/design/revolute', json=body)
    assert response.status_code == 201, response.text
    design = state.get_or_404()
    assert [e.op_kind for e in design.feature_log] == ['revolute']
    assert len(design.helices) == 2
    assert len(design.deformations) == 1
    dimensions = revolute_dimensions(RevoluteRequest(**body))
    assert abs(dimensions['realized_radius_nm'] - 12) <= RISE / math.radians(degrees) / 2
    assert all(h.length_bp == dimensions['length_bp'] for h in design.helices)
    arrays = deformed_nucleotide_arrays(design.helices[0], design)
    points = arrays['axis_points'][arrays['directions'] == 0]
    # Closed arcs have a real final base step, not coincident endpoints.
    if degrees == 360:
        assert 0.1 < np.linalg.norm(points[-1] - points[0]) < 0.7
    else:
        tangents = arrays['axis_tangents'][arrays['directions'] == 0]
        assert abs(np.dot(tangents[0], tangents[-1])) < 1e-8
    restored = Design.model_validate_json(design.model_dump_json())
    proof = assess_part_history(restored, execute=part_proof_commands.execute, dependencies=part_proof_commands.dependencies)
    assert proof['status'] == 'verified', proof
    assert client.post('/api/design/undo').status_code == 200
    assert not state.get_or_404().helices
    assert client.post('/api/design/redo').status_code == 200
    assert state.get_or_404().helices == design.helices


@pytest.mark.parametrize('changes', [dict(radius_nm=0), dict(degrees=361), dict(degrees=0), dict(cells=[[0,0],[0,0]]), dict(radius_nm=0.01, degrees=1)])
def test_reject_invalid_inputs(changes):
    with pytest.raises(ValueError):
        RevoluteRequest(**(dict(cells=[(0,0)]) | changes))


def test_conflict_and_occupied_cell_are_atomic():
    state.load_design(create_empty_part('Revolute conflict', 'HONEYCOMB'))
    client = TestClient(app)
    body = dict(cells=[[0, 0]], radius_nm=8, degrees=180)
    assert client.post('/api/design/revolute', json=body).status_code == 201
    before = state.get_or_404().model_dump_json()
    assert client.post('/api/design/revolute', json=body).status_code == 422
    assert client.post('/api/design/revolute', json=body | dict(expected_design_id='changed')).status_code == 409
    assert state.get_or_404().model_dump_json() == before


def test_guarded_publication_and_reopened_process(tmp_path):
    from scripts.agent_structure_guard import publish, audit
    state.load_design(create_empty_part('Revolute publication', 'HONEYCOMB'))
    response = TestClient(app).post('/api/design/revolute', json=dict(cells=[[0,0],[0,1]], radius_nm=12))
    assert response.status_code == 201, response.text
    path = tmp_path / 'revolute.nadoc'
    publish(state.get_or_404(), path)
    restored = Design.model_validate_json(path.read_text())
    assert restored.feature_log[0].params['degrees'] == 360
    audit(restored)
