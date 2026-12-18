"""Planar circular crossbar and one straight stem. Distances in nm.

The same rigid stem participates in every query. Resolve the local tangent
at the *integer duplex root*, then query the existing algebraic donor bank
in that frame. A fitted tail remains rigidly attached to its own root.
"""

from dataclasses import dataclass, replace
from functools import lru_cache
import math
import numpy as np
from scipy.spatial.transform import Rotation

from backend.core.phase_join_angle import Flank, RISE, PITCH
from backend.core.phase_join_azimuth import Port
from backend.core.phase_join_hex import Z


@dataclass(frozen=True)
class Curve:
    rotation: np.ndarray
    offset: np.ndarray
    pose: object
    ports: dict
    curvature: dict
    anchors: dict
    local: object | None = None

    def at(self, bp, points):
        return points @ self.rotation[bp].T + self.offset[bp]


def _line(plan, stem):
    return plan.hinge + plan.rotation @ (stem.axis_start.to_array() - plan.center)


def _geometry(plan, pair, station):
    """Intersect the stem axis with the tangent line through this layer."""
    host, stem, side, layer, _ = pair
    arc = plan.curve
    local = arc.rotation[station]
    normal, tangent = local @ plan.normal, local @ Z
    u = plan.stem_sign * plan.rotation[:, 2]
    origin = arc.at(station, host.axis_start.to_array() + station * RISE * Z)
    delta = _line(plan, stem) - origin
    sine = float(u @ normal)
    angle = math.degrees(math.atan2(sine, side * float(u @ tangent)))
    if not 5 <= angle <= 175:
        raise ValueError(
            "Local corner outside 5–175°. Increase the departure angle or radius."
        )
    t = -float(delta @ normal) / sine
    reach = side * float((delta + t * u) @ tangent)
    return angle, reach, t


def _anchor(plan, pair, bp):
    """Tabulate the signed miss at native stations, including the layer radius."""
    host, stem, side, layer, _ = pair
    arc = plan.curve
    u = plan.stem_sign * plan.rotation[:, 2]
    normal = arc.rotation @ plan.normal
    tangent = arc.rotation[:, :, 2]
    station = np.arange(plan.length)
    centers = (
        np.einsum(
            "nij,nj->ni",
            arc.rotation,
            host.axis_start.to_array() + station[:, None] * RISE * Z,
        )
        + arc.offset
    )
    delta = _line(plan, stem) - centers
    sine = normal @ u
    cosine = side * (tangent @ u)
    # Distance along the local tangent to the intersection, multiplied by
    # sin(theta). Target the nominal (height + 1 nm) donor trim.
    miss = (
        side * np.sum(delta * tangent, axis=1) * sine
        - np.sum(delta * normal, axis=1) * cosine
        - (1 - cosine)
    )
    valid = (
        (sine >= math.sin(math.radians(5)))
        & (station >= 2)
        & (station < plan.length - 2)
    )
    # Stop at the first quarter turn in either direction. A full circle
    # also has parallel tangents across the seam, outside this cut window.
    away = tangent[:, 2] <= 0
    valid[:bp] &= ~np.logical_or.accumulate(away[:bp][::-1])[::-1]
    valid[bp:] &= ~np.logical_or.accumulate(away[bp:])
    error = np.where(valid, abs(miss), np.inf)
    root = int(error.argmin())
    if error[root] > 0.5:
        raise ValueError(
            "A rail layer misses the curved face. Increase the departure angle or radius."
        )
    angle, reach, t = _geometry(plan, pair, root)
    slope = math.tan(math.radians(angle / 2))
    travel = layer * PITCH * slope
    f = max(1, round((travel + reach) / RISE))
    return side * (bp - root) - f, round((t - travel) / RISE), f


def _port(plan, pair, bp, slot, anchor, f):
    a, b = anchor
    side, layer = pair[2:4]
    root = bp - side * (a + f)
    if not 0 < root < plan.length - 1:
        raise ValueError("Move the cut away from the curved host end.")
    angle, reach, t = _geometry(plan, pair, root)
    height = layer * PITCH
    travel = height * math.tan(math.radians(angle / 2))
    flank = Flank(angle, a, b, f * RISE - reach - travel, b * RISE - t + travel)
    return Port(slot, flank, height)


