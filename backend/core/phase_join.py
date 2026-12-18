"""Phase-Aware Join. Register two compatible footprints in a T-bar."""

from dataclasses import dataclass
from typing import Literal
from backend.core.phase_join_hex import HexSection, lane_keys
from backend.core import phase_join_azimuth

import numpy as np
from backend.core.phase_join_angle import Beam
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from scipy.spatial.transform import Rotation

from backend.core.lattice import helix_canonical_axis
from backend.core.models import ClusterRigidTransform, Helix, LatticeType
from backend.core.phase_miter import PITCH, RISE


class PhaseJoinRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    method: Literal["phase_join"]
    fixed_cluster_id: str
    moving_cluster_id: str
    side_face: str = Field(pattern=r"^(row[-+]|column[-+]|hc-(?:[0-9]|1[01]))$")
    end_face: Literal["start", "end"]
    attachment_bp: StrictInt
    corner_depth: StrictInt | float = Field(ge=0, multiple_of=0.5)
    quarter_turns: StrictInt | None = Field(default=None, ge=0, le=3)
    shallow_departure: bool = Field(default=False, exclude_if=lambda v: not v)
    intersection_angle_deg: StrictInt | float = Field(ge=5, le=175)
    azimuth_deg: float = Field(
        default=0.0, allow_inf_nan=False, ge=-180, le=180, exclude_if=lambda v: v == 0
    )
    expected_design_id: str
    expected_revision: StrictInt
    # A transient drag is never an authoring parameter or an Apply credential.
    drag_preview: bool = Field(default=False, exclude=True)
    preview_token: str | None = Field(default=None, max_length=128)


@dataclass
class Registration:
    host: ClusterRigidTransform
    stem: ClusterRigidTransform
    stem_sign: int
    pairs: list[tuple[Helix, Helix, int, int, int]]
    normal: np.ndarray
    lateral: np.ndarray
    hinge: np.ndarray
    rotation: np.ndarray
    center: np.ndarray
    roll: int
    length: int
    stem_length: int
    depth: int | float
    core: dict[tuple[int, int], Helix]
    through: dict[int, Helix]
    pivot: int
    setback: int
    span: int
    width: int
    shift: float
    beam: Beam
    curve: object | None = None
    station_offset_nm: float = 0.0
    azimuth: float = 0.0
    retry: bool = False
    hex_section: HexSection | None = None
    blocked: dict | None = None
    compact: bool = False
    # Search flags are transient. Only the resulting transfers, rotations
    # and optional residual routing choices are needed for replay.
    expand_ports: bool = False
    recut: dict | None = None
    extend_closure: bool = False
    return_sites: tuple[tuple[int, int], ...] = ()
    minimax: bool = False
    # Continuous shift in the rotated bend frame, separate from the
    # discrete registration on the selected lattice face.
    lateral_offset_nm: float = 0.0


def _section(design, cluster, by_id):
    from backend.core.cluster_join import _scope_reason

    reason = _scope_reason(design, cluster)
    if reason:
        raise ValueError(reason)
    axes = [by_id.get(key) for key in cluster.helix_ids]
    if not axes or any(h is None or h.grid_pos is None for h in axes):
        raise ValueError("Both clusters need occupied lattice sites.")
    for h in axes:
        x, y, phase, twist = helix_canonical_axis(h, design.lattice_type)
        if (
            h.length_bp != axes[0].length_bp
            or h.bp_start
            or h.phase_miter
            or h.loop_skips
            or h.native_source
            or h.native_residues
            or not h.direction
            or (h.direction.value == "REVERSE") != bool(sum(h.grid_pos) % 2)
            or not np.allclose(
                [
                    h.axis_start.x,
                    h.axis_start.y,
                    h.axis_start.z,
                    h.axis_end.x,
                    h.axis_end.y,
                    h.axis_end.z,
                    h.phase_offset,
                    h.twist_per_bp_rad,
                ],
                [x, y, 0, x, y, h.length_bp * RISE, phase, twist],
                rtol=0,
                atol=1e-9,
            )
        ):
            raise ValueError(
                "Use straight, equal-length native axes from bp 0 without loops or skips."
            )
    grid = np.array([h.grid_pos[::-1] for h in axes])
    if len(np.unique(grid, axis=0)) != len(axes):
        raise ValueError("Two helices occupy the same lattice site.")
    center = (grid.min(0) + grid.max(0)) / 2
    return (
        axes,
        np.column_stack((grid - center, np.zeros(len(axes)))),
        np.r_[center * PITCH, 0],
    )


