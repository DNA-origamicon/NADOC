"""Exact bridge input reuse retains native output, aliasing and scope."""
from copy import deepcopy
from types import SimpleNamespace
import pytest
from backend.core import atomistic_minimisers as bridge
from backend.core.overhang_root_cache import root_cache_scope

pytestmark = pytest.mark.headless


def test_bridge_reuse_is_exact_and_scoped(monkeypatch):
    atoms = [SimpleNamespace(x=x, y=y, z=z) for x, y, z in
             [(0., 0., 0.), (.14, .02, 0.), (.3, 0., 0.), (.45, .03, 0.),
              (.6, 0., 0.), (.3, .1, .02), (.3, -.1, -.02)]]
    source, target = {"C3'": 0, "O3'": 1}, {'P': 2, "O5'": 3, "C5'": 4, 'OP1': 5, 'OP2': 6}
    calls = []
    minimize = bridge._scipy_minimize
    def counted(*args, **kwargs):
        calls.append(1)
        return minimize(*args, **kwargs)
    monkeypatch.setattr(bridge, '_scipy_minimize', counted)

    @root_cache_scope
    def run():
        first, second = deepcopy(atoms), deepcopy(atoms)
        bridge._minimize_backbone_bridge(first, source, target)
        bridge._minimize_backbone_bridge(second, source, target)
        assert first == second and len(calls) == 1
        altered = deepcopy(atoms)
        altered[0].x += 1e-12
        bridge._minimize_backbone_bridge(altered, source, target)
        assert len(calls) == 2
        bridge._minimize_backbone_bridge(deepcopy(atoms), source, {**target, 'OP2': 5})
        assert len(calls) == 3  # Same coordinates require distinct atom aliasing.
    run()
    bridge._minimize_backbone_bridge(deepcopy(atoms), source, target)
    assert len(calls) == 4
