"""Contact derivatives preserve exact gap acceptance and avoid spatial work."""
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from backend.core.nanoparticle_capsule_placement import Capsule
from backend.core.nanoparticle_capsule_clearance import CapsuleIndex, capsule_pair_gaps
from backend.core.nanoparticle_capsule_envelopes import LazyCapsuleIndex
from backend.core.nanoparticle_primitive_placement import PrimitiveClearances

pytestmark = pytest.mark.headless


@pytest.mark.parametrize('lazy', [False, True])
def test_contact_witness_is_the_exact_selected_minimum_with_exclusions(lazy):
    groups = [np.array([[0., 0., 0.], [0., 0., 1.]]),
              np.array([[4., 0., 0.], [4., 0., 1.]])]
    moving = [Capsule(np.array([3.8, 0., .2]), np.array([3.8, 0., .8]), .1)]
    if lazy:
        index = LazyCapsuleIndex(groups).excluding_groups([0])
    else:
        index = CapsuleIndex([Capsule(groups[1][0], groups[1][1], .25)])
    witness = []
    actual = index.minimum_gap(moving, _witness=witness)
    assert len(witness) == 1
    i, _j, p, q, radius = witness[0]
    expected = capsule_pair_gaps([moving[i]], [Capsule(p, q, radius)])[0]
    assert actual == pytest.approx(expected, abs=1e-14)
    assert actual < 0


def _constraints():
    initial = np.eye(4)
    initial[:3, 3] = [3., 0., 0.]
    constraint = PrimitiveClearances.__new__(PrimitiveClearances)
    constraint.radius = .3
    constraint.static_index = CapsuleIndex([
        Capsule(np.array([3., .15, -.1]), np.array([3., .15, .2]), .2)])
    constraint.free_index = CapsuleIndex([
        Capsule(np.array([-1., .2, -.1]), np.array([-1., .2, .3]), .2)])
    constraint.rows = []
    for offset in (0., .3):
        root = np.array([0., offset, 0.])
        local = np.array([1., offset, 0.])
        joint = initial[:3, :3] @ local + initial[:3, 3]
        anchor = SimpleNamespace(root=root, local_joint=local, export_root_bond=None)
        moving = [Capsule(root + [.5, 0., 0.], joint - [.5, 0., 0.], .25)]
        obstacles = CapsuleIndex([Capsule(np.array([2., offset + .2, -.3]),
                                         np.array([2., offset + .2, .4]), .25)])
        constraint.rows.append((anchor, joint, moving, obstacles))
    return initial, constraint


def test_active_contact_derivative_matches_full_queries_without_requerying(monkeypatch):
    initial, constraints = _constraints()
    gaps = constraints(initial)
    nearby = constraints.linearization(initial)
    assert np.all(gaps < 0)
    assert nearby(initial) == pytest.approx(gaps, abs=1e-14)
    for axis in range(6):
        varied = initial.copy()
        if axis < 3:
            varied[axis, 3] += 1e-7
        else:
            vector = np.zeros(3)
            vector[axis - 3] = 1e-7
            varied[:3, :3] = Rotation.from_rotvec(vector).as_matrix()
        full = constraints(varied)
        with monkeypatch.context() as scoped:
            scoped.setattr(CapsuleIndex, 'minimum_gap',
                           lambda *_a, **_k: pytest.fail('Contact derivative performed a spatial query'))
            assert nearby(varied) == pytest.approx(full, abs=1e-12)


def test_fixed_contact_model_does_not_replace_full_acceptance_after_contact_switch():
    initial, constraints = _constraints()
    constraints(initial)
    nearby = constraints.linearization(initial)
    moved = initial.copy()
    moved[:3, 3] += [-.5, .8, .2]
    # The proposal model may overestimate clearance when the nearest pair or
    # active class changes. Its values cannot substitute for global acceptance.
    assert np.all(constraints(moved) <= nearby(moved) + 1e-12)
    assert constraints.linearization(initial) is None


def test_sphere_twist_witness_requires_current_pose_and_clear_fixed_duplexes():
    initial, constraints = _constraints()
    constraints(initial)
    assert constraints.sphere_exclusion_contact(initial) is None  # Duplexes collide.
    constraints.rows = constraints.rows[:1]
    anchor, joint, moving, _ = constraints.rows[0]
    constraints.rows[0] = (anchor, joint, moving, CapsuleIndex([]))
    gaps = constraints(initial)
    assert gaps[0] < 0 and gaps[1] >= 0
    radius, (p, q, obstacle_radius) = constraints.sphere_exclusion_contact(initial)
    assert capsule_pair_gaps([Capsule(initial[:3, 3], initial[:3, 3], radius)],
                             [Capsule(p, q, obstacle_radius)])[0] == pytest.approx(gaps[0])
    changed = initial.copy()
    changed[0, 3] += .01
    assert constraints.sphere_exclusion_contact(changed) is None
