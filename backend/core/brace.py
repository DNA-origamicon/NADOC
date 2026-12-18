"""Register both brace ends in the first host's frame."""

from dataclasses import dataclass, replace
from itertools import product
from math import acos, atan2, degrees, pi, sin, cos
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from scipy.spatial.transform import Rotation

from backend.core import phase_join as join
from backend.core.brace_sweep import BracePoint, fixed_stocks, swept_stock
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
    lateral_layer: StrictInt | float | None = Field(
        default=None,
        multiple_of=0.5,
        allow_inf_nan=False,
        exclude_if=lambda v: v is None,
    )
    lateral_nm: float | None = Field(
        allow_inf_nan=False, default=None, exclude_if=lambda v: v is None
    )
    angle_deg: int | float | None = Field(default=None, ge=5, le=175)
    azimuth_deg: float = Field(
        default=0.0, allow_inf_nan=False, ge=-180, le=180, exclude_if=lambda v: v == 0
    )
    quarter_turns: StrictInt | None = Field(default=None, ge=0, le=3)
    corner_depth: int | float | None = Field(default=None, ge=0.5, multiple_of=0.5)


class BraceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    method: Literal["brace"]
    sites: list[BraceSite] = Field(min_length=2, max_length=2)
    cells: list[list[StrictInt]] = Field(min_length=1)
    length_bp: StrictInt | None = Field(default=None, ge=33)
    keep_clusters_fixed: bool = Field(default=False, exclude_if=lambda v: not v)
    sweep_path: list[BracePoint] | None = Field(
        default=None, min_length=1, max_length=254, exclude_if=lambda v: v is None
    )
    placement_end: StrictInt | None = Field(default=None, ge=0, le=1, exclude=True)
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
    station_offset_nm: float = 0.0
    curved: bool = False
    placed_spoke: bool = False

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
    from backend.core.brace_hosts import joined_rail

    c = next((c for c in design.cluster_transforms if c.id == site.cluster_id), None)
    if not c:
        raise ValueError("Select an existing cluster.")
    reason = _scope_reason(design, c)
    if reason:
        raise ValueError(reason)
    ids = set(c.helix_ids)
    axes = [h for h in design.helices if h.id in ids]
    if c.base_ids or any(
        h.grid_pos is None
        or h.phase_miter
        and h.phase_miter.paired
        and h.phase_miter.moving
        and not joined_rail(h)
        for h in axes
    ):
        raise ValueError("Select a host beam or miter arm, not the connecting brace.")
    lo, hi = _station_bounds(axes)
    if not lo <= site.attachment_bp <= hi:
        raise BraceLocationError(
            f"Keep 24 bp on both sides of the attachment on {c.name}.", index
        )
    # Local Join indices are absolute. Extend the registration basis only, then
    # intersect with the actual domain intervals when composing both solutions.
    length = max(h.bp_start + h.length_bp for h in axes)
    basis = [
        _set_helix_extent(h, 0, length - 1).model_copy(
            update={"phase_miter": None, "phase_miter_right": None, "brace_ports": ()}
        )
        for h in axes
    ]
    tracks = []
    seen = set()
    for s in design.strands:
        for d in s.domains:
            if d.helix_id not in ids:
                continue
            if s.sequence or s.loops or s.is_reference:
                raise ValueError("Brace requires unassigned, unrouted host tracks.")
            if (d.start_bp < d.end_bp) != (d.direction.value == "FORWARD"):
                raise ValueError(f"Invalid 5′–3′ traversal on {c.name}.")
            if (d.helix_id, d.direction) in seen:
                continue
            seen.add((d.helix_id, d.direction))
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
        if site.lateral_layer is not None:
            raise ValueError("Lateral layers require a square lattice.")
        from backend.core.constants import HONEYCOMB_LATTICE_RADIUS

        if not site.side_face.startswith("hc-"):
            raise ValueError("Select a honeycomb side face.")
        angle = int(site.side_face[3:]) * pi / 6
        n = np.array([sin(angle), -cos(angle), 0.0])
        radius = HONEYCOMB_LATTICE_RADIUS
    else:
        if site.lateral_nm is not None:
            raise ValueError("Use lattice layers on square faces.")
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
    displacement = site.lateral_nm or (site.lateral_layer or 0) * PITCH
    if displacement:
        origin += displacement * np.cross(n, join.FORWARD)
    from backend.core.brace_hosts import station_pose

    original = c
    c = station_pose(design, c, axes, site.attachment_bp)
    return Arm(
        c,
        basis,
        tracks,
        Rotation.from_quat(c.rotation).as_matrix(),
        n,
        origin,
        site,
        curved=c is not original,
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
    from backend.core.brace_hosts import fixed_hosts

    if fixed_hosts(design, sets):
        ids = sorted(a.cluster.id for a in arms)
        return "A" if tuple(ids) in connected_arms(design) else "F"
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
        azimuth_deg=arm.site.azimuth_deg,
        expected_design_id=design.id,
        expected_revision=0,
    )
    return (
        local,
        body,
        join.phase_join_azimuth.shift_station(
            join.registration(
                local,
                body,
                lateral_layer=arm.site.lateral_layer,
                lateral_nm=arm.site.lateral_nm,
            ),
            arm.station_offset_nm,
            placed_spoke=arm.placed_spoke,
        ),
    )


