"""Exact two-link rigid proposals from sphere intersections and root bands.

For each deterministic body rotation, admissible centers lie on the intersection
circle of two tether spheres. Root direction bands cut that circle into angular
intervals. This generator proposes nearby interval points without a molecular
search or distance-quality objective. Exhaustion does not prove infeasibility.
"""

import numpy as np
from scipy.spatial.transform import Rotation

_TAU = 2 * np.pi


def sphere_contact_twist(pose, local, sphere_radius, contact):
    """Propose the nearest contact-boundary angle while fixing both grafts.

    The NP center moves on the circle about its two world graft joints. A
    closest point on the current static capsule gives a trigonometric sphere
    exclusion boundary. This is a proposal only: the capsule's closest point
    or a different obstacle can become active, so callers must recheck every
    clearance class and may repeat with its new contact. No quality objective
    or molecular positions are evaluated here.
    """
    joints = np.asarray(local) @ pose[:3, :3].T + pose[:3, 3]
    axis = joints[1] - joints[0]
    length = np.linalg.norm(axis)
    if length < 1e-12:
        return None
    axis /= length
    midpoint = np.mean(joints, axis=0)
    center = pose[:3, 3]
    circle_center = midpoint + axis * ((center - midpoint) @ axis)
    u = center - circle_center
    v = np.cross(axis, u)
    p, q, radius = contact
    p, q = np.asarray(p), np.asarray(q)
    segment = q - p
    distance2 = segment @ segment
    foot = p + segment * (np.clip((center - p) @ segment / distance2, 0, 1)
                          if distance2 > 1e-24 else 0.)
    w = circle_center - foot
    a, b = w @ u, w @ v
    magnitude = np.hypot(a, b)
    # Interior clearance avoids a rounding-sized overlap at native emission.
    boundary = ((sphere_radius + radius + .001)**2 - w @ w - u @ u) / 2
    if magnitude < 1e-12 or abs(boundary / magnitude) > 1:
        return None
    phase, offset = np.arctan2(b, a), np.arccos(boundary / magnitude)
    angles = [(value + np.pi) % _TAU - np.pi for value in (phase - offset, phase + offset)]
    rotation = Rotation.from_rotvec(axis * min(angles, key=abs)).as_matrix()
    proposal = pose.copy()
    proposal[:3, :3] = rotation @ pose[:3, :3]
    proposal[:3, 3] = midpoint + rotation @ (center - midpoint)
    return proposal


def _rotations(initial, local, roots, lengths):
    rotation = initial[:3, :3]
    yield rotation
    graft = rotation @ (local[1] - local[0])
    target = roots[1] - roots[0]
    graft_length, target_length = np.linalg.norm(graft), np.linalg.norm(target)
    if min(graft_length, target_length) < 1e-12:
        return
    a, b = graft / graft_length, target / target_length
    angle = np.arccos(np.clip(a @ b, -1, 1))
    axis = np.cross(a, b)
    if np.linalg.norm(axis) < 1e-12:
        if angle < 1e-12:
            return
        axis = np.cross(a, np.eye(3)[np.argmin(np.abs(a))])
    axis /= np.linalg.norm(axis)
    cosine = (graft_length**2 + target_length**2 - lengths.sum()**2) / (2 * graft_length * target_length)
    # Start just inside the first orientation that permits the sphere circles
    # to meet. Later rotations open the circle instead of closing into obstacles.
    required = max(0., angle - np.arccos(np.clip(cosine, -1, 1)))
    for fraction in (.05, .25, .5, 1.):
        turn = required + (angle - required) * fraction
        if turn > 1e-12:
            yield Rotation.from_rotvec(axis * turn).as_matrix() @ rotation
    aligned = Rotation.from_rotvec(axis * angle).as_matrix() @ rotation
    for turn in (np.pi / 4, -np.pi / 4, np.pi):
        yield Rotation.from_rotvec(b * turn).as_matrix() @ aligned


