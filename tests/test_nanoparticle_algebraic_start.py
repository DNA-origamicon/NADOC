"""Algebraic size/reach/exclusion oracles; no authored molecular snapshots."""
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from backend.core.nanoparticle_algebraic_start import algebraic_starts
from backend.core.nanoparticle_capsule_placement import Capsule
from backend.core.nanoparticle_feasible_solver import feasible_poses

pytestmark = pytest.mark.headless


def anchors_for(local, roots, lengths):
    return [SimpleNamespace(overhang_id=str(i), local_joint=np.array(p, dtype=float),
                            root=np.array(r, dtype=float), link_radius=length,
                            export_root_bond=None)
            for i, (p, r, length) in enumerate(zip(local, roots, lengths))]


@pytest.mark.parametrize('radius,length', [(1., 2.), (5., 2.), (5., 7.)])
def test_single_seed_has_ideal_cylinder_normal_and_exact_size_plus_reach(radius, length):
    anchors = anchors_for([[radius, 0, 0]], [[2., 0, 0]], [length])
    cylinder = Capsule(np.array([0., 0, -100]), np.array([0., 0, 100]), 1.)
    initial = np.eye(4)
    initial[:3, 3] = [-50, 10, 2]  # Deliberately irrelevant manual placement.
    pose = algebraic_starts(initial, anchors, [(anchors[0], np.array([3., 0, 0]))], [cylinder], radius)[0]
    assert pose[:3, 3] == pytest.approx([2 + radius + length, 0, 0])
    graft = pose[:3, :3] @ anchors[0].local_joint + pose[:3, 3]
    assert np.linalg.norm(graft - anchors[0].root) == pytest.approx(length)
    assert cylinder.gap(pose[:3, 3], radius) == pytest.approx(1 + length)


def test_added_excluded_volume_changes_first_start():
    a = anchors_for([[1., 0, 0]], [[0, 0, 0]], [2.])[0]
    def sphere(x):
        return Capsule(np.array([x, 0., 0]), np.array([x, 0., 0]), 2.)
    left = algebraic_starts(np.eye(4), [a], [(a, np.array([2., 0, 0]))], [sphere(3)], 1)[0]
    right = algebraic_starts(np.eye(4), [a], [(a, np.array([2., 0, 0]))], [sphere(-3)], 1)[0]
    assert left[:3, 3] == pytest.approx([-3, 0, 0])
    assert right[:3, 3] == pytest.approx([3, 0, 0])


@pytest.mark.parametrize('count', [2, 4])
def test_multiple_grafts_start_outward_independent_of_manual_pose_and_selection_order(count):
    local = np.array([[-1., 0, -4], [1., 0, -4], [0, -1., -4], [0, 1., -4]])[:count]
    roots = local + [0, 0, 4]
    anchors = anchors_for(local, roots, [3.] * count)
    joints = [(a, a.root + [0, 0, 3]) for a in anchors]
    obstacle = Capsule(np.array([0., 0, -20]), np.array([0., 0, -10]), 5.)
    rows = algebraic_starts(np.eye(4), anchors, joints, [obstacle], 4.)
    moved = np.eye(4)
    moved[:3, :3] = Rotation.from_rotvec([1, 2, 3]).as_matrix()
    moved[:3, 3] = [99, -12, 33]
    other = algebraic_starts(moved, anchors[::-1], joints[::-1], [obstacle], 4.)
    assert rows and other
    assert rows[0] == pytest.approx(other[0], abs=1e-10)
    pose = rows[0]
    assert pose[2, 3] > 6.9
    assert np.linalg.norm(local @ pose[:3, :3].T + pose[:3, 3] - roots, axis=1) == pytest.approx([3.] * count, abs=1e-7)
    assert np.linalg.det(pose[:3, :3]) == pytest.approx(1.)


def test_preferred_seed_gets_first_full_check_but_cannot_bypass_exclusions():
    seed = np.eye(4)
    seed[:3, 3] = [0, 0, 3]
    calls = []
    def blocked(pose):
        calls.append(pose.copy())
        return [-1.]
    result = list(feasible_poses(np.eye(4), [[0, 0, -1]], [[0, 0, 0]], [2.],
                                constraints=blocked, seed_poses=[seed], prefer_seeds=True,
                                starts=1, iterations=2))
    assert result == []
    assert calls[0] == pytest.approx(seed)


def test_fixed_center_does_not_accept_translated_preferred_seed():
    seed = np.eye(4)
    seed[:3, 3] = [0, 0, 3]
    result = next(feasible_poses(np.eye(4), [[1, 0, 0]], [[1, 0, -2]], [2.],
                                constraints=lambda p: [], seed_poses=[seed],
                                prefer_seeds=True, fixed_center=True))
    assert result['pose'][:3, 3] == pytest.approx([0, 0, 0])


def test_preferred_seed_cannot_bypass_root_band():
    seed = np.eye(4)
    seed[:3, 3] = [0, 0, 3]  # Exactly closed, but violates the downward root band.
    band = (np.array([0., 0, 1]), -1., -.9)
    proposals = feasible_poses(np.eye(4), [[0, 0, -1]], [[0, 0, 0]], [2.],
                               constraints=lambda p: [], bands=[band],
                               seed_poses=[seed], prefer_seeds=True)
    pose = next(proposals)['pose']
    ray = pose[:3, :3] @ [0, 0, -1] + pose[:3, 3]
    assert -1. - 1e-6 <= ray[2] / np.linalg.norm(ray) <= -.9 + 1e-6
