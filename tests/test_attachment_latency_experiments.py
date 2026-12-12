import pytest

from tests.attachment_latency_experiments import GeometryReuse, fast_result_bytes
from backend.api.part_verification_worker import _result_bytes

pytestmark = [pytest.mark.headless, pytest.mark.slow]


def test_exact_read_reuse_rechecks_mutation_identity_and_arguments():
    from pydantic import BaseModel
    from tests.attachment_latency_experiments import ExactReadReuse
    class Input(BaseModel):
        values: list[int]
    calls = []
    def read(source, selection):
        calls.append((source, selection))
        if -1 in source.values:
            raise ValueError('invalid source')
        return (list(source.values), selection)
    cached = ExactReadReuse(read)
    source = Input(values=[1])
    assert cached(source, 'a') == cached(source, 'a')
    assert len(calls) == 1
    cached(source, 'b')
    source.values.append(2)
    assert cached(source, 'a') == ([1, 2], 'a')
    cached(source.model_copy(deep=True), 'a')
    assert len(calls) == 4
    source.values.append(-1)
    with pytest.raises(ValueError):
        cached(source, 'a')


def test_json_prototype_preserves_wire_bytes_limits_and_rejects_nonfinite():
    result = {'status': 'ready', 'unicode': 'α', 'rows': [1.25, {'v': [True, None, -0.0]}]}
    for limit in (10, 10000):
        assert fast_result_bytes(result, limit=limit) == _result_bytes(result, limit=limit)
    assert fast_result_bytes(result, limit=50, limit_result={'status': 'small'}) == _result_bytes(
        result, limit=50, limit_result={'status': 'small'})
    with pytest.raises(ValueError):
        fast_result_bytes({'value': float('nan')})


def test_geometry_reuse_matches_full_native_attachment_and_reverse(monkeypatch):
    from experiments.nanoparticle_multi_distal_review import source
    from experiments.nanoparticle_distal_review import append_fit
    before, selections = source(2)
    target, strand = selections[0]
    after = append_fit(before, 'nanoparticle-attach-overhang',
                      {'nanoparticle_id': 'gold', 'overhang_id': target, 'strand_id': strand})
    monkeypatch.setenv('NADOC_ATTACHMENT_VERIFY_REUSE', '1')
    cache = GeometryReuse()
    cache.warm(before)
    cache(after)
    cache(before)
    assert cache.reused == cache.verified == 2, cache.fallbacks


def test_display_delta_falls_back_for_another_document_loadout_or_revision(monkeypatch):
    from types import SimpleNamespace
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.api import state, doc_context
    from tests.attachment_latency_experiments import install_routes
    source = SimpleNamespace(id='shared-id', active_loadout_id='main', feature_log=[])
    current = [source, 10]
    document = ['owned']
    monkeypatch.setenv('NADOC_ATTACHMENT_VARIANT', 'delta-response')
    monkeypatch.setattr(state, 'get_design_with_revision', lambda: tuple(current))
    monkeypatch.setattr(doc_context, 'get_current_doc', lambda: document[0])
    monkeypatch.setattr(GeometryReuse, 'warm', lambda *args: None)
    app = FastAPI()
    @app.get('/api/design')
    def read(include_geometry: bool = False):
        return {'full': include_geometry}
    install_routes(app)
    with TestClient(app) as client:
        assert client.post('/api/__test__/attachment-display-warm').status_code == 200
        current[:] = [SimpleNamespace(id='shared-id', active_loadout_id='main', feature_log=[1]), 11]
        document[0] = 'other'
        assert client.get('/api/design?include_geometry=true').json() == {'full': True}
        document[0] = 'owned'
        current[0].active_loadout_id = 'other'
        assert client.get('/api/design?include_geometry=true').json() == {'full': True}
        current[0].active_loadout_id = 'main'
        current[1] = 12
        assert client.get('/api/design?include_geometry=true').json() == {'full': True}


