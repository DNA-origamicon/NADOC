"""Comparison reads preserve active branches, history and undo state."""
import pytest
from fastapi.testclient import TestClient
from backend.api import state, assembly_state
from backend.api.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean():
    state.close_session()
    assembly_state.close_session()
    yield
    state.close_session()
    assembly_state.close_session()


def post(path, body):
    response = client.post('/api' + path, json=body)
    assert response.is_success, response.text
    return response.json()


def bundle():
    post('/design/bundle', {'cells': [[0, 0]], 'length_bp': 14, 'name': '__e2e__comparison'})


def test_history_projection_is_read_only_and_keeps_process():
    bundle()
    source, revision = state.get_design_with_revision()
    before = source.model_dump(mode='json')
    options = post('/multi-view/options', {})
    assert options['features'][0]['label'].startswith('Create bundle')
    empty = post('/multi-view/preview', {'position': -2, 'representation': 'beads'})['part']
    full = post('/multi-view/preview', {'position': 0, 'representation': 'beads'})['part']
    assert not empty['nucleotides']
    assert len(full['nucleotides']) == 28
    assert full['design']['feature_log']
    assert state.get_design_with_revision() == (source, revision)
    assert source.model_dump(mode='json') == before


def test_loadout_selection_uses_live_active_branch_and_saved_inactive_branch():
    bundle()
    post('/design/loadouts', {'name': 'Longer'})
    original_id, active_id = [item.id for item in state.get_or_404().loadouts]
    post('/design/bundle-segment', {'cells': [[0, 1]], 'length_bp': 14})
    source, revision = state.get_design_with_revision()
    first = post('/multi-view/preview', {'loadout_id': original_id, 'representation': 'beads'})['part']
    second = post('/multi-view/preview', {'loadout_id': active_id, 'representation': 'beads'})['part']
    assert len(first['nucleotides']) == 28
    assert len(second['nucleotides']) == 56
    assert len(post('/multi-view/options', {'loadout_id': active_id})['features']) > len(post('/multi-view/options', {'loadout_id': original_id})['features'])
    assert state.get_design_with_revision() == (source, revision)
    assert state.get_or_404().active_loadout_id == active_id


def test_invalid_selections_fail_without_falling_back():
    bundle()
    for body, status in [({'loadout_id': 'missing'}, 404), ({'position': 100}, 400), ({'position': -3}, 422), ({'instance_id': 'missing'}, 400)]:
        assert client.post('/api/multi-view/preview', json=body).status_code == status


def test_empty_assembly_history_is_read_only():
    post('/assembly', {'name': '__e2e__comparison'})
    source = assembly_state.get_or_404()
    result = post('/multi-view/preview', {'assembly': True, 'position': -2, 'representation': 'beads'})
    assert result['assembly']['id'] == source.id
    assert result['instances'] == {}
    assert assembly_state.get_or_404() is source
    assert client.post('/api/multi-view/options', json={'assembly': True, 'loadout_id': 'part-only'}).status_code == 400


def test_assembly_history_and_instance_loadout_projections_preserve_ownership():
    bundle()
    post('/design/loadouts', {'name': 'Two helices'})
    first_id = state.get_or_404().loadouts[0].id
    post('/design/bundle-segment', {'cells': [[0, 1]], 'length_bp': 14})
    part = state.get_or_404()
    post('/assembly', {'name': '__e2e__comparison'})
    post('/assembly/instances', {'source': {'type': 'inline', 'design': part.model_dump(mode='json')}, 'name': 'Arm'})
    assembly = assembly_state.get_or_404()
    instance_id = assembly.instances[0].id
    options = post('/multi-view/options', {'assembly': True, 'instance_id': instance_id, 'loadout_id': first_id})
    assert len(options['loadouts']) == 2
    result = post('/multi-view/preview', {'assembly': True, 'instance_id': instance_id,
                                        'loadout_id': first_id, 'representation': 'beads'})
    assert len(result['instances'][instance_id]['nucleotides']) == 28
    before = post('/multi-view/preview', {'assembly': True, 'position': -2, 'representation': 'beads'})
    assert before['instances'] == {}
    assert assembly_state.get_or_404() is assembly
    assert state.get_or_404() is part
    assert len(assembly.instances[0].source.design.helices) == 2

    response = client.patch(f'/api/assembly/instances/{instance_id}', json={'visible': False})
    assert response.is_success, response.text
    hidden = post('/multi-view/preview', {'assembly': True, 'instance_id': instance_id,
                                        'loadout_id': first_id, 'representation': 'beads'})
    assert hidden['assembly']['instances'][0]['visible'] is False
    assert len(hidden['instances'][instance_id]['nucleotides']) == 28


def test_comparison_geometry_is_representation_independent_and_read_only():
    bundle()
    source, revision = state.get_design_with_revision()
    before = source.model_dump(mode='json')
    beads = post('/multi-view/preview', {'representation': 'beads', 'include_comparison': True})['part']
    cylinders = post('/multi-view/preview', {'representation': 'cylinders', 'include_comparison': True})['part']
    assert beads['atoms']['atoms']
    assert beads['atoms'] == cylinders['atoms']
    empty = post('/multi-view/preview', {'position': -2, 'include_comparison': True})['part']
    assert empty['atoms']['atoms'] == []
    assert state.get_design_with_revision() == (source, revision)
    assert source.model_dump(mode='json') == before