def registration(
    design, body, *, lateral_layer=None, lateral_nm=None, curve_anchors=None
):
    local = None
    if design.deformations and len(design.cluster_transforms) > 2:
        from backend.core.phase_join_repeat import basis

        local = design = basis(design, body)
    plan = _face_registration(
        design, body, lateral_layer=lateral_layer, lateral_nm=lateral_nm
    )
    if design.deformations:
        from backend.core.phase_join_curve import register

        return register(design, body, plan, curve_anchors, local=local)
    if body.shallow_departure:
        raise ValueError("Shallow departure requires a bent crossbar.")
    if body.azimuth_deg:
        return phase_join_azimuth.turn(plan, body.azimuth_deg)
    return plan


def _face_registration(design, body, *, lateral_layer=None, lateral_nm=None):
    if (
        design.lattice_type not in (LatticeType.SQUARE, LatticeType.HONEYCOMB)
        or len(design.cluster_transforms) != 2
        or body.fixed_cluster_id == body.moving_cluster_id
    ):
        raise ValueError("Choose two distinct lattice bundles.")
    clusters = {c.id: c for c in design.cluster_transforms}
    if not {body.fixed_cluster_id, body.moving_cluster_id} <= clusters.keys():
        raise ValueError("The selected clusters changed. Select both bundles again.")
    host, stem = clusters[body.fixed_cluster_id], clusters[body.moving_cluster_id]
    if (
        set(host.helix_ids) & set(stem.helix_ids)
        or any(c.domain_ids or c.base_ids or c.parent_cluster_id for c in [host, stem])
        or any(
            getattr(design, field)
            for field in (
                "atomistic_reference",
                "dimensions",
                "cluster_joints",
                "cluster_join_constraints",
                "nucleotide_transforms",
                "overhangs",
                "overhang_connections",
                "overhang_bindings",
                "duplexes",
                "flexible_connections",
                "flexible_segment_marks",
                "protein_attachments",
                "nanoparticles",
                "extensions",
                "staple_groups",
                "photoproduct_junctions",
                "crossovers",
                "crossover_constraints",
                "forced_ligations",
            )
        )
    ):
        raise ValueError(
            "Phase-Aware Join needs two independent bundles without pre-existing connections."
        )
    by_id = {h.id: h for h in design.helices}
    axes, hxy, hc = _section(design, host, by_id)
    ends, sxy, sc = _section(design, stem, by_id)
    if set(by_id) != set(host.helix_ids + stem.helix_ids):
        raise ValueError("Select exactly two complete lattice bundles.")
    tracks = {}
    for strand in design.strands:
        if (
            strand.is_reference
            or strand.sequence
            or strand.loops
            or len(strand.domains) != 1
            or strand.strand_type.value not in ("scaffold", "staple")
        ):
            raise ValueError(
                "Use unassigned, unrouted bundles with adjacent ligation off."
            )
        dom = strand.domains[0]
        h = by_id.get(dom.helix_id)
        if (
            not h
            or dom.overhang_id
            or dom.binds_overhang_id
            or (dom.direction == h.direction) != strand.is_scaffold
            or (dom.start_bp, dom.end_bp)
            != (
                (0, h.length_bp - 1)
                if dom.direction.value == "FORWARD"
                else (h.length_bp - 1, 0)
            )
        ):
            raise ValueError(
                "Each helix needs full-length antiparallel scaffold and staple strands."
            )
        tracks[h.id, strand.is_scaffold] = strand
    if len(tracks) != 2 * len(by_id) or len(design.strands) != len(tracks):
        raise ValueError("Each helix needs one scaffold and one staple.")
    length = axes[0].length_bp
    if (
        min(body.attachment_bp, length - 1 - body.attachment_bp) < 24
        or ends[0].length_bp < 33
    ):
        raise ValueError(
            "Insufficient length at this attachment. Keep 24 bp per arm and a stem of at least 33 bp."
        )

    if design.lattice_type == LatticeType.HONEYCOMB:
        if body.corner_depth == 0:
            raise ValueError("Zero depth requires a square lattice.")
        from backend.core.phase_join_hex import register

        return register(host, stem, axes, ends, body, lateral_nm=lateral_nm)
    if type(body.corner_depth) is not int or body.side_face.startswith("hc-"):
        raise ValueError("Select a square side and a whole depth.")
    # Work in the native crossbar frame. The entire construction follows the
    # crossbar's rigid pose, independent of the stem's old position.
    z = np.array([0, 0, 1])
    normal = (
        np.array([0, 1, 0]) if body.side_face.startswith("row") else np.array([1, 0, 0])
    )
    if body.side_face.endswith("-"):
        normal = -normal
    lateral = np.cross(normal, z)
    d = body.corner_depth
    sign = 1 if body.end_face == "start" else -1
    from backend.core.phase_join_sections import register_sections

    rotation, roll, offset, shift, span, width, pairs, core, through = (
        register_sections(
            axes,
            hxy,
            ends,
            sxy,
            normal,
            lateral,
            sign,
            d,
            body.quarter_turns,
            lateral_layer=lateral_layer,
            full_depth=bool(design.deformations),
        )
    )
    hinge = (
        hc + PITCH * (offset * normal + shift * lateral) + body.attachment_bp * RISE * z
    )
    beam = Beam.at(body.intersection_angle_deg, span, d)
    if beam.angle != 90:
        hinge = hinge - z * beam.shift(beam.inset)
        rotation = beam.tilt(lateral) @ rotation
    pivot = STEM_ALLOWANCE + abs(beam.flank(1).stem)
    if core and d:
        from backend.core.phase_join_routing import stem_turns

        first = 0 if sign == 1 else ends[0].length_bp - 1
        turns = stem_turns(core, sign, first + sign * pivot, beam=beam, span=span)
        if beam.angle == 90:
            pivot = min(abs(t.bp - first) for t in turns) - 1
    # Host root stations depend on the projected stem span, independently
    # of the crossbar's thickness along the selected normal.
    setback = round(((span + 1) / 2 - d) * PITCH / RISE)
    return Registration(
        host,
        stem,
        sign,
        pairs,
        normal,
        lateral,
        hinge,
        rotation,
        sc,
        90 * roll,
        length,
        ends[0].length_bp,
        d,
        core,
        through,
        pivot,
        setback,
        span,
        width,
        shift,
        beam,
    )


