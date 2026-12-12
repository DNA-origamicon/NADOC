"""Bounded fitting work preserves exact closure, exclusions and recovery."""

from types import SimpleNamespace
import numpy as np
import pytest
import backend.core.nanoparticle_distal_solver as solver

pytestmark = pytest.mark.headless


def test_distance_bound_does_not_repeat_molecular_evaluation(monkeypatch):
    calls = []
    initial = np.eye(4)
    initial[:3, 3] = [0, 0, 3]

    def constraints(pose):
        calls.append(pose.copy())
        return np.array([1.0])

    def minimize(fun, x, *, constraints, **kwargs):
        gaps = constraints[1]["fun"]
        a = gaps(x)
        y = x.copy()
        y[6] -= 0.1
        b = gaps(y)
        assert b[0] == pytest.approx(a[0] + 0.1)
        assert np.array_equal(a[1:], b[1:])
        gaps(x.copy())
        assert len(calls) == 1
        y[0] += 0.01
        gaps(y)
        assert len(calls) == 2
        return SimpleNamespace(x=x, success=True)

    monkeypatch.setattr(solver, "minimize", minimize)
    for _ in range(2):
        calls.clear()
        result = solver.distal_poses(
            initial,
            [[0, 0, -1]],
            [[0, 0, 0]],
            [2],
            starts=1,
            pose_constraints=constraints,
        )
        assert result
        assert len(calls) == 2  # acceptance reuses the exact pose, too


def test_proven_distance_bound_reuses_all_starts_for_clearance(monkeypatch):
    initial = np.eye(4)
    initial[:3, 3] = [0, 0, 3]
    bounds_seen = []

    def minimize(fun, x, *, bounds, **kwargs):
        bounds_seen.append(bounds[-1])
        # Known exact global distance maximum for R=1, L=2.
        return SimpleNamespace(
            x=np.array([0.0, 0.0, 3.0, 0.0, 0.0, 0.0, 3.0]), success=True
        )

    monkeypatch.setattr(solver, "minimize", minimize)
    result = solver.distal_poses(
        initial,
        [[0, 0, -1]] * 2,
        [[0, 0, 0]] * 2,
        [2] * 2,
        starts=4,
        bundle_clearance=lambda pose: pose[2, 3],
    )
    assert result
    assert bounds_seen == [(0.0, 3.0)] + [(3.0 - 1e-5, 3.0)] * 4
    assert result[0]["nearest_anchor_nm"] == pytest.approx(3.0)


def test_feasible_pose_below_upper_bound_keeps_distance_search(monkeypatch):
    calls = []

    def minimize(fun, x, *, bounds, **kwargs):
        calls.append(bounds[-1])
        # Center at the root closes a unit local joint + unit link, but is
        # below the distance upper bound of 2. It cannot justify the shortcut.
        return SimpleNamespace(x=np.zeros(7), success=True)

    monkeypatch.setattr(solver, "minimize", minimize)
    result = solver.distal_poses(
        np.eye(4),
        [[1, 0, 0]] * 2,
        [[0, 0, 0]] * 2,
        [1] * 2,
        starts=4,
        bundle_clearance=lambda pose: 0.0,
    )
    assert result
    assert calls == [(0.0, 2.0)] * 8  # primary plus refinement for every start


def test_short_search_retains_long_recovery_when_all_starts_fail(monkeypatch):
    budgets = []

    def minimize(fun, x, *, options, **kwargs):
        budgets.append(options["maxiter"])
        # Short passes fail closure; the recovery yields an exact unit link.
        x = np.zeros(7)
        if options["maxiter"] == 100:
            x[0] = 10
        return SimpleNamespace(x=x, success=True)

    monkeypatch.setattr(solver, "minimize", minimize)
    result = solver.distal_poses(np.eye(4), [[1, 0, 0]], [[0, 0, 0]], [1], starts=3)
    assert result
    assert budgets == [100] * 3 + [500] * 3


def test_extended_manifold_keeps_molecular_and_core_exclusions():
    result = solver.distal_poses(
        np.eye(4),
        [[1, 0, 0]],
        [[0, 0, 0]],
        [2],
        obstacles=[[-3, 0, 0]],
        exclusion=1,
        starts=6,
        bundle_clearance=lambda p: -p[0, 3],
        pose_constraints=lambda p: np.array([p[1, 3] - 0.5]),
    )
    assert result
    for row in result:
        p = row["pose"]
        assert np.linalg.norm(p[:3, 3]) == pytest.approx(3, abs=1e-6)
        assert np.linalg.norm(p[:3, :3] @ [1, 0, 0] + p[:3, 3]) == pytest.approx(
            2, abs=1e-6
        )
        assert np.linalg.norm(p[:3, 3] - [-3, 0, 0]) >= 1 - 1e-6
        assert p[1, 3] >= 0.5 - 1e-6


def test_blocked_full_extension_falls_back_to_shorter_feasible_pose():
    result = solver.distal_poses(
        np.eye(4),
        [[1, 0, 0]],
        [[0, 0, 0]],
        [2],
        starts=4,
        bundle_clearance=lambda p: p[2, 3],
        pose_constraints=lambda p: np.array([2.5 - np.linalg.norm(p[:3, 3])]),
    )
    assert result
    assert result[0]["nearest_anchor_nm"] == pytest.approx(2.5, abs=3e-5)


def test_extended_pose_reuses_exact_rotations_without_merging_perturbations(monkeypatch):
    original = solver.Rotation
    calls = []

    class CountRotations:
        from_matrix = staticmethod(original.from_matrix)
        random = staticmethod(original.random)

        @staticmethod
        def from_rotvec(value):
            calls.append(tuple(value))
            return original.from_rotvec(value)

    def minimize(fun, x, *, constraints, **kwargs):
        fun(x)
        constraints[0]['fun'](x)
        count = len(calls)
        fun(x.copy())
        constraints[0]['fun'](x.copy())
        assert len(calls) == count
        changed = x.copy()
        changed[0] += 1e-8
        fun(changed)
        assert len(calls) > count
        return SimpleNamespace(x=x, success=True)

    monkeypatch.setattr(solver, 'Rotation', CountRotations)
    monkeypatch.setattr(solver, 'minimize', minimize)
    for _ in range(2):
        calls.clear()
        result = solver.distal_poses(np.eye(4), [[1, 0, 0]], [[0, 0, 0]], [2],
            starts=1, bundle_clearance=lambda p: float(p[2, 3]),
            pose_constraints=lambda p: [1.0])
        assert result and calls  # cache belongs to this solve only
