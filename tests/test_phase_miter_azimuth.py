"""Geometry-free checks of azimuth registration and port lookup arithmetic."""

import numpy as np
import pytest

from backend.core.phase_miter_continuous import Index, turn_limit
from backend.core.phase_miter_frame import register as production_frame
from scripts.phase_miter_azimuth import audit, fits, limit, register

SITES = np.indices((8, 8)).reshape(2, -1).T


@pytest.mark.parametrize("hc", [False, True])
def test_axis_registration_preserves_the_miter_and_phases(hc):
    for az in range(0, 360, 5):
        f = register(SITES, hc, az)
        actual = production_frame(SITES, hc, az)
        np.testing.assert_allclose(actual.depths, f.projected[:, 1], atol=1e-12)
        np.testing.assert_allclose(actual.matrix, f.basis, atol=1e-14)
        np.testing.assert_array_equal(actual.parity, f.parity)
        assert actual.phase_shift == pytest.approx(f.phase_shift)
        for bp in (100, 336):
            upper = min(
                turn_limit(bp, 672 - bp, hc, r, p, height=d)
                for (r, _), p, d in zip(SITES, actual.parity, actual.depths, strict=True)
            )
            assert upper == pytest.approx(limit(f, hc, bp), abs=1e-10)
        np.testing.assert_allclose(f.basis.T @ f.basis, np.eye(3), atol=1e-14)
        # Independent Rodrigues formula in the original lattice axes.
        a = np.deg2rad(az)
        inward = np.array([-np.sin(a), np.cos(a), 0])
        hinge = np.cross([0, 0, 1], inward)
        x, y, z = hinge
        cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
        pivot = f.support * inward
        assert abs(f.projected[:, 1].min()) < 1e-12
        np.testing.assert_array_equal(f.parity, SITES.sum(1) % 2)
        for t in (30, 90, 137.5, 150):
            angle = np.deg2rad(t)
            rotation = (
                np.eye(3) + np.sin(angle) * cross + (1 - np.cos(angle)) * cross @ cross
            )
            delta = f.projected[:, 1, None] * np.tan(angle / 2) * [0, 0, 1]
            np.testing.assert_allclose(
                (f.xy + delta - pivot) @ rotation.T + pivot,
                f.xy - delta,
                atol=1e-12,
                rtol=0,
            )
        twist = 360 * (2 / 21 if hc else 3 / 32)
        assert abs(twist * f.phase_shift + az) < 1e-10


@pytest.mark.parametrize(
    "hc,az,full", [(False, 90, 960), (False, 45, 0), (True, 120, 630), (True, 240, 0)]
)
def test_exact_transfer_requires_depth_as_well_as_phase(hc, az, full):
    counts = audit(Index(hc), az)
    assert counts["exact"] == full
    assert counts["with_feasibility_filter"] == counts["cases"]
    if az == 45:
        assert counts["with_shifts"] == counts["cases"] - 1


def test_depth_limit_follows_projected_support_and_arm_length():
    aligned = register(SITES, False, 0)
    diagonal = register(SITES, False, 45)
    assert limit(aligned, False, 336) == pytest.approx(163.2431366)
    assert limit(diagonal, False, 336) == pytest.approx(156.8685946)
    assert limit(diagonal, False, 0) == 0
    assert limit(diagonal, False, 100) < limit(diagonal, False, 336)
    # Sparse footprints retain their spacing and original parity.
    sparse = register([[-1, 2], [0, 4], [3, 0]], True, -45)
    other = register([[-1, 2], [0, 4], [3, 0]], True, 315)
    np.testing.assert_allclose(sparse.projected, other.projected)
    np.testing.assert_array_equal(sparse.parity, [1, 0, 1])


def test_both_arm_bounds_and_both_residue_counts_are_required():
    cuts = np.array(
        [[1, 2, 3, 2], [0, 3, 2, 2], [1, 1, 2, 3], [5, 2, 2, 2], [1, 6, 3, 3]]
    )
    np.testing.assert_array_equal(fits(cuts, 4, 10), [True, False, False, False, False])
