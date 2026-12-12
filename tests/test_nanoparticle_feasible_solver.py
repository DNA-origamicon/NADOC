"""Rigid closure and exclusion oracles for the bounded feasibility kernel."""

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from backend.core.nanoparticle_feasible_solver import _RigidProblem, feasible_poses

pytestmark = pytest.mark.headless


def assert_valid(result, local, roots, lengths):
    pose = result["pose"]
    sites = np.asarray(local) @ pose[:3, :3].T + pose[:3, 3]
    assert np.linalg.norm(sites - roots, axis=1) == pytest.approx(lengths, abs=1e-6)
    assert pose[:3, :3].T @ pose[:3, :3] == pytest.approx(np.eye(3), abs=1e-12)
    assert np.linalg.det(pose[:3, :3]) == pytest.approx(1.0, abs=1e-12)
    assert pose[3] == pytest.approx([0, 0, 0, 1])


@pytest.mark.parametrize("count", [1, 2, 3, 4, 8])
def test_valid_existing_pose_returns_unchanged_without_search(count):
    local = np.array([[1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0],
                      [0, 0, 1], [0, 0, -1], [.6, .8, 0], [.8, 0, .6]])[:count]
    roots = local + [0, 0, -4]
    initial = np.eye(4)
    calls = []

    def clear(pose):
        calls.append(pose.copy())
        return [1.0]

    proposals = feasible_poses(initial, local, roots, np.full(count, 4.0), constraints=clear)
    assert calls == []  # The generator does no speculative work before consumption.
    result = next(proposals)
    assert result["pose"] == pytest.approx(initial, abs=1e-12)
    assert len(calls) == 1
    assert_valid(result, local, roots, np.full(count, 4.0))
    proposals.close()
    assert len(calls) == 1


def test_two_anchor_closure_and_sphere_exclusion_from_colliding_start():
    local = np.array([[-1.0, 0, 0], [1.0, 0, 0]])
    roots = local + [0, 0, -3]
    initial = np.eye(4)
    initial[:3, 3] = [0.2, 0, 0]

    def exclusion(pose):
        return [np.linalg.norm(pose[:3, 3]) - 0.8]

    result = next(feasible_poses(initial, local, roots, [3, 3], constraints=exclusion))
    assert_valid(result, local, roots, [3, 3])
    assert min(exclusion(result["pose"])) >= -1e-6
    assert result["constraint_evaluations"] < 500


def test_two_anchors_and_cylinder_exclusion():
    local = np.array([[-1.0, 0, 0], [1.0, 0, 0]])
    roots = local + [0, 0, -3]
    initial = np.eye(4)
    initial[:3, 3] = [0.1, 0.1, 0]

    def exclusion(pose):
        # Infinite z-axis cylinder, including the NP sphere radius in 0.9.
        return [np.linalg.norm(pose[:2, 3]) - 0.9]

    result = next(feasible_poses(initial, local, roots, [3, 3], constraints=exclusion))
    assert_valid(result, local, roots, [3, 3])
    assert min(exclusion(result["pose"])) >= -1e-6


def test_root_direction_band_is_hard_constraint():
    local = np.array([[1.0, 0, 0]])
    roots = np.zeros((1, 3))
    band = (np.array([0.0, 0, 1.0]), 0.8, 0.95)
    result = next(feasible_poses(np.eye(4), local, roots, [2], constraints=lambda p: [], bands=[band]))
    assert_valid(result, local, roots, [2])
    ray = result["pose"][:3, :3] @ local[0] + result["pose"][:3, 3]
    assert 0.8 - 1e-6 <= ray[2] / np.linalg.norm(ray) <= 0.95 + 1e-6


@pytest.mark.parametrize("count", [1, 2, 3, 4, 8])
def test_fixed_center_solve_can_have_more_links_than_rotation_variables(count):
    local = np.array([[1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0],
                      [0, 0, 1], [0, 0, -1], [.6, .8, 0], [.8, 0, .6]], dtype=float)[:count]
    rotation = Rotation.from_rotvec([0.18, -0.13, 0.2]).as_matrix()
    roots = local @ rotation.T + [0, 0, -3]
    result = next(feasible_poses(np.eye(4), local, roots, np.full(count, 3.0),
                                 constraints=lambda p: [], fixed_center=True))
    assert_valid(result, local, roots, np.full(count, 3.0))
    assert np.array_equal(result["pose"][:3, 3], np.zeros(3))


def test_impossible_reach_and_constant_exclusion_yield_nothing():
    assert list(feasible_poses(np.eye(4), [[0, 0, 0], [0, 0, 0]],
                              [[0, 0, 0], [10, 0, 0]], [1, 1], constraints=lambda p: [])) == []
    calls = 0

    def blocked(pose):
        nonlocal calls
        calls += 1
        return [-1.0]

    assert list(feasible_poses(np.eye(4), [[1, 0, 0]], [[0, 0, 0]], [1],
                              constraints=blocked, starts=2, iterations=8)) == []
    assert calls < 200


def test_anchor_permutation_retains_deterministic_first_solution():
    initial = np.eye(4)
    initial[:3, 3] = [0.2, 0.3, 0.4]
    local = np.array([[-1.0, 0, 0], [1.0, 0, 0]])
    roots = local + [0, 0, -3]
    a = next(feasible_poses(initial, local, roots, [3, 3], constraints=lambda p: []))
    b = next(feasible_poses(initial, local[::-1], roots[::-1], [3, 3], constraints=lambda p: []))
    assert a["pose"] == pytest.approx(b["pose"], abs=1e-12)


@pytest.mark.parametrize("rotation", [[0, 0, 0], [0.3, -0.2, 0.4]])
def test_analytic_link_and_band_jacobians_match_independent_differences(rotation):
    initial = np.eye(4)
    local = np.array([[1.2, 0.5, -0.3], [-0.4, 0.7, 1.1]])
    roots = np.array([[0.2, -0.3, -2.0], [1.0, 0.1, -1.5]])
    bands = [(np.array([0.0, 0, 1.0]), -0.2, 0.8), None]
    problem = _RigidProblem(initial, local, roots, np.array([2.0, 2.5]), bands, False)
    x = problem.coordinates(initial)
    x[3:] = np.asarray(rotation) * problem.scale
    observed = problem.cheap_jacobian(x)
    h = 1e-6
    expected = np.column_stack([
        (problem.cheap_values(x + np.eye(len(x))[i] * h)
         - problem.cheap_values(x - np.eye(len(x))[i] * h)) / (2 * h)
        for i in range(len(x))
    ])
    assert observed == pytest.approx(expected, abs=2e-8)


def test_nonfinite_or_nonrigid_inputs_are_rejected():
    for initial in [np.full((4, 4), np.nan), np.diag([2.0, 1, 1, 1])]:
        with pytest.raises(ValueError):
            list(feasible_poses(initial, [[1, 0, 0]], [[0, 0, 0]], [1], constraints=lambda p: []))
