"""Identical read-only inputs may be reused, but recipes and gates still run."""
from contextvars import Context
from types import SimpleNamespace

import numpy as np
import pytest

from backend.core import join_construction_cache as cache


def test_input_cache_is_exact_request_owned_bounded_and_exception_safe(monkeypatch):
    from backend.core.part_history_contract import create_empty_part
    calls = []
    def build(design):
        calls.append(design.metadata.name)
        return SimpleNamespace(atoms=[object()], bonds=[])
    monkeypatch.setattr('backend.core.atomistic.build_atomistic_model', build)
    design = create_empty_part('Join inputs', 'SQUARE')
    with pytest.raises(ValueError, match='cancelled'):
        with cache.construction_cache():
            model, ranks = cache.cutting_model(design)
            assert cache.cutting_model(design.model_copy(deep=True))[0] is model
            assert cache.cutting_model(design)[1] is ranks
            assert len(calls) == 1
            # A separate execution context must never borrow this request's data.
            assert Context().run(cache.cutting_model, design)[0] is not model
            changed = design.model_copy(update={'metadata': design.metadata.model_copy(update={'name': 'Changed input'})})
            assert cache.cutting_model(changed)[0] is not model
            assert cache.cutting_model(design)[0] is not model  # one-entry bound
            raise ValueError('cancelled')
    assert cache._current.get() is None
    assert cache.cutting_model(design)[1] is None
    with cache.construction_cache():
        monkeypatch.setattr(cache, 'MAX_BYTES', 1)
        a, ranks = cache.cutting_model(design)
        assert ranks is None and cache.cutting_model(design)[0] is not a


def test_corner_ranks_keep_alternatives_and_detach_receipts(monkeypatch):
    from backend.core.join_angle_offsets import AngleCornerOffsets
    selector = object.__new__(AngleCornerOffsets)
    selector.choices, selector.rank_cache = {}, {}
    selector.digest = 'square-library'
    calls = []
    def rank(*args):
        calls.append(1)
        return [((), ((0, 8), 8, (12, 30), 12, (2, 3), {'template': str(i)}))
                for i in range(2)], {}, 90.
    monkeypatch.setattr(selector, '_rank', rank)
    pair = dict(host='h', stem='s', side=-1, center=np.array([1., 2., 3.]))
    plan = dict(u=np.array([1., 0., 0.]), v=np.array([0., 1., 0.]),
                spans={'h': (0, 30), 's': (0, 30)})
    a = selector.select(pair, plan, {}, None, 8)
    a[-1]['override'] = True
    selector.choices = {'h|s|-1': 1}
    b = selector.select(pair, plan, {}, None, 8)
    assert len(calls) == 1 and b[-1]['template'] == '1'
    assert b[-1]['candidate_index'] == 1 and 'override' not in b[-1]
    selector.choices = {}
    assert 'override' not in selector.select(pair, plan, {}, None, 8)[-1]
    changed = {**pair, 'center': pair['center'].copy()}
    changed['center'][0] = np.nextafter(changed['center'][0], np.inf)
    selector.select(changed, plan, {}, None, 8)
    selector.select(pair, plan, {}, None, 7)
    assert len(calls) == 3  # neither subatomic changes nor count limits match
    selector.digest = 'honeycomb-library'
    selector.select(pair, plan, {}, None, 8)
    assert len(calls) == 4  # canonical families must not share cached candidates