# Leave stock on the stem for the nearest legal turn and phase-dependent cuts.
STEM_ALLOWANCE = 8
FORWARD = np.array([0, 0, 1])


def stem_pivot(plan):
    return plan.pivot if plan.stem_sign == 1 else plan.stem_length - 1 - plan.pivot


def placements(plan, bp):
    from backend.core.phase_join_fit import solve
    from backend.core.phase_join_sections import HostArmTooShort

    if plan.azimuth or plan.hex_section:
        return phase_join_azimuth.placements(plan, bp)
    records = []
    # The native projection kernel performs the complementary turn. Supply
    # the unbent stem basis so the oblique tilt is applied exactly once.
    nominal = plan.beam.tilt(plan.lateral).T @ plan.rotation
    for side in (1, -1):
        flank = plan.beam.flank(side)
        pivot = plan.pivot + flank.stem
        available = (bp if side == 1 else plan.length - 1 - bp) - flank.host - 1
        if available < 1:
            raise HostArmTooShort(
                "Insufficient arm length for the selected beam angle."
            )
        if plan.stem_length - 2 - pivot < 1:
            raise ValueError("Insufficient arm length for the selected beam angle.")
        hframe = np.column_stack((side * plan.lateral, plan.normal, side * FORWARD))
        sframe = nominal.T @ np.column_stack(
            (side * plan.lateral, -side * FORWARD, plan.normal)
        )
        records.extend(
            solve(
                side,
                bp - side * flank.host,
                stem_pivot(plan) + plan.stem_sign * flank.stem,
                plan.stem_sign,
                hframe,
                sframe,
                [available, plan.stem_length - 2 - pivot, pivot],
                plan.depth,
                flank=flank,
                blocked=plan.blocked,
                compact=plan.compact,
                expand_ports=plan.expand_ports,
                recut=plan.recut,
                retry=plan.retry,
            )
        )
    return records