def _frames(design, host, axes):
    from backend.core.deformation import (
        _bundle_centroid_and_tangent,
        _precompute_arm_frames,
    )

    length = axes[0].length_bp
    if len(design.deformations) != 1:
        raise ValueError("Select one planar bend and a straight stem.")
    op = design.deformations[0]
    if (
        op.type != "bend"
        or op.target_ranges is not None
        or op.params.endpoints is not None
        or set(op.affected_helix_ids) != set(host.helix_ids)
        or not 0 <= op.plane_a_bp < op.plane_b_bp <= length - 1
        or not op.params.curvature_deg_per_bp
        or op.params.direction_deg % 90
        or abs(op.params.curvature_deg_per_bp) * (op.plane_b_bp - op.plane_a_bp)
        > 360.000001
    ):
        raise ValueError("Select a single planar lattice bend as the fixed crossbar.")
    spine, rot, _ = _precompute_arm_frames(design, axes, 0, length - 1)
    center, _ = _bundle_centroid_and_tangent(axes)
    rest = center + np.arange(length)[:, None] * RISE * Z
    matrix = Rotation.from_quat(host.rotation).as_matrix()
    world = (spine - host.pivot) @ matrix.T + host.pivot + host.translation
    rot = matrix @ rot
    offset = world - np.einsum("nij,nj->ni", rot, rest)
    sides = (
        ("row-", "row+") if op.params.direction_deg % 180 else ("column-", "column+")
    )
    return rot, offset, sides


def add_faces(design, catalog):
    """Give Join its own radial choices without changing Brace eligibility."""
    from backend.core.phase_join import _section

    if (
        len(design.cluster_transforms) < 2
        or design.lattice_type.value != "SQUARE"
        or not design.deformations
    ):
        return catalog
    by_id = {
        h.id: h.model_copy(
            update=dict(phase_miter=None, phase_miter_right=None, brace_ports=())
        )
        if h.phase_miter_right
        else h
        for h in design.helices
    }
    for host, entry in zip(design.cluster_transforms, catalog["clusters"], strict=True):
        try:
            axes, xy, _ = _section(design, host, by_id)
            rot, offset, sides = _frames(design, host, axes)
        except ValueError:
            continue
        positions = np.array([h.axis_start.to_array() for h in axes])
        x, y = positions.min(0)[:2] - PITCH / 2
        X, Y = positions.max(0)[:2] + PITCH / 2
        corners = np.array([[x, y, 0], [X, y, 0], [X, Y, 0], [x, Y, 0]])
        last = len(rot) - 1
        ix = np.unique(np.r_[np.arange(0, last, 4), last])
        sections = (corners + ix[:, None, None] * RISE * Z) @ rot[ix].transpose(
            0, 2, 1
        ) + offset[ix, None, :]
        entry["phase_surface"] = dict(
            sections=sections.tolist(),
            stations=ix.tolist(),
            sides=["row-", "column+", "row+", "column-"],
            radial=sides,
            spans=(np.ptp(xy, axis=0)[:2] + 1).astype(int).tolist(),
        )
    return catalog


