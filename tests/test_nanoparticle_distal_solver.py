"""Distance objective, hard closure and collision constraints for the candidate."""

import numpy as np
import pytest
from experiments.nanoparticle_distal_solver import distal_poses

pytestmark = [pytest.mark.headless, pytest.mark.slow]


@pytest.mark.parametrize("count", [1, 2, 3, 4])
def test_all_links_close_and_nearest_root_distance_improves(count):
    # Known feasible rigid pose with distinct graft sites and root positions.
    local = np.array(
        [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, -1.0, 0.0]]
    )[:count]
    roots = local + np.array([0.0, 0.0, -4.0])
    initial = np.eye(4)
    result = distal_poses(initial, local, roots, np.full(count, 4.0), starts=8)
    assert result
    best = result[0]
    pose = best["pose"]
    sites = local @ pose[:3, :3].T + pose[:3, 3]
    assert np.linalg.norm(sites - roots, axis=1) == pytest.approx(
        np.full(count, 4.0), abs=1e-6
    )
    assert best["nearest_anchor_nm"] >= np.linalg.norm(roots, axis=1).min() - 1e-6
    assert best["nearest_anchor_nm"] <= 5.0 + 1e-6
    assert np.linalg.det(pose[:3, :3]) == pytest.approx(1.0)
    if count == 1:
        assert best["nearest_anchor_nm"] == pytest.approx(5.0, abs=1e-6)


def test_two_anchor_known_optimum_and_permutation_invariance():
    local = np.array([[0.0, 0.0, -2.0], [0.0, 0.0, -2.0]])
    roots = np.array([[-3.0, 0.0, 0.0], [3.0, 0.0, 0.0]])
    initial = np.eye(4)
    expected = np.sqrt(3**2 + (np.sqrt(5**2 - 3**2) + 2) ** 2)
    a = distal_poses(initial, local, roots, [5.0, 5.0], starts=8)
    b = distal_poses(initial, local[::-1], roots[::-1], [5.0, 5.0], starts=8)
    assert a and b
    assert a[0]["nearest_anchor_nm"] == pytest.approx(expected, abs=1e-6)
    assert a[0]["pose"] == pytest.approx(b[0]["pose"], abs=1e-7)


def test_infeasible_links_and_blocked_core_are_not_returned_as_success():
    initial = np.eye(4)
    assert (
        distal_poses(
            initial, [[0, 0, 0], [0, 0, 0]], [[0, 0, 0], [10, 0, 0]], [1, 1], starts=2
        )
        == []
    )
    assert (
        distal_poses(initial, [[1, 0, 0]], [[0, 0, 0]], [1], [[0, 0, 0]], 3.0, starts=4)
        == []
    )


def test_obstacle_is_hard_constraint_and_cannot_stretch_a_link():
    result = distal_poses(
        np.eye(4), [[1, 0, 0]], [[0, 0, 0]], [2], [[3, 0, 0]], 1.0, starts=8
    )
    assert result
    for row in result:
        pose = row["pose"]
        site = pose[:3, :3] @ [1, 0, 0] + pose[:3, 3]
        assert np.linalg.norm(site) == pytest.approx(2.0, abs=1e-6)
        assert np.linalg.norm(pose[:3, 3] - [3, 0, 0]) >= 1.0 - 1e-6


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
def test_nonfinite_inputs_rejected(bad):
    with pytest.raises(ValueError, match="Finite"):
        distal_poses(np.eye(4), [[1, 0, 0]], [[0, bad, 0]], [2])
