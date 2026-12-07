"""Diagnostic continuity seeds; rigid rings, fixed endpoints, no production hooks."""

import numpy as np
from scipy.spatial.transform import Rotation, Slerp


def blend_parameters(problem, left, right, fraction):
    """Interpolate rigid-body poses on SO(3); phosphate coordinates are projected later."""
    if not np.isfinite(fraction) or not 0 <= fraction <= 1:
        raise ValueError("Interpolation must stay inside a qualified interval")
    if left.shape != problem.x0.shape or right.shape != problem.x0.shape:
        raise ValueError("Incompatible closure parameter layouts")
    result = (1 - fraction) * left + fraction * right
    a = left[: problem.variable_start].reshape(-1, 6)
    b = right[: problem.variable_start].reshape(-1, 6)
    poses = result[: problem.variable_start].reshape(-1, 6)
    for i in range(len(a)):
        poses[i, 3:] = Slerp([0.0, 1.0], Rotation.from_rotvec([a[i, 3:], b[i, 3:]]))(
            [fraction]
        ).as_rotvec()[0]
    return result


def overwrite_selected(reference, indices, donor):
    """Discard withheld movable coordinates, including NaNs, before making a problem."""
    indices = np.asarray(indices, dtype=int)
    if len(indices) != len(set(indices)) or donor.shape != (len(indices), 3):
        raise ValueError(
            "Selected atom identities must be unique and match donor layout"
        )
    if not np.isfinite(donor).all():
        raise ValueError("Donor coordinates must be finite")
    result = np.array(reference, dtype=float, copy=True)
    result[indices] = donor
    return result


def retain_knots(removed, donor_variants):
    """Every recipe must depend on retained numeric knots, never another removed knot."""
    return set(removed).isdisjoint(set(donor_variants))
