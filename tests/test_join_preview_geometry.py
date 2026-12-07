"""Source ownership, bounded reuse, and honest exact-library fallbacks."""
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from backend.api import join_preview_geometry as preview
from backend.api.doc_context import _current_doc


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(preview, '_entries', preview.OrderedDict())
    native_key = preview.cache.key_for
    monkeypatch.setattr(preview.cache, 'key_for', lambda design:
                        design.fingerprint if isinstance(design, SimpleNamespace) else native_key(design))


def test_geometry_handoff_is_copy_isolated_and_bound_to_document_revision_and_provider():
    candidate = SimpleNamespace(fingerprint='geometry-and-provider-v1')
    packet = {'nucleotides': [{'backbone_position': [1., 2., 3.]}]}
    assert preview.remember('checked', 'source', 4, candidate, packet)
    packet['nucleotides'].clear()
    first = preview.resolve('checked', 'source', 4, candidate)
    first['nucleotides'].clear()
    assert preview.resolve('checked', 'source', 4, candidate)['nucleotides']
    doc = _current_doc.set('another-document')
    try:
        assert preview.resolve('checked', 'source', 4, candidate) is None
    finally:
        _current_doc.reset(doc)
    for design_id, revision, fingerprint in [('other', 4, candidate.fingerprint),
            ('source', 5, candidate.fingerprint), ('source', 4, 'changed-provider-or-geometry')]:
        with pytest.raises(HTTPException) as error:
            preview.resolve('checked', design_id, revision, SimpleNamespace(fingerprint=fingerprint))
        assert error.value.status_code == 409
    preview.forget('checked')
    assert preview.resolve('checked', 'source', 4, candidate) is None


def test_late_preview_does_not_erase_newer_solution_and_cache_is_bounded(monkeypatch):
    candidate = SimpleNamespace(fingerprint='same')
    monkeypatch.setattr(preview, 'MAX_ENTRIES', 2)
    for token in ('newer', 'older'):
        assert preview.remember(token, 'source', 4, candidate, {'token': token})
    assert preview.resolve('newer', 'source', 4, candidate)['token'] == 'newer'
    preview.remember('third', 'source', 4, candidate, {})
    assert preview.resolve('newer', 'source', 4, candidate) is None
    monkeypatch.setattr(preview, 'MAX_BYTES', 1)
    assert not preview.remember('oversize', 'source', 4, candidate, {'too': 'large'})
    monkeypatch.setattr(preview, 'monotonic', lambda: float('inf'))
    assert preview.resolve('third', 'source', 4, candidate) is None


def test_prepared_native_result_is_owned_copy_and_refuses_changed_provider(monkeypatch):
    from backend.core.part_history_contract import create_empty_part
    native = create_empty_part('Prepared cache ownership', 'SQUARE')
    preview.remember('checked', native.id, 4, native, {'nucleotides': []},
                     native_result=native, report={'valid': True})
    result, report, geometry = preview.prepared('checked', native.id, 4)
    assert result == native and result is not native
    assert report == {'valid': True} and geometry == {'nucleotides': []}
    report['valid'] = False
    assert preview.prepared('checked', native.id, 4)[1]['valid'] is True
    original_key = preview.cache.key_for
    monkeypatch.setattr(preview.cache, 'key_for', lambda design: original_key(design) + '-provider-changed')
    with pytest.raises(HTTPException) as error:
        preview.prepared('checked', native.id, 4)
    assert error.value.status_code == 409


def test_lookup_uses_corner_worker_without_topology_repair_and_checks_source(monkeypatch):
    from backend.api import corner_library_worker
    from backend.library import corner_validated_result
    monkeypatch.setattr(corner_validated_result, 'geometry_for_apply', lambda _: None)
    monkeypatch.setattr(preview.state, 'get_or_404', lambda: SimpleNamespace(id='source'))
    monkeypatch.setattr(preview.state, 'revision', lambda: 4)
    calls = []
    def evaluate(design, angle, check, emit, **options):
        check()
        calls.append((angle, options))
        return dict(status='unverified', provider='loaded', matched=3, total=4,
                    fallback_reason='exact-library-miss')
    monkeypatch.setattr(corner_library_worker, 'evaluate', evaluate)
    body = SimpleNamespace(expected_design_id='source', expected_revision=4)
    report = preview.lookup(object(), body)
    assert report['matched'] == 3 and report['fallback_reason'] == 'exact-library-miss'
    assert calls == [(90., {'timeout': 30, 'allow_repair': False})]
    monkeypatch.setattr(preview.state, 'revision', lambda: 5)
    with pytest.raises(HTTPException) as error:
        preview.lookup(object(), body)
    assert error.value.status_code == 409 and len(calls) == 1