@pytest.mark.parametrize('response_mode', ['display', 'response', 'client'])
@pytest.mark.parametrize('prepare_scene', [False, True])
def test_prepared_display_rechecks_provider_identity(monkeypatch, tmp_path, prepare_scene, response_mode):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.api import state, doc_context, crud
    from backend.api.display_result_cache import DisplayResult
    from experiments.nanoparticle_multi_distal_review import source
    from experiments.nanoparticle_distal_review import append_fit
    from tests.attachment_latency_experiments import install_routes
    before, selections = source(2)
    target, strand = selections[0]
    after = append_fit(before, 'nanoparticle-attach-overhang',
                      {'nanoparticle_id': 'gold', 'overhang_id': target, 'strand_id': strand})
    current = [before, 10]
    monkeypatch.setenv('NADOC_ATTACHMENT_VARIANT', 'delta-response,prepare-display'
                      + (',prepare-scene' if prepare_scene else '')
                      + (',prepare-response' if response_mode != 'display' else '')
                      + (',prepare-client-response' if response_mode == 'client' else ''))
    monkeypatch.setenv('NADOC_DISPLAY_CACHE_DIR', str(tmp_path))
    monkeypatch.setattr(state, 'get_design_with_revision', lambda: tuple(current))
    monkeypatch.setattr(doc_context, 'get_current_doc', lambda: 'owned')
    monkeypatch.setattr(crud, '_design_response', lambda design, report, **kw: {
        'design': {'id': design.id, 'feature_log': [{'id': f.id, 'params': {'private': 'native job owns full body'}} for f in design.feature_log]},
        'validation': {'loop_strand_ids': []}})
    app = FastAPI()
    @app.get('/api/design')
    def read(include_geometry: bool = False):
        return {'full': include_geometry}
    install_routes(app)
    with TestClient(app) as client:
        assert client.post('/api/__test__/attachment-display-warm').status_code == 200
        assert app.state.attachment_prepare_display(before, after)
        if prepare_scene:
            candidates = client.get('/api/__test__/attachment-prepared-scenes').json()['candidates']
            assert len(candidates) == 1
            assert candidates[0]['design']['feature_log'] == [{'id': f.id} for f in after.feature_log]
            assert 'straight_positions_by_helix' not in candidates[0]
            # Equal values in another browser/source session must not expose old staged data.
            current[0] = before.model_copy(deep=True)
            assert client.get('/api/__test__/attachment-prepared-scenes').json()['candidates'] == []
            current[0] = before
            current[1] = 12
            assert client.get('/api/__test__/attachment-prepared-scenes').json()['candidates'] == []
            current[1] = 10
        current[:] = [after, 11]
        response = client.get('/api/design?include_geometry=true').json()
        if response_mode == 'client':
            key = response['experimental_prepared_response_ref']
            response = client.get('/api/__test__/attachment-prepared-response/' + key).json()
            current[1] = 12
            assert client.get('/api/__test__/attachment-prepared-response/' + key).status_code == 409
            current[1] = 11
        assert response['experimental_prepared_display'] is True
        assert response['nucleotides']
        if response_mode != 'display':
            assert response['experimental_prepared_response'] is True
            changed = after.model_copy(deep=True)
            changed.metadata.name += ' changed'
            current[0] = changed
            invalidated = client.get('/api/design?include_geometry=true').json()
            assert not invalidated.get('experimental_prepared_response')
            assert not invalidated.get('experimental_prepared_response_ref')
            if response_mode == 'client':
                assert client.get('/api/__test__/attachment-prepared-response/' + key).status_code == 409
            current[0] = after
        def changed_provider(self, *args, **kwargs):
            self.key = 'different-provider'
        monkeypatch.setattr(DisplayResult, '__init__', changed_provider)
        response = client.get('/api/design?include_geometry=true').json()
        assert not response.get('experimental_prepared_display')