def register(design, body, plan, recorded=None, *, local=None):
    if plan.hex_section or (plan.core and plan.depth) or body.azimuth_deg:
        raise ValueError(
            "A curved Join needs a square full-depth stem and zero azimuth."
        )
    axes = [design.find_helix(hid) for hid in plan.host.helix_ids]
    rot, offset, sides = _frames(design, plan.host, axes)
    if body.side_face not in sides:
        raise ValueError("Choose a radial side of the bent crossbar.")
    bp = body.attachment_bp
    pose = plan.host.model_copy(
        update=dict(
            pivot=[0.0, 0.0, 0.0],
            rotation=Rotation.from_matrix(rot[bp]).as_quat().tolist(),
            translation=offset[bp].tolist(),
        )
    )
    anchors = {}
    arc = Curve(
        rot[bp].T @ rot, (offset - offset[bp]) @ rot[bp], pose, {}, {}, anchors, local
    )
    plan = replace(plan, curve=arc)
    if plan.depth == 0:
        if body.shallow_departure:
            raise ValueError("Shallow departure requires a positive corner depth.")
        return plan
    if body.shallow_departure:
        # Pin the innermost rail axis to the specified opening at bp. Its
        # incoming ring arm runs against travel, so keep the obtuse traversal
        # in the chemical lookup. A translation along Z changes reach by side
        # times the translation and leaves all rail axes parallel.
        side = -1 if plan.beam.angle < 90 else 1
        if min(plan.beam.angle, 180 - plan.beam.angle) > 45:
            raise ValueError("Use 5–45° or 135–175° for shallow departure.")
        pair = next(p for p in plan.pairs if p[2:4] == (side, plan.depth - 1))
        turn, reach, _ = _geometry(plan, pair, bp)
        shift = side * (math.tan(math.radians(turn / 2)) - reach)
        plan = replace(plan, hinge=plan.hinge + shift * Z)
    if recorded is not None and (
        not isinstance(recorded, list)
        or any(
            not isinstance(row, list)
            or len(row) != 5
            or not all(type(v) is int for v in row)
            for row in recorded
        )
    ):
        raise ValueError("Invalid curved Join anchor table.")
    for pair in plan.pairs:
        h, s, side, layer, _ = pair
        key = side, layer
        if key in anchors:
            continue
        if recorded is None:
            a, b, f = _anchor(plan, pair, bp)
            # When two shallow ports round to the same station, stagger
            # adjacent layers by one rise if the local tangent permits it.
            previous = anchors.get((side, layer - 1))
            if previous and previous[0] + previous[2] == a + f:
                candidate = bp - side * (a + f + 1)
                if 1 <= candidate < plan.length - 1:
                    try:
                        _geometry(plan, pair, candidate)
                    except ValueError:
                        pass
                    else:
                        f += 1
        else:
            i = len(anchors)
            if i >= len(recorded) or recorded[i][:2] != [side, layer]:
                raise ValueError("Changed curved Join layer or flank.")
            a, b, f = recorded[i][2:]
            if (
                not 1 <= f <= plan.length + plan.stem_length
                or abs(b) > plan.stem_length
            ):
                raise ValueError("Invalid curved Join anchor offset.")
        anchors[key] = (a, b, f)
        r = bp - side * (a + f)
        if not 0 < r < plan.length - 1:
            raise ValueError("Invalid curved Join root.")
        axis = h.axis_start.to_array()
        chord = arc.at(r + 1, axis + (r + 1) * RISE * Z) - arc.at(
            r - 1, axis + (r - 1) * RISE * Z
        )
        arc.curvature[key] = float(
            (arc.rotation[r + 1, :, 2] - arc.rotation[r - 1, :, 2])
            @ (arc.rotation[r] @ plan.normal)
            / np.linalg.norm(chord)
        )
    if recorded is not None and len(recorded) != len(anchors):
        raise ValueError("Unexpected curved Join anchors.")
    pivot = max(plan.pivot, 8 - min(b for a, b, f in anchors.values()))
    plan = replace(plan, pivot=pivot)
    for pair in plan.pairs:
        h, s, side, layer, _ = pair
        parity = sum(h.grid_pos) % 2 ^ int(side < 0)
        key = side, layer, parity
        if key in arc.ports:
            continue
        a, b, f = anchors[side, layer]
        arc.ports[key] = (_port(plan, pair, bp, len(arc.ports), (a, b), f), f)
    return plan


def port_for(plan, pair, bp, parity, records):
    base, _ = plan.curve.ports[pair[2], pair[3], parity]
    if records is None:
        return base
    return _port(
        plan,
        pair,
        bp,
        base.slot,
        (base.flank.host, base.flank.stem),
        records[base.slot].fixed,
    )


@lru_cache(maxsize=512)
def _donor(
    side,
    sign,
    host_phase,
    stem_phase,
    host_axes,
    stem_axes,
    flank,
    height,
    parity,
    limits,
    f,
    h,
):
    """Cache exact algebraic queries only. The two phases repeat every 32 bp.

    Depth, local angle and both continuous residuals encode the full relative
    pose at the two roots. Candidate clearance is design-specific and never
    cached here.
    """
    from backend.core.phase_join_fit import registry, engine
    from backend.core.phase_join_pairs import PairedLookup

    reg = np.array(
        [
            registry(
                np.array(host_axes).reshape(3, 3), side, host_phase, flank.host_residual
            ),
            registry(
                np.array(stem_axes).reshape(3, 3), sign, stem_phase, flank.stem_residual
            ),
        ]
    )
    return PairedLookup(engine(), flank.angle, height, parity, reg, limits).solve(
        f, h, compact=False
    )


