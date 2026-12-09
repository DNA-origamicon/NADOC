"""Frozen job branches are discoverable without running or reconciling jobs."""
import json
import pytest
from backend.core.models import Design
from backend.core.simulation_loadouts import catalog, fingerprint
from backend.core.document_operations import initialize, selection_inputs, replay
from backend.core.document_operation_model import DocumentOperation
from backend.api import state
from backend.api import routes_design_loadouts as routes


def job(tmp_path, design, identity='job', engine='oxdna_jobs'):
    directory = tmp_path / engine / identity
    directory.mkdir(parents=True)
    (directory / 'job.json').write_text(json.dumps({'project_id': design.id, 'design_name': 'Example'}))
    (directory / 'design.json').write_text(design.model_dump_json())
    return directory


def test_catalog_is_project_scoped_and_compares_frozen_inputs(tmp_path):
    design = Design(id='project')
    job(tmp_path, design)
    job(tmp_path, Design(id='other'), 'other')
    result = catalog(tmp_path, design, compare=True)
    assert [row['id'] for row in result['simulation_loadouts']] == ['simulation:oxdna:job']
    assert result['simulation_freshness']['oxdna']['job']['out_of_date'] is False
    assert result['simulation_freshness']['oxdna']['job']['input_freshness']['model_match'] is True


def test_discovery_does_not_parse_snapshots(tmp_path, monkeypatch):
    design = Design(id='project')
    job(tmp_path, design)
    monkeypatch.setattr('backend.core.simulation_loadouts.fingerprint', lambda _: pytest.fail('parsed snapshot'))
    assert len(catalog(tmp_path, design)['simulation_loadouts']) == 1


def test_virtual_selection_preserves_editable_branch_and_returns_freshness(tmp_path, monkeypatch):
    design = initialize(Design(id='project'), identity='main', name='Main')
    directory = job(tmp_path, design)
    original = (directory / 'design.json').read_bytes()
    monkeypatch.setattr('backend.api.routes_oxdna._workspace', lambda: tmp_path)
    state.load_design(design)
    response = routes.select_loadout('simulation:oxdna:job')
    assert response['feature_log_reset'] is True
    assert response['simulation_freshness']['oxdna']['job']['out_of_date'] is False
    assert state.get_or_404().last_editable_loadout_id == 'main'
    assert len(state.get_or_404().loadouts) == 2
    routes.select_loadout('main')
    assert state.get_or_404().active_loadout_id == 'main'
    assert (directory / 'design.json').read_bytes() == original


def test_branch_metadata_does_not_require_legacy_wrapper_certification():
    entry = DocumentOperation(kind='document-metadata', source_loadout_id='legacy',
                              params={'before': {'name': 'Old'}, 'changes': {'name': 'New'}})
    design = Design(document_history=[entry])
    assert selection_inputs('target', design, save_current=True)['target_metadata'] == [entry.params]
    assert design.document_history == [entry]
    with pytest.raises(ValueError, match='source branch'):
        replay(design.document_history)  # Reading it never certifies or repairs missing provenance.


def test_child_job_uses_ancestor_snapshot_without_mutating_metadata(tmp_path):
    design = Design(id='project')
    parent = job(tmp_path, design, 'parent')
    child = tmp_path / 'oxdna_jobs' / 'child'
    child.mkdir()
    data = {'project_id': design.id, 'parent_job_id': 'parent'}
    (child / 'job.json').write_text(json.dumps(data))
    result = catalog(tmp_path, design, compare=True)
    assert set(result['simulation_freshness']['oxdna']) == {'parent', 'child'}
    assert result['simulation_freshness']['oxdna']['child']['out_of_date'] is False
    assert json.loads((child / 'job.json').read_text()) == data


def test_selection_http_response_carries_geometry_and_freshness(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    design = initialize(Design(id='project'), identity='main', name='Main')
    job(tmp_path, design)
    monkeypatch.setattr('backend.api.routes_oxdna._workspace', lambda: tmp_path)
    state.load_design(design)
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as client:
        response = client.post('/design/loadouts/simulation:oxdna:job/select')
    assert response.status_code == 200
    data = response.json()
    assert data['simulation_freshness']['oxdna']['job']['out_of_date'] is False
    assert data['feature_log_reset'] is True
    assert 'nucleotides_compact' in data or 'nucleotides' in data
