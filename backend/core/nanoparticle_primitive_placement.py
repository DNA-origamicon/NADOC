"""Invocation-local sphere/capsule feasibility for rigid NP attachments.

Enclosures contain the native strand points; covalent host exemptions are made
before enclosure, using the same endpoint/2 nm rule as duplex_obstacles. They
are never taken from display visibility or relaxed simulation coordinates.
"""
from collections import defaultdict

import numpy as np
from scipy.spatial.transform import Rotation

from backend.core.nanoparticle_capsule_placement import Capsule, root_direction_band
from backend.core.nanoparticle_capsule_clearance import enclosing_capsules, CapsuleIndex, segment_distances
from backend.core.nanoparticle_capsule_envelopes import LazyCapsuleIndex
from backend.core.overhang_root_constraints import root_preserving_rolls
from backend.core.protein import _rotation_between


def _grouped(records, accept=None):
    groups = defaultdict(list)
    for n in records:
        key = (n.get('strand_id'), n.get('helix_id'), n.get('overhang_id'))
        for name in ('backbone_position', 'base_position'):
            point = np.asarray(n[name])
            if accept is None or accept(n, point):
                groups[key].append(point)
    return groups


def _groups(records, accept=None):
    return list(_grouped(records, accept).values())


def _enclose(records, *, span=.5, padding=.25):
    return [capsule for points in _groups(records)
            for capsule in enclosing_capsules(points, padding=padding, max_span=span)]


class _UnionIndex:
    def __init__(self, *indices):
        self.indices = indices

    def minimum_gap(self, moving, ceiling=1., *, _witness=None):
        for index in self.indices:
            ceiling = min(ceiling, index.minimum_gap(moving, ceiling=ceiling, _witness=_witness))
        return ceiling


def _transform(capsules, rotation, translation):
    return [Capsule(rotation @ c.start + translation, rotation @ c.end + translation, c.radius)
            for c in capsules]


