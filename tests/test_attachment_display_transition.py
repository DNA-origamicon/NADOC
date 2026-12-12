import pytest

from backend.api.attachment_display_transition import prepare, try_prepare
from backend.api.display_result_cache import DisplayResult
from backend.core.design_geometry import (
    _geometry_for_design, _compact_geometry_from_nucleotides, _positions_for_design,
    deformed_helix_axes, _apply_ovhg_rotations_to_axes,
)
from tests.test_attachment_geometry_dependencies import attachment as attachment_fixture

attachment = attachment_fixture

pytestmark = [pytest.mark.headless, pytest.mark.slow]


def native_payload(design, compact=True):
    from backend.api.crud import _has_effective_display_pose
    records = _geometry_for_design(design)
    axes = deformed_helix_axes(design)
    _apply_ovhg_rotations_to_axes(design, axes, records)
    result = {'helix_axes': axes}
    result.update({'nucleotides_compact': _compact_geometry_from_nucleotides(records)} if compact
                  else {'nucleotides': records})
    if _has_effective_display_pose(design):
        straight = design.model_copy(update={'deformations': [], 'cluster_transforms': []})
        positions, axes = _positions_for_design(straight)
        result.update(straight_positions_by_helix=positions, straight_helix_axes=axes)
    return result


@pytest.mark.parametrize('reverse', [False, True])
@pytest.mark.parametrize('compact', [False, True])
def test_staged_geometry_matches_full_native_and_only_saves_on_publication(attachment, tmp_path, monkeypatch, reverse, compact):
    monkeypatch.setenv('NADOC_DISPLAY_CACHE_DIR', str(tmp_path))
    before, after = attachment[::-1] if reverse else attachment
    baseline = DisplayResult(before, route='embedded', compact=compact, straight=None, measured=True)
    baseline.save(native_payload(before, compact))
    staged = prepare(before, after)
    assert staged is not None
    assert staged.cache.load() is None
    expected = native_payload(after)
    assert staged.payload.keys() == expected.keys()
    for field in expected:
        if field.endswith('axes'):
            order = lambda rows: sorted(rows, key=lambda r: r['helix_id'])
            assert order(staged.payload[field]) == order(expected[field])
        else:
            assert staged.payload[field] == expected[field]
    staged.publish()
    assert staged.cache.load() == staged.payload
    delta = staged.delta
    assert delta['geometry_delta']['base_key'] == baseline.key
    assert delta['geometry_key'] == staged.cache.key
    scope = set(delta['geometry_delta']['changed_helix_ids'])
    base = native_payload(before)
    if 'straight_positions_by_helix' not in base:
        base['straight_positions_by_helix'] = _positions_for_design(
            before.model_copy(update={'deformations': [], 'cluster_transforms': []}))[0]
    for field in ('nucleotides_compact', 'straight_positions_by_helix'):
        if field not in expected:
            continue
        merged = {**{k: v for k, v in base.get(field, {}).items() if k not in scope}, **delta[field]}
        assert merged == expected[field]


def test_cold_cache_and_unsupported_changes_keep_native_fallback(attachment, tmp_path, monkeypatch):
    monkeypatch.setenv('NADOC_DISPLAY_CACHE_DIR', str(tmp_path))
    before, after = attachment
    assert prepare(before, after) is None
    assert prepare(before, after.model_copy(update={'id': 'another-document'})) is None


def test_optional_preparation_failure_does_not_reject_native_edit(attachment, monkeypatch):
    from backend.api import attachment_display_transition as module
    monkeypatch.setattr(module, 'prepare', lambda *_: (_ for _ in ()).throw(ValueError('cache error')))
    assert try_prepare(*attachment) is None


def test_cache_failure_after_commit_is_nonfatal(monkeypatch):
    from backend.api.attachment_display_transition import PreparedDisplay
    from types import SimpleNamespace
    def fail(_):
        raise RuntimeError('cache write failed')
    cache = SimpleNamespace(save=fail, status='miss')
    PreparedDisplay(cache, {}, 1, 1).publish()
    assert cache.status == 'unavailable'


def test_transition_is_bound_to_committed_source_and_revision(attachment, tmp_path, monkeypatch):
    from backend.api import state, doc_context
    from backend.api.attachment_display_transition import adopt_transition, transition_for
    from uuid import uuid4
    monkeypatch.setenv('NADOC_DISPLAY_CACHE_DIR', str(tmp_path))
    before, after = attachment
    baseline = DisplayResult(before, route='embedded', compact=True, straight=None, measured=True)
    baseline.save(native_payload(before))
    staged = prepare(before, after)
    doc = '__delta_test_' + str(uuid4()); token = doc_context.set_current_doc(doc)
    try:
        state.load_design(after)
        revision = state.revision()
        adopt_transition(before, revision, staged)
        assert transition_for(after, baseline.key) is None
        adopt_transition(after, revision, staged)
        assert transition_for(after, baseline.key) == staged.delta
        assert transition_for(after, 'wrong') is None
        assert transition_for(after.model_copy(deep=True), baseline.key) is None
        with state._lock:
            state._bump_revision(state._session())
        assert transition_for(after, baseline.key) is None
        with state._lock:
            state._sessions.pop(doc, None)
        adopt_transition(after, revision, staged)
        assert doc not in state._sessions
    finally:
        with state._lock:
            state._sessions.pop(doc, None)
        doc_context.reset_current_doc(token)
