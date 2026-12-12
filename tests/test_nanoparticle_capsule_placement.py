"""Analytic experiment: enclosure, exact closure, root-roll feasibility."""
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from backend.core.overhang_root_constraints import RootBond, root_preserving_rolls
from backend.core.protein import _rotation_between
from experiments.nanoparticle_capsule_placement import (
    Capsule, project_direction, proposals, root_direction_band,
)
from backend.core.nanoparticle_capsule_placement import CapsuleField, reachable_capsules
from backend.core.nanoparticle_capsule_placement import iter_proposals

pytestmark = pytest.mark.headless


def test_vectorized_capsules_match_scalar_distances_and_reachable_culling():
    rng = np.random.default_rng(85)
    capsules = [Capsule(*rng.normal(size=(2, 3))*20, float(rng.uniform(.1, 2))) for _ in range(100)]
    capsules.append(Capsule(np.ones(3)*100, np.ones(3)*100, 1.))
    field = CapsuleField(capsules)
    kept = reachable_capsules(capsules, np.zeros(3), 3.)
    assert len(kept) < len(capsules)
    for point in rng.normal(size=(30, 3)):
        point = point / np.linalg.norm(point) * 3
        expected = [c.gap(point, 2.) for c in capsules]
        assert field.gaps(point, 2.) == pytest.approx(expected, abs=1e-12)
        assert CapsuleField(kept).gaps(point, 2.).min() == pytest.approx(min(expected), abs=1e-12)


def test_capsule_encloses_every_input_point_and_handles_sphere():
    points = np.random.default_rng(51).normal(size=(40, 3)) * [1, 1, 10]
    capsule = Capsule.enclosing(points)
    assert max(capsule.gap(p) for p in points) <= -0.25 + 1e-12
    sphere = Capsule(np.zeros(3), np.zeros(3), 2.)
    assert sphere.gap(np.array([0., 0., 5.]), 1.) == pytest.approx(2.)


def test_exact_single_cylinder_maximum_and_tether_closure():
    anchor = SimpleNamespace(root=np.array([2., 0., 0.]), local_joint=np.array([1., 0., 0.]),
                             link_radius=2., export_root_bond=None)
    obstacle = Capsule(np.array([0., 0., -10.]), np.array([0., 0., 10.]), 1.)
    rows = proposals(np.eye(4), anchor, np.array([3., 0., 0.]), [obstacle], 1.)
    assert rows[0]['capsule_gap_nm'] == pytest.approx(3.)
    assert rows[0]['pose'][:3, 3] == pytest.approx([5., 0., 0.])
    for row in rows:
        pose = row['pose']
        assert np.linalg.norm(pose[:3, 3] - anchor.root) == pytest.approx(3.)
        assert np.linalg.norm(pose[:3, :3] @ anchor.local_joint + pose[:3, 3] - anchor.root) == pytest.approx(2.)
        assert np.linalg.det(pose[:3, :3]) == pytest.approx(1.)


def test_root_band_matches_native_roll_feasibility_and_preserves_length():
    rng = np.random.default_rng(70)
    for _ in range(12):
        root, moving, fixed, joint = rng.normal(size=(4, 3))
        bond = RootBond(fixed, moving)
        anchor = SimpleNamespace(root=root, export_root_bond=bond)
        band = root_direction_band(anchor, joint)
        axis, lo, hi = band
        for direction in rng.normal(size=(20, 3)):
            direction /= np.linalg.norm(direction)
            swing = _rotation_between(joint - root, direction)
            rolls = root_preserving_rolls(swing, direction, root, bond, [0.])
            assert (len(rolls) > 0) == (lo - 1e-10 <= direction @ axis <= hi + 1e-10)
            projected = project_direction(direction, band)
            swing = _rotation_between(joint - root, projected)
            rolls = root_preserving_rolls(swing, projected, root, bond, [0.])
            assert len(rolls)
            rolled = Rotation.from_rotvec(projected * rolls[0]).as_matrix() @ swing
            endpoint = rolled @ (moving - root) + root
            assert np.linalg.norm(endpoint - fixed) == pytest.approx(bond.length_nm, abs=1e-7)


def test_projection_handles_parallel_and_zero_directions():
    band = (np.array([0., 0., 1.]), -.2, .3)
    for direction in ([0., 0., 1.], [0., 0., -1.]):
        actual = project_direction(direction, band)
        assert np.linalg.norm(actual) == pytest.approx(1.)
        assert -.2 - 1e-12 <= actual[2] <= .3 + 1e-12
    assert project_direction([0., 0., 0.], band) is None


def test_fixed_atom_at_pivot_does_not_artificially_restrict_directions():
    anchor = SimpleNamespace(root=np.zeros(3), export_root_bond=RootBond(np.zeros(3), np.ones(3)))
    assert root_direction_band(anchor, np.array([0., 0., 2.])) is None


def test_degenerate_graft_has_no_fully_extended_proposal():
    anchor = SimpleNamespace(root=np.zeros(3), local_joint=np.zeros(3), link_radius=2.)
    assert proposals(np.eye(4), anchor, np.ones(3), [], 1.) == []


def test_first_feasible_consumer_does_not_score_remaining_directions(monkeypatch):
    anchor = SimpleNamespace(root=np.array([2., 0., 0.]), local_joint=np.array([1., 0., 0.]),
                             link_radius=2., export_root_bond=None)
    rng = np.random.default_rng(31)
    obstacles = [Capsule(*rng.normal(size=(2, 3)), .1) for _ in range(50)]
    original = CapsuleField.gaps
    calls = []
    def counted(self, *args):
        calls.append(1)
        return original(self, *args)
    monkeypatch.setattr(CapsuleField, 'gaps', counted)
    iterator = iter_proposals(np.eye(4), anchor, np.array([3., 0., 0.]), obstacles, 1.)
    row = next(iterator)
    iterator.close()
    # One reachability query, then only the first proposed center.
    assert len(calls) == 2
    pose = row['pose']
    assert np.linalg.norm(pose[:3, :3] @ anchor.local_joint + pose[:3, 3] - anchor.root) == pytest.approx(2.)
