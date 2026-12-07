"""Transfer mathematics only; synthetic points, no molecular promotion."""
from types import SimpleNamespace

import numpy as np
from scipy.spatial.transform import Rotation

from experiments.corner_warm_start import align, transfer


def test_alignment_is_proper_rigid_and_does_not_scale():
    rng = np.random.default_rng(512)
    source = rng.normal(size=(12, 3))
    rotation = Rotation.from_rotvec([.3, -.5, .2]).as_matrix()
    target = source @ rotation + [1, 3, -2]
    actual, offset = align(source, target)
    np.testing.assert_allclose(source @ actual + offset, target, atol=1e-14)
    np.testing.assert_allclose(np.linalg.det(actual), 1, atol=1e-14)
    reflected, _ = align(source, source * [-1, 1, 1])
    np.testing.assert_allclose(np.linalg.det(reflected), 1, atol=1e-14)


def test_transfer_encodes_body_pose_and_free_coordinates_without_changing_reference():
    points = np.array([[0.,0,0], [1,0,0], [0,1,0], [0,0,1],
                       [2,0,0], [2,1,0], [2,0,1], [3,0,0]])
    rigid = np.array([4,5,6])
    rotation = Rotation.from_rotvec([.1, .2, -.3]).as_matrix()
    desired = points.copy()
    desired[rigid] = points[rigid] @ rotation.T + [.3, .2, .1]
    desired[7] += [.4, -.2, .3]
    x0 = np.r_[np.zeros(6), points[7]]
    problem = SimpleNamespace(original=points, movable=np.arange(4,8), rigid=[rigid],
                              variable_start=6, x0=x0, pivots=[points[rigid].mean(axis=0)], free=[7])
    initial = transfer(problem, dict(original=points.copy(), solved=desired))
    pivot = problem.pivots[0]
    posed = (points[rigid] - pivot) @ Rotation.from_rotvec(initial[3:6]).as_matrix().T + pivot + initial[:3]
    np.testing.assert_allclose(posed, desired[rigid], atol=1e-14)
    np.testing.assert_allclose(initial[6:], desired[7], atol=1e-14)
    np.testing.assert_array_equal(x0, np.r_[np.zeros(6), points[7]])