def test_busy_library_worker_uses_native_fallback_without_spawning_more(monkeypatch):
    from backend.library import corner_validated_result
    monkeypatch.setattr(corner_validated_result, 'geometry_for_apply', lambda _: None)
    monkeypatch.setattr(preview.state, 'get_or_404', lambda: SimpleNamespace(id='source'))
    monkeypatch.setattr(preview.state, 'revision', lambda: 4)
    with preview._lookup_slot:
        report = preview.lookup(object(), SimpleNamespace(expected_design_id='source', expected_revision=4))
    assert report == dict(status='unverified', fallback_reason='library-worker-busy')


def test_join_history_loads_right_angle_corner_shards(monkeypatch):
    from backend.library.corner_preview_library import corner_angles
    from backend.core import part_history_proof
    monkeypatch.setattr(part_history_proof, 'command_rows', lambda *_: [
        (None, 'corner', {'angle_deg': 45}),
        (None, 'cluster-join', {'method': 'end_to_side', 'fixed_cluster_id': 'host'}),
        (None, 'cluster-join', {'method': 'standard'}),
    ])
    assert corner_angles(SimpleNamespace(feature_log=[SimpleNamespace(children=[])])) == {45., 90.}


@pytest.mark.slow
def test_missing_corner_table_reports_fallback_without_repair_or_unfit_display(monkeypatch, tmp_path):
    from tests.test_corner_library_preview import candidate
    from backend.api.corner_library_preview import run
    import experiments.corner_campaign_repair as repair
    design = candidate()
    original = design.model_dump_json()
    monkeypatch.setenv('NADOC_CORNER_PREVIEW_LIBRARY', str(tmp_path))
    monkeypatch.setattr(repair, 'repair', lambda *a, **k: pytest.fail('Join cannot run diagnostic repairs'))
    events = []
    result = run(design, 90., events.append, allow_repair=False)
    assert result['status'] == 'unverified'
    assert result['provider'] == 'unavailable'
    assert result['fallback_reason'] == 'exact-library-miss'
    assert result['matched'] == 0 and result['total'] == 6
    assert events == [] and design.model_dump_json() == original


def test_solved_preview_requires_same_owner_provider_and_commit_certificate(monkeypatch):
    from backend.api import part_join_preview
    from backend.core.part_history_contract import create_empty_part
    native = create_empty_part('Reusable native solve', 'SQUARE')
    checks = {'join_clashes': 0, 'ring_piercings': 0, 'max_seam_bond_nm': .16}
    monkeypatch.setattr(part_join_preview, '_pending', part_join_preview.OrderedDict())
    preview.remember('token', native.id, 4, native, {'nucleotides': [[1, 2, 3]]},
                     native_result=native, report={'valid': True, 'geometry': checks})
    assert preview.solved_preview('token', native.id, 4) is None
    part_join_preview.remember('token', native.id, 4, {'corner_geometry': checks})
    result = preview.solved_preview('token', native.id, 4)
    assert result['reused_native_solution'] and result['prepared_geometry']
    result['native_preview']['nucleotides'].clear()
    assert preview.solved_preview('token', native.id, 4)['native_preview']['nucleotides']
    for token, owner, revision in [('different-settings', native.id, 4),
                                    ('token', 'another-source', 4), ('token', native.id, 5)]:
        assert preview.solved_preview(token, owner, revision) is None
    doc = _current_doc.set('other-doc')
    try:
        assert preview.solved_preview('token', native.id, 4) is None
    finally:
        _current_doc.reset(doc)
    original_key = preview.cache.key_for
    monkeypatch.setattr(preview.cache, 'key_for', lambda design: original_key(design) + '-new-provider')
    assert preview.solved_preview('token', native.id, 4) is None


def test_solved_preview_never_reuses_failed_checks_or_expired_geometry(monkeypatch):
    from backend.api import part_join_preview
    from backend.core.part_history_contract import create_empty_part
    native = create_empty_part('Rejected native solve', 'SQUARE')
    monkeypatch.setattr(part_join_preview, '_pending', part_join_preview.OrderedDict())
    part_join_preview.remember('token', native.id, 4, {'corner_geometry': {'passed': True}})
    for report in ({'valid': False, 'geometry': {'passed': True}},
                   {'valid': True, 'geometry': {'passed': False}}):
        preview.remember('token', native.id, 4, native, {}, native_result=native, report=report)
        assert preview.solved_preview('token', native.id, 4) is None
    preview.remember('token', native.id, 4, native, {}, native_result=native,
                     report={'valid': True, 'geometry': {'passed': True}})
    monkeypatch.setattr(preview, 'monotonic', lambda: float('inf'))
    assert preview.solved_preview('token', native.id, 4) is None
