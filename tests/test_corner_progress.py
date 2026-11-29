from types import SimpleNamespace

from backend.api.corner_progress import projection_detail


def test_reports_actual_both_view_cache_hits_and_partial_misses(monkeypatch):
    source = SimpleNamespace(model_copy=lambda **kwargs: object())
    values = iter([True, True, True, False])
    monkeypatch.setattr('backend.core.corner_seam_projection.prepare_cached_projection', lambda _: next(values))
    assert 'Exact cached placements found' in projection_detail(source)
    assert 'No complete cached placement' in projection_detail(source)
