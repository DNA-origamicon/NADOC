"""Transport an existing whole-bundle Bend/Twist through a phase-aware cut."""

import math

from scipy.spatial.transform import Rotation

from backend.core.models import Direction
from backend.core.phase_miter import RISE


def check_source(design):
    """The calibrated duplexes must share one cross-section frame at each station."""
    ids = {h.id for h in design.helices}
    for op in design.deformations:
        if op.type not in ("bend", "twist"):
            raise ValueError(
                "Phase-Aware Miter supports Bend and Twist. Use Routed Corner for sweeps."
            )
        if getattr(op.params, "endpoints", None) is not None:
            raise ValueError(
                "Release the fixed bend endpoints before adding a Phase-Aware Miter."
            )
        full = not op.affected_helix_ids or set(op.affected_helix_ids) == ids
        if full and op.target_ranges is not None:
            covered = {
                (r.helix_id, r.direction, r.start_bp, r.end_bp)
                for r in op.target_ranges
            }
            full = all(
                (h.id, direction, 0, h.length_bp - 1) in covered
                for h in design.helices
                for direction in Direction
            )
        if not full:
            raise ValueError(
                "Phase-Aware Miter needs Bend and Twist applied to the entire cluster."
            )


def windows(operations, lane):
    """Yield temporary integration windows, leaving authored planes and rates intact.

    The calibrated tails and both duplex anchors share one rigid pose. When
    the deformation crosses the cut, preserve its angle on each side of the
    plane. If only one side has duplex left, it carries the full angle.
    """
    from backend.core.deformation import _resolve_twist_rad

    lo, hi = lane.rigid_span
    pivot = lane.position_bp + (lane.grid_shift or (0, 0, 0))[2]
    for op in operations:
        a, b = op.plane_a_bp, op.plane_b_bp
        if b <= lo or a >= hi:
            yield op
            continue
        left, right = max(0, lo - a), max(0, b - hi)
        if not left and not right:
            raise ValueError(
                f"The corner occupies the entire {op.type} window. "
                "Move the corner plane or widen the deformation window."
            )
        split = pivot if left and right else b if left else a
        for start, end, steps in ((a, lo, split - a), (hi, b, b - split)):
            if end <= start:
                continue
            if op.type == "bend":
                values = {
                    "curvature_deg_per_bp": op.params.curvature_deg_per_bp
                    * steps
                    / (end - start)
                }
            else:
                total = math.degrees(_resolve_twist_rad(op.params, a, b))
                values = {
                    "total_degrees": total * steps / (b - a),
                    "degrees_per_nm": None,
                }
            yield op.model_copy(
                update={
                    "plane_a_bp": start,
                    "plane_b_bp": end,
                    "params": op.params.model_copy(update=values),
                }
            )


def plane_pose(design, bp):
    """Rigid rest-to-world map shared by the plane guide and the fitted tails."""
    from backend.core.deformation import _bundle_centroid_and_tangent, _frame_at_bp

    fixed = [
        h
        for h in design.helices
        if h.phase_miter and h.phase_miter.rigid_span and not h.phase_miter.moving
    ]
    if not fixed:
        raise ValueError("The fixed arm of the deformed corner is no longer present.")
    center, tangent = _bundle_centroid_and_tangent(fixed)
    point, frame, _ = _frame_at_bp(design, bp, fixed)
    return (
        frame,
        point - frame @ (center + bp * RISE * tangent),
        fixed[0].phase_miter.rigid_span,
    )


def transport(source, halves, arm, bp, span):
    """Extend the original bundle scope and conjugate the turn into its material frame."""
    from backend.core.deformation_scope import resolve_deformation_targets

    for h in halves:
        h.phase_miter.rigid_span = span
    clusters = [*source.cluster_transforms, arm]
    split = source.model_copy(
        update={"helices": halves, "cluster_transforms": clusters}
    )
    targets = [{"kind": "cluster", "id": c.id} for c in clusters]
    ranges = resolve_deformation_targets(split, targets)
    operations = [
        op.model_copy(
            update={
                "affected_helix_ids": [h.id for h in halves],
                "cluster_ids": [c.id for c in clusters],
                "targets": targets if op.targets is not None else None,
                "target_ranges": ranges if op.target_ranges is not None else None,
            }
        )
        for op in source.deformations
    ]
    frame, offset, _ = plane_pose(
        split.model_copy(update={"deformations": operations}), bp
    )
    arm.pivot = (frame @ arm.pivot + offset).tolist()
    turn = Rotation.from_quat(arm.rotation).as_matrix()
    arm.rotation = Rotation.from_matrix(frame @ turn @ frame.T).as_quat().tolist()
    return operations