def _pose(plan):
    host = plan.curve.pose if plan.curve else plan.host
    rotation = Rotation.from_quat(host.rotation).as_matrix()
    target = (
        (plan.hinge - host.pivot) @ rotation.T
        + host.pivot
        + np.asarray(host.translation)
    )
    origin = plan.center + stem_pivot(plan) * RISE * FORWARD
    matrix = rotation @ plan.rotation
    stem = plan.stem.model_copy(
        update=dict(
            pivot=origin.tolist(),
            translation=(target - origin).tolist(),
            rotation=Rotation.from_matrix(matrix).as_quat().tolist(),
        )
    )
    delta = np.eye(4)
    delta[:3, :3] = matrix @ Rotation.from_quat(plan.stem.rotation).as_matrix().T
    prior_pivot = np.asarray(plan.stem.pivot)
    delta[:3, 3] = (
        target
        - matrix @ (origin - prior_pivot)
        - delta[:3, :3] @ (prior_pivot + plan.stem.translation)
    )
    return stem, delta.T.ravel().tolist()


def _piece(h, hid, step, root, tail, lane):
    far = 0 if step == 1 else h.length_bp - 1
    lo, hi = sorted([far, root + step * tail])
    if not 0 <= lo <= root <= hi < h.length_bp or root == far:
        raise ValueError("Insufficient length for the recorded phase-aware cuts.")
    return h.model_copy(
        update=dict(
            id=hid,
            bp_start=lo,
            length_bp=hi - lo + 1,
            phase_miter=lane,
            phase_offset=h.phase_offset + lo * h.twist_per_bp_rad,
            axis_start=h.axis_start.model_copy(update={"z": lo * RISE}),
            axis_end=h.axis_end.model_copy(update={"z": (hi + 1) * RISE}),
        )
    )


def _check_attachment(plan, pairs):
    """Independently close both directions in the fixed frame on every replay."""
    from backend.core.phase_join_fit import paired_sites
    from backend.core.phase_miter import table, _unit
    from backend.core.phase_miter_fit import virtual

    from backend.core import phase_miter_honeycomb

    bank = phase_miter_honeycomb.table() if plan.hex_section else table()
    sites = paired_sites([h for pair in pairs for h in pair])

    def transform(h, points):
        if h.phase_miter.moving:
            return (
                points - plan.center - stem_pivot(plan) * RISE * FORWARD
            ) @ plan.rotation.T + plan.hinge
        if plan.curve:
            return plan.curve.at(h.phase_miter.paired.root_bp, points)
        return points

    last = []
    targets = []
    for pair in pairs:
        for h, other in [pair, pair[::-1]]:
            spec = h.phase_miter
            port = spec.paired
            role = spec.transfer.donor % 2 ^ int(spec.moving)
            n = len(spec.transfer.staple if role else spec.transfer.scaffold)
            key = (
                h.id,
                port.root_bp + port.step * n,
                "FORWARD" if port.step == 1 else "REVERSE",
            )
            last.append(transform(h, sites[key][0]))
            dst = other.phase_miter.paired
            p = sum(other.grid_pos) % 2
            base = bank.master[
                p, int(dst.step == 1), dst.root_bp % bank.master.shape[2], 0
            ]
            targets.append(
                transform(
                    other,
                    base + [other.axis_start.x, other.axis_start.y, dst.root_bp * RISE],
                )
            )
    last = np.array(last)
    targets = np.array(targets)
    goal = virtual(targets)
    cosine = (_unit(last[:, 7] - last[:, 8]) * _unit(targets[:, 0] - goal)).sum(1)
    if not (
        np.all(np.linalg.norm(last[:, 8] - goal, axis=1) < 1e-8)
        and np.all(abs(cosine - table().cosine) < 1e-8)
    ):
        raise ValueError("A paired miter fails its chemical attachment check.")


