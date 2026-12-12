"""Actual capsule queries remain authoritative after algebraic contact proposals."""

import numpy as np
import pytest

from backend.core.nanoparticle_capsule_clearance import CapsuleIndex, capsule_pair_gaps
from backend.core.nanoparticle_capsule_placement import Capsule
from backend.core.nanoparticle_feasible_solver import feasible_poses
from backend.core.nanoparticle_two_link_placement import sphere_contact_twist
from tests.test_nanoparticle_feasible_solver import assert_valid

pytestmark = pytest.mark.headless


class _SphereScene:
    def __init__(self, obstacles, radius=.8, extra=lambda pose: 1.):
        self.index, self.radius, self.extra = CapsuleIndex(obstacles), radius, extra
        self.last = None
        self.calls = 0

    def __call__(self, pose):
        witness = []
        sphere = Capsule(pose[:3, 3], pose[:3, 3], self.radius)
        gap = self.index.minimum_gap([sphere], _witness=witness)
        self.calls += 1
        self.last = (pose.copy(), gap, witness)
        return np.array([gap, self.extra(pose)])

    def sphere_exclusion_contact(self, pose):
        if self.last is None or not np.array_equal(pose, self.last[0]):
            return None
        _, gap, witness = self.last
        if gap >= 0 or not witness:
            return None
        _, _, p, q, radius = witness[0]
        return self.radius, (p, q, radius)


def _problem():
    initial = np.eye(4)
    initial[:3, 3] = [0., 2., 0.]
    local = np.array([[-1., -2., 0.], [1., -2., 0.]])
    roots = np.array([[-2., -3., 0.], [2., -3., 0.]])
    return initial, local, roots, np.full(2, np.sqrt(10))


def test_contact_correction_yields_lazily_without_general_collision_polish():
    initial, local, roots, lengths = _problem()
    scene = _SphereScene([Capsule(np.array([-2., 2., 1.]), np.array([2., 2., 1.]), .5)])
    bands = [(np.array([0., 1., 0.]), .94, .96)] * 2
    proposals = feasible_poses(initial, local, roots, lengths, constraints=scene, bands=bands)
    result = next(proposals)
    assert result['placement_method'] == 'capsule-two-link-contact-v1'
    assert result['contact_twist_evaluations'] == 1
    assert result['collision_evaluations'] == result['contact_derivative_evaluations'] == 0
    assert_valid(result, local, roots, lengths)
    original_joints = local @ initial[:3, :3].T + initial[:3, 3]
    assert local @ result['pose'][:3, :3].T + result['pose'][:3, 3] == pytest.approx(original_joints, abs=1e-12)
    calls = scene.calls
    proposals.close()
    assert scene.calls == calls
    assert np.min(scene(result['pose'])) >= -1e-6


def test_unreachable_twist_retains_other_analytic_orientation_fallback():
    initial, local, roots, lengths = _problem()
    scene = _SphereScene([Capsule(np.zeros(3), np.zeros(3), 1.5)])
    # The current center's orbit has constant radius2 about this obstacle, so
    # twisting its fixed grafts cannot clear2.3. Moving the grafts can do so.
    assert sphere_contact_twist(initial, local, .8, (np.zeros(3), np.zeros(3), 1.5)) is None
    result = next(feasible_poses(initial, local, roots, lengths, constraints=scene))
    assert result['placement_method'] == 'capsule-two-link-analytic-v1'
    assert_valid(result, local, roots, lengths)
    assert np.min(scene(result['pose'])) >= -1e-6


def test_clearing_sphere_contact_cannot_bypass_another_collision_class():
    initial, local, roots, lengths = _problem()
    scene = _SphereScene([Capsule(np.array([-2., 2., 1.]), np.array([2., 2., 1.]), .5)],
                         extra=lambda pose: -1.)
    assert list(feasible_poses(initial, local, roots, lengths, constraints=scene,
                              starts=1, iterations=2)) == []


def test_oblique_capsule_closest_point_and_second_obstacle_are_rechecked():
    initial, local, roots, lengths = _problem()
    contact = Capsule(np.array([-.2, 2., 1.]), np.array([.2, -2., 1.]), .5)
    scene = _SphereScene([contact], radius=1.8)
    scene(initial)
    first = sphere_contact_twist(initial, local, *scene.sphere_exclusion_contact(initial))
    assert first is not None
    # The boundary only clears its old closest point. The actual finite
    # capsule has a new closest point and remains intersecting.
    assert capsule_pair_gaps([Capsule(first[:3, 3], first[:3, 3], 1.8)], [contact])[0] < 0
    obstacle = Capsule(first[:3, 3].copy(), first[:3, 3].copy(), .1)
    switched = _SphereScene([contact, obstacle], radius=1.8)
    assert np.min(switched(first)) < -1.
    result = next(feasible_poses(initial, local, roots, lengths, constraints=switched))
    assert_valid(result, local, roots, lengths)
    assert np.min(switched(result['pose'])) >= -1e-6


def test_fixed_center_never_uses_translating_contact_proposal():
    initial, local, roots, lengths = _problem()
    scene = _SphereScene([Capsule(np.array([-2., 2., 1.]), np.array([2., 2., 1.]), .5)])
    scene.sphere_exclusion_contact = lambda pose: pytest.fail('Fixed-center solve requested a translating twist')
    assert list(feasible_poses(initial, local, roots, lengths, constraints=scene,
                              fixed_center=True, starts=1, iterations=2)) == []
