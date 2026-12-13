"""Bounded first-feasible rigid placement with analytic attachment derivatives.

This is a numerical proposal kernel, not an authoring operation. It preserves
rigid graft sites and solves closure/root direction first, then inexpensive
capsule exclusion. It does not optimize distal distance or clearance quality.
An exhausted attempt is unresolved, never a proof that a placement is impossible.
The consumer must still materialize and check the accepted native geometry.
"""

from functools import lru_cache
from itertools import chain

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

_TOLERANCE = 5e-7


def _skew(vector):
    x, y, z = vector
    return np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])


def _rigid_pose(pose):
    pose = np.asarray(pose, dtype=float)
    if (pose.shape != (4, 4) or not np.isfinite(pose).all()
            or not np.allclose(pose[3], [0, 0, 0, 1], atol=1e-12, rtol=0)
            or not np.allclose(pose[:3, :3].T @ pose[:3, :3], np.eye(3), atol=1e-8, rtol=0)
            or abs(np.linalg.det(pose[:3, :3]) - 1) > 1e-8):
        raise ValueError("A finite proper rigid pose is required")
    return pose.copy()


class _RigidProblem:
    """Six rigid coordinates, or three rotation coordinates with a fixed center."""

    def __init__(self, initial, local, roots, lengths, bands, fixed_center):
        self.initial, self.local, self.roots, self.lengths = initial, local, roots, lengths
        self.fixed_center = fixed_center
        self.scale = max(float(np.linalg.norm(local, axis=1).max()), 1.0)
        self.bands = [(i, np.asarray(axis), lo, hi)
                      for i, band in enumerate(bands) if band is not None
                      for axis, lo, hi in [band]]
        self.state = lru_cache(maxsize=128)(self._state)

    def coordinates(self, pose):
        rotation = Rotation.from_matrix(pose[:3, :3]).as_rotvec() * self.scale
        return rotation if self.fixed_center else np.r_[pose[:3, 3], rotation]

    def _state(self, coordinates):
        x = np.asarray(coordinates)
        vector = x[-3:] / self.scale
        angle = np.linalg.norm(vector)
        cross = _skew(vector)
        if angle < 1e-5:
            a = 0.5 - angle**2 / 24 + angle**4 / 720
            b = 1 / 6 - angle**2 / 120 + angle**4 / 5040
        else:
            a = (1 - np.cos(angle)) / angle**2
            b = (angle - np.sin(angle)) / angle**3
        right = np.eye(3) - a * cross + b * cross @ cross
        rotation = Rotation.from_rotvec(vector).as_matrix()
        pose = np.eye(4)
        pose[:3, :3] = rotation
        pose[:3, 3] = self.initial[:3, 3] if self.fixed_center else x[:3]
        rays = self.local @ rotation.T + pose[:3, 3] - self.roots
        derivatives = np.array([-rotation @ _skew(site) @ right / self.scale for site in self.local])
        if not self.fixed_center:
            derivatives = np.concatenate((np.broadcast_to(np.eye(3), derivatives.shape), derivatives), axis=2)
        return pose, rays, derivatives

    def cheap_values(self, x):
        _, rays, _ = self.state(tuple(x))
        values = list(np.linalg.norm(rays, axis=1) - self.lengths)
        for i, axis, lo, hi in self.bands:
            projected = rays[i] @ axis
            values.extend((projected - self.lengths[i] * lo,
                           self.lengths[i] * hi - projected))
        return np.asarray(values)

    def cheap_jacobian(self, x):
        _, rays, derivatives = self.state(tuple(x))
        unit = rays / np.maximum(np.linalg.norm(rays, axis=1)[:, None], 1e-15)
        rows = list(np.einsum("ij,ijk->ik", unit, derivatives))
        for i, axis, _lo, _hi in self.bands:
            derivative = axis @ derivatives[i]
            rows.extend((derivative, -derivative))
        return np.asarray(rows)

    def feasible(self, x):
        _, rays, _ = self.state(tuple(x))
        distances = np.linalg.norm(rays, axis=1)
        if np.max(np.abs(distances - self.lengths)) > _TOLERANCE:
            return False
        return all(lo - _TOLERANCE <= (rays[i] @ axis) / distances[i] <= hi + _TOLERANCE
                   for i, axis, lo, hi in self.bands)


class _Found(Exception):
    def __init__(self, coordinates):
        self.coordinates = coordinates.copy()


