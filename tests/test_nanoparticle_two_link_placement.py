"""Independent closure and directional-band oracles for two-link proposals."""

import numpy as np
import pytest

from backend.core.nanoparticle_two_link_placement import two_link_poses, sphere_contact_twist

pytestmark = pytest.mark.headless


def test_contact_boundary_twist_preserves_both_grafts_and_clears_capsule():
    initial = np.eye(4)
    initial[:3, 3] = [0., 2., 0.]
    local = np.array([[-1., -2., 0.], [1., -2., 0.]])
    p, q = np.array([-2., 2., 1.]), np.array([2., 2., 1.])
    pose = sphere_contact_twist(initial, local, .8, (p, q, .5))
    assert pose is not None
    joints = local @ initial[:3, :3].T + initial[:3, 3]
    assert local @ pose[:3, :3].T + pose[:3, 3] == pytest.approx(joints, abs=1e-12)
    assert pose[:3, :3].T @ pose[:3, :3] == pytest.approx(np.eye(3), abs=1e-12)
    assert np.linalg.det(pose[:3, :3]) == pytest.approx(1., abs=1e-12)
    foot = p + np.clip((pose[:3, 3] - p) @ (q-p) / ((q-p) @ (q-p)), 0, 1) * (q-p)
    assert np.linalg.norm(pose[:3, 3] - foot) - .8 - .5 == pytest.approx(.001, abs=1e-12)


def test_contact_twist_declines_degenerate_or_unreachable_boundary():
    initial = np.eye(4)
    local = np.array([[-1., 0., 0.], [1., 0., 0.]])
    contact = (np.array([0., 2., 1.]), np.array([0., 2., 1.]), .5)
    assert sphere_contact_twist(initial, local, .8, contact) is None  # Center on graft axis.
    assert sphere_contact_twist(initial, np.zeros((2, 3)), .8, contact) is None
    initial[:3, 3] = [0., 2., 0.]
    local[:, 1] = -2
    assert sphere_contact_twist(initial, local, 20., contact) is None


def _check(poses, local, roots, lengths, bands):
    assert poses
    for pose in poses:
        assert pose[:3, :3].T @ pose[:3, :3] == pytest.approx(np.eye(3), abs=1e-12)
        assert np.linalg.det(pose[:3, :3]) == pytest.approx(1., abs=1e-12)
        rays = local @ pose[:3, :3].T + pose[:3, 3] - roots
        distances = np.linalg.norm(rays, axis=1)
        assert distances == pytest.approx(lengths, abs=1e-9)
        for ray, distance, band in zip(rays, distances, bands):
            if band:
                axis, lo, hi = band
                assert lo - 1e-9 <= ray @ axis / distance <= hi + 1e-9


def test_sphere_circle_closes_two_links_and_prefers_nearby_center():
    initial = np.eye(4)
    initial[:3, 3] = [0, 2.5, 0]
    local = np.array([[-1., 0, 0], [1., 0, 0]])
    roots = np.array([[-2., 0, 0], [2., 0, 0]])
    poses = list(two_link_poses(initial, local, roots, [3., 3.]))
    _check(poses, local, roots, [3., 3.], [None, None])
    assert poses[0][:3, 3] == pytest.approx([0, np.sqrt(8), 0], abs=1e-12)


def test_disjoint_initial_spheres_become_feasible_after_rigid_rotation():
    initial = np.eye(4)
    initial[:3, 3] = [0, 4, 1]
    local = np.array([[1., 0, 0], [-1., 0, 0]])
    roots = np.array([[-2., 0, 0], [2., 0, 0]])
    # Initial sphere centers are six units apart; link lengths total four.
    poses = list(two_link_poses(initial, local, roots, [2., 2.]))
    _check(poses, local, roots, [2., 2.], [None, None])


def test_direction_bands_clip_circle_without_loosening_closure():
    initial = np.eye(4)
    initial[:3, 3] = [0, 3, 0]
    local = np.array([[-1., 0, 0], [1., 0, 0]])
    roots = np.array([[-2., 0, 0], [2., 0, 0]])
    bands = [(np.array([0., 1., 0.]), .2, .4), (np.array([0., 0., 1.]), .6, .95)]
    poses = list(two_link_poses(initial, local, roots, [3., 3.], bands=bands))
    _check(poses, local, roots, [3., 3.], bands)


def test_tangent_spheres_and_impossible_or_coincident_spheres():
    initial = np.eye(4)
    local = np.array([[-1., 0, 0], [1., 0, 0]])
    roots = np.array([[-3., 0, 0], [3., 0, 0]])
    poses = list(two_link_poses(initial, local, roots, [2., 2.]))
    _check(poses, local, roots, [2., 2.], [None, None])
    assert poses[0][:3, 3] == pytest.approx(np.zeros(3), abs=1e-12)
    assert list(two_link_poses(initial, local, roots * 10, [2., 2.])) == []
    assert list(two_link_poses(initial, np.zeros((2, 3)), np.zeros((2, 3)), [2., 2.])) == []


def test_actual_plasmonic_two_link_geometry_has_exact_band_valid_proposals():
    # Numerical attachment inputs captured through the native command on the
    # unchanged recorded Plasmonic source, first handle of the second-nearest OH.
    initial = np.array([[.9296826315016834, .102518194808785, -.3538081746049025, 1.5064198720333883],
                        [-.19731851267922568, -.672470950882929, -.7133359830911851, 13.482099663207077],
                        [-.31105563688537047, .7329889766918444, -.604955825503052, -2.3459100817463487],
                        [0, 0, 0, 1]])
    local = np.array([[.48921867985619016, 5.5062510438351975, 1.5747337475089305],
                      [-2.622337980494891, 5.111449913852214, -.18532442967442075]])
    roots = np.array([[2.25917450270481, 5.464146307329311, 2.4284075],
                      [6.7632884461026155, 5.441921774269657, 2.4503675]])
    lengths = [3.614205984845797, 3.644274979005492]
    bands = [(np.array([-.8401034625515756, -.3127293770132218, -.44320030343150196]), -.9856457726559448, .8643595538314459),
             (np.array([-.7827760806143851, -.27460411165577425, -.5584390651447344]), -.9817723079095269, .8664548677224148)]
    poses = list(two_link_poses(initial, local, roots, lengths, bands=bands))
    _check(poses, local, roots, lengths, bands)
    assert len(poses) < 150
