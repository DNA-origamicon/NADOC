"""Numerical-only candidate checks; no molecular model is authored."""
import numpy as np
import pytest
from scipy.spatial.transform import Rotation
from experiments.corner_fast_fit import bridge_seed, fit_bridge


def test_seed_is_noncollinear_and_frame_equivariant():
    a, b, normal = np.zeros(3), np.array([.4, 0, 0]), np.array([0, 1., 0])
    seed = bridge_seed(a, b, normal).reshape(3, 3)
    assert np.max(np.abs(seed[:, 1])) > .01
    rotation = Rotation.from_rotvec([.4, -.1, .7]).as_matrix()
    translation = np.array([10., -5., 3.])
    moved = bridge_seed(rotation @ a + translation, rotation @ b + translation,
                        rotation @ normal).reshape(3, 3)
    np.testing.assert_allclose(moved, seed @ rotation.T + translation, atol=1e-12)


def test_bridge_fit_is_finite_and_improves_seed():
    from backend.core.corner_seam_bridge_math import bridge_cost
    a, b, normal = np.zeros(3), np.array([.4, 0, 0]), np.array([0, 1., 0])
    seed = bridge_seed(a, b, normal).reshape(3, 3)
    fit = fit_bridge(a, b, normal)
    assert np.isfinite(fit.x).all()
    assert fit.fun < bridge_cost(a, *seed, b)
    assert fit.nit <= 80


def test_degenerate_seed_is_explicitly_refused():
    with pytest.raises(ValueError, match='Coincident'):
        bridge_seed(np.zeros(3), np.zeros(3), np.ones(3))
    with pytest.raises(ValueError, match='Degenerate'):
        bridge_seed(np.zeros(3), np.ones(3), np.ones(3))


def test_seed_is_three_dimensional_to_avoid_planar_stationary_points():
    points = np.vstack([np.zeros(3), bridge_seed(np.zeros(3), np.array([.4, 0, 0]),
                                                np.array([0., 1., 0.])).reshape(3, 3), [.4, 0, 0]])
    assert np.linalg.matrix_rank(points - points.mean(axis=0)) == 3


def test_component_screen_rejects_overstretched_chain():
    from types import SimpleNamespace
    from experiments.corner_fast_fit import component_screen
    xyz = np.array([[i * .3, 0., 0.] for i in range(5)])
    problem = SimpleNamespace(coordinates=lambda x: (xyz, None), bridges=np.array([[0,1,2,3,4]]))
    assert not component_screen(problem, np.zeros(1))


def test_adaptive_fit_stops_only_when_screen_accepts(monkeypatch):
    from types import SimpleNamespace
    import experiments.corner_fast_fit as candidate
    observed = []
    def optimizer(fun, x0, **kwargs):
        for i in range(16):
            try:
                kwargs['callback'](SimpleNamespace(x=x0))
            except StopIteration:
                observed.append(i + 1)
                break
        return SimpleNamespace(x=x0, nit=i+1)
    monkeypatch.setattr(candidate, 'minimize', optimizer)
    monkeypatch.setattr(candidate, 'component_screen', lambda p, x: False)
    problem = SimpleNamespace(objective=None, x0=np.zeros(1))
    _, report = candidate.fit_component(problem)
    assert not report['stopped_on_screen'] and observed == []
    monkeypatch.setattr(candidate, 'component_screen', lambda p, x: True)
    _, report = candidate.fit_component(problem)
    assert report['stopped_on_screen'] and observed == [8]


def test_component_screen_accepts_closed_chain_and_rejects_contacts():
    from types import SimpleNamespace
    from experiments.corner_fast_fit import component_screen
    a, b = np.zeros(3), np.array([.4, 0., 0.])
    fit = fit_bridge(a, b, np.array([0., 1., 0.]))
    xyz = np.vstack([a, fit.x.reshape(3, 3), b])
    problem = SimpleNamespace(coordinates=lambda x: (xyz, None),
        bridges=np.array([[0, 1, 2, 3, 4]]), pairs=np.empty((0, 2), dtype=int),
        environment=None, movable=np.array([1,2,3]))
    assert component_screen(problem, fit.x)
    problem.environment = SimpleNamespace(n=1, _neighbours=lambda p, r: [[0], [], []])
    assert not component_screen(problem, fit.x)
