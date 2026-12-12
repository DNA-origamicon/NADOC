"""Deterministic distal placement with lexicographic bundle clearance.

The six rigid-body coordinates and a lower bound on every root distance are
optimized together. Link lengths and core exclusion are constraints, never soft
penalties traded against distance. Molecular root and duplex checks belong to
the native-operation replay and are mandatory before accepting a proposal.
"""

from functools import lru_cache

import numpy as np
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation


def distal_poses(
    initial,
    local_joints,
    roots,
    link_lengths,
    obstacles=(),
    exclusion=0.0,
    *,
    starts=24,
    pose_constraints=None,
    seed_poses=(),
    bundle_clearance=None,
    fixed_center=False,
    _seed_indices=None,
):
    initial = np.asarray(initial, dtype=float)
    local = np.asarray(local_joints, dtype=float)
    roots = np.asarray(roots, dtype=float)
    lengths = np.asarray(link_lengths, dtype=float)
    obstacles = np.asarray(obstacles, dtype=float).reshape(-1, 3)
    if (
        initial.shape != (4, 4)
        or local.ndim != 2
        or local.shape[1:] != (3,)
        or roots.shape != local.shape
        or lengths.shape != (len(local),)
    ):
        raise ValueError("Aligned rigid attachment inputs are required")
    if not 1 <= len(local) <= 4 or np.any(lengths <= 0) or starts < 1:
        raise ValueError(
            "One to four positive-length links and at least one start are required"
        )
    if (
        not all(
            np.isfinite(v).all() for v in (initial, local, roots, lengths, obstacles)
        )
        or not np.isfinite(exclusion)
        or exclusion < 0
    ):
        raise ValueError("Finite coordinates and nonnegative exclusion are required")
    # Canonical ordering removes selection-order dependence, including seeds.
    order = np.lexsort(tuple(np.c_[roots, local, lengths].T[::-1]))
    local, roots, lengths = local[order], roots[order], lengths[order]
    bounds_r = lengths + np.linalg.norm(local, axis=1)
    lower = np.max(roots - bounds_r[:, None], axis=0)
    upper = np.min(roots + bounds_r[:, None], axis=0)
    if np.any(lower > upper):
        return []
    if fixed_center:
        lower = upper = initial[:3, 3].copy()
    max_distance = float(bounds_r.min())

    @lru_cache(maxsize=128)
    def pose_at(coordinates):
        x = np.asarray(coordinates)
        matrix = np.eye(4)
        matrix[:3, :3] = Rotation.from_rotvec(x[3:6]).as_matrix()
        matrix[:3, 3] = x[:3]
        return matrix

    def pose(x):
        return pose_at(tuple(x[:6]))

    def links(x):
        matrix = pose(x)
        return (
            np.linalg.norm(local @ matrix[:3, :3].T + x[:3] - roots, axis=1) - lengths
        )

    @lru_cache(maxsize=128)
    def molecular_gaps(coordinates):
        # SLSQP repeats its base point for values/Jacobians and perturbs the
        # seventh (distance-bound) variable. Neither changes molecular geometry.
        # Exact keys only: nearby poses must still get independent checks. This
        # bounded cache belongs to this solve, never another design or replay.
        return (
            pose_constraints(pose(np.asarray(coordinates)))
            if pose_constraints is not None
            else []
        )

    def gaps(x):
        extra = molecular_gaps(tuple(x[:6]))
        return np.r_[
            np.linalg.norm(x[:3] - roots, axis=1) - x[6],
            np.linalg.norm(x[:3] - obstacles, axis=1) - exclusion,
            extra,
        ]

    # Both objectives depend only on the center. With an explicitly fixed
    # center, an already feasible pose is already optimal; do not resample it.
    if fixed_center:
        distances = np.linalg.norm(initial[:3, 3] - roots, axis=1)
        x = np.r_[
            initial[:3, 3],
            Rotation.from_matrix(initial[:3, :3]).as_rotvec(),
            distances.min(),
        ]
        error = float(np.max(np.abs(links(x))))
        if error <= 1e-6 and np.min(gaps(x)) >= -1e-6:
            return [
                {
                    "pose": initial.copy(),
                    "nearest_anchor_nm": float(distances.min()),
                    "max_link_error_nm": error,
                    "upper_bound_nm": max_distance,
                    "optimizer_success": True,
                    "bundle_clearance_nm": float(bundle_clearance(initial))
                    if bundle_clearance
                    else 0.0,
                }
            ]

    rng = np.random.default_rng(71293)
    seeds = [
        np.r_[
            np.clip(initial[:3, 3], lower, upper),
            Rotation.from_matrix(initial[:3, :3]).as_rotvec(),
            0.0,
        ]
    ]
    for candidate in seed_poses:
        seeds.append(
            np.r_[
                candidate[:3, 3],
                Rotation.from_matrix(candidate[:3, :3]).as_rotvec(),
                0.0,
            ]
        )
    for _ in range(max(0, starts - len(seeds))):
        center = rng.uniform(lower, upper)
        seeds.append(np.r_[center, Rotation.random(random_state=rng).as_rotvec(), 0.0])
    # A single tether has an exact fully extended manifold: rotate the graft
    # freely and put its center on the opposite ray. This removes both the
    # link equality and the singular distance maximum from numerical search.
    if len(local) == 1 and not fixed_center and bundle_clearance is not None:
        radius = float(np.linalg.norm(local[0]))
        if radius > 1e-10:
            extended = []

            @lru_cache(maxsize=128)
            def extended_at(coordinates):
                rotvec = np.asarray(coordinates)
                rotated = Rotation.from_rotvec(rotvec).apply(local[0])
                center = roots[0] - (1 + lengths[0] / radius) * rotated
                return np.r_[center, rotvec, max_distance]

            def extended_x(rotvec):
                return extended_at(tuple(rotvec))

            for index, seed in enumerate(seeds):
                if _seed_indices is not None and index not in _seed_indices:
                    continue
                result = minimize(
                    lambda v: -bundle_clearance(pose(extended_x(v))),
                    seed[3:6],
                    method="SLSQP",
                    constraints=[
                        {"type": "ineq", "fun": lambda v: gaps(extended_x(v))[1:]}
                    ],
                    options={"maxiter": 100, "ftol": 1e-8},
                )
                x = extended_x(result.x)
                if (
                    np.isfinite(x).all()
                    and np.max(np.abs(links(x))) <= 1e-6
                    and np.min(gaps(x)) >= -1e-6
                ):
                    matrix = pose(x)
                    extended.append(
                        {
                            "pose": matrix,
                            "nearest_anchor_nm": float(
                                np.linalg.norm(matrix[:3, 3] - roots[0])
                            ),
                            "max_link_error_nm": float(np.max(np.abs(links(x)))),
                            "upper_bound_nm": max_distance,
                            "optimizer_success": bool(result.success),
                            "bundle_clearance_nm": float(bundle_clearance(matrix)),
                        }
                    )
            if extended:
                return sorted(
                    extended,
                    key=lambda item: (
                        -item["bundle_clearance_nm"],
                        np.linalg.norm(item["pose"] - initial),
                    ),
                )
            if _seed_indices is not None:
                return []
            # Obstacles can prohibit full extension. Retain the general solver
            # for those cases, including its original acceptance thresholds.
    if _seed_indices is not None:
        return []  # Chunk workers never substitute a partial general search.
    accepted = []
    bound_reached = False
    # Explore every start with a bounded first pass. A long recovery pass is
    # only useful when none of those searches yields an admissible placement.
    for index in range(2 * len(seeds)):
        if index == len(seeds) and accepted:
            break
        recovery = index >= len(seeds)
        seed = seeds[index % len(seeds)].copy()
        seed[6] = min(
            float(np.linalg.norm(seed[:3] - roots, axis=1).min()), max_distance
        )
        # Once a feasible pose attains the triangle-inequality upper bound,
        # no later start can improve distance. Keep all starts, but spend them
        # directly on clearance in that same distal band rather than solving
        # the already-proven first objective again (often hundreds of steps).
        clearance_only = bound_reached and bundle_clearance is not None
        result = minimize(
            (lambda x: -bundle_clearance(pose(x)))
            if clearance_only
            else (lambda x: -x[6]),
            seed,
            method="SLSQP",
            bounds=list(zip(lower, upper))
            + [(-2 * np.pi, 2 * np.pi)] * 3
            + [
                (max(0.0, max_distance - 1e-5) if clearance_only else 0.0, max_distance)
            ],
            constraints=[{"type": "eq", "fun": links}, {"type": "ineq", "fun": gaps}],
            # Convergence remains tighter than the 1e-6 nm closure checks and
            # 1e-5 nm distal refinement band. Chasing 1e-10 here stalls near
            # active contact/root constraints without improving accepted poses.
            options={
                "maxiter": (200 if clearance_only else 500) if recovery else 100,
                "ftol": 1e-8,
            },
        )
        if (
            not np.isfinite(result.x).all()
            or np.max(np.abs(links(result.x))) > 1e-6
            or np.min(gaps(result.x)) < -1e-6
        ):
            continue
        # Preserve the distal optimum within 1e-5 nm while improving clearance.
        if not clearance_only and result.x[6] >= max_distance - 1e-8:
            bound_reached = True
        if bundle_clearance is not None and not clearance_only:
            distal = result.x[6]
            refined = minimize(
                lambda x: -bundle_clearance(pose(x)),
                result.x,
                method="SLSQP",
                bounds=list(zip(lower, upper))
                + [(-2 * np.pi, 2 * np.pi)] * 3
                + [(max(0.0, distal - 1e-5), max_distance)],
                constraints=[
                    {"type": "eq", "fun": links},
                    {"type": "ineq", "fun": gaps},
                ],
                options={"maxiter": 200, "ftol": 1e-8},
            )
            if (
                np.isfinite(refined.x).all()
                and np.max(np.abs(links(refined.x))) <= 1e-6
                and np.min(gaps(refined.x)) >= -1e-6
                and refined.x[6] >= distal - 1.01e-5
                and bundle_clearance(pose(refined.x))
                >= bundle_clearance(pose(result.x))
            ):
                result = refined
        matrix = pose(result.x)
        distances = np.linalg.norm(matrix[:3, 3] - roots, axis=1)
        if any(np.linalg.norm(matrix - old["pose"]) < 1e-5 for old in accepted):
            continue
        accepted.append(
            {
                "pose": matrix,
                "nearest_anchor_nm": float(distances.min()),
                "max_link_error_nm": float(np.max(np.abs(links(result.x)))),
                "upper_bound_nm": max_distance,
                "optimizer_success": bool(result.success),
                "bundle_clearance_nm": float(bundle_clearance(matrix))
                if bundle_clearance
                else 0.0,
            }
        )
    # Compare clearance only within the best distal band across all starts.
    if not accepted:
        return []
    best = max(item["nearest_anchor_nm"] for item in accepted)
    return sorted(
        accepted,
        key=lambda item: (
            0 if item["nearest_anchor_nm"] >= best - 2e-5 else 1,
            -item["bundle_clearance_nm"]
            if item["nearest_anchor_nm"] >= best - 2e-5
            else -item["nearest_anchor_nm"],
            np.linalg.norm(item["pose"] - initial),
        ),
    )