def feasible_poses(initial, local_joints, roots, lengths, *, constraints, bands=(),
                   seed_poses=(), fixed_center=False, starts=8, iterations=60, prefer_seeds=False):
    """Yield valid rigid poses lazily, stopping each attempt at first feasibility.

    ``constraints(pose)`` supplies finite capsule/sphere signed gaps in nm. It
    must not emit molecular geometry. Root bands are aligned ``(unit_axis, lo,
    hi)`` tuples restricting the root-to-graft unit direction, or ``None``.
    At most ``starts`` deterministic attempts run; collision polish uses at
    most two passes of 12 residual evaluations per attempt and analytic attachment
    Jacobians. A second pass only repairs exclusions reopened by exact closure.
    Closing this generator after accepting a proposal performs no further work.
    """
    initial = _rigid_pose(initial)
    local = np.asarray(local_joints, dtype=float)
    roots = np.asarray(roots, dtype=float)
    lengths = np.asarray(lengths, dtype=float)
    if (local.ndim != 2 or local.shape[1:] != (3,) or len(local) < 1
            or roots.shape != local.shape or lengths.shape != (len(local),)
            or not all(np.isfinite(value).all() for value in (local, roots, lengths))
            or np.any(lengths <= 0)):
        raise ValueError("Aligned finite positive-length attachments are required")
    if (not isinstance(starts, int) or starts < 1
            or not isinstance(iterations, int) or iterations < 1):
        raise ValueError("Positive integer attempt and iteration counts are required")
    bands = list(bands) if len(bands) else [None] * len(local)
    if len(bands) != len(local):
        raise ValueError("Root bands must align with attachments")
    for band in bands:
        if band is None:
            continue
        axis, lo, hi = band
        axis = np.asarray(axis, dtype=float)
        if (axis.shape != (3,) or not np.isfinite(axis).all()
                or abs(np.linalg.norm(axis) - 1) > 1e-8
                or not np.isfinite([lo, hi]).all() or not -1 <= lo <= hi <= 1):
            raise ValueError("A root band requires a finite unit axis and ordered bounds in [-1,1]")

    order = np.lexsort(tuple(np.c_[roots, local, lengths].T[::-1]))
    local, roots, lengths = local[order], roots[order], lengths[order]
    bands = [bands[i] for i in order]
    reach = lengths + np.linalg.norm(local, axis=1)
    lower, upper = np.max(roots - reach[:, None], axis=0), np.min(roots + reach[:, None], axis=0)
    if np.any(lower > upper):
        return
    if fixed_center:
        distances = np.linalg.norm(initial[:3, 3] - roots, axis=1)
        if np.any(distances > reach + _TOLERANCE) or np.any(
                distances < np.abs(np.linalg.norm(local, axis=1) - lengths) - _TOLERANCE):
            return
    problem = _RigidProblem(initial, local, roots, lengths, bands, fixed_center)
    counts = {"cheap_evaluations": 0, "collision_evaluations": 0,
              "constraint_evaluations": 0, "analytic_evaluations": 0,
              "contact_twist_evaluations": 0,
              "contact_derivative_evaluations": 0}
    gap_shape = None
    linearizations = {}

    @lru_cache(maxsize=128)
    def collision_values(coordinates):
        nonlocal gap_shape
        counts["constraint_evaluations"] += 1
        pose = problem.state(coordinates)[0]
        gaps = np.asarray(constraints(pose), dtype=float).reshape(-1)
        if not np.isfinite(gaps).all():
            raise ValueError("Capsule constraints must return finite signed gaps")
        if gap_shape is not None and gaps.shape != gap_shape:
            raise ValueError("Capsule constraint count must remain fixed during a solve")
        gap_shape = gaps.shape
        linearize = getattr(constraints, 'linearization', None)
        if linearize is not None:
            local = linearize(pose)
            if local is not None:
                if len(linearizations) >= 128:
                    linearizations.pop(next(iter(linearizations)))
                linearizations[coordinates] = local
        return gaps

    def collision_feasible(x):
        return bool(np.all(collision_values(tuple(x)) >= -_TOLERANCE))

    def solve(seed, collisions):
        def residual(x):
            counts["collision_evaluations" if collisions else "cheap_evaluations"] += 1
            if problem.feasible(x) and (not collisions or collision_feasible(x)):
                raise _Found(x)
            values = problem.cheap_values(x)
            values[len(local):] = np.minimum(values[len(local):], 0)
            if collisions:
                values = np.r_[values, np.minimum(collision_values(tuple(x)), 0)]
            return values

        def jacobian(x):
            values = problem.cheap_values(x)
            derivative = problem.cheap_jacobian(x)
            derivative[len(local):][values[len(local):] >= 0] = 0
            if collisions:
                gaps = collision_values(tuple(x))
                numerical = np.zeros((len(gaps), len(x)))
                active = gaps < 0
                if np.any(active):
                    nearby = linearizations.get(tuple(x))
                    for i in range(len(x)):
                        offset = x.copy()
                        offset[i] += 1e-5
                        if nearby is not None:
                            counts['contact_derivative_evaluations'] += 1
                        shifted = (nearby(problem.state(tuple(offset))[0]) if nearby is not None
                                   else collision_values(tuple(offset)))
                        numerical[active, i] = (shifted[active] - gaps[active]) / 1e-5
                derivative = np.r_[derivative, numerical]
            return derivative

        try:
            result = least_squares(residual, seed, jac=jacobian, method="trf",
                                   max_nfev=min(iterations, 12) if collisions else iterations,
                                   ftol=1e-10, xtol=1e-10, gtol=1e-10)
            return result.x
        except _Found as found:
            return found.coordinates

    circle_seeds = []
    seed_poses = tuple(seed_poses)

    def seeds():
        supplied = 0
        for _, _, x in sorted(circle_seeds, key=lambda row: row[:2])[:min(3, starts)]:
            yield x
            supplied += 1
        # Reserve fallback capacity for the current pose and deterministic
        # orientation starts instead of spending every attempt on nearby guides.
        supplied_poses = (chain(seed_poses[:3], (initial,)) if prefer_seeds
                          else chain((initial,), seed_poses))
        for pose in supplied_poses:
            if supplied >= starts:
                return
            pose = _rigid_pose(pose)
            yield problem.coordinates(pose)
            supplied += 1
        rng = np.random.default_rng(71293)
        for _ in range(supplied, starts):
            pose = np.eye(4)
            pose[:3, :3] = Rotation.random(random_state=rng).as_matrix()
            pose[:3, 3] = initial[:3, 3] if fixed_center else rng.uniform(lower, upper)
            yield problem.coordinates(pose)

    accepted = []

    def proposal(x, attempt, method="capsule-feasible-rigid-v1"):
        pose = problem.state(tuple(x))[0]
        accepted.append(pose.copy())
        gaps = collision_values(tuple(x))
        return {"pose": pose.copy(), "placement_method": method,
                "optimizer_success": True, "attempt": attempt,
                "max_link_error_nm": float(np.max(np.abs(problem.cheap_values(x)[:len(local)]))),
                "nearest_anchor_nm": float(np.linalg.norm(pose[:3, 3] - roots, axis=1).min()),
                "upper_bound_nm": float(reach.min()),
                "minimum_constraint_gap_nm": float(gaps.min()) if len(gaps) else 0.0,
                **counts}

    # Algebraic starts get the first full checks. They never bypass exact
    # closure, root bands or any exclusion class, even if the coarse score is good.
    if prefer_seeds and not fixed_center:
        for pose in seed_poses:
            x = problem.coordinates(_rigid_pose(pose))
            if problem.feasible(x) and collision_feasible(x):
                yield proposal(x, 0, 'capsule-algebraic-start-v1')

    if len(local) == 2 and not fixed_center:
        from backend.core.nanoparticle_two_link_placement import two_link_poses, sphere_contact_twist

        sphere_contact = getattr(constraints, 'sphere_exclusion_contact', None)

        current = problem.coordinates(initial)
        if problem.feasible(current) and collision_feasible(current):
            yield proposal(current, 0)
        for pose in two_link_poses(initial, local, roots, lengths, bands=bands):
            counts["analytic_evaluations"] += 1
            x = problem.coordinates(pose)
            if (any(np.linalg.norm(pose - old) < 1e-7 for old in accepted)
                    or not problem.feasible(x)):
                continue
            if collision_feasible(x):
                yield proposal(x, 0, "capsule-two-link-analytic-v1")
            else:
                # Rank unresolved, exactly closed starts only. Once a pose is
                # feasible it is yielded immediately, without clearance ranking.
                penalty = float(np.linalg.norm(np.minimum(collision_values(tuple(x)), 0)))
                circle_seeds.append((penalty, counts["analytic_evaluations"], x))
                # These rotations fix both world grafts exactly. Only try them
                # when the current native witness says the fixed duplexes are
                # clear; every proposed pose still passes full constraints.
                for _ in range(4) if sphere_contact is not None else ():
                    pose = problem.state(tuple(x))[0]
                    contact = sphere_contact(pose)
                    if contact is None:
                        break
                    twisted = sphere_contact_twist(pose, local, *contact)
                    if twisted is None:
                        break
                    x = problem.coordinates(twisted)
                    if not problem.feasible(x):
                        break
                    counts['contact_twist_evaluations'] += 1
                    if collision_feasible(x):
                        yield proposal(x, 0, 'capsule-two-link-contact-v1')
                        break

    for attempt, seed in enumerate(seeds(), 1):
        x = seed if problem.feasible(seed) else solve(seed, False)
        if not problem.feasible(x):
            continue
        for _ in range(2):
            if collision_feasible(x):
                break
            x = solve(x, True)
            if not collision_feasible(x):
                break
            if not problem.feasible(x):
                # Capsule polish can leave a small link residual. Restoring
                # exact closure can reopen a collision, so permit one bounded
                # repair pass and check both predicates again before yielding.
                x = solve(x, False)
                if not problem.feasible(x):
                    break
        if not problem.feasible(x) or not collision_feasible(x):
            continue
        pose = problem.state(tuple(x))[0]
        if any(np.linalg.norm(pose - old) < 1e-7 for old in accepted):
            continue
        yield proposal(x, attempt)
