"""Register both brace ends in the first host's frame."""

from dataclasses import dataclass, replace
from itertools import product
from math import acos, degrees, pi, sin, cos
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from scipy.spatial.transform import Rotation

from backend.core import phase_join as join
from backend.core.cluster_join import _scope_reason
from backend.core.extrusion_clusters import next_cluster_name
from backend.core.lattice import make_bundle_design
from backend.core.models import ClusterRigidTransform, LatticeType
from backend.core.phase_join_sections import DirectionConflict
from backend.core.phase_miter import PITCH, RISE
from backend.core.scaffold_reset import _set_helix_extent


class BraceSite(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    cluster_id: str
    side_face: str = Field(pattern=r"^(row[-+]|column[-+]|hc-(?:[0-9]|1[01]))$")
    attachment_bp: StrictInt
    angle_deg: int | float | None = Field(default=None, ge=5, le=175)
    quarter_turns: StrictInt | None = Field(default=None, ge=0, le=3)
    corner_depth: int | float | None = Field(default=None, ge=0.5, multiple_of=0.5)


class BraceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    method: Literal["brace"]
    sites: list[BraceSite] = Field(min_length=2, max_length=2)
    cells: list[list[StrictInt]] = Field(min_length=1)
    length_bp: StrictInt | None = Field(default=None, ge=33)
    drag_preview: bool = Field(default=False, exclude=True)
    expected_design_id: str
    expected_revision: StrictInt
    preview_token: str | None = Field(default=None, max_length=128)


@dataclass
class Arm:
    cluster: ClusterRigidTransform
    axes: list
    tracks: list
    rot: np.ndarray
    normal: np.ndarray
    origin: np.ndarray
    site: BraceSite

    def world(self, x):
        c = self.cluster
        return self.rot @ (x - c.pivot) + c.pivot + c.translation


class BraceLocationError(ValueError):
    """Index the affected attachment fields in selection order."""

    def __init__(self, message, *indices):
        super().__init__(message)
        self.invalid_locations = list(indices)


def _station_bounds(axes):
    return (
        max(h.bp_start for h in axes) + 24,
        min(h.bp_start + h.length_bp - 1 for h in axes) - 24,
    )


def _arm(design, site, index):
    c = next((c for c in design.cluster_transforms if c.id == site.cluster_id), None)
    if not c:
        raise ValueError("Select an existing cluster.")
    reason = _scope_reason(design, c)
    if reason:
        raise ValueError(reason)
    ids = set(c.helix_ids)
    axes = [h for h in design.helices if h.id in ids]
    if c.base_ids or any(
        h.grid_pos is None or h.phase_miter and h.phase_miter.paired or h.brace_ports
        for h in axes
    ):
        raise ValueError(
            "Select a native straight beam or an unbraced Phase-Aware Miter arm."
        )
    lo, hi = _station_bounds(axes)
    if not lo <= site.attachment_bp <= hi:
        raise BraceLocationError(
            f"Keep 24 bp on both sides of the attachment on {c.name}.", index
        )
    # Local Join indices are absolute. Extend the registration basis only, then
    # intersect with the actual domain intervals when composing both solutions.
    length = max(h.bp_start + h.length_bp for h in axes)
    basis = [
        _set_helix_extent(h, 0, length - 1).model_copy(update={"phase_miter": None})
        for h in axes
    ]
    tracks = []
    for s in design.strands:
        for d in s.domains:
            if d.helix_id not in ids:
                continue
            if s.sequence or s.loops or s.is_reference or len(s.domains) > 2:
                raise ValueError("Brace requires unassigned, unrouted host tracks.")
            if (d.start_bp < d.end_bp) != (d.direction.value == "FORWARD"):
                raise ValueError(f"Invalid 5′–3′ traversal on {c.name}.")
            a, b = (
                (0, length - 1) if d.direction.value == "FORWARD" else (length - 1, 0)
            )
            tracks.append(
                s.model_copy(
                    update={
                        "domains": [d.model_copy(update={"start_bp": a, "end_bp": b})]
                    }
                )
            )
    if design.lattice_type == LatticeType.HONEYCOMB:
        from backend.core.constants import HONEYCOMB_LATTICE_RADIUS

        if not site.side_face.startswith("hc-"):
            raise ValueError("Select a honeycomb side face.")
        angle = int(site.side_face[3:]) * pi / 6
        n = np.array([sin(angle), -cos(angle), 0.0])
        radius = HONEYCOMB_LATTICE_RADIUS
    else:
        if site.side_face.startswith("hc-"):
            raise ValueError("Select a square side face.")
        n = np.array(
            [0.0, 1.0, 0.0] if site.side_face.startswith("row") else [1.0, 0.0, 0.0]
        )
        if site.side_face.endswith("-"):
            n = -n
        radius = PITCH / 2
    xy = np.array([[h.axis_start.x, h.axis_start.y, 0.0] for h in axes])
    center = (xy.min(0) + xy.max(0)) / 2
    origin = (
        center
        + n * (max((xy - center) @ n) + radius)
        + join.FORWARD * site.attachment_bp * RISE
    )
    return Arm(
        c, basis, tracks, Rotation.from_quat(c.rotation).as_matrix(), n, origin, site
    )


def connected_arms(design):
    """Expose native miter membership to the face picker before editing."""
    from backend.core.backbone_continuations import fitted_miter_join

    axes = {
        h.id: h for h in design.helices if h.phase_miter and not h.phase_miter.paired
    }
    if not axes:
        return []
    owners = {
        hid: c.id
        for c in design.cluster_transforms
        for hid in c.helix_ids
        if hid in axes
    }
    pairs = set()
    for strand in design.strands:
        for a, b in zip(strand.domains, strand.domains[1:]):
            left, right = owners.get(a.helix_id), owners.get(b.helix_id)
            if left and right and left != right and fitted_miter_join(axes, a, b):
                pairs.add(tuple(sorted((left, right))))
    return sorted(pairs)


def relationship(design, arms):
    from backend.core.backbone_continuations import fitted_miter_join

    sets = [set(a.cluster.helix_ids) for a in arms]
    axes = {h.id: h for h in design.helices}
    apex = False
    for s in design.strands:
        if not any(d.helix_id in sets[0] or d.helix_id in sets[1] for d in s.domains):
            continue
        if len(s.domains) == 1:
            h = axes[s.domains[0].helix_id]
            if h.phase_miter or {s.domains[0].start_bp, s.domains[0].end_bp} != {
                0,
                h.length_bp - 1,
            }:
                raise ValueError("Host tracks must be complete before bracing.")
            continue
        if (
            len(s.domains) != 2
            or not fitted_miter_join(axes, *s.domains)
            or not all(any(d.helix_id in ids for d in s.domains) for ids in sets)
        ):
            raise ValueError(
                "Choose both arms of the same connected miter or independent unrouted beams."
            )
        apex = True
    return "A" if apex else "H"


def _stock(design, cells, seed, length):
    stock = make_bundle_design(
        cells,
        length,
        name="Brace",
        id_suffix="_brace_" + seed,
        lattice_type=design.lattice_type,
    )
    for h, cell in zip(stock.helices, cells, strict=True):
        h.grid_pos = cell
    cluster = ClusterRigidTransform(
        id="brace-" + seed,
        name=next_cluster_name(design),
        helix_ids=[h.id for h in stock.helices],
    )
    return stock, cluster


def _end(design, arm, stock, cluster, angle, i, depth, roll):
    if design.lattice_type == LatticeType.SQUARE:
        if depth % 1:
            raise ValueError("Square lattice depth requires whole layers.")
        depth = int(depth)
    local = stock.model_copy(
        update=dict(
            helices=arm.axes + stock.helices,
            strands=arm.tracks + stock.strands,
            cluster_transforms=[arm.cluster, cluster],
        )
    )
    body = join.PhaseJoinRequest(
        method="phase_join",
        fixed_cluster_id=arm.cluster.id,
        moving_cluster_id=cluster.id,
        side_face=arm.site.side_face,
        end_face="start" if i == 0 else "end",
        attachment_bp=arm.site.attachment_bp,
        corner_depth=depth,
        quarter_turns=roll,
        intersection_angle_deg=angle,
        expected_design_id=design.id,
        expected_revision=0,
    )
    return local, body, join.registration(local, body)


def _turn(i, roll):
    # Both controls rotate the downstream group around the same brace axis.
    # At the far end the Join frame describes the inverse transformation.
    return (-roll if i else roll) % 4


def _options(design, arm, stock, cluster, angle, i, screen):
    cells = np.array([h.grid_pos for h in stock.helices])
    if arm.site.corner_depth is not None:
        depths = [arm.site.corner_depth]
    elif design.lattice_type == LatticeType.SQUARE:
        depths = range(
            min(len(cells) // 2, int((np.ptp(cells, axis=0).max() + 1) // 2)), 0, -1
        )
    else:
        # A roll projects either the row or column axis onto the host.
        # Each flank needs that many distinct projected lattice planes.
        from backend.core.phase_join_hex import section

        xy, _ = section(stock.helices)
        planes = max(len(np.unique(np.round(x, 12))) for x in xy[:, :2].T)
        depths = [d / 2 for d in range(planes // 2, 0, -1)]
    errors = []
    conflicts = set()
    choices = []
    for depth, roll in product(depths, range(4)):
        try:
            choices.append(_end(design, arm, stock, cluster, angle, i, depth, roll))
        except DirectionConflict:
            conflicts.add(_turn(i, roll))
        except ValueError as e:
            errors.append(str(e))
    allowed = sorted({_turn(i, end[1].quarter_turns) for end in choices})
    check = dict(allowed=allowed, direction=sorted(conflicts.difference(allowed)))
    if not choices and not conflicts:
        reason = errors[-1] if errors else ""
        if not reason or reason.startswith("The two flanks need matching ports"):
            reason = "Paint matching flanks or restore the original section."
        if arm.site.corner_depth is not None:
            reason = f"Depth {arm.site.corner_depth:g} does not fit. {reason} Clear depth for Auto."
        check["reason"] = reason
    screen.append(check)
    return choices


def _place_moving(arms, ends, n):
    """Make the two local Join frames describe the very same world-space stock."""
    fixed, moving = arms
    p = ends[0][2]
    local, request, q = ends[1]
    frame = fixed.rot @ p.rotation
    rotation = frame @ q.rotation.T
    # The end register counts inward from N-1. Both hinges land on whole
    # stations since the second host is free to translate.
    distance = (n - 1 - p.pivot - q.pivot) * RISE
    gap = distance - sum(plan.beam.inset / plan.beam.sine for plan in (p, q))
    if gap <= 0:
        raise ValueError("Increase brace length to separate the attachment faces.")
    target = fixed.world(p.hinge) + distance * frame[:, 2]
    pivot = np.asarray(moving.cluster.pivot)
    host = moving.cluster.model_copy(
        update=dict(
            rotation=Rotation.from_matrix(rotation).as_quat().tolist(),
            translation=(target - pivot - rotation @ (q.hinge - pivot)).tolist(),
        )
    )
    local = local.model_copy(update=dict(cluster_transforms=[host, q.stem]))
    ends[1] = local, request, replace(q, host=host)
    return gap


def registration(design, body, seed, recorded_ends=None, *, legacy=False, screen=None):
    if body.sites[0].cluster_id == body.sites[1].cluster_id:
        raise ValueError(
            "Pick two distinct arms. A Phase-Aware Miter exposes its fixed and moving arms separately."
        )
    if any(len(c) != 2 for c in body.cells) or len(
        {tuple(c) for c in body.cells}
    ) != len(body.cells):
        raise ValueError("Choose unique lattice cells.")
    if any(
        getattr(design, k)
        for k in (
            "atomistic_reference",
            "deformations",
            "cluster_joints",
            "cluster_join_constraints",
            "nucleotide_transforms",
            "overhangs",
            "extensions",
            "crossovers",
            "forced_ligations",
            "flexible_connections",
            "duplexes",
            "photoproduct_junctions",
        )
    ):
        raise ValueError("Brace needs native, unrouted beams or a Phase-Aware Miter.")
    arms = [_arm(design, site, i) for i, site in enumerate(body.sites)]
    kind = relationship(design, arms)
    movable = kind == "H" and not legacy
    if not movable and (
        body.length_bp is not None
        or any(
            a.site.angle_deg is not None or a.site.quarter_turns is not None
            for a in arms
        )
    ):
        raise ValueError(
            "A fixed apex determines both angles and length. Adjust the attachment stations."
        )
    delta = arms[1].world(arms[1].origin) - arms[0].world(arms[0].origin)
    gap = float(np.linalg.norm(delta))
    if gap < RISE and not body.length_bp:
        if kind == "A":
            raise BraceLocationError("Move the attachments farther apart.", 0, 1)
        raise ValueError("The faces need a positive gap. Enter a brace length.")
    angles = []
    for i, a in enumerate(arms):
        if movable:
            angles.append(a.site.angle_deg if a.site.angle_deg is not None else 90)
            continue
        u = delta / gap
        direction = a.rot.T @ ((1 - 2 * i) * u)
        if direction @ a.normal <= 0:
            raise ValueError(f"Face {i + 1} points away from the brace.")
        if abs(direction @ np.cross(a.normal, join.FORWARD)) > 1e-7:
            raise ValueError(
                "The attachment sites must lie in both Join planes. Align the beams laterally."
            )
        angle = round(degrees(acos(float(np.clip(direction[2], -1, 1)))), 10)
        if not 5 <= angle <= 175:
            raise BraceLocationError(
                f"Face {i + 1} falls outside Join’s 5–175° angle range. Adjust the offsets.",
                0,
                1,
            )
        angles.append(angle)
    cells = list(map(tuple, body.cells))
    trial, cluster = _stock(
        design,
        cells,
        seed,
        body.length_bp
        or max(33, round(gap / RISE) + 2 * max(len(a.axes) for a in arms) + 32),
    )
    if recorded_ends is None:
        if screen is None:
            screen = []
        choices = [
            _options(design, a, trial, cluster, angles[i], i, screen)
            for i, a in enumerate(arms)
        ]
        issues = []
        for i, (a, check) in enumerate(zip(arms, screen, strict=True)):
            turn = a.site.quarter_turns
            if "reason" in check:
                issues.append(f"Face {i + 1} · {check['reason'].rstrip('.')}")
            elif not check["allowed"] or (
                turn is not None and turn not in check["allowed"]
            ):
                why = (
                    "5′–5′ or 3′–3′ contacts"
                    if turn is None or turn in check["direction"]
                    else "no matching ports"
                )
                issues.append(f"Join {i + 1} · {why}")
        if issues:
            if screen[0].get("reason") and screen[0]["reason"] == screen[1].get(
                "reason"
            ):
                raise ValueError(f"Both faces · {screen[0]['reason']}")
            hint = (
                "Change the roll, face or cross-section."
                if movable
                else "Change the face or cross-section."
            )
            raise ValueError(". ".join(issues) + ". " + hint)
    else:
        # Rebuild the exact two registrations even if automatic preferences
        # change. Validate the shared frame and stock length again below.
        choices = []
        for i, (a, end) in enumerate(zip(arms, recorded_ends, strict=True)):
            depth, roll = end.get("corner_depth"), end.get("roll_deg")
            if (
                type(roll) is not int
                or roll not in (0, 90, 180, 270)
                or a.site.quarter_turns not in (None, _turn(i, roll // 90))
                or depth is None
                or a.site.corner_depth not in (None, depth)
            ):
                raise ValueError("Inconsistent recorded Brace registration.")
            choices.append(
                [_end(design, a, trial, cluster, angles[i], i, depth, roll // 90)]
            )
    if movable:
        # Prefer the deepest compatible flanks. Resolve roll ambiguity by
        # keeping the two forward host axes coplanar and in the same sense.
        def rank(pair):
            p, q = (end[2] for end in pair)
            return (-p.depth - q.depth, -(p.rotation @ q.rotation.T)[2, 2])

        ends = list(min(product(*choices), key=rank))
        # Resolve Auto once for the pair. A manual change to the near roll
        # must carry the far host with it, never counter-rotate it via Auto.
        for i, a in enumerate(arms):
            turn = a.site.quarter_turns
            if turn is not None:
                ends[i] = next(
                    end for end in choices[i] if _turn(i, end[1].quarter_turns) == turn
                )
        if body.length_bp is None:
            plans = [end[2] for end in ends]
            length = gap + sum(p.beam.inset / p.beam.sine for p in plans)
            n = round(length / RISE) + 1 + sum(p.pivot for p in plans)
            if n < 33:
                raise ValueError(
                    "Insufficient gap. Enter a brace length of at least 33 bp."
                )
            trial, cluster = _stock(design, cells, seed, n)
            ends = [
                _end(
                    design,
                    arms[i],
                    trial,
                    cluster,
                    angles[i],
                    i,
                    b.corner_depth,
                    b.quarter_turns,
                )
                for i, (_, b, _) in enumerate(ends)
            ]
        if screen:
            _angle_inputs(screen, trial, ends)
        gap = _place_moving(arms, ends, trial.helices[0].length_bp)
        return kind, gap, trial, ends

    reason = ValueError(
        "No common roll and polarity. Change the footprint or face registration."
    )
    for left, right in product(*choices):
        p, q = left[2], right[2]
        if not np.allclose(
            arms[0].rot @ p.rotation, arms[1].rot @ q.rotation, rtol=0, atol=1e-8
        ):
            continue
        d = arms[1].world(q.hinge) - arms[0].world(p.hinge)
        length = float(u @ d)
        if np.linalg.norm(d - length * u) > 1e-7:
            reason = ValueError(
                "The selected lateral ports are offset. Align the beam centers."
            )
            continue
        stations = round(length / RISE)
        n = stations + 1 + p.pivot + q.pivot
        if n < 33:
            reason = BraceLocationError(
                "Insufficient stock for both joins. Increase the gap.", 0, 1
            )
            continue
        stock, cluster = _stock(design, cells, seed, n)
        ends = []
        for i, initial in enumerate((left, right)):
            b = initial[1]
            local, request, plan = _end(
                design,
                arms[i],
                stock,
                cluster,
                angles[i],
                i,
                b.corner_depth,
                b.quarter_turns,
            )
            # Move both integer pivots by the same signed sub-bp residual
            # along their inward directions. Their separation is exactly k rises.
            err = (length - stations * RISE) / 2
            inward = plan.rotation[:, 2] * plan.stem_sign
            aligned = replace(
                plan,
                hinge=plan.hinge + inward * err,
                beam=replace(plan.beam, axial_offset=err),
            )
            ends.append((local, request, aligned))
        if sum(e[2].pivot for e in ends) + 1 + stations != n:
            reason = ValueError(
                "Core returns changed the shared register. Change the depth."
            )
            continue
        return kind, gap, stock, ends
    raise reason


def _angle_inputs(screen, stock, ends):
    """Supply Join's end-specific return limits in painted-cell order."""
    from backend.core.phase_join_routing import last_return_sites

    axes = stock.helices
    indices = {h.id: i for i, h in enumerate(axes)}
    returns = (
        last_return_sites(axes) if stock.lattice_type == LatticeType.SQUARE else {}
    )
    for check, (_, request, plan) in zip(screen, ends, strict=True):
        check.update(corner_depth=plan.depth, stock_bp=plan.stem_length)
        if returns:
            check["last_returns"] = [
                {str(indices[k]): v for k, v in returns[h.id][request.end_face].items()}
                for h in axes
            ]


def rotation_report(ends, screen):
    return [
        dict(check, selected=_turn(i, ends[i][1].quarter_turns))
        for i, check in enumerate(screen)
    ]


def motion(design, body, screen=None):
    """Provisional cylinders only. Show the rigid pose before fitting corner cuts."""
    if screen is None:
        screen = []
    kind, gap, stock, ends = registration(design, body, "motion", screen=screen)
    stem, matrix = join._pose(ends[0][2])
    moving = ends[1][2].host
    axes = {h.id: h for h in [*design.helices, *stock.helices]}
    cylinders = []
    for c in [*design.cluster_transforms, stem]:
        if c.id in design.visibility_state.hidden_cluster_ids:
            continue
        if c.id == moving.id:
            c = moving
        rotation = Rotation.from_quat(c.rotation).as_matrix()
        pivot = np.array(c.pivot)
        offset = pivot + c.translation - rotation @ pivot
        for hid in c.helix_ids:
            h = axes[hid]
            ends_world = [
                (rotation @ np.array([p.x, p.y, p.z]) + offset).tolist()
                for p in (h.axis_start, h.axis_end)
            ]
            cylinders.append([int(c is stem), *ends_world])
    return dict(
        valid=True,
        provisional=True,
        preview_token=None,
        case=kind,
        gap_nm=gap,
        stock_bp=stock.helices[0].length_bp,
        cylinders=cylinders,
        stock_matrix=matrix,
        rotations=rotation_report(ends, screen),
        backbones=[],
    )


def brace_faces(design):
    """Attach the native miter station to each arm, in its own bp coordinates."""
    from backend.core.join_end_side import face_catalog

    catalog = face_catalog(design)
    pairs = connected_arms(design)
    members = {cid for pair in pairs for cid in pair}
    axes = {h.id: h for h in design.helices}
    lanes = {h.id: h.phase_miter for h in design.helices if h.phase_miter}
    for entry, c in zip(catalog["clusters"], design.cluster_transforms, strict=True):
        if entry["eligible"]:
            lo, hi = _station_bounds([axes[k] for k in c.helix_ids])
            entry["brace_min_bp"] = max(lo, entry["min_bp"])
            entry["brace_max_bp"] = min(hi, entry["max_bp"])
        if c.id not in members:
            continue
        refs = {
            (
                lane.position_bp + (lane.grid_shift or (0, 0, 0))[2],
                1 if lane.moving else -1,
            )
            for hid in c.helix_ids
            if (lane := lanes.get(hid))
        }
        if len(refs) == 1:
            entry["apex_bp"], entry["away_from_apex"] = refs.pop()
        else:
            entry["brace_eligible"] = False
    return dict(catalog, brace_pairs=pairs)