def _original_axes(design, pairs):
    """The fixed domains flank a gap on one axis, with no bond across it."""
    fixed = {}
    updated = {}
    for arm, stem in pairs:
        ports = fixed.setdefault(arm.id, {})
        lane = arm.phase_miter
        ports[lane.paired.step] = lane
        updated[stem.id] = stem
    for axis in design.helices:
        if axis.id not in fixed:
            continue
        ports = fixed[axis.id]
        if set(ports) != {-1, 1}:
            raise ValueError("Incomplete crossbar port pair.")
        left, right = ports[1], ports[-1]
        # Each strand has its own tail on one side. Never put two bases
        # on the same (helix, direction, bp), or fill the cut between them.
        for lane in (left, right):
            fit = lane.transfer
            tail = fit.staple if fit.donor % 2 else fit.scaffold
            if left.paired.root_bp + len(tail) >= right.paired.root_bp:
                raise ValueError("The two crossbar arms overlap at this attachment.")
        updated[axis.id] = axis.model_copy(
            update=dict(phase_miter=left, phase_miter_right=right)
        )
    return [updated.get(h.id, h) for h in design.helices]


def construct(
    design, body, seed, records, plan=None, *, rotations=None, split_crossbar=False
):
    """Join the paired flanks and route the straight core without cutting through scaffolds."""
    from uuid import uuid5, NAMESPACE_URL
    from backend.core.models import PhaseMiterLane, PhaseJoinPort
    from backend.core.phase_miter import reference_bp
    from backend.core.backbone_continuations import backbone_continuation_edges

    plan = plan or registration(design, body)
    if plan.curve and plan.curve.local is not None and design is not plan.curve.local:
        from backend.core.phase_join_repeat import compose

        fitted, report = construct(plan.curve.local, body, seed, records, plan)
        return compose(design, fitted, plan, seed, body.attachment_bp), report
    hx = plan.hex_section
    expected = (
        len(plan.pairs)
        if plan.azimuth
        else (len(lane_keys(hx)) if hx else 4 * plan.depth)
    )
    if plan.curve:
        expected = len(plan.curve.ports)
    if len(records) != expected:
        raise ValueError("Incomplete paired transfers for the selected Join.")
    if any(f.direction_deg for f in records):
        raise ValueError("Unexpected independent rotation on a paired T.")
    stem, delta = _pose(plan)
    tracks = {
        (s.domains[0].helix_id, int(not s.is_scaffold)): s for s in design.strands
    }
    changed = set()
    added = {}
    helices = []
    strands = []
    pairs = []
    cuts = []
    bridges = []
    bp = body.attachment_bp
    for (h, s, side, depth, w), parity, port in phase_join_azimuth.ports(
        plan, bp, records
    ):
        fit = records[port.slot]
        if fit.donor % 2 != parity:
            raise ValueError("Miter donor polarity mismatch.")
        identity = uuid5(NAMESPACE_URL, f"phase-join/{seed}/{h.id}/{s.id}")
        host_id = h.id
        if split_crossbar and side < 0:
            # Preserve the generated IDs for pre-existing feature histories.
            host_id = str(uuid5(identity, "arm"))
            added[host_id] = h.id
        changed.update([h.id, s.id])
        flank = port.flank
        roots = (
            bp - side * (flank.host + fit.fixed),
            stem_pivot(plan) + plan.stem_sign * (flank.stem + fit.moving),
        )
        steps = (side, -plan.stem_sign)
        counts = (len(fit.scaffold), len(fit.staple))
        ports = []
        for role in (0, 1):
            d = role ^ parity
            parts = []
            for i, (axis, hid) in enumerate(((h, host_id), (s, s.id))):
                far = 0 if steps[i] == 1 else axis.length_bp - 1
                tip = roots[i] + (steps[i] * counts[role] if i == d else 0)
                start, end = (far, tip) if i == d else (tip, far)
                original = tracks[axis.id, role].domains[0]
                if (end > start) != (original.direction.value == "FORWARD"):
                    raise ValueError("Invalid terminal span or strand polarity.")
                parts.append(
                    original.model_copy(
                        update=dict(helix_id=hid, start_bp=start, end_bp=end)
                    )
                )
            if d:
                parts.reverse()
            ports.append((parts[0].end_bp, parts[1].start_bp))
            owner = tracks[h.id if side == 1 else s.id, role]
            strands.append(
                owner.model_copy(update=dict(domains=parts, routing_seed=[]))
            )
            bridges.append(
                dict(
                    role="corner",
                    strand_kind="staple" if role else "scaffold",
                    extra_bases=counts[role],
                    side="left" if side == 1 else "right",
                    from_helix_id=parts[0].helix_id,
                    to_helix_id=parts[1].helix_id,
                )
            )
        for i, (axis, hid) in enumerate(((h, host_id), (s, s.id))):
            lane = PhaseMiterLane(
                version=3 if hx else 1,
                angle_deg=90 if flank.angle == 90 else flank.angle,
                assignment="TT",
                position_bp=reference_bp(bp, honeycomb=bool(hx)),
                lane=depth * plan.width + w,
                moving=bool(i),
                transfer=fit,
                scaffold_join=ports[0],
                staple_join=ports[1],
                paired=PhaseJoinPort(
                    pair=identity.hex,
                    root_bp=roots[i],
                    step=steps[i],
                    width=plan.width,
                    curved_root=bool(plan.curve and not i),
                ),
            )
            helices.append(
                _piece(axis, hid, steps[i], roots[i], counts[parity ^ i], lane)
            )
        pairs.append(helices[-2:])
        cuts.append(
            dict(
                host_helix_id=h.id,
                host_bp=roots[0],
                **(
                    dict(
                        angle_deg=flank.angle,
                        departure_deg=min(flank.angle, 180 - flank.angle),
                        layer=depth,
                        side=side,
                        relative_curvature_nm_inv=plan.curve.curvature[side, depth],
                    )
                    if plan.curve
                    else {}
                ),
                shaft_helix_id=s.id,
                shaft_bp=roots[1],
            )
        )
    _check_attachment(plan, pairs)
    host = plan.host.model_copy(
        update={"helix_ids": [*plan.host.helix_ids, *sorted(added)]}
    )
    result = design.model_copy(
        update=dict(
            helices=(
                [h for h in design.helices if h.id not in changed] + helices
                if split_crossbar
                else _original_axes(design, pairs)
            ),
            strands=[s for s in design.strands if s.domains[0].helix_id not in changed]
            + strands,
            cluster_transforms=[
                host if c.id == host.id else stem for c in design.cluster_transforms
            ],
        )
    )
    if len(backbone_continuation_edges(result)) != 2 * len(plan.pairs):
        raise ValueError("Incomplete paired scaffold or staple joins.")
    if plan.core:
        from backend.core.phase_join_residual import stitch
        from backend.core.phase_join_insert import fit as fit_inserts

        result, extra = stitch(result, plan, bp, seed)
        result = fit_inserts(result, plan, rotations)
        bridges.extend(extra)
    curved = {}
    if plan.curve:
        from backend.core.brace_hosts import curved_bonds

        bonds = curved_bonds(result, set(stem.helix_ids))
        if (
            not bonds
            or bonds["count"] != len(bridges)
            or not (0.1606999 < bonds["min_nm"] <= bonds["max_nm"] < 0.1607001)
        ):
            raise ValueError("Curved Join failed closure in the final bent geometry.")
        curved["curved_bonds"] = bonds
    return result, dict(
        **curved,
        valid=True,
        method=body.method,
        errors=[],
        warnings=[],
        arm_origins=added,
        cuts=cuts,
        bridges=bridges,
        scaffold_count_before=len(design.scaffolds()),
        scaffold_count_after=len(result.scaffolds()),
        donor_world_delta=delta,
        roll_deg=plan.roll,
        lateral_shift=plan.shift,
        lateral_offset_nm=plan.lateral_offset_nm,
        donor_helix_ids=stem.helix_ids,
        connection_count=len(bridges),
        stem_returns=len(result.crossovers),
        residual_staples=len(result.forced_ligations),
        attachment_bp=bp,
        intersection_angle_deg=plan.beam.angle,
        azimuth_deg=plan.azimuth,
        station_offset_nm=plan.station_offset_nm,
        corner_depth=plan.depth,
    )
