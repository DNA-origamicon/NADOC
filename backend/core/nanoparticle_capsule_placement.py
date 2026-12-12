"""Algebraic single-tether placement using enclosing strand capsules.

Returns numerical proposals only, not authored molecular structures. Straight
strand point clouds are enclosed in capsules (finite cylinders with round ends).
Analytic obstacle normals and end directions replace iterative pose fitting.
This finite candidate construction does NOT prove a global max-min optimum for
multiple obstacles. Native molecular constraints remain the acceptance oracle.
"""

from dataclasses import dataclass

import numpy as np

from backend.core.protein import _rotation_between


@dataclass(frozen=True)
class Capsule:
    start: np.ndarray
    end: np.ndarray
    radius: float

    @classmethod
    def enclosing(cls, points, padding=0.25):
        points = np.asarray(points, dtype=float).reshape(-1, 3)
        middle = points.mean(axis=0)
        _, _, frame = np.linalg.svd(points - middle, full_matrices=False)
        axis = frame[0]
        axial = (points - middle) @ axis
        residual = points - middle - axial[:, None] * axis
        return cls(middle + axial.min() * axis, middle + axial.max() * axis,
                   float(np.linalg.norm(residual, axis=1).max() + padding))

    def gap(self, point, radius=0.0):
        delta = self.end - self.start
        squared = float(delta @ delta)
        t = np.clip((point - self.start) @ delta / squared, 0, 1) if squared else 0
        return float(np.linalg.norm(point - self.start - t * delta) - self.radius - radius)


class CapsuleField:
    """Prepared vectorized distances; rounded ends include degenerate spheres."""
    def __init__(self, capsules):
        self.starts = np.asarray([c.start for c in capsules]).reshape(-1, 3)
        self.deltas = np.asarray([c.end - c.start for c in capsules]).reshape(-1, 3)
        self.radii = np.asarray([c.radius for c in capsules])
        self.squared = np.einsum('ij,ij->i', self.deltas, self.deltas)

    def gaps(self, point, radius=0.0):
        offset = point - self.starts
        axial = np.divide(np.einsum('ij,ij->i', offset, self.deltas), self.squared,
                          out=np.zeros(len(self.squared)), where=self.squared > 0)
        offset -= np.clip(axial, 0, 1)[:, None] * self.deltas
        return np.linalg.norm(offset, axis=1) - self.radii - radius


def reachable_capsules(capsules, root, reach):
    if not capsules:
        return []
    gaps = CapsuleField(capsules).gaps(root)
    # Signed distance to a capsule is 1-Lipschitz. Across the reachable ball,
    # each gap is >= gap(root)-reach and the nearest gap is <= min(root)+reach.
    # A farther obstacle can therefore never define minimum clearance. Keep
    # ties and numerical slack; native constraints still check all obstacles.
    return [c for c, gap in zip(capsules, gaps) if gap <= gaps.min() + 2 * reach + 1e-8]


def root_direction_band(anchor, joint):
    """Exact spherical band admitting a bond-preserving duplex roll.

    With m the moving bond vector, f the fixed vector and h=m·old_axis,
    a roll exists iff (B-2h*z)^2 <= 4*(|m|²-h²)*(|f|²-z²),
    where B=|m|²+|f|²-bond_length² and z=f·new_axis.
    """
    bond = anchor.export_root_bond
    if bond is None:
        return None
    moving, fixed = bond.moving - anchor.root, bond.fixed - anchor.root
    norm = np.linalg.norm(fixed)
    if norm < 1e-12:
        return None  # Rotation about this exact fixed atom preserves the bond.
    old = joint - anchor.root
    old = old / np.linalg.norm(old)
    m2, f2 = moving @ moving, fixed @ fixed
    if m2 < 1e-24:
        return None
    h = moving @ old
    radial = np.sqrt(max(0., m2 - h * h))
    b = m2 + f2 - bond.length_nm**2
    discriminant = 4 * m2 * f2 - b * b
    if discriminant < -1e-10:
        raise ValueError('Root bond has no admissible rigid rotation')
    width = radial * np.sqrt(max(0., discriminant))
    return fixed / norm, max(-1., (b * h - width) / (2 * m2 * norm)), min(1., (b * h + width) / (2 * m2 * norm))


def project_direction(direction, band):
    direction = np.asarray(direction, dtype=float)
    if np.linalg.norm(direction) < 1e-12:
        return None
    direction = direction / np.linalg.norm(direction)
    if band is None:
        return direction
    axis, lo, hi = band
    z = float(direction @ axis)
    clipped = np.clip(z, lo, hi)
    if abs(z - clipped) < 1e-14:
        return direction
    tangent = direction - z * axis
    if np.linalg.norm(tangent) < 1e-12:
        tangent = np.eye(3)[np.argmin(abs(axis))]
        tangent -= (tangent @ axis) * axis
    tangent /= np.linalg.norm(tangent)
    return clipped * axis + np.sqrt(max(0., 1 - clipped**2)) * tangent


def iter_proposals(initial, anchor, joint, capsules, particle_radius):
    """Exact extension/closure, analytic directions, minimum-change NP rotation.

    The center is root + (graft_radius + link_length)*direction. Rotating the
    graft toward -direction then closes the link identically. Obstacle-derived
    directions are projected onto the exact root-roll feasibility band.
    """
    root = anchor.root
    local = anchor.local_joint
    radius = np.linalg.norm(local)
    if radius < 1e-12:
        return
    distance = radius + anchor.link_radius
    capsules = reachable_capsules(capsules, root, distance)
    field = CapsuleField(capsules)
    band = root_direction_band(anchor, joint)
    directions = [initial[:3, 3] - root, joint - root]
    if capsules:
        directions.append(root - np.mean([(c.start + c.end) / 2 for c in capsules], axis=0))
    for capsule in capsules:
        axis = capsule.end - capsule.start
        length = np.linalg.norm(axis)
        if length > 1e-12:
            axis /= length
            offset = root - capsule.start
            normal = offset - (offset @ axis) * axis
            directions.extend([normal, -normal, axis, -axis])
        directions.extend([root - capsule.start, root - capsule.end])
    seen = np.empty((len(directions), 3))
    count = 0
    for direction in directions:
        unit = project_direction(direction, band)
        if unit is None:
            continue
        delta = seen[:count] - unit
        if np.any(np.einsum('ij,ij->i', delta, delta) < 1e-20):
            continue
        seen[count] = unit
        count += 1
        pose = np.eye(4)
        pose[:3, :3] = _rotation_between(initial[:3, :3] @ local, -unit) @ initial[:3, :3]
        pose[:3, 3] = root + distance * unit
        gap = float(field.gaps(pose[:3, 3], particle_radius).min()) if capsules else 0.
        yield {'pose': pose, 'capsule_gap_nm': gap}


def proposals(initial, anchor, joint, capsules, particle_radius):
    """Historical ranked proposal API; first-feasible callers use iter_proposals."""
    return sorted(iter_proposals(initial, anchor, joint, capsules, particle_radius),
                  key=lambda p: (-p['capsule_gap_nm'], np.linalg.norm(p['pose'] - initial)))
