"""Tangential-only loads about the user-defined fixed axis line, in native units."""
import numpy as np
from scipy.spatial.transform import Rotation


def tangential_forces(positions, reference, center, axis, value, *, rotation=False,
                      stiffness=5., maintain=True):
    positions, reference = np.asarray(positions), np.asarray(reference)
    axis = np.asarray(axis, dtype=float)
    axis = axis / np.linalg.norm(axis)
    r, r0 = positions - center, reference - center
    tangent = np.cross(axis, r)
    radii = np.linalg.norm(tangent, axis=1)
    unit = np.divide(tangent, radii[:, None], out=np.zeros_like(tangent), where=radii[:, None] > 1e-12)
    if rotation:
        target = Rotation.from_rotvec(axis * value).apply(r0)
        return stiffness * np.sum((target-r)*unit, axis=1)[:, None] * unit
    initial_radii = np.linalg.norm(np.cross(axis, r0), axis=1)
    weights = radii if maintain else initial_radii
    denominator = np.dot(radii, radii) if maintain else np.dot(initial_radii, initial_radii)
    if denominator < 1e-20:
        raise ValueError('Tangential torque needs driven sites away from the axis.')
    return unit * (value * weights / denominator)[:, None]
