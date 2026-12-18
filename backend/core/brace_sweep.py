"""Two fixed Join frames with a Sweep between their straight attachment regions."""

from dataclasses import replace
from math import ceil
from itertools import product

import numpy as np
from pydantic import BaseModel, ConfigDict, Field
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree

from backend.core.models import DeformationOp
from backend.core.phase_join import STEM_ALLOWANCE
from backend.core.phase_miter import PITCH, RISE
from backend.core.sweep_model import SweepParams
from backend.core.sweep_path import frame_key, path_table, rotation_between

Z = (0.0, 0.0, 1.0)
IDENTITY = np.eye(3).ravel().tolist()


class BracePoint(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    xyz: list[float] = Field(min_length=3, max_length=3)
    angles: list[float] | None = Field(default=None, min_length=3, max_length=3)


def margins(ends):
    # Reserve the oblique flank, Join allowance and two straight bp at each boundary.
    # finish() checks the actual fitted intervals, including asymmetric recuts.
    return [
        plan.pivot
        + ceil(plan.beam.inset / plan.beam.sine / RISE)
        + abs(plan.beam.flank(1).stem)
        + STEM_ALLOWANCE
        + 2
        for _, _, plan in ends
    ]


def fixed_stocks(design, body, seed, arms, stock, choices):
    """Join each face normally. Prefer the least twist after parallel transport."""

    def rank(pair):
        p, q = (end[2] for end in pair)
        a, b = arms[0].rot @ p.rotation, arms[1].rot @ q.rotation
        transport = rotation_between(a[:, 2], b[:, 2])
        return (-p.depth - q.depth, -float((transport @ a[:, 0]) @ b[:, 0]))

    found = False
    reason = "No compatible pair of phase-aware ports."
    for pair in sorted(product(*choices), key=rank):
        try:
            candidate = swept_stock(design, body, seed, arms, stock, list(pair))
        except ValueError as exc:
            reason = str(exc)
            continue
        found = True
        yield candidate
    if not found:
        raise ValueError(reason)


def fixed_endpoint(arms, ends, center):
    """Express the far protected section in the first section's rest frame.

    Join pivots are relative to the footprint bounding box. Sweep uses the
    occupied-site centroid, which can differ for a painted or staggered section.
    """
    origins, rotations = [], []
    for arm, (_, _, plan), margin in zip(arms, ends, margins(ends), strict=True):
        rotation = arm.rot @ plan.rotation
        offset = (
            center
            - plan.center
            + np.array(Z) * plan.stem_sign * (margin - plan.pivot) * RISE
        )
        origins.append(arm.world(plan.hinge) + rotation @ offset)
        rotations.append(rotation)
    delta = rotations[0].T @ (origins[1] - origins[0])
    relative = rotations[0].T @ rotations[1]
    if np.linalg.norm(delta) < RISE or min(delta[2], delta @ relative[:, 2]) < -1e-7:
        raise ValueError(
            "Choose inward-facing sites with room for both straight Join regions."
        )
    return tuple(delta), relative.ravel().tolist()


def swept_stock(design, body, seed, arms, stock, ends):
    """Resolve the chord first. Extra arc stations change the far-end lookup index,
    never the host pose. Re-register both ends on the actual, uncut stock."""
    from backend.core.brace import _stock, _end

    if not body.sweep_path and not body.keep_clusters_fixed:
        return stock, ends
    left, right = margins(ends)
    n = stock.helices[0].length_bp
    chord = (n - 1 - left - right) * RISE
    origin = np.mean([h.axis_start.to_array() for h in stock.helices], axis=0)
    if body.keep_clusters_fixed:
        endpoint, end_frame = fixed_endpoint(arms, ends, origin)
    else:
        if chord <= 0:
            raise ValueError(
                "Increase the span to leave room between the two Join regions."
            )
        endpoint, end_frame = (0.0, 0.0, chord), IDENTITY
    points = ((0.0, 0.0, 0.0), *(tuple(p.xyz) for p in body.sweep_path or []), endpoint)
    frames = [IDENTITY]
    for p in body.sweep_path or []:
        if not p.angles:
            frames.append(None)
            continue
        x, y, z = p.angles
        if max(map(abs, p.angles)) > 360:
            raise ValueError("Sweep angles must be within ±360°.")
        frames.append(
            Rotation.from_euler("YXZ", [y, x, z], degrees=True)
            .as_matrix()
            .ravel()
            .tolist()
        )
    frames.append(end_frame)
    length = float(path_table(points, Z, frame_key(frames))[2][-1])
    steps = round(length / RISE)
    total = steps + left + right + 1
    if total < 33:
        raise ValueError("Move the faces apart to leave at least 33 bp for both joins.")
    if total != n:
        stock, cluster = _stock(design, list(map(tuple, body.cells)), seed, total)
        resized = []
        for i, (_, req, old) in enumerate(ends):
            local, request, plan = _end(
                design,
                arms[i],
                stock,
                cluster,
                req.intersection_angle_deg,
                i,
                req.corner_depth,
                req.quarter_turns,
            )
            if plan.pivot != old.pivot or not np.allclose(plan.rotation, old.rotation):
                raise ValueError(
                    "Sweep length changes the end register. Adjust the path."
                )
            local = local.model_copy(
                update=dict(cluster_transforms=[old.host, cluster])
            )
            resized.append(
                (
                    local,
                    request,
                    replace(plan, host=old.host, hinge=old.hinge, beam=old.beam),
                )
            )
        ends = resized
    origin[2] += left * RISE
    params = SweepParams(
        fixed_join_ends=True,
        points_nm=points,
        initial_rotation=IDENTITY,
        initial_tangent=Z,
        origin_nm=origin.tolist(),
        point_frames=frames,
        steps=steps,
        path_length_nm=length,
    )
    op = DeformationOp(
        id="brace-sweep-" + seed,
        type="sweep",
        params=params,
        plane_a_bp=left,
        plane_b_bp=left + steps,
        affected_helix_ids=[h.id for h in stock.helices],
    )
    return stock.model_copy(update=dict(deformations=[op])), ends


class BraceOverlap(ValueError):
    """Keep the resolved handles editable while withholding the Apply token."""

    def __init__(self, nearest, frame):
        super().__init__(
            f"Brace overlap at sampled helix axes ({nearest:.2f} nm apart). "
            "Use Modify sweep path to move the span."
        )
        self.sweep_frame = frame


def finish(result, stock, ends):
    from backend.core.phase_miter_ports import port_intervals
    from backend.core.deformation import deformed_nucleotide_arrays

    cluster = result.cluster_transforms[-1]
    left, right = margins(ends)
    n = stock.helices[0].length_bp
    center = np.mean([h.axis_start.to_array() for h in stock.helices], axis=0)
    basis = Rotation.from_quat(cluster.rotation).as_matrix()
    origin = (
        basis @ (center + np.array(Z) * left * RISE - cluster.pivot)
        + cluster.pivot
        + cluster.translation
    )
    frame = dict(
        origin_nm=origin.tolist(),
        point_rotation=basis.tolist(),
        cross_section_nm=[
            (h.axis_start.to_array() - center)[:2].tolist() for h in stock.helices
        ],
        chord_nm=(n - 1 - left - right) * RISE,
    )
    if not stock.deformations:
        return result, frame
    (op,) = stock.deformations
    ids = set(cluster.helix_ids)
    for h in result.helices:
        if h.id in ids and any(
            a < op.plane_b_bp and b > left for a, b in port_intervals(h)
        ):
            raise ValueError(
                "A Join extends into the curve. Increase the straight attachment region."
            )
    result = result.model_copy(update=dict(deformations=[*result.deformations, op]))
    endpoint = op.params.points_nm[-1]
    frame.update(
        chord_nm=float(np.linalg.norm(endpoint)),
        arc_nm=op.params.path_length_nm,
        endpoint_nm=list(endpoint),
        end_rotation=np.asarray(op.params.point_frames[-1]).reshape(3, 3).tolist(),
    )
    other = {
        hid
        for c in result.cluster_transforms[:-1]
        if c.id.startswith("brace-")
        for hid in c.helix_ids
    }
    if other:

        def axes(members):
            return np.concatenate(
                [
                    deformed_nucleotide_arrays(h, result)["axis_points"]
                    for h in result.helices
                    if h.id in members
                ]
            )

        nearest = float(cKDTree(axes(other)).query(axes(ids))[0].min())
        frame["clearance_nm"] = nearest - PITCH
        if nearest < PITCH - 1e-6:
            raise BraceOverlap(nearest, frame)
    return result, frame