def _turn(i, roll):
    # Both controls rotate the downstream group around the same brace axis.
    # At the far end the Join frame describes the inverse transformation.
    return (-roll if i else roll) % 4


def _depths(design, arm, stock):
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
    return depths


def _options(design, arm, stock, cluster, angle, i, screen):
    depths = _depths(design, arm, stock)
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
    """First geometric candidate for the provisional preview."""
    return next(
        registrations(design, body, seed, recorded_ends, legacy=legacy, screen=screen)
    )


def registrations(design, body, seed, recorded_ends=None, *, legacy=False, screen=None):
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
            "cluster_joints",
            "cluster_join_constraints",
            "nucleotide_transforms",
            "overhangs",
            "extensions",
            "flexible_connections",
            "duplexes",
            "photoproduct_junctions",
        )
    ):
        raise ValueError("Brace needs native, unrouted beams or a Phase-Aware Miter.")
    from backend.core.brace_hosts import check_source

    check_source(design)
    arms = [_arm(design, site, i) for i, site in enumerate(body.sites)]
    kind = relationship(design, arms)
    if body.keep_clusters_fixed and kind == "H":
        kind = "F"
    movable = kind == "H" and not legacy
    if not movable and (
        body.length_bp is not None
        or any(
            a.site.angle_deg is not None
            or a.site.quarter_turns is not None
            or a.site.azimuth_deg
            for a in arms
        )
    ):
        raise ValueError(
            "Fixed hosts determine both angles and length. Adjust the attachment stations."
        )
    delta = arms[1].world(arms[1].origin) - arms[0].world(arms[0].origin)
    if body.keep_clusters_fixed:
        gap = float(np.linalg.norm(delta))
        _, trial, _, choices = _section_choices(
            design, body, seed, recorded_ends, screen, arms, gap, False, [90, 90]
        )
        for stock, ends in fixed_stocks(design, body, seed, arms, trial, choices):
            yield kind, gap, stock, ends
        return
    yield _straight_registration(
        design, body, seed, recorded_ends, screen, arms, kind, movable, delta
    )


def _straight_registration(
    design, body, seed, recorded_ends, screen, arms, kind, movable, delta
):
    # A previous H brace can have chosen off-center lanes on parallel
    # faces. Prefer the existing coplanar fit if those lanes line up, then
    # try the actual skew direction. Replay only the recorded branch.
    old_planes = recorded_ends is not None and not any(
        e.get("azimuth_deg") for e in recorded_ends
    )
    auto = any(a.site.lateral_layer is None and a.site.lateral_nm is None for a in arms)
    if kind == "F" and (old_planes or (recorded_ends is None and auto)):
        left, right = (arm.rot @ np.cross(arm.normal, join.FORWARD) for arm in arms)
        if abs(left @ right) > 1 - 1e-10:
            projected = delta - left * (left @ delta)
            if old_planes:
                delta = projected
            elif abs(left @ delta) > 1e-7:
                checks = []
                try:
                    fit = _register_direction(
                        design,
                        body,
                        seed,
                        None,
                        checks,
                        arms,
                        kind,
                        movable,
                        projected,
                        False,
                    )
                except ValueError:
                    pass
                else:
                    if screen is not None:
                        screen.extend(checks)
                    return fit

    def fit(hosts, vector, checks):
        return _register_direction(
            design,
            body,
            seed,
            recorded_ends,
            checks,
            hosts,
            kind,
            movable,
            vector,
            old_planes,
        )

    offsets = [e.get("station_offset_nm", 0) for e in recorded_ends or []]
    if not any(offsets):
        try:
            return fit(arms, delta, screen)
        except _NearRoll as exc:
            if recorded_ends or kind != "F":
                raise
            failure = exc
    else:
        failure = ValueError("Invalid recorded Brace station correction.")
        if kind != "F":
            raise failure

    # Orthogonal hosts can straddle a common plane by a fraction of a rise.
    # Project onto it, then solve again with exact common roll and polarity.
    axes = [a.rot @ join.FORWARD for a in arms]
    if abs(axes[0] @ axes[1]) < 1e-8:
        for i, axis in enumerate(axes):
            drift = float(delta @ axis)
            offset = (1 - 2 * i) * drift
            # Explicit off-center rim lanes need not coincide with integer shaft
            # stations. Only the straight hinge may compensate, never the rim.
            spoke = _placed_spoke(arms, i)
            limit = RISE / 4 if spoke else join.phase_join_azimuth.MAX_STATION_OFFSET_NM
            if not 0 < abs(offset) <= limit:
                continue
            if offsets and (offsets[1 - i] or offsets[i] != offset):
                continue
            adjusted = list(arms)
            adjusted[i] = replace(arms[i], station_offset_nm=offset, placed_spoke=spoke)
            trial = [] if screen is not None else None
            try:
                result = fit(adjusted, delta - drift * axis, trial)
            except ValueError:
                continue
            if screen is not None:
                screen[:] = trial
            return result
    raise failure


