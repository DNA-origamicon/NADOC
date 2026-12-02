"""Isolated max-min placement search; no production placement imports this module.

The six rigid-body coordinates and a lower bound on every root distance are
optimized together. Link lengths and core exclusion are constraints, never soft
penalties traded against distance. Molecular root and duplex checks belong to
the native-operation replay and are mandatory before accepting a proposal.
"""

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
    max_distance = float(bounds_r.min())

    def pose(x):
        matrix = np.eye(4)
        matrix[:3, :3] = Rotation.from_rotvec(x[3:6]).as_matrix()
        matrix[:3, 3] = x[:3]
        return matrix

    def links(x):
        matrix = pose(x)
        return (
            np.linalg.norm(local @ matrix[:3, :3].T + x[:3] - roots, axis=1) - lengths
        )

    def gaps(x):
        extra = pose_constraints(pose(x)) if pose_constraints is not None else []
        return np.r_[
            np.linalg.norm(x[:3] - roots, axis=1) - x[6],
            np.linalg.norm(x[:3] - obstacles, axis=1) - exclusion,
            extra,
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
    accepted = []
    for seed in seeds:
        seed[6] = min(
            float(np.linalg.norm(seed[:3] - roots, axis=1).min()), max_distance
        )
        result = minimize(
            lambda x: -x[6],
            seed,
            method="SLSQP",
            bounds=list(zip(lower, upper))
            + [(-2 * np.pi, 2 * np.pi)] * 3
            + [(0.0, max_distance)],
            constraints=[{"type": "eq", "fun": links}, {"type": "ineq", "fun": gaps}],
            options={"maxiter": 500, "ftol": 1e-10},
        )
        if (
            not np.isfinite(result.x).all()
            or np.max(np.abs(links(result.x))) > 1e-6
            or np.min(gaps(result.x)) < -1e-6
        ):
            continue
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
            }
        )
    # Report a best sampled feasible solution, not an unsupported global proof.
    return sorted(
        accepted,
        key=lambda item: (
            -round(item["nearest_anchor_nm"], 8),
            np.linalg.norm(item["pose"] - initial),
        ),
    )