def _angles(center, u, v, radius, sphere_centers, lengths, bands, preferred):
    constraints, cuts = [], [0., _TAU]
    for i, band in enumerate(bands):
        if band is None:
            continue
        axis, lo, hi = band
        constant = np.dot(center - sphere_centers[i], axis)
        a, b = radius * np.dot(u, axis), radius * np.dot(v, axis)
        lower, upper = lengths[i] * lo, lengths[i] * hi
        constraints.append((a, b, constant, lower, upper))
        magnitude = np.hypot(a, b)
        if magnitude < 1e-14:
            if not lower - 1e-10 <= constant <= upper + 1e-10:
                return []
            continue
        phase = np.arctan2(b, a)
        for bound in (lower, upper):
            ratio = (bound - constant) / magnitude
            if -1 <= ratio <= 1:
                offset = np.arccos(ratio)
                cuts.extend(((phase - offset) % _TAU, (phase + offset) % _TAU))

    def valid(angle):
        return all(lo - 1e-10 <= c + a * np.cos(angle) + b * np.sin(angle) <= hi + 1e-10
                   for a, b, c, lo, hi in constraints)

    cuts = np.unique(cuts)
    choices = [cut for cut in cuts[:-1] if valid(cut)]
    preferred %= _TAU
    for lower, upper in zip(cuts[:-1], cuts[1:]):
        if not valid((lower + upper) / 2):
            continue
        choices.append((lower + upper) / 2)
        for offset in (0., np.pi / 2, -np.pi / 2, np.pi):
            target = (preferred + offset) % _TAU
            choices.extend(np.clip(target + shift, lower, upper) for shift in (-_TAU, 0., _TAU))
    choices = np.unique(np.asarray(choices) % _TAU)
    return sorted((float(angle) for angle in choices if valid(angle)),
                  key=lambda angle: abs((angle - preferred + np.pi) % _TAU - np.pi))


def two_link_poses(initial, local, roots, lengths, *, bands=()):
    """Yield rigid 4x4 poses with exact two-link closure and valid root bands.

    Inputs are finite, validated two-link arrays from the calling feasibility
    kernel. Fixed-center placement must use its separate rotation-only solver.
    Coincident tether spheres retain the general fallback rather than pretending
    their two-dimensional intersection is a circle.
    """
    if len(local) != 2:
        return
    local, roots, lengths = np.asarray(local), np.asarray(roots), np.asarray(lengths)
    bands = list(bands) if len(bands) else [None, None]
    seen = []
    for rotation in _rotations(initial, local, roots, lengths):
        sphere_centers = roots - local @ rotation.T
        axis = sphere_centers[1] - sphere_centers[0]
        distance = np.linalg.norm(axis)
        if (distance < 1e-12 or distance > lengths.sum() + 1e-10
                or distance < abs(lengths[0] - lengths[1]) - 1e-10):
            continue
        axis /= distance
        axial = (lengths[0]**2 - lengths[1]**2 + distance**2) / (2 * distance)
        radius2 = lengths[0]**2 - axial**2
        if radius2 < -1e-9:
            continue
        radius = np.sqrt(max(0., radius2))
        center = sphere_centers[0] + axial * axis
        u = initial[:3, 3] - center
        u -= (u @ axis) * axis
        if np.linalg.norm(u) < 1e-12:
            u = np.eye(3)[np.argmin(np.abs(axis))].copy()
            u -= (u @ axis) * axis
        u /= np.linalg.norm(u)
        v = np.cross(axis, u)
        preferred = np.arctan2((initial[:3, 3] - center) @ v, (initial[:3, 3] - center) @ u)
        for angle in _angles(center, u, v, radius, sphere_centers, lengths, bands, preferred):
            pose = np.eye(4)
            pose[:3, :3] = rotation
            pose[:3, 3] = center + radius * (u * np.cos(angle) + v * np.sin(angle))
            if any(np.linalg.norm(pose - old) < 1e-9 for old in seen):
                continue
            seen.append(pose.copy())
            yield pose
