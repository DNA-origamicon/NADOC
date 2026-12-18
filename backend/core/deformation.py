"""
Geometric deformation layer — bend and twist transforms.

Applies the ordered list of DeformationOps stored in Design.deformations to
nucleotide positions, producing curved / twisted geometry without touching the
topological layer (strands, domains, crossovers).

Math overview
─────────────
An "accumulated world frame" (spine position + 3×3 rotation R) is propagated
forward from bp=0 to any target bp, processing each DeformationOp in plane_a_bp
order.  Between ops, the spine advances straight along the current tangent.

For each nucleotide at helix h, bp index p, direction d:
  1. (spine_p, R_p, _) = _frame_at_bp(design, p, arm_helices)
  2. axis_p = spine_p + R_p @ cross_section_offset(h)
  3. pos_d  = axis_p  + R_p @ (original_pos − original_axis_at_p)
  4. base_normal and axis_tangent are also rotated by R_p

Twist segment [p1, p2], total angle α_total (radians):
  Spine advances straight; R rotates around current tangent by α_total*(p−p1)/(p2−p1).

Bend segment [p1, p2], radius R_b (nm), direction φ (degrees, 0=+X in cross-section):
  world_dir = R_p1 @ (cos φ, sin φ, 0)   (unit vector perpendicular to tangent)
  Arc angle at bp p: θ(p) = (p−p1)*RISE / R_b
  spine(p) = spine_p1 + R_b*(1−cos θ)*world_dir + R_b*sin(θ)*tangent_p1
  Rotation: _rot_around_axis(cross(tangent, world_dir), θ)

Multi-arm designs (W-shape etc.)
─────────────────────────────────
Each arm is a group of helices whose axis directions are within ~20° of each
other.  _arm_helices_for(design, ref_helix_id) returns the arm containing the
reference helix.  Deformation ops are filtered to those that affect at least
one helix in the arm before propagation.
"""

from __future__ import annotations

import math
from typing import Optional, TYPE_CHECKING

import numpy as np

from backend.core.constants import BDNA_RISE_PER_BP
from backend.core.geometry import (
    NucleotidePosition,
    nucleotide_positions,
    nucleotide_positions_arrays,
)
from backend.core.models import (
    BendParams,
    ClusterRigidTransform,
    Direction,
    TwistParams,
    SweepParams,
)

if TYPE_CHECKING:
    from backend.core.models import Design, Domain, Helix, LatticeType

from backend.core import deformation_scope as _scope


# ── Grid normalisation ────────────────────────────────────────────────────────


# These annotations designate stretches of an existing lattice helix.
# Only separately extruded overhangs have their own axis and deformation frame.
_ON_HELIX_OVERHANG_PREFIXES = ("ovhg_inline_", "ovhg_gap_")


def _normalize_helix_for_grid(
    helix: "Helix",
    lattice_type: "LatticeType",
) -> "Helix":
    """Return a copy of *helix* with phase/direction derived from grid_pos.

    If helix.grid_pos is None, returns the original helix unchanged.

    The returned copy has:
      axis_start       = (helix.axis_start.x, helix.axis_start.y, bp_start * RISE)
      axis_end         = (helix.axis_end.x,   helix.axis_end.y,   (bp_start + length_bp) * RISE)
      phase_offset     = base_phase + bp_start * twist  (local-bp=0 convention)
      twist_per_bp_rad = lattice twist
      direction        = FORWARD/REVERSE from lattice parity rule

    XY is taken from the stored axis_start/axis_end so that re-centering applied at
    import time (e.g. _recenter_design for scadnano/cadnano designs) is preserved.
    For NADOC-native helices, axis_start.x/y already equals _lattice_position(row, col),
    so there is no change in behaviour for those.
    """
    if helix.grid_pos is None:
        return helix
    from backend.core.lattice import helix_canonical_axis
    from backend.core.models import Vec3

    _, _, base_phase, twist = helix_canonical_axis(helix, lattice_type)
    # Bake bp_start into the phase so geometry.py's local_bp=0 corresponds
    # to the correct angle at global bp index bp_start.
    phase = base_phase + helix.bp_start * twist
    z_start = helix.bp_start * BDNA_RISE_PER_BP
    z_end = (helix.bp_start + helix.length_bp) * BDNA_RISE_PER_BP
    row, col = helix.grid_pos
    direction = Direction.FORWARD if (row + col) % 2 == 0 else Direction.REVERSE
    # Guard against canonicalising a DELIBERATELY-POSED helix. Normalising assumes the
    # stored axis is the straight, axis-along-+normal lattice pose and only rewrites Z to
    # the bp-derived value. A free-posed helix — e.g. a deformed-continuation segment placed
    # at a bent end (its axis runs along the bent direction; grid_pos got back-filled from
    # its h_XY_{r}_{c} id) — stores a NON-canonical axis. Rewriting it to straight-+Z would
    # discard that pose, and any active bend then re-applies on top, collapsing the whole
    # segment onto a single 45° sheet. Canonical lattice helices store exactly this Z, so the
    # deviation is ~0 and they normalise as before; only genuinely posed helices are preserved.
    _POSE_TOL_NM = 1.0
    if (
        abs(helix.axis_start.z - z_start) > _POSE_TOL_NM
        or abs(helix.axis_end.z - z_end) > _POSE_TOL_NM
    ):
        return helix
    return helix.model_copy(
        update={
            "axis_start": Vec3(x=helix.axis_start.x, y=helix.axis_start.y, z=z_start),
            "axis_end": Vec3(x=helix.axis_end.x, y=helix.axis_end.y, z=z_end),
            "phase_offset": phase,
            "twist_per_bp_rad": twist,
            "direction": direction,
        }
    )


def _helix_preserves_stored_pose(helix: "Helix", design: "Design") -> bool:
    """Whether rendering should trust the helix's stored 3D pose as-is.

    Normal lattice-bound origami helices use grid-derived phase/direction so
    imports and generated bundles stay canonical. Dedicated overhang helices and
    posed linker helices are different: their stored phase/axis encodes the
    actual 3D attachment pose. Normalizing those from grid_pos makes CG and
    atomistic disagree, especially for extruded overhang phase.

    Consequence worth knowing (TD-29): a helix that keeps its stored pose also keeps its
    stored ``twist_per_bp_rad``, so it does NOT pick up the commensurate lattice twist
    (``HONEYCOMB_TWIST_PER_BP_RAD``, 720/21) that `_lattice_twist` hands to grid-derived
    helices — it stays on whatever was saved, which for every existing file is the
    physical 34.3. That is coherent rather than a bug: these are free duplexes hanging
    off the structure, not lattice helices, so there is no 21-bp crossover period for
    their twist to close over and the physical B-DNA value is the right one. It only
    becomes a problem if such a helix ever has to keep crossover register with the
    lattice, which today it does not.
    """
    if helix.id.startswith("__lnk__"):
        return True
    # Sweep attachment edits retain the previously evaluated local pose while
    # shifting topology indices. Re-normalizing phase from those new indices
    # would rotate an otherwise rigid downstream extrusion around its axis.
    if any(c.id.startswith("sweep-follow:") and helix.id in c.helix_ids
           for c in design.cluster_transforms):
        return True

    # Inline overhangs are unpaired tails of otherwise ordinary lattice strands.
    # Tagging one must never change the phase policy of its backing helix: doing so
    # made the result depend on whether scaffold happened to occupy that helix and
    # preserved stale imported phases (often one nucleotide out of register).
    # Only separately extruded/free-standing overhang helices own a stored pose.
    overhang_helix_ids = {
        o.helix_id
        for o in getattr(design, "overhangs", [])
        if not o.id.startswith(_ON_HELIX_OVERHANG_PREFIXES)
    }
    if helix.id not in overhang_helix_ids:
        return False

    scaffold_helix_ids = {
        dom.helix_id
        for strand in getattr(design, "strands", [])
        if str(getattr(strand, "strand_type", ""))
        in ("StrandType.SCAFFOLD", "scaffold")
        for dom in strand.domains
    }
    return helix.id not in scaffold_helix_ids


def effective_helix_for_geometry(helix: "Helix", design: "Design") -> "Helix":
    """Return the canonical helix object used by every geometry representation.

    This is the single phase/axis decision point shared by CG geometry,
    atomistic placement, and deformation frames.
    """
    if helix.native_residues:
        from backend.core.aptamer import native_core_paired
        if native_core_paired(helix, design):
            return helix.model_copy(update={"native_residues": []})
    # Both branches below return the original object for a non-grid helix.
    # Corona carriers are all non-grid: avoid rescanning every overhang and
    # strand for every carrier when constructing a large corona's geometry.
    if helix.grid_pos is None:
        return helix
    if _helix_preserves_stored_pose(helix, design):
        return helix
    return _normalize_helix_for_grid(helix, design.lattice_type)


# ── Rodrigues rotation ─────────────────────────────────────────────────────────


def _rot_around_axis(axis: np.ndarray, angle: float) -> np.ndarray:
    """Return 3×3 rotation matrix for *angle* radians around unit vector *axis*."""
    c, s = math.cos(angle), math.sin(angle)
    t = 1.0 - c
    x, y, z = axis
    return np.array(
        [
            [c + x * x * t, x * y * t - z * s, x * z * t + y * s],
            [y * x * t + z * s, c + y * y * t, y * z * t - x * s],
            [z * x * t - y * s, z * y * t + x * s, c + z * z * t],
        ],
        dtype=float,
    )


def _rot_around_axis_batched(axis: np.ndarray, angles: np.ndarray) -> np.ndarray:
    """
    Vectorised Rodrigues rotation for a fixed *axis* and multiple *angles*.

    axis   : (3,) unit vector
    angles : (K,) float array of angles in radians
    Returns: (K, 3, 3) rotation matrices
    """
    cos_a = np.cos(angles)  # (K,)
    sin_a = np.sin(angles)  # (K,)
    x, y, z = axis
    # Skew-symmetric cross-product matrix of axis
    K_mat = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]], dtype=float)
    outer = np.outer(axis, axis)  # (3, 3)
    I3 = np.eye(3)
    # Rodrigues: R[k] = cos[k]*I + sin[k]*K + (1−cos[k])*outer(axis,axis)
    return (
        cos_a[:, None, None] * I3
        + sin_a[:, None, None] * K_mat
        + (1.0 - cos_a)[:, None, None] * outer
    )  # (K, 3, 3)


# ── Bundle centroid and initial tangent ────────────────────────────────────────


def _bundle_centroid_and_tangent(
    helices: list["Helix"],
) -> tuple[np.ndarray, np.ndarray]:
    """Return (centroid_at_arm_min_bp, unit_tangent) for the given helix list.

    The centroid is the average of each helix's axis_start projected back along
    its tangent to the arm's smallest ``bp_start``. The naive ``starts.mean()``
    silently assumes every helix in the arm starts at the same bp_start, but
    sub-clusters (e.g. routing-adjusted short helices that begin mid-bundle)
    routinely violate that. With mixed bp_starts, naive averaging puts the
    centroid at avg(bp_start) while the spine propagation references it at
    arm_min_bp_start — producing a uniform per-arm translation along the
    tangent of (avg(bp_start) − arm_min_bp_start) × BDNA_RISE_PER_BP, even when
    no bend is actually applied. Projecting first removes that offset and
    restores the identity ``axis_deformed == axis_orig`` for the no-op case.
    """
    if not helices:
        return np.zeros(3), np.array([0.0, 0.0, 1.0])
    h0 = helices[0]
    axis = h0.axis_end.to_array() - h0.axis_start.to_array()
    norm = np.linalg.norm(axis)
    tangent = axis / norm if norm > 1e-12 else np.array([0.0, 0.0, 1.0])

    arm_min_bp = min(h.bp_start for h in helices)
    projected = np.array(
        [
            h.axis_start.to_array()
            - tangent * (h.bp_start - arm_min_bp) * BDNA_RISE_PER_BP
            for h in helices
        ]
    )
    centroid = projected.mean(axis=0)
    return centroid, tangent


def _arm_helices_for(design: "Design", ref_helix_id: str) -> list["Helix"]:
    """
    Return helices whose axis direction is within ~20° of the reference helix.

    Uses dot-product threshold 0.94 (≈ cos 20°).  Falls back to all helices
    when the reference helix is not found.

    Overhang helices are excluded: their axis_start.z is non-zero (positioned at
    the nick Z) which shifts the bundle centroid and displaces overhang nucleotide
    positions when deformations are applied.
    """
    # Exclude overhang helices (centroid skew). Reference status is deliberately
    # absent here: changing an activity flag must never change geometry or the
    # deformation frame used by neighbouring helices.
    candidates = list(design.helices)
    constrained = next((op for op in reversed(design.deformations)
                        if isinstance(op.params, BendParams) and op.params.endpoints is not None
                        and ref_helix_id in op.affected_helix_ids), None)
    if constrained is not None:
        affected = set(constrained.affected_helix_ids)
        candidates = [h for h in candidates if h.id in affected]
    sweep = next((op for op in reversed(design.deformations)
                  if isinstance(op.params, SweepParams) and ref_helix_id in op.affected_helix_ids), None)
    if sweep is not None:
        candidates = [h for h in candidates if h.id in sweep.affected_helix_ids]
    else:
        swept = {hid for op in design.deformations if isinstance(op.params, SweepParams)
                 for hid in op.affected_helix_ids}
        candidates = [h for h in candidates if h.id not in swept]
    # Both terminal tails and internal scaffold gaps share a lattice helix.
    # Excluding even one can shift the frame or drop its bend entirely.
    # It can also leave extended bps below arm_min_bp,
    # where NumPy's negative indexing wraps them to the far end of the arm.
    overhang_helix_ids = {
        o.helix_id for o in design.overhangs
        if not o.id.startswith(_ON_HELIX_OVERHANG_PREFIXES)
    }
    ref = design.find_helix(ref_helix_id)
    if ref is None:
        return [h for h in candidates if h.id not in overhang_helix_ids]
    ref_axis = ref.axis_end.to_array() - ref.axis_start.to_array()
    ref_norm = np.linalg.norm(ref_axis)
    if ref_norm < 1e-12:
        return [h for h in candidates if h.id not in overhang_helix_ids]
    ref_dir = ref_axis / ref_norm
    result = []
    for h in candidates:
        if h.id in overhang_helix_ids:
            continue
        ax = h.axis_end.to_array() - h.axis_start.to_array()
        n = np.linalg.norm(ax)
        if n < 1e-12:
            continue
        d = abs(np.dot(ax / n, ref_dir))
        if d >= 0.94:
            result.append(h)
    return (
        result
        if result
        else [h for h in candidates if h.id not in overhang_helix_ids]
    )


# ── Initial cross-section frame ────────────────────────────────────────────────