def lookup(plan, pair, bp, parity, drag, exclude=()):
    from backend.core.phase_join import stem_pivot
    from backend.core.phase_join_fit import ProvisionalCut

    side, layer = pair[2:4]
    base, f0 = plan.curve.ports[side, layer, parity]
    a, b = base.flank.host, base.flank.stem
    pivot = plan.pivot + b
    avail = (bp if side == 1 else plan.length - 1 - bp) - a - 1
    limits = (avail, plan.stem_length - 2 - pivot, pivot)
    host_basis = np.column_stack((side * plan.lateral, plan.normal, side * Z))
    nominal = plan.beam.tilt(plan.lateral).T @ plan.rotation
    stem_basis = nominal.T @ np.column_stack(
        (side * plan.lateral, -side * Z, plan.normal)
    )
    for df in (0, 1, -1, 2, -2, 3, 4):
        f = f0 + df
        if f < 1 or f > avail:
            continue
        try:
            port = _port(plan, pair, bp, base.slot, (a, b), f)
        except ValueError:
            continue
        flank = port.flank
        h0 = max(
            1,
            round(
                (
                    (port.height + 1) * math.tan(math.radians(flank.angle / 2))
                    - flank.stem_residual
                )
                / RISE
            ),
        )
        if drag and h0 <= limits[1]:
            return ProvisionalCut(f, h0)
        if drag:
            continue
        for dh in (0, 1, -1, 2, 3):
            h = h0 + dh
            if not 1 <= h <= limits[1]:
                continue
            if any(
                f <= a and h <= b
                for a, b in plan.blocked.get((side, layer, parity), ())
            ):
                continue
            if (f, h) in exclude:
                continue
            fit = _donor(
                side,
                plan.stem_sign,
                (bp - side * a) % 32,
                (stem_pivot(plan) + plan.stem_sign * b) % 32,
                tuple(host_basis.flat),
                tuple(stem_basis.flat),
                flank,
                port.height,
                parity,
                limits,
                f,
                h,
            )
            if fit and max(len(fit.staple), len(fit.scaffold)) <= pivot + h:
                return fit.model_copy(deep=True)
    raise ValueError(
        "No closed curved Join at this station. Move the attachment or increase the beam length."
    )


def search(design, body, seed, plan):
    from backend.core.phase_join import construct
    from backend.core.phase_join_azimuth import ports

    if plan.curve.local is not None and design is not plan.curve.local:
        from backend.core.phase_join_repeat import compose

        selected, records, fitted, report = search(plan.curve.local, body, seed, plan)
        if fitted is not None:
            fitted = compose(design, fitted, selected, seed, body.attachment_bp)
        return selected, records, fitted, report
    if not body.drag_preview:
        from backend.core.phase_join_search import _checked

        plan = _checked(design, body, plan)
    records = []
    for pair, parity, port in ports(plan, body.attachment_bp):
        if port.slot == len(records):
            records.append(
                lookup(plan, pair, body.attachment_bp, parity, body.drag_preview)
            )
    if body.drag_preview:
        from backend.core.phase_join_drag import drag_paths

        return (
            plan,
            records,
            None,
            drag_paths(design, plan, body.attachment_bp, records),
        )
    result, report = construct(design, body, seed, records, plan)
    from backend.core.phase_join_contacts import seam_findings

    lanes, _, score = seam_findings(result, plan)
    if score and lanes:
        # Keep every clear transfer. Try one alternate set only on the
        # affected ports and retain it only if the contact count improves.
        trial = list(records)
        changed = set()
        for pair, parity, port in ports(plan, body.attachment_bp):
            key = pair[2], pair[3], parity
            if key not in lanes or key in changed:
                continue
            try:
                trial[port.slot] = lookup(
                    plan, pair, body.attachment_bp, parity, False, (lanes[key],)
                )
                changed.add(key)
            except ValueError:
                continue
        if changed:
            try:
                candidate, info = construct(design, body, seed, trial, plan)
            except ValueError:
                pass
            else:
                new_score = seam_findings(candidate, plan)[2]
                if new_score < score:
                    result, report, records, score = candidate, info, trial, new_score
    if score:
        report["warnings"].append(
            f"Review {score} local contact or piercing findings at the curved join."
        )
    report["curved_contacts"] = score
    return plan, records, result, report
