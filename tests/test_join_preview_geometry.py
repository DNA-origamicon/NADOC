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