def _placed_spoke(arms, i):
    rim = arms[1 - i]
    return (
        rim.curved
        and not arms[i].curved
        and bool(rim.site.lateral_layer)
        and arms[i].site.lateral_layer is not None
    )


class _NearRoll(ValueError):
    """Retry near registrations with a bounded shift and exact roll."""


def _section_choices(
    design, body, seed, recorded_ends, screen, arms, gap, movable, angles
):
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
        for check, arm in zip(screen, arms, strict=True):
            check["azimuth_deg"] = arm.site.azimuth_deg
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
                or a.site.azimuth_deg != end.get("azimuth_deg", 0)
                or depth is None
                or a.site.corner_depth not in (None, depth)
            ):
                raise ValueError("Inconsistent recorded Brace registration.")
            choices.append(
                [_end(design, a, trial, cluster, angles[i], i, depth, roll // 90)]
            )
    return cells, trial, cluster, choices


def _register_direction(
    design, body, seed, recorded_ends, screen, arms, kind, movable, delta, old_planes
):
    arms = list(arms)
    gap = float(np.linalg.norm(delta))
    if gap < RISE and not body.length_bp:
        if kind != "H":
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
        # Join measures a positive turn about the host's increasing bp axis.
        # Keep the caller's immutable inputs separate from the derived angles.
        transverse = float(direction @ np.cross(join.FORWARD, a.normal))
        if abs(transverse) > 1e-7:
            if old_planes:
                raise ValueError("Recorded brace requires aligned Join planes.")
            azimuth = round(degrees(atan2(transverse, direction @ a.normal)), 10)
            arms[i] = replace(
                a, site=a.site.model_copy(update={"azimuth_deg": azimuth})
            )
        angle = round(degrees(acos(float(np.clip(direction[2], -1, 1)))), 10)
        if not 5 <= angle <= 175:
            raise BraceLocationError(
                f"Face {i + 1} falls outside Join’s 5–175° angle range. Adjust the offsets.",
                0,
                1,
            )
        angles.append(angle)
    cells, trial, cluster, choices = _section_choices(
        design, body, seed, recorded_ends, screen, arms, gap, movable, angles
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
        return kind, gap, *swept_stock(design, body, seed, arms, trial, ends)

    reason = ValueError(
        "No common roll and polarity. Change the footprint or face registration."
    )
    closest_roll = float("inf")
    for left, right in product(*choices):
        p, q = left[2], right[2]
        near = arms[0].rot @ p.rotation
        far = arms[1].rot @ q.rotation
        if not np.allclose(near, far, rtol=0, atol=1e-8):
            if (p.azimuth or q.azimuth) and closest_roll > 0:
                mismatch = degrees(Rotation.from_matrix(near.T @ far).magnitude())
                if mismatch < closest_roll:
                    closest_roll = mismatch
                    retry = mismatch <= 0.01 or any(
                        _placed_spoke(arms, i) for i in range(2)
                    )
                    reason = (_NearRoll if retry else ValueError)(
                        f"No common roll. The closest polarity-compatible ends differ by {mismatch:.4g}°. "
                        "Adjust the face positions or cross-section."
                    )
            continue
        closest_roll = 0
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
        return kind, gap, *swept_stock(design, body, seed, arms, stock, ends)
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
        dict(
            check,
            selected=_turn(i, ends[i][1].quarter_turns),
            lateral_offset=float(ends[i][2].shift),
        )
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
    curved = {}
    if design.deformations or stock.deformations:
        from backend.core.deformation import deformed_helix_axes

        ids = frozenset(
            hid for op in design.deformations for hid in op.affected_helix_ids
        )
        curved = {
            h["helix_id"]: h["samples"]
            for h in deformed_helix_axes(design, helix_ids=ids)
        }
        if stock.deformations:
            posed = stock.model_copy(update=dict(cluster_transforms=[stem]))
            curved.update(
                {h["helix_id"]: h["samples"] for h in deformed_helix_axes(posed)}
            )
    for c in [*design.cluster_transforms, stem]:
        if c.id in design.visibility_state.hidden_cluster_ids:
            continue
        if kind == "H" and c.id == moving.id:
            c = moving
        rotation = Rotation.from_quat(c.rotation).as_matrix()
        pivot = np.array(c.pivot)
        offset = pivot + c.translation - rotation @ pivot
        for hid in c.helix_ids:
            if hid in curved:
                points = curved[hid]
                cylinders.extend(
                    [int(c is stem), a, b] for a, b in zip(points, points[1:])
                )
                continue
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
    from backend.core.brace_hosts import add_host_faces

    add_host_faces(design, catalog)
    return dict(catalog, brace_pairs=pairs)
