"""Obstacle-aware algebraic starting poses, never an acceptance oracle.

Single links use exact radial extension. Multiple links align grafts to reachable
root endpoints by a proper least-squares rigid rotation; two-link sphere-circle
intersection then gives exact closure. Coarse excluded volumes rank this finite
family before any native checks. This is not a global clearance optimum.
"""
import numpy as np

from backend.core.nanoparticle_capsule_placement import (
    CapsuleField, iter_proposals, project_direction, reachable_capsules, root_direction_band,
)
from backend.core.nanoparticle_two_link_placement import two_link_poses


def _directions(center, capsules):
    candidates = list(np.eye(3)) + list(-np.eye(3))
    for c in capsules:
        delta = c.end - c.start
        squared = delta @ delta
        foot = c.start + delta * (np.clip((center - c.start) @ delta / squared, 0, 1)
                                 if squared > 1e-24 else 0.)
        candidates.extend((center - foot, center - c.start, center - c.end, delta, -delta))
    seen = set()
    for vector in candidates:
        norm = np.linalg.norm(vector)
        if norm < 1e-12:
            continue
        unit = vector / norm
        key = tuple(np.round(unit, 10))
        if key not in seen:
            seen.add(key)
            yield unit


def algebraic_starts(initial, anchors, joints, capsules, particle_radius):
    """Return ranked starts based on size, native reach, grafts and exclusions.

    Coarse negative gaps only affect ordering. They cannot reject a placement:
    fine capsules and emitted native geometry remain the authoritative checks.
    No input design, saved pose or root/link length is modified here.
    """
    if len(anchors) == 1:
        rows = list(iter_proposals(initial, anchors[0], joints[0][1], capsules, particle_radius))
        rows.sort(key=lambda row: (-row['capsule_gap_nm'], tuple(row['pose'].ravel())))
        return [row['pose'] for row in rows]

    # Canonicalize rows so selection order cannot choose an alternative seed.
    pairs = {a.overhang_id: joint for a, joint in joints}
    anchors = sorted(anchors, key=lambda a: tuple(np.r_[a.root, a.local_joint, a.link_radius]))
    local = np.asarray([a.local_joint for a in anchors])
    roots = np.asarray([a.root for a in anchors])
    lengths = np.asarray([a.link_radius for a in anchors])
    bands = [root_direction_band(a, pairs[a.overhang_id]) for a in anchors]
    origin = roots.mean(axis=0)
    reach = np.max(np.linalg.norm(roots - origin, axis=1) + lengths + np.linalg.norm(local, axis=1))
    capsules = reachable_capsules(capsules, origin, reach)
    field = CapsuleField(capsules)

    def score(pose):
        gap = float(field.gaps(pose[:3, 3], particle_radius).min()) if capsules else 0.
        rays = local @ pose[:3, :3].T + pose[:3, 3] - roots
        error = float(np.linalg.norm(np.linalg.norm(rays, axis=1) - lengths))
        return (round(max(0., -gap) + error, 8), -gap, tuple(pose.ravel()))

    centered = local - local.mean(axis=0)
    guides = []
    for direction in _directions(origin, capsules):
        targets = roots + lengths[:, None] * np.asarray([project_direction(direction, b) for b in bands])
        # The radial term resolves the otherwise free roll of collinear grafts,
        # placing the NP core outward rather than through the host. All factors
        # have nm units; actual graft radii include the native spacer geometry.
        covariance = centered.T @ (targets - targets.mean(axis=0))
        covariance += np.outer(local.mean(axis=0), -direction * np.mean(np.linalg.norm(local, axis=1)))
        u, _, vt = np.linalg.svd(covariance)
        rotation = vt.T @ np.diag([1., 1., np.linalg.det(vt.T @ u.T)]) @ u.T
        pose = np.eye(4)
        pose[:3, :3] = rotation
        pose[:3, 3] = np.mean(targets - local @ rotation.T, axis=0)
        guides.append(pose)
    guides.sort(key=score)
    if len(anchors) == 2:
        # Three algebraic orientations supplement (rather than replace) the
        # existing bounded search. Circle candidates enforce both root bands.
        # Keep guides too: coincident tether spheres have a spherical solution
        # surface, which the circle generator deliberately does not enumerate.
        rows = guides + [pose for guide in guides[:3]
                         for pose in two_link_poses(guide, local, roots, lengths, bands=bands)]
    else:
        rows = guides
    rows.sort(key=score)
    result = []
    for pose in rows:
        if not any(np.linalg.norm(pose - old) < 1e-8 for old in result):
            result.append(pose)
            if len(result) == 8:
                break
    return result