def _initial_cross_section_frame(
    tangent_0: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Return (initial_right, initial_up) for the undeformed cross-section.

    Determined by the dominant axis of tangent_0:
      XY plane (tangent ≈ ±Z): lx → world X, ly → world Y
      XZ plane (tangent ≈ ±Y): lx → world X, ly → world Z
      YZ plane (tangent ≈ ±X): lx → world Y, ly → world Z
    """
    ax = int(np.argmax(np.abs(tangent_0)))
    if ax == 2:  # Z-dominant → XY plane bundle
        return np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])
    elif ax == 1:  # Y-dominant → XZ plane bundle
        return np.array([1.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0])
    else:  # X-dominant → YZ plane bundle
        return np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0])


# ── Resolve TwistParams to radians ────────────────────────────────────────────


def _resolve_twist_rad(params: TwistParams, p1: int, p2: int) -> float:
    if params.total_degrees is not None:
        return math.radians(params.total_degrees)
    if params.degrees_per_nm is not None:
        length_nm = (p2 - p1) * BDNA_RISE_PER_BP
        return math.radians(params.degrees_per_nm * length_nm)
    return 0.0


# ── Sub-interval screw integration (bend + twist composition) ───────────────────
#
# The frame (spine, R, tangent) is propagated over MAXIMAL sub-intervals of the bp
# axis on which the SET of active ops is constant. On each such sub-interval the
# combined angular velocity ω (world frame, rad/bp) is constant:
#
#     ω = Σ (twist rate)·tangent  +  Σ (bend rate)·binormal
#
# so the motion is a steady screw: R(s) = exp(skew(ω)·s)·R_start and the spine
# integrates the rotating tangent. This composes OVERLAPPING bend+twist ops into a
# superhelix (the bend direction precesses with the twist) instead of the old
# single-cursor walk, which silently dropped all but one op when ranges overlapped.
# For a sub-interval with a single op it reduces EXACTLY to the legacy constant-
# curvature arc (bend) or pure axial spin (twist), so single-op geometry is
# unchanged. The per-op axis derivation below mirrors the legacy code verbatim, so
# direction_deg / degenerate-direction handling is identical.


def _effective_bend_window(op, arm_helices: list["Helix"]) -> tuple[int, int]:
    """Return the bend's effective window.

    Honest semantics: the window IS the typed ``[plane_a_bp, plane_b_bp]`` —
    no auto-extension. The visual bend between plane A and plane B equals
    exactly the user's typed angle (κ × (plane_b − plane_a)). Helices whose
    bp range doesn't fully span the window accumulate proportionally less
    rotation; to spread the bend uniformly, the user moves the planes to
    bracket the bundle's bp extrema.

    ``arm_helices`` is accepted for symmetry with the previous signature but
    is no longer used to extend the window. The argument is kept so future
    helpers can introspect the per-helix stagger zones for UI hints.
    """
    del arm_helices  # intentionally unused — see docstring
    return op.plane_a_bp, op.plane_b_bp


def _subinterval_walk(
    relevant_ops,
    arm_bp_start: int,
    upper: int,
    arm_helices: list["Helix"] | None = None,
):
    """Yield (b0, b1, active) over maximal constant-active-set sub-intervals.

    Spans [start_bp, upper] where start_bp = min(0, smallest local plane_a), so an
    op whose window begins before the arm's first bp is still integrated from its
    true plane_a (matches the legacy precompute back-step semantics). Each ``active``
    entry is (op, seg_len_bp). An op is active on [b0, b1) iff its arm-local span
    [a, b] covers it (a ≤ b0 and b1 ≤ b).

    When ``arm_helices`` is supplied, each bend op's window is auto-extended via
    ``_effective_bend_window`` so that per-helix rotation is stagger-invariant.
    The op's own seg_len in ``active`` reflects the EXTENDED width — the bend's
    κ is multiplied by that seg_len during integration, but in the new κ-direct
    formulation ``_omega_world_for`` reads κ without dividing by seg_len, so the
    value passed here only matters for twist ops (whose total_degrees is
    distributed across their unmodified window). Twist seg_len stays at the
    op's stored span; bend seg_len reports the extended width for display.
    """
    if arm_helices:
        lane = arm_helices[0].phase_miter
        if lane and lane.rigid_span:
            from backend.core.phase_miter_transport import windows
            relevant_ops = windows(relevant_ops, lane)
    locals_ = []
    for op in relevant_ops:
        plane_a, plane_b = (
            _effective_bend_window(op, arm_helices)
            if arm_helices is not None
            else (op.plane_a_bp, op.plane_b_bp)
        )
        a = plane_a - arm_bp_start
        b = plane_b - arm_bp_start
        if b - a <= 0:
            continue
        locals_.append((op, a, b, b - a))
    if not locals_:
        yield 0, upper, []
        return
    start_bp = min(0, min(a for _, a, _, _ in locals_))
    edges = {start_bp, upper}
    for _, a, b, _ in locals_:
        if start_bp <= a <= upper:
            edges.add(a)
        if start_bp <= b <= upper:
            edges.add(b)
    pts = sorted(edges)
    for b0, b1 in zip(pts, pts[1:]):
        if b1 <= b0:
            continue
        active = [(op, seg) for (op, a, b, seg) in locals_ if a <= b0 and b1 <= b]
        yield b0, b1, active


def _omega_world_for(active, R: np.ndarray, tangent: np.ndarray) -> np.ndarray:
    """Combined world-frame angular velocity (rad/bp) of the active ops at frame
    (R, tangent). Twist rotates about the current tangent; bend about the binormal
    of its (R-rotated, ⊥tangent) world direction.

    Bend rate comes from ``BendParams.curvature_deg_per_bp`` directly (κ) — no
    division by seg_len. This is what makes per-helix rotation stagger-invariant
    once the bend's effective window covers each helix's near→far_next interval.
    """
    omega = np.zeros(3)
    for op, seg_len in active:
        if isinstance(op.params, TwistParams):
            total_rad = _resolve_twist_rad(op.params, op.plane_a_bp, op.plane_b_bp)
            omega = omega + (total_rad / seg_len) * tangent
        elif isinstance(op.params, BendParams):
            kappa_rad_per_bp = math.radians(op.params.curvature_deg_per_bp)
            if abs(kappa_rad_per_bp) < 1e-9:
                continue
            phi = math.radians(op.params.direction_deg)
            local_dir = np.array([math.cos(phi), math.sin(phi), 0.0])
            world_dir = R @ local_dir
            world_dir = world_dir - np.dot(world_dir, tangent) * tangent
            wd = np.linalg.norm(world_dir)
            if wd < 1e-9:
                continue
            world_dir /= wd
            binormal = np.cross(tangent, world_dir)
            bn = np.linalg.norm(binormal)
            if bn < 1e-9:
                continue
            binormal /= bn
            omega = omega + kappa_rad_per_bp * binormal
    return omega


def _advance_frame(spine, R, tangent, omega, s):
    """Advance (spine, R, tangent) by ``s`` bp under constant world angular
    velocity ``omega`` (rad/bp). Returns (spine_new, R_new, tangent_new)."""
    w = float(np.linalg.norm(omega))
    if w < 1e-12 or s == 0:
        return spine + tangent * (s * BDNA_RISE_PER_BP), R, tangent
    ang = w * s
    Rrot = _rot_around_axis(omega / w, ang)
    R_new = Rrot @ R
    tangent_new = Rrot @ tangent
    tn = np.linalg.norm(tangent_new)
    if tn > 1e-12:
        tangent_new = tangent_new / tn
    # Spine = spine + RISE · ∫₀ˢ exp(skew(ω)u)·tangent du  (closed form via Rodrigues).
    wxt = np.cross(omega, tangent)
    wxwxt = np.cross(omega, wxt)
    c1 = (1.0 - math.cos(ang)) / (w * w)
    c2 = (s - math.sin(ang) / w) / (w * w)
    dspine = s * tangent + c1 * wxt + c2 * wxwxt
    return spine + BDNA_RISE_PER_BP * dspine, R_new, tangent_new


def _fill_subinterval(
    spines_out, Rs_out, tans_out, idxs, steps, spine, R, tangent, omega
) -> None:
    """Vectorised fill of array indices ``idxs`` (each at distance ``steps`` bp from
    the sub-interval start frame) under constant world angular velocity ``omega``."""
    w = float(np.linalg.norm(omega))
    if w < 1e-12:
        spines_out[idxs] = spine + tangent * steps[:, None] * BDNA_RISE_PER_BP
        Rs_out[idxs] = R
        tans_out[idxs] = tangent
        return
    angs = w * steps
    Rrots = _rot_around_axis_batched(omega / w, angs)  # (K, 3, 3)
    Rs_out[idxs] = Rrots @ R
    t_rot = Rrots @ tangent  # (K, 3)
    norms = np.linalg.norm(t_rot, axis=1, keepdims=True)
    tans_out[idxs] = t_rot / np.where(norms > 1e-12, norms, 1.0)
    wxt = np.cross(omega, tangent)
    wxwxt = np.cross(omega, wxt)
    c1 = (1.0 - np.cos(angs)) / (w * w)
    c2 = (steps - np.sin(angs) / w) / (w * w)
    dspine = steps[:, None] * tangent + c1[:, None] * wxt + c2[:, None] * wxwxt
    spines_out[idxs] = spine + BDNA_RISE_PER_BP * dspine


# ── Core frame propagation ────────────────────────────────────────────────────


def _frame_at_bp(
    design: "Design",
    target_bp: int,
    arm_helices: list["Helix"] | None = None,
    *, apply_endpoint_pose: bool = True,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Return (spine_position, R_matrix, tangent) at *target_bp*.

    spine_position : world 3D position of the bundle centroid at this bp.
    R_matrix       : 3×3 rotation — original cross-section frame → world frame.
    tangent        : current spine tangent unit vector.

    target_bp      : arm-local bp index (0 = axis_start of the arm).
    arm_helices    : subset of helices to use for centroid/tangent and for
                     filtering ops.  Defaults to all design helices.

    DeformationOp.plane_a_bp / plane_b_bp store GLOBAL bp indices.
    This function converts them to arm-local by subtracting arm_bp_start so
    that the planes stay anchored to the correct physical position even when
    the helix is later extended backward (which shifts axis_start and therefore
    the arm-local coordinate origin).
    """
    helices = arm_helices if arm_helices is not None else list(design.helices)
    centroid_0, tangent_0 = _bundle_centroid_and_tangent(helices)

    # Global bp of this arm's axis_start.  Used to convert stored global op
    # planes → arm-local indices for propagation arithmetic.
    # MUST match the centroid's anchor (``arm_min_bp_start`` after the
    # projection fix in _bundle_centroid_and_tangent). Using helices[0].bp_start
    # silently broke when the arm had mixed bp_starts and the first helix wasn't
    # the smallest — visible as helix-axis lines drifted from nucleotides.
    arm_bp_start = min(h.bp_start for h in helices) if helices else 0

    # Only apply ops that affect at least one helix in this arm.
    arm_ids = {h.id for h in helices}
    relevant_ops = [
        op
        for op in design.deformations
        if not op.affected_helix_ids or bool(arm_ids & set(op.affected_helix_ids))
    ]
    sweep = next((op for op in relevant_ops if isinstance(op.params, SweepParams)), None)
    if sweep is not None:
        relevant_ops = [op for op in relevant_ops if op.id not in sweep.params.preceding_op_ids]

    tangent = tangent_0.copy()
    R = np.eye(3)

    # Walk maximal constant-active-set sub-intervals up to target_bp, integrating
    # the combined screw motion on each. Overlapping bend+twist compose into a
    # superhelix; single-op intervals reduce exactly to the legacy arc / axial spin.
    walk = list(_subinterval_walk(relevant_ops, arm_bp_start, target_bp, helices))
    start_bp = walk[0][0] if walk else 0
    # centroid_0 anchors the spine at arm-local 0; back-extrapolate (straight) when
    # an op begins before the arm's first bp (start_bp < 0).
    spine = centroid_0 + tangent * (start_bp * BDNA_RISE_PER_BP)

    for b0, b1, active in walk:
        omega = _omega_world_for(active, R, tangent)
        spine, R, tangent = _advance_frame(spine, R, tangent, omega, b1 - b0)

    if apply_endpoint_pose:
        pose = _bend_endpoint_pose(design, helices, relevant_ops)
        if pose is not None:
            rotation, translation = pose
            spine, R, tangent = rotation @ spine + translation, rotation @ R, rotation @ tangent
    from backend.core.sweep_path import sweep_frames
    sweep = next((op for op in relevant_ops if isinstance(op.params, SweepParams)), None)
    if sweep is not None:
        sp, sr, _ = sweep_frames(sweep, [target_bp], arm_bp_start, centroid_0, tangent_0)
        straight = centroid_0 + tangent_0 * target_bp * BDNA_RISE_PER_BP
        spine, R, tangent = sp[0] + sr[0] @ (spine - straight), sr[0] @ R, sr[0] @ tangent
    return spine, R, tangent


def _bend_endpoint_pose(design, helices, relevant_ops):
    """Rigidly orient a length-preserving arc between controller plane centers.

    Stored endpoints use design-world coordinates; frame propagation precedes
    cluster transforms, so undo those transforms before fitting. No scaling is
    introduced: the ordinary bend curvature remains the source of arc length.
    """
    op = next((op for op in reversed(relevant_ops)
               if isinstance(op.params, BendParams) and op.params.endpoints is not None), None)
    if op is None:
        return None
    targets = np.array([*op.params.endpoints, *([op.params.midpoint] if op.params.midpoint is not None else [])], dtype=float)
    clusters = [c for c in design.cluster_transforms
                if all(h.id in c.helix_ids for h in helices)
                and not c.base_ids and (not c.domain_ids or c.id in op.cluster_ids)]
    for cluster in reversed(sorted(clusters, key=lambda c: 0 if c.parent_cluster_id else 1)):
        rotation = _rot_from_quaternion(*cluster.rotation)
        pivot = np.array(cluster.pivot)
        targets = (targets - pivot - np.array(cluster.translation)) @ rotation + pivot
    start = min(h.bp_start for h in helices) if helices else 0
    a = _frame_at_bp(design, op.plane_a_bp - start, helices, apply_endpoint_pose=False)[0]
    b = _frame_at_bp(design, op.plane_b_bp - start, helices, apply_endpoint_pose=False)[0]
    before, after = b - a, targets[1] - targets[0]
    if np.linalg.norm(before) < 1e-9 or np.linalg.norm(after) < 1e-9:
        return np.eye(3), targets[0] - a
    u, v = before / np.linalg.norm(before), after / np.linalg.norm(after)
    axis = np.cross(u, v)
    sin_angle, cos_angle = np.linalg.norm(axis), float(np.clip(np.dot(u, v), -1, 1))
    if sin_angle > 1e-9:
        rotation = _rot_around_axis(axis / sin_angle, math.atan2(sin_angle, cos_angle))
    elif cos_angle < 0:
        axis = np.cross(u, np.eye(3)[np.argmin(np.abs(u))])
        rotation = _rot_around_axis(axis / np.linalg.norm(axis), math.pi)
    else:
        rotation = np.eye(3)
    if len(targets) == 3:
        mid = _frame_at_bp(design, (op.plane_a_bp + op.plane_b_bp) / 2 - start,
                           helices, apply_endpoint_pose=False)[0]
        raw_side = mid - (a + b) / 2
        target_side = targets[2] - (targets[0] + targets[1]) / 2
        raw_side -= u * np.dot(raw_side, u)
        target_side -= v * np.dot(target_side, v)
        if np.linalg.norm(raw_side) > 1e-8 and np.linalg.norm(target_side) > 1e-8:
            raw_side /= np.linalg.norm(raw_side)
            target_side /= np.linalg.norm(target_side)
            before_basis = np.column_stack((u, raw_side, np.cross(u, raw_side)))
            after_basis = np.column_stack((v, target_side, np.cross(v, target_side)))
            rotation = after_basis @ before_basis.T
    return rotation, targets[0] - rotation @ a


def validate_bend_endpoint_fit(design, op):
    """Reject a constrained arc that existing overlapping ops cannot reproduce.

    Do this before publishing a design: a preview must never silently turn into
    a different endpoint position because pre-existing twist/bend changed reach.
    """
    if not isinstance(op.params, BendParams) or op.params.endpoints is None:
        return
    ids = set(op.affected_helix_ids)
    helices = [effective_helix_for_geometry(h, design) for h in design.helices if h.id in ids]
    if not helices:
        raise ValueError("Bend planes do not intersect the selected element")
    start = min(h.bp_start for h in helices)
    points = [(op.plane_a_bp, op.params.endpoints[0]), (op.plane_b_bp, op.params.endpoints[1])]
    if op.params.midpoint is not None:
        points.append(((op.plane_a_bp + op.plane_b_bp) / 2, op.params.midpoint))
    clusters = [c for c in design.cluster_transforms
                if all(h.id in c.helix_ids for h in helices)
                and not c.base_ids and (not c.domain_ids or c.id in op.cluster_ids)]
    for bp, target in points:
        point = _frame_at_bp(design, bp - start, helices)[0]
        for cluster in sorted(clusters, key=lambda c: 0 if c.parent_cluster_id else 1):
            pivot = np.array(cluster.pivot)
            point = _rot_from_quaternion(*cluster.rotation) @ (point - pivot) + pivot + np.array(cluster.translation)
        if np.linalg.norm(point - np.array(target)) > max(.002, abs(op.plane_b_bp-op.plane_a_bp)*BDNA_RISE_PER_BP*1e-5):
            raise ValueError("Existing deformations conflict with this fixed-length bend; edit or remove the overlapping bend first")


# ── Public API ────────────────────────────────────────────────────────────────


def _rot_from_quaternion(qx: float, qy: float, qz: float, qw: float) -> np.ndarray:
    """Return a 3×3 rotation matrix from a unit quaternion [x, y, z, w]."""
    return np.array(
        [
            [
                1 - 2 * (qy * qy + qz * qz),
                2 * (qx * qy - qz * qw),
                2 * (qx * qz + qy * qw),
            ],
            [
                2 * (qx * qy + qz * qw),
                1 - 2 * (qx * qx + qz * qz),
                2 * (qy * qz - qx * qw),
            ],
            [
                2 * (qx * qz - qy * qw),
                2 * (qy * qz + qx * qw),
                1 - 2 * (qx * qx + qy * qy),
            ],
        ],
        dtype=float,
    )


def _apply_cluster_rigid_transform(
    positions: list[NucleotidePosition],
    cluster: ClusterRigidTransform,
) -> list[NucleotidePosition]:
    """
    Apply a rigid-body transform (rotate around pivot, then translate) to a
    list of NucleotidePosition objects.

    The transform matches the Three.js TransformControls convention:
      1. Subtract pivot (move pivot to origin).
      2. Rotate by quaternion.
      3. Add pivot back.
      4. Add translation.

    Direction-only vectors (base_normal, axis_tangent) are rotated but not
    shifted by pivot or translation.
    """
    R = _rot_from_quaternion(*cluster.rotation)
    pivot = np.array(cluster.pivot, dtype=float)
    trans = np.array(cluster.translation, dtype=float)

    out: list[NucleotidePosition] = []
    for nuc in positions:
        pos_d = R @ (nuc.position - pivot) + pivot + trans
        base_d = R @ (nuc.base_position - pivot) + pivot + trans
        normal_d = R @ nuc.base_normal
        tang_d = R @ nuc.axis_tangent
        out.append(
            NucleotidePosition(
                helix_id=nuc.helix_id,
                bp_index=nuc.bp_index,
                direction=nuc.direction,
                position=pos_d,
                base_position=base_d,
                base_normal=normal_d,
                axis_tangent=tang_d,
            )
        )
    return out


def _cluster_for_helix(design: "Design", helix_id: str) -> ClusterRigidTransform | None:
    """Return the first ClusterRigidTransform that contains *helix_id*, or None.
    Used by callers that only need one cluster (e.g. deformation arm scoping)."""
    for c in design.cluster_transforms:
        if helix_id in c.helix_ids:
            return c
    return None


def _clusters_for_helix(design: "Design", helix_id: str) -> list[ClusterRigidTransform]:
    """Return all ClusterRigidTransforms whose helix_ids include *helix_id*.
    A helix can belong to multiple domain-level clusters on shared helices."""
    return [c for c in design.cluster_transforms if helix_id in c.helix_ids]


def _ops_affecting_helix(design: "Design", helix_id: str) -> list:
    """Return deformation ops that should change this helix's geometry.

    An op affects a helix iff ``helix_id in op.affected_helix_ids`` (or the op
    is unscoped — empty ``affected_helix_ids`` — in which case it applies
    everywhere). Used to short-circuit the frame-propagation math for helices
    that no live op actually touches: that math is centroid- and arm-dependent
    and doesn't perfectly preserve identity positions when the arm has mixed
    bp_starts or axis offsets, so running it for an unaffected helix can shift
    that helix by a small per-cluster amount and look like an unrelated
    cluster has translated.
    """
    return [
        op
        for op in design.deformations
        if (not op.affected_helix_ids) or (helix_id in op.affected_helix_ids)
    ]


def _arm_filter_cluster(
    clusters: list[ClusterRigidTransform],
) -> Optional[ClusterRigidTransform]:
    """Choose which cluster to scope the deformation arm to.

    A design often has an auto-created umbrella cluster (``is_default=True``)
    that contains every helix. Using it for arm filtering is a no-op, which
    lets a bend op scoped to a *specific* sub-cluster leak across helices in
    other sub-clusters. Prefer the first non-default cluster; fall back to
    the first cluster only when no specific cluster exists.
    """
    clusters = [c for c in clusters if not c.base_ids]
    non_default = [c for c in clusters if not c.is_default]
    if non_default:
        return non_default[0]
    return clusters[0] if clusters else None


# Arrays that a rigid transform must move.  The last of each group is the HELICAL SITE
# (geometry.NucleotidePosition / project_helical_site.md): `axis_points` is a point,
# `radial_hats` a direction.  `azimuths` is deliberately absent — it is an angle in the
# helix's OWN frame, which rotates with the transform, so it is invariant.
#
# Keeping the site WITH the geometry is what lets a consumer of DEFORMED arrays read the
# phase instead of solving for it (periodic_polymer._section_frame_from_arrs inverts a 2x2
# to recover exactly this).  Carrying it untransformed would be worse than not carrying it:
# `positions` would have moved while `axis_points` still pointed at the straight lattice.
_XF_POINT_KEYS = ("positions", "base_positions", "axis_points")
_XF_DIR_KEYS = ("base_normals", "axis_tangents", "radial_hats")
_XF_ALL_KEYS = _XF_POINT_KEYS + _XF_DIR_KEYS


def _xf_keys_present(arrs: dict) -> tuple:
    """The transformable keys this dict actually has (a dict built before the site has none)."""
    return tuple(k for k in _XF_ALL_KEYS if k in arrs)


def _apply_cluster_transforms_domain_aware(
    arrs: dict,
    clusters: list[ClusterRigidTransform],
    helix: "Helix",
    design: "Design",
) -> dict:
    """Apply cluster rigid transforms to a nucleotide-positions array dict.

    Helix-level clusters (domain_ids empty): transform is applied to all nucleotides.
    Domain-level clusters (domain_ids non-empty): transform is applied only to
    nucleotides whose (bp_index, direction) falls within one of the cluster's
    domain refs on this helix.

    Multiple domain-level clusters may coexist on shared helices (e.g. two scaffold
    clusters that both traverse helices 44-49).  Each transforms its own disjoint
    subset of nucleotides, allowing independent movement after a committed drag.
    """
    if not clusters:
        return arrs

    # CHILD clusters (parent_cluster_id set) are applied FIRST, on the
    # un-transformed positions, masked to their own domains — so their local pose
    # composes INSIDE the parent: child domains end up at T_parent(T_child(p_rest)).
    # The child follows the parent rigidly yet its stored pose is drift-free. Normal
    # (parentless) clusters are unaffected, so designs without child clusters take
    # exactly the same path as before.
    child_clusters = [c for c in clusters if c.parent_cluster_id]
    helix_level_clusters = [
        c for c in clusters if not c.domain_ids and not c.base_ids and not c.parent_cluster_id
    ]
    domain_level_clusters = [
        c for c in clusters if (c.domain_ids or c.base_ids) and not c.parent_cluster_id
    ]

    has_base_clusters = any(c.base_ids for c in design.cluster_transforms)
    if not domain_level_clusters and not child_clusters and not has_base_clusters:
        # Fast path: all helix-level clusters apply to all nucleotides.  Imported
        # designs can have overlapping scaffold/geometry clusters; taking only
        # the first one lets an identity umbrella cluster mask the moved cluster.
        result = arrs
        for cluster in helix_level_clusters:
            result = _apply_cluster_rigid_transform_arrays(result, cluster)
        return result

    # Domain-level path: selectively overwrite per-cluster subsets.
    result = {
        k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in arrs.items()
    }

    strand_by_id = {s.id: s for s in design.strands}

    def _domain_mask(cluster) -> np.ndarray:
        if cluster.base_ids:
            from backend.core.cluster_bases import array_mask
            return array_mask(cluster, helix.id, arrs)
        M = len(arrs["bp_indices"])
        mask = np.zeros(M, dtype=bool)
        for dr in cluster.domain_ids:
            strand = strand_by_id.get(dr.strand_id)
            if strand is None or dr.domain_index >= len(strand.domains):
                continue
            dom = strand.domains[dr.domain_index]
            if dom.helix_id != helix.id:
                continue
            lo = min(dom.start_bp, dom.end_bp)
            hi = max(dom.start_bp, dom.end_bp)
            dir_int = 0 if dom.direction == Direction.FORWARD else 1
            mask |= (
                (arrs["bp_indices"] >= lo)
                & (arrs["bp_indices"] <= hi)
                & (arrs["directions"] == dir_int)
            )
        return mask

    def apply_selected(result, cluster, mask=None):
        from backend.core.cluster_bases import exclusion_mask
        if mask is None:
            mask = np.ones(len(arrs['bp_indices']), dtype=bool)
        if has_base_clusters:
            mask = mask & ~exclusion_mask(design, cluster, helix.id, arrs)
        transformed = _apply_cluster_rigid_transform_arrays(result, cluster)
        for key in _xf_keys_present(result):
            result[key][mask] = transformed[key][mask]
        return result

    # Step 1: CHILD clusters (inner, rest frame). Applied to their domain subset
    # before any parent transform; the parent below then poses everything on top.
    for cluster in child_clusters:
        mask = _domain_mask(cluster)
        if not mask.any():
            continue
        result = apply_selected(result, cluster, mask)

    # Step 2: helix-level (parent) transforms — applied to ALL nucleotides, so a
    # child's already-locally-posed domains ride along rigidly with the parent.
    for cluster in helix_level_clusters:
        result = apply_selected(result, cluster)

    for cluster in domain_level_clusters:
        if cluster.base_ids:
            mask = _domain_mask(cluster)
            result = apply_selected(result, cluster, mask)
            continue
        # Build boolean mask: True for nucleotides that belong to this cluster
        # on this specific helix.
        M = len(arrs["bp_indices"])
        mask = np.zeros(M, dtype=bool)

        for dr in cluster.domain_ids:
            strand = strand_by_id.get(dr.strand_id)
            if strand is None or dr.domain_index >= len(strand.domains):
                continue
            dom = strand.domains[dr.domain_index]
            if dom.helix_id != helix.id:
                continue  # domain is on a different helix
            lo = min(dom.start_bp, dom.end_bp)
            hi = max(dom.start_bp, dom.end_bp)
            dir_int = 0 if dom.direction == Direction.FORWARD else 1
            mask |= (
                (arrs["bp_indices"] >= lo)
                & (arrs["bp_indices"] <= hi)
                & (arrs["directions"] == dir_int)
            )

        if not mask.any():
            # This cluster has domain_ids, but none refer to this helix.
            # The helix is still in cluster.helix_ids (for pivot computation) as
            # an exclusive helix of a mixed helix-level+domain-level cluster.
            # Apply the full helix transform so it moves with its cluster.
            result = apply_selected(result, cluster)
            continue

        # Transform all positions then copy only the masked rows into result.
        result = apply_selected(result, cluster, mask)

    return result


def _apply_cluster_rigid_transform_arrays(
    arrs: dict,
    cluster: ClusterRigidTransform,
) -> dict:
    """
    Apply a rigid-body transform to a nucleotide_positions_arrays dict.

    The transform matches _apply_cluster_rigid_transform: rotate around pivot then
    translate.  Point arrays (positions, base_positions) are shifted; direction arrays
    (base_normals, axis_tangents) are only rotated.

    Uses vectorised (N, 3) @ R.T to apply the same rotation to all N nucleotides in
    one C-level call instead of N separate matrix–vector products.
    """
    R = _rot_from_quaternion(*cluster.rotation)  # (3, 3)
    pivot = np.array(cluster.pivot, dtype=float)
    trans = np.array(cluster.translation, dtype=float)

    def _xf_pos(pts: np.ndarray) -> np.ndarray:  # (N, 3)
        return (pts - pivot) @ R.T + pivot + trans

    def _xf_dir(vecs: np.ndarray) -> np.ndarray:  # (N, 3)
        return vecs @ R.T

    out = {
        **arrs,
        "positions": _xf_pos(arrs["positions"]),
        "base_positions": _xf_pos(arrs["base_positions"]),
        "base_normals": _xf_dir(arrs["base_normals"]),
        "axis_tangents": _xf_dir(arrs["axis_tangents"]),
    }
    if "axis_points" in arrs:
        out["axis_points"] = _xf_pos(arrs["axis_points"])
        out["radial_hats"] = _xf_dir(arrs["radial_hats"])
        out["azimuths"] = arrs["azimuths"]  # invariant — see _XF_ALL_KEYS
    return out


def _overhang_is_duplex_cluster_driver(design: "Design", ovhg_id: str) -> bool:
    """True if *ovhg_id* is the DRIVER of an auto-created overhang-DUPLEX cluster — i.e.
    its OverhangSpec pose was CLEARED and moved onto that child cluster. Only the driver's
    shaft needs re-sourcing; the driven/partner overhangs kept their (identity) overlay
    entry, matching the pre-cluster behavior. See [[overhang-duplex-cluster]]."""
    return any(
        c.overhang_duplex_driver_id == ovhg_id for c in design.cluster_transforms
    )


def _apply_cluster_transforms_to_point(
    point: list[float],
    clusters: list[ClusterRigidTransform],
    helix: "Helix | None" = None,
    design: "Design | None" = None,
) -> list[float]:
    # Apply cluster transforms to the whole-helix axis centre-line sample. Helix-level +
    # (legacy) domain-level clusters follow the bead transform as before.
    #
    # An overhang-DUPLEX child cluster moves the centre-line ONLY when it FULLY covers this
    # helix (a DEDICATED overhang helix whose whole span IS the duplex — else the stick
    # stays at the lattice position while the beads move). When it covers only a bp SUB-range
    # (the duplex sits inline on a longer bundle helix), it is skipped here and the moved
    # sub-range is drawn by the per-domain `segments` path instead. CHILD clusters
    # (parent_cluster_id) apply FIRST so their local pose composes inside the parent.
    # See [[overhang-duplex-cluster]].
    ordered = sorted(clusters, key=lambda c: 0 if c.parent_cluster_id else 1)
    p = np.array(point, dtype=float)
    for cluster in ordered:
        if cluster.base_ids:
            continue  # exact nucleotide clusters are projected through axis segments
        if (
            cluster.overhang_duplex_driver_id is not None
            and helix is not None
            and design is not None
        ):
            keys = _cluster_moving_segment_keys(cluster, design)
            helix_doms = [
                (s.id, di)
                for s in design.strands
                for di, dm in enumerate(s.domains)
                if dm.helix_id == helix.id
            ]
            if helix_doms and not all(k in keys for k in helix_doms):
                continue  # partial coverage — the segments path handles the moved sub-range
        R = _rot_from_quaternion(*cluster.rotation)
        pivot = np.array(cluster.pivot, dtype=float)
        trans = np.array(cluster.translation, dtype=float)
        p = R @ (p - pivot) + pivot + trans
    return p.tolist()


_IDENTITY_QUAT = [0.0, 0.0, 0.0, 1.0]


# ── Phase 4: sub-domain (theta, phi) → quaternion ─────────────────────────────
#
# Sub-domain rotations live on the TOPOLOGY layer as a parent-relative
# (theta_deg, phi_deg) pair. They are converted to world-space quaternions at
# render time. The math:
#   * ``parent_axis``  — unit world-space axis the sd rotates around when θ
#     changes. For sd_0 this is the helix tangent at the junction bp;
#     for sd_N (N>0) it is the previous sd's END tangent post upstream
#     rotations.
#   * ``phi_ref``      — unit world-space vector in the plane perpendicular
#     to ``parent_axis`` defining φ=0. Default: world-Y projected onto that
#     plane; falls back to world-Z when ``|parent_axis · Y| > 0.9`` so the
#     reference is always well-defined.
#   * Compose order is: θ spin around ``parent_axis`` first, then φ tilt
#     around ``parent_axis × phi_ref_after_theta`` so positive φ tilts the
#     parent axis toward the rotated reference.
#
# Stored ranges:
#   theta_deg ∈ [-180, 180]
#   phi_deg   ∈ [   0, 180]
#
# The helper is pure: it never touches design state. Unit-tested in
# tests/test_subdomain_chain_math.py BEFORE wiring into
# apply_overhang_rotation_if_needed.


_Y_HAT_ARR = np.array([0.0, 1.0, 0.0], dtype=float)
_Z_HAT_ARR = np.array([0.0, 0.0, 1.0], dtype=float)


def _default_phi_ref(parent_axis: np.ndarray) -> np.ndarray:
    """World-Y projected onto the plane ⊥ ``parent_axis``; Z fallback when
    the parent axis is nearly parallel to Y."""
    pa = parent_axis / max(float(np.linalg.norm(parent_axis)), 1e-12)
    base = _Y_HAT_ARR if abs(float(np.dot(pa, _Y_HAT_ARR))) <= 0.9 else _Z_HAT_ARR
    proj = base - pa * float(np.dot(pa, base))
    n = float(np.linalg.norm(proj))
    if n < 1e-9:
        # Should not happen with the 0.9 guard above, but degenerate-input
        # safety: fall back to an arbitrary perpendicular.
        # Build perpendicular from the smallest component of pa.
        other = _Z_HAT_ARR if abs(pa[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        proj = np.cross(pa, other)
        n = float(np.linalg.norm(proj))
    return proj / max(n, 1e-12)


def _quat_from_theta_phi(
    parent_axis: list[float] | np.ndarray,
    phi_ref: list[float] | np.ndarray | None,
    theta_deg: float,
    phi_deg: float,
) -> list[float]:
    """Build the world-space quaternion (xyzw) for a sub-domain's
    (theta_deg, phi_deg) parent-relative rotation.

    See module-level docstring for the convention. Returns ``[0,0,0,1]``
    when both angles are zero.

    Raises ``ValueError`` for out-of-range inputs.
    """
    if not (-180.0 <= float(theta_deg) <= 180.0):
        raise ValueError(f"theta_deg out of range [-180, 180]: {theta_deg}")
    if not (0.0 <= float(phi_deg) <= 180.0):
        raise ValueError(f"phi_deg out of range [0, 180]: {phi_deg}")

    if abs(float(theta_deg)) < 1e-12 and abs(float(phi_deg)) < 1e-12:
        return list(_IDENTITY_QUAT)

    pa = np.array(parent_axis, dtype=float)
    pa_norm = float(np.linalg.norm(pa))
    if pa_norm < 1e-9:
        return list(_IDENTITY_QUAT)
    pa = pa / pa_norm

    # Resolve phi_ref: caller's vector projected onto plane ⊥ pa, or default.
    if phi_ref is None:
        pr = _default_phi_ref(pa)
    else:
        pr_in = np.array(phi_ref, dtype=float)
        proj = pr_in - pa * float(np.dot(pa, pr_in))
        n = float(np.linalg.norm(proj))
        if n < 1e-6 or abs(float(np.dot(pa, _Y_HAT_ARR))) > 0.9:
            pr = _default_phi_ref(pa)
        else:
            pr = proj / n

    # q_theta: rotate around parent_axis by theta.
    theta = math.radians(float(theta_deg))
    s = math.sin(theta / 2.0)
    c = math.cos(theta / 2.0)
    q_theta = [pa[0] * s, pa[1] * s, pa[2] * s, c]

    if abs(float(phi_deg)) < 1e-12:
        return q_theta

    # Rotate phi_ref by q_theta to get the in-plane azimuth after the spin.
    # Standard active rotation: v' = q v q*. Implemented in scalar form.
    qx, qy, qz, qw = q_theta
    vx, vy, vz = float(pr[0]), float(pr[1]), float(pr[2])
    tx = 2.0 * (qy * vz - qz * vy)
    ty = 2.0 * (qz * vx - qx * vz)
    tz = 2.0 * (qx * vy - qy * vx)
    pr_rot = np.array(
        [
            vx + qw * tx + (qy * tz - qz * ty),
            vy + qw * ty + (qz * tx - qx * tz),
            vz + qw * tz + (qx * ty - qy * tx),
        ],
        dtype=float,
    )

    # phi axis = parent_axis × pr_rot — positive phi tilts parent_axis toward
    # pr_rot.
    phi_axis = np.cross(pa, pr_rot)
    n = float(np.linalg.norm(phi_axis))
    if n < 1e-12:
        # parent_axis and pr_rot collinear (shouldn't happen if we projected
        # correctly); skip phi.
        return q_theta
    phi_axis = phi_axis / n

    phi = math.radians(float(phi_deg))
    s = math.sin(phi / 2.0)
    c = math.cos(phi / 2.0)
    q_phi = [phi_axis[0] * s, phi_axis[1] * s, phi_axis[2] * s, c]

    # Hamilton product: q_phi ∘ q_theta (apply theta first, then phi).
    ax, ay, az, aw = q_phi
    bx, by, bz, bw = q_theta
    return [
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    ]


def _bound_driver_driven_pairs(design: "Design") -> dict:
    """``driven_oh_id -> driver_oh_id`` for every APPLIED direct connection — from BOTH
    records that can carry one.

    An EQUAL-length pair materializes a bound ``OverhangBinding``
    (``crud._cv_create_bound_binding``). A DIFFERENT-length pair takes the other fork:
    that function returns early on the length check, and the pair is carried by a bound
    ``Duplex`` whose relocation binding is TRANSIENT and never persisted
    (``core.duplex.relocate_duplex``). Reading only ``design.overhang_bindings`` therefore
    left every different-length driven overhang out of co-motion — it stayed behind when
    the driver rotated, and was omitted from the duplex cluster's ``domain_ids``.

    Bindings win where a pair has both (they agree — ``_propagate_driver_to_binding``
    syncs duplex -> binding on every driver change).
    """
    out = {
        b.driven_oh_id: b.driver_oh_id
        for b in design.overhang_bindings
        if b.bound and b.driver_oh_id and b.driven_oh_id
    }
    for dx in getattr(design, "duplexes", None) or []:
        if not getattr(dx, "bound", False):
            continue
        driver_end = dx.left if dx.driver == "left" else dx.right
        driven_end = dx.right if dx.driver == "left" else dx.left
        if driver_end.overhang_id and driven_end.overhang_id:
            out.setdefault(driven_end.overhang_id, driver_end.overhang_id)
    return out


def _overhang_binding_partner_refs(
    design: "Design",
    helix_id: str,
    oh_domain: "Domain",
) -> list:
    """Domains that pair Watson-Crick with *oh_domain* on *helix_id* and must
    follow the overhang frame when the overhang rotates.

    Same helix, opposite direction, overlapping bp range, AND bound to this
    overhang. Three binder kinds qualify (all carry ``binds_overhang_id``):

    * LINKER complement domains (``generate_linker_topology``) — otherwise the
      linker bridge anchors render at the OH's pre-rotation position
      (Bug 06 / LESSONS E4).
    * standalone OH_BINDER strand domains (``make_binder_for_overhang``).
    * end-to-root binder domains spliced into a STAPLE strand
      (``apply_end_to_root_binder``) — these are STAPLE-typed, so a strand-type
      filter would miss them; the ``binds_overhang_id`` link is the only marker.

    A binder may extend BEYOND the overhang's bp range on the same helix (a
    toehold from dragging the binder's free end). The whole domain still rides
    along because ``_apply_cluster_transforms_domain_aware`` masks by the
    binder domain's OWN full bp range, not the overhang's.

    The legacy ``StrandType.LINKER`` fallback keeps old linker complements that
    predate ``binds_overhang_id`` tagging working.

    Returns an empty list when nothing binds this OH (the common case).
    """
    from backend.core.models import DomainRef, StrandType

    oh_lo = min(oh_domain.start_bp, oh_domain.end_bp)
    oh_hi = max(oh_domain.start_bp, oh_domain.end_bp)
    # Unified direct-connection co-rotation: a bound OverhangBinding relocates the
    # DRIVEN overhang's own tip domain onto the DRIVER's helix (antiparallel, same
    # bp range). That relocated domain carries `overhang_id` (NOT `binds_overhang_id`),
    # so it would be invisible to the binder check below — the cause of "the other
    # overhang doesn't track." Map driven_oh_id → driver_oh_id for every bound
    # binding so the relocated driven domain co-rotates when the DRIVER swings.
    # ...and the same for a DIFFERENT-length pair, which has no binding at all and is
    # carried by a bound Duplex instead. See _bound_driver_driven_pairs.
    driven_to_driver = _bound_driver_driven_pairs(design)
    out: list = []
    for s in design.strands:
        for di, d in enumerate(s.domains):
            if d.helix_id != helix_id:
                continue
            if d.direction == oh_domain.direction:
                continue  # not antiparallel — skip
            # A partner is any domain bound to THIS overhang (OH_BINDER, LINKER
            # complement), the relocated DRIVEN overhang of a bound direct binding
            # whose driver is THIS overhang, plus a legacy fallback for old LINKER
            # complements that predate the binds_overhang_id tag.
            is_partner = (
                d.binds_overhang_id == oh_domain.overhang_id
                or s.strand_type == StrandType.LINKER
                or (
                    d.overhang_id is not None
                    and driven_to_driver.get(d.overhang_id) == oh_domain.overhang_id
                )
            )
            if not is_partner:
                continue
            d_lo = min(d.start_bp, d.end_bp)
            d_hi = max(d.start_bp, d.end_bp)
            if d_hi < oh_lo or d_lo > oh_hi:
                continue
            out.append(DomainRef(strand_id=s.id, domain_index=di))
    return out


def _sub_domain_bp_range(
    domain: "Domain",
    sd_start_offset: int,
    sd_length: int,
) -> tuple[int, int]:
    """Return ``(bp_lo, bp_hi)`` (inclusive, ascending) on ``domain``'s helix
    for the sub-domain that starts at ``sd_start_offset`` (measured 5'→3'
    along the overhang strand from the overhang's 5' end) and runs for
    ``sd_length`` bp.

    Handles both FORWARD and REVERSE direction by using ``domain.start_bp``
    as the 5'-most bp on the strand traversal.
    """
    from backend.core.models import Direction

    sign = 1 if domain.direction == Direction.FORWARD else -1
    bp_a = domain.start_bp + sd_start_offset * sign
    bp_b = bp_a + (sd_length - 1) * sign
    if bp_a <= bp_b:
        return bp_a, bp_b
    return bp_b, bp_a


def _linker_complement_for_bp_range(
    design: "Design",
    helix_id: str,
    oh_domain: "Domain",
    bp_lo: int,
    bp_hi: int,
) -> list:
    """LINKER strand domains pairing Watson-Crick with *oh_domain* that
    overlap the bp interval ``[bp_lo, bp_hi]`` (inclusive).

    NOTE: deliberately LINKER-only — this feeds Layer-2 sub-domain (theta/phi)
    chain rotation, which truncates partners to the affected slice. OH_BINDER /
    end-to-root binders are co-rotated only by Layer 1 (whole-overhang
    ``_overhang_binding_partner_refs``); extending them here would shear a
    binder that runs past the overhang's free tip."""
    from backend.core.models import DomainRef, StrandType

    out: list = []
    for s in design.strands:
        if s.strand_type != StrandType.LINKER:
            continue
        for di, d in enumerate(s.domains):
            if d.helix_id != helix_id:
                continue
            if d.direction == oh_domain.direction:
                continue
            d_lo = min(d.start_bp, d.end_bp)
            d_hi = max(d.start_bp, d.end_bp)
            if d_hi < bp_lo or d_lo > bp_hi:
                continue
            out.append(DomainRef(strand_id=s.id, domain_index=di))
    return out


def apply_overhang_rotation_if_needed(
    arrs: dict,
    helix: "Helix",
    design: "Design",
    *,
    pivot_by_overhang_id: dict[str, list[float]] | None = None,
) -> dict:
    """Apply ball-joint rotation for overhangs on this helix.

    Two layers stack here:

    1. **Whole-overhang rotation** (legacy) — ``ovhg.rotation`` quaternion
       rotates the entire overhang domain around the junction pivot.

    2. **Sub-domain chain rotation** (Phase 4) — each sub-domain carries
       parent-relative ``(theta_deg, phi_deg)`` angles. We walk sub-domains
       from the junction outward; each non-identity sub-domain rotates the
       slice of bp from its junction-side end through the free tip of the
       overhang around the running parent-axis frame. Linker complement
       domains whose bp range overlaps the affected slice ride along.

    The pivot is derived from the junction bead position in the current
    geometry arrays rather than ``ovhg.pivot``, which is ``[0,0,0]`` for
    inline overhangs.
    """
    from backend.core.models import DomainRef  # local to avoid circular import
    from backend.core.models import Direction

    strand_by_id = {s.id: s for s in design.strands}

    # Driven overhangs of a bound direct binding move ONLY as the driver's
    # co-rotation partner (the relax swing is written onto the DRIVER's rotation);
    # they must never self-rotate about their own pivot, or the swing double-applies.
    # Includes duplex-only (different-length) pairs — see _bound_driver_driven_pairs.
    driven_bound_oh_ids = set(_bound_driver_driven_pairs(design))

    for ovhg in design.overhangs:
        if ovhg.helix_id != helix.id:
            continue
        if ovhg.id in driven_bound_oh_ids:
            continue

        # Sub-domain chain may be the only source of rotation, so check both
        # signals before skipping.
        sub_doms = list(getattr(ovhg, "sub_domains", []) or [])
        any_sd_rotation = any(
            (
                abs(float(getattr(sd, "rotation_theta_deg", 0.0))) > 1e-12
                or abs(float(getattr(sd, "rotation_phi_deg", 0.0))) > 1e-12
            )
            for sd in sub_doms
        )
        ovhg_trans = list(getattr(ovhg, "translation", None) or [0.0, 0.0, 0.0])
        has_ovhg_trans = any(abs(float(t)) > 1e-12 for t in ovhg_trans)
        if (
            ovhg.rotation == _IDENTITY_QUAT
            and not has_ovhg_trans
            and not any_sd_rotation
        ):
            continue

        strand = strand_by_id.get(ovhg.strand_id)
        if strand is None:
            continue
        dom_idx = next(
            (i for i, d in enumerate(strand.domains) if d.overhang_id == ovhg.id),
            None,
        )
        if dom_idx is None:
            continue
        domain = strand.domains[dom_idx]

        # junction bp is direction-independent: start_bp is always 5' in NADOC.
        is_first = dom_idx == 0
        junction_bp = domain.end_bp if is_first else domain.start_bp
        dir_int = 0 if domain.direction == Direction.FORWARD else 1

        nuc_mask = (arrs["bp_indices"] == junction_bp) & (arrs["directions"] == dir_int)
        pivot: list[float] = (
            pivot_by_overhang_id[ovhg.id]
            if pivot_by_overhang_id and ovhg.id in pivot_by_overhang_id
            else (
                arrs["positions"][nuc_mask][0].tolist()
                if nuc_mask.any()
                else ovhg.pivot
            )
        )

        # ── Layer 1: whole-overhang rotation (legacy) + rigid translation ──
        # A non-identity rotation OR a non-zero translation drives the same
        # domain-aware synthetic transform (p' = R·(p−pivot)+pivot+translation).
        # The translation re-centers a bound DIRECT connection's relocated duplex
        # onto the midpoint of its two embedded-staple connections; the bound-driven
        # partner rides along via `partner_refs`, so the whole duplex shifts rigidly.
        if ovhg.rotation != _IDENTITY_QUAT or has_ovhg_trans:
            partner_refs = _overhang_binding_partner_refs(design, helix.id, domain)
            synthetic = ClusterRigidTransform(
                id="__ovhg_rot__",
                auto_created=True,
                helix_ids=[helix.id],
                rotation=ovhg.rotation,
                pivot=pivot,
                translation=ovhg_trans,
                domain_ids=[
                    DomainRef(strand_id=ovhg.strand_id, domain_index=dom_idx),
                    *partner_refs,
                ],
            )
            arrs = _apply_cluster_transforms_domain_aware(
                arrs, [synthetic], helix, design
            )

        # ── Layer 2: sub-domain chain rotations ────────────────────────────
        if not any_sd_rotation:
            continue

        # Sub-domains tile 5'→3' on the OVERHANG STRAND. We walk them
        # starting at the junction-side end and moving toward the free tip
        # so each rotation's pivot is the boundary the sub-domain shares
        # with its upstream neighbour (or the junction itself for sd_0).
        #
        # For overhangs at a strand's 3' end (the common case,
        # is_first == False), strand 5'→3' === junction → free tip, so the
        # walk is offset-ascending. For overhangs at the strand 5' end
        # (is_first == True), the walk is offset-descending.
        sub_doms_sorted = sorted(sub_doms, key=lambda s: s.start_bp_offset)
        if is_first:
            sub_doms_sorted = list(reversed(sub_doms_sorted))

        for sd_idx, sd in enumerate(sub_doms_sorted):
            theta_deg = float(getattr(sd, "rotation_theta_deg", 0.0))
            phi_deg = float(getattr(sd, "rotation_phi_deg", 0.0))
            if abs(theta_deg) < 1e-12 and abs(phi_deg) < 1e-12:
                continue

            # bp range this sub-domain occupies on the helix.
            bp_lo, bp_hi = _sub_domain_bp_range(
                domain, sd.start_bp_offset, sd.length_bp
            )

            # The pivot of sd_N is its JUNCTION-SIDE bp position (after any
            # upstream rotations have already been applied to arrs).
            # For ascending-offset walk: junction-side == bp_lo when
            # FORWARD, bp_hi when REVERSE; for is_first descending walk we
            # invert. Equivalently: junction-side is the bp matching
            # ``domain.start_bp + sd.start_bp_offset * sign`` when not
            # is_first, else the OPPOSITE end.
            sign = 1 if domain.direction == Direction.FORWARD else -1
            junction_side_bp = domain.start_bp + sd.start_bp_offset * sign
            if is_first:
                # For strand-5' overhangs, the junction-side end of sd_N
                # is at the 3' end of the sub-domain's bp range on the
                # strand, which equals start_bp + (offset + length - 1) * sign.
                junction_side_bp = (
                    domain.start_bp + (sd.start_bp_offset + sd.length_bp - 1) * sign
                )

            piv_mask = (arrs["bp_indices"] == junction_side_bp) & (
                arrs["directions"] == dir_int
            )
            if not piv_mask.any():
                # Defensive fall-through: use the legacy junction pivot.
                sd_pivot_arr = np.array(pivot, dtype=float)
                parent_axis_arr = np.array([0.0, 0.0, 1.0], dtype=float)
            else:
                sd_pivot_arr = arrs["positions"][piv_mask][0].astype(float)
                # parent_axis = helix tangent at the junction-side bp
                # AFTER all upstream rotations (which are already baked into
                # arrs because we mutate iteratively).
                parent_axis_arr = arrs["axis_tangents"][piv_mask][0].astype(float)
                pa_norm = float(np.linalg.norm(parent_axis_arr))
                if pa_norm < 1e-9:
                    parent_axis_arr = np.array([0.0, 0.0, 1.0], dtype=float)
                else:
                    parent_axis_arr = parent_axis_arr / pa_norm

            # Quaternion for this sub-domain's (theta, phi) parent-relative
            # rotation, expressed in the parent's WORLD frame.
            q_sd = _quat_from_theta_phi(
                parent_axis_arr.tolist(),
                None,  # let the helper pick default phi_ref
                theta_deg,
                phi_deg,
            )

            # Affected slice: bp range from THIS sub-domain through the free
            # tip of the overhang. Cumulative downstream chain emerges
            # naturally because each downstream sub-domain's own rotation
            # is applied later in this loop on top of the rotated frame.
            if is_first:
                # Descending walk: bp from start_bp (free tip) up through
                # junction-side bp of THIS sub-domain.
                affected_lo = min(domain.start_bp, junction_side_bp)
                affected_hi = max(domain.start_bp, junction_side_bp)
            else:
                # Ascending walk: bp from junction-side bp of THIS sub-domain
                # through domain.end_bp (free tip).
                affected_lo = min(junction_side_bp, domain.end_bp)
                affected_hi = max(junction_side_bp, domain.end_bp)

            # Linker complements on the overhang helix overlapping the
            # affected bp range follow the same rotation so bridge anchors
            # stay glued to the rotated OH backbone.
            partner_refs = _linker_complement_for_bp_range(
                design,
                helix.id,
                domain,
                affected_lo,
                affected_hi,
            )

            # Apply via the existing domain-aware cluster transform helper.
            # We pass the whole overhang domain as a domain_id; the helper
            # already filters by bp range against domain.start_bp..end_bp,
            # so we additionally trim by passing a TEMPORARY synthetic
            # domain-ref whose bp range matches affected_lo..affected_hi.
            # The simplest reliable path: build a boolean mask manually and
            # apply the rotation only to those rows.
            R = _rot_from_quaternion(*q_sd)
            mask = (
                (arrs["bp_indices"] >= affected_lo)
                & (arrs["bp_indices"] <= affected_hi)
                & (arrs["helix_id"] == helix.id)
                & (arrs["directions"] == dir_int)
            )
            # Linker complement rows on the same helix at the affected range
            # (opposite direction).
            if partner_refs:
                opp_dir_int = 1 - dir_int
                linker_helix_bps: list[tuple[int, int]] = []
                for dr in partner_refs:
                    s2 = strand_by_id.get(dr.strand_id)
                    if not s2 or dr.domain_index >= len(s2.domains):
                        continue
                    d2 = s2.domains[dr.domain_index]
                    d2_lo = min(d2.start_bp, d2.end_bp)
                    d2_hi = max(d2.start_bp, d2.end_bp)
                    # Intersect with affected range.
                    lo = max(d2_lo, affected_lo)
                    hi = min(d2_hi, affected_hi)
                    if lo > hi:
                        continue
                    linker_helix_bps.append((lo, hi))
                for lo, hi in linker_helix_bps:
                    mask |= (
                        (arrs["bp_indices"] >= lo)
                        & (arrs["bp_indices"] <= hi)
                        & (arrs["helix_id"] == helix.id)
                        & (arrs["directions"] == opp_dir_int)
                    )

            if not mask.any():
                continue

            # Mutate arrs in-place (copy first to avoid aliasing).
            new_arrs = {
                k: (v.copy() if isinstance(v, np.ndarray) else v)
                for k, v in arrs.items()
            }
            pos = new_arrs["positions"]
            bpos = new_arrs["base_positions"]
            bnorm = new_arrs["base_normals"]
            tang = new_arrs["axis_tangents"]

            sub_pos = (pos[mask] - sd_pivot_arr) @ R.T + sd_pivot_arr
            sub_bpos = (bpos[mask] - sd_pivot_arr) @ R.T + sd_pivot_arr
            sub_bnorm = bnorm[mask] @ R.T
            sub_tang = tang[mask] @ R.T

            pos[mask] = sub_pos
            bpos[mask] = sub_bpos
            bnorm[mask] = sub_bnorm
            tang[mask] = sub_tang

            arrs = new_arrs

    return arrs


def _precompute_arm_frames(
    design: "Design",
    arm_helices: list["Helix"],
    arm_min_bp: int,
    max_local_bp: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Compute deformation frames for all arm-local bp indices 0 … max_local_bp.

    Runs the same sub-interval screw integration as _frame_at_bp but stores the
    frame (spine, R, tangent) at every bp in one pass — O(D + M) instead of the
    O(D × M) that results from calling _frame_at_bp once per nucleotide.

    Within each constant-active-set sub-interval the combined twist+bend motion is
    evaluated for all bps simultaneously using vectorised numpy ops, so overlapping
    ops compose into a superhelix.

    Returns
    -------
    spines   : (M, 3)    world spine positions
    Rs       : (M, 3, 3) rotation matrices  (cross-section → world)
    tangents : (M, 3)    world tangent unit vectors
    where M = max_local_bp + 1.
    """
    M = max_local_bp + 1
    spines_out = np.empty((M, 3), dtype=float)
    Rs_out = np.empty((M, 3, 3), dtype=float)
    tans_out = np.empty((M, 3), dtype=float)

    centroid_0, tangent_0 = _bundle_centroid_and_tangent(arm_helices)

    arm_ids = {h.id for h in arm_helices}
    relevant_ops = [
        op
        for op in design.deformations
        if not op.affected_helix_ids or bool(arm_ids & set(op.affected_helix_ids))
    ]
    sweep = next((op for op in relevant_ops if isinstance(op.params, SweepParams)), None)
    if sweep is not None:
        relevant_ops = [op for op in relevant_ops if op.id not in sweep.params.preceding_op_ids]
    # Running frame state — represents the frame at the start of the current
    # sub-interval. centroid_0 anchors the spine at arm-local 0; back-extrapolate
    # (straight) when an op begins before the arm's first bp (start_bp < 0).
    tangent = tangent_0.copy()
    R = np.eye(3, dtype=float)

    walk = list(_subinterval_walk(relevant_ops, arm_min_bp, M, arm_helices))
    start_bp = walk[0][0] if walk else 0
    spine = centroid_0 + tangent * (start_bp * BDNA_RISE_PER_BP)

    for b0, b1, active in walk:
        omega = _omega_world_for(active, R, tangent)
        # Fill array indices within [0, M) for this sub-interval (steps measured
        # from the sub-interval start frame).
        fill_start = max(b0, 0)
        if fill_start < b1:
            idxs = np.arange(fill_start, b1)
            steps = (idxs - b0).astype(float)
            _fill_subinterval(
                spines_out, Rs_out, tans_out, idxs, steps, spine, R, tangent, omega
            )
        spine, R, tangent = _advance_frame(spine, R, tangent, omega, b1 - b0)

    pose = _bend_endpoint_pose(design, arm_helices, relevant_ops)
    if pose is not None:
        rotation, translation = pose
        spines_out = spines_out @ rotation.T + translation
        Rs_out = rotation @ Rs_out
        tans_out = tans_out @ rotation.T
    from backend.core.sweep_path import sweep_frames
    sweep = next((op for op in relevant_ops if isinstance(op.params, SweepParams)), None)
    if sweep is not None:
        indices = np.arange(M)
        sp, sr, _ = sweep_frames(sweep, indices, arm_min_bp, centroid_0, tangent_0)
        straight = centroid_0 + indices[:, None] * tangent_0 * BDNA_RISE_PER_BP
        spines_out = sp + np.einsum('mij,mj->mi', sr, spines_out - straight)
        Rs_out = sr @ Rs_out
        tans_out = np.einsum('mij,mj->mi', sr, tans_out)
    return spines_out, Rs_out, tans_out


def deformed_nucleotide_arrays(
    helix: "Helix",
    design: "Design",
    compact_skips: bool = False,
    phase_roll_rad: float = 0.0,
) -> dict:
    """
    Return nucleotide positions for *helix* with all deformation ops applied.

    Returns the same dict-of-arrays format as nucleotide_positions_arrays().
    This is the vectorised equivalent of deformed_nucleotide_positions() and is
    ~10–50× faster for typical helix lengths because:

      1. nucleotide_positions_arrays() replaces the per-bp scalar loop in
         nucleotide_positions() with numpy array ops.
      2. _precompute_arm_frames() computes all deformation frames in one sequential
         pass (vs one _frame_at_bp() call per nucleotide).
      3. All transforms are applied as batched matrix ops on (N, 3) arrays.

    Falls back to straight geometry (no frame computation) when the design has
    no deformations and no cluster transform for this helix.

    *phase_roll_rad* rolls the helix about its own axis by that angle, applied AFTER
    ``effective_helix_for_geometry`` — the stored ``phase_offset`` is dead data for a
    grid-derived helix (it is re-derived from ``grid_pos``), so this is the only place a
    roll can enter. Construction-frame callers default to 0.0. Canonical native
    preparation supplies the sole accepted lattice roll for rendering, fitting and
    attachment pivots. Simulation particle landmarks are converted explicitly from
    the transported site at their named physical boundary; a native caller cannot
    disable the roll to select another Full placement.
    """
    if _scope.scoped(design):
        return _scope.selected_arrays(helix, design, lambda view: deformed_nucleotide_arrays(
            helix, view, compact_skips=compact_skips, phase_roll_rad=phase_roll_rad))
    helix = effective_helix_for_geometry(helix, design)
    if phase_roll_rad:
        helix = helix.model_copy(
            update={"phase_offset": helix.phase_offset + phase_roll_rad}
        )
    clusters = _clusters_for_helix(design, helix.id)

    arrs = nucleotide_positions_arrays(
        helix, compact_skips=compact_skips
    )  # vectorised straight geometry

    if not design.deformations and not clusters:
        return arrs

    if not design.deformations or not _ops_affecting_helix(design, helix.id):
        # Either no ops at all, or no op covers this helix. Skip the frame
        # math (it's centroid-dependent and slightly drifts identity for
        # mixed-bp_start arms), apply only the cluster rigid transforms.
        if clusters:
            return _apply_cluster_transforms_domain_aware(arrs, clusters, helix, design)
        return arrs

    # ── Has deformations ──────────────────────────────────────────────────────

    # Scope deformation arm to the first cluster's helix set (existing behaviour).
    cluster = _arm_filter_cluster(clusters)
    arm_helices = [
        effective_helix_for_geometry(h, design)
        for h in _arm_helices_for(design, helix.id)
    ]
    if cluster:
        cluster_ids = set(cluster.helix_ids)
        filtered = [h for h in arm_helices if h.id in cluster_ids]
        if filtered:
            arm_helices = filtered

    centroid_0, tangent_0 = _bundle_centroid_and_tangent(arm_helices)

    h_start = helix.axis_start.to_array()
    cs_raw = h_start - centroid_0
    cs_offset = cs_raw - np.dot(cs_raw, tangent_0) * tangent_0

    arm_min_bp = min((h.bp_start for h in arm_helices), default=0)

    # arm-local bp index for each nucleotide
    local_bps = arrs["bp_indices"] - arm_min_bp  # (M,) int

    M = len(local_bps)
    if M == 0:
        return arrs

    max_local_bp = int(local_bps.max())

    # One pass computes frames for all needed local bps.
    spines, Rs, _ = _precompute_arm_frames(
        design, arm_helices, arm_min_bp, max_local_bp
    )

    # Index frames per nucleotide using the arm-local bp as a direct array index.
    R_n = Rs[local_bps]  # (M, 3, 3)
    spine_n = spines[local_bps]  # (M, 3)

    # Original helix axis point at each nucleotide's bp (straight geometry).
    # h_start corresponds to helix.bp_start; helix-local bp = global_bp - helix.bp_start.
    helix_local_bps = arrs["bp_indices"] - helix.bp_start  # (M,) int
    axis_origs = (
        h_start + tangent_0 * helix_local_bps.astype(float)[:, None] * BDNA_RISE_PER_BP
    )  # (M, 3)

    # Per-nucleotide radial offset from its straight helix axis.
    nuc_locals = arrs["positions"] - axis_origs  # (M, 3)

    # Deformed axis point for each nucleotide: spine + R @ cs_offset
    axis_d = spine_n + (
        R_n @ cs_offset
    )  # (M, 3)  — R_n @ cs_offset broadcasts (M,3,3)@(3,)→(M,3)

    # Deformed backbone position: axis_d + R @ nuc_local  (batched)
    pos_d = axis_d + np.einsum("mij,mj->mi", R_n, nuc_locals)  # (M, 3)
    bn_d = np.einsum("mij,mj->mi", R_n, arrs["base_normals"])  # (M, 3)
    # A nucleotide's own base follows its complete frame. Reconstructing it
    # from a provisional bead-to-base distance would replace chemical geometry.
    base_d = axis_d + np.einsum("mij,mj->mi", R_n, arrs["base_positions"] - axis_origs)
    at_d = np.einsum("mij,mj->mi", R_n, arrs["axis_tangents"])  # (M, 3)

    result = {
        "helix_id": arrs["helix_id"],
        "bp_indices": arrs["bp_indices"],
        "local_bps": arrs["local_bps"],
        "directions": arrs["directions"],
        "positions": pos_d,
        "base_positions": base_d,
        "base_normals": bn_d,
        "axis_tangents": at_d,
    }

    # Transport authoritative geometric sites directly, independently of any
    # provisional construction bead radius or a downstream display landmark.
    if "axis_points" in arrs:
        result["axis_points"] = axis_d + np.einsum(
            "mij,mj->mi", R_n, arrs["axis_points"] - axis_origs)
        result["radial_hats"] = np.einsum("mij,mj->mi", R_n, arrs["radial_hats"])
        result["azimuths"] = arrs["azimuths"]

    if clusters:
        result = _apply_cluster_transforms_domain_aware(result, clusters, helix, design)

    return result


def deform_extended_arrays(
    extra_arrs: dict,
    helix: "Helix",
    design: "Design",
    edge_bp: int,
) -> dict:
    """Apply deformation / cluster transforms to nucleotides outside the helix span.

    These are the single-stranded scaffold-loop nucleotides generated by
    ``nucleotide_positions_arrays_extended`` / ``_right``.  Their straight
    geometry extrapolates the canonical helix axis; this function rotates and
    translates them so they follow the deformed axis at *edge_bp* (the first
    or last physical bp of the helix).

    *edge_bp* is a **global** bp index — typically ``helix.bp_start`` for
    left-side extensions or ``helix.bp_start + helix.length_bp - 1`` for
    right-side extensions.
    """
    if _scope.scoped(design):
        return _scope.selected_arrays(helix, design, lambda view: deform_extended_arrays(
            extra_arrs, helix, view, edge_bp))
    helix = effective_helix_for_geometry(helix, design)
    clusters = _clusters_for_helix(design, helix.id)

    M = len(extra_arrs["bp_indices"])
    if M == 0:
        return extra_arrs

    if not design.deformations and not clusters:
        return extra_arrs

    if not design.deformations or not _ops_affecting_helix(design, helix.id):
        # No op covers this helix. Apply only the cluster rigid transform.
        # Domain-aware filtering isn't meaningful for extended bps (they
        # don't belong to any domain), so apply the first matching cluster
        # uniformly.
        if clusters:
            return _apply_cluster_rigid_transform_arrays(extra_arrs, clusters[0])
        return extra_arrs

    # ── Has deformations ──────────────────────────────────────────────────────
    cluster = _arm_filter_cluster(clusters)
    arm_helices = [
        effective_helix_for_geometry(h, design)
        for h in _arm_helices_for(design, helix.id)
    ]
    if cluster:
        cluster_ids = set(cluster.helix_ids)
        filtered = [h for h in arm_helices if h.id in cluster_ids]
        if filtered:
            arm_helices = filtered

    centroid_0, tangent_0 = _bundle_centroid_and_tangent(arm_helices)

    h_start = helix.axis_start.to_array()
    cs_raw = h_start - centroid_0
    cs_offset = cs_raw - np.dot(cs_raw, tangent_0) * tangent_0

    arm_min_bp = min((h.bp_start for h in arm_helices), default=0)
    edge_local = edge_bp - arm_min_bp

    # Single-bp frame at the helix edge.
    spine_e, R_e, _ = _frame_at_bp(design, edge_local, arm_helices)
    axis_d_edge = spine_e + R_e @ cs_offset

    # Straight-geometry axis point at the edge bp.
    edge_helix_local = edge_bp - helix.bp_start
    axis_orig_edge = h_start + tangent_0 * float(edge_helix_local) * BDNA_RISE_PER_BP

    # Transform each extended nucleotide: rotate its offset from the
    # straight edge axis point into the deformed frame.
    offsets = extra_arrs["positions"] - axis_orig_edge  # (M, 3)
    pos_d = axis_d_edge + offsets @ R_e.T  # (M, 3)
    bn_d = extra_arrs["base_normals"] @ R_e.T  # (M, 3)
    base_d = axis_d_edge + (extra_arrs["base_positions"] - axis_orig_edge) @ R_e.T
    at_d = extra_arrs["axis_tangents"] @ R_e.T  # (M, 3)

    result = {
        "helix_id": extra_arrs["helix_id"],
        "bp_indices": extra_arrs["bp_indices"],
        "local_bps": extra_arrs["local_bps"],
        "directions": extra_arrs["directions"],
        "positions": pos_d,
        "base_positions": base_d,
        "base_normals": bn_d,
        "axis_tangents": at_d,
    }
    if "axis_points" in extra_arrs:
        result["axis_points"] = axis_d_edge + (extra_arrs["axis_points"] - axis_orig_edge) @ R_e.T
        result["radial_hats"] = extra_arrs["radial_hats"] @ R_e.T
        result["azimuths"] = extra_arrs["azimuths"]

    if clusters:
        result = _apply_cluster_rigid_transform_arrays(result, clusters[0])

    return result


def apply_deformations_to_atoms(atoms: list, design: "Design") -> None:
    """
    Apply bend/twist deformations and cluster rigid transforms to atom positions in-place.

    Mirrors deformed_nucleotide_arrays() — uses the same arm-frame propagation and
    cluster domain-aware transform — but operates on Atom objects (from atomistic.py)
    rather than NucleotidePosition arrays.  Called from build_atomistic_model() to
    ensure the all-atom model matches the deformed 3-D view.

    Extra-base crossover atoms (aux_helix_id != "") use their helix_id / bp_index
    (the source-junction nucleotide's helix and global bp) for frame lookup.

    Atoms with empty helix_id are skipped (no frame available).
    """
    if _scope.scoped(design):
        _scope.selected_atoms(atoms, design, apply_deformations_to_atoms)
        return
    # Overhang rotations/translations are authored geometry too.  In
    # particular, moving a conjugated protein writes the constrained swing to
    # OverhangSpec.rotation without creating a bend or cluster transform.
    # Do not take the old fast exit in that case or atomistic representations
    # leave the attached oligos at their pre-move coordinates.
    has_overhang_transforms = any(
        ovhg.rotation != _IDENTITY_QUAT
        or any(abs(float(t)) > 1e-12 for t in (ovhg.translation or (0.0, 0.0, 0.0)))
        or any(
            abs(float(getattr(sd, "rotation_theta_deg", 0.0))) > 1e-12
            or abs(float(getattr(sd, "rotation_phi_deg", 0.0))) > 1e-12
            for sd in (getattr(ovhg, "sub_domains", None) or ())
        )
        for ovhg in design.overhangs
    )
    if (
        not design.deformations
        and not design.cluster_transforms
        and not has_overhang_transforms
    ):
        return

    helix_map = {h.id: h for h in design.helices}

    # Group atom list-indices by helix_id.
    from collections import defaultdict

    by_helix: dict[str, list[int]] = defaultdict(list)
    for i, atom in enumerate(atoms):
        if atom.helix_id:
            by_helix[atom.helix_id].append(i)

    for helix_id, atom_indices in by_helix.items():
        helix_raw = helix_map.get(helix_id)
        if helix_raw is None:
            continue

        helix = effective_helix_for_geometry(helix_raw, design)
        clusters = _clusters_for_helix(design, helix_id)

        has_deform = bool(design.deformations) and bool(
            _ops_affecting_helix(design, helix_id)
        )
        has_cluster = bool(clusters)

        has_helix_overhang = has_overhang_transforms and any(
            ovhg.helix_id == helix_id for ovhg in design.overhangs
        )
        if not has_deform and not has_cluster and not has_helix_overhang:
            continue

        N = len(atom_indices)
        positions = np.empty((N, 3), dtype=float)
        bp_indices_arr = np.empty(N, dtype=int)
        directions_arr = np.empty(N, dtype=int)

        for j, idx in enumerate(atom_indices):
            a = atoms[idx]
            positions[j, 0] = a.x
            positions[j, 1] = a.y
            positions[j, 2] = a.z
            bp_indices_arr[j] = a.bp_index
            directions_arr[j] = 0 if a.direction == "FORWARD" else 1

        if has_deform:
            arm_helices = [
                effective_helix_for_geometry(h, design)
                for h in _arm_helices_for(design, helix_id)
            ]
            cluster = _arm_filter_cluster(clusters)
            if cluster:
                cluster_ids = set(cluster.helix_ids)
                filtered = [h for h in arm_helices if h.id in cluster_ids]
                if filtered:
                    arm_helices = filtered

            centroid_0, tangent_0 = _bundle_centroid_and_tangent(arm_helices)
            h_start = helix.axis_start.to_array()
            cs_raw = h_start - centroid_0
            cs_offset = cs_raw - np.dot(cs_raw, tangent_0) * tangent_0
            arm_min_bp = min(h.bp_start for h in arm_helices)

            # A curved Join fits the articulated tail in its root frame.
            # Preserve real bp indices for ownership and later cluster poses.
            frame_bp = bp_indices_arr
            for lane in helix.miter_lanes:
                port = lane.paired
                if port and port.curved_root:
                    fit = lane.transfer
                    count = len(fit.staple if fit.donor % 2 else fit.scaffold)
                    step = (bp_indices_arr - port.root_bp) * port.step
                    tail = (directions_arr == int(port.step < 0)) & (step > 0) & (step <= count)
                    frame_bp = np.where(tail, port.root_bp, frame_bp)
            local_bps = frame_bp - arm_min_bp  # (N,) int
            # Clamp to valid range: atoms extended before arm start use frame 0;
            # atoms past the end use the last computed frame.
            local_bps_clamped = np.clip(local_bps, 0, None)
            max_local_bp = int(local_bps_clamped.max()) if N > 0 else 0

            spines, Rs, _ = _precompute_arm_frames(
                design, arm_helices, arm_min_bp, max_local_bp
            )

            R_n = Rs[local_bps_clamped]  # (N, 3, 3)
            spine_n = spines[local_bps_clamped]  # (N, 3)

            # Straight helix axis at each atom's global bp_index.
            helix_local_bps = frame_bp - helix.bp_start  # (N,) int
            axis_origs = (
                h_start
                + tangent_0 * helix_local_bps.astype(float)[:, None] * BDNA_RISE_PER_BP
            )

            nuc_locals = positions - axis_origs  # (N, 3)
            positions = spine_n + np.einsum("mij,mj->mi", R_n, nuc_locals + cs_offset)

        if has_cluster or has_helix_overhang:
            arrs = {
                "helix_id": helix_id,
                "bp_indices": bp_indices_arr,
                "local_bps": bp_indices_arr - helix.bp_start,
                "directions": directions_arr,
                "positions": positions,
                "base_positions": positions,  # placeholder — not used by cluster path
                "base_normals": np.zeros((N, 3)),  # placeholder
                "axis_tangents": np.zeros((N, 3)),  # placeholder
            }
            if has_cluster:
                arrs = _apply_cluster_transforms_domain_aware(
                    arrs, clusters, helix, design
                )
            if has_helix_overhang:
                # An atom array has many rows at the junction bp; its first row
                # is an arbitrary chemical atom, not the CG backbone bead used
                # as the rotation joint everywhere else.  Resolve the pivots
                # from the pre-overhang nucleotide geometry so all-atom and CG
                # representations rotate about the identical physical joint.
                from backend.core.design_geometry import native_full_arrays_for_helix

                cg_arrs = native_full_arrays_for_helix(
                    helix_raw, design, apply_overhang_pose=False)
                strand_by_id = {s.id: s for s in design.strands}
                pivot_overrides: dict[str, list[float]] = {}
                for ovhg in design.overhangs:
                    if ovhg.helix_id != helix_id:
                        continue
                    strand = strand_by_id.get(ovhg.strand_id)
                    if strand is None:
                        continue
                    dom_idx = next(
                        (
                            i
                            for i, domain in enumerate(strand.domains)
                            if domain.overhang_id == ovhg.id
                        ),
                        None,
                    )
                    if dom_idx is None:
                        continue
                    domain = strand.domains[dom_idx]
                    junction_bp = (
                        domain.end_bp if dom_idx == 0 else domain.start_bp
                    )
                    dir_int = 0 if domain.direction == Direction.FORWARD else 1
                    mask = (
                        (cg_arrs["bp_indices"] == junction_bp)
                        & (cg_arrs["directions"] == dir_int)
                    )
                    if mask.any():
                        pivot_overrides[ovhg.id] = (
                            cg_arrs["positions"][mask][0].tolist()
                        )
                arrs = apply_overhang_rotation_if_needed(
                    arrs,
                    helix,
                    design,
                    pivot_by_overhang_id=pivot_overrides,
                )
            positions = arrs["positions"]

        # Write back
        for j, idx in enumerate(atom_indices):
            a = atoms[idx]
            a.x = float(positions[j, 0])
            a.y = float(positions[j, 1])
            a.z = float(positions[j, 2])


def deformed_nucleotide_positions(
    helix: "Helix",
    design: "Design",
) -> list[NucleotidePosition]:
    """
    Return nucleotide positions for *helix* with all deformation ops applied.

    Falls back to ``nucleotide_positions(helix)`` unchanged when
    ``design.deformations`` is empty and the helix has no cluster transform.
    """
    if _scope.scoped(design) or any(c.base_ids for c in design.cluster_transforms):
        arrs = deformed_nucleotide_arrays(helix, design)
        return [NucleotidePosition(
            helix_id=helix.id, bp_index=int(bp),
            direction=Direction.FORWARD if direction == 0 else Direction.REVERSE,
            position=arrs["positions"][i], base_position=arrs["base_positions"][i],
            base_normal=arrs["base_normals"][i], axis_tangent=arrs["axis_tangents"][i])
            for i, (bp, direction) in enumerate(zip(arrs["bp_indices"], arrs["directions"]))]
    helix = effective_helix_for_geometry(helix, design)
    clusters = _clusters_for_helix(design, helix.id)
    cluster = _arm_filter_cluster(clusters)
    if not design.deformations and not clusters:
        return nucleotide_positions(helix)

    if not design.deformations or not _ops_affecting_helix(design, helix.id):
        # Either no ops at all, or no op covers this helix. Use straight
        # nucleotide positions, then apply any cluster rigid transforms.
        result = nucleotide_positions(helix)
        for c in clusters:
            if not c.domain_ids:
                result = _apply_cluster_rigid_transform(result, c)
        return result

    arm_helices = [
        effective_helix_for_geometry(h, design)
        for h in _arm_helices_for(design, helix.id)
    ]
    # Restrict to the helix's cluster so each cluster deforms independently.
    if cluster:
        cluster_ids = set(cluster.helix_ids)
        filtered = [h for h in arm_helices if h.id in cluster_ids]
        if filtered:
            arm_helices = filtered
    centroid_0, tangent_0 = _bundle_centroid_and_tangent(arm_helices)

    # Helix cross-section offset (perpendicular component of axis_start − centroid)
    h_start = helix.axis_start.to_array()
    cs_raw = h_start - centroid_0
    cs_offset = cs_raw - np.dot(cs_raw, tangent_0) * tangent_0

    # _frame_at_bp target_bp is arm-local (0 = axis_start); nuc.bp_index is GLOBAL.
    # Subtract arm_min_bp_start once to convert to arm-local for all nucleotides.
    arm_min_bp_start = min((h.bp_start for h in arm_helices), default=0)

    orig_nucs = nucleotide_positions(helix)
    result: list[NucleotidePosition] = []

    for nuc in orig_nucs:
        p = nuc.bp_index

        # Original helix axis point at this bp (straight).
        # h_start corresponds to bp_start, so offset from there.
        axis_orig = h_start + tangent_0 * (p - helix.bp_start) * BDNA_RISE_PER_BP

        # Nucleotide offset from its helix axis (radial direction in helix XY-plane)
        nuc_local = nuc.position - axis_orig

        # World frame at this bp — _frame_at_bp expects LOCAL bp
        spine_p, R_p, _ = _frame_at_bp(design, p - arm_min_bp_start, arm_helices)

        # Deformed positions
        axis_deformed = spine_p + R_p @ cs_offset
        pos_d = axis_deformed + R_p @ nuc_local
        base_normal_d = R_p @ nuc.base_normal
        base_pos_d = axis_deformed + R_p @ (nuc.base_position - axis_orig)
        axis_tangent_d = R_p @ nuc.axis_tangent

        result.append(
            NucleotidePosition(
                helix_id=nuc.helix_id,
                bp_index=nuc.bp_index,
                direction=nuc.direction,
                position=pos_d,
                base_position=base_pos_d,
                base_normal=base_normal_d,
                axis_tangent=axis_tangent_d,
            )
        )

    for c in clusters:
        if not c.domain_ids:
            result = _apply_cluster_rigid_transform(result, c)
    return result


_AXIS_SAMPLE_STEP = 7  # one sample per full twist period


def _apply_ovhg_rot_to_samples(
    design: "Design", helix_id: str, samples: list[list[float]]
) -> list[list[float]]:
    """Rotate helix axis samples by any extrude-overhang rotation on *helix_id*.

    Inline tails and scaffold gaps share the parent helix, so their
    rotation is domain-scoped and the parent axis must not move.  Extrude overhangs
    have a dedicated helix whose full axis should follow the rotation.
    """
    for ovhg in design.overhangs:
        if ovhg.helix_id != helix_id or ovhg.id.startswith(_ON_HELIX_OVERHANG_PREFIXES):
            continue
        if ovhg.rotation == _IDENTITY_QUAT:
            continue
        R = _rot_from_quaternion(*ovhg.rotation)
        pivot = np.array(ovhg.pivot, dtype=float)
        samples = [(R @ (np.array(pt) - pivot) + pivot).tolist() for pt in samples]
    return samples


def _sample_bp_list_for_axis(h: "Helix", n_samples: int) -> list[int]:
    """Return the global bp index for each entry in an axis samples list.

    Mirrors the generation logic in deformed_helix_axes so the index-to-bp
    mapping is exact regardless of which code path produced the samples list.
    """
    if n_samples == 2:
        # Fast path (no deformations or cluster-only): start bp and last bp.
        return [h.bp_start, h.bp_start + h.length_bp - 1]
    local: list[int] = list(range(0, h.length_bp, _AXIS_SAMPLE_STEP))
    if not local or local[-1] != h.length_bp - 1:
        local.append(h.length_bp - 1)
    return [h.bp_start + lbp for lbp in local]


def _apply_ovhg_rotations_to_axes(
    design: "Design",
    axes: list[dict],
    nucleotides: list[dict] | None = None,
    *,
    nuc_lookup: dict | None = None,
) -> list[dict]:
    """Apply extrude-overhang rotations to helix axis samples in-place.

    Looks up each overhang's junction nucleotide backbone_position from
    *nucleotides* to use as the rotation pivot — the same source used by
    apply_overhang_rotation_if_needed — so axis arrows stay geometrically
    consistent with backbone beads after rotation.

    Falls back to ovhg.pivot when the junction nucleotide is absent from
    *nucleotides* (e.g. partial-helix response).

    Either *nucleotides* (list-of-dicts; legacy callers) OR *nuc_lookup*
    (a pre-built ``(helix_id, bp_index, direction) → backbone_position``
    mapping) must be provided. ``nuc_lookup`` lets the positions_only fast
    path avoid materialising per-nuc dicts just to satisfy this helper.
    """
    from backend.core.models import Direction

    if nuc_lookup is None:
        nuc_lookup = {}
        for n in nucleotides or ():
            nuc_lookup[(n["helix_id"], n["bp_index"], n["direction"])] = n[
                "backbone_position"
            ]

    axes_by_id = {ax["helix_id"]: ax for ax in axes}
    helices_by_id = {h.id: h for h in design.helices}
    strand_by_id = {s.id: s for s in design.strands}

    # Build a set of helix IDs that carry scaffold — used to distinguish
    # "stub-helix inline" (no scaffold, own independent axis → can rotate)
    # from "split-domain inline" (shared with scaffold → don't mutate the
    # parent helix samples, but still emit per-overhang axes for labels/ends).
    from backend.core.models import StrandType as _StrandType

    scaffold_helix_ids: set[str] = {
        dom.helix_id
        for s in design.strands
        if s.strand_type == _StrandType.SCAFFOLD
        for dom in s.domains
    }

    # Snapshot pre-rotation helix endpoints for per-domain axis computation below.
    # Must be captured before the loop since rotations modify ax["start"]/ax["end"].
    _orig_starts = {ax["helix_id"]: list(ax["start"]) for ax in axes}
    _orig_ends = {ax["helix_id"]: list(ax["end"]) for ax in axes}
    _orig_segments = {
        ax["helix_id"]: [dict(seg) for seg in ax.get("segments") or []]
        for ax in axes
    }

    for ovhg in design.overhangs:
        # Inline overhangs on a helix that also carries scaffold are split-domain
        # inline overhangs.  Keep the parent helix axis unchanged, but compute
        # ovhg_axes below so domain-end rings/labels and overhang shafts rebuild
        # at the rotated domain-level pose after a commit.
        shared_inline = (
            ovhg.id.startswith(_ON_HELIX_OVERHANG_PREFIXES) and ovhg.helix_id in scaffold_helix_ids
        )
        strand = strand_by_id.get(ovhg.strand_id)
        if not strand:
            continue
        dom_idx = next(
            (i for i, d in enumerate(strand.domains) if d.overhang_id == ovhg.id),
            None,
        )
        if dom_idx is None:
            continue
        domain = strand.domains[dom_idx]

        # Cluster-backed duplex: the pose lives on a child ClusterRigidTransform, so the
        # OverhangSpec overlay is cleared. Source ovhg_axes (the overhang SHAFT) from the
        # per-domain SEGMENT — already child-composed by deformed_helix_axes — so the shaft
        # follows the cluster + its beads instead of the inert overlay. Verified against the
        # overlay on workspace/2x2_OH_test.nadoc (beads bit-exact; shaft now tracks beads).
        if _overhang_is_duplex_cluster_driver(design, ovhg.id):
            seg_ax = axes_by_id.get(domain.helix_id)
            seg = (
                next(
                    (
                        s
                        for s in (seg_ax.get("segments") or [])
                        if s.get("ovhg_id") == ovhg.id
                    ),
                    None,
                )
                if seg_ax
                else None
            )
            if seg is not None:
                seg_ax.setdefault("ovhg_axes", {})[ovhg.id] = {
                    "bp_min": seg["bp_lo"],
                    "bp_max": seg["bp_hi"],
                    "start": list(seg["start"]),
                    "end": list(seg["end"]),
                }
            continue

        is_first = dom_idx == 0
        junction_bp = domain.end_bp if is_first else domain.start_bp
        dir_str = "FORWARD" if domain.direction == Direction.FORWARD else "REVERSE"

        R = _rot_from_quaternion(*ovhg.rotation)
        ovhg_trans = list(getattr(ovhg, "translation", None) or [0.0, 0.0, 0.0])
        has_ovhg_trans = any(abs(float(t)) > 1e-12 for t in ovhg_trans)
        trans = np.array(ovhg_trans, dtype=float)

        pivot_raw = nuc_lookup.get((ovhg.helix_id, junction_bp, dir_str))
        if pivot_raw is not None:
            # The junction pivot is read from the FINAL geometry, which ALREADY has
            # this overhang's rigid transform applied. Rotation leaves the junction
            # fixed, but the translation shifts it — so de-apply the translation to
            # recover the PRE-transform pivot the base axis samples are expressed in
            # (otherwise R·(sample−pivot)+pivot+trans double-counts the translation).
            pivot_arr = np.array(pivot_raw, dtype=float) - trans
        else:
            pivot_arr = np.array(ovhg.pivot, dtype=float)
        ax = axes_by_id.get(ovhg.helix_id)
        if ax is None:
            continue

        h_obj = helices_by_id.get(ovhg.helix_id)
        if h_obj is not None and h_obj.length_bp > 0:
            domain_min = min(domain.start_bp, domain.end_bp)
            domain_max = max(domain.start_bp, domain.end_bp)

            # Always compute per-domain world start/end (ovhg_axes) so the frontend
            # can build per-shaft info even before any rotation is applied — needed so
            # captureClusterBase has stable base positions at first drag.
            orig_s = np.array(_orig_starts.get(ovhg.helix_id, ax["start"]), dtype=float)
            orig_e = np.array(_orig_ends.get(ovhg.helix_id, ax["end"]), dtype=float)
            # caDNAno imports keep h.length_bp as the full vstrand array size,
            # while axis_start/axis_end are trimmed to the occupied physical span.
            # Map bp indices through that physical span so per-domain shafts land
            # on their owning domains instead of being compressed toward axis_start.
            phys_len = max(
                1, round(float(np.linalg.norm(orig_e - orig_s)) / BDNA_RISE_PER_BP) + 1
            )
            denom = max(1, phys_len - 1)
            lo_frac = (domain_min - h_obj.bp_start) / denom
            hi_frac = (domain_max - h_obj.bp_start + 1) / denom
            lo_orig = orig_s + lo_frac * (orig_e - orig_s)
            hi_orig = orig_s + hi_frac * (orig_e - orig_s)
            domain_ref = {"strand_id": ovhg.strand_id, "domain_index": dom_idx}
            curved_segments = [
                seg for seg in _orig_segments[ovhg.helix_id]
                if (seg.get("ovhg_id") == ovhg.id
                    or domain_ref in (seg.get("domain_ids") or []))
                and len(seg.get("samples") or ax.get("samples") or []) > 2
            ]
            if curved_segments:
                # These endpoints already follow the deformed centerline and
                # owning cluster. The full-helix chord is not a local tangent.
                lo_orig = np.array(min(curved_segments, key=lambda s: s["bp_lo"])["start"])
                hi_orig = np.array(max(curved_segments, key=lambda s: s["bp_hi"])["end"])
            if "ovhg_axes" not in ax:
                ax["ovhg_axes"] = {}
            transformed_axis = {
                "bp_min": domain_min,
                "bp_max": domain_max,
                "start": (R @ (lo_orig - pivot_arr) + pivot_arr + trans).tolist(),
                "end": (R @ (hi_orig - pivot_arr) + pivot_arr + trans).tolist(),
            }
            ax["ovhg_axes"][ovhg.id] = transformed_axis

            # Cylinder rendering prefers the domain-level ``segments`` payload
            # when it is present.  Keep the owning segment synchronized with
            # ovhg_axes; otherwise protein-constrained moves update beads and
            # atomistic representations but redraw the cylinder at its old pose.
            for segment in ax.get("segments") or []:
                # A paired duplex segment may be represented by its binder
                # domain, whose ovhg_id is null (VoltronCoreArm OH7). In that
                # case domain_ids is the authoritative ownership record.
                owns_overhang = (
                    segment.get("ovhg_id") == ovhg.id
                    or domain_ref in (segment.get("domain_ids") or [])
                )
                if owns_overhang:
                    original = next((s for s in curved_segments
                                     if s["bp_lo"] == segment["bp_lo"]
                                     and s["bp_hi"] == segment["bp_hi"]), None)
                    for endpoint in ("start", "end"):
                        segment[endpoint] = (
                            (R @ (np.array(original[endpoint]) - pivot_arr)
                             + pivot_arr + trans).tolist()
                            if original else list(transformed_axis[endpoint])
                        )

            # Sub-domain chain check (Phase 4): even when ovhg.rotation is
            # identity we still need to walk sub-domains.
            sub_doms = list(getattr(ovhg, "sub_domains", []) or [])
            any_sd_rotation = any(
                (
                    abs(float(getattr(sd, "rotation_theta_deg", 0.0))) > 1e-12
                    or abs(float(getattr(sd, "rotation_phi_deg", 0.0))) > 1e-12
                )
                for sd in sub_doms
            )

            if (
                ovhg.rotation == _IDENTITY_QUAT
                and not any_sd_rotation
                and not has_ovhg_trans
            ) or shared_inline:
                continue

            old_samples = ax.get("samples") or [ax["start"], ax["end"]]
            n = len(old_samples)
            sample_bps = _sample_bp_list_for_axis(h_obj, n)

            # Layer 1: legacy whole-overhang rotation + rigid translation across the
            # domain's bp range (samples outside the overhang domain — e.g. an inline
            # root portion — stay put, matching the domain-masked bead transform).
            if ovhg.rotation != _IDENTITY_QUAT or has_ovhg_trans:
                new_samples = [
                    (R @ (np.array(pt) - pivot_arr) + pivot_arr + trans).tolist()
                    if domain_min <= sample_bps[i] <= domain_max
                    else pt
                    for i, pt in enumerate(old_samples)
                ]
            else:
                new_samples = [list(pt) for pt in old_samples]

            # Layer 2: sub-domain chain rotations.
            if any_sd_rotation:
                sign = 1 if domain.direction == Direction.FORWARD else -1
                sub_doms_sorted = sorted(sub_doms, key=lambda s: s.start_bp_offset)
                if is_first:
                    sub_doms_sorted = list(reversed(sub_doms_sorted))

                for sd in sub_doms_sorted:
                    theta_deg = float(getattr(sd, "rotation_theta_deg", 0.0))
                    phi_deg = float(getattr(sd, "rotation_phi_deg", 0.0))
                    if abs(theta_deg) < 1e-12 and abs(phi_deg) < 1e-12:
                        continue

                    junction_side_bp = domain.start_bp + sd.start_bp_offset * sign
                    if is_first:
                        junction_side_bp = (
                            domain.start_bp
                            + (sd.start_bp_offset + sd.length_bp - 1) * sign
                        )

                    # Find the sample index closest to junction_side_bp; use its
                    # current position as the sub-domain pivot.
                    closest_idx = min(
                        range(n),
                        key=lambda i: abs(sample_bps[i] - junction_side_bp),
                    )
                    sd_pivot = np.array(new_samples[closest_idx], dtype=float)

                    # Approximate parent axis from neighbouring samples.
                    if closest_idx < n - 1:
                        nxt = np.array(new_samples[closest_idx + 1], dtype=float)
                        parent_axis = nxt - sd_pivot
                    elif closest_idx > 0:
                        prv = np.array(new_samples[closest_idx - 1], dtype=float)
                        parent_axis = sd_pivot - prv
                    else:
                        parent_axis = np.array([0.0, 0.0, 1.0])
                    pa_norm = float(np.linalg.norm(parent_axis))
                    if pa_norm < 1e-9:
                        parent_axis = np.array([0.0, 0.0, 1.0])
                    else:
                        parent_axis = parent_axis / pa_norm
                    # For descending walk (is_first), the helix tangent points
                    # away from the free tip; we want the parent axis to point
                    # FROM the junction-side bp toward the free tip so positive
                    # phi tilts the chain outward.
                    if is_first and closest_idx > 0:
                        prv = np.array(new_samples[closest_idx - 1], dtype=float)
                        parent_axis = prv - sd_pivot
                        pa_norm = float(np.linalg.norm(parent_axis))
                        if pa_norm > 1e-9:
                            parent_axis = parent_axis / pa_norm

                    q_sd = _quat_from_theta_phi(
                        parent_axis.tolist(),
                        None,
                        theta_deg,
                        phi_deg,
                    )
                    R_sd = _rot_from_quaternion(*q_sd)

                    if is_first:
                        affected_lo = min(domain.start_bp, junction_side_bp)
                        affected_hi = max(domain.start_bp, junction_side_bp)
                    else:
                        affected_lo = min(junction_side_bp, domain.end_bp)
                        affected_hi = max(junction_side_bp, domain.end_bp)

                    new_samples = [
                        (R_sd @ (np.array(pt) - sd_pivot) + sd_pivot).tolist()
                        if affected_lo <= sample_bps[i] <= affected_hi
                        else pt
                        for i, pt in enumerate(new_samples)
                    ]
        else:
            sub_doms = list(getattr(ovhg, "sub_domains", []) or [])
            any_sd_rotation = any(
                (
                    abs(float(getattr(sd, "rotation_theta_deg", 0.0))) > 1e-12
                    or abs(float(getattr(sd, "rotation_phi_deg", 0.0))) > 1e-12
                )
                for sd in sub_doms
            )
            if (
                ovhg.rotation == _IDENTITY_QUAT
                and not any_sd_rotation
                and not has_ovhg_trans
            ):
                continue
            # Fallback: rotate+translate all samples (helix lookup failed — shouldn't
            # happen). Sub-domain chain not applied here (no bp mapping).
            old_samples = ax.get("samples") or [ax["start"], ax["end"]]
            new_samples = [
                (R @ (np.array(pt) - pivot_arr) + pivot_arr + trans).tolist()
                for pt in old_samples
            ]

        ax["start"] = new_samples[0]
        ax["end"] = new_samples[-1]
        ax["samples"] = new_samples

    return axes


def _flexible_bps_on_helix(design: "Design", helix_id: str) -> set:
    """bp indices on *helix_id* that belong to a flexible ssDNA segment.

    These are excluded from the helix axis sticks — the beads no longer follow
    the straight helix axis (they're drawn as a bowed arc by flexible_arcs.js),
    so an axis line through them would be misleading.
    """
    marks = getattr(design, "flexible_segment_marks", None) or []
    if not marks:
        return set()
    strands_by_id = {s.id: s for s in design.strands}
    out: set = set()
    for m in marks:
        s = strands_by_id.get(m.strand_id)
        if s is None or m.domain_index >= len(s.domains):
            continue
        if s.domains[m.domain_index].helix_id == helix_id:
            out.add(m.bp_index)
    return out


def _split_segment_by_bps(seg: dict, drop_bps: set) -> list[dict]:
    """Split a segment's [bp_lo, bp_hi] into maximal runs that contain none of
    *drop_bps*, preserving the segment's strand/domain identity. A fully-dropped
    segment yields []."""
    lo, hi = seg["bp_lo"], seg["bp_hi"]
    out: list[dict] = []
    run_start = None
    for bp in range(lo, hi + 1):
        if bp in drop_bps:
            if run_start is not None:
                out.append({**seg, "bp_lo": run_start, "bp_hi": bp - 1})
                run_start = None
        elif run_start is None:
            run_start = bp
    if run_start is not None:
        out.append({**seg, "bp_lo": run_start, "bp_hi": hi})
    return out


def _segments_for_helix(design: "Design", h: "Helix", candidates=None) -> list[dict]:
    """Return per-domain axis segment descriptors for helix *h*, sorted by bp_lo.

    Domain ranges may overlap or only partially coincide (notably an inline
    overhang inside a longer scaffold domain).  Split at every domain boundary
    and retain *all* owners of each atomic interval.  Collapsing an interval to
    one scaffold owner made moving a short overhang drag the axis line for the
    rest of that scaffold domain.
    """
    from backend.core.models import StrandType as _StrandType

    cands = candidates
    if cands is None:
        cands = [(strand, di, dom) for strand in design.strands
                 for di, dom in enumerate(strand.domains) if dom.helix_id == h.id]
    if not cands:
        return [
            {
                "strand_id": None,
                "domain_index": -1,
                "ovhg_id": None,
                "bp_lo": h.bp_start,
                "bp_hi": h.bp_start + h.length_bp - 1,
            }
        ]
    # Sweep the same domain boundaries once. Previously each atomic interval
    # rescanned every domain on the helix, twice per preview (producer and
    # independent coverage check). Preserve all owners and their stable order.
    starts, ends = {}, {}
    for index, (_, _, domain) in enumerate(cands):
        starts.setdefault(min(domain.start_bp, domain.end_bp), []).append(index)
        ends.setdefault(max(domain.start_bp, domain.end_bp) + 1, []).append(index)
    boundaries = set(starts.keys() | ends.keys())
    for cluster in design.cluster_transforms:
        for ref in cluster.base_ids:
            if ref.helix_id == h.id:
                boundaries.update((ref.bp_index, ref.bp_index + 1))
    boundaries = sorted(boundaries)
    owner_order = sorted(range(len(cands)), key=lambda i: (
        cands[i][0].strand_type != _StrandType.SCAFFOLD, cands[i][0].id, cands[i][1], i))
    rank = {index: order for order, index in enumerate(owner_order)}
    active = set()
    deduped: list[dict] = []
    for lo, end_exclusive in zip(boundaries, boundaries[1:]):
        active.difference_update(ends.get(lo, ()))
        active.update(starts.get(lo, ()))
        owners = [cands[i] for i in sorted(active, key=rank.__getitem__)]
        if not owners:
            continue
        # Keep the legacy scalar owner deterministic for older clients, while
        # domain_ids is the authoritative movement membership.
        s, di, d = owners[0]
        deduped.append(
            {
                "strand_id": s.id,
                "domain_index": di,
                "ovhg_id": d.overhang_id,
                "bp_lo": lo,
                "bp_hi": end_exclusive - 1,
                "domain_ids": [
                    {"strand_id": os.id, "domain_index": odi}
                    for os, odi, _ in owners
                ],
            }
        )
    # Residue poses are projected after the complete owner-aware axes exist.
    # Removing their ranges here would erase the segments before that projection
    # and would also cut a paired axis when only one strand moves.
    # Carve out flexible ssDNA bp ranges — no axis stick over a flexible segment.
    flex_bps = _flexible_bps_on_helix(design, h.id)
    if flex_bps:
        deduped = [
            sub for seg in deduped for sub in _split_segment_by_bps(seg, flex_bps)
        ]
    return deduped


def _cluster_moving_segment_keys(
    cluster: ClusterRigidTransform, design: "Design", domains_by_helix=None
) -> set:
    """Set of (strand_id, domain_index) tuples that move with *cluster*.

    A helix-level cluster (no domain_ids) moves every domain on every helix in
    helix_ids. A domain-level cluster moves the explicit domain_ids plus every
    domain on a fully-covered or unmentioned helix in helix_ids. A "bridge"
    helix is one with PARTIAL coverage — some of its domains in domain_ids and
    some not — and only the explicitly-listed domains on it move. Mirrors the
    corrected `buildClusterLookup` rule so backend rebuild and live-drag
    preview agree.
    """
    if cluster.base_ids:
        from backend.core.cluster_bases import base_key
        selected = {base_key(ref) for ref in cluster.base_ids}
        return {(s.id, i) for s in design.strands for i, d in enumerate(s.domains)
                if all((d.helix_id, bp, d.direction, 0) in selected
                       for bp in range(min(d.start_bp, d.end_bp), max(d.start_bp, d.end_bp) + 1))}
    if cluster.domain_ids:
        # The former fully-covered check re-added only keys already present.
        return {(dr.strand_id, dr.domain_index) for dr in cluster.domain_ids}
    helix_ids = set(cluster.helix_ids or ())
    if domains_by_helix is not None:
        return {(s.id, i) for hid in helix_ids
                for s, i, _ in domains_by_helix.get(hid, ())}
    keys = {(s.id, i) for s in design.strands for i, d in enumerate(s.domains)
            if d.helix_id in helix_ids}
    return keys


def _apply_clusters_to_seg_point(
    point: list[float],
    seg: dict,
    helix_id: str,
    clusters_with_keys: list[tuple],
    frames: dict | None = None,
    design=None,
) -> list[float]:
    """Apply each cluster's rigid transform to *point* if seg's domain key is in
    that cluster's moving set. Skips clusters whose helix_ids don't include
    helix_id (matches the frontend's helixSet check)."""
    p = np.array(point, dtype=float)
    seg_keys = {
        (d["strand_id"], d["domain_index"])
        for d in seg.get("domain_ids", [])
    } or {(seg["strand_id"], seg["domain_index"])}
    for cluster, moving_keys in clusters_with_keys:
        if helix_id not in (cluster.helix_ids or []):
            continue
        if design is not None:
            from backend.core.cluster_bases import claimed_elsewhere
            excluded = claimed_elsewhere(design, cluster)
            if all((helix_id, bp, direction, 0) in excluded
                   for bp in range(seg['bp_lo'], seg['bp_hi'] + 1)
                   for direction in (Direction.FORWARD, Direction.REVERSE)):
                continue
        if cluster.base_ids:
            selected = {(r.bp_index, r.direction) for r in cluster.base_ids
                        if r.helix_id == helix_id and r.copy_k == 0}
            if not all((bp, direction) in selected for bp in range(seg['bp_lo'], seg['bp_hi'] + 1)
                       for direction in (Direction.FORWARD, Direction.REVERSE)):
                continue
        elif seg_keys.isdisjoint(moving_keys):
            continue
        frame = frames.get(id(cluster)) if frames is not None else None
        if frame is None:
            frame = (_rot_from_quaternion(*cluster.rotation),
                     np.array(cluster.pivot, dtype=float), np.array(cluster.translation, dtype=float))
            if frames is not None:
                frames[id(cluster)] = frame
        R, pivot, trans = frame
        p = R @ (p - pivot) + pivot + trans
    return p.tolist()


def _straight_segment_axis(h):
    s, e = h.axis_start.to_array(), h.axis_end.to_array()
    aVec = e - s
    aLen = float(np.linalg.norm(aVec))
    return s, e, None if aLen < 1e-9 else aVec / aLen


def _seg_endpoints_straight(h: "Helix", seg: dict, axis=None) -> tuple[list[float], list[float]]:
    """Compute native straight endpoints, reusing only this helix's axis inputs."""
    s, e, aDir = _straight_segment_axis(h) if axis is None else axis
    if aDir is None:
        return s.tolist(), e.tolist()
    tS = (seg["bp_lo"] - h.bp_start) * BDNA_RISE_PER_BP
    tE = (seg["bp_hi"] - h.bp_start + 1) * BDNA_RISE_PER_BP
    return (s + aDir * tS).tolist(), (s + aDir * tE).tolist()


def _seg_endpoints_curve(
    samples_local: list[int],
    samples_world: list[list[float]],
    seg: dict,
    h: "Helix",
) -> tuple[list[float], list[float]]:
    """Interpolate segment endpoints along a sampled deformed centerline."""

    def _interp(global_bp: int) -> list[float]:
        local_bp = global_bp - h.bp_start
        if local_bp <= samples_local[0]:
            return list(samples_world[0])
        if local_bp >= samples_local[-1]:
            return list(samples_world[-1])
        for i in range(len(samples_local) - 1):
            a, b = samples_local[i], samples_local[i + 1]
            if a <= local_bp <= b:
                t = (local_bp - a) / max(1, b - a)
                wa, wb = samples_world[i], samples_world[i + 1]
                return [wa[k] + (wb[k] - wa[k]) * t for k in range(3)]
        return list(samples_world[-1])

    return _interp(seg["bp_lo"]), _interp(seg["bp_hi"] + 1)


def _apply_residue_poses_to_axes(design: "Design", axes: list[dict]) -> None:
    """Keep axis segments in the same world-space pose as their residues.

    Split at pose boundaries: moving half an ssDNA domain must not drag its
    other half. A duplex axis moves only when both occupied directions share
    the pose; an independently edited base does not move the duplex axis.
    """
    from scipy.spatial.transform import Rotation

    poses = {t.target_key(): (tuple(t.pivot), tuple(t.translation), tuple(t.rotation))
             for t in design.nucleotide_transforms if t.kind == "base" and t.copy_k == 0}
    if not poses:
        return
    helices = {h.id: h for h in design.helices}
    domains = {}
    for strand in design.strands:
        for dom in strand.domains:
            domains.setdefault(dom.helix_id, []).append(dom)
    affected = {key[1] for key in poses}
    for axis in axes:
        hid = axis["helix_id"]
        if hid not in affected:
            continue
        h = helices[hid]
        segments = []
        changed = False
        for seg in axis.get("segments", []):
            def pose_at(bp):
                directions = {d.direction for d in domains.get(hid, [])
                              if min(d.start_bp, d.end_bp) <= bp <= max(d.start_bp, d.end_bp)}
                occupied = {poses.get(("base", hid, bp, direction, 0)) for direction in directions}
                return occupied.pop() if len(occupied) == 1 else None

            runs = []
            for bp in range(seg["bp_lo"], seg["bp_hi"] + 1):
                pose = pose_at(bp)
                if runs and runs[-1][2] == pose:
                    runs[-1][1] = bp
                else:
                    runs.append([bp, bp, pose])
            source_samples = seg.get("samples", axis.get("samples"))
            for lo, hi, pose in runs:
                sub = {**seg, "bp_lo": lo, "bp_hi": hi}
                if len(runs) > 1:
                    # Interpolate in this segment's already transformed frame.
                    start, end = np.asarray(seg["start"]), np.asarray(seg["end"])
                    span = seg["bp_hi"] + 1 - seg["bp_lo"]
                    sub["start"] = (start + (end-start) * ((lo-seg["bp_lo"])/span)).tolist()
                    sub["end"] = (start + (end-start) * ((hi+1-seg["bp_lo"])/span)).tolist()
                    if source_samples and len(source_samples) > 2:
                        sample_bps = [bp - h.bp_start for bp in
                                      _sample_bp_list_for_axis(h, len(source_samples))]
                        sub["start"], sub["end"] = _seg_endpoints_curve(
                            sample_bps, source_samples, sub, h)
                if pose is not None:
                    pivot, translation, quaternion = pose
                    rotation = Rotation.from_quat(quaternion).as_matrix()
                    def project(point):
                        return (np.asarray(pivot) + rotation @ (np.asarray(point)-pivot) + translation).tolist()
                    sub["start"], sub["end"] = project(sub["start"]), project(sub["end"])
                    if source_samples:
                        sub["samples"] = [project(p) for p in source_samples]
                    changed = True
                segments.append(sub)
        if changed:
            axis["segments"] = segments
            axis["residue_transformed"] = True


def deformed_helix_axes(design: "Design", *, helix_ids: frozenset[str] | None = None) -> list[dict]:
    """Project native non-helical paths alongside the ordinary duplex axes."""
    from backend.core import bevel_geometry_cache
    identity = bevel_geometry_cache.design_key(design) if helix_ids is None else None
    cache_key = ('display-axes', identity) if identity is not None else None
    cached = bevel_geometry_cache.get(cache_key) if cache_key is not None else None
    if cached is not None:
        return cached
    axes = (_scope.selected_axes(design, _lattice_helix_axes)
            if _scope.scoped(design) else _lattice_helix_axes(design, helix_ids=helix_ids))
    if helix_ids is not None:
        axes = [entry for entry in axes if entry["helix_id"] in helix_ids]
    native = {h.id: h for h in design.helices if effective_helix_for_geometry(h, design).native_residues}
    for entry in axes:
        helix = native.get(entry["helix_id"])
        if helix is None:
            continue
        arrs = deformed_nucleotide_arrays(helix, design)
        points = {
            int(bp): p.tolist()
            for bp, direction, p in zip(arrs["bp_indices"], arrs["directions"], arrs["positions"])
            if direction == 0
        }
        samples = list(points.values())
        if not samples:
            continue
        entry.update(start=samples[0], end=samples[-1], samples=samples)
        for segment in entry.get("segments", []):
            segment["start"] = points.get(segment["bp_lo"], samples[0])
            segment["end"] = points.get(segment["bp_hi"], samples[-1])
    _apply_residue_poses_to_axes(design, axes)
    if cache_key is not None:
        bevel_geometry_cache.put(cache_key, axes)
    return axes


def _lattice_helix_axes(design: "Design", *, helix_ids: frozenset[str] | None = None) -> list[dict]:
    """
    Return deformed axis positions for each helix.

    Each element:
      { helix_id, start, end, samples,
        segments: [{strand_id, domain_index, ovhg_id, bp_lo, bp_hi, start, end}] }

    ``samples`` traces the helix centre-line at bp 0, STEP, 2*STEP, …, length_bp−1.
    For an undeformed design, samples=[start, end] (straight line).

    ``segments`` provides per-scaffold-domain axis stick endpoints already
    cluster-transformed per-segment, so the frontend can render an axis stick
    per domain and have partial-coverage clusters subdivide the helix axis.

    Linker virtual helices (`__lnk__…`) are intentionally omitted: their
    bridge nucs aren't in geometry (the helix is skipped in
    `_strand_nucleotide_info`), and the linker bridge is drawn by
    `overhang_link_arcs` as a synthesized duplex/bead-string rather than as
    a regular helix axis stick.
    """
    # One index per calculation, rather than a full domain scan for every helix.
    domains_by_helix = {}
    for strand in design.strands:
        for di, dom in enumerate(strand.domains):
            domains_by_helix.setdefault(dom.helix_id, []).append((strand, di, dom))

    # CHILD clusters (parent_cluster_id set) first, so a domain-level child's local pose
    # composes INSIDE its parent on the per-domain axis segments (T_parent(T_child(seg)))
    # — matching the bead composition in _apply_cluster_transforms_domain_aware.
    clusters_with_keys = (
        sorted(
            (
                (c, _cluster_moving_segment_keys(c, design, domains_by_helix))
                for c in design.cluster_transforms
            ),
            key=lambda ck: 0 if ck[0].parent_cluster_id else 1,
        )
        if design.cluster_transforms
        else []
    )

    # Reuse identical matrix inputs within this one projection, never across edits.
    segment_frames = {}
    real_helices = [h for h in design.helices if not h.id.startswith("__lnk__")
                   and (helix_ids is None or h.id in helix_ids)]

    if not design.deformations and not design.cluster_transforms:
        out: list[dict] = []
        for h in real_helices:
            s = h.axis_start.to_array().tolist()
            e = h.axis_end.to_array().tolist()
            straight_axis = _straight_segment_axis(h)
            seg_geoms = []
            for seg in _segments_for_helix(design, h, domains_by_helix.get(h.id, [])):
                ss, ee = _seg_endpoints_straight(h, seg, straight_axis)
                seg_geoms.append({**seg, "start": ss, "end": ee})
            out.append(
                {
                    "helix_id": h.id,
                    "start": s,
                    "end": e,
                    "samples": [s, e],
                    "segments": seg_geoms,
                }
            )
        return out

    if not design.deformations:
        axes: list[dict] = []
        for h in real_helices:
            clusters = _clusters_for_helix(design, h.id)
            s = h.axis_start.to_array().tolist()
            e = h.axis_end.to_array().tolist()
            samples = [s, e]
            if clusters:
                samples = [
                    _apply_cluster_transforms_to_point(pt, clusters, h, design)
                    for pt in samples
                ]
            straight_axis = _straight_segment_axis(h)
            seg_geoms = []
            for seg in _segments_for_helix(design, h, domains_by_helix.get(h.id, [])):
                ss, ee = _seg_endpoints_straight(h, seg, straight_axis)
                ss = _apply_clusters_to_seg_point(ss, seg, h.id, clusters_with_keys, segment_frames, design)
                ee = _apply_clusters_to_seg_point(ee, seg, h.id, clusters_with_keys, segment_frames, design)
                seg_geoms.append({**seg, "start": ss, "end": ee})
            axes.append(
                {
                    "helix_id": h.id,
                    "start": samples[0],
                    "end": samples[-1],
                    "samples": samples,
                    "segments": seg_geoms,
                }
            )
        return axes

    result: list[dict] = []
    frame_cache: dict = {}
    effective = {h.id: effective_helix_for_geometry(h, design) for h in design.helices}

    for h in real_helices:
        h = effective[h.id]
        clusters = _clusters_for_helix(design, h.id)

        if not _ops_affecting_helix(design, h.id):
            # No op covers this helix — use the straight axis, apply cluster
            # rigid transforms only. Skips the centroid-dependent frame math
            # that would otherwise translate this helix by a per-cluster
            # amount even though no deformation should affect it.
            s = h.axis_start.to_array().tolist()
            e = h.axis_end.to_array().tolist()
            samples = [s, e]
            if clusters:
                samples = [
                    _apply_cluster_transforms_to_point(pt, clusters, h, design)
                    for pt in samples
                ]
            straight_axis = _straight_segment_axis(h)
            seg_geoms = []
            for seg in _segments_for_helix(design, h, domains_by_helix.get(h.id, [])):
                ss, ee = _seg_endpoints_straight(h, seg, straight_axis)
                ss = _apply_clusters_to_seg_point(ss, seg, h.id, clusters_with_keys, segment_frames, design)
                ee = _apply_clusters_to_seg_point(ee, seg, h.id, clusters_with_keys, segment_frames, design)
                seg_geoms.append({**seg, "start": ss, "end": ee})
            result.append(
                {
                    "helix_id": h.id,
                    "start": samples[0],
                    "end": samples[-1],
                    "samples": samples,
                    "segments": seg_geoms,
                }
            )
            continue

        arm_helices = [
            effective[h2.id] for h2 in _arm_helices_for(design, h.id)
        ]
        cluster = _arm_filter_cluster(clusters)
        if cluster:
            cluster_ids = set(cluster.helix_ids)
            filtered = [h2 for h2 in arm_helices if h2.id in cluster_ids]
            if filtered:
                arm_helices = filtered
        centroid_0, tangent_0 = _bundle_centroid_and_tangent(arm_helices)

        h_start = h.axis_start.to_array()
        cs_raw = h_start - centroid_0
        cs_offset = cs_raw - np.dot(cs_raw, tangent_0) * tangent_0

        sample_local: list[int] = list(range(0, h.length_bp, _AXIS_SAMPLE_STEP))
        if not sample_local or sample_local[-1] != h.length_bp - 1:
            sample_local.append(h.length_bp - 1)

        # _frame_at_bp expects ARM-local bp (0 = arm.axis_start at bp = arm_min_bp_start).
        # ``local_bp`` from sample_local is HELIX-local; convert by adding
        # (h.bp_start − arm_min_bp_start). Forgetting this offset rendered the
        # helix axis lines at the wrong Z whenever a helix had bp_start ≠
        # arm_min_bp_start (e.g. routing-adjusted short helices that begin
        # mid-bundle, like Ultimate Polymer Hinge's cluster 3 with bp_starts
        # 114/123/129/135) — the axis appeared "some distance away" from the
        # correctly-positioned nucleotides.
        arm_min_bp = min(h2.bp_start for h2 in arm_helices)
        bp_offset = h.bp_start - arm_min_bp

        arm_ids = {h2.id for h2 in arm_helices}
        arm_ops = [op for op in design.deformations
                   if not op.affected_helix_ids or arm_ids.intersection(op.affected_helix_ids)]
        sweep = next((op for op in arm_ops if isinstance(op.params, SweepParams)), None)
        if sweep is not None:
            arm_ops = [op for op in arm_ops if op.id not in sweep.params.preceding_op_ids]
        if len(arm_ops) == 1 and arm_ops[0] is sweep and sweep.params.bp_positions_nm is not None:
            # Indexed native paths already own every station. Transport all display
            # samples together instead of rebuilding their full Slerp table per bp.
            from backend.core.sweep_path import sweep_frames
            spines, frames, _ = sweep_frames(sweep, np.asarray(sample_local) + bp_offset,
                arm_min_bp, centroid_0, tangent_0)
            samples_pre = (spines + np.einsum("nij,j->ni", frames, cs_offset)).tolist()
        else:
            samples_pre = []
            arm_key = tuple(h2.id for h2 in arm_helices)
            for local_bp in sample_local:
                # Every helix of an arm samples the same bundle frames; compute
                # each (arm, bp) frame once per call (pure; read-only reuse).
                key = (arm_key, local_bp + bp_offset)
                frame = frame_cache.get(key)
                if frame is None:
                    frame = frame_cache[key] = _frame_at_bp(design, local_bp + bp_offset, arm_helices)
                spine_p, R_p, _ = frame
                samples_pre.append((spine_p + R_p @ cs_offset).tolist())
        # Per-segment endpoints: interpolate the pre-cluster centerline at the
        # segment's bp boundaries, then apply each cluster only to the segments
        # that move with it.
        seg_geoms = []
        for seg in _segments_for_helix(design, h, domains_by_helix.get(h.id, [])):
            ss, ee = _seg_endpoints_curve(sample_local, samples_pre, seg, h)
            ss = _apply_clusters_to_seg_point(ss, seg, h.id, clusters_with_keys, segment_frames, design)
            ee = _apply_clusters_to_seg_point(ee, seg, h.id, clusters_with_keys, segment_frames, design)
            seg_geoms.append({**seg, "start": ss, "end": ee})
        samples = (
            [
                _apply_cluster_transforms_to_point(pt, clusters, h, design)
                for pt in samples_pre
            ]
            if clusters
            else samples_pre
        )
        result.append(
            {
                "helix_id": h.id,
                "start": samples[0],
                "end": samples[-1],
                "samples": samples,
                "segments": seg_geoms,
            }
        )

    return result


def deformed_frame_at_bp(
    design: "Design",
    source_bp: int,
    ref_helix_id: str | None = None,
) -> dict:
    """
    Return the deformed cross-section frame at *source_bp*.

    When *ref_helix_id* is given the arm containing that helix is used;
    otherwise all helices are used.

    Returns a dict with:
      grid_origin  : [x,y,z] — world position of honeycomb (lx=0, ly=0)
      axis_dir     : [x,y,z] — unit tangent at source_bp
      frame_right  : [x,y,z] — unit vector for +lx (col direction)
      frame_up     : [x,y,z] — unit vector for +ly (row direction)

    To place a honeycomb cell at lattice coordinates (lx, ly):
      world_pos = grid_origin
                  + frame_right * (lx * HONEYCOMB_COL_PITCH)
                  + frame_up    * (ly * HONEYCOMB_ROW_PITCH)
    """
    arm = (
        _arm_helices_for(design, ref_helix_id) if ref_helix_id else list(design.helices)
    )
    centroid_0, tangent_0 = _bundle_centroid_and_tangent(arm)

    spine_p, R_p, tangent = _frame_at_bp(design, source_bp, arm)

    # The grid origin is the world point corresponding to honeycomb (lx=0, ly=0).
    # In the undeformed frame: (lx=0, ly=0) → world position = centroid_0.
    # The cross-section offset from centroid to (0,0) is:
    #   cs_raw_00    = -centroid_0   (if helix axes originate from world origin; but
    #                                  generally it's 0 − centroid = -centroid_0 for
    #                                  the "zero-lattice-cell" helix)
    # We need the component perpendicular to the original tangent:
    #   cs_offset_00 = cs_raw_00 − dot(cs_raw_00, tangent_0) * tangent_0
    # Then the deformed grid origin is:
    #   grid_origin  = spine_p + R_p @ cs_offset_00
    #
    # For the common case where the bundle centroid IS the (0,0) honeycomb point
    # (no offset), cs_offset_00 = 0, grid_origin = spine_p.  In practice the
    # centroid will differ from (0,0) only when lattice cells are not symmetric
    # around the origin; both cases are handled correctly here.
    cs_raw_00 = np.zeros(3) - centroid_0
    cs_offset_00 = cs_raw_00 - np.dot(cs_raw_00, tangent_0) * tangent_0
    grid_origin = spine_p + R_p @ cs_offset_00

    initial_right, initial_up = _initial_cross_section_frame(tangent_0)

    axis_dir = tangent
    frame_right = R_p @ initial_right
    frame_up = R_p @ initial_up

    # Apply cluster rigid transform when the reference helix belongs to a cluster.
    if ref_helix_id is not None:
        cluster = _cluster_for_helix(design, ref_helix_id)
        if cluster is not None:
            R_c = _rot_from_quaternion(*cluster.rotation)
            piv_c = np.array(cluster.pivot, dtype=float)
            tr_c = np.array(cluster.translation, dtype=float)
            grid_origin = R_c @ (grid_origin - piv_c) + piv_c + tr_c
            axis_dir = R_c @ axis_dir
            frame_right = R_c @ frame_right
            frame_up = R_c @ frame_up

    return {
        "grid_origin": grid_origin.tolist(),
        "axis_dir": axis_dir.tolist(),
        "frame_right": frame_right.tolist(),
        "frame_up": frame_up.tolist(),
    }


def compute_bend_centers(design: "Design") -> list[dict]:
    """Return one connector record per bend op, located at its center of curvature.

    Each entry is design-local frame and shaped like a blunt-end connector:
      {label, position [x,y,z], normal [x,y,z], cluster_id, bend_index, radius_nm}

    The normal is the bend axis (the axis of curvature — perpendicular to the
    bend plane), matching the binormal sign used by ``_omega_world_for`` so the
    axis is consistent with the on-screen bend orientation.

    Used by the assembly editor's Define-Mate flow to expose bend centers as
    pickable connectors, mirroring CAD "mate two arcs by their circle centers".
    """
    results: list[dict] = []
    for bend_index, op in enumerate(design.deformations):
        if not isinstance(op.params, BendParams):
            continue
        kappa_rad_per_bp = math.radians(op.params.curvature_deg_per_bp)
        if abs(kappa_rad_per_bp) < 1e-9:
            continue  # degenerate — infinite radius, no well-defined center

        ref_helix_id = (
            op.affected_helix_ids[0]
            if op.affected_helix_ids
            else (design.helices[0].id if design.helices else None)
        )
        if ref_helix_id is None:
            continue
        arm = _arm_helices_for(design, ref_helix_id)
        if not arm:
            continue
        arm_bp_start = min(h.bp_start for h in arm)

        # Anchor the bend center at the effective start of the curvature (the
        # auto-extended plane_a*), not the user's typed plane_a — the center is
        # geometrically defined by where curvature begins.
        eff_plane_a, _eff_plane_b = _effective_bend_window(op, arm)
        target_bp = eff_plane_a - arm_bp_start
        spine_p1, R_p1, tangent_p1 = _frame_at_bp(design, target_bp, arm)

        # Radius of curvature R_b = 1 / κ (in nm), signed by κ's sign.
        R_b = BDNA_RISE_PER_BP / kappa_rad_per_bp

        phi = math.radians(op.params.direction_deg)
        local_dir = np.array([math.cos(phi), math.sin(phi), 0.0])
        world_dir = R_p1 @ local_dir
        world_dir = world_dir - np.dot(world_dir, tangent_p1) * tangent_p1
        wd = np.linalg.norm(world_dir)
        if wd < 1e-9:
            continue
        world_dir /= wd

        binormal = np.cross(tangent_p1, world_dir)
        bn = np.linalg.norm(binormal)
        if bn < 1e-9:
            continue
        binormal /= bn

        center = spine_p1 + R_b * world_dir

        cluster = _cluster_for_helix(design, ref_helix_id)
        if cluster is not None:
            R_c = _rot_from_quaternion(*cluster.rotation)
            piv_c = np.array(cluster.pivot, dtype=float)
            tr_c = np.array(cluster.translation, dtype=float)
            center = R_c @ (center - piv_c) + piv_c + tr_c
            binormal = R_c @ binormal

        results.append(
            {
                "label": f"bend_{bend_index}_center",
                "position": center.tolist(),
                "normal": binormal.tolist(),
                "cluster_id": cluster.id if cluster is not None else None,
                "bend_index": bend_index,
                "radius_nm": abs(R_b),
            }
        )
    return results


def helices_crossing_planes(
    design: "Design", plane_a_bp: int, plane_b_bp: int
) -> list[str]:
    """Return IDs of helices whose GLOBAL bp range OVERLAPS the bend window [lo, hi].

    plane_a_bp / plane_b_bp are GLOBAL bp indices (invariant under helix extension).
    A helix covers global range [h.bp_start, h.bp_start + h.length_bp − 1].

    A helix is affected if its span overlaps the window at all — NOT only when it
    covers both planes.  A short helix (e.g. a "tooth" that ends mid-window, or one
    that starts mid-window) then bends along the same constant-curvature arc as the
    full-length helices over the bp range it actually occupies, and simply
    terminates partway along the arc.  The bend math is bp-parameterized
    (``arc_bp = min(target_bp, local_b) − local_a`` in ``_frame_at_bp``), so a
    partially-spanning helix is handled correctly once it is included here.  The
    old "must cover both planes" test silently dropped such helices, leaving them
    straight while the rest of the bundle bent.
    """
    lo, hi = min(plane_a_bp, plane_b_bp), max(plane_a_bp, plane_b_bp)
    return [
        h.id
        for h in design.helices
        if h.bp_start <= hi and h.bp_start + h.length_bp - 1 >= lo
    ]


def parse_deformation_params(op_type: str, params_dict: dict):
    """Validate a raw deformation ``params`` dict into TwistParams | BendParams.

    Raises ``ValueError`` for an unknown ``op_type`` (the api layer translates
    this to a 400). The ``kind`` discriminator key, if present, is stripped
    before construction.
    """
    if op_type == "twist":
        return TwistParams(**{k: v for k, v in params_dict.items() if k != "kind"})
    elif op_type == "bend":
        return BendParams(**{k: v for k, v in params_dict.items() if k != "kind"})
    raise ValueError(f"Unknown deformation type {op_type!r}")


def resolve_cluster_scope(
    design: "Design", cluster_ids: list[str], helix_ids: list[str]
) -> dict:
    """Filter *helix_ids* to the union of the named clusters' helix_ids.

    Drops cluster ids that don't exist in the design. Returns
    ``{"cluster_ids": [...], "helix_ids": [...]}``. When the resolved cluster
    list is empty (none provided, or all missing), helix_ids is returned
    unchanged — the deformation is unscoped.
    """
    by_id = {c.id: c for c in design.cluster_transforms}
    resolved = [cid for cid in (cluster_ids or []) if cid in by_id]
    if not resolved:
        return {"cluster_ids": [], "helix_ids": helix_ids}
    allowed: set[str] = set()
    for cid in resolved:
        allowed.update(by_id[cid].helix_ids)
    return {
        "cluster_ids": resolved,
        "helix_ids": [h for h in helix_ids if h in allowed],
    }