class PrimitiveClearances:
    """Prepared coarse volumes; no nucleotide clouds emitted during a solve."""
    def __init__(self, design, particle, anchors, geometry, anchor_joints, proteins, *, prepared=None):
        owned = {r.strand_id for c in design.nanoparticle_conjugations
                 if c.nanoparticle_id == particle.id for r in c.surface_strands}
        bound = {a.strand_id for a in anchors}
        targets = {a.overhang_id for a in anchors}
        reused = (prepared[0].static(geometry, owned, targets, prepared[1])
                  if prepared is not None else None)
        grouped = (reused.grouped if reused is not None else
                   _grouped([n for n in geometry if n.get('strand_id') not in owned
                             and n.get('overhang_id') not in targets]))
        static_groups = list(grouped.values())
        # Coarse envelopes guide analytic proposals only. Acceptance uses the
        # exact fine envelopes below, lazily fitted near possible contacts.
        self.static = ((reused.coarse if reused is not None else
                        [Capsule.enclosing(points) for points in static_groups])
                       if len(anchors) == 1 else [])
        # Protein atoms are conservative small spheres. This path does not
        # silently disregard coating/protein obstacles when they are present.
        self.proteins = [Capsule(p, p, .2) for p in proteins]
        self.others = [Capsule(p.pose.to_array()[:3, 3], p.pose.to_array()[:3, 3], p.diameter_nm / 2)
                       for p in design.nanoparticles if p.id != particle.id]
        initial = particle.pose.to_array()
        free = _enclose([n for n in geometry if n.get('strand_id') in owned - bound], span=.5)
        self.free = _transform(free, initial[:3, :3].T, -initial[:3, :3].T @ initial[:3, 3])
        self.extra_index = CapsuleIndex(self.proteins + self.others)
        shared = reused if reused is not None else LazyCapsuleIndex(static_groups)
        self.static_index = _UnionIndex(shared, self.extra_index)
        self.free_index = CapsuleIndex(self.free)
        self.radius = particle.diameter_nm / 2
        self.rows = []
        self.bands = []
        for a, joint in anchor_joints:
            hosts = {n.get('strand_id') for n in geometry if n.get('overhang_id') == a.overhang_id}
            excluded, replacements = [], []
            for index, ((strand_id, _, overhang_id), points) in enumerate(grouped.items()):
                if overhang_id is not None or strand_id not in hosts:
                    continue
                points = np.asarray(points)
                keep = np.linalg.norm(points - a.root, axis=1) > 2.
                if not np.all(keep):
                    excluded.append(index)
                    replacements.append(points[keep])
            obstacles = _UnionIndex(shared.excluding_groups(excluded),
                                    LazyCapsuleIndex(replacements), self.extra_index)
            moving = _enclose([n for n in geometry if n.get('strand_id') == a.strand_id
                               or n.get('overhang_id') == a.overhang_id], span=.5)
            self.rows.append((a, joint, moving, obstacles))
            self.bands.append(root_direction_band(a, joint))

    def _swing(self, pose, row):
        a, joint, _, _ = self.rows[row]
        ray = pose[:3, :3] @ a.local_joint + pose[:3, 3] - a.root
        norm = np.linalg.norm(ray)
        if norm < 1e-12:
            ray = joint - a.root
            norm = np.linalg.norm(ray)
        axis = ray / norm
        swing = _rotation_between(joint - a.root, ray)
        if a.export_root_bond is not None:
            rolls = root_preserving_rolls(swing, axis, a.root, a.export_root_bond, [0.])
            if len(rolls):
                swing = Rotation.from_rotvec(axis * min(rolls, key=abs)).as_matrix() @ swing
        return swing, a.root - swing @ a.root

    def __call__(self, pose):
        center = pose[:3, 3]
        sphere = [Capsule(center, center, self.radius)]
        gaps, contacts = [], []

        def query(index, moving, left, right=None):
            witness = []
            gaps.append(index.minimum_gap(moving, _witness=witness))
            contacts.append((left, right, witness[0]) if witness else None)

        query(self.static_index, sphere, 'sphere')
        moving_sets = []
        for i, (a, joint, moving, obstacles) in enumerate(self.rows):
            swing, translation = self._swing(pose, i)
            moved = _transform(moving, swing, translation)
            # One minimum per collision class keeps constraint vectors small.
            local = _transform(moved, pose[:3, :3].T, -pose[:3, :3].T @ center)
            query(obstacles, moved, (i, 'world'))
            query(self.free_index, local, (i, 'local'))
            query(CapsuleIndex(sphere), moved, (i, 'world'), 'sphere')
            moving_sets.append(moved)
        for i, moving in enumerate(moving_sets):
            for j, other in enumerate(moving_sets[i + 1:], i + 1):
                query(CapsuleIndex(other), moving, (i, 'world'), (j, 'world'))
        self._last_contacts = (pose.copy(), np.asarray(gaps), contacts)
        return self._last_contacts[1]

    def sphere_exclusion_contact(self, pose):
        """Offer a current sphere contact only when fixed duplexes are clear.

        A graft-axis twist preserves the duplexes, so it cannot repair their
        static or mutual collisions. Moving-corona and NP-core classes still
        need the complete trial query after each proposed twist.
        """
        previous = getattr(self, '_last_contacts', None)
        if previous is None or not np.array_equal(pose, previous[0]):
            return None
        _, gaps, contacts = previous
        fixed = [1 + 3 * i for i in range(len(self.rows))]
        fixed.extend(range(1 + 3 * len(self.rows), len(gaps)))
        if gaps[0] >= 0 or np.any(gaps[fixed] < -1e-6) or contacts[0] is None:
            return None
        _, _, (_, _, p, q, radius) = contacts[0]
        return self.radius, (p, q, radius)

    def linearization(self, pose):
        """Hold nearest pairs only for derivatives; trials still query all pairs.

        Each active pair has the same first derivative as the global minimum
        away from contact switches. We differentiate its exact finite-segment
        distance and the native root-preserving roll, without a spatial search.
        At switches this supplies one active branch; full trial/acceptance gaps
        remain authoritative, including any newly active obstacle.
        """
        previous = getattr(self, '_last_contacts', None)
        if previous is None or not np.array_equal(pose, previous[0]):
            return None
        _, values, contacts = previous

        def nearby(candidate):
            transformations = {}

            def endpoints(role, index):
                if role == 'sphere':
                    return candidate[:3, 3], candidate[:3, 3], self.radius
                row, frame = role
                if row not in transformations:
                    transformations[row] = self._swing(candidate, row)
                rotation, translation = transformations[row]
                capsule = self.rows[row][2][index]
                p = rotation @ capsule.start + translation
                q = rotation @ capsule.end + translation
                if frame == 'local':
                    p = candidate[:3, :3].T @ (p - candidate[:3, 3])
                    q = candidate[:3, :3].T @ (q - candidate[:3, 3])
                return p, q, capsule.radius

            result = values.copy()
            active, pairs = [], []
            for i, contact in enumerate(contacts):
                if contact is None or values[i] >= 0:
                    continue
                left, right, (moving, static, p, q, radius) = contact
                a, b, r = endpoints(left, moving)
                c, d, s = endpoints(right, static) if right is not None else (p, q, radius)
                active.append(i)
                pairs.append((a, b, c, d, r + s))
            if pairs:
                a, b, c, d = (np.asarray([row[i] for row in pairs]) for i in range(4))
                result[active] = segment_distances(a, b, c, d) - np.asarray([row[4] for row in pairs])
            return result

        return nearby
